"""Regenerate the transfer evidence table from checked receipts, not rounded scores."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from statistics import mean
import tempfile

import checks as t

v = t.v
LABEL = {"pytest": "pytest", "pillow": "Pillow"}
YES = {True: "да", False: "**нет**"}


def row(*values):
    print("|", " | ".join(map(str, values)), "|")


def header(text):
    labels = text.split(" | ")
    row(*labels)
    row(*["---"] * len(labels))


def score(values, segment=slice(None)):
    return mean(sum(a[segment]) for a in values)


def signs(a, b):
    """Per-reviewer wins / ties / losses, never independent model runs."""
    diff = [sum(x) - sum(y) for x, y in zip(a, b, strict=True)]
    return "/".join(map(str, (sum(n > 0 for n in diff), diff.count(0), sum(n < 0 for n in diff))))


def gain(a, b):
    return f"{100 * (a / b - 1):+.1f}%" if b else "—"


def summary(title, result, n):
    c, d, r = (k / n for k in result["totals"])
    core = " / ".join(f"{k / n:.2f}" for k in result["core"])
    cost, draft, revision = result["costs"]
    row(title, f"{c:.2f}", f"{d:.2f}", f"{r:.2f}", f"{r - c:+.2f}", gain(r, c),
        f"{r - d:+.2f}", core, f"{(draft + revision) / cost:.2f}×")


def project(key, result):
    entries, grades, checks = result["entries"], result["grades"], result["checks"]
    print(f"\n## {LABEL[key]}\n")
    print(f"[Вопрос]({key}/question.md) · [Критерии 1–10]({key}/rubric.md) · "
          f"[Оценки и порядок показа](ratings/{key}-transfer.json)\n")
    header("Запуск | C | D | R | R−C | R−D | R против C: +/=/- | R против D: +/=/-")
    for i in t.NUMBERS:
        c, d, r = [grades[key + "-" + z.format(i)] for z in t.TAG.values()]
        a, b, e = map(score, (c, d, r))
        row(i, f"{a:.2f}", f"{b:.2f}", f"{e:.2f}", f"{e-a:+.2f}", f"{e-b:+.2f}", signs(r, c), signs(r, d))
    print("\nКаждый голос сравнивает два текста в одной панели. Шесть голосов не означают "
          "шесть независимых прогонов планировщика. Суммы 3–8 выделены отдельно.\n")
    header("Текст | Из 20 | Из 12 | Средние по критериям 1–10 | Трасса | Всего запросов | Без usage | Вход | В т. ч. кеш | Выход | Мин")
    for i in t.NUMBERS:
        for label, tag in zip("CDR", t.TAG.values(), strict=True):
            slug = tag.format(i)
            name = key + "-" + slug
            rec = entries[name]
            g = grades[name]
            avg = " · ".join(f"{mean(criterion):.2f}" for criterion in zip(*g, strict=True))
            usage = [sum(s[k] for s in rec["steps"]) for k in ("input", "cached", "output")]
            row(f"[{label}{i}]({key}/{slug}.md)", f"{score(g):.2f}", f"{score(g, slice(2, 8)):.2f}", avg,
                f"[JSON]({key}/{slug}.json)", rec["requests"], rec["requests"] - len(rec["steps"]),
                *usage, f"{rec['elapsed_s']/60:.1f}")
    print("\nУ R только расход правки, без D. Чат дан отдельно, если отличается от оценённого файла. "
          "«Строго» включает проверку команды, неизменного начала и порядка карточек. "
          "«С кодом» — число промежутков между карточками с успешным обращением к проекту. "
          "Не учитывает уже прочитанное в D и проверки после последней карточки.\n")
    header("Правка | Карточек / ходов | Полное чтение до / после | С кодом / 13 | Изменений файла | Строго | stdout = файл | Чат = файл")
    for i in t.NUMBERS:
        name = key + "-f" + i
        rec = entries[name]
        metrics, passed = checks[name]
        chat = "да" if rec["chat_matches"] else f"[нет]({key}/f{i}-chat.md)"
        row(f"[R{i}](changes/{name}.json)", f"{metrics['cards']} / {metrics['card_turns']}",
            f"{YES[metrics['read_original']]} / {YES[metrics['read_updated']]}",
            metrics["source_intervals"], metrics["changes"], YES[passed], YES[rec["stdout_matches"]], chat)


def generate():
    with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        package = t.reconstruct(tmp)
        sessions = set()
        results = {k: t.panel(k, package, sessions) for k in t.PROJECTS}
    print("# Планы, оценки и проверка команды\n")
    print(f"[Пакет {t.FREEZE['selected']}](freeze.json) · [Протокол](protocol.md) · [Ревизии](projects.json)\n")
    print("C — независимый обычный ответ. D — другой готовый ответ без навыка. R — его правка карточками. "
          "По два запуска на проект, по шесть оценок каждого ответа. В сравнении расходов к R прибавлен D, "
          "кеш входит в исходный счётчик входа. Обращения без usage не считаются бесплатными: "
          "приведены суммы только известных токенов, отношение в последней строке — по суммам. Проценты и разности рассчитаны до округления.\n")
    header("Проект | C | D | R | R−C | К C | R−D | Критерии 3–8 C / D / R | (D+R)/C токены")
    for k, result in results.items():
        summary(LABEL[k], result, 12)
    combined = {key: [sum(x) for x in zip(*(r[key] for r in results.values()), strict=True)]
                for key in ("totals", "core", "costs")}
    summary("Среднее, равные веса", combined, 24)
    print(f"\nВсе условия проверки переноса выполнены: {YES[t.approved(results)]}. "
          "Это результат на двух задачах, не прогноз для других проектов.")
    for k, result in results.items():
        project(k, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = StringIO()
    with redirect_stdout(output):
        generate()
    if args.check:
        t.require(output.getvalue() == (t.ROOT / "tables.md").read_text(encoding="utf-8"), "tables.md is stale")
        print("Transfer table matches the checked traces and scores.")
    else:
        print(output.getvalue(), end="")
