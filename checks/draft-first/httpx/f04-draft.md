Ниже — инженерный план. Код в репозитории не менялся.

## 1. Рекомендуемая архитектура

Кеш делать **на уровне транспорта**, а не внутри `Client.send()`:

- новый `DiskCache` — хранилище, политика кеширования, ключи, метаданные;
- новые `CacheTransport(BaseTransport)` и `AsyncCacheTransport(AsyncBaseTransport)` — обёртки над существующими транспортами;
- `Client(cache=...)` / `AsyncClient(cache=...)` автоматически оборачивают основной транспорт и пользовательские `mounts`.

Почему так:

- транспорт видит уже финальный `Request` с применёнными `Authorization`, `Cookie`, `Host`, `Accept-Encoding`;
- redirects, auth-flow, cookies и `mounts` продолжают работать без дублирования логики;
- кеш естественно встраивается в `_send_single_request()` (`httpx/_client.py:1001` и `:1717`);
- streaming уже представлен через `SyncByteStream`/`AsyncByteStream` (`httpx/_types.py:92`, `:106`), остаётся только обернуть поток.

Альтернатива — кешировать в `Client.send()`: больше точек изменения, сложнее с redirects/auth/mounts и async-дублированием. Её не рекомендую.

## 2. Публичный API

Предлагаемый минимальный API:

```python
cache = httpx.DiskCache(
    ".httpx-cache",
    namespace="user-42",          # опционально, для явной изоляции сессий
    max_size=100 * 1024 * 1024,   # LRU-лимит
)

with httpx.Client(cache=cache) as client:
    response = client.get("https://example.org/data")

async with httpx.AsyncClient(cache=".httpx-cache") as client:
    response = await client.get("https://example.org/data")
```

Добавить:

- `httpx.DiskCache` — конфигурация + хранилище;
- `httpx.CacheTransport`, `httpx.AsyncCacheTransport` — для ручной композиции;
- параметр `cache: DiskCache | str | os.PathLike | None = None` в `Client` и `AsyncClient`;
- `response.extensions["http_cache"]` со значениями `"hit"`, `"revalidated"`, `"miss"`, `"stored"`, `"bypass"` для наблюдаемости;
- опционально `CacheError` в `_exceptions.py`, если включён `raise_on_cache_error=True`.

Кеш по умолчанию **opt-in**, чтобы не менять поведение существующих пользователей.

## 3. Ключ кеша и изоляция сессий

Ключ должен исключать смешивание данных разных пользователей.

Базовая часть ключа:

- версия формата;
- метод (`GET`, опционально `HEAD`);
- канонический URL: scheme, host, port, path, query; без fragment и без userinfo;
- `namespace` (если задан);
- хеш сессии;
- неявные `Vary`-заголовки: как минимум `Accept-Encoding`, желательно также `Accept`, `Accept-Language`.

Хеш сессии:

- по умолчанию SHA-256 от нормализованных значений `Authorization`, `Cookie`, `Proxy-Authorization`;
- сырые значения секретов **не хранить** в метаданных;
- для multi-user приложений рекомендовать явный `namespace` на пользователя/тенант;
- разрешить per-request override через `request.extensions["cache_namespace"]`.

`Vary`:

- разобрать `Vary` ответа;
- `Vary: *` — не кешировать;
- хранить имена `Vary`-заголовков и хеши значений из запроса;
- при поиске перебирать варианты по базовому ключу и сравнивать `Vary`-значения;
- `Vary` может меняться при `304` — обновлять метаданные.

`Set-Cookie`:

- по умолчанию **не кешировать** ответы с `Set-Cookie` (`cache_set_cookie=False`);
- при `304` с `Set-Cookie` вернуть заголовок клиенту, чтобы cookie-jar обновился, но не сохранять его в кеш;
- при выдаче из кеша `Set-Cookie` не воспроизводить.

Дополнительно:

- `Range`/`If-Range` — bypass кеша;
- пользовательские `If-None-Match`/`If-Modified-Since` — bypass чтения из кеша, чтобы не вмешиваться;
- `Cache-Control: no-store` в запросе — bypass;
- `request.extensions["cache"] = False` — bypass для конкретного запроса.

## 4. Формат хранения и атомарность

Рекомендую **SQLite-индекс + тела в отдельных файлах** (без новых зависимостей, `sqlite3` из stdlib).

Структура каталога:

```text
<cache_dir>/
  index.sqlite3
  bodies/
    ab/
      <base_key>-<uuid>.body
  tmp/
    <uuid>.body
```

Таблица `entries`:

- `base_key`, `vary_hash` — составной первичный ключ;
- `url`, `method`, `status_code`;
- `headers` — JSON-список пар `[name, value]` с сохранением дублей;
- `vary_names`, `vary_values` — JSON;
- `etag`, `last_modified`, `date`, `response_time`, `freshness_lifetime`, `initial_age`;
- `body_path`, `body_size`;
- `complete` — `1` только после успешной записи тела;
- `created_at`, `updated_at`, `last_accessed`;
- `namespace`, `session_hash`.

Атомарность:

1. тело пишется в `tmp/<uuid>.body`;
2. по EOF: `flush`, `fsync`, `os.replace()` в финальный `bodies/...`;
3. затем транзакция SQLite с `complete=1`;
4. при ошибке/закрытии до EOF временный файл удаляется, запись не публикуется;
5. при обновлении сначала коммитится новая запись, затем best-effort удаляется старый body-файл;
6. при старте/периодически чистить `tmp/*` и body-файлы, на которые нет ссылок в БД.

Это закрывает требование «не публиковать недочитанный ответ»: запись видна только после полного тела и успешного коммита метаданных.

## 5. HTTP-семантика

Кешировать по умолчанию:

- методы: `GET` (в первой версии; `HEAD` — опционально);
- статусы: `200`, `203`, `204`, `300`, `301`, `308`, `404`, `405`, `410`, `414`, `501` (набор сделать конфигурируемым);
- не кешировать `206`, `304` как новую запись, ответы с `Content-Range`.

Учитывать:

- `Cache-Control`: `no-store`, `no-cache`, `private`, `public`, `max-age`, `must-revalidate`, `immutable`;
- `Expires`, `Date`, `Age`;
- request-директивы: `no-store`, `no-cache`, `max-age`, `min-fresh`, `max-stale`, `only-if-cached`;
- `Pragma: no-cache`;
- `Vary`;
- `Set-Cookie` (см. выше).

Freshness:

- вычислять `corrected_initial_age` и `current_age` по RFC 9111;
- `fresh` → отдать из кеша;
- `stale` + есть `ETag`/`Last-Modified` → условная ревалидация;
- `stale` без валидаторов → сеть;
- `must-revalidate` запрещает отдачу stale;
- `only-if-cached` без подходящей записи → синтетический `504`;
- `stale-if-error` и `stale-while-revalidate` — опционально, можно вынести во вторую фазу.

Ревалидация:

- добавить `If-None-Match` из `ETag`;
- добавить `If-Modified-Since` из `Last-Modified`;
- на `304`: закрыть сетевой поток, обновить заголовки/свежесть в метаданных, вернуть тело из кеша;
- на `200`: заменить запись;
- если тело кеша отсутствует/повреждено — удалить запись и повторить запрос без условных заголовков;
- hop-by-hop заголовки (`Connection`, `Transfer-Encoding`, `Keep-Alive`, `TE`, `Trailer`, `Upgrade`, `Proxy-*`) не хранить/не отдавать.

Инвалидация:

- успешный `POST`/`PUT`/`PATCH`/`DELETE` инвалидирует записи для URL;
- также учитывать `Location` и `Content-Location`;
- по умолчанию инвалидировать все варианты URL; опционально — только текущую сессию.

## 6. Потоковое чтение и запись

Sync:

- `CachingSyncStream(SyncByteStream)` оборачивает сетевой поток;
- на каждом чанке пишет в temp-файл и отдаёт чанк дальше;
- на EOF — commit;
- `close()` до EOF или исключение — abort и удаление temp;
- проверять `Content-Length`, если он есть: несовпадение → не коммитить.

Async:

- `CachingAsyncStream(AsyncByteStream)` с той же логикой;
- файловые операции и SQLite выносить через `anyio.to_thread.run_sync`;
- писать буферизованно, чтобы не делать thread-hop на каждый маленький чанк;
- `aclose()` до EOF или отмена задачи — abort.

Выдача из кеша:

- `CachedSyncStream`/`CachedAsyncStream` читают body-файл чанками;
- файл открывается до возврата `Response`, чтобы eviction не сломал чтение;
- `Response.iter_raw()`/`aiter_raw()` (`httpx/_models.py:935`, `:1037`) работают без изменений;
- `Response.read()`/`aread()` также работают через существующий механизм.

Важно: `CacheTransport` не должен сам вызывать `response.read()` для потоковых ответов — иначе теряется смысл streaming. Коммит происходит только когда пользователь дочитал поток до конца.

## 7. Интеграция с `Client`/`AsyncClient`

Изменения:

- `httpx/_client.py`:
  - добавить `cache` в `Client.__init__` и `AsyncClient.__init__`;
  - после построения `_transport` и `_mounts` обернуть основной транспорт и не-`None` mounts в `CacheTransport`/`AsyncCacheTransport`;
  - обновить docstring;
  - опционально прокидывать `request.extensions["cache_stream"] = stream` из `send()`, чтобы транспорт мог учитывать режим streaming.
- `httpx/_transports/cache.py` — новые классы.
- `httpx/_transports/__init__.py` — экспорт.
- `httpx/__init__.py` — экспорт `DiskCache`, `CacheTransport`, `AsyncCacheTransport`.
- `httpx/_cache.py` — новый модуль.
- `httpx/_api.py` — опционально добавить `cache=` в top-level `get`/`request`/`stream` (вторая фаза).

`CacheTransport` должен делегировать `close`, `__enter__`, `__exit__`; `AsyncCacheTransport` — `aclose`, `__aenter__`, `__aexit__`.

## 8. Конкурентность, ошибки, безопасность

- SQLite: `journal_mode=WAL`, `busy_timeout`, thread-local connections;
- async-операции — через `anyio.to_thread.run_sync`;
- body-файлы уникальны для каждой записи, поэтому конкурентные записи не портят друг друга;
- eviction — LRU по `last_accessed`, удаление body best-effort;
- ошибки кеша по умолчанию не ломают запрос: логировать и продолжать;
- `raise_on_cache_error=True` — опционально пробрасывать `CacheError`;
- права: каталог `0o700`, файлы `0o600`;
- не хранить сырые `Authorization`/`Cookie` в метаданных;
- не следовать symlink при создании temp-файлов (`O_NOFOLLOW`/`O_EXCL`);
- документировать, что кеш приватный и может содержать чувствительные тела ответов.

## 9. Пошаговый план по файлам

| Шаг | Файлы | Содержание |
|---|---|---|
| 1 | `httpx/_cache.py` (новый) | `DiskCache`, `CachePolicy`, `CacheEntry`, `CacheStats`, парсинг `Cache-Control`/HTTP-дат, ключи, SQLite-схема, body-файлы, freshness, sync/async API |
| 2 | `httpx/_transports/cache.py` (новый) | `CacheTransport`, `AsyncCacheTransport`, `Caching*Stream`, `Cached*Stream`, ревалидация, инвалидация |
| 3 | `httpx/_transports/__init__.py` | экспорт новых транспортов |
| 4 | `httpx/_client.py` | параметр `cache`, обёртка транспортов/mounts, docstrings |
| 5 | `httpx/__init__.py` | экспорт `DiskCache`, `CacheTransport`, `AsyncCacheTransport` |
| 6 | `httpx/_exceptions.py` | опционально `CacheError` |
| 7 | `tests/test_cache.py` (новый) | unit-тесты политики, ключей, freshness, Vary, сессий |
| 8 | `tests/test_cache_transport.py` (новый) | streaming, commit/abort, 304, инвалидация, конкурентность |
| 9 | `tests/client/test_cache.py` (новый) | интеграция sync/async `Client`/`AsyncClient`, mounts, redirects, cookies |
| 10 | `docs/advanced/caching.md` (новый) | использование, настройки, изоляция сессий, ограничения |
| 11 | `mkdocs.yml`, `docs/api.md`, `docs/advanced/clients.md`, `CHANGELOG.md` | навигация и документация |

## 10. Тесты

Обязательные сценарии:

- hit/miss для sync и async;
- `max-age`, `Expires`, `Date`, `Age`, `no-cache`, `no-store`, `must-revalidate`;
- `only-if-cached`, `max-stale`, `min-fresh`;
- `ETag` → `If-None-Match` → `304` → тело из кеша;
- `Last-Modified` → `If-Modified-Since` → `304`;
- `200` после ревалидации заменяет запись;
- `Vary` по `Accept-Language`/`Accept-Encoding`; `Vary: *` не кешируется;
- изоляция сессий: разные `Authorization`/`Cookie` → разные записи; одинаковые → hit;
- `namespace` разделяет клиентов;
- `Set-Cookie` не кешируется/не воспроизводится;
- частичное чтение `client.stream()` → записи нет; полное чтение → hit;
- async-версия частичного/полного чтения;
- закрытие/исключение до EOF → temp удалён, записи нет;
- повреждённый/усечённый body → miss и повторный запрос;
- инвалидация после `POST`/`PUT`/`PATCH`/`DELETE`;
- конкурентные запросы из нескольких потоков/задач;
- LRU-eviction при `max_size`;
- `Range` bypass;
- `stale-if-error` (если включаем);
- `response.extensions["http_cache"]`.

Тесты писать через `MockTransport` и `tmp_path`, без сети.

## 11. Документация

- `docs/advanced/caching.md`: примеры, параметры `DiskCache`, изоляция сессий, `namespace`, ограничения, безопасность;
- `docs/api.md`: `DiskCache`, `CacheTransport`, `AsyncCacheTransport`;
- `docs/advanced/clients.md`: пример `Client(cache=...)`;
- `mkdocs.yml`: пункт в nav;
- `CHANGELOG.md`: запись в unreleased.

## 12. Этапы внедрения

1. `DiskCache` + unit-тесты политики/ключей/хранилища.
2. `CacheTransport`/`AsyncCacheTransport` + streaming-тесты.
3. Интеграция в `Client`/`AsyncClient` + интеграционные тесты.
4. Ревалидация, `Vary`, изоляция сессий, инвалидация.
5. Eviction, cleanup, конкурентность, безопасность.
6. Документация и changelog.

## 13. Риски и компромиссы

- Транспортный слой всегда делает tee для streaming-ответов; при нежелании кешировать streaming нужен флаг `cache_streaming`.
- Хеш `Cookie`/`Authorization` в ключе снижает hit-rate при часто меняющихся cookie, но безопасен.
- `Set-Cookie` по умолчанию отключает кеширование ответа — меньше hit-rate для auth-сценариев.
- SQLite + файлы требуют аккуратной очистки orphan-файлов.
- На Windows удаление открытых body-файлов может быть проблемным — нужен deferred cleanup.
- Кеш хранит тела ответов на диске; это чувствительные данные, нужна документация и права `0o600`.

## 14. Вопросы для уточнения

1. Кешировать только `GET` или сразу `GET` + `HEAD`?
2. Устраивает ли схема «SQLite-индекс + body-файлы», или нужен чисто файловый вариант без SQLite?
3. Изоляция сессий по умолчанию: хеш `Authorization`/`Cookie` + опциональный `namespace` — ок?
4. Кешировать ли ответы с `Set-Cookie` (по умолчанию предлагаю нет)?
5. Нужны ли в первой версии `stale-while-revalidate` и `stale-if-error`, или достаточно базовой ревалидации?
6. Добавлять ли `cache=` в top-level `httpx.get()`/`httpx.request()` или ограничиться `Client`/`AsyncClient`?