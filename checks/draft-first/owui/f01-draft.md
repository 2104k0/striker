## Краткий вывод

В текущем репозитории уже есть основа для возобновляемого стриминга: фоновые run'ы, снимки ответа в Redis, `sequence`-номера, восстановление на клиенте и endpoint'ы `/runs` и `/runs/resume`. Поэтому план ниже — не «с нуля», а доведение существующего механизма до полного требования: переживание падения воркера, восстановление temporary-чатов, идемпотентность повторного запроса и тесты.

## Что уже работает

- **Фоновые run'ы** — `backend/open_webui/runs.py`: `create_run`, `runs`, `item_runs`, Redis-ключи, heartbeat, pub/sub-отмена.
- **Снимки ответа** — `runs.py:204-343`: `save_response_stream`, `append_response_stream`, `apply_response_stream_events`, `load_response_stream`, `get_response_streams_by_chat_id`, `clear_response_stream`.
- **Стриминг с sequence** — `utils/middleware.py:5048-5338`: `stream_sequence`, `save_current_response_stream`, `emit_output_snapshot`, `save_response_events`, `flush_pending_delta_data`, `emit_response_completion_event`.
- **Отдача снимка при загрузке чата** — `routers/chats.py:108-139` (`apply_response_streams`) и `routers/chats.py:1576-1607` (GET чата возвращает `stream_sequences`).
- **API восстановления** — `main.py:2245-2282`: `GET /api/v1/chats/{id}/runs`, `POST /api/v1/chats/{id}/runs/resume` (temporary), `POST /api/v1/chats/{id}/runs/cancel`.
- **Кросс-воркерная доставка** — `socket/main.py:1737-1829`: события идут в `user:{user_id}` и `chat:{chat_id}` через Redis Socket.IO manager.
- **Клиент** — `src/lib/components/chat/Chat.svelte`: `messageStreams` (1696), `applySequencedCompletionEvent` (1701), `drainStreamQueues` (1749), `mergeChatMessages` (1801), `refreshChat` (1889), `handleSocketConnect` (2439), `loadChat` (3628).
- **Модель ответа** — `models/chats.py:366-369`: `ChatAccessResponse.stream_sequences`.

## Пробелы относительно требования

1. **Потеря частичного ответа при падении воркера.** `get_response_streams_by_chat_id` ищет стримы только по активным run'ам (`list_run_ids_by_item_id`). Если run-ключ истёк, `redis_list_runs` вызывает `redis_cleanup_run`, который удаляет и response stream. В итоге частичный текст теряется через `REDIS_TASK_TTL` (300 с), хотя `REDIS_RESPONSE_STREAM_TTL` — 3600 с.
2. **Temporary-чаты не восстанавливаются при gap во время активного соединения.** В `applySequencedCompletionEvent` ветка gap отключена для temporary (`!$temporaryChat && !isTemporaryChatId`), поэтому пропущенные события не подтягиваются.
3. **Нет идемпотентности первичного запроса.** `run_id` генерируется на каждый запрос (`main.py:1341`). Если HTTP-ответ потерян и клиент повторит запрос, стартует второй run и возможен дубль.
4. **Терминальные события без sequence.** `done`, `chat:runs:cancel`, `chat:message:error` не несут `sequence`, поэтому запоздавшее старое событие может перезаписать более новый снимок или «воскресить» отменённый ответ.
5. **Нет тестов и наблюдаемости** для resume/gap/orphaned streams.

## План реализации

### Фаза 1. Отвязать response streams от активных run'ов

- Добавить индекс «чат → run'ы» в Redis, например `REDIS_RESPONSE_STREAMS_BY_CHAT_KEY = f'{REDIS_KEY_PREFIX}:tasks:response_streams:chat'` (set на каждый chat_id или hash).
- В `save_response_stream` добавлять `run_id` в индекс и выставлять TTL; в `clear_response_stream` — удалять.
- `get_response_streams_by_chat_id` читать из индекса, а не из `list_run_ids_by_item_id`; сохранить fallback на старый hash для совместимости.
- В `redis_cleanup_run` перестать удалять per-run response stream; оставлять его до TTL.
- Добавить `finalize_orphaned_streams(redis, chat_id)`:
  - для каждого стрима из индекса проверить `exists(REDIS_RUNS_KEY:{run_id})`;
  - если run не активен, а стрим не `done` — для saved-чата записать `output`/`content`/`done: false`/`error: {content: 'Connection lost. Please retry.'}` в БД через `Chats.upsert_message_to_chat_by_id_and_message_id`, затем удалить стрим;
  - для temporary-чата оставить стрим до TTL, чтобы клиент мог его забрать.
- Вызывать `finalize_orphaned_streams` из `get_response_streams_by_chat_id` (лениво, один раз) или из периодической задачи.

### Фаза 2. Восстановление temporary-чатов при gap

- Добавить общий endpoint `GET /api/v1/chats/{chat_id}/runs/streams`, возвращающий `{run_ids, streams}`:
  - для saved-чата — проверка доступа как в `/runs`;
  - для temporary — проверка владельца сессии через `get_temporary_chat`/`register_temporary_chat_session`.
- На клиенте добавить `refreshStreams(chatId)`, который вызывает endpoint и мержит снимки по той же логике, что `resumeTemporaryChat` (2448-2463).
- В `applySequencedCompletionEvent` при gap вызывать `refreshStreams` и для temporary-чатов, а не просто применять событие с пропуском.
- Оставить `refreshChat` для saved-чатов как полный refresh; `refreshStreams` использовать как лёгкий путь.

### Фаза 3. Идемпотентность запроса генерации

- Использовать `chat_id + message_id` как серверный ключ идемпотентности (клиент уже присылает `id`/`message_ids`).
- Перед `create_run` в `main.py:1885-1948`:
  - проверить `meta.run_id` у assistant-сообщения в БД и активность run'а;
  - если run активен — вернуть существующие `run_ids` без запуска нового;
  - если нет — создать run и сохранить mapping `chat_id+message_id → run_id` в Redis с TTL.
- Для защиты от гонки использовать `SET NX` лок на `chat_id+message_id` на время создания run'а.
- Опционально добавить `client_request_id` в запрос для multi-model сценариев.

### Фаза 4. Упорядочивание терминальных событий

- Добавлять `sequence` в финальный `chat:completion` (`middleware.py:6940-6982`), в `chat:runs:cancel` (7021) и в `chat:message:error`.
- На клиенте в `applySequencedCompletionEvent` обрабатывать `done`/`error`/`cancel` как sequenced-события: пропускать, если `sequence <= lastSequence`; иначе применять и очищать стрим.
- В `mergeChatMessages` никогда не перезаписывать более новый локальный output более старым снимком; для терминальных событий хранить отдельный `done_sequence` или общий `sequence`.

### Фаза 5. Наблюдаемость и тесты

- Метрики/логи: `response_stream_saved`, `response_stream_resumed`, `sequence_gap`, `orphaned_stream_finalized`, `duplicate_run_prevented`.
- Backend-тесты (`runs.py`): save/append/load, TTL, chat-индекс, finalize, fallback на legacy hash.
- Интеграционные тесты: два инстанса с общим Redis, обрыв и переподключение к другому воркеру, reload вкладки, повторный запрос, out-of-order события.
- Frontend-тесты: gap, дубли, snapshot vs delta, temporary resume, несколько вкладок.
- Проверить, что `REDIS_RESPONSE_STREAM_TTL >= REDIS_TASK_TTL` и задокументировать это в `.env.example`.

## Совместимость и rollout

- Изменения аддитивные: старый hash `REDIS_RESPONSE_STREAMS_KEY` остаётся как fallback.
- Миграции БД не нужны; Redis-ключи эфемерные.
- При смешанных версиях воркеров fallback на legacy hash сохраняет работоспособность.

## Открытые вопросы

1. Нужно ли переживать **падение воркера** с продолжением генерации, или достаточно сохранить частичный текст и пометить ответ прерванным? Продолжение генерации потребует provider-level resume (например, `previous_response_id`) и lease/ownership модели — это отдельный крупный проект.
2. Нужен ли автоматический retry первичного HTTP-запроса на клиенте? Если да, идемпотентность из Фазы 3 обязательна.
3. Какой UX для прерванного ответа: текущий «Connection lost. Please retry.» или кнопка «Continue» с ручным продолжением?