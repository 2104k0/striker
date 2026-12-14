Код не менял. Ниже — инженерный план, привязанный к текущему репозиторию.

# План: возобновляемый стриминг ответов в чате

## 0. Ключевой вывод

В репозитории уже есть фундамент: фоновые run'ы, response streams в Redis, `sequence`-номера, resume для temporary-чатов и sequence-aware frontend. Поэтому план — не «с нуля», а закрытие оставшихся дыр, чтобы гарантировать три сценария (disconnect, reload, другой воркер) и два инварианта (не перезапускать генерацию, не дублировать текст).

## 1. Инварианты

- Генерация живёт в фоновой задаче (`create_run`), а не в HTTP/socket-соединении.
- Сервер — источник истины; при reconnect клиент только читает состояние.
- У каждого события стрима есть монотонный `sequence` в рамках run/message.
- Клиент применяет событие только если `sequence > lastSequence`; при разрыве последовательности берёт snapshot, а не доигрывает дельты.
- Snapshot — полный `output`; дельты — инкрементальные; оба идемпотентны по `sequence`.
- Терминальные события (`done`, cancel, error) очищают stream и помечают сообщение `done`.

## 2. Что уже работает (карта)

**Backend**
- `backend/open_webui/runs.py` — реестр run'ов в Redis (`tasks`, `tasks:item:*`), heartbeat TTL, pub/sub stop, `save_response_stream` / `append_response_stream` / `load_response_stream`, `get_response_streams_by_chat_id`.
- `backend/open_webui/utils/middleware.py:5048-5124` — `stream_sequence`, snapshot/append, `emit_output_snapshot`.
- `backend/open_webui/utils/middleware.py:5255-5338` — батчинг дельт, присвоение `sequence`, `response:completion`.
- `backend/open_webui/utils/middleware.py:6270-6303` — `response.output_item.done` с `sequence`.
- `backend/open_webui/routers/chats.py:108-139` — `apply_response_streams`: подмешивает live `output`/`content` и `stream_sequences` в GET чата.
- `backend/open_webui/routers/chats.py:1576-1609` — GET чата возвращает `run_ids` + `stream_sequences`.
- `backend/open_webui/main.py:2245-2282` — список run'ов и `POST /runs/resume` для temporary.
- `backend/open_webui/socket/main.py:974-1048` — join/leave комнаты чата; `1737-1829` — emitter и shared events.
- `backend/open_webui/routers/channels.py:158-170` — live-контент каналов из stream.

**Frontend**
- `src/lib/components/chat/Chat.svelte:1693-1767` — `messageStreams`, `applySequencedCompletionEvent`, `drainStreamQueues`.
- `src/lib/components/chat/Chat.svelte:1801-1887` — `mergeChatMessages` со сравнением `sequence`.
- `src/lib/components/chat/Chat.svelte:1889-1951` — `refreshChat`, `syncChatRoom`.
- `src/lib/components/chat/Chat.svelte:2439-2494` — `handleSocketConnect`: resume temporary / run ids + refresh.
- `src/lib/components/chat/Chat.svelte:3747-3777` — `loadChat`: `stream_sequences` + drain.
- `src/lib/apis/index.ts:247-292` — `getRunIdsByChatId`, `resumeTemporaryChat`.

## 3. Дыры и работы

### P0-1. Детерминированный выбор stream при нескольких run'ах на одно сообщение

**Проблема:** `get_response_streams_by_chat_id` возвращает все активные run'ы, а `apply_response_streams` перезаписывает сообщение последним из них. Порядок `smembers` произвольный. При regenerate/continuation два run'а на один `message_id` дают мерцание и риск дублей.

**Работы:**
- В `runs.py:get_response_streams_by_chat_id` добавить `run_id` в возвращаемый dict.
- В `routers/chats.py:apply_response_streams` группировать по `message_id`; выбирать stream, у которого `run_id == message.meta.run_id`; иначе — с максимальным `sequence`/`updated_at`.
- Добавить `updated_at` в snapshot (`save_response_stream`) либо опираться на `sequence`.
- При старте нового run на сообщение останавливать/чистить предыдущий (`stop_item_runs` / `clear_response_stream`).

**Acceptance:** regenerate при активном старом run не показывает старый текст; `content`/`sequence` детерминированы.

### P0-2. Единый resume для сохранённых чатов

**Проблема:** temporary имеет `POST /runs/resume`, сохранённые — только тяжёлый `GET /chats/{id}` + `GET /runs` (только ids). `handleSocketConnect` полагается на `refreshChat`, который дедуплицируется и может вернуть promise, начатый до reconnect.

**Работы:**
- Добавить `GET /api/v1/chats/{id}/runs/resume` (или `GET /runs?include=streams`) в `main.py`: проверка `get_accessible_chat_by_id(permission='write')`, `filter_run_ids_by_user_id`, возврат `{run_ids, streams}`.
- В `src/lib/apis/index.ts` добавить `resumeChat`.
- В `Chat.svelte:handleSocketConnect` для saved-chat вызывать resume, применять streams (как для temporary), затем `drainStreamQueues`; `refreshChat` оставить для полного состояния.
- На reconnect форсировать resume, не полагаясь на дедупликацию `refreshChat`.

**Acceptance:** после reconnect клиент получает актуальный snapshot и продолжает с `sequence` без полного GET чата.

### P0-3. Gap recovery для temporary-чатов

**Проблема:** `applySequencedCompletionEvent` не делает gap-refresh для temporary (`!$temporaryChat && !isTemporaryChatId`), поэтому потерянная дельта без disconnect теряется.

**Работы:**
- При `sequence > last + 1` для temporary вызывать `resumeTemporaryChat` (или новый resume), применять snapshot, ставить `sequence`, затем продолжить очередь.
- Защита от рекурсии/шторма: один resume на message, cooldown.

**Acceptance:** искусственный пропуск `sequence` восстанавливает полный текст без дублей.

### P0-4. Мёртвый воркер и stale streams

**Проблема:** run key TTL 300s, stream TTL 3600s. После смерти воркера клиент до 5 минут видит `run_ids` и «стриминг», потом сообщение помечается done. Orphan streams живут час.

**Работы:**
- В resume/list runs возвращать `active`/`stale` (проверка `EXISTS tasks:{run_id}` + heartbeat timestamp).
- При stale: вернуть последний snapshot с `interrupted: true`, очистить stream, дать клиенту финализировать сообщение.
- Janitor: периодически удалять `response_streams:{run_id}` без живого run.
- Согласовать TTL: stream TTL ≥ run TTL + grace; heartbeat обновляет и stream TTL для долгих tool-call'ов.

**Acceptance:** убийство воркера не оставляет вечный «стриминг»; память Redis не течёт.

### P1-1. Redis Cluster

**Проблема:** `get_response_streams_by_chat_id` делает pipeline GET по разным ключам; в cluster это cross-slot.

**Работы:**
- Для cluster (`hasattr(redis, 'nodes_manager')`) читать per-key через `asyncio.gather`, либо перейти на hash-tag ключи `...:{chat_id}:{run_id}`.
- Проверить `append_response_stream` Lua (один ключ — ок) и legacy hash fallback.

**Acceptance:** resume работает на Redis Cluster.

### P1-2. Frontend hardening

- Ключ `messageStreams` — `${chatId}:${messageId}` (сейчас только `messageId`).
- Не терять очередь при `refreshChat`/`loadChat`; явно сливать после применения snapshot.
- На `chat:completion` с `output` и `sequence` не применять snapshot, если он старее.
- Ограничить размер очереди на сообщение (backpressure).

**Acceptance:** нет дублей при гонках refresh/event.

### P1-3. Наблюдаемость

- Логи/метрики: resume requests, gap detected, stale run, append failure, stream size, snapshot fallback.
- В `noteChatDebug` добавить `sequence`/`gap`.

**Acceptance:** по логам видно, почему клиент сделал refresh.

### P2. Тесты

- **Backend (pytest):** `apply_response_stream_events` (дельты, output items, sequence), `load_response_stream`, `append_response_stream` (size mismatch → 0), `get_response_streams_by_chat_id` (несколько run'ов, выбор), `apply_response_streams` (детерминизм), resume endpoint (temporary/saved, доступ).
- **Frontend (vitest):** вынести sequence-логику в `src/lib/utils/chatStream.ts`; тесты duplicate/out-of-order/gap.
- **E2E (Playwright, `docker-compose.playwright.yaml`):** reload вкладки, disconnect/reconnect, два воркера, regenerate.

**Acceptance:** CI зелёный; сценарии покрыты.

## 4. Порядок внедрения

1. P0-1 (детерминизм) + тесты.
2. P0-2 (resume saved) + frontend.
3. P0-3 (temporary gap).
4. P0-4 (stale/janitor/TTL).
5. P1-1 / P1-2 / P1-3.
6. P2 тесты/E2E.

## 5. Rollout

- Фича уже включена; новые поля (`run_id`, `active`, `interrupted`) — обратно совместимые.
- Legacy hash fallback оставить на время rolling upgrade.
- TTL/grace — конфиг (`REDIS_RESPONSE_STREAM_TTL`, `REDIS_TASK_TTL`), задокументировать.
- Метрики до/после; алерт на рост stale/gap.

## 6. Открытые вопросы

1. Нужен ли resume для API-клиентов (без socket/session_id) или только UI?
2. Приемлемое окно после смерти воркера до `interrupted` (сейчас ~300s)?
3. Redis Cluster — целевое окружение?
4. Нужно ли хранить stream дольше Redis TTL (например, в БД) для аудита?
5. При regenerate: останавливать старый run сразу или давать дожить?