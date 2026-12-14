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

---

## 3. Предлагаемая архитектура

### 3.1 Конфигурация

Опцию добавляем в `runner.py` (это уже essential-плагин с `pytest_addoption`), без нового модуля:

- `--retries N` (int, default `0`) — сколько дополнительных попыток делать.
- ini-ключ `retries` с тем же значением по умолчанию.
- Валидация: `N >= 0`.
- `get_reruns(item)` читает `item.config.getoption("retries")`, если CLI задан, иначе `item.config.getini("retries")`.

Имя `--retries` выбрано намеренно: `pytest-rerunfailures` уже занимает `--reruns`, и при совместной установке argparse упадёт на конфликте. Если позже понадобится совместимость с `--reruns`, это отдельное решение с координацией плагина; в текущем плане такого варианта нет.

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
        primary = _attach_attempt_history(final_reports, attempts)
        if log:
            if len(attempts) > 1:
                # Один итоговый результат на тест: остальные отчёты — только история.
                item.ihook.pytest_runtest_logreport(report=primary)
            else:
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
   - повторяем только если `call_report is not None and call_report.failed`, нет `wasxfail`, это не `SystemExit`, и попытка не последняя;
   - `setup`-ошибки и `teardown`-ошибки не повторяем.
4. Если повтор планируется — выставить `item._retry_keep_parents = item.listchain()[:-1]`, чтобы teardown снёс только item, но оставил shared-фикстуры.
5. `teardown_report = call_and_report(item, "teardown", log=False, nextitem=nextitem, interactive=False)`; в `finally` очистить `item._retry_keep_parents`, чтобы флаг не утёк на следующий item.
6. Если teardown упал — повтор отменяется. Если при этом `_retry_keep_parents` был выставлен, родители остались в стеке: внутри того же teardown-вызова выполнить `teardown_exact(nextitem)` без `keep`, чтобы исключения item и родителей попали в один `CallInfo`/`TestReport` (при нескольких исключениях — `BaseExceptionGroup`). Отдельный teardown-report не создавать, иначе тест получит два teardown-результата.
7. Вернуть `[setup_report, call_report?, teardown_report]` и флаг «можно повторять».

`call_and_report` получает параметр `interactive: bool = True`; для промежуточных попыток `pytest_exception_interact` не вызывается, чтобы не входить в pdb на промежуточной ошибке.

`_run_one_attempt` сохраняет существующую проверку `setuponly`: при `--setup-only` call не выполняется, поэтому retry не срабатывает. При `--setup-show` `show_test_item` вызывается на каждой попытке с номером попытки.

`_attach_attempt_history` — best-effort: если сборка истории падает (например, ошибка сериализации `longrepr`), итоговый результат всё равно публикуется — primary-отчёт логируется без `attempts`. Иначе ошибка истории могла бы скрыть сам результат теста.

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

```python
def pytest_runtest_teardown(item, nextitem):
    _update_current_test_var(item, "teardown")
    keep = getattr(item, "_retry_keep_parents", None)
    try:
        item.session._setupstate.teardown_exact(nextitem, keep=keep)
    except BaseException as exc:
        if keep is not None:
            try:
                item.session._setupstate.teardown_exact(nextitem)
            except BaseException as parent_exc:
                raise BaseExceptionGroup(
                    "errors during test teardown", [exc, parent_exc]
                ) from None
        raise
    finally:
        _update_current_test_var(item, None)
```

Итог:
- между попытками сносится только item и его function-scoped фикстуры;
- `class/module/package/session` остаются в стеке и в кэше `FixtureDef`;
- на последней попытке `keep=None`, поэтому teardown работает как раньше и корректно сносит родителей под `nextitem`.

Дополнительно — очистка накопленных входов между попытками:
- `Item.__init__` (`nodes.py:774-778`) создаёт `_report_sections` и `user_properties` один раз на item; `Item.add_report_section` (`nodes.py:821-836`) дописывает секции, а `TestReport.from_item_and_call` (`reports.py:466-479`) читает оба списка при создании каждого отчёта; `LogXML.finalize` (`junitxml.py:546-547`) читает `report.user_properties`.
- Без очистки итоговый отчёт и JUnit XML получат секции/свойства предыдущих попыток. Поэтому перед каждой повторной попыткой (`attempt > 0`) очищать `item._report_sections` и `item.user_properties`; данные предыдущей попытки уже зафиксированы в её `TestReport` и попадут в `RerunAttempt`.
- В `RerunAttempt` добавить `user_properties: list[tuple[str, object]]`, чтобы история не теряла свойства предыдущих попыток.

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
    user_properties: list[tuple[str, object]]
    wasxfail: str | None = None
```

- `RerunAttempt.from_report(report, attempt)` берёт `report.longreprtext`, `sections`, `user_properties`, `duration`, `outcome`, `when`.
- `attempt` — 1-based номер попытки; `pytest.rerun.count` — число дополнительных попыток (`max(a.attempt for a in report.attempts) - 1` или отдельное поле `rerun_count`), а не общее число записей.
- На итоговый `TestReport` (primary report) вешать `report.attempts: list[RerunAttempt]`.
- Primary report выбирать так:
  - teardown failed → teardown report;
  - иначе setup failed → setup report;
  - иначе call report;
  - иначе последний отчёт.
- `_attach_attempt_history` возвращает primary-отчёт. При `len(attempts) > 1` логируется только он; остальные отчёты (включая не-primary ошибки финальной попытки) остаются в истории. Это и даёт «один итоговый результат на тест».
- В `_report_to_json` сериализовать `attempts` в список dict; в `_report_kwargs_from_json` — обратно. Это нужно для xdist и других потребителей `pytest_report_to_serializable`.

### 3.5 Терминал

- В `TerminalReporter` добавить `self._rerun_reports: list[TestReport]`.
- В `pytest_runtest_logreport`: если у отчёта есть `attempts`, запомнить его.
- В `pytest_terminal_summary` добавить секцию `RERUNS` (после `FAILURES`/`ERRORS`):
  - заголовок теста;
  - по каждой попытке: номер, фаза, итог, длительность;
  - `longrepr` попытки (с учётом `--tb`/`--show-capture`);
  - teardown-секции финальной попытки брать из `attempts`, потому что teardown-отчёт не логируется и `_get_teardown_reports` его не увидит.
- В progress-строке при `-v` добавляется суффикс ` [rerun N]` к итоговому слову. В обычном режиме остаётся итоговая буква (`.`/`F`/`E`/`s`), а история показывается в `RERUNS`.
- Итоговые счётчики не меняются: для retried-теста логируется только primary-отчёт, поэтому `summary_stats` считает тест один раз.

### 3.6 JUnit XML

- В `_NodeReporter` добавить `add_rerun_history(attempts)`.
- При обработке отчёта с `attempts` добавлять `<property>` с метаданными:
  - `pytest.rerun.count`;
  - `pytest.rerun.N.when`;
  - `pytest.rerun.N.outcome`;
  - `pytest.rerun.N.duration`;
  - `pytest.rerun.N.message` (первая строка).
- Полный текст попыток (`longrepr` + sections) писать одним блоком `<system-out>` с заголовком `Rerun history`; properties остаются короткими и машиночитаемыми.
- Один `<testcase>` на retried-тест сохраняется, потому что логируется только primary-отчёт; «call failure + teardown error» попадают в историю, а не во второй `<testcase>`.
- Так как teardown-отчёт не логируется, `_NodeReporter` должен финализировать testcase из primary-отчёта: если `report.attempts` и `report.when != "teardown"`, после добавления истории вызвать `self.finalize(report)`, удалить primary из `open_reports` (если он там есть) и добавить `user_properties` из teardown-отчёта финальной попытки (он есть в `attempts`), чтобы не потерять свойства, добавленные в teardown.
- Длительность: для `junit_duration_report=total` проставить primary-отчёту сумму фаз финальной попытки; для `call` — длительность call-фазы финальной попытки. Иначе JUnit XML покажет только длительность primary-фазы.
- Captured output teardown-фазы финальной попытки брать из `attempts` и писать в `system-out`/`system-err` при финализации, чтобы не потерять существующее поведение.
- Properties писать всегда; полный `<system-out>` с историей — только при `junit_logging != "no"`, чтобы не игнорировать настройку пользователя.
- Для тестов без повторов существующую логику `open_reports`/`cnt_double_fail_tests` не ломать: там по-прежнему возможны два `<testcase>` из-за требований схемы JUnit, но `tests` считает тест один раз.

### 3.7 Подтесты и unittest

`subtests.py` и `unittest.py` логируют подотчёты сразу через `pytest_runtest_logreport`. Для промежуточных попыток это недопустимо.

Решение:
- хранить на item признак текущей попытки: `item.stash[retry_attempt_key] = (attempt, is_final)`;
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
- **xdist**: retry выполняется на worker’е; на controller уходит только primary-отчёт с сериализованной историей. Нужен round-trip тест сериализации `attempts`.

### 3.9 Трассировка кейса: падение на 1-й попытке, успех на 2-й

**Сегодня (без retry).** `pytest_runtest_protocol` (`runner.py:115`) вызывает `runtestprotocol(item, nextitem=nextitem)`. Тот делает `call_and_report("setup")` → `pytest_runtest_setup` → `SetupState.setup(item)` → `Function.setup` → `_request._fillfixtures()` → `FixtureDef.execute`: module-fixture кладётся в `FixtureDef.cached_result`, function-fixture создаётся, её финализатор вешается на item. Затем `call_and_report("call")` падает, `call_and_report("teardown", nextitem=nextitem)` вызывает `teardown_exact(nextitem)`, который сносит item и всех родителей, не входящих в цепочку `nextitem`. Каждый отчёт сразу уходит в `pytest_runtest_logreport`; `Session` считает `testsfailed`, terminal/JUnit XML читают эти же отчёты.

**Предлагаемый путь.** Первая попытка: setup/call выполняются с `log=False`; call падает; выставляется `_retry_keep_parents = item.listchain()[:-1]`; teardown вызывает `teardown_exact(nextitem, keep=parents)`, сносит только item и его function-scoped фикстуры, module-fixture остаётся в `cached_result`. Отчёты попытки складываются в `attempts`. Вторая попытка: `item._initrequest()` сбрасывает `_request`/`funcargs`; setup снова вызывает `Function.setup`; module-fixture возвращается из кэша, function-fixture создаётся заново; call проходит; teardown с `keep=None` работает как сегодня. `_attach_attempt_history` вешает `RerunAttempt` на primary-отчёт (здесь — call-report). Логируется только primary-отчёт: `Session` видит один `passed`, terminal показывает один итог плюс `RERUNS`, JUnit XML — один `<testcase>` плюс properties с историей.

### 3.10 Инварианты и различающие кейсы

Инвариант: итоговый outcome определяется по старшинству фаз: teardown error > setup error > call failure > call skip > pass. Ошибка setup/teardown любой попытки не может быть скрыта успешным call.

Два кейса с одинаковой сводкой «в итоге тест прошёл», но разным результатом:
- A: попытка 1 — call failed, teardown ok; попытка 2 — call passed, teardown ok. Итог: `passed`, история 2 попытки.
- B: попытка 1 — call failed, teardown failed. Итог: `error` (teardown), повтора нет; call failure остаётся в истории. Сводка «в итоге прошёл» была бы неверной: опущенное состояние — teardown error.

Два кейса с одинаковой сводкой «тест упал», но разным результатом:
- C: две попытки, обе call failed, teardown ok. Итог: `failed`, история 2 попытки.
- D: одна попытка, call failed + teardown failed. Итог: `error` (teardown), call failure в истории. Опущенное состояние — teardown error.

Проверка в коде: `TestReport.from_item_and_call` (`reports.py:411-480`) формирует outcome каждой фазы; `pytest_report_teststatus` (`terminal.py:343-355`) переводит failed setup/teardown в `error`. Поэтому primary-отчёт должен выбираться по старшинству, иначе terminal/JUnit покажут `failed` вместо `error`.

### 3.11 Почему не тонкая обёртка над `runtestprotocol`

Самое дешёвое существующее решение — встроенный плагин, который повторяет паттерн `TestReRunTests::test_rerun` (`testing/python/integration.py:277-314`): для промежуточных попыток вызывать `runtestprotocol(item, log=False, nextitem=nextitem)`, для финальной — `runtestprotocol(item, log=True, nextitem=nextitem)`. Оно уже даёт свежие function-scoped фикстуры и позволяет логировать только финальную попытку.

Решающий кейс: тест — последний в модуле (или последний в сессии), использует module-scoped fixture, первая попытка падает, вторая проходит. В тонкой обёртке `nextitem` указывает в другой модуль или равен `None`, поэтому `teardown_exact(nextitem)` сносит module-fixture; вторая попытка создаёт её заново. Это нарушает требование «общие фикстуры терять нельзя». Предлагаемый `keep=parents` оставляет module-fixture в стеке и кэше `FixtureDef`, поэтому вторая попытка получает её повторно.

Вывод: тонкая обёртка — полезный промежуточный этап (отчётность и свежие function-scoped фикстуры), но полное поведение впервые становится возможным только с границей `keep` в `SetupState.teardown_exact`. Если бы требование допускало пересоздание shared-фикстур или разрешало внешний `pytest-rerunfailures`, можно было бы обойтись без изменения `SetupState`; текущее требование это исключает.

### 3.12 Стоимость и границы

- Внешний цикл — `pytest_runtestloop` (`main.py:409-416`), по одному item за раз. Retry-цикл вложен в `runtestprotocol` и ограничен `max_attempts = 1 + retries`; бесконечного повтора нет.
- Время: не более `(retries + 1) * (setup + call + teardown)` на тест; повторы последовательны, при `retries=0` накладных расходов нет. `Exit`/`KeyboardInterrupt` прерывают цикл и пробрасываются.
- Память: `attempts` хранит до `(retries + 1) * 3` записей `RerunAttempt` (setup/call/teardown) с `longrepr` и sections. История живёт до конца сессии, потому что terminal `stats` (`terminal.py:397`) и JUnit `node_reporters_ordered` (`junitxml.py:528-529`) держат отчёты. Это `O(retries * размер отчёта)` на retried-тест.
- Ограничение первого этапа: верхней границы у `--retries` нет, кроме `N >= 0`; при больших N и больших captured sections память и время растут линейно. Для небольших N это приемлемо. Если понадобится, следующий этап может добавить `--rerun-max-history` или хранить только последние K попыток; в текущем плане этого нет.

---

## 4. Изменения по файлам

Новые имена в плане (`_run_one_attempt`, `_should_retry`, `_attach_attempt_history`, `RerunAttempt`, `_retry_keep_parents`, `keep`, `add_rerun_history`, `summary_reruns`, `retry_attempt_key`) — предложения, а не существующий API.

| Файл | Изменения |
|---|---|
| `src/_pytest/runner.py` | retry-цикл в `runtestprotocol`, `_run_one_attempt`, `_should_retry`, `_attach_attempt_history`, параметр `interactive` в `call_and_report`, `keep` в `SetupState.teardown_exact`, чтение `_retry_keep_parents` в `pytest_runtest_teardown` |
| `src/_pytest/reports.py` | `RerunAttempt`, сериализация/десериализация `attempts` |
| `src/_pytest/terminal.py` | сбор retried-отчётов, секция `RERUNS`, суффикс в verbose progress |
| `src/_pytest/junitxml.py` | `add_rerun_history`, properties/system-out с историей |
| `src/_pytest/subtests.py` | подавление промежуточных подотчётов |
| `src/_pytest/unittest.py` | подавление промежуточных подотчётов |
| `src/_pytest/hookspec.py` | при необходимости — новый hook `pytest_runtest_logrerun` для плагинов (опционально) |
| `doc/en/how-to/...` | документация поведения и ограничений |
| `changelog/<issue>.feature.rst` | changelog |

---

## 5. Тесты

Добавить `testing/test_retry.py` и точечные тесты в существующие модули.

### 5.1 Решающие тесты

**Shared fixture + последний тест в модуле.** `pytester.makepyfile` создаёт module-scoped fixture `shared`, которая увеличивает `shared_setups`, и function-scoped fixture `fresh`, которая увеличивает `fresh_setups`. `test_last(shared, fresh)` падает на первом вызове (`if fresh_setups == 1: assert False`) и проходит на втором; тест — последний в модуле, чтобы `nextitem` был `None` или из другого модуля. Запуск: `pytester.runpytest("--retries=1", "--junitxml=out.xml")`. Ожидание: `shared_setups == 1`, `fresh_setups == 2`; terminal `1 passed` и `RERUNS` с 2 попытками; JUnit XML — ровно один `<testcase>`, `pytest.rerun.count == 1`, outcome `passed`. Тонкая обёртка `runtestprotocol(log=False/True, nextitem=nextitem)` при `nextitem=None` снесёт module-fixture и даст `shared_setups == 2`; предлагаемый `keep=parents` даёт `1`. Существующий `TestReRunTests::test_rerun` (`testing/python/integration.py:277-314`) этого не ловит: там только function-scoped fixture и нет проверки shared-состояния.

**Call failure + teardown error.** `pytester.makepyfile` создаёт `test_both`, который падает в call и в teardown (например, fixture с `yield`, падающим после `yield`). Запуск: `pytester.runpytest("--retries=1", "--junitxml=out.xml")`. Ожидание: terminal summary `1 error`, а не `1 failed, 1 error`; JUnit XML — ровно один `<testcase>` с `<error>`, история содержит call failure; `Session.testsfailed == 1`. Вариант, который логирует все отчёты финальной попытки, даст два результата (`failed` + `error`) и два `<testcase>`; предлагаемый primary-отчёт даёт один.

### 5.2 Остальные проверки

1. **Фикстуры**
   - function-scoped fixture создаётся заново на каждой попытке;
   - module/session fixture создаётся один раз;
   - teardown function-scoped фикстуры вызывается между попытками.

2. **Итоговый результат**
   - тест падает N раз, затем проходит → `1 passed`, история содержит N+1 попытку;
   - тест падает все попытки → `1 failed`, история полная;
   - `--retries 0` → поведение не меняется.

3. **Setup/teardown**
   - ошибка setup → повтора нет, итог `error`, ошибка видна;
   - ошибка teardown → повтора нет, итог `error`, ошибка видна;
   - call failure + teardown error → обе ошибки не теряются;
   - промежуточный teardown падает, затем teardown родителей тоже падает → обе ошибки в одном teardown-отчёте, повтор не выполняется.

4. **Потребители отчётов**
   - `--maxfail=1`: промежуточные падения не останавливают запуск;
   - `--last-failed`: успешный повтор убирает тест, финальное падение оставляет;
   - `--stepwise`: учитывается финальный результат;
   - `--pdb`/`--trace`: pdb только на финальной ошибке.

5. **Подтесты**
   - `pytest-subtests` и `unittest` subTest: промежуточные подотчёты не попадают в терминал/счётчики;
   - финальная попытка логируется как обычно.

6. **JUnit XML**
   - один `<testcase>` на retried-тест (для тестов без повторов сохраняется существующее поведение);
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

## 6. План поставки по срезам

1. **Baseline / минимальный репродьюсер.** В `testing/test_retry.py` зафиксировать текущий разрыв: тест с module-scoped fixture и тонкой обёрткой `runtestprotocol(log=False/True, nextitem=nextitem)` при `nextitem=None` даёт `shared_setups == 2`. Это baseline, который новый путь должен превратить в `1`. Интеграционная точка — тест; видимый результат — воспроизведение потери shared-fixture; go/no-go — baseline стабильно падает на старом пути.
2. **Ядро retry.** `--retries`, цикл в `runtestprotocol`, `keep` в `SetupState.teardown_exact`, primary-отчёт, `RerunAttempt` (без рендеринга). Интеграционная точка — `runner.py`; видимый результат — `shared_setups == 1`, `fresh_setups == 2`, один итоговый результат; go/no-go — решающий shared-fixture тест и `TestReRunTests::test_rerun` проходят, `--retries=0` не меняет поведение.
3. **Терминал.** Секция `RERUNS`, суффикс в `-v`. Интеграционная точка — `terminal.py`; видимый результат — история попыток; go/no-go — terminal-тесты, при `--retries=0` вывода `RERUNS` нет.
4. **JUnit XML.** Properties + `<system-out>`, финализация из primary, длительность, captured output, сериализация `attempts`. Интеграционная точка — `junitxml.py`/`reports.py`; видимый результат — один `<testcase>` с историей; go/no-go — JUnit-тесты и round-trip сериализации/xdist.
5. **Подтесты/unittest.** Подавление промежуточных подотчётов. Интеграционная точка — `subtests.py`/`unittest.py`; видимый результат — нет промежуточных результатов; go/no-go — subtest/unittest тесты.
6. **Документация и changelog.** How-to + changelog; go/no-go — docs build, changelog entry.
7. **Опционально:** per-test маркер, `--rerun-delay`, `pytest_runtest_logrerun`.

Полное поведение (один итог + история в терминале и JUnit XML) впервые доступно после среза 4; срезы 1–2 дают минимальный рабочий retry без рендеринга истории.

Откат: фича opt-in через `--retries` (default 0). `keep=None` и отсутствие `_retry_keep_parents` сохраняют старое поведение; `report.attempts` отсутствует, поэтому terminal/JUnit работают как раньше. Первого необратимого шага нет, пока default остаётся 0. Смешанные версии xdist: старый controller получит `attempts` как extra-атрибут и проигнорирует; новый controller без `attempts` работает как раньше.

---

## 7. Документация и changelog

- Новый how-to: `doc/en/how-to/rerun.rst` (или раздел в `doc/en/how-to/failures.rst`).
- Описать:
  - `--retries`;
  - какие фикстуры пересоздаются;
  - что setup/teardown ошибки не ретраятся и всегда видны;
  - формат истории в терминале и JUnit XML;
  - совместимость с `pytest-rerunfailures` и xdist.
- Changelog: `changelog/<issue>.feature.rst`.

---

## 8. Принятые решения и ограничения

1. **Имя опции:** `--retries`; `--reruns` не используем из-за конфликта с `pytest-rerunfailures`.
2. **Ретраить setup-ошибки:** нет, только `call`-падения. Ошибки setup/teardown всегда дают итоговый `error`.
3. **История в терминале:** секция `RERUNS` показывается всегда для тестов с повторами; в `-v` к итоговому слову добавляется ` [rerun N]`.
4. **История в JUnit XML:** properties для метаданных + один `<system-out>` с полным текстом попыток (при `junit_logging != "no"`).
5. **Вне первого этапа:** per-test маркер `@pytest.mark.flaky(...)` и `--rerun-delay`. Точка расширения — `get_reruns(item)` и `_should_retry`, чтобы добавить их без переделки цикла.

Остаётся только подтвердить эти дефолты; после этого реализация идёт по срезам из раздела 6.