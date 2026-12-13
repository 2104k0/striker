# Две проверки на неизменённых версиях контрольных проектов

Это тесты исходных контрактов, **не** реализации функций из планов и не замеры ускорения. Они не передаются модели и не добавляют балл к [рубрике ripgrep](rg/rubric.md) или [рубрике HTTPX](httpx/rubric.md). Команды выполнять из этого каталога на Linux без `python -O`, с доверенными чистыми checkout. В измерении доступ к сети был закрыт.

## ripgrep: нельзя заменить обход сортировкой полных имён

[Проба](rg/contract_probe.py) запускает **собранный из [3e85c6c](https://github.com/BurntSushi/ripgrep/tree/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f)** бинарник, а не системный `rg`. Команды (зависимости уже в кеше Cargo или предоставлены через vendor):

```sh
(cd "$RG" && CARGO_PROFILE_DEV_DEBUG=0 cargo build --locked --offline --bin rg -j 2)
python3 -B rg/contract_probe.py "$RG/target/debug/rg"
```

Rust 1.96.0, ripgrep 16.0.0 (rev 3e85c6c148), стандартный набор функций. Вход: `hit second first first/a+` с `--no-config --sort path`. В `first/none` совпадения нет.

* И с `-j1`, и с `-j4` получены **second/y, first/a/b, first/a+, first/a+**. Сохраняются порядок аргументов, порядок соседей внутри каталога (директория `a` перед `a+`) и повтор одного файла. Сортировка полных строк поставила бы `a+` раньше `a/b`. [Настройка обхода](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/core/flags/hiargs.rs#L929-L939).
* Байты `--heading --color=never` совпадают с ожидаемыми, включая пустые строки. Для JSON после удаления **только** времени совпадают события, пути, смещения и счётчики. Четыре группы begin/match/end и одна summary, 5 поисков, 4 совпадения, прочитано 23 байта. При `--quiet --json` только summary, **всё ещё 5 поисков**. [Почему quiet не всегда останавливает поиск](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/core/flags/hiargs.rs#L699-L709).
* Если закрыть читающий конец трубы **до** запуска, stderr пуст, здесь `--line-buffered` вернул **1**, `--block-buffered` и `--quiet` — **0**. При ошибке до возврата первого результата [цикл может не успеть отметить совпадение](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/core/main.rs#L124-L154). Это не универсальный код выхода для любой трубы.

На данной версии оба значения `-j` ведут к [последовательному поиску с сортировкой](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/core/flags/hiargs.rs#L171-L191). Тест даёт эталон вывода и статуса, но не проверяет ограничение памяти, отмену или перекрытие потоков будущей реализации.

## HTTPX: длина совпала, но поток не завершён

[Проба](httpx/contract_probe.py) импортирует код из [e347fb5](https://github.com/encode/httpx/tree/e347fb5e93b91f7cf63a575f595f33db8d90fe20), сверяет хеши трёх файлов и использует обе формы `client.stream` с настоящим MockTransport и управляемым источником байтов. Нужен Python с обычными зависимостями HTTPX; использован 3.12. Сетевых запросов нет.

```sh
python3 -B -I httpx/contract_probe.py "$HTTPX"
```

Для Client и AsyncClient результаты одинаковые. Тело `AB`, Content-Length: 2. Событие EOF выставляет сам источник, **только** когда его итератор дошёл до нормального завершения.

| Сценарий | Прочитано | Последовательность |
| --- | ---: | --- |
| Прервали после первого блока | 1 | A, close |
| Забрали оба блока, не запросили следующий | 2 | A, B, close |
| На следующем шаге источник выбросил ReadError | 2 | A, B, close |
| Вычитали до конца без ошибки | 2 | A, B, EOF, close |

Во всех восьми запусках `is_stream_consumed` уже истинно **до первой порции**, а после выхода из контекста `is_closed` истинно и close вызван один раз. Значит, ни пара флагов, ни совпадение длины, ни их сочетание не разрешают публикацию кеша. Нужен отдельный сигнал успешного исчерпания итератора: [iter_raw](https://github.com/encode/httpx/blob/e347fb5e93b91f7cf63a575f595f33db8d90fe20/httpx/_models.py#L935-L972), [aiter_raw](https://github.com/encode/httpx/blob/e347fb5e93b91f7cf63a575f595f33db8d90fe20/httpx/_models.py#L1037-L1077). Проверяли именно сырые байты. Тест не доказывает корректность декодирования, атомарность замены файлов или изоляцию пользователей.
