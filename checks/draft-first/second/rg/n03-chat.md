Проверил план по коду и внёс правки в `/review/answer.md`. Основные исправления:

- уточнил, что `--sort path` — это порядок обхода с сортировкой внутри каталогов, а не глобальная сортировка;
- исправил утверждение об ошибках: `-j1` **печатает** частичный вывод, поэтому для совпадения с `-j1` буфер нужно сохранять и печатать до сообщения об ошибке;
- уточнил компенсацию `bytes_printed`: только для успешных результатов, но `printed_before` обновляется и для частичного буфера при ошибке;
- исправил псевдокод producer'а: `args.walk_builder()?` нужно вызывать до `thread::scope`, иначе `?` не пробросить;
- убрал несуществующий `args.sort().is_none()`, заменил на `!args.is_sorted()`;
- добавил проверку `--threads 0`/`RIPGREP_THREADS=0`, `Send` для `Haystack`, flush у `BufferWriter::print()`;
- уточнил диаграмму: очередь работы ограничена permits, а не сама по себе.

Итоговый план:

---

# Инженерный план: параллельный `--sort path` с сохранением порядка

## 1. Цель и границы

Нужно, чтобы при `--sort path` поиск файлов выполнялся параллельно, но stdout был **байт-в-байт** таким же, как сейчас в однопоточном режиме:

- тот же порядок файлов;
- тот же формат `Standard`, `Summary` и `--json`;
- корректная работа при медленном stdout;
- досрочная остановка (`--quiet`, broken pipe) без неограниченного роста памяти.

В scope входит `Mode::Search` с `SortModeKind::Path` (включая `--sortr path`).  
Вне scope: `--files`, сортировки по времени (`modified/accessed/created`) — они остаются однопоточными. Это можно расширить позже.

---

## 2. Что происходит сейчас

Ключевые места:

- `crates/core/flags/hiargs.rs:172-191` — при любом `--sort` принудительно ставится `threads = 1`.
- `crates/core/flags/hiargs.rs:896-940` — `walk_builder()`:
  - для `--sort path` без reverse включает `sort_by_file_name`;
  - содержит `assert_eq!(1, self.threads, "sorting implies single threaded")`.
- `crates/core/flags/hiargs.rs:772-837` — `sort()`:
  - для `path` без reverse возвращает итератор как есть, потому что порядок уже задан обходом;
  - для `path` reverse и timestamp-сортировок собирает всё в `Vec` и сортирует.
- `crates/core/main.rs:107-155` — однопоточный `search()`: `args.sort(...)`, затем последовательный обход.
- `crates/core/main.rs:164-241` — параллельный `search_parallel()`: `build_parallel()`, у каждого потока свой `SearchWorker` и `Buffer`, запись через `BufferWriter` в произвольном порядке.
- `crates/core/flags/hiargs.rs:627-666` — `printer_standard()`: при `threads == 1` разделитель между файлами печатает сам принтер, иначе — `BufferWriter`.
- `crates/printer/src/json.rs:834-871` — JSON печатает `begin/end` на каждый файл, поэтому порядок буферов = порядок JSON-сообщений.

Важная деталь: порядок `--sort path` — это **порядок обхода с сортировкой внутри каждого каталога**, а не глобальная лексикографическая сортировка путей. Например, `a/b` идёт раньше `a+`, хотя `+` меньше `/`. Это зафиксировано в `crates/core/flags/defs.rs:6697-6701`. Поэтому нельзя просто отсортировать все пути глобально — нужно сохранить текущий порядок обхода.

---

## 3. Предлагаемая архитектура

Оставляем **однопоточный отсортированный обход** как producer, а параллелим сам поиск. Это единственный простой способ гарантировать текущий порядок.

```
sorted Walk (1 thread)
        │  (seq, Haystack)
        ▼
work queue (bounded by permits)  ──►  N worker threads
        ▲                                  │
        │                                  │ (seq, Buffer | Error)
   permits (window W)                      ▼
        └──────────────────────────  writer thread
                                       │ BTreeMap<seq, outcome>
                                       ▼
                                 BufferWriter → stdout
```

Свойства:

- `seq` присваивается в порядке `args.sort(...)`, начиная с 0.
- Writer пишет только `seq == next_seq`, недополученные результаты держит в `BTreeMap`.
- Количество «в полёте» файлов ограничено окном `W` (permits). Поэтому `BTreeMap` не растёт бесконечно.
- Медленный stdout блокирует writer → исчерпываются permits → блокируется producer → worker'ы не могут взять новую работу. Память ограничена `O(W × размер вывода одного файла)`.
- Broken pipe: writer выставляет `quit`, роняет receiver'ы; worker'ы и producer завершаются.
- `--quiet`: worker выставляет `quit` после первого «матча»; вывод и так подавлен, поэтому порядок не страдает.

---

## 4. Изменения по файлам

### 4.1 `crates/core/flags/hiargs.rs`

1. **Логика потоков** (`from_low_args`, строки 172-191).

   Сейчас:
   ```rust
   let threads = if low.sort.is_some() || paths.is_one_file { 1 } ...
   ```

   Предлагается:
   ```rust
   let sort_forces_single = low.sort.as_ref().is_some_and(|sort| {
       !matches!(sort.kind, SortModeKind::Path)
           || matches!(low.mode, Mode::Files)
   });
   let threads = if sort_forces_single || paths.is_one_file {
       1
   } else if let Some(threads) = low.threads {
       ...
   } else if let Some(threads) = env_threads {
       ...
   } else {
       default_thread_count()
   };
   ```

   Итог:
   - `Search + --sort path` → параллельно;
   - `Search + --sortr path` → параллельно;
   - `Search + --sort modified/accessed/created` → 1 поток;
   - `Files + любой --sort` → 1 поток (чтобы не сломать `--files --sort path`);
   - `paths.is_one_file` → 1 поток, как сейчас.

   `--threads 0` уже нормализуется в `None` в парсере (`defs.rs:7115-7116`), а `RIPGREP_THREADS=0` — в `None` в `threads_from_env()` (`hiargs.rs:1383`), поэтому `HiArgs::threads()` не бывает нулём и `search_parallel_sorted()` может безопасно использовать его как число worker'ов.

2. **`walk_builder()`** (строки 896-940).

   Убрать `assert_eq!(1, self.threads, ...)`. Оставить только:
   ```rust
   if let Some(ref sort) = self.sort {
       if !sort.reverse && matches!(sort.kind, SortModeKind::Path) {
           builder.sort_by_file_name(|a, b| a.cmp(b));
       }
   }
   ```
   Для отсортированного параллельного поиска будет использоваться `build()` (однопоточный обход), а не `build_parallel()`, поэтому `threads` в `WalkBuilder` не влияет.

3. **Добавить accessor'ы**:
   ```rust
   pub(crate) fn is_sorted(&self) -> bool {
       self.sort.is_some()
   }

   pub(crate) fn file_separator(&self) -> Option<&[u8]> {
       self.file_separator.as_deref()
   }
   ```
   `file_separator()` нужен writer'у для компенсации `bytes_printed` (см. п. 5.3).

### 4.2 `crates/core/main.rs`

1. **Диспетчеризация** в `run()` (строки 85-93):
   ```rust
   Mode::Search(mode) if !args.matches_possible() => false,
   Mode::Search(mode) if args.threads() == 1 => search(&args, mode)?,
   Mode::Search(mode) if args.is_sorted() => search_parallel_sorted(&args, mode)?,
   Mode::Search(mode) => search_parallel(&args, mode)?,
   Mode::Files if args.threads() == 1 => files(&args)?,
   Mode::Files => files_parallel(&args)?,
   ```
   При `--sort path -j1` по-прежнему используется старый `search()`, поэтому поведение не меняется.

2. **Новая функция `search_parallel_sorted()`**.

   Основные элементы:

   - `started_at`, `haystack_builder`, `bufwtr`, `stats`, `matched`, `searched`, `quit`.
   - Базовый `searcher = args.search_worker(args.matcher()?, args.searcher()?, args.printer(mode, bufwtr.buffer()))?`.
   - Окно `W = max(args.threads() * 2, 16)`.
   - Permit-канал:
     ```rust
     let (permit_tx, permit_rx) = mpsc::sync_channel::<()>(W);
     for _ in 0..W { permit_tx.send(()).unwrap(); }
     ```
   - `work_tx/work_rx` — `mpsc::channel::<(usize, Haystack)>()`. `Haystack` уже передаётся между потоками в текущем `build_parallel`, поэтому он `Send`.
   - `result_tx/result_rx` — `mpsc::channel::<(usize, Outcome)>()`.
   - `Outcome`:
     ```rust
     struct Outcome {
         buffer: termcolor::Buffer,
         error: Option<(PathBuf, std::io::Error)>,
     }
     ```
   - `std::thread::scope`:
     - **writer thread**:
       - `next = 0`, `pending: BTreeMap<usize, Outcome>`, `printed_before = false`.
       - `while let Ok((seq, outcome)) = result_rx.recv()`:
         - вставить в `pending`;
         - пока есть `pending.remove(&next)`:
           - если `quit` — выйти;
           - если буфер не пуст:
             - для `Ok` и `printed_before == true` добавить `sep.len() + 1` к `stats.bytes_printed` (см. п. 5.3);
             - `bufwtr.print(&buffer)`;
             - при `BrokenPipe` — `quit = true`, выйти;
             - `printed_before = true`;
           - если есть `error` — `err_message!` (после частичного буфера, см. п. 5.4);
           - `next += 1`;
           - вернуть permit: `permit_tx.send(()).ok()`.
     - **worker threads** (по `args.threads()`):
       - клонировать `searcher`;
       - брать работу из `work_rx` (см. ниже про `Mutex<Receiver>`);
       - `searched.store(true)`;
       - `searcher.printer().get_mut().clear()`;
       - `searcher.search(&haystack)`;
       - при `Ok`: обновить `matched`, `stats`; забрать буфер через `mem::replace(..., bufwtr.buffer())`;
       - при `Err`: сохранить частичный буфер (см. п. 5.4) и сформировать `Outcome` с ошибкой;
       - отправить `(seq, outcome)` в `result_tx`;
       - если `matched && quit_after_match` — `quit = true`.
     - **producer (текущий поток)**:
       Важно: `args.walk_builder()?` может вернуть ошибку, а замыкание
       `thread::scope` не умеет пробрасывать `?` наружу. Поэтому итератор
       нужно построить **до** `thread::scope` и переместить в замыкание.
       Сам итератор не обязан быть `Send`, потому что producer выполняется
       в текущем потоке, а не в spawn'нутом:
       ```rust
       let unsorted = args.walk_builder()?.build()
           .filter_map(|r| haystack_builder.build_from_result(r));
       let haystacks = args.sort(unsorted);
       thread::scope(|scope| {
           // ... writer и worker'ы ...
           for (seq, haystack) in haystacks.enumerate() {
               if quit.load(Ordering::SeqCst) { break; }
               if permit_rx.recv().is_err() { break; }
               if work_tx.send((seq, haystack)).is_err() { break; }
           }
           drop(work_tx);
       });
       ```
   - После `thread::scope`:
     - `eprint_nothing_searched()` при необходимости;
     - печать статистики через `args.stdout()` (а не через `bufwtr.print`), чтобы формат совпал с текущим однопоточным `--sort path` (без лишнего разделителя перед stats). Это безопасно по порядку, только если `BufferWriter::print()` флашит stdout; это нужно проверить/явно обеспечить (см. п. 5.2);
     - вернуть `matched`.

   **Раздача работы нескольким worker'ам.** `std::sync::mpsc::Receiver` не `Sync`. Варианты:
   - обернуть в `Mutex<Receiver>` и держать lock только на время `recv()` — просто, но сериализует ожидание;
   - сделать `Mutex<VecDeque<(usize, Haystack)>> + Condvar` — чуть больше кода, но без блокировки на `recv`;
   - добавить `crossbeam-channel` в зависимости core — даёт multi-consumer, но это новая зависимость.

   Рекомендую `Mutex<Receiver>` на первом этапе: поиск всё равно параллельный, а `recv()` под lock — короткая операция. Если профилирование покажет проблему, заменить на `VecDeque + Condvar`.

3. **`search_parallel()`** оставить для несортированного случая. Добавить `debug_assert!(!args.is_sorted())`, чтобы случайно не вызвать `build_parallel()` с сортировкой. (Метод `args.sort(...)` уже занят сортировкой итератора, поэтому используем `is_sorted()`.)

### 4.3 `crates/core/search.rs`

Изменений не требуется: `SearchWorker`, `Printer`, `SearchResult` уже `pub(crate)` и клонируются. `SearchWorker::search()` уже возвращает `SearchResult` с `has_match()` и `stats()`.

### 4.4 `crates/printer/*`

Изменений не требуется:
- `Standard`/`Summary`/`JSON` уже умеют писать в произвольный `W`;
- JSON `begin/end` уже per-file;
- `Stats::add_bytes_printed()` уже публичный (`crates/printer/src/stats.rs:91-94`).

---

## 5. Сохранение порядка и формата

### 5.1 Порядок

- Producer использует ровно тот же путь, что и текущий однопоточный `search()`:
  ```rust
  args.walk_builder()?.build()
      .filter_map(...)
  args.sort(...)
  ```
- Для `--sort path` (ascending) `args.sort()` возвращает итератор обхода как есть, а `walk_builder()` уже включает `sort_by_file_name`. Значит, порядок остаётся «по каталогам», как сейчас.
- Для `--sortr path` `args.sort()` собирает и глобально сортирует в обратном порядке — как сейчас.
- `seq` присваивается в этом порядке; writer пишет строго по `seq`.

### 5.2 Разделители между файлами

- При `threads > 1` `printer_standard()` не устанавливает `separator_search`, поэтому разделители печатает `BufferWriter`.
- Writer вызывает `bufwtr.print()` в порядке `seq`, поэтому разделители идут в правильных местах.
- `BufferWriter::print()` пропускает пустые буферы, поэтому файлы без вывода не создают лишних разделителей.
- Для `--json` `file_separator` равен `None`, поэтому разделителей нет.
- Нужно убедиться, что `BufferWriter::print()` флашит stdout (в termcolor 1.4 это так). Если нет — явно флашить перед печатью финальной статистики, иначе stats могут оказаться раньше буферизованного вывода.

### 5.3 `--stats` и `bytes_printed`

Есть тонкость: в однопоточном режиме разделитель печатает сам принтер, и его байты входят в `bytes_printed`. В параллельном режиме разделитель печатает `BufferWriter`, и эти байты не входят в per-file stats. Чтобы `--stats` совпадал с текущим `--sort path`:

- writer отслеживает `printed_before` (был ли уже напечатан хотя бы один непустой буфер);
- для **успешного** результата (`Ok`), если буфер не пуст и `printed_before == true`, writer добавляет к агрегированным stats `sep.len() + 1` байт (разделитель + перевод строки);
- для результата с ошибкой (`Err`) частичный буфер печатается, но байты разделителя в stats **не** добавляются, потому что в `-j1` статистика этого файла не агрегируется;
- после печати любого непустого буфера (успешного или частичного при ошибке) `printed_before = true`;
- `sep` берётся из `args.file_separator()`.

Это не влияет на JSON (`file_separator == None`) и на summary-режимы (там `file_separator == None`).

### 5.4 Ошибки

- Ошибки поиска из worker'ов отправляются в writer и печатаются в порядке `seq`, чтобы stderr не перемешивался.
- Ошибки обхода (`build_from_result`) возникают в producer'е и печатаются в порядке обхода, как сейчас.
- Важно: текущий однопоточный `--sort path` **печатает частичный вывод** при ошибке. В `search()` принтер пишет напрямую в `args.stdout()`, поэтому всё, что успело вывестись до `Err`, уже находится в stdout; ветка `Err` лишь печатает сообщение об ошибке и делает `continue`, не откатывая уже выведенное. Текущий параллельный режим тоже печатает частичный буфер (issue #3382), но в другом порядке: сначала `err_message!`, затем `bufwtr.print`.
- Рекомендация для `--sort path`: сохранять частичный буфер и печатать его **до** сообщения об ошибке, чтобы относительный порядок совпал с однопоточным `-j1` (сначала частичный stdout, затем stderr). Если важнее совпадение с текущим параллельным режимом, можно печатать ошибку до буфера — это нужно зафиксировать как решение.
- При ошибке статистика файла не агрегируется (как и в `-j1`), поэтому байты частичного буфера и его разделителя не должны добавляться в `bytes_printed` (см. п. 5.3). При этом флаг `printed_before` всё равно нужно обновить, если частичный буфер непуст: следующий успешный файл должен получить разделитель, как в `-j1`.

---

## 6. Память, backpressure и досрочная остановка

### 6.1 Ограничение памяти

- Permit-канал на `W` токенов ограничивает число файлов, отправленных, но ещё не записанных.
- `pending` в writer'е не может превысить `W`.
- Work queue и result queue можно делать неограниченными: permits всё равно ограничивают объём.
- Память: `O(W × размер вывода одного файла)`. Размер вывода одного файла ограничен размером файла/числом совпадений; это неизбежно и в текущем параллельном режиме.
- Опционально: пул пустых `termcolor::Buffer`, чтобы не аллоцировать `Vec` на каждый файл. Writer после печати очищает буфер и возвращает его worker'ам через канал. Это оптимизация, не обязательная для корректности.

### 6.2 Медленный stdout

- Writer блокируется на `bufwtr.print()`.
- Permits не возвращаются, producer блокируется на `permit_rx.recv()`.
- Worker'ы заканчивают текущую работу и блокируются на получении новой.
- Рост памяти прекращается.

### 6.3 Досрочная остановка

- `--quiet`: worker после `search()` проверяет `matched && quit_after_match`, выставляет `quit`. Напомним, что `quit_after_match` включается только при `--quiet` без `--stats` (`hiargs.rs:171`), поэтому при `--stats` поиск всегда идёт до конца.
- Producer проверяет `quit` перед каждым `permit_rx.recv()` и `work_tx.send()`.
- Writer проверяет `quit` перед записью.
- Broken pipe: writer выставляет `quit`, выходит; `result_rx` и `permit_tx` дропаются; worker'ы и producer получают ошибки каналов и завершаются.
- Важно: writer не должен переставать читать `result_rx`, пока не принял решение о выходе, иначе возможен deadlock с worker'ами, которые ждут освобождения permits. Схема с permits и неограниченным `result_rx` этого избегает.

---

## 7. Тестирование

### 7.1 Интеграционные тесты

Добавить в `tests/misc.rs` или новый `tests/sort.rs`:

1. **Базовый порядок**:
   - дерево с вложенными каталогами и «неудобными» именами (`a`, `a.txt`, `a/b`, `a+`);
   - сравнить `rg --sort path -j1` и `rg --sort path -j4` байт-в-байт.
2. **Режимы поиска**:
   - `--json`, `-l`, `-c`, `--count-matches`, `--files-without-match`;
   - `--heading`, `--no-heading`, `-C1`, `--context-separator`;
   - `--vimgrep`, `--column`, `--byte-offset`, `-o`, `-r`, `--trim`, `--max-columns`;
   - `--stats` (сравнить все поля, кроме времени).
3. **Reverse**:
   - `--sortr path -j1` vs `-j4`.
4. **Регрессии**:
   - существующие `sort_files`, `sort_accessed`, `sortr_accessed` в `tests/misc.rs:1228-1250`;
   - `--files --sort path` должен остаться отсортированным и однопоточным.
5. **JSON**:
   - несколько файлов, несколько match/context;
   - проверить, что последовательность `begin/match/end` идёт по файлам в ожидаемом порядке;
   - `--json --stats` — summary в конце.
6. **Досрочная остановка**:
   - `--sort path -q` с совпадением в первом файле и большим вторым файлом;
   - проверить exit code и отсутствие вывода.
7. **Ошибки**:
   - файл, который не читается, между двумя нормальными;
   - проверить, что stderr и stdout не перемешиваются и порядок ошибок соответствует порядку файлов;
   - проверить, что частичный вывод до ошибки сохраняется и идёт до сообщения об ошибке (как в `-j1`).

### 7.2 Тест на медленный stdout / bounded memory

Интеграционно сложно измерить память. Варианты:

- unit-тест на writer/reorder-буфер с mock-writer'ом, который блокируется;
- проверить, что при блокировке writer'а число принятых результатов не превышает `W`;
- либо вынести pipeline в отдельный модуль с тестируемым API.

### 7.3 Существующие тесты

Обязательно прогнать:
- `cargo test`;
- `cargo test --features pcre2`;
- тесты `tests/json.rs`, `tests/feature.rs`, `tests/misc.rs`, `tests/regression.rs`.

---

## 8. Документация

Обновить:

- `crates/core/flags/defs.rs:6697-6721` — убрать «Always single-threaded» и «sorting results currently always forces ripgrep to abandon parallelism»; описать, что `--sort path` сохраняет порядок и параллелит поиск.
- `FAQ.md:154-171` — раздел «How can I get results in a consistent order?».
- `GUIDE.md:1021-1022` — убрать «This disables parallelism».
- `CHANGELOG.md` — добавить enhancement в раздел текущей версии.
- При необходимости — `--threads` docs, если там упоминается сортировка.

---

## 9. Порядок реализации

1. Изменить `from_low_args` и `walk_builder` в `hiargs.rs`; добавить accessor'ы.
2. Добавить `search_parallel_sorted()` в `main.rs` с permit-каналом, worker'ами и writer'ом.
3. Подключить диспетчеризацию в `run()`.
4. Реализовать компенсацию `bytes_printed` и порядок ошибок.
5. Добавить тесты (сначала сравнение `-j1` vs `-jN`).
6. Обновить документацию.
7. Прогнать `cargo test`, `cargo test --features pcre2`, проверить на большом репозитории с медленным stdout (`rg ... | pv -L ...`).

---

## 10. Критерии приёмки

- `rg --sort path -jN` даёт байт-в-байт тот же stdout, что `rg --sort path -j1`, для:
  - `Standard`, `Summary`, `--json`;
  - `--heading`, контекста, `--stats`, `--vimgrep`, `-o`, `-r`;
  - `--sortr path`.
- `--files --sort path` не изменился.
- При медленном stdout память не растёт неограниченно.
- `--quiet` и broken pipe завершают работу без deadlock.
- Существующие тесты проходят.

---

## 11. Открытые вопросы / решения, которые стоит подтвердить

1. **Частичный буфер и порядок ошибки.** `-j1` печатает частичный вывод, затем сообщение об ошибке. Текущий параллельный режим печатает ошибку, затем буфер. Для `--sort path` предлагаю сохранять буфер и печатать его до ошибки, чтобы совпасть с `-j1`. Подтвердить, что нужен именно такой порядок, а не как в текущем параллельном режиме.
2. **Scope.** Оставляем `--files` и timestamp-сортировки однопоточными? Или нужно параллелить и их?
3. **`bytes_printed` в `--stats`.** Компенсировать байты разделителей, чтобы статистика совпадала с `-j1`, или допустить небольшое расхождение?
4. **Зависимость.** Использовать `Mutex<Receiver>` (без новых зависимостей) или добавить `crossbeam-channel` для более эффективной раздачи работы?