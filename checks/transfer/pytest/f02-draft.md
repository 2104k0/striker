# Инженерный план: встроенный retry в pytest (без внешнего плагина)

## 1. Цель и границы

Добавить в ядро pytest возможность повторять упавший тест в рамках текущего запуска:

- свежие **function-scoped** фикстуры на каждую попытку;
- **shared** фикстуры (`class/module/package/session`) не пересоздаются;
- в терминале и JUnit XML — **один итоговый результат** на тест;
- история попыток доступна в терминале и JUnit XML;
- ошибки `setup`/`teardown` не скрываются и не «затираются» успешным повтором.

Вне первого этапа: per-test маркер, задержка между попытками, отдельный hook API для плагинов.

---

## 2. Ключевые точки текущей архитектуры

- `src/_pytest/runner.py:115` — `pytest_runtest_protocol`, вызывает `runtestprotocol`.
- `src/_pytest/runner.py:123` — `runtestprotocol`: setup → call → teardown, уже умеет переинициализировать `_request` при повторном вызове (комментарий про `pytest-rerunfailures`).
- `src/_pytest/runner.py:236` — `call_and_report`: создаёт `CallInfo`, `TestReport`, вызывает `pytest_runtest_logreport` и `pytest_exception_interact`.
- `src/_pytest/runner.py:460` — `SetupState`; `teardown_exact` (`:572`) решает, какие узлы стека сносить по `nextitem`.
- `src/_pytest/fixtures.py:1240` — `FixtureDef.execute`: кэширование и регистрация финализаторов; function-scoped финализаторы вешаются на item.
- `src/_pytest/python.py:1834` — `Function._initrequest`; `:1880` — `Function.setup` заполняет фикстуры.
- `src/_pytest/reports.py:324` — `TestReport`; `:575`/`:654` — сериализация отчётов.
- `src/_pytest/terminal.py:639` — `pytest_runtest_logreport`; `:1284` — `summary_stats`; `:1320` — `short_test_summary`.
- `src/_pytest/junitxml.py:129` — `_NodeReporter`; `:587` — `pytest_runtest_logreport`; `:705` — `pytest_sessionfinish`.
- `src/_pytest/subtests.py:266` и `src/_pytest/unittest.py:461` — подтесты логируются сразу, это надо учесть.
- `src/_pytest/main.py:700` — `Session.pytest_runtest_logreport` считает `testsfailed`/`maxfail`.
- `src/_pytest/cacheprovider.py:362` — `--last-failed`; `src/_pytest/stepwise.py:176` — `--stepwise`.
- `src/_pytest/config/__init__.py:347` — список `default_plugins`.

---

## 3. Предлагаемая архитектура

### 3.1 Конфигурация

Добавить опцию (место — `runner.py` или новый `_pytest/retry.py`, зарегистрированный в `default_plugins`):

- `--reruns N` (int, default `0`) — сколько дополнительных попыток делать.
- Желательно также ini-ключ `reruns`.
- Валидация: `N >= 0`.

Важно: `pytest-rerunfailures` уже использует `--reruns`. Если он установлен, будет конфликт argparse. Нужно либо выбрать другое имя (`--retries`/`--rerun-attempts`), либо явно документировать несовместимость. Это один из открытых вопросов ниже.

### 3.2 Цикл повторов в `runner.py`

Оставить `pytest_runtest_protocol` как есть (logstart/logfinish — один раз на item), а retry-цикл поместить внутрь `runtestprotocol`.

Псевдокод:

```python
def runtestprotocol(item, log=True, nextitem=None):
    hasrequest = hasattr(item, "_request")
    if hasrequest and not item._request:
        item._initrequest()
    try:
        attempts = []
        max_attempts = 1 + get_reruns(item.config)
        for attempt in range(max_attempts):
            if attempt > 0 and hasrequest:
                item._initrequest()          # свежий TopRequest/funcargs
            reports, retry = _run_one_attempt(
                item, nextitem, attempt, max_attempts
            )
            attempts.append(reports)
            if not retry:
                break
        final_reports = attempts[-1]
        _attach_attempt_history(final_reports, attempts)
        if log:
            for rep in final_reports:
                item.ihook.pytest_runtest_logreport(report=rep)
        return final_reports
    finally:
        if hasrequest:
            item._request = False
            item.funcargs = None
```

`_run_one_attempt`:

1. `setup_report = call_and_report(item, "setup", log=False, interactive=False)`.
2. Если setup прошёл — `call_report = call_and_report(item, "call", log=False, interactive=False)`.
3. Решить, будет ли повтор **до** teardown:
   - повторяем только если `call_report.failed`, нет `wasxfail`, это не `SystemExit`, и попытка не последняя;
   - `setup`-ошибки и `teardown`-ошибки не повторяем.
4. Если повтор планируется — выставить `item._retry_keep_parents = item.listchain()[:-1]`, чтобы teardown снёс только item, но оставил shared-фикстуры.
5. `teardown_report = call_and_report(item, "teardown", log=False, nextitem=nextitem, interactive=False)`.
6. Если teardown упал — повтор отменяется; если при этом родители остались активны, выполнить финальный `teardown_exact(nextitem)` для родителей и не потерять исключение (объединить в `BaseExceptionGroup` или отдельный teardown-report).
7. Вернуть `[setup_report, call_report?, teardown_report]` и флаг «можно повторять».

`call_and_report` получает параметр `interactive: bool = True`; для промежуточных попыток `pytest_exception_interact` не вызывается, чтобы не входить в pdb на промежуточной ошибке.

### 3.3 Жизненный цикл фикстур

Добавить в `SetupState.teardown_exact` необязательную границу:

```python
def teardown_exact(self, nextitem, *, keep=None):
    needed_collectors = (nextitem and nextitem.listchain()) or []
    keep_collectors = keep or []
    while self.stack:
        if list(self.stack.keys()) == needed_collectors[:len(self.stack)]:
            break
        if keep_collectors and list(self.stack.keys()) == keep_collectors[:len(self.stack)]:
            break
        # ... существующая логика pop/finalizers ...
```

`pytest_runtest_teardown` читает `item._retry_keep_parents` и передаёт его в `teardown_exact`. Это сохраняет сигнатуру публичного hook и позволяет плагинам (capture/logging/threadexception/unraisableexception) отработать teardown каждой попытки.

Итог:
- между попытками сносится только item и его function-scoped фикстуры;
- `class/module/package/session` остаются в стеке и в кэше `FixtureDef`;
- на последней попытке `keep=None`, поэтому teardown работает как раньше и корректно сносит родителей под `nextitem`.

Дополнительно:
- перед каждой попыткой очищать/снимать `item._report_sections`, чтобы секции захвата не смешивались между попытками;
- `item.user_properties` либо сохранять, либо сбрасывать на каждой попытке и оставлять свойства последней — нужно решить и покрыть тестом.

### 3.4 Модель истории попыток и сериализация

В `reports.py` добавить dataclass:

```python
@dataclasses.dataclass
class RerunAttempt:
    attempt: int
    when: str
    outcome: str
    duration: float
    longrepr: str | None
    sections: list[tuple[str, str]]
    wasxfail: str | None = None
```

- `RerunAttempt.from_report(report, attempt)` берёт `report.longreprtext`, `sections`, `duration`, `outcome`, `when`.
- На итоговый `TestReport` (primary report) вешать `report.attempts: list[RerunAttempt]`.
- Primary report выбирать так:
  - teardown failed → teardown report;
  - иначе setup failed → setup report;
  - иначе call report;
  - иначе последний отчёт.
- В `_report_to_json` сериализовать `attempts` в список dict; в `_report_kwargs_from_json` — обратно. Это нужно для xdist и других потребителей `pytest_report_to_serializable`.

### 3.5 Терминал

- В `TerminalReporter` добавить `self._rerun_reports: list[TestReport]`.
- В `pytest_runtest_logreport`: если у отчёта есть `attempts`, запомнить его.
- В `pytest_terminal_summary` добавить секцию `RERUNS` (после `FAILURES`/`ERRORS`):
  - заголовок теста;
  - по каждой попытке: номер, фаза, итог, длительность;
  - `longrepr` попытки (с учётом `--tb`/`--show-capture`).
- В progress-строке при `-v` можно добавить суффикс ` [rerun N]` к итоговому слову. В обычном режиме оставить итоговую букву (`.`/`F`/`E`/`s`), а историю показывать в `RERUNS`.
- Итоговые счётчики не меняются: промежуточные отчёты не логируются, поэтому `summary_stats` считает тест один раз.

### 3.6 JUnit XML

- В `_NodeReporter` добавить `add_rerun_history(attempts)`.
- При обработке отчёта с `attempts` добавлять `<property>`:
  - `pytest.rerun.count`;
  - `pytest.rerun.N.when`;
  - `pytest.rerun.N.outcome`;
  - `pytest.rerun.N.duration`;
  - `pytest.rerun.N.message` (первая строка);
  - `pytest.rerun.N.longrepr` (полный текст, если допустимо) или отдельный `<system-out>` с заголовком `Rerun history`.
- Один `<testcase>` на тест сохраняется, потому что логируются только финальные отчёты.
- Существующую логику `open_reports`/`cnt_double_fail_tests` для «call failure + teardown error» не ломать; при необходимости отдельно описать, что это по-прежнему может дать два `<testcase>` из-за требований схемы JUnit.

### 3.7 Подтесты и unittest

`subtests.py` и `unittest.py` логируют подотчёты сразу через `pytest_runtest_logreport`. Для промежуточных попыток это недопустимо.

Решение:
- хранить на item признак текущей попытки, например `item.stash[retry_attempt_key] = (attempt, is_final)`;
- в `subtests.py`/`unittest.py` при `not is_final`:
  - не вызывать `pytest_runtest_logreport`;
  - складывать подотчёт в историю попытки;
  - не обновлять `failed_subtests_key`;
- на финальной попытке вести себя как сейчас.

### 3.8 pdb, maxfail, lastfailed, stepwise, xdist

- **pdb/`--trace`**: `pytest_exception_interact` только для финальной попытки.
- **`--maxfail`**: промежуточные отчёты не логируются, поэтому `Session.testsfailed` не растёт; maxfail срабатывает только на финальном результате.
- **`--last-failed`**: `cacheprovider` видит только финальный отчёт; успешный повтор убирает тест из lastfailed, финальное падение — оставляет.
- **`--stepwise`**: видит только финальный результат.
- **xdist**: retry выполняется на worker’е; на controller уходят только финальные отчёты с сериализованной историей. Нужен round-trip тест сериализации `attempts`.

---

## 4. Изменения по файлам

| Файл | Изменения |
|---|---|
| `src/_pytest/runner.py` | retry-цикл в `runtestprotocol`, `_run_one_attempt`, `_should_retry`, `_attach_attempt_history`, параметр `interactive` в `call_and_report`, `keep` в `SetupState.teardown_exact`, чтение `_retry_keep_parents` в `pytest_runtest_teardown` |
| `src/_pytest/reports.py` | `RerunAttempt`, сериализация/десериализация `attempts` |
| `src/_pytest/terminal.py` | сбор retried-отчётов, секция `RERUNS`, суффикс в verbose progress |
| `src/_pytest/junitxml.py` | `add_rerun_history`, properties/system-out с историей |
| `src/_pytest/subtests.py` | подавление промежуточных подотчётов |
| `src/_pytest/unittest.py` | подавление промежуточных подотчётов |
| `src/_pytest/config/__init__.py` | регистрация `retry`-плагина, если выносим в отдельный модуль |
| `src/_pytest/hookspec.py` | при необходимости — новый hook `pytest_runtest_logrerun` для плагинов (опционально) |
| `doc/en/how-to/...` | документация поведения и ограничений |
| `changelog/<issue>.feature.rst` | changelog |

---

## 5. Тесты

Добавить `testing/test_retry.py` и точечные тесты в существующие модули:

1. **Фикстуры**
   - function-scoped fixture создаётся заново на каждой попытке;
   - module/session fixture создаётся один раз;
   - teardown function-scoped фикстуры вызывается между попытками.

2. **Итоговый результат**
   - тест падает N раз, затем проходит → `1 passed`, история содержит N+1 попытку;
   - тест падает все попытки → `1 failed`, история полная;
   - `--reruns 0` → поведение не меняется.

3. **Setup/teardown**
   - ошибка setup → повтора нет, итог `error`, ошибка видна;
   - ошибка teardown → повтора нет, итог `error`, ошибка видна;
   - call failure + teardown error → обе ошибки не теряются.

4. **Потребители отчётов**
   - `--maxfail=1`: промежуточные падения не останавливают запуск;
   - `--last-failed`: успешный повтор убирает тест, финальное падение оставляет;
   - `--stepwise`: учитывается финальный результат;
   - `--pdb`/`--trace`: pdb только на финальной ошибке.

5. **Подтесты**
   - `pytest-subtests` и `unittest` subTest: промежуточные подотчёты не попадают в терминал/счётчики;
   - финальная попытка логируется как обычно.

6. **JUnit XML**
   - один `<testcase>` на тест;
   - итоговый outcome правильный;
   - история попыток присутствует в properties/system-out;
   - `xunit1`/`xunit2`/`legacy` не ломаются.

7. **Сериализация/xdist**
   - round-trip `TestReport` с `attempts` через `_to_json`/`_from_json`;
   - при наличии xdist — интеграционный тест.

8. **Регрессии**
   - `testing/python/integration.py:277` `TestReRunTests::test_rerun` должен продолжать проходить;
   - существующие тесты `SetupState` в `testing/test_runner.py:29`.

---

## 6. Документация и changelog

- Новый how-to: `doc/en/how-to/rerun.rst` (или раздел в `doc/en/how-to/failures.rst`).
- Описать:
  - `--reruns`;
  - какие фикстуры пересоздаются;
  - что setup/teardown ошибки не ретраятся и всегда видны;
  - формат истории в терминале и JUnit XML;
  - совместимость с `pytest-rerunfailures` и xdist.
- Changelog: `changelog/<issue>.feature.rst`.

---

## 7. Риски и открытые вопросы

1. **Имя опции.** `--reruns` конфликтует с `pytest-rerunfailures`. Рекомендую `--retries` или `--rerun-attempts`, если важна совместимость экосистемы. Какой вариант выбрать?
2. **Ретраить ли setup-ошибки?** Рекомендую нет: только `call`-падения. Это гарантирует, что ошибки подготовки не «исчезают» после успешного повтора.
3. **Формат истории в терминале.** Рекомендую всегда показывать секцию `RERUNS` для тестов с повторами. Или сделать её включаемой через `-rR`/`--report-reruns`?
4. **Формат истории в JUnit XML.** Рекомендую properties для метаданных + `<system-out>` для полного текста. Или только properties, чтобы не трогать captured output?
5. **Per-test маркер** (`@pytest.mark.flaky(reruns=...)`) — включать в первый этап или оставить на следующий?
6. **Задержка между попытками** (`--rerun-delay`) — нужна ли сразу?

Если подтвердите ответы на п.1–4, можно переходить к реализации по этапам: сначала ядро цикла и фикстуры, затем терминал, затем JUnit XML, затем подтесты/xdist и документация.