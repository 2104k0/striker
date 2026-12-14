Проверил план и внёс правки только в `/review/answer.md`: согласовал API (`Cache | None`), уточнил namespace/credentials, `Vary`, обработку `304`, `no-store`, `Warning`, добавил ограничения v1 и расширил тесты. Код проекта не менялся.

Итоговый план:

---

# Инженерный план: нативный дисковый кеш HTTP-ответов в HTTPX

Код не менялся — ниже только план.

## 1. Цели и инварианты

Добавить в `Client` и `AsyncClient` опциональный локальный дисковый кеш с:

- HTTP-семантикой кеширования (RFC 9111): `Cache-Control`, `Expires`, `Age`, `Vary`, `ETag`, `Last-Modified`.
- Условной ревалидацией через `If-None-Match` / `If-Modified-Since` и обработкой `304 Not Modified`.
- Потоковым чтением: кеш-хит отдаётся лениво с диска, кеш-промах пишется на диск по мере чтения.
- Изоляцией пользовательских сессий.
- Отсутствием публикации недочитанных ответов.

Ключевые инварианты:

1. **Атомарность.** Ответ становится доступен другим запросам только после полного чтения тела и атомарного коммита метаданных.
2. **Изоляция.** Ключ включает namespace, отпечаток учётных данных (`Authorization`, `Cookie`) и значения `Vary`; разные сессии не пересекаются.
3. **Потоковость.** Тело не загружается в память целиком ни при чтении из кеша, ни при записи в кеш.
4. **Безопасность.** В имена файлов и метаданные не попадают сырые секреты; `Set-Cookie` по умолчанию не сохраняется.
5. **Отказоустойчивость.** Ошибки кеша не ломают пользовательский запрос: логируются, запрос продолжает идти по сети.

## 2. Архитектура

Рекомендуемый слой — **обёртка над транспортом**, а не логика внутри `Client.send()`:

- `Cache` — конфигурация, политика, хранилище и ключи.
- `CacheTransport(BaseTransport)` — синхронная обёртка.
- `AsyncCacheTransport(AsyncBaseTransport)` — асинхронная обёртка.
- `Client` / `AsyncClient` принимают `cache=...` и оборачивают `_transport` и все `_mounts`.

Почему транспортный слой:

- Работает и для `Client`, и для `AsyncClient`.
- Совместим с `mounts`, прокси и кастомными транспортами.
- Не дублирует логику редиректов/аутентификации: каждый хоп проходит через кеш отдельно.
- Легко тестируется через `MockTransport`.
- Не меняет поведение клиентов без `cache`.

Синхронное хранилище `Cache` будет потокобезопасным; асинхронная обёртка будет выносить блокирующий диск в `anyio.to_thread.run_sync`, а тело читать/писать через `anyio.open_file`. Новых зависимостей не требуется: `anyio` уже есть.

## 3. Публичный API

```python
cache = httpx.Cache(
    directory="~/.cache/httpx",
    namespace="user-123",          # стабильный namespace для персистентности
    max_size=512 * 1024 * 1024,
    max_entry_size=64 * 1024 * 1024,
    default_ttl=None,
    allow_private=True,            # кешировать ответы с Cache-Control: private
    allow_credentials=True,        # кешировать запросы с Authorization/Cookie/Proxy-Authorization
    stale_if_error=False,
    stale_while_revalidate=False,  # v1: только парсинг, без фоновой ревалидации
    key_headers=(),                # Accept-Encoding включается в ключ всегда
    store_set_cookie=False,
)

client = httpx.Client(cache=cache)
async_client = httpx.AsyncClient(cache=cache)
```

- `cache` принимает `Cache | None`; `None` — кеш выключен (текущее поведение).
- `Cache` можно создать из пути: `httpx.Cache(directory=...)`; для персистентности между запусками обязательно задать стабильный `namespace`.
- `allow_credentials` покрывает и `Authorization`, и `Cookie`; ключ всё равно содержит их отпечаток.
- `stale_while_revalidate` в v1 только парсится; фоновая ревалидация — отдельный этап.
- Опционально: per-request override через `extensions={"cache": {...}}` (`bypass`, `no_store`, `only_if_cached`).
- Метаданные хита доступны в `response.extensions["cache"]`:
  `{"hit": True, "revalidated": False, "stale": False, "age": 12, "stored_at": ...}`.

## 4. Новые и изменяемые файлы

Новые:

- `httpx/_cache/__init__.py` — экспорт `Cache`, `CacheTransport`, `AsyncCacheTransport`.
- `httpx/_cache/_config.py` — `CacheConfig`, типы, значения по умолчанию.
- `httpx/_cache/_key.py` — канонический URL, ключ, `Vary`, отпечаток сессии.
- `httpx/_cache/_policy.py` — парсинг `Cache-Control`, свежесть, кешируемость.
- `httpx/_cache/_storage.py` — раскладка на диске, атомарная запись, блокировки, GC.
- `httpx/_cache/_streams.py` — файловые потоки и tee-потоки.
- `httpx/_cache/_transports.py` — sync/async обёртки.
- `tests/cache/` — unit- и интеграционные тесты.
- `docs/advanced/caching.md` — документация.

Изменяемые:

- `httpx/_client.py` — параметр `cache` в `BaseClient`, `Client`, `AsyncClient`; оборачивание транспортов.
- `httpx/__init__.py` — импорт и `__all__` (сортировка важна для `tests/test_exported_members.py`).
- `httpx/_transports/__init__.py` — если решим публично экспортировать `CacheTransport`/`AsyncCacheTransport`.
- `docs/api.md`, `mkdocs.yml`, `CHANGELOG.md`.
- `tests/conftest.py` — фикстура временной кеш-директории.

## 5. Ключ кеша и изоляция сессий

### Базовый ключ

```
v1
method=GET
url=<scheme>://<userinfo>@<host>:<port><raw_path>   # fragment исключён
namespace=<namespace>
credentials=<sha256(authorization + "\0" + cookie + "\0" + proxy-authorization)>
key_headers=<hash(accept-encoding + значения из key_headers)>
```

- URL берётся из `request.url`, нормализованный HTTPX; фрагмент исключается, userinfo входит в ключ (в метаданных он редактируется).
- `namespace` — стабильный идентификатор пользователя/сессии; пустой или содержащий разделители пути недопустим.
- Отпечаток учётных данных гарантирует, что даже при общем namespace разные `Authorization`/`Cookie` не смешаются.
- `Accept-Encoding` включается всегда, потому что тело хранится в исходной (сжатой) кодировке; `key_headers` добавляет дополнительные заголовки (имена нормализуются в нижний регистр).

### Варианты `Vary`

- Базовый ключ задаёт директорию.
- В метаданных хранится список `Vary` и **хеши** нормализованных значений соответствующих заголовков запроса.
- Нормализация: имена заголовков в нижнем регистре, значения без OWS, несколько значений объединяются через запятую; отсутствующий заголовок хешируется как пустая строка.
- При поиске сканируются варианты в директории базового ключа и сравниваются хеши; при нескольких совпадениях выбирается самый новый по `stored_at`.
- Для ускорения при большом числе вариантов можно хранить `index.json` (`variant_key` -> `vary_hashes`) в директории базового ключа.
- `Vary: *` — ответ не кешируется.
- Сырые значения `Vary` (особенно `Cookie`) в метаданные не пишутся.

### Namespace

- Если `namespace` не задан, генерируется случайный на экземпляр `Cache` — безопасно по умолчанию, но без персистентности между запусками.
- Для дискового кеша между перезапусками пользователь задаёт стабильный `namespace` (например, `user-123`).
- Даже при общем namespace отпечаток учётных данных и `Vary` предотвращают смешивание сессий.

## 6. Формат хранения и атомарность

Раскладка:

```
<cache_dir>/
  v1/
    <base_key[:2]>/<base_key[2:4]>/<base_key>/
      <variant_key>.meta.json
      body-<uuid>.bin
      lock-<variant_key>
```

Метаданные (`meta.json`):

- `version`, `base_key`, `variant_key`
- `url` (без userinfo), `method`, `status`, `http_version`, `reason_phrase`
- `headers` (base64 для байтовой точности)
- `vary`, `vary_hashes`
- `stored_at`, `request_time`, `response_time`, `initial_age`
- `etag`, `last_modified`
- `body_file`, `body_size`, `body_sha256`
- `complete: true`

Атомарный коммит:

1. Тело пишется в `body-<uuid>.tmp`.
2. `flush` + `fsync`.
3. `os.replace` в финальное уникальное `body-<uuid>.bin`.
4. Метаданные пишутся в `<variant_key>.meta.tmp-<uuid>`, `fsync`.
5. `os.replace(<variant_key>.meta.tmp-<uuid>, <variant_key>.meta.json)` — **это и есть точка коммита**.
6. На POSIX — `fsync` директории.

Чтение:

- Нет метаданных, `version` не совпадает, `complete != true`, нет body-файла или размер не совпадает — промах, запись удаляется.
- Старые body-файлы, на которые больше не ссылается meta, удаляются при GC/замене.
- Временные файлы (`*.tmp-*`) удаляются при старте/лениво.

Блокировки:

- Per-variant lock через `fcntl.flock` на POSIX и `msvcrt.locking` на Windows.
- Таймаут блокировки; при неудаче — независимый запрос без single-flight.
- Single-flight опционален: при промахе один процесс качает, остальные ждут и перечитывают кеш.

## 7. Политика кеширования и ревалидация

### Что кешируем

- Методы: `GET` (в первой версии; `HEAD` — отдельным этапом).
- Статусы по умолчанию: `200, 203, 204, 300, 301, 308, 404, 410`; список конфигурируем.
- Не кешируем: `206`, `304`, `5xx`, ответы с `Content-Range`, `Range`-запросы, `Vary: *`, `Cache-Control: no-store`.
- `Authorization`/`Cookie`/`Proxy-Authorization`: кешируем только при `allow_credentials=True`; ключ уже содержит отпечаток.
- `Cache-Control: private`: кешируем при `allow_private=True` (локальный кеш приватный).

### Парсинг `Cache-Control`

Поддержать:

- `no-store`, `no-cache`, `private`, `public`
- `max-age`, `s-maxage` (для приватного кеша `s-maxage` игнорируется)
- `must-revalidate`, `proxy-revalidate`, `immutable`
- `stale-if-error`; `stale-while-revalidate` парсится, но в v1 не запускает фоновую ревалидацию
- request-директивы: `no-cache`, `no-store`, `max-age`, `max-stale`, `min-fresh`, `only-if-cached`; legacy `Pragma: no-cache` трактуется как `no-cache`

Свежесть:

- `initial_age = max(0, response_time - Date) + Age`; `current_age = initial_age + (now - response_time)`.
- `max-age` / `Expires - Date`.
- Эвристическая свежесть по `Last-Modified` — выключена по умолчанию.
- `no-cache` — всегда ревалидировать.
- `must-revalidate` — не отдавать stale при ошибке.

### Поток ревалидации

1. Найти вариант по базовому ключу и `Vary`.
2. Если свежий — вернуть с диска без сети.
3. Если stale:
   - создать копию `Request` с `If-None-Match` (из `ETag`) и/или `If-Modified-Since` (из `Last-Modified`), не мутируя исходный запрос (иначе условные заголовки утекут в редиректы/аутентификацию);
   - если пользователь уже передал `If-None-Match`/`If-Modified-Since`, не перезаписывать их; такой ответ можно не кешировать, чтобы не смешивать пользовательскую и кеш-ревалидацию;
   - отправить копию через нижележащий транспорт.
4. Если `304`:
   - закрыть/освободить сетевой ответ;
   - обновить метаданные безопасным набором заголовков (`Cache-Control`, `Date`, `Expires`, `ETag`, `Last-Modified`, `Vary`, `Age`, `Warning`, `Content-Location`);
   - не перезаписывать `Content-Length`, `Content-Encoding`, `Content-Type`, `Transfer-Encoding`;
   - `Set-Cookie` из `304` добавить только в возвращаемый ответ, не сохранять;
   - если `Vary` изменился — обновить метаданные и переиндексировать вариант; если пришёл `Vary: *` или `Cache-Control: no-store` — удалить запись;
   - если пришёл `Cache-Control: no-cache` — сохранить запись, но пометить её stale;
   - вернуть тело из кеша.
5. Если `200`/другой кешируемый статус — заменить запись и вернуть сетевой ответ с tee-потоком.
6. Если `5xx`/сетевая ошибка и разрешён `stale-if-error` — вернуть stale, выставив `Age` и `response.extensions["cache"]["stale"]=True`; `Warning` — опционально для совместимости (в RFC 9111 он не является обязательным).
7. Если `304`, но тело отсутствует/повреждено — удалить запись и повторить запрос без условий (один раз).

### Инвалидация

- После успешного `POST/PUT/PATCH/DELETE` удалять все варианты для URL запроса.
- Дополнительно инвалидировать `Location`/`Content-Location` в пределах того же origin.
- `Cache-Control: no-store` в запросе — обход кеша без удаления существующих записей; в ответе — не сохранять, а при ревалидации удалить существующую запись.

### Нормализация заголовков

При сохранении:

- удалить hop-by-hop: `Connection`, `Keep-Alive`, `Proxy-Authenticate`, `Proxy-Authorization`, `TE`, `Trailer`, `Transfer-Encoding`, `Upgrade`;
- удалить `Set-Cookie`/`Set-Cookie2` (по умолчанию);
- сохранять все остальные end-to-end заголовки, включая `Content-Encoding`, `Content-Type`, `ETag`, `Last-Modified`, `Cache-Control`, `Expires`, `Date`, `Vary`, `Content-Location`.

При отдаче:

- удалить `Transfer-Encoding`, выставить `Content-Length` по размеру тела;
- обновить `Age`;
- при stale выставить признак в `response.extensions["cache"]`; `Warning` — опционально.

## 8. Потоковое чтение

### Кеш-хит

`CachedFileStream(SyncByteStream)` / `AsyncCachedFileStream(AsyncByteStream)`:

- открывает body-файл при создании ответа;
- читает чанками (например, 64 KiB);
- `close()`/`aclose()` закрывает файл;
- тело не загружается в память.

### Кеш-промах

`CachingStream(SyncByteStream)` / `AsyncCachingStream(AsyncByteStream)`:

- оборачивает сетевой поток;
- при первом чанке создаёт временный body-файл;
- каждый чанк пишет на диск и сразу отдаёт потребителю;
- при нормальном исчерпании: `flush`/`fsync`, коммит метаданных, закрытие;
- при `close()` до исчерпания: удалить временный файл, **не коммитить**;
- при исключении/отмене: удалить временный файл, пробросить исключение;
- если ответ некешируемый — просто проксировать поток без записи;
- при превышении `max_entry_size` — прекратить запись, удалить temp, продолжить отдавать данные пользователю.

Это гарантирует: недочитанный ответ никогда не попадает в кеш и не виден другим запросам.

## 9. Интеграция с `Client` / `AsyncClient`

В `httpx/_client.py`:

- добавить `cache: Cache | None = None` в `BaseClient.__init__`, `Client.__init__`, `AsyncClient.__init__`;
- сохранить `self._cache` в `BaseClient`;
- в `Client.__init__` после создания `_transport` и `_mounts`:
  - если `cache` задан, обернуть `_transport` в `CacheTransport`;
  - обернуть каждый не-`None` транспорт в `_mounts`;
  - не оборачивать повторно, если транспорт уже `CacheTransport`;
- в `AsyncClient.__init__` — аналогично `AsyncCacheTransport`;
- `close()`/`aclose()` не закрывают `Cache` автоматически (кеш может быть общим); `Cache.close()` — no-op/очистка временных файлов;
- один `Cache` можно использовать одновременно в `Client` и `AsyncClient`; хранилище потокобезопасно;
- без `cache` поведение и типы транспортов не меняются, существующие тесты (`test_proxies.py` и др.) не ломаются.

Интеграционные точки:

- `httpx/_client.py:1001` — sync `_send_single_request`.
- `httpx/_client.py:1717` — async `_send_single_request`.
- `httpx/_client.py:688` / `1402` — создание транспортов.
- `httpx/_models.py:876` / `935` / `1037` — чтение и закрытие потоков.
- `httpx/_transports/base.py:14` / `65` — базовые транспорты.

## 10. Конкурентность, очистка, безопасность

- При инициализации `Cache` создаёт каталог с `0o700`, проверяет `namespace` и лимиты.
- Потокобезопасность: блокировки на уровне варианта; чтение без блокировки благодаря атомарному meta-коммиту.
- Процессобезопасность: файловые блокировки + атомарный `os.replace`.
- `Cache.prune(max_size=None, max_age=None)` — удаление просроченных, осиротевших body-файлов и LRU-эвикция.
- `Cache.clear()` — полная очистка.
- `max_size`, `max_entry_size`, `default_ttl` — защита от разрастания.
- При чтении всегда проверяется размер body; опционально (`verify_checksum=True`) — SHA-256.
- Права: директория `0o700`, файлы `0o600` (где поддерживается).
- Не хранить сырые `Authorization`, `Cookie`, `Set-Cookie`; `Vary`-значения — только хеши.
- Защита от symlink-атак: не следовать по ссылкам при записи, использовать `os.replace` в пределах директории.
- Логирование через `logging.getLogger("httpx.cache")`: hit/miss/revalidate/store/evict/error.
- Ошибки диска не прерывают запрос: кеш деградирует до pass-through.

## 11. Тесты

Unit:

- `_key.py`: стабильность ключа, нормализация URL, `Vary`, отпечатки credentials, `Vary: *`.
- `_policy.py`: парсинг `Cache-Control`, `Expires`, `Age`, `immutable`, `private`, `public`, `must-revalidate`, `stale-if-error`, `s-maxage` (игнор), request-директивы, `Pragma`.
- `_storage.py`: атомарный коммит, повреждённые meta/body, temp-файлы, блокировки, `prune`, `clear`, права, `verify_checksum`.
- `_streams.py`: полное чтение, частичное чтение, закрытие без чтения, исключения, async-варианты.

Интеграционные (sync + async):

- кеш-промах → сеть → полное чтение → кеш-хит без сети;
- частичное чтение + `close()` → запись не опубликована, следующий запрос идёт в сеть;
- `client.stream()` с полным и частичным чтением;
- `iter_raw` / `iter_bytes` / `iter_text` / `iter_lines` и async-аналоги;
- `ETag` → `304` → тело из кеша, заголовки обновлены;
- `Last-Modified` → `304`;
- пользовательские `If-None-Match`/`If-Modified-Since` не перезаписываются;
- `200` при ревалидации заменяет запись;
- `5xx` + `stale-if-error` → stale;
- `Cache-Control: no-store` / `no-cache` / `max-age=0`;
- `Vary: Accept-Encoding` → разные варианты;
- нормализация `Vary` (регистр, OWS, несколько значений);
- `Vary: *` → не кешируется;
- `304` с изменением `Vary` → переиндексация; `304` с `no-store` → удаление;
- разные `Cookie`/`Authorization` при общем namespace → разные записи;
- одинаковые credentials + namespace → переиспользование;
- ротация `Authorization`/`Cookie` → промах, а не смешивание;
- `POST` инвалидирует `GET`-запись, а также `Location`/`Content-Location`;
- `Range`/`206` не кешируются;
- `Set-Cookie` не сохраняется и не переигрывается;
- `Content-Encoding: gzip` корректно декодируется из кеша;
- chunked-ответ отдаётся с `Content-Length`;
- `Age` и признак stale на хите/stale; `Warning` — если поддерживаем;
- конкурентные запросы: нет частичных записей, single-flight не обязателен;
- `max_entry_size` / `max_size` / `prune` / `clear`;
- `only-if-cached` → `504` при промахе (если реализуем);
- Windows: файловые блокировки и права (skip на не-Windows);
- валидация `directory`/`namespace`/лимитов;
- два `Cache` с одним `directory` и без `namespace` не делят записи;
- в метаданных нет сырых `Cookie`/`Authorization`;
- один `Cache` одновременно в `Client` и `AsyncClient`.

Инструменты: `pytest`, `httpx.MockTransport` для детерминированных сценариев, существующая фикстура `server` для реального HTTP-стриминга, `@pytest.mark.anyio` для async.

## 12. Документация и релиз

- `docs/advanced/caching.md`: включение, namespace, безопасность, ограничения, примеры sync/async, streaming, revalidation.
- `docs/api.md`: раздел `Cache` и параметр `cache` в `Client`/`AsyncClient`.
- `docs/advanced/clients.md`: ссылка на кеширование.
- `mkdocs.yml`: пункт навигации.
- `CHANGELOG.md`: запись в `Added`.
- `httpx/__init__.py`: `Cache` (и, при необходимости, `CacheTransport`/`AsyncCacheTransport`) в `__all__` с корректной сортировкой.
- Проверка: `ruff`, `mypy`, `pytest`.

## 13. Порядок реализации

1. `_config.py`, `_key.py`, `_policy.py`, `_storage.py` + unit-тесты.
2. `_streams.py` + sync `CacheTransport` + тесты потоков и атомарности.
3. `AsyncCacheTransport` + `anyio`-обёртки + async-тесты.
4. Интеграция в `Client`/`AsyncClient`, изоляция сессий, тесты с `MockTransport`.
5. Ревалидация, `304`, инвалидация, stale-режимы.
6. GC, лимиты, права, защита от повреждений, конкурентные тесты.
7. Документация, changelog, финальный прогон линтеров и тестов.

## 14. Ограничения первой версии

- Кешируются только `GET`; `HEAD` — отдельным этапом.
- `206 Partial Content` и запросы с `Range` не кешируются.
- `stale-while-revalidate` не выполняет фоновую ревалидацию в v1.
- Нет шифрования на диске: конфиденциальность обеспечивается правами ФС и namespace/отпечатками; для чувствительных данных нужен отдельный защищённый каталог.
- При таймауте файловой блокировки single-flight деградирует до независимых запросов.
- Кешируются только `http`/`https`.
- Ответы с `Set-Cookie` кешируются без сохранения cookie; `response.cookies` у кеш-хита не будет содержать этих cookie.
- Ротация `Authorization`/`Cookie` приводит к промахам — это осознанный компромисс ради изоляции.

## 15. Вопросы для подтверждения

1. **Приватные/авторизованные ответы** кешировать по умолчанию? Рекомендую да, с `allow_credentials=True`, отпечатком credentials и явным `namespace`; иначе — только по opt-in.
2. **Namespace по умолчанию**: случайный (безопасно, но без персистентности) или стабильный `"default"` (персистентно, но требует дисциплины)? Рекомендую случайный + явный namespace для персистентности.
3. **`HEAD`** поддерживать сразу или отдельным этапом? Рекомендую отдельным этапом.
4. **`stale-if-error`** по умолчанию выключен? Рекомендую выключен.
5. **Публично экспортировать** `CacheTransport`/`AsyncCacheTransport` или только `Cache`? Рекомендую экспортировать все три.
6. **`only-if-cached`** и per-request overrides через `extensions` — нужны в первой версии или позже?
7. **`cache` как путь** (`Client(cache="...")`) — удобство или лишний риск неявного namespace? Рекомендую оставить только `Cache | None`.