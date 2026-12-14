Файл `/review/answer.md` проверен и обновлён. Код проекта не менялся.

Ниже итоговый план:

---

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
- пользовательские `If-None-Match`/`If-Modified-Since`/`If-Match`/`If-Unmodified-Since` — bypass чтения из кеша, чтобы не вмешиваться;
- `Cache-Control: no-store` или `Pragma: no-cache` в запросе — bypass/ревалидация;
- `request.extensions["cache"] = False` — bypass для конкретного запроса;
- кешировать только `http`/`https`;
- имена `Vary`-заголовков нормализовать к нижнему регистру, значения — к каноническому виду;
- значения `Vary` хранить в виде хешей, чтобы не писать в метаданные секреты;
- `request.extensions["cache_namespace"]` переопределяет `namespace` для конкретного запроса.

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

`vary_hash` — хеш от нормализованных имён `Vary` и хешей значений соответствующих заголовков запроса. `body_path` хранить относительным, чтобы каталог кеша можно было переносить.

Схему версионировать через `PRAGMA user_version`. При несовпадении версии — либо миграция, либо безопасная очистка кеша (настраиваемо); молчаливое чтение старой схемы не допускать.

Атомарность:

1. тело пишется в `tmp/<uuid>.body` с `O_CREAT|O_EXCL|O_NOFOLLOW`;
2. по EOF: `flush`, `fsync`, `os.replace()` в финальный `bodies/...`, затем `fsync` каталога;
3. затем транзакция SQLite с `complete=1`;
4. при ошибке/закрытии до EOF временный файл удаляется, запись не публикуется;
5. при обновлении сначала коммитится новая запись, затем best-effort удаляется старый body-файл;
6. при чтении проверять `complete=1`, наличие файла и `body_size`; иначе считать запись повреждённой и удалять её;
7. при старте/периодически чистить `tmp/*` и body-файлы, на которые нет ссылок в БД, с grace-периодом (важно для Windows и читателей).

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

- успешный (`2xx`/`3xx`) `POST`/`PUT`/`PATCH`/`DELETE` инвалидирует записи для URL;
- также учитывать `Location` и `Content-Location` (в пределах того же origin);
- по умолчанию инвалидировать все варианты URL; опционально — только текущую сессию.

Тонкости, которые нужно явно покрыть тестами:

- `s-maxage` для приватного кеша игнорировать, использовать `max-age`;
- `immutable` не ревалидировать, пока запись свежая;
- `max-age=0` и `no-cache` без валидаторов можно не сохранять: они всегда stale и не дадут `304`;
- невалидный `Expires` считать stale; отсутствующий `Date` заменять `response_time`; отрицательный `Age` клампить к нулю;
- `must-revalidate` имеет приоритет над request-директивой `max-stale`;
- `only-if-cached` с допустимым `max-stale` может отдать stale-запись, иначе синтетический `504`;
- `stale-if-error` применять и к сетевым ошибкам, и к `5xx`;
- `304` с `Cache-Control: no-store` — отдать тело, но удалить запись;
- при `304` мержить заголовки: обновлять `Date`, `Age`, `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Vary`; сохранять исходные `Content-Length`, `Content-Encoding`, `Content-Type`, если `304` их не задаёт; hop-by-hop заголовки отбрасывать;
- при повреждённом теле после `304` — удалить запись и повторить запрос без условных заголовков ровно один раз;
- `HEAD` не использовать для удовлетворения `GET`; если `HEAD` кешируется, то с пустым телом и отдельно от `GET`.

## 6. Потоковое чтение и запись

Sync:

- `CachingSyncStream(SyncByteStream)` оборачивает сетевой поток;
- на каждом чанке пишет в temp-файл и отдаёт чанк дальше;
- на EOF — commit;
- `close()` до EOF или исключение — abort и удаление temp;
- проверять `Content-Length`, если он есть: несовпадение → не коммитить;
- хранить флаг `_committed`, чтобы повторный `close()` после успешного EOF не удалил уже опубликованную запись.

Async:

- `CachingAsyncStream(AsyncByteStream)` с той же логикой;
- файловые операции и SQLite выносить через `anyio.to_thread.run_sync`;
- писать буферизованно, чтобы не делать thread-hop на каждый маленький чанк;
- `aclose()` до EOF или отмена задачи — abort;
- отмена задачи должна проходить через `finally`, чтобы temp-файл не остался.

Выдача из кеша:

- `CachedSyncStream`/`CachedAsyncStream` читают body-файл чанками;
- файл открывается до возврата `Response`, чтобы eviction не сломал чтение; для async открытие тоже выносить в thread;
- `Response.iter_raw()`/`aiter_raw()` (`httpx/_models.py:935`, `:1037`) работают без изменений;
- `Response.read()`/`aread()` также работают через существующий механизм;
- `close()`/`aclose()` должны быть идемпотентны.

Важно: `CacheTransport` не должен сам вызывать `response.read()` для потоковых ответов — иначе теряется смысл streaming. Коммит происходит только когда пользователь дочитал поток до конца. После коммита можно обновить `response.extensions["http_cache"]` с `"miss"` на `"stored"`.

## 7. Интеграция с `Client`/`AsyncClient`

Изменения:

- `httpx/_client.py`:
  - добавить `cache` в `Client.__init__` и `AsyncClient.__init__`;
  - после построения `_transport` и `_mounts` обернуть основной транспорт и не-`None` mounts в `CacheTransport`/`AsyncCacheTransport`;
  - не оборачивать повторно транспорт, который уже является `CacheTransport`/`AsyncCacheTransport`;
  - обновить docstring;
  - опционально прокидывать `request.extensions["cache_stream"] = stream` из `send()` до `_send_handling_auth()`, чтобы расширение пережило redirects/auth-flow;
  - добавить свойство `cache` в `BaseClient` для интроспекции.
- `httpx/_transports/cache.py` — новые классы.
- `httpx/_transports/__init__.py` — экспорт.
- `httpx/__init__.py` — экспорт `DiskCache`, `CacheTransport`, `AsyncCacheTransport`; обновить `__all__`.
- `httpx/_cache.py` — новый модуль.
- `httpx/_api.py` — опционально добавить `cache=` в top-level `get`/`request`/`stream` (вторая фаза).

`CacheTransport` должен делегировать `close`, `__enter__`, `__exit__`; `AsyncCacheTransport` — `aclose`, `__aenter__`, `__aexit__`. `Client.close()`/`AsyncClient.aclose()` уже обходят `_transport` и `_mounts`, поэтому дополнительных изменений там не требуется.

## 8. Конкурентность, ошибки, безопасность

- SQLite: `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout`, thread-local connections;
- async-операции — через `anyio.to_thread.run_sync`;
- body-файлы уникальны для каждой записи, поэтому конкурентные записи не портят друг друга;
- eviction — LRU по `last_accessed`, удаление body best-effort; учитывать `max_size` и `max_entries`;
- ошибки кеша по умолчанию не ломают запрос: логировать и продолжать;
- `raise_on_cache_error=True` — опционально пробрасывать `CacheError`;
- публичные методы `DiskCache.clear()`, `prune()`, `stats()`; `close()` для закрытия thread-local соединений;
- права: каталог `0o700`, файлы `0o600`;
- не хранить сырые `Authorization`/`Cookie` в метаданных; `Vary`-значения тоже хешировать;
- не следовать symlink при создании temp-файлов (`O_NOFOLLOW`/`O_EXCL`);
- `fsync` файла и каталога после `os.replace`, чтобы запись переживала падение процесса;
- документировать, что кеш приватный и может содержать чувствительные тела ответов;
- конфигурируемые `cache_authenticated`, `cache_streaming`, `cache_set_cookie`, `max_size`, `max_entries`, `cleanup_interval`, `raise_on_cache_error`.

## 9. Пошаговый план по файлам

| Шаг | Файлы | Содержание |
|---|---|---|
| 1 | `httpx/_cache.py` (новый) | `DiskCache`, `CachePolicy`, `CacheEntry`, `CacheStats`, парсинг `Cache-Control`/HTTP-дат, ключи, SQLite-схема, body-файлы, freshness, sync/async API |
| 2 | `httpx/_transports/cache.py` (новый) | `CacheTransport`, `AsyncCacheTransport`, `Caching*Stream`, `Cached*Stream`, ревалидация, инвалидация |
| 3 | `httpx/_transports/__init__.py` | экспорт новых транспортов |
| 4 | `httpx/_client.py` | параметр `cache`, обёртка транспортов/mounts, docstrings |
| 5 | `httpx/__init__.py` | экспорт `DiskCache`, `CacheTransport`, `AsyncCacheTransport`, обновление `__all__` |
| 6 | `httpx/_exceptions.py` | опционально `CacheError` |
| 7 | `tests/test_cache.py` (новый) | unit-тесты политики, ключей, freshness, Vary, сессий |
| 8 | `tests/test_cache_transport.py` (новый) | streaming, commit/abort, 304, инвалидация, конкурентность |
| 9 | `tests/client/test_cache.py` (новый) | интеграция sync/async `Client`/`AsyncClient`, mounts, redirects, cookies |
| 10 | `tests/test_exported_members.py` | обновить ожидаемый `__all__` после новых экспортов |
| 11 | `docs/advanced/caching.md` (новый) | использование, настройки, изоляция сессий, ограничения |
| 12 | `mkdocs.yml`, `docs/api.md`, `docs/advanced/clients.md`, `CHANGELOG.md` | навигация и документация |

## 10. Тесты

Обязательные сценарии:

- hit/miss для sync и async;
- `max-age`, `Expires`, `Date`, `Age`, `no-cache`, `no-store`, `must-revalidate`, `immutable`, `s-maxage`;
- `only-if-cached`, `max-stale`, `min-fresh`, `max-age=0`;
- невалидный `Expires`, отсутствующий `Date`, отрицательный `Age`;
- `ETag` → `If-None-Match` → `304` → тело из кеша;
- `Last-Modified` → `If-Modified-Since` → `304`;
- `200` после ревалидации заменяет запись;
- `304` с обновлёнными `Cache-Control`/`Expires`/`ETag`/`Vary`;
- `304` с `Set-Cookie` обновляет cookie-jar, но не сохраняет заголовок в кеш;
- `304` с `no-store` удаляет запись после отдачи;
- `Vary` по `Accept-Language`/`Accept-Encoding`; `Vary: *` не кешируется;
- изоляция сессий: разные `Authorization`/`Cookie` → разные записи; одинаковые → hit;
- `namespace` и `request.extensions["cache_namespace"]` разделяют клиентов;
- `Set-Cookie` не кешируется/не воспроизводится;
- частичное чтение `client.stream()` → записи нет; полное чтение → hit;
- async-версия частичного/полного чтения;
- закрытие/исключение/отмена до EOF → temp удалён, записи нет;
- повреждённый/усечённый body → miss и повторный запрос;
- инвалидация после `POST`/`PUT`/`PATCH`/`DELETE` (только `2xx`/`3xx`);
- конкурентные запросы из нескольких потоков/задач;
- LRU-eviction при `max_size`/`max_entries`;
- `Range`, `If-Range`, `If-Match`, `If-Unmodified-Since` bypass;
- `Pragma: no-cache` и `request.extensions["cache"] = False` bypass;
- `stale-if-error` (если включаем);
- `response.extensions["http_cache"]`;
- `DiskCache.clear()`, `prune()`, `stats()`;
- миграция/несовпадение `PRAGMA user_version`;
- `test_exported_members` после изменения `__all__`.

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
5. Eviction, cleanup, конкурентность, безопасность, миграция схемы.
6. Документация и changelog.

## 13. Риски и компромиссы

- Транспортный слой всегда делает tee для streaming-ответов; при нежелании кешировать streaming нужен флаг `cache_streaming`.
- Хеш `Cookie`/`Authorization` в ключе снижает hit-rate при часто меняющихся cookie, но безопасен.
- `Set-Cookie` по умолчанию отключает кеширование ответа — меньше hit-rate для auth-сценариев.
- SQLite + файлы требуют аккуратной очистки orphan-файлов.
- На Windows удаление открытых body-файлов может быть проблемным — нужен deferred cleanup.
- Кеш хранит тела ответов на диске; это чувствительные данные, нужна документация и права `0o600`.
- `sqlite3` может отсутствовать в минимальных сборках Python; нужен понятный `CacheError`/fallback.
- SQLite на сетевых ФС может вести себя нестабильно; документировать локальный диск.
- Хеширование `Vary`-значений усложняет отладку; предусмотреть debug-режим без секретов.
- `304`-мерж заголовков и `Set-Cookie` — самая рискованная часть; нужны отдельные тесты.
- `only-if-cached` и `stale-if-error` могут отдавать устаревшие/приватные данные; включать осознанно.
- `namespace` по умолчанию не разделяет анонимные сессии; для multi-tenant обязателен явный namespace.
- Двойная обёртка `CacheTransport` может сломать ожидания пользователя; нужен guard.
- Мутация `response.extensions` после возврата response допустима, но должна быть потокобезопасной.
- `fsync` и SQLite-транзакции добавляют задержку; нужен benchmark и возможность отключить durability.

## 14. Вопросы для уточнения

1. Кешировать только `GET` или сразу `GET` + `HEAD`?
2. Устраивает ли схема «SQLite-индекс + body-файлы», или нужен чисто файловый вариант без SQLite?
3. Изоляция сессий по умолчанию: хеш `Authorization`/`Cookie` + опциональный `namespace` — ок?
4. Кешировать ли ответы с `Set-Cookie` (по умолчанию предлагаю нет)?
5. Нужны ли в первой версии `stale-while-revalidate` и `stale-if-error`, или достаточно базовой ревалидации?
6. Добавлять ли `cache=` в top-level `httpx.get()`/`httpx.request()` или ограничиться `Client`/`AsyncClient`?
7. Кешировать ли аутентифицированные ответы по умолчанию (`cache_authenticated=True`) или требовать явного включения?
8. Нужен ли режим `shared` для публичных ответов без хеша сессии, или всегда разделять по сессии?