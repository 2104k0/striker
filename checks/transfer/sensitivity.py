"""Descriptive sensitivity only. Never score missing runs or replace the transfer decision."""
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
import tempfile

import checks as t


def select(row, key, controls, revisions, judges):
    """Keep D and R paired, allowing independently drawn controls."""
    def totals(section):
        sizes = (controls, revisions, revisions)
        return [sum(sum(row["grades"][key + "-" + tag.format(i)][judge][section])
                    for i in choices for judge in judges)
                for tag, choices in zip(t.TAG.values(), sizes, strict=True)]

    if not judges or not controls or len(controls) != len(revisions):
        raise ValueError("Unbalanced sensitivity check")
    return {"strict": row["strict"], "totals": totals(slice(None)), "core": totals(slice(2, 8))}


def contrast(rows, key, section):
    c, d, r = map(sum, zip(*(row[section] for row in rows.values()), strict=True))
    if key == "R vs C %":
        return 100 * (r - c) / c
    if key == "R-C":
        return r - c
    if key == "R-D":
        return r - d
    raise ValueError(key)


def describe(name, cases, votes, size):
    """All differences use integer sums before converting to points."""
    if len(cases) != size:
        raise ValueError("Not all choices present")
    print(f"{name}: {len(cases)} combinations")
    for section in ("totals", "core"):
        for label in ("R-C", "R-D", "R vs C %"):
            if label.endswith("%") and section != "totals":
                continue
            values = [contrast(rows, label, section) for rows in cases]
            divisor = 1 if label.endswith("%") else votes * len(t.PROJECTS)
            wins = sum(x > 0 for x in values)
            losses = sum(x < 0 for x in values)
            ties = len(cases) - wins - losses
            print(f"  {section} {label}: {min(values)/divisor:+.3f} to "
                  f"{max(values)/divisor:+.3f}; wins/ties/losses {wins}/{ties}/{losses}")
    print("  satisfying the same numerical inequalities with strict CLI:",
          sum(t.approved(rows) for rows in cases))


def main():
    with tempfile.TemporaryDirectory() as work, redirect_stdout(StringIO()):
        candidate = t.reconstruct(work)
        sessions = set()
        rows = {p: t.panel(p, candidate, sessions) for p in t.PROJECTS}
    projects = tuple(rows)
    judges = tuple(range(6))
    for p, data in rows.items():
        full = select(data, p, t.NUMBERS, t.NUMBERS, judges)
        if any(full[k] != data[k] for k in ("totals", "core", "strict")):
            raise ValueError("All-run reconstruction mismatch")
    if not all(data["strict"] for data in rows.values()):
        print("Warning: at least one strict CLI check failed. No subset can reverse this.")

    # One of two independent controls and one of two D/R pairs per project.
    choices = list(product(t.NUMBERS, repeat=2))
    singles = [
        {p: select(rows[p], p, [c], [r], judges)
         for p, (c, r) in zip(projects, pair, strict=True)}
        for pair in product(choices, repeat=len(rows))
    ]
    describe("One C and one D/R per project", singles, len(judges), 16)

    # Both runs. Leave one of six grading sessions out in each project.
    omissions = [
        {p: select(rows[p], p, t.NUMBERS, t.NUMBERS, [j for j in judges if j != drop])
         for p, drop in zip(projects, exclusions, strict=True)}
        for exclusions in product(judges, repeat=len(rows))
    ]
    describe("Two C and two D/R; omit one rater per project", omissions, 2 * (len(judges) - 1), 36)
    print("These are overlapping subsets, not independent trials or confidence intervals.")


if __name__ == "__main__":
    main()
