"""Audit the incomplete transfer *as observed*, without relaxing the full test.

The frozen checks.py requires four completed comparisons. Here the second review
in each project is absent, never a zero or a replacement. Session 02's last pytest
file is rated only in its own diagnostic. No network, provider or raw logs needed.
"""
import argparse
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from itertools import product
import json
from statistics import mean
import tempfile

import checks as t
from report import gain, header, row, score, signs

v, require, ROOT = t.v, t.require, t.ROOT
STOPPED = {
    "pytest": "d69966810a58170385d412cfda821f17e29018ca7d824958aaf392ed8ff73975",
    "pillow": "7497b98ca0f17314485d30e241bc011ee7de9845992c15d195d675a6300953c7",
}
LABEL = {"pytest": "pytest", "pillow": "Pillow"}


def timestamps(rec):
    begin = datetime.fromisoformat(rec["start_utc"]).timestamp()
    return begin, begin + rec["elapsed_s"]


def interrupted(p, c, d, package):
    """Verify the two Plan responses and the surviving prefix of the review separately."""
    name = f"{p}-f02"
    path = ROOT / "stopped" / (name + ".json")
    require(v.file_hash(path) == STOPPED[p], f"{name}: stopped receipt changed")
    rec = v.load(path)
    require(not any((ROOT / p / ("f02." + ext)).exists() for ext in ("json", "md")),
            f"{name}: unexpected substitute for a missing review")
    require(rec["run"] == name and rec["phase"] == "interrupted review" and rec["launcher"] is True
            and rec["launcher_rc"] is None and rec["stdout_bytes"] == 0 and rec["final_answer"] is False
            and "answer_sha256" not in rec, f"{name}: not an interruption")
    expected = {"group": name, "request_timeout_ms": 1200000, "registration": t.REGISTRATION,
                "launcher_revision": t.LAUNCHER}
    require(c["comparison"] == d["comparison"] == rec["comparison"] == expected, "Different group")
    for key in ("prompt", "user_sha256", "temperature", "agent", "tools", "revision", "max_tokens",
                "model", "model_evidence", "opencode", "catalog", "project"):
        require(c[key] == d[key], f"{name}: different Plan {key}")
    require(v.check_calendar(c) == v.check_calendar(d), f"{name}: different Plan system")
    for key in ("project", "revision", "temperature", "model", "opencode"):
        require(d[key] == rec[key], f"{name}: different review {key}")
    require(rec["user_sha256"] == [v.audit.digest(json.dumps(x, ensure_ascii=False))
                                   for x in (d["prompt"], rec["prompt"])], "Different continuation")
    require(rec["prior_tool_calls"] == sum(len(s["tools"]) for s in d["steps"])
            and rec["prior_tool_calls"] > 0 and rec["initial_messages"] > 3, "Missing history")
    begin = datetime.fromisoformat(rec["start_utc"]).timestamp()
    end = datetime.fromisoformat(rec["last_heartbeat_utc"]).timestamp()
    last = datetime.fromisoformat(rec["last_request_utc"]).timestamp()
    require(timestamps(c)[1] <= timestamps(d)[0] + .002 and timestamps(d)[1] <= begin + .002
            and begin <= last <= end and abs(end - begin - rec["elapsed_lower_bound_s"]) < .002,
            f"{name}: timing mismatch")
    require(rec["draft_sha256"] == d["answer_sha256"] and rec["package_sha256"] == v.package_hash(package)
            and rec["agent"] == "review", "Different file or package")
    v.audit.catalog(rec["catalog"], True)
    steps = rec["steps"]
    require(rec["requests"] == len(steps) + 1 and rec["unknown_usage"] == 1
            and rec["completed_calls"] == len(steps), "Missing in-flight call")
    for k in ("input", "output", "cached"):
        require(rec[k] == sum(s[k] for s in steps) and 0 <= rec["cached"] <= rec["input"], "Wrong usage")
    src = (ROOT / p / "f02-draft.md").read_bytes().decode()
    events = rec["snapshots"]
    require(len(events) == 1 + rec["changes"] and events[0]["n"] == 0
            and events[0]["sha256"] == rec["draft_sha256"]
            and events[-1]["sha256"] == rec["last_partial_sha256"], "Wrong snapshots")
    edits = ROOT / "changes" / (name + ".json")
    if not steps:
        require(p == "pillow" and not rec["card_steps"] and rec["session_sha256"] is None
                and not rec["changes"] and not path.with_suffix(".md").exists() and not edits.exists(),
                "No completed review steps or new Pillow text")
        v.changes.replay(src, [], events)
        return rec, {}
    require(p == "pytest" and rec["session_sha256"] == d["session_sha256"], "Changed session")
    versions = v.changes.replay(src, v.load(edits), events)
    require(versions[-1].encode() == path.with_suffix(".md").read_bytes(), "Wrong partial text")
    order = v.audit.card_routes(package)
    sequence, marks, writes, last_reads = [], [], [], []
    for n, step in enumerate(steps, 1):
        require(n == step["n"] and step["end"] == "tool-calls" and step["tools"], "Incomplete step")
        for tool in step["tools"]:
            kind = tool["tool"]
            file = tool.get("path", "")
            require(tool["ok"], "Unexpected failed tool")
            if kind == "skill":
                body = (package / "SKILL.md").read_text().split("---\n", 2)[-1].strip()
                require(tool["name"] == "striker" and tool["body_sha256"] == v.audit.digest(body), "Skill")
            elif kind == "edit":
                require(file == v.WORK, "Write outside scratch")
                writes.append(n)
            elif file.startswith("@skill/references/"):
                kind = "card"
                file = file.split("references/", 1)[1]
                require(tool["tool"] == "read" and file in order
                        and v.file_hash(package / "references" / file) == tool["sha256"], "Different card")
                marks.append(n)
            elif file == v.WORK:
                require(kind in {"read", "grep"}, "Non-read scratch tool")
                kind = "draft" if kind == "read" else "search-draft"
                if n > events[-1]["n"] and "after" in tool.get("ranges", {}):
                    last_reads.append(tool["ranges"]["after"])
            else:
                require(kind in {"read", "grep"} and not file.startswith(("/", "@")), "Source tool")
                kind = "source"
            sequence.append((n, kind, file, True))
    metrics = v.audit.trace_metrics(sequence, order)
    expected_steps = [event["n"] for event in events[1:]]
    require(marks == rec["card_steps"] and writes == expected_steps and len(writes) == 39,
            "Incorrect edit history")
    require(sequence[0][1] == "skill" and sum(s[1] == "skill" for s in sequence) == 1
            and steps[1]["tools"][0]["matches"] == ["before"] and metrics["read_before_cards"]
            and metrics["ordered"] and metrics["isolated"] and metrics["card_turns"] == 14,
            "Missing draft, activation or card")
    require(last_reads == [[36, 215, 374], [216, 374, 374]]
            and not v.audit.complete(last_reads), "Partial readback, not a final response")
    metrics.update(v.audit.checkpoints(sequence, order, package))
    return rec, metrics


def collect(p, package, sessions):
    (c, _), (d, _), (r, metrics) = [t.inspect(p, "01", phase, package) for phase in t.TAG]
    ok = t.validate_invocation(c, d, r, metrics)
    require(ok == (p == "pillow"), "Unexpected first CLI outcome")
    (c2, _), (d2, _) = [t.inspect(p, "02", phase, package) for phase in ("control", "draft")]
    for x in (c, d, c2, d2):
        require(x["session_sha256"] not in sessions, "Plan session reused")
        sessions.add(x["session_sha256"])
    stopped, partial = interrupted(p, c2, d2, package)
    keep = (c, d, r, c2, d2)
    items = {x["run"]: x for x in keep}
    name = stopped["run"]
    grades = v.validate_ratings(v.load(ROOT / "ratings" / (p + "-transfer.json")),
                                list(items), items, {name: name})
    diagnostic = None
    if p == "pytest":
        # Adapter for the rating validator only. This is a digest of a surviving
        # file, not evidence of a final model response or a successful command.
        records = {c2["run"]: c2, d2["run"]: d2,
                   name: {"answer_sha256": stopped["last_partial_sha256"]}}
        scores = v.validate_ratings(v.load(ROOT / "ratings" / "pytest-lastfile.json"),
                                    list(records), records)
        diagnostic = [scores[x] for x in records]
    return dict(entries=keep, g=[grades[x] for x in items], metrics=metrics, strict=False,
                first=ok, stopped=stopped, partial=partial, diagnostic=diagnostic)


def audit():
    with tempfile.TemporaryDirectory() as work, redirect_stdout(StringIO()):
        package = t.reconstruct(work)
        sessions = set()
        results = {p: collect(p, package, sessions) for p in t.PROJECTS}
    require(len(sessions) == 8 and not t.approved(results), "An incomplete series cannot pass")
    return results


def first_row(label, trials):
    """The two first-file comparisons only: one (C1,D1,R1) per project."""
    grouped = [sum((trial["g"][j] for trial in trials), []) for j in range(3)]
    a, b, c = map(score, grouped)
    core = " / ".join(f"{score(g, slice(2, 8)):.2f}" for g in grouped)
    costs = [sum(v.usage(trial["entries"][j]) for trial in trials) for j in range(3)]
    row(label, f"{a:.2f}", f"{b:.2f}", f"{c:.2f}", f"{c-a:+.2f}", gain(c, a),
        f"{c-b:+.2f}", core, f"{sum(costs[1:])/costs[0]:.2f}×")


def details(p, data):
    print(f"\n## {LABEL[p]}\n")
    print(f"[Задача]({p}/question.md) · [Критерии]({p}/rubric.md) · "
          f"[Порядок и векторы оценок](ratings/{p}-transfer.json)\n")
    header("План | Из 20 | Из 12 | Средние по критериям 1–10 | Трасса | Запросов | Без usage | Вход | В т. ч. кеш | Выход | Мин")
    for label, rec, g in zip(("C1", "D1", "R1", "C2", "D2"), data["entries"], data["g"], strict=True):
        tag = rec["run"].split("-", 1)[1]
        criteria = " · ".join(f"{mean(x):.2f}" for x in zip(*g, strict=True))
        counts = [sum(s[k] for s in rec["steps"]) for k in ("input", "cached", "output")]
        row(f"[{label}]({p}/{tag}.md)", f"{score(g):.2f}", f"{score(g, slice(2, 8)):.2f}",
            criteria, f"[JSON]({p}/{tag}.json)", rec["requests"], rec["requests"] - len(rec["steps"]),
            *counts, f"{rec['elapsed_s']/60:.1f}")
    stop = data["stopped"]
    row("R2: прервано", "—", "—", "—", f"[JSON](stopped/{p}-f02.json)", stop["requests"],
        stop["unknown_usage"], stop["input"], stop["cached"], stop["output"],
        f"≥{stop['elapsed_lower_bound_s']/60:.1f}")
    c, d, r, c2, _ = data["g"]
    print("\nВыигрыш / ничья / проигрыш по одному тексту в каждой из шести сессий: "
          f"R1 против C1 **{signs(r,c)}**, против D1 **{signs(r,d)}**, против C2 **{signs(r,c2)}**. "
          f"Относительно среднего двух C: **{gain(score(r), (score(c) + score(c2))/2)}**. "
          "Это проверка зависимости от выбора обычного ответа, не альтернативный итог.\n")
    met, rec = data["metrics"], data["entries"][2]
    print(f"R1: [правки](changes/{p}-f01.json) — {met['changes']}; "
          f"карточек / отдельных ходов: {met['cards']} / {met['card_turns']}; "
          f"между карточками с обращением к коду: {met['source_intervals']} из 13. "
          f"Исходный план прочитан полностью: {yes(met['read_original'])}. "
          f"Последняя версия прочитана полностью: {yes(met['read_updated'])}. "
          f"Код процесса: {rec['launcher_rc']}. stdout = файл: {yes(rec['stdout_matches'])}. "
          f"Чат = файл: {yes(rec['chat_matches'])}. Строгая проверка команды: {yes(data['first'])}.")


def yes(value):
    return "да" if value else "**нет**"


def sensitivity(results):
    """No fake second pair. Only vary existing controls and leave out one rater."""
    both = list(results.values())
    choices = [sum(score(d["g"][i]) for d, i in zip(both, a, strict=True))
               for a in product((0, 3), repeat=2)]
    r = sum(score(d["g"][2]) for d in both)
    print("\n## Зависимость от выбора текстов и оценщиков\n")
    print("Оставляем те же R1. Четыре сочетания C1 или C2 на двух проектах: "
          f"от **{gain(r, max(choices))}** до **{gain(r, min(choices))}**. "
          f"Если использовать среднее обоих C каждого проекта: **{gain(r, mean(choices))}**.\n")
    omit = []
    for drops in product(range(6), repeat=2):
        sums = [sum(sum(x) for d, j in zip(both, drops, strict=True)
                    for k, x in enumerate(d["g"][i]) if j != k) for i in range(3)]
        c, d, r = sums
        omit.append(((r / c - 1) * 100, (r - d) / 10))
    x, y = zip(*omit, strict=True)
    print("Для первых троек исключаем по одной оценочной сессии на проект: 36 вариантов. "
          f"R1 к C1: от {min(x):+.2f}% до {max(x):+.2f}%; "
          f"R1−D1: от {min(y):+.2f} до {max(y):+.2f} балла. "
          "Это пересекающиеся выборки, не доверительные интервалы. Полный перебор с R2 невозможен.")


def report():
    results = audit()
    print("# Доступные результаты и два пропуска\n")
    print("[Условия](protocol.md) · [Версия](freeze.json) · [Ревизии](projects.json) · [Подсчёт](gaps.py)\n")
    print("**Перенос не подтверждён.** Из четырёх запусков только один прошёл строгую проверку. "
          "В одном сохранён ответ, но команда отклонила журнал. Ещё два оборвались без конечного ответа. "
          "Пропуски оставлены пустыми в исходном порядке показа; за них нет баллов, даже нулевых.\n")
    print("C — отдельный обычный план, D — ещё один готовый ответ без навыка, R — редакция D. "
          "Ниже только первые тройки с доступным итоговым файлом, не полная выборка. "
          "Проценты и разности рассчитаны до округления. В затратах по токенам у R учтён его D.\n")
    header("Проект | C1 | D1 | R1 | R1−C1 | К C1 | R1−D1 | Критерии 3–8 C1 / D1 / R1 | (D1+R1)/C1")
    for key, data in results.items():
        first_row(LABEL[key], [data])
    first_row("Две первые тройки", list(results.values()))
    all_entries = [q for data in results.values() for q in (*data["entries"], data["stopped"])]
    calls = sum(q["requests"] for q in all_entries)
    known = sum(len(q["steps"]) for q in all_entries)
    tokens = sum(v.usage(q) for q in all_entries)
    print(f"\nВключая вторые запуски: {calls} обращений, {known} с usage, {calls-known} без него. "
          f"Известно {tokens} токенов: вход, включая кеш, плюс выход. "
          "Для пропущенных usage стоимость неизвестна; ноль не подставляем. В подробных таблицах у R только сама правка.")
    for p, data in results.items():
        details(p, data)
    sensitivity(results)
    print("\n## Дополнительная диагностика: оставшийся файл pytest\n")
    print("Не входит в сравнение выше. Другие три сессии оценили "
          "[C2](pytest/b02.md), [D2](pytest/f02-draft.md) и [снимок P2](stopped/pytest-f02.md). "
          "[Векторы](ratings/pytest-lastfile.json) · [Правки](changes/pytest-f02.json). "
          "Это не ответ R2 и не способ заполнить пропуск.\n")
    header("Текст | Из 20 | Из 12 | Баллы отдельных сессий")
    for title, g in zip(("C2", "D2", "P2"), results["pytest"]["diagnostic"], strict=True):
        row(title, f"{score(g):.2f}", f"{score(g, slice(2,8)):.2f}", " / ".join(map(str, map(sum, g))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    buffer = StringIO()
    with redirect_stdout(buffer):
        report()
    if args.check:
        require(buffer.getvalue() == (ROOT / "tables.md").read_text(encoding="utf-8"), "Stale table")
        print("Verified 10 completed texts, two omissions, 12 primary and three diagnostic sessions.")
        print("Strict transfer gate: NOT PASSED. No score or substitution for the missing reviews.")
    else:
        print(buffer.getvalue(), end="")
