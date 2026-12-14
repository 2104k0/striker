Проверил план по коду и внёс правки только в `/review/answer.md`. Ключевые исправления:

- Добавил обязательное изменение `HiArgs::sort`: возвращаемый `Box<dyn Iterator>` должен быть `+ Send`, иначе перемещение итератора в dispatcher-поток не скомпилируется.
- Уточнил оценку памяти: `O(window * максимальный вывод одного файла)`.
- Исправил формулировку про проверку `cancelled` dispatcher'ом.
- Убрал неиспользуемый импорт `Receiver` из псевдокода.
- Добавил риски про `Mutex<Receiver>` и особенность `--json --quiet`.

Итоговый план:

---

# Инженерный план: параллельный `--sort path` с сохранением порядка

## 1. Цель и границы

**Цель:** при `--sort path` (и, естественно, `--sortr path` / сортировках по времени) выполнять сам поиск параллельно, но выдавать результаты в том же порядке и формате, что сейчас. Обеспечить:

- корректный `--json` (begin/end/match/context/summary);
- backpressure при медленном stdout;
- досрочную остановку (`-q`, broken pipe) без зависаний;
- ограниченный объём памяти (окно in-flight файлов, а не весь вывод).

**Не входит в этот этап:** параллельный обход дерева для ascending `--sort path`. Обход остаётся однопоточным и потоковым (это ключ к ограниченной памяти). `--files --sort` остаётся однопоточным. Это можно расширить позже.

## 2. Как это работает сейчас

- `HiArgs::from_low_args` при `low.sort.is_some()` принудительно ставит `threads = 1` (`crates/core/flags/hiargs.rs:174`).
- `walk_builder` при сортировке делает `assert_eq!(1, self.threads)` и для ascending path включает `sort_by_file_name` (`hiargs.rs:933-938`).
- `run` выбирает `search` при `threads == 1`, иначе `search_parallel` (`crates/core/main.rs:85-93`).
- `search` использует `args.sort(unsorted)`; для ascending path итератор уже отсортирован обходом, для reverse/времени — собирает всё в `Vec` и сортирует (`hiargs.rs:784-837`).
- `search_parallel` использует `build_parallel()` и `BufferWriter`, порядок недетерминирован (`main.rs:164-241`).
- `Printer::get_mut()` уже даёт `&mut W` (`crates/core/search.rs:213-222`), а `termcolor::Buffer` — `Send`; это позволяет вынимать готовый буфер через `std::mem::replace` без изменений в `grep-printer`.

## 3. Архитектура

### 3.1. Поток данных

```
однопоточный sorted walk (потоковый)
        │  (seq, Haystack)
        ▼
   dispatcher ── bounded work channel ──► N workers
        ▲                                   │ (seq, Buffer, SearchResult)
        │ permit tokens                     ▼
   collector ◄──── bounded result channel ──┘
        │
        ▼
   BufferWriter → stdout (в порядке seq)
```

- **Dispatcher** владеет отсортированным итератором, присваивает монотонный `seq`, берёт «permit» из окна и отправляет работу.
- **Workers** клонируют `SearchWorker<Buffer>`, ищут файл, вынимают заполненный `Buffer` через `std::mem::replace(searcher.printer().get_mut(), bufwtr.buffer())` и отправляют `(seq, Buffer, SearchResult)`.
- **Collector** (главный поток) складывает результаты в `BTreeMap<u64, _>` и печатает строго по `next_seq` через `BufferWriter::print`. Это даёт тот же порядок, что и последовательный обход.
- **Окно (window)** ограничивает число файлов «в полёте»: dispatcher не может уйти вперёд больше чем на `window`. Память ограничена `O(window * максимальный вывод одного файла)`: каждый из не более чем `window` буферов соответствует выводу одного файла.

### 3.2. Backpressure

- `sync_channel(window)` для work и result.
- Отдельный канал permit-токенов: изначально `window` токенов; dispatcher берёт токен перед отправкой, collector возвращает токен после печати `seq`.
- Медленный stdout → collector блокируется на `BufferWriter::print` → result-канал заполняется → workers блокируются на `send` → work-канал заполняется → dispatcher блокируется на permit/send. Рост памяти прекращается.
- `window = threads.saturating_mul(4).clamp(64, 1024)` — компромисс между параллелизмом и памятью.

### 3.3. Досрочная остановка и отсутствие дедлоков

- `Arc<AtomicBool> cancelled`.
- Collector при broken pipe или `quit_after_match` ставит `cancelled`, выходит из цикла, **дропает `result_rx` и `permit_tx`**, затем join dispatcher/workers.
- **Важно:** workers не должны выходить, пока жив `work_tx`, иначе dispatcher может навсегда застрять на `work_tx.send` при полном канале. Поэтому worker-цикл:
  - всегда делает `work_rx.recv()`;
  - если `cancelled` или локальный `draining` — просто `continue` (дренирует очередь, не ищет);
  - при ошибке `result_tx.send` ставит `draining = true` и продолжает дренировать до закрытия `work_tx`.
- Dispatcher проверяет `cancelled` в начале каждой итерации (перед взятием permit и `send`); при закрытии `permit_tx` его `permit_rx.recv()` вернёт `Err`.
- При нормальном завершении dispatcher дропает `work_tx` → workers получают `Err` → дропают `result_tx` → collector получает `Err` и завершается.

### 3.4. `--json`

JSON-принтер пишет самодостаточные строки на файл (`begin`/`end`/`match`/`context`), поэтому per-file буфер и печать в порядке `seq` дают идентичный вывод. `file_separator` для JSON равен `None`, так что `BufferWriter` не добавит лишних разделителей. Summary (`--stats`) печатается после всех файлов.

### 3.5. `--stats` и формат

- Статистика агрегируется в collector **при печати** (в порядке вывода), а не при получении. Для `--stats` досрочная остановка отключена (`quit_after_match = stats.is_none() && quiet`), поэтому все файлы будут напечатаны.
- После всех файлов: `bufwtr.separator(None)`, записать `print_stats` в свежий `Buffer`, напечатать через `bufwtr.print`. Это повторяет текущий однопоточный формат (stats начинается с `\n`, без лишнего разделителя).
- Для `--json --stats` summary пишется тем же путём; `file_separator` и так `None`.

### 3.6. Разделители и формат

При `threads > 1` `printer_standard` не выставляет `separator_search` (`hiargs.rs:662`), а `BufferWriter` использует `file_separator`. Это уже эквивалентно однопоточному поведению:
- heading → пустая строка между файлами;
- context → context-separator между файлами;
- иначе → без разделителя.

Поэтому при переходе на параллельный путь формат не меняется.

## 4. Изменения по файлам

### `crates/core/flags/hiargs.rs`

1. Убрать `low.sort.is_some()` из условия `threads = 1`:
   ```rust
   let threads = if paths.is_one_file { 1 } else if ...;
   ```
2. Добавить аксессор:
   ```rust
   pub(crate) fn sort_mode(&self) -> Option<&SortMode> { self.sort.as_ref() }
   ```
3. В `walk_builder` убрать `assert_eq!(1, self.threads, "sorting implies single threaded")`; оставить установку `sort_by_file_name` для `!reverse && Path`. Обновить комментарий: сортировка обхода используется только потоковым `build()`, а не `build_parallel()`.
4. `printer_standard` не менять: при `threads > 1` разделители берёт `BufferWriter`.
5. **Обязательно:** `sort` сейчас возвращает `Box<dyn Iterator<Item = Haystack> + 'a>` без `Send` (`hiargs.rs:784-787`). Этот итератор в плане перемещается в dispatcher-поток, поэтому его нужно сделать `Send`:
   ```rust
   pub(crate) fn sort<'a, I>(
       &self,
       haystacks: I,
   ) -> Box<dyn Iterator<Item = Haystack> + Send + 'a>
   where
       I: Iterator<Item = Haystack> + Send + 'a,
   ```
   Все ветки это выдерживают: `Walk`/`FilterMap` и `Vec<Haystack>::IntoIter` являются `Send`, поскольку `Haystack` содержит `ignore::DirEntry`, который уже передаётся между потоками в `WalkParallel`. Без этого изменения псевдокод ниже не скомпилируется. Альтернатива — оставить dispatcher на главном потоке, а collector вынести в отдельный поток, но это требует другой структуры владения.

### `crates/core/main.rs`

1. Диспетчеризация в `run`:
   ```rust
   Mode::Search(mode) if args.threads() == 1 => search(&args, mode)?,
   Mode::Search(mode) if args.sort_mode().is_some() => search_parallel_sorted(&args, mode)?,
   Mode::Search(mode) => search_parallel(&args, mode)?,
   Mode::Files if args.threads() == 1 || args.sort_mode().is_some() => files(&args)?,
   Mode::Files => files_parallel(&args)?,
   ```
   `--files --sort` остаётся однопоточным; `--sort=none` идёт в обычный параллельный путь.
2. Добавить `search_parallel_sorted` (см. псевдокод ниже).
3. Обновить doc-комментарии `search_parallel`/`files_parallel`, убрав утверждение, что сортировка всегда отключает параллелизм.

Псевдокод `search_parallel_sorted`:

```rust
fn search_parallel_sorted(args: &HiArgs, mode: SearchMode) -> anyhow::Result<bool> {
    use std::{collections::BTreeMap, sync::{atomic::{AtomicBool, Ordering}, mpsc::sync_channel, Arc, Mutex}, thread};

    let started_at = std::time::Instant::now();
    let haystack_builder = args.haystack_builder();
    let unsorted = args.walk_builder()?.build()
        .filter_map(|r| haystack_builder.build_from_result(r));
    // Требует `sort` с `+ Send` (см. раздел 4, п. 5), т.к. итератор
    // перемещается в dispatcher-поток.
    let haystacks = args.sort(unsorted);

    let mut bufwtr = args.buffer_writer();
    let mut searcher = args.search_worker(
        args.matcher()?, args.searcher()?, args.printer(mode, bufwtr.buffer()),
    )?;

    let threads = args.threads();
    let window = threads.saturating_mul(4).clamp(64, 1024);
    let cancelled = Arc::new(AtomicBool::new(false));
    let searched = AtomicBool::new(false);
    let mut matched = false;
    let mut stats = args.stats();

    let (work_tx, work_rx) = sync_channel::<(u64, Haystack)>(window);
    let work_rx = Arc::new(Mutex::new(work_rx));
    let (result_tx, result_rx) = sync_channel::<(u64, termcolor::Buffer, SearchResult)>(window);
    let (permit_tx, permit_rx) = sync_channel::<()>(window);
    for _ in 0..window { permit_tx.send(()).unwrap(); }

    thread::scope(|scope| {
        let dispatcher = {
            let cancelled = Arc::clone(&cancelled);
            let searched = &searched;
            scope.spawn(move || {
                let mut seq = 0u64;
                for haystack in haystacks {
                    if cancelled.load(Ordering::SeqCst) { break; }
                    if permit_rx.recv().is_err() { break; }
                    searched.store(true, Ordering::SeqCst);
                    if work_tx.send((seq, haystack)).is_err() { break; }
                    seq += 1;
                }
            })
        };

        let mut workers = Vec::with_capacity(threads);
        for _ in 0..threads {
            let mut searcher = searcher.clone();
            let work_rx = Arc::clone(&work_rx);
            let result_tx = result_tx.clone();
            let cancelled = Arc::clone(&cancelled);
            let bufwtr = &bufwtr;
            workers.push(scope.spawn(move || {
                let mut draining = false;
                loop {
                    let (seq, haystack) = {
                        let rx = work_rx.lock().unwrap();
                        match rx.recv() { Ok(v) => v, Err(_) => break }
                    };
                    if draining || cancelled.load(Ordering::SeqCst) { continue; }
                    let result = match searcher.search(&haystack) {
                        Ok(r) => r,
                        Err(err) => {
                            err_message!("{}: {}", messages::stderr_path(haystack.path()).display(), err);
                            SearchResult::default()
                        }
                    };
                    let buf = std::mem::replace(searcher.printer().get_mut(), bufwtr.buffer());
                    if result_tx.send((seq, buf, result)).is_err() { draining = true; }
                }
            }));
        }
        drop(result_tx);

        let mut next_seq = 0u64;
        let mut pending = BTreeMap::new();
        let mut stop = false;
        while !stop {
            let (seq, buf, result) = match result_rx.recv() { Ok(v) => v, Err(_) => break };
            if result.has_match() {
                matched = true;
                if args.quit_after_match() {
                    cancelled.store(true, Ordering::SeqCst);
                    stop = true;
                }
            }
            pending.insert(seq, (buf, result));
            while let Some((buf, result)) = pending.remove(&next_seq) {
                if !buf.is_empty() {
                    if let Err(err) = bufwtr.print(&buf) {
                        if err.kind() == std::io::ErrorKind::BrokenPipe {
                            cancelled.store(true, Ordering::SeqCst);
                            stop = true;
                            break;
                        }
                        err_message!("{}", err);
                    }
                }
                if let Some(ref mut s) = stats {
                    if let Some(r) = result.stats() { *s += r; }
                }
                if result.has_match() {
                    matched = true;
                    if args.quit_after_match() {
                        cancelled.store(true, Ordering::SeqCst);
                        stop = true;
                        break;
                    }
                }
                let _ = permit_tx.send(());
                next_seq += 1;
            }
        }

        cancelled.store(true, Ordering::SeqCst);
        drop(result_rx);
        drop(permit_tx);
        let _ = dispatcher.join();
        for w in workers { let _ = w.join(); }
    });

    if args.has_implicit_path() && !searched.load(Ordering::SeqCst) {
        eprint_nothing_searched();
    }
    if let Some(ref stats) = stats {
        let mut wtr = bufwtr.buffer();
        let _ = print_stats(mode, stats, started_at, &mut wtr);
        bufwtr.separator(None);
        let _ = bufwtr.print(&wtr);
    }
    Ok(matched)
}
```

### `crates/core/search.rs`

Изменений не требуется: `Printer::get_mut()` уже есть, `SearchResult` доступен, `std::mem::replace` работает для `Standard`/`Summary`/`JSON`.

### `crates/ignore`

Изменений не требуется: используем потоковый `build()` и существующий `sort_by_file_name`.

## 5. Тесты

Добавить интеграционные тесты (в `tests/misc.rs` / `tests/feature.rs` / `tests/json.rs`):

1. **Порядок:** `--sort path -j2` == `--sort path -j1` на дереве с вложенными каталогами и несколькими корнями.
2. **`--json`:** `--sort path --json -j2` == `-j1` (сравнение сырых строк, не только распарсенных сообщений).
3. **`--stats`:** `--sort path --stats -j2` == `-j1` (включая отсутствие лишнего разделителя).
4. **Формат:** `--heading`, `-C1`, `--color=always`, `--null`, `--path-separator`, `--vimgrep`.
5. **Summary-режимы:** `-l`, `-c`, `--count-matches`, `-L`.
6. **Reverse/время:** `--sortr path -j2` == `-j1`; `--sort modified/accessed/created` (с учётом существующих sleep-тестов).
7. **Досрочная остановка:** `--sort path -q` при совпадении в «позднем» файле — код 0, без зависания.
8. **Broken pipe:** на Unix запустить `rg --sort path ... | head -n1` (или через `Command` с закрытием stdout) — код 0, без зависания.
9. **Медленный stdout / память:** unit-тест пайплайна с mock-writer, который блокирует после N байт; проверить, что число буферизованных файлов не превышает `window` (потребует вынести пайплайн в тестируемую функцию или добавить `#[cfg(test)]`-хук).
10. **`--files --sort`:** убедиться, что остаётся однопоточным и порядок не изменился.

## 6. Документация

- `crates/core/flags/defs.rs`:
  - `--sort`/`--sortr`: убрать «Always single-threaded» и «sorting results currently always forces ripgrep to abandon parallelism». Описать: ascending `path` — потоковый обход + параллельный поиск с сохранением порядка; reverse/время — сбор путей + параллельный поиск; `-j1` возвращает старое поведение.
  - `--sort-files`: аналогично.
- `GUIDE.md:1021-1022`: убрать «This disables parallelism».
- `FAQ.md:165-168`: обновить: `--sort path` больше не отключает параллелизм; обход остаётся однопоточным для ascending path.
- `CHANGELOG.md`: добавить запись в новый unreleased-раздел (или следующий релиз) о параллельном `--sort path` с сохранением порядка, `--json`, backpressure и early termination.

## 7. Риски и компромиссы

- **Обход остаётся однопоточным** для ascending `--sort path`. Если узкое место — обход, ускорение будет частичным. Альтернатива на будущее: параллельный обход + k-way merge отсортированных потоков (память O(ширина дерева), но существенно сложнее).
- **Память на файл:** окно ограничивает число файлов, но один файл с огромным выводом всё равно буферизуется целиком. При необходимости — byte-budget окно или spill-to-disk; в текущем плане это явно фиксируется как известное ограничение.
- **Статистика при broken pipe:** агрегируется только по напечатанным файлам; это осознанное решение для детерминизма. Для `--stats` early termination отключён, поэтому на обычный сценарий не влияет.
- **`--files --sort`** остаётся однопоточным; при желании тот же пайплайн можно адаптировать под `PathPrinter` отдельным этапом.
- **Множественные явные корни:** порядок остаётся «корни в порядке аргументов, внутри — лексикографически», как сейчас; это сохраняется за счёт использования того же walker.
- **`-j1`** полностью сохраняет старое поведение и не платит за пайплайн.
- **`Mutex<Receiver>`** сериализует получение work-элементов (мьютекс удерживается во время блокирующего `recv`). На фоне стоимости поиска это обычно незаметно; при необходимости можно заменить на `crossbeam-channel` (уже используется в dev-deps `ignore`) или на общую очередь с `Condvar`.
- **`--json --quiet`**: в текущем коде quiet-режим выбирает `Summary`, а не JSON-принтер (`hiargs.rs:585-610`), поэтому per-file JSON-буферы в этом сочетании не используются; summary при `--stats` по-прежнему печатается как JSON, т.к. `print_stats` смотрит на `SearchMode::JSON`.

## 8. Порядок реализации

1. Убрать принудительный `threads = 1` для сортировки; добавить `sort_mode()`; поправить `walk_builder`.
2. Реализовать `search_parallel_sorted` с окном, dispatcher/workers/collector и корректным shutdown.
3. Подключить диспетчеризацию в `run`; оставить `--files --sort` однопоточным.
4. Прогнать существующие тесты (`cargo test`), затем добавить новые тесты порядка/JSON/stats/early-stop/broken-pipe.
5. Обновить документацию и CHANGELOG.
6. Проверить `cargo fmt`, `cargo clippy`, `cargo test` (включая `--features pcre2`, если принято в проекте).