#!/usr/bin/env python3
"""Regenerate tables.md from public trace and rating records, or check it for drift."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from statistics import mean
import sys

import verify as v


LABEL = {"jsb": "JSBSim", "owui": "Open WebUI", "rg": "ripgrep", "httpx": "HTTPX"}
STAGE = {"confirm": "проверка", "s10": "прямой запуск s10", "x01": "штатная команда x01",
         "second": "обычная повторная проверка против карточек",
         "long": "отдельная серия, 1 200 с на обращение",
         "again": "обычная повторная проверка против карточек, 1 200 с на обращение"}
ORDER = ["confirm", "second", "long", "again", "v10", "v11", "v12", "s10", "x01"]


def num(x):
    return f"{x:,}".replace(",", " ")


def path(name):
    project, tag = name.split("-", 1)
    return ("second/" if tag.startswith("n") else "") + project + "/" + tag


def head(line):
    print("| " + line + " |")
    print("| " + " | ".join(["---"] * (1 + line.count("|"))) + " |")


def row(*args):
    print("| " + " | ".join(map(str, args)) + " |")


def source(tool):
    return (tool["ok"] and tool["tool"] in {"grep", "glob", "read", "list"}
            and not tool.get("path", "").startswith(("@skill/", v.WORK)))


def phase_table(labels, records):
    head("Этап | Трасса | Шагов | Ошибок HTTP / потока | Вход | Из них кеш | Выход | Мин | Обращений к проекту")
    for label, name in labels:
        rec = records[name]
        if rec["phase"] == "before":
            continue
        steps = rec["steps"]
        count = sum(source(t) for step in steps for t in step["tools"])
        usage = [num(sum(step[k] for step in steps)) for k in ("input", "cached", "output")]
        row("D1+R1" if rec["phase"] == "direct" else label, f"[{name}]({path(name)}.json)",
            len(steps), len(rec["http_errors"]), *usage, f"{rec['elapsed_s'] / 60:.1f}", count)
    print()
    for label, name in labels:
        event = records[name].get("system_date_transition")
        if event:
            print(f"{label}: [смена календарной даты](protocol.md#календарная-дата-opencode) "
                  f"с запроса {event['first_request']}; оба SHA-256 в трассе.\n")


def number(name, default):
    """Retain the original generation number when the first of two plans is absent."""
    project, tag = name.split("-", 1)
    if tag.startswith(("f0", "n0")) or (project in ("rg", "httpx") and tag.startswith("b0")):
        return int(tag.split("-")[0][1:])
    return default


def file_table(names, records):
    head("Файл | Цепочка | Каждая отдельно | Чтение D до / R после | Источник на 2,7,10,12 | Интервалы с правкой | Правки / ошибки | Снимки изменений | Чат")
    yes = {True: "да", False: "**нет**"}
    for i, name in enumerate(names, 1):
        rec = records[name]
        p = rec["project"]
        marks = [step["n"] for step in rec["steps"] for t in step["tools"] if t.get("sha256")]
        sources = {step["n"] for step in rec["steps"] for t in step["tools"] if source(t)}
        with redirect_stdout(StringIO()):
            flags = v.validate_trace(rec, v.exam(p), v.PROJECTS[p], rec["package_sha256"], None)
        checks = [str(j) for j in (2, 7, 10, 12) if len(marks) > j
                  and any(marks[j - 1] < x < marks[j] for x in sources)]
        sequence = f"{flags['cards']} / {flags['card_turns']}"
        if not (flags["ordered"] and flags["active_first"] and flags["saved_first"]):
            sequence += " **сбой**"
        chat = "совпадает" if rec["chat_matches"] else f"[отличается]({path(name)}-chat.md)"
        writes = flags["writes"] - int(rec["phase"] == "direct")
        reads = yes[flags["read_original"]] + " / " + yes[flags["read_updated"]]
        row(f"[R{number(name, i)}]({path(name)}.md) · [правки](changes/{name}.json)",
            sequence, yes[flags["isolated"]], reads, ", ".join(checks) or "нет",
            flags["edit_intervals"], f"{writes} / {flags['write_errors']}", flags["changes"], chat)
    print()


def second_table(groups, records, scores):
    head("Пара | N−D | R−D | R−N | Токены D+N | Токены D+R | Правки N | Чат N")
    for i, (n, d, r) in enumerate(zip(*groups), 1):
        rec = records[n]
        chat = "совпадает" if rec["chat_matches"] else f"[отличается]({path(n)}-chat.md)"
        extra = v.usage(records[d])
        row(number(n, i), f"{scores[n]-scores[d]:+.2f}", f"{scores[r]-scores[d]:+.2f}",
            f"{scores[r]-scores[n]:+.2f}", num(extra + v.usage(rec)), num(extra + v.usage(records[r])),
            f"[{len(rec['snapshots']) - 1}](second/changes/{n}.json)", chat)
    print()


def overview():
    """Equal weights across projects. Controls and extra rereviews are NOT paired."""
    trials, missing, second, strict = {}, {}, {}, {}
    for p in LABEL:
        file = v.ROOT / "ratings" / (p + "-confirm.json")
        if not file.exists():
            return
        groups, _, records, grades, _ = panel_data(p, "confirm", file)
        info = v.summarize(grades, records, groups)
        if not all(info["counts"]):
            missing[p] = info
            continue
        axes = [[mean(sum(g[i:i+2]) for name in arm for g in grades[name])
                 for i in range(0, 10, 2)] for arm in groups]
        trials[p] = info, axes
        clean = v.strict_groups(groups, records)
        if all(clean):
            strict[p] = v.summarize(grades, records, clean)
    for p, stage in (("rg", "second"), ("httpx", "again"), ("rg", "again")):
        extra = v.ROOT / "second" / "ratings" / (p + "-" + stage + ".json")
        if extra.exists():
            arms, _, source, scores, _ = panel_data(p, stage, extra)
            second[p, stage] = v.summarize(scores, source, arms)
    sets = [(LABEL[p], [p]) for p in trials]
    pooled = [("Новые с готовым сравнением", [p for p in ("rg", "httpx") if p in trials]),
              ("Все с готовым сравнением", list(trials))]
    sets.extend([(label, group) for label, group in pooled if group])

    print("## Что даёт путь от запроса до готового плана\n")
    print("Среднее внутри проекта, затем равный вес каждому проекту. Дробь в последней колонке — "
          "отношение средних затрат на **один завершённый** план с учётом черновика. "
          "Незавершённые попытки перечислены отдельно.\n")
    head("Проект | Число C/D/R | C | D | R | R−C | К C | R−D | Токены (D+R)/C")
    for title, projects in sets:
        group = [trials[p][0] for p in projects]
        counts = "/".join(str(sum(col)) for col in zip(*(s["counts"] for s in group)))
        c, d, r = map(mean, zip(*(s["means"] for s in group)))
        base, _, full = map(mean, zip(*(s["per_plan"] for s in group)))
        row(title, counts, f"{c:.2f}", f"{d:.2f}", f"{r:.2f}", f"{r-c:+.2f}",
            f"{100 * (r / c - 1):+.1f}%" if c else "—", f"{r-d:+.2f}", f"{full/base:.2f}×")
    for p, info in missing.items():
        row(LABEL[p], "/".join(map(str, info["counts"])), f"{info['means'][0]:.2f}", *(["—"] * 6))
    if missing:
        print("\nБез сравнения в исходной серии: " + ", ".join(LABEL[p] for p in missing)
              + ". Не входят в среднее. [Дополнительные серии](extension.md) считаются отдельно.")
    print("\n**Строгий пересчёт без упоминания имени в исходном чате**: те же оценки, те же веса "
          "проектов. Для попавших под исключение D не учитывается и соответствующий R.\n")
    head("Проекты | C | D | R | R−C | К C | R−D")
    for title, projects in pooled:
        if not projects or not set(projects) <= strict.keys():
            row(title, *(["—"] * 6))
            continue
        c, d, r = map(mean, zip(*(strict[p]["means"] for p in projects)))
        row(title, f"{c:.2f}", f"{d:.2f}", f"{r:.2f}", f"{r-c:+.2f}",
            f"{100 * (r / c - 1):+.1f}%" if c else "—", f"{r-d:+.2f}")
    if not set(trials) <= strict.keys():
        absent = ", ".join(LABEL[p] for p in trials if p not in strict)
        print("\nНет строгого сравнения для " + absent
              + ". Знак «—» означает нехватку наблюдений, а не нулевую разницу.")
    print("\n## Насколько результат зависит от выбора одного чата\n")
    print("Слева берём по одному C и R на проект всеми возможными способами. Справа сравниваем "
          "каждый R только с его же D. В столбцах со счётом: **лучше / поровну / хуже**. "
          "Комбинации переиспользуют тексты и не являются ни независимыми запусками, ни вероятностями.\n")
    head("Проект | Один C и R | Разброс R−C | Собственный D и R")
    for title, projects in sets:
        group = [trials[p][0] for p in projects]
        single = v.one_run(group)
        paired = [gain for s in group for gain in s["pair_gains"]]
        row(title, " / ".join(map(str, v.counts(single))), f"{min(single):+.2f} … {max(single):+.2f}",
            " / ".join(map(str, v.counts(paired))))
    print("\n## Что изменилось внутри одного и того же плана\n")
    print("Разность R−D. У каждой группы максимум 4; последняя колонка — сумма по архитектуре, "
          "корректности и проверкам (критерии 3–8 из 10, максимум 12).\n")
    head("Проект | Код | Архитектура | Корректность | Проверяемость | Внедрение | Итого 3–8")
    for title, projects in sets:
        pairs = [trials[p][1][1:] for p in projects]
        gains = [mean(b[j]-a[j] for a, b in pairs) for j in range(5)]
        row(title, *(f"{value:+.2f}" if abs(value) > 1e-8 else "0.00"
                     for value in [*gains, sum(gains[1:4])]))
    print()
    extended = {}
    for p in LABEL:
        file = v.ROOT / "ratings" / (p + "-long.json")
        if file.exists():
            groups, _, records, grades, _ = panel_data(p, "long", file)
            extended[p] = v.summarize(grades, records, groups)
    if extended:
        print("## Отдельно: 1 200 с на обращение OpenCode\n")
        print("[Дополнительный протокол](extension.md). Новые обычные ответы и черновики. "
              "Не входят в исходное среднее. Столбец R−C по одному запуску: лучше / поровну / хуже.\n")
        head("Проект | Число C/D/R | C | D | R | R−C | К C | R−D | Токены (D+R)/C | Один R−C")
        for p, info in extended.items():
            counts = "/".join(map(str, info["counts"]))
            c, d, r = info["means"]
            if r is None:
                row(LABEL[p], counts, f"{c:.2f}", *(["—"] * 7))
                continue
            base, _, full = info["per_plan"]
            row(LABEL[p], counts, f"{c:.2f}", f"{d:.2f}", f"{r:.2f}", f"{r-c:+.2f}",
                f"{100 * (r / c - 1):+.1f}%" if c else "—", f"{r-d:+.2f}", f"{full/base:.2f}×",
                " / ".join(map(str, v.counts(info["alternatives"]))))
        print()
    if second:
        print("## Против дополнительного прохода без навыка\n")
        print("Другая группа рецензентов, те же D и R. Обе правки стартуют из копий той же истории. "
              "Бюджет после развилки не уравнивался. Серии с увеличенным тайм-аутом показаны отдельно.\n")
        head("Проект | D | N | R | N−D | R−D | R−N")
        for (p, stage), info in second.items():
            title = LABEL[p] + (" (отдельно, 1 200 с)" if stage == "again" else "")
            n, d, r = info["means"]
            row(title, f"{d:.2f}", f"{n:.2f}", f"{r:.2f}", f"{n-d:+.2f}",
                f"{r-d:+.2f}", f"{r-n:+.2f}")
        print()


def panel_data(p, stage, file):
    extra = stage in v.SUPPLEMENT
    groups = v.conditions(p, stage)
    labels = [(letter + str(number(name, i)), name)
              for letter, names in zip("NDR" if extra else "CDR", groups)
              for i, name in enumerate(names, 1)]
    records = {}
    for _, name in labels:
        if name.endswith("-before"):
            direct = v.load(v.ROOT / (path(name.removesuffix("-before")) + ".json"))
            records[name] = dict(answer_sha256=direct["draft_sha256"], phase="before",
                                 steps=direct["steps"][:direct["snapshots"][0]["n"]])
        else:
            records[name] = v.load(v.ROOT / (path(name) + ".json"))
    skipped = v.omissions(p, stage)
    grades = v.validate_ratings(v.load(file), sum(groups, []), records, skipped)
    return groups, labels, records, grades, skipped


def panel(p, stage, file):
    extra = stage in v.SUPPLEMENT
    folder = "../architecture/" + p if p in ("jsb", "owui") else p
    groups, labels, records, grades, skipped = panel_data(p, stage, file)
    print(f"## {LABEL[p]} · {STAGE.get(stage, 'разработка ' + stage)}\n")
    print(f"[Запрос]({folder}/question.md) · [Рубрика]({folder}/rubric.md) · "
          f"[Оценки, SHA-256 и порядок]({file.relative_to(v.ROOT).as_posix()})\n")
    if skipped:
        print("**Неполная серия.** В исходной перестановке без текста: "
              + ", ".join(sorted(skipped)) + ". У каждого рецензента эти места пропущены.\n")
    warnings = [(label, records[name]) for label, name in labels
                if records[name].get("empty_path_disclosure")]
    if warnings:
        locations = ", ".join(f"{label}: {r['skill_in_messages']}/{r['requests']}" for label, r in warnings)
        print(f"**В истории есть имя пустой папки** ({locations} запросов), не текст навыка. "
              "[Причина и строгий пересчёт](protocol.md#отсутствие-навыка-и-упоминание-его-имени-в-сообщении-об-отказе). "
              "Основные оценки включают эти тексты. В строгом варианте исключена и правка такого D.\n")
        clean = v.strict_groups(groups, records, same_history=extra)
        if all(clean):
            x, d, r = v.summarize(grades, records, clean)["means"]
            xname = "N" if extra else "C"
            print(f"**Только без упоминания:** {xname} {x:.2f}, D {d:.2f}, R {r:.2f}; "
                  f"R−{xname} {r-x:+.2f}, R−D {r-d:+.2f}.\n")
        else:
            print("В одном из плеч не осталось текстов для строгого сравнения.\n")
    head("План | Среднее /20 | По рецензентам | Группа 1 | 2 | 3 | 4 | 5")
    scores = {}
    for label, name in labels:
        vectors = grades[name]
        totals = list(map(sum, vectors))
        scores[name] = mean(totals)
        parts = [mean(sum(g[j:j+2]) for g in vectors) for j in range(0, 10, 2)]
        row(f"[{label}]({path(name)}.md)", f"{scores[name]:.2f}", " · ".join(map(str, totals)),
            *(f"{x:.2f}" for x in parts))
    print()
    if extra:
        second_table(groups, records, scores)
    else:
        result = v.summarize(grades, records, groups)
        c, d, r = result["means"]
        total, draft, both = result["tokens"]
        if r is None:
            print(f"Только контроль: C **{c:.2f}**, {num(total)} токенов. Нет оценок D и R. "
                  "См. [условия отдельной серии](extension.md).\n")
            phase_table(labels, records)
            return
        gains = ", ".join(f"{x:+.2f}" for x in result["pair_gains"])
        print(f"R−C **{r-c:+.2f}** ({100*result['relative']:+.1f}%). "
              f"R−D **{r-d:+.2f}**, по каждому плану: {gains}.")
        print(f"Токены: контроль {num(total)}, черновик {num(draft)}, "
              f"весь путь до готового файла {num(both)} "
              f"({result['per_plan'][2]/result['per_plan'][0]:.2f}× контроля на готовый план).\n")
    phase_table(labels, records)
    if not extra:
        file_table(groups[-1], records)


def report():
    print("""# Планы, оценки и следы инструментов

**C** — обычный ответ без Striker. **D** — полный план во втором чате до правок. **R** — тот же план после карточек, сохранённый в `answer.md`. Номер у D и R обозначает реальную пару; C написан в отдельном чате. Нажмите на метку, чтобы прочитать сам текст. [Как поставлен опыт](protocol.md) · [Проверить самостоятельно](replay.md).

Каждый рецензент оценивал все тексты своего блока, но в разном порядке. В первой таблице пять групп по 4 балла: текущая реализация, архитектура, корректность, проверяемость, внедрение. Суммы, проценты и средние считаются до округления. В блоках разработки повторно используется один и тот же контроль по проекту: его оценки от разных групп могут отличаться.

**N** — исправление того же D по обычной просьбе без навыка. Это [отдельное сравнение](second-pass.md); D и R оценивают заново. Не складывайте расходы на уже учтённые тексты. N и R сравниваются внутри этого блока, не между разными группами рецензентов.

На этапе R или N затраты в таблице указаны **только за ревизию**. Для сравнения с C к ним прибавлен D. Исключение — прямой запуск s10: в едином чате навык был виден с начала и сам создал файл, D входит в итог. Вход — сумма за обращения с повтором истории, включая кеш, а не длина контекста. Учтены ответы с доступным usage, не цена услуг. Минуты — длительность каждого этапа без ожидания очереди.

В таблице файла: [правки между карточками](replay.md#что-изменилось-между-карточками), число прочитанных карточек / число шагов с ними (норма 14 / 14), отдельность от остальных инструментов, полное чтение файла до карточек и после последней правки. Колонка «Источник» отмечает, после каких из четырёх карточек было новое обращение к проекту до следующей карточки. В v10 это ещё не требовалось. Это не оценка релевантности обращения. Из 13 промежутков между карточками не в каждом нужна правка. Успешные записи после черновика и наблюдавшиеся изменения файла считаются отдельно. Если чат не совпал с файлом побайтно, доступен его полный текст. Оценён сохранённый файл, а не пересказ в чате.
""")
    overview()
    for stage in ORDER:
        folder = v.ROOT / "second" if stage in v.SUPPLEMENT else v.ROOT
        for project in LABEL:
            file = folder / "ratings" / (project + "-" + stage + ".json")
            if file.exists():
                panel(project, stage, file)
    print("## Незавершённые попытки\n")
    for file in sorted((v.ROOT / "stopped").glob("*.json")):
        rec = v.load(file)
        if rec.get("reason") == "repeated_read_groups":
            why = f"Повторяющиеся группы чтения разных файлов: {rec['identical_groups']} шагов подряд."
        elif rec.get("reason") == "request_timeout":
            why = f"Тайм-аут запроса через {rec['failed_request_s']} с."
        else:
            why = f"Длина серии повторных чтений без новой строки: {rec['no_new_lines']}."
        print(f"- [{file.stem}](stopped/{file.name}): прерван до установки навыка. {why} "
              f"За {rec['completed_calls']} ответов с usage известно {num(rec['input'] + rec['output'])} "
              f"токенов, запросов без usage: {rec['unknown_usage']}. Полноценный ответ не появился, "
              "ревизия не начиналась. Нет оценки, подстановки или зачёта нулём.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare rather than print the report")
    args = parser.parse_args()
    buf = StringIO()
    with redirect_stdout(buf):
        report()
    if args.check:
        v.require((v.ROOT / "tables.md").read_text(encoding="utf-8") == buf.getvalue(), "Stale tables.md")
        print("tables.md matches the rating and usage records.")
    else:
        sys.stdout.buffer.write(buf.getvalue().encode("utf-8"))
