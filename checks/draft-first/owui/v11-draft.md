## Текущее состояние репозитория

В этом срезе Open WebUI механизм уже частично реализован: генерация вынесена в фоновые `runs`, снимки ответа пишутся в Redis, события идут через Socket.IO с монотонным `sequence`, а фронтенд умеет буферизовать, дедуплицировать и дозагружать пропуски. Поэтому план ниже — не «с нуля», а фиксация архитектуры и доведение до end-to-end с закрытием оставшихся пробелов.

Ключевые точки:

- `backend/open_webui/runs.py` — реестр запусков, Redis-снимки, TTL, heartbeat, pub/sub stop.
- `backend/open_webui/main.py:1886` — fan-out по моделям, `create_run`, возврат `run_ids`.
- `backend/open_webui/utils/middleware.py:5048` — `stream_sequence`, snapshot/append событий.
- `backend/open_webui/socket/main.py:1737` — `get_event_emitter`, отправка `chat:completion` с `sequence`.
- `backend/open_webui/routers/chats.py:108` — `apply_response_streams`, подмешивание live-снимков в GET чата.
- `backend/open_webui/main.py:2245` — `/runs`, `/runs/resume`, `/runs/cancel`.
- `src/lib/components/chat/Chat.svelte:1696` — `messageStreams`, `applySequencedCompletionEvent`, `drainStreamQueues`, `handleSocketConnect`.
- `src/lib/apis/index.ts:247` — `getRunIdsByChatId`, `resumeTemporaryChat`.

## Целевая архитектура

1. HTTP-запрос чата не держит поток: для сохранённых и временных чатов с `session_id` бэкенд создаёт по `run` на модель и сразу возвращает `run_ids`.
2. Генерация идёт в фоновой задаче; каждый шаг ответа получает монотонный `sequence` в рамках `run`.
3. Состояние ответа хранится в Redis как NDJSON: первый снимок `{chat_id, message_id, output, sequence}` + последующие события. Запись дельт идёт через Lua-CAS по длине, чтобы не потерять обновления при ретраях.
4. Клиент применяет событие только если `sequence > lastSequence`; события с пропуском кладутся в очередь, а при разрыве последовательности запрашивается свежий снимок.
5. Переподключение:
   - сохранённый чат: `GET /api/v1/chats/{id}/runs` + `GET /api/v1/chats/{id}` (в ответ подмешиваются live-снимки и `stream_sequences`);
   - временный чат: `POST /api/v1/chats/{id}/runs/resume` возвращает `run_ids` и `streams`.
6. Повторная генерация не запускается: resume только читает снимки/события. Если активного `run` нет — сообщение помечается завершённым/ошибкой, но модель повторно не вызывается.

## План работ

### Этап 1. Контракт и границы
- Зафиксировать семантику: resume работает, пока `run` жив на любом воркере; при смерти воркера — только последний снимок + терминальная ошибка, без перезапуска.
- Решить, должны ли временные чаты переживать полную перезагрузку вкладки. Сейчас `temporary:{socketId}:{uuid}` привязан к socket id, поэтому после reload это новый чат.
- Определить лимиты: `REDIS_RESPONSE_STREAM_TTL`, `REDIS_TASK_TTL`, максимальный размер снимка, частота снапшотов.

### Этап 2. Реестр запусков (backend)
- Проверить/дополнить `runs.py`: `create_run`, `cleanup_run`, `redis_run_heartbeat`, `redis_run_command_listener`, `list_run_ids_by_item_id`.
- В `main.py` убедиться, что fan-out создаёт `run` на каждую модель, а `finally` в `process_chat` снимает регистрацию и рассылает `chat:active=false`.
- Ключи Redis: `{prefix}:tasks`, `{prefix}:tasks:{run_id}`, `{prefix}:tasks:item:{item_id}`, `{prefix}:tasks:response_streams:{run_id}`, `{prefix}:tasks:commands`.

### Этап 3. Долговечные снимки потока
- `runs.py`: `save_response_stream`, `append_response_stream`, `load_response_stream`, `get_response_streams_by_chat_id`, `clear_response_stream`.
- `middleware.py`: `stream_sequence`, `save_current_response_stream`, `emit_output_snapshot`, `save_response_events`, `save_response_output`; снапшот при старте, структурных изменениях (tool calls, code interpreter, reasoning) и завершении; очистка при pause/cancel.
- `utils/response.py`: чистые функции применения событий (`handle_responses_streaming_event`, `get_response_delta_key`) для детерминированного replay.
- Обеспечить coalescing текстовых дельт и защиту от роста снимка.

### Этап 4. Доставка событий
- `socket/main.py`: `chat:completion` с `output` и `sequence`; shared-события в комнату `chat:{chat_id}`; пропуск отправителя.
- Убедиться, что Redis-менеджер Socket.IO включён для мульти-воркерного режима (`WEBSOCKET_MANAGER=redis`).
- События `chat:active`, `chat:runs:cancel`, `chat:message:error` должны быть идемпотентны на клиенте.

### Этап 5. Resume API
- `main.py`: `GET /api/v1/chats/{id}/runs`, `POST /api/v1/chats/{id}/runs/resume`, `POST /api/v1/chats/{id}/runs/cancel`, `POST /api/v1/runs/{run_id}/cancel`.
- `routers/chats.py`: `apply_response_streams` в GET чата; поле `stream_sequences` в `models/chats.py`.
- `routers/channels.py`: чтение live-потока для сообщений канала.
- Проверить авторизацию: владелец чата/права записи, для временных — регистрация session.

### Этап 6. Frontend
- `Chat.svelte`: `messageStreams`, `applySequencedCompletionEvent` (skip/gap/applied), `drainStreamQueues`, `mergeChatMessages`, `handleSocketConnect`, загрузка `stream_sequences` в `loadChat`.
- `apis`: `getRunIdsByChatId`, `resumeTemporaryChat`; `generateOpenAIChatCompletion` возвращает `run_ids`, а не SSE для веб-чата.
- При reconnect: не отправлять повторный запрос генерации; только `runs` + `refreshChat`/`resume`.
- Для временных чатов при необходимости добавить сохранение id/сессии (sessionStorage) и повторную регистрацию.

### Этап 7. Тесты и наблюдаемость
- Unit: `runs.py` — CAS-append, replay, TTL, конкурентные записи.
- Integration: обрыв соединения, reload, reconnect на другой воркер, stop во время стрима, отсутствие дублей.
- Frontend: дедуп по `sequence`, gap → refresh, очередь событий.
- Метрики/логи: размер снимка, ошибки append, задержка resume, количество gap-refresh, число активных runs.
- Нагрузочный тест: несколько моделей, длинные ответы, много воркеров.

## Критерии приёмки

- Обрыв сети во время ответа → после reconnect текст продолжается с последнего `sequence`, без дублей.
- Перезагрузка вкладки → чат показывает уже сгенерированную часть и продолжает live-обновления.
- Reconnect на другой воркер → то же поведение (снимок и события доступны через Redis).
- Повторный вызов модели при resume не происходит (проверяется по счётчику запросов к провайдеру).
- Stop/cancel работает на любом воркере.
- По истечении TTL снимки и runs корректно очищаются.

## Риски и открытые вопросы

1. **Смерть воркера-владельца run**: продолжить генерацию без повторного вызова модели нельзя. Нужно подтвердить, что допустим терминальный статус с последним снимком.
2. **Временные чаты и полная перезагрузка**: сейчас id привязан к socket id. Если это требование — нужен отдельный механизм персистентности временного чата.
3. **Redis недоступен**: нужен деградированный режим (in-memory только для одного воркера) или явная ошибка.
4. **Размер снимка**: длинные ответы с reasoning/tool calls могут требовать cap и более частых полных снапшотов.

Уточните, пожалуйста: (а) должен ли временный чат переживать полную перезагрузку вкладки, и (б) что считать корректным поведением, если воркер, выполнявший генерацию, умер — показывать последний снимок с ошибкой или пытаться продолжить на другом воркере?