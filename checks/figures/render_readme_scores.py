#!/usr/bin/env python3
"""Draw the homepage comparison from the checked-in score CSV; no dependencies."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
COHORTS = (
    ("original", "Original", ("JSBSim", "Open WebUI", "ripgrep", "HTTPX")),
    ("extended-timeout", "Longer timeout", ("ripgrep", "HTTPX")),
    ("fresh-cli", "Fresh CLI", ("pytest", "Pillow")),
)

def graphic():
    with (HERE / "series.csv").open(newline="", encoding="utf-8") as f:
        rows = {(r["series"], r["project"]): r for r in csv.DictReader(f)}
    expected = {(key, p) for key, _, projects in COHORTS for p in projects}
    if set(rows) != expected - {("original", "HTTPX")}:
        raise ValueError("The benchmark inventory changed; review the scope before relabeling the figure")
    def t(x, y, s, cls="ink", extra=""):
        return f'<text x="{x}" y="{y}" class="{cls}" {extra}>{escape(s)}</text>'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="492" height="344" viewBox="0 0 492 344" role="img" aria-labelledby="title description">',
           '<title id="title">Does a revised plan beat an independent plain plan?</title>',
           '<desc id="description">Difference on a twenty-point rubric. Bars right of zero favor the reviewed plan. Open WebUI is below zero. Original HTTPX has no final review; the longer-timeout HTTPX run is separate.</desc>',
           '<style>svg{font-family:Arial,Helvetica,sans-serif}.paper{fill:#f5f4ef}.ink{fill:#252722}.muted{fill:#555850}.rule{stroke:#c7c8bd}.zero{stroke:#92958a}.up{fill:#475747}.down{fill:#77402a}.sub{font-size:14px}.series{font-size:15px;font-weight:700}.row{font-size:16px}.val{font:600 16px Arial,Helvetica,sans-serif;font-variant-numeric:tabular-nums}.title{font-size:18px;font-weight:600}@media(prefers-color-scheme:dark){.paper{fill:#262724}.ink{fill:#edece2}.muted{fill:#c0c2b5}.rule{stroke:#50524a}.zero{stroke:#899184}.up{fill:#b0c0a5}.down{fill:#d89973}}</style>',
           '<rect class="paper" width="492" height="344"/>',
           t(18,26,"Revised minus ordinary plan","ink title"),
           t(18,45,"Points on a 20-point rubric","muted sub")]
    zero, step = 285, 40
    for n in (-3,0,3):
        x = zero + n * step
        out.append(t(x,63,("−3" if n<0 else "+3" if n>0 else "0"),"muted sub",'text-anchor="middle"'))
    y = 83
    for key, title, projects in COHORTS:
        out.append(t(18, y, title, "muted series"))
        first = y + 19
        last = first + (len(projects)-1)*22
        out.append(f'<path d="M{zero} {first-11}V{last+3}" class="zero" fill="none"/>')
        for j, p in enumerate(projects):
            yy=first+j*22
            out.append(t(18,yy+3,p,"ink row"))
            r=rows.get((key,p))
            if r is None:
                out.append(t(465,yy+3,"no final file","muted sub",'text-anchor="end"'))
                continue
            delta=Decimal(r["revision_minus_control"])
            if abs(Decimal(r["revision_score"])-Decimal(r["control_score"])-delta) > Decimal(".011"):
                raise ValueError(f"Published difference disagrees for {p}")
            amt=abs(delta)*step
            x=zero-amt if delta<0 else zero
            signed=("−" if delta<0 else "+")+f"{abs(delta):.2f}"
            out.append(f'<rect x="{x}" y="{yy-8}" width="{amt}" height="9" class="{"down" if delta<0 else "up"}"/>')
            out.append(t(465,yy+3,signed,"ink val",'text-anchor="end"'))
        y = last + 30
        if key != COHORTS[-1][0]:
            out.append(f'<path d="M18 {last+12}h456" class="rule" fill="none"/>')
    out.append("</svg>")
    return "\n".join(out)+"\n"

if __name__ == "__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args=ap.parse_args()
    path=HERE/"review-vs-plain.svg"
    svg=graphic().encode("utf-8")
    if args.check:
        if path.read_bytes()!=svg:
            raise SystemExit("README chart differs from the recorded score data")
        print("README scores: all seven comparisons and one missing file verified")
    else:
        path.write_bytes(svg)
