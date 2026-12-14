# Инженерный план: нативный retry в pytest

Код не менялся. Ниже план реализации в текущем репозитории (`pytest`).

## 1. Ключевые решения

- Повторяем **только падения фазы `call`**. Ошибки `setup`/`teardown` не повторяем и всегда отдаём в отчётах — это закрывает требование «не прятать ошибки подготовки и очистки».
- Между попытками сносим **только item-узел** (function-scoped фикстуры и finalizers теста). Коллекторы `class/module/package/session` остаются в `SetupState.stack`, поэтому общие фикстуры не пересоздаются.
- Наружу (terminal, JUnit XML, `--last-failed`, `--stepwise`, `--maxfail`) уходят **только отчёты финальной попытки**. История попыток — дополнительное сериализуемое поле отчёта.
- `runtestprotocol()` остаётся одноразовым публичным примитивом для совместимости с `pytest-rerunfailures` и тестами. Retry-оркестрация добавляется в `pytest_runtest_protocol()`.
- По умолчанию retry выключен (`--retries=0`), поведение без флага не меняется.

## 2. Точки изменения

| Файл | Что меняется |
|---|---|
| `src/_pytest/retry.py` (новый) | опции, маркер, политика retry, модель истории, terminal-summary |
| `src/_pytest/runner.py` | `pytest_runtest_protocol`, `runtestprotocol`, `call_and_report`, `SetupState`, `pytest_runtest_teardown` |
| `src/_pytest/reports.py` | сериализация истории попыток |
| `src/_pytest/terminal.py` | суффикс «retried N times», секция истории |
| `src/_pytest/junitxml.py` | properties с историей попыток |
| `src/_pytest/subtests.py` | подавление промежуточных subtest-отчётов |
| `doc/en/how-to/`, `changelog/` | документация и changelog |

## 3. Детальный план

### 3.1. Опции и маркер

В `retry.py`:

- `--retries N` (int, default `0`) — глобальное число повторов.
- `--retry-delay SECONDS` (float, default `0`) — пауза между попытками.
- ini-опции `retries` и `retry_delay` для конфигурации.
- Маркер `@pytest.mark.retries(N)` — переопределяет глобальное значение для теста; `@pytest.mark.no_retries` — принудительно отключает.
- Валидация: отрицательные значения — ошибка конфигурации.

Политика:

```python
def get_retry_count(item) -> int: ...
def should_retry(item, attempt_reports, attempt_no, max_attempts) -> bool: ...
```

`should_retry` возвращает `True` только если:

- попытки ещё остались;
- `setup` прошёл;
- `call` упал;
- `teardown` прошёл;
- нет `wasxfail`, `skipped`, `KeyboardInterrupt`/`Exit`/`SystemExit`;
- `session.shouldfail`/`shouldstop` не выставлены.

### 3.2. Модель истории попыток

В `retry.py` — сериализуемые структуры (лучше обычные `dict`, чтобы не ломать xdist-сериализацию):

```python
{
    "attempt": 1,
    "phases": [
        {"when": "setup", "outcome": "passed", "duration": 0.01},
        {"when": "call", "outcome": "failed", "duration": 0.02,
         "longrepr": "..."},
        {"when": "teardown", "outcome": "passed", "duration": 0.01},
    ],
    "captured": [("Captured stdout call", "...")],
}
```

На финальные `TestReport` добавляются атрибуты через существующий `**extra`:

- `attempt` — номер финальной попытки;
- `max_attempts` — всего попыток;
- `attempt_history` — список предыдущих попыток;
- `retries` — `len(attempt_history)`.

В `reports.py`:

- `_report_to_json()` уже копирует `__dict__`, поэтому история должна быть списком примитивов;
- при необходимости добавить явную нормализацию в `_report_to_json()` / `_report_kwargs_from_json()`.

### 3.3. Teardown только item-узла

В `SetupState` (`runner.py:460`) добавить режим:

```python
def teardown_exact(self, nextitem, *, keep_collectors: bool = False) -> None:
```

Логика:

- если `keep_collectors=False` — текущее поведение без изменений;
- если `keep_collectors=True`:
  - снять верхний узел (item) и выполнить его finalizers;
  - если ошибок нет — остановиться, коллекторы остаются активными;
  - если ошибка есть — **не оставлять стек в несогласованном состоянии**: продолжить снос коллекторов до `nextitem`, собрать все исключения и поднять их агрегированно.

Это гарантирует, что ошибка teardown не теряется даже в режиме retry.

В `pytest_runtest_teardown()` (`runner.py:197`) читать приватный флаг из `item.stash`:

```python
keep_collectors = item.stash.pop(_retry_keep_collectors_key, False)
item.session._setupstate.teardown_exact(nextitem, keep_collectors=keep_collectors)
```

Оркестратор выставляет флаг перед teardown, если собирается повторять попытку.

### 3.4. Оркестрация retry

В `runner.py`:

1. Выделить внутренний `_run_attempt(item, nextitem, *, log, interactive, keep_collectors)`:
   - setup;
   - call (если setup прошёл и не `--setup-only`);
   - teardown с флагом `keep_collectors`;
   - возвращает отчёты и `CallInfo` (нужен для отложенного `pytest_exception_interact`).

2. `runtestprotocol()` оставить совместимым: один вызов `_run_attempt(..., log=log, interactive=True, keep_collectors=False)`.

3. Добавить `runtestprotocol_with_retries(item, nextitem)`:
   - `max_attempts = 1 + get_retry_count(item)`;
   - для каждой попытки:
     - снять/очистить per-attempt состояние (`item._report_sections`, при необходимости `item.user_properties`);
     - выполнить `_run_attempt(..., log=False, interactive=False, keep_collectors=will_retry)`;
     - `will_retry` вычисляется по setup/call **до** teardown;
     - если teardown упал — `will_retry = False` (ошибка уже в отчёте);
     - если `will_retry` — сохранить историю, подождать `retry_delay`, продолжить;
     - иначе — это финальная попытка: прикрепить историю, залогировать отчёты через `pytest_runtest_logreport`, вызвать `pytest_exception_interact` только для финальных интерактивных исключений.

4. `pytest_runtest_protocol()` (`runner.py:115`) вызывает `runtestprotocol_with_retries()`; `pytest_runtest_logstart`/`logfinish` остаются один раз на тест.

5. `item._request`/`item.funcargs` уже сбрасываются в `finally` в `runtestprotocol`; сохранить это в `_run_attempt`, чтобы каждая попытка получала свежий `TopRequest` и `_fillfixtures()`.

6. `item._instance` для class-based тестов по умолчанию не сбрасывать (требование касается только function-scoped фикстур); зафиксировать это в документации.

### 3.5. Terminal

- `pytest_report_teststatus` (`runner.py:220`): для отчёта с `attempt_history` добавлять суффикс `(retried N times)` к verbose-слову, не меняя букву прогресса.
- `short_test_summary()` (`terminal.py:1320`): добавлять `(retried N times)` к строкам failed/error/passed.
- Новый `pytest_terminal_summary` в `retry.py`: секция `RETRIES` со списком тестов и историей:
  ```
  RETRIES
  test_foo.py::test_bar: 3 attempts (failed, failed, passed)
  ```
- Полные traceback’и предыдущих попыток — только при `-vv` или отдельном флаге, чтобы не засорять обычный вывод.
- Прогресс-строка остаётся «одна буква на тест», так как промежуточные отчёты не логируются.

### 3.6. JUnit XML

В `junitxml.py`:

- `_NodeReporter` получает метод `add_retry_history(report)`, который один раз добавляет `<property>`:
  - `pytest.retries`;
  - `pytest.retry.<n>.outcome`;
  - `pytest.retry.<n>.when`;
  - `pytest.retry.<n>.duration`;
  - `pytest.retry.<n>.longrepr` (при необходимости с усечением).
- Вызывать при обработке финального отчёта, с защитой от повторного добавления.
- `<failure>`/`<error>` содержит только longrepr финальной попытки.
- `tests`/`failures`/`errors` считаются автоматически корректно, так как логируются только финальные отчёты.
- Проверить сериализацию истории при xdist.

### 3.7. Subtests и прочие плагины

- `subtests.py:266` логирует subtest-отчёты напрямую, минуя `call_and_report`. Добавить session/item-флаг «retry attempt in progress» и на промежуточных попытках не логировать subtest-отчёты (или буферизовать и сбрасывать только на финальной). Также не увеличивать `failed_subtests` на промежуточных попытках.
- `cacheprovider.py:362`, `stepwise.py:176`, `main.py:701` менять не нужно: они увидят только финальные отчёты.
- `--maxfail`/`-x`: промежуточные падения не увеличивают `session.testsfailed`; финальное падение учитывается один раз.
- `--pdb`/`--trace`: интерактив только на финальной попытке.
- `--setup-show`: показывать item один раз или с пометкой попытки — зафиксировать в тестах.
- `--durations`: длительность финальной попытки; длительности предыдущих — в секции `RETRIES`.

### 3.8. Документация и changelog

- Новый how-to `doc/en/how-to/retries.rst` (или раздел в `failures.rst`):
  - `--retries`, `--retry-delay`, `@pytest.mark.retries`;
  - семантика фикстур: function-scoped пересоздаются, общие сохраняются;
  - ошибки setup/teardown не повторяются;
  - terminal/JUnit история;
  - ограничения: плагины, переопределяющие `pytest_runtest_protocol`, отключают нативный retry; subtests — с оговоркой.
- Changelog-фрагмент `changelog/<issue>.feature.rst`.

## 4. Тесты

Новый `testing/test_retry.py` (pytester):

- падение → успех: финальный `passed`, один результат, история из 2 попыток;
- падение всех попыток: финальный `failed`, история всех попыток;
- function-scoped фикстура создаётся заново каждую попытку (счётчик);
- module/session-scoped фикстура не пересоздаётся;
- ошибка setup не повторяется и показывается как `error`;
- ошибка teardown не повторяется и показывается как `error`;
- call failed + teardown failed: обе ошибки видны, retry нет;
- xfail/xpass/skip не повторяются;
- `--retries` и `@pytest.mark.retries` работают;
- `--maxfail=1` считает только финальное падение;
- `--last-failed`/`--stepwise` видят финальный результат;
- terminal: одна буква на тест + секция `RETRIES`;
- JUnit XML: один `<testcase>`, properties с историей, только финальный `<failure>`;
- subtests: промежуточные отчёты не протекают;
- xdist-сериализация истории (если доступен `pytest-xdist`).

Дополнительно:

- unit-тесты `SetupState.teardown_exact(keep_collectors=True)` в `testing/test_runner.py`;
- тесты сериализации в `testing/test_reports.py`;
- тесты JUnit в `testing/test_junitxml.py`;
- тесты terminal в `testing/test_terminal.py`.

Команды проверки:

```bash
pytest testing/test_retry.py testing/test_runner.py testing/test_junitxml.py testing/test_terminal.py
pre-commit run --all-files   # или ruff/mypy по конфигу репозитория
```

## 5. Риски и открытые вопросы

1. **Маркер**: делать только глобальный `--retries` или ещё `@pytest.mark.retries`? Предлагаю оба.
2. **История**: компактная (outcome/duration/longrepr) по умолчанию или полные traceback’и/captured output? Предлагаю компактно, полный вывод — при `-vv`.
3. **Class instance**: пересоздавать ли `item._instance` между попытками? Предлагаю не пересоздавать по умолчанию, чтобы не ломать class-scoped фикстуры.
4. **`--retry-delay`**: нужен ли в первой версии? Предлагаю добавить, это дёшево.
5. **Subtests**: подавлять промежуточные отчёты точечно в `subtests.py` или явно запретить retry для тестов с subtests? Предлагаю первое.
6. **Конфликт с `pytest-rerunfailures`**: если плагин переопределяет `pytest_runtest_protocol`, нативный retry не сработает. Это нужно явно задокументировать.

Если подтверждаешь решения по умолчанию (особенно п. 1–3), можно переходить к реализации.