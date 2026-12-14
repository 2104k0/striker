Код не менял. Важно: в текущем репозитории механизм уже в значительной степени реализован, поэтому ниже — инженерный план, который фиксирует целевую архитектуру, показывает существующие части и оставшиеся доработки.

## 1. Что уже есть

- `backend/open_webui/runs.py`
  - реестр активных run’ов: `runs`, `item_runs`, `response_streams` (`runs.py:20-22`);
  - Redis-ключи, TTL, heartbeat и pub/sub-отмена (`runs.py:26-87`);
  - `create_run`, `cleanup_run`, `stop_run`, `stop_item_runs` (`runs.py:145-183`, `346-396`);
  - снапшот + append-only лог ответа, монотонный `sequence`, восстановление (`runs.py:204-331`).
- `backend/open_webui/main.py`
  - генерация вынесена в фоновые run’ы, HTTP возвращает `run_ids` (`main.py:1886-1976`);
  - API `GET /chats/{id}/runs`, `POST /chats/{id}/runs/resume`, `POST /chats/{id}/runs/cancel` (`main.py:2245-2306`).
- `backend/open_webui/utils/middleware.py`
  - `response_stream_run_id` (`middleware.py:4670`);
  - снапшоты, append, `stream_sequence` (`middleware.py:5048-5124`);
  - батчинг дельт и порядок «сначала сохранить, потом отправить» (`middleware.py:5255-5338`);
  - финализация, отмена и ошибки (`middleware.py:6938-6982`, `6994-7053`).
- `backend/open_webui/routers/chats.py`
  - слияние активных потоков в историю чата, `done=False`, `stream_sequences` (`chats.py:108-139`);
  - `GET /chats/{id}` отдаёт `run_ids` и слитый ответ (`chats.py:1576-1607`).
- `backend/open_webui/socket/main.py`
  - доставка событий в комнаты `user:{id}` и `chat:{id}`, shared-события с `sequence` (`socket/main.py:1737-1829`);
  - join/leave комнаты чата (`socket/main.py:974-1048`).
- `src/lib/components/chat/Chat.svelte`
  - `messageStreams` с `sequence` и очередью (`Chat.svelte:1693-1767`);
  - дедупликация, обнаружение разрыва sequence и refresh (`Chat.svelte:1701-1747`);
  - слияние истории (`Chat.svelte:1801-1874`);
  - reconnect и resume временного чата (`Chat.svelte:2433-2494`);
  - слияние `stream_sequences` при загрузке (`Chat.svelte:3746-3785`);
  - отправка `session_id` и `message_ids` (`Chat.svelte:5365-5403`, `5458-5683`).
- `src/lib/apis/index.ts` — `getRunIdsByChatId`, `resumeTemporaryChat` (`index.ts:247-292`).
- `backend/open_webui/env.py` — `REDIS_TASK_TTL`, `REDIS_RESPONSE_STREAM_TTL` (`env.py:382-393`).

## 2. Целевые инварианты

1. **Run — единица генерации.** Генерация не зависит от HTTP-запроса или socket-соединения.
2. **Redis — источник истины для in-flight состояния**, БД — для финального сообщения.
3. **Поток = снапшот + append-only события** с монотонным `sequence`.
4. **Сначала сохранить, потом отправить.** Клиент не должен увидеть событие, которого нет в восстанавливаемом состоянии.
5. **Клиент применяет события идемпотентно:** дубликаты и старые события отбрасываются по `sequence`; разрыв → запрос снапшота.
6. **Reconnect не запускает генерацию повторно.** Клиент только переподписывается и запрашивает состояние.
7. **Мультиворкерность:** run живёт на своём воркере, но любой воркер может отдать снапшот; отмена — через Redis pub/sub.

## 3. План работ

### Этап 0. Предпосылки и конфигурация
- Зафиксировать, что для мультиворкерного resume обязателен Redis и Redis-менеджер Socket.IO.
- Задокументировать `REDIS_TASK_TTL` и `REDIS_RESPONSE_STREAM_TTL`.
- Определить поведение без Redis: single-worker fallback через in-memory `response_streams`.

### Этап 1. Жизненный цикл run
- Всегда назначать `run_id` на сервере до `create_run` и класть его в `metadata`.
- Использовать один и тот же `run_id` для реестра run’ов и ключа response stream.
- Убрать текущую зависимость от `session_id`: сейчас при отправке без сокета `run_id` не попадает в metadata (`main.py:1339-1343`), а `create_run` генерирует другой id (`main.py:1942-1947`), из-за чего поток пишется под `message_id`, а реестр — под сгенерированный `run_id` (`middleware.py:4670`). Это ломает resume в этом сценарии.
- Проверить heartbeat, TTL, cleanup, отмену через pub/sub.
- Проверить ownership: `filter_run_ids_by_user_id`, доступ к временным чатам.

### Этап 2. Персистентность потока
- Оставить схему snapshot + append, но проверить:
  - атомарность append через Lua и сравнение размера (`runs.py:242-264`);
  - cluster-safe ключи и pipeline;
  - TTL и восстановление после истечения;
  - reducer `apply_response_stream_events` (`runs.py:273-297`).
- В `middleware.py` проверить:
  - сохранение перед каждым emit;
  - инкремент `sequence` для всех событий;
  - снапшот на не-дельта событиях;
  - append для текстовых дельт;
  - финализацию, отмену, ошибки;
  - continuation/`prior_output`;
  - паузу на tool approval.
- Решить, сохранять ли в потоке не только `output`, но и `status`, `sources`, `files`, `embeds`, `error`, `usage`. Сейчас восстанавливается прежде всего текст и output.
- Добавить обновление TTL response stream в heartbeat для долгих tool call’ов, когда токены не идут.

### Этап 3. API восстановления
- Оставить `GET /chats/{id}` как точку восстановления: он уже сливает поток и отдаёт `run_ids`/`stream_sequences`.
- Проверить `GET /chats/{id}/runs` и `POST /chats/{id}/runs/resume` для временных чатов.
- Проверить авторизацию: write-access для `run_ids`, read-access для снапшота, ownership для временных чатов.
- Опционально: добавить инкрементальный endpoint `GET /chats/{id}/runs/{run_id}/stream?after=<sequence>`, чтобы не гонять полный снапшот. Для текущих требований не обязательно.

### Этап 4. Доставка через Socket.IO
- Проверить, что события уходят в `user:{user_id}` и `chat:{chat_id}`, а shared-события содержат `sequence`.
- Проверить `chat:active`, `chat:completion`, `response:completion`, `chat:runs:cancel`.
- Для временных чатов проверить перепривязку owner-session при resume.
- Упорядочить reconnect: `user-join` должен завершиться до join комнаты чата; при отказе join — retry/refresh.

### Этап 5. Frontend
- Оставить `messageStreams` и sequence-дедупликацию.
- Проверить:
  - разрыв sequence → `refreshChat`, а не повторная отправка;
  - очередь событий и `drainStreamQueues`;
  - слияние снапшота при загрузке;
  - `handleSocketConnect` для saved и temporary чатов;
  - отсутствие повторного `sendMessageSocket` после reconnect.
- Добавить обработку разрыва sequence для временных чатов через `resumeTemporaryChat` (сейчас gap-refresh фактически отключён для temporary: `Chat.svelte:1719-1727`).
- Убедиться, что `runIds` берутся и из ответа на отправку, и из `GET /runs`, и не приводят к повторной генерации.

### Этап 6. Тесты
- Unit: reducer событий, snapshot/append, sequence, TTL, cleanup.
- Integration:
  - обрыв соединения в середине ответа;
  - перезагрузка вкладки;
  - reconnect на другой воркер;
  - мультимодельный fan-out;
  - временный чат;
  - tool approval pause/resume;
  - отмена;
  - падение воркера;
  - недоступность Redis;
  - Redis Cluster.
- Failure injection: потеря socket-событий, дубликаты, out-of-order, задержка Redis.
- E2E: Playwright-сценарий «отправить → оборвать → перезагрузить → ответ продолжился без дублей».

### Этап 7. Наблюдаемость и rollout
- Метрики: активные run’ы, размер потока, append failures, snapshot fallbacks, gap refreshes, latency resume.
- Логи: run_id, chat_id, message_id, sequence, причина refresh.
- Обратная совместимость: оставить legacy-фолбэк на общий Redis-hash (`runs.py:310-313`).
- При необходимости — feature flag на новый путь.

## 4. Ключевые edge cases

- **Отправка без активного сокета:** сейчас `run_id` не назначается, поток и реестр расходятся. Исправить на сервере.
- **Временный чат:** resume есть, но live-gap не обрабатывается; добавить.
- **Падение воркера:** run истекает по TTL, сообщение помечается incomplete; генерация не перезапускается.
- **Недоступность Redis:** деградация до single-worker; мультиворкерный resume не гарантируется.
- **Большие ответы:** снапшот не должен расти бесконечно; нужен порог и периодический snapshot.
- **Дубликаты/out-of-order:** отбрасывать по `sequence`, не применять старые снапшоты.
- **Гонка финализации и cleanup:** финальное сообщение сохраняется в БД до очистки потока; проверить порядок.
- **Безопасность:** не отдавать чужие run’ы; фильтровать по пользователю; проверять доступ к чату и temporary-session.

## 5. Критерии приёмки

1. Обрыв связи в середине ответа → после reconnect текст продолжается, дублей нет.
2. Перезагрузка вкладки → показанный текст восстановлен, генерация не запускается заново.
3. Reconnect на другой воркер → поведение то же.
4. Мультимодельный ответ → каждый столбец восстанавливается независимо.
5. Временный чат → resume работает после reconnect.
6. Tool approval pause → состояние восстанавливается, продолжение не дублирует текст.
7. Падение воркера → сообщение incomplete, автоматического повторного запуска нет.
8. Дубликаты и out-of-order события → не влияют на отображаемый текст.
9. Redis Cluster → resume и отмена работают.

## 6. Что нужно уточнить

1. Redis считается обязательным для мультиворкерного режима, или нужен полноценный fallback без него?
2. Достаточно ли полного снапшота при reconnect, или нужен инкрементальный endpoint `after_sequence`?
3. Нужно ли восстанавливать не только текст/output, но и `status`, `sources`, `files`, `embeds`, `usage`?
4. Нужен ли автоматический resume генерации после падения воркера, или только корректная пометка «incomplete»?
5. Какие TTL считаем целевыми для `REDIS_TASK_TTL` и `REDIS_RESPONSE_STREAM_TTL`?

Если подтвердите ответы на п. 1–3, я разложу этапы 1–5 в конкретные патчи по файлам.