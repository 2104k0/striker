# Инженерный план: возобновляемый потоковый ответ в Open WebUI

## 0. Важное наблюдение по текущему репозиторию

В коде уже присутствует почти весь механизм возобновления. План ниже описывает, как он устроен, что уже готово и что нужно довести/проверить. Ключевые элементы:

- фоновые «раны» и их реестр в Redis — `backend/open_webui/runs.py`;
- снимки стрима в Redis с sequence — `runs.py:204-331`;
- фоновое выполнение генерации и возврат `run_ids` вместо удержания HTTP — `main.py:1693-1976`;
- эмиссия событий в комнату чата/пользователя — `socket/main.py:1737-1829`;
- эндпоинты `GET /api/v1/chats/{id}/runs`, `POST .../runs/resume`, `POST .../runs/cancel` — `main.py:2245-2351`;
- подмешивание незавершённых стримов в `GET /api/v1/chats/{id}` — `routers/chats.py:108-139, 1576-1607`;
- клиентская дедупликация по sequence, очередь событий и refresh при разрыве — `src/lib/components/chat/Chat.svelte:1696-1767, 1801-1951, 2439-2494`;
- восстановление временных чатов — `src/lib/apis/index.ts:247-292`.

Поэтому дальше — план «доведения до продакшн-качества»: подтвердить инварианты, закрыть пробелы, покрыть тестами.

---

## 1. Цели и инварианты

Цель: потоковый ответ продолжает идти после обрыва HTTP/WebSocket, перезагрузки вкладки и переключения на другой воркер.

Обязательные инварианты:

1. **Генерация не перезапускается** при реконнекте/перезагрузке.
2. **Нет дублей текста**: клиент применяет только события с `sequence > lastApplied`.
3. **Нет потери текста**: при разрыве sequence клиент делает refresh и получает снапшот из Redis/БД.
4. **Один ответ = один `message_id` + один `run_id`**, повторный запрос не создаёт новую ветку.
5. **Кросс-воркерность** обеспечивается Redis (реестр ранов, снапшоты, pub/sub, socket.io manager).
6. **Завершение/отмена/ошибка** всегда финализируют сообщение (`done=true`) и очищают live-снапшот.

---

## 2. Архитектура (как это должно работать)

### 2.1. Разделение «генерация» и «доставка»

- HTTP `POST /api/chat/completions` не держит соединение на время генерации.
- Для запросов с `session_id` (сокет) создаётся фоновая задача через `create_run(...)` (`main.py:1942`), а HTTP сразу возвращает `{status, chat_id, run_ids}` (`main.py:1972-1976`).
- Клиент запоминает `run_ids` и получает токены по Socket.IO.

### 2.2. Durable-снапшот стрима

- На каждый ран пишется снапшот `{chat_id, message_id, output, sequence}` в Redis-ключ `...:tasks:response_streams:{run_id}` (`runs.py:204-239`).
- Дельты дописываются append-only с проверкой размера через Lua (`runs.py:242-264`), периодически делается полный снапшот (`middleware.py:5052-5124`).
- TTL: `REDIS_RESPONSE_STREAM_TTL` (по умолчанию 3600 с), реестр ранов — `REDIS_TASK_TTL` (300 с) с heartbeat (`env.py:383-393`, `runs.py:75-86`).

### 2.3. Sequence и дедупликация

- Сервер инкрементит `stream_sequence` на каждый снапшот и шлёт его в `chat:completion` (`middleware.py:5048-5072`).
- Клиент хранит `messageStreams[messageId].sequence`, отбрасывает `sequence <= last`, при разрыве (`gap`) делает `refreshChat()` (`Chat.svelte:1701-1747`).
- `GET /api/v1/chats/{id}` возвращает `stream_sequences` и подменяет `content/output` незавершённых сообщений (`chats.py:108-139`), клиент мержит их в `mergeChatMessages` (`Chat.svelte:1801-1887`).

### 2.4. События и комнаты

- `get_event_emitter` шлёт в `user:{user_id}` и в `chat:{chat_id}` (shared), с `skip_sid` инициатора (`socket/main.py:1746-1829`).
- `chat:active` сигнализирует о старте/завершении всех ранов чата (`main.py:1958-1966, 1844-1868`).
- `chat:runs:cancel` — отмена/незавершённое состояние (`middleware.py:6994-7038`).

### 2.5. Восстановление на клиенте

- При `connect`: `handleSocketConnect` переподключается к комнате, делает `refreshChat()`, запрашивает `GET .../runs`, при отсутствии ранов финализирует «зависшие» сообщения (`Chat.svelte:2439-2494`).
- При `join` в комнату: если есть незавершённые стримы — refresh (`Chat.svelte:1923-1951`).
- Временные чаты: `POST .../runs/resume` возвращает `run_ids` и `streams` (`main.py:2267-2282`).

---

## 3. Пошаговый план реализации/доведения

### Этап 1. Зафиксировать контракт API и модель данных

1. Описать контракт `POST /api/chat/completions`:
   - вход: `session_id`, `chat_id`, `message_ids`, `id`, `parent_id`, `assistant_message_id`;
   - выход: `{status, chat_id, run_ids}` для socket-режима; для legacy — прежний стрим.
2. Зафиксировать поля сообщения: `meta.run_id`, `meta.response_started_at`, `meta.response_ended_at`, `done`, `output`, `content`.
3. Зафиксировать формат снапшота: `{chat_id, message_id, output, sequence}` + append-only строки событий.
4. Зафиксировать семантику `sequence`: монотонно возрастает в рамках `message_id`, не сбрасывается при продолжении.

Файлы: `main.py`, `runs.py`, `routers/chats.py`, `src/lib/apis/index.ts`.

### Этап 2. Бэкенд: жизненный цикл рана

1. Проверить/дополнить `create_run`/`cleanup_run`/`stop_run` (`runs.py:145-183, 346-380`):
   - регистрация в `runs`, `item_runs`, Redis;
   - `done_callback` чистит ран и снапшот;
   - heartbeat продлевает TTL.
2. Проверить fan-out по моделям: один ран на `message_id`, `run_id` из `meta` (`main.py:1886-1948`).
3. Проверить `continue_assistant_message`: продолжение переиспользует `message_id`, сбрасывает `done/error`, сохраняет `run_id` (`main.py:1675-1691`).
4. Проверить финализацию: сохранение `output` в БД, `clear_response_stream`, `chat:completion {done:true}`, `chat:active false` (`middleware.py:6933-6982`).
5. Проверить отмену: pub/sub `stop`, `chat:runs:cancel`, сохранение `incomplete` (`runs.py:34-72`, `middleware.py:6994-7038`).

### Этап 3. Бэкенд: снапшоты и sequence

1. Проверить `save_response_stream`/`append_response_stream`/`load_response_stream` (`runs.py:204-297`).
2. Проверить компактификацию: append до `max(snapshot_size*2, 4096)`, затем полный снапшот (`middleware.py:5096-5108`).
3. Проверить, что `sequence` попадает в `chat:completion` и в `GET /chats/{id}` (`middleware.py:5063-5072`, `chats.py:122-137`).
4. Проверить `apply_response_stream_events` для Responses API и Chat Completions (`runs.py:273-291`, `utils/response.py:486-659`).

### Этап 4. Бэкенд: эндпоинты восстановления

1. `GET /api/v1/chats/{id}/runs` — список активных ранов с проверкой доступа и фильтром по автору (`main.py:2245-2264`, `models/chats.py:2046-2053`).
2. `GET /api/v1/chats/{id}` — подмешивание `streams` и `stream_sequences` (`chats.py:1576-1607`).
3. `POST /api/v1/chats/{id}/runs/resume` — для временных чатов (`main.py:2267-2282`).
4. `POST /api/v1/chats/{id}/runs/cancel` — отмена всех ранов чата (`main.py:2285-2351`).
5. Проверить права: `has_chat_access`, `filter_run_ids_by_user_id`, временные сессии.

### Этап 5. Фронтенд: отправка и приём

1. `sendMessageSocket` должен:
   - генерировать/переиспользовать `message_id`;
   - передавать `session_id`, `message_ids`, `assistant_message_id`;
   - сохранять `run_ids` из ответа (`Chat.svelte:5365-5402, 5458-5684`).
2. `chatEventHandler`:
   - складывать события в `messageStreams` при отсутствии сообщения/очереди;
   - применять через `applySequencedCompletionEvent`;
   - при `gap` — refresh (`Chat.svelte:1963-2150`).
3. `mergeChatMessages`:
   - учитывать `stream_sequences`;
   - не перетирать локально более свежий стрим;
   - корректно завершать сообщение (`Chat.svelte:1801-1887`).
4. `handleSocketConnect`:
   - переподключение к комнате;
   - `refreshChat()`;
   - `getRunIdsByChatId`;
   - финализация «зависших» сообщений при отсутствии ранов (`Chat.svelte:2439-2494`).
5. Временные чаты: `resumeTemporaryChat` + применение `streams` (`Chat.svelte:2442-2478`).

### Этап 6. Кросс-воркерность и Redis

1. Убедиться, что при `WEBSOCKET_MANAGER=redis` включён `AsyncRedisManager`/room channels (`socket/main.py:104-135`).
2. Проверить, что `app.state.redis` доступен во всех воркерах и используется в `runs.py`.
3. Проверить pub/sub отмены и heartbeat при Redis Cluster (`runs.py:34-86, 135-142`).
4. Проверить ключи с `REDIS_KEY_PREFIX` и совместимость со старыми `:tasks` ключами (`runs.py:25-31`).

### Этап 7. Краевые случаи

- **Перезагрузка вкладки**: `GET /chats/{id}` отдаёт снапшот, `run_ids`; клиент продолжает с `sequence`.
- **Обрыв WebSocket**: `connect` → refresh + runs; события, пришедшие в разрыв, добираются снапшотом.
- **Смена воркера**: снапшот и ран в Redis, socket.io manager маршрутизирует события.
- **Падение воркера**: TTL истекает, `GET /runs` возвращает пусто, клиент финализирует сообщение с ошибкой (`Chat.svelte:2489-2493`).
- **Redis restart**: reconnect/retry, снапшоты могут потеряться — клиент должен корректно финализировать.
- **Tool approval pause**: `pause_for_tool_approval` сохраняет output, чистит live-снапшот, `chat:active true`; продолжение через `/resolve` (`middleware.py:3775-3819`, `main.py:1995-2018`).
- **Отмена**: `chat:runs:cancel`, `done=true`, `incomplete`.
- **Ошибка провайдера**: сохранение `error`, `done=true`, `chat:message:error` (`main.py:1786-1827`).
- **Каналы**: тот же механизм через `get_response_streams_by_chat_id` (`routers/channels.py:166`).
- **Legacy/без `session_id`**: синхронный HTTP-стрим, не возобновляемый — задокументировать ограничение.

### Этап 8. Наблюдаемость и эксплуатация

1. Метрики: число активных ранов, размер снапшотов, частота `gap`, время до финализации.
2. Логи: старт/финиш рана, cleanup, ошибки Redis.
3. Конфиг: `REDIS_RESPONSE_STREAM_TTL`, `REDIS_TASK_TTL`, `WEBSOCKET_MANAGER`, `REDIS_KEY_PREFIX`.
4. Алерты: рост «зависших» `done=false` без активных ранов.

---

## 4. Тестирование

### Unit (backend)
- `runs.py`: `apply_response_stream_events`, `load_response_stream`, append/snapshot, TTL, cleanup.
- `utils/response.py`: `get_response_delta_key`, `handle_responses_streaming_event`.
- `chats.py`: `apply_response_streams`, `stream_sequences`.

### Integration (backend)
- Старт рана → обрыв HTTP → `GET /runs` → `GET /chat` → снапшот корректен.
- Два воркера: старт на A, чтение/события на B.
- Отмена через pub/sub.
- Tool approval pause/resume.
- Redis restart / TTL expiry.

### Frontend
- Vitest: `applySequencedCompletionEvent` (дубли, gap, done), `mergeChatMessages` (stream_sequences, stale).
- Playwright/Cypress: перезагрузка вкладки в середине стрима, обрыв сети, смена воркера, временный чат.

### Нагрузка
- Много параллельных ранов, рост append-лога, память Redis, компактификация.

---

## 5. Риски и открытые вопросы

1. **Репозиторий уже содержит реализацию.** Нужно уточнить: цель — аудит/доведение существующего механизма или план «с нуля» для форка без этих файлов?
2. **Режим развёртывания**: один воркер без Redis или мульти-воркер с Redis? От этого зависит обязательность Redis.
3. **TTL**: какая максимальная длительность генерации? Нужно ли увеличивать `REDIS_RESPONSE_STREAM_TTL`.
4. **Legacy-клиенты**: нужно ли поддерживать возобновление для запросов без `session_id` (сейчас нет).
5. **Политика при потере Redis**: финализировать с ошибкой или пытаться восстановить из БД.
6. **Безопасность**: достаточно ли текущих проверок доступа к `run_ids` и снапшотам для shared/каналов.

Если подтвердите, что нужно именно «довести существующее» и укажете режим развёртывания (Redis/мульти-воркер) и TTL, я разверну план в конкретные задачи с оценками и порядком PR.