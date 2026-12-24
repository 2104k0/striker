#!/usr/bin/env python3
"""Regenerate the README's two actual pixel-difference grids. No model or network.

Requires Pillow; the original benchmark used 11.3.0. This draws an oracle for
a small example, not a streaming implementation or a memory benchmark.
"""
import argparse
from pathlib import Path
import sys
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "transfer" / "pillow"))
from PIL import Image  # noqa: E402
from box_oracle import BOX, LAN, SIZE, roundtrip, tiled  # noqa: E402


def masks():
    data = bytes(v for y in range(100) for x in range(100) for v in (x, y, x + y))
    fixture = Image.frombytes("RGB", (100, 100), data)

    def opened():
        return Image.open(tiled(fixture, 16))

    with opened() as img:
        reference = img.resize(SIZE, LAN, BOX).tobytes()
    with opened() as img:
        crop = roundtrip(img.crop(BOX).resize(SIZE, LAN))
    with opened() as img:
        parts = Image.new("RGB", SIZE)
        for y in range(10):
            for x in range(10):
                a, b = 20 + 6 * x, 20 + 6 * y
                parts.paste(img.resize((1, 1), LAN, (a, b, a + 6, b + 6)), (x, y))
        local = roundtrip(parts)

    result = [[reference[i:i + 3] != candidate[i:i + 3] for i in range(0, 300, 3)]
              for candidate in (crop, local)]
    if [sum(m) for m in result] != [51, 0] or sum(result[0][::10]) != 10:
        raise ValueError("This Pillow build does not reproduce the archived oracle")
    return result


def graphic():
    left, right = masks()
    def txt(x, y, content, cls):
        return f'<text x="{x}" y="{y}" class="{cls}">{escape(content)}</text>'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="492" height="226" viewBox="0 0 492 226" role="img" aria-labelledby="title description">',
           '<title id="title">Two shortcuts on the same Pillow resize fixture</title>',
           '<desc id="description">Each grid contains 100 output pixels. Dark marked cells differ from the whole-image reference. Crop before resize: 51. Resize in local boxes on the original: zero on this integer-grid input.</desc>',
           '<style>',
           'svg{font-family:Arial,Helvetica,sans-serif}.paper{fill:#f5f4ef}.ink{fill:#252722}.muted{fill:#555850}.rule{stroke:#c8c8bd}.cell{fill:#dfdfd5}.bad{fill:#77402a}.mark{stroke:#fff8e9;stroke-width:1.2}.head{font-size:20px;font-weight:600}.measure{font-size:17px;font-weight:600}.key{font-size:14px}',
           '@media(prefers-color-scheme:dark){.paper{fill:#262724}.ink{fill:#edece2}.muted{fill:#c0c2b5}.rule{stroke:#50524a}.cell{fill:#50534b}.bad{fill:#d89973}.mark{stroke:#332b24}}',
           '</style>', '<rect class="paper" width="492" height="226"/>',
           '<path class="rule" d="M247 14v194" fill="none"/>']
    for ox, mask, name in ((20, left, "Crop first"), (267, right, "Use local boxes")):
        out.append(txt(ox, 32, name, "ink head"))
        for i, bad in enumerate(mask):
            x, y = ox + 12 * (i % 10), 47 + 12 * (i // 10)
            out.append(f'<rect class="{"bad" if bad else "cell"}" x="{x}" y="{y}" width="10" height="10"/>')
            if bad:
                out.append(f'<path class="mark" d="M{x+3} {y+7}l4 -4"/>')
        out.extend([txt(ox, 189, f"{sum(mask)} / 100 differ", "ink measure"),
                    txt(ox, 209, ("Shortcut detected" if any(mask) else "Shortcut not detected"), "muted key")])
    out.append("</svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="Compare generated SVG to checked-in bytes")
    args = ap.parse_args()
    file = HERE / "pillow-pixel-test.svg"
    expected = graphic().encode("utf-8")
    if args.check:
        if file.read_bytes() != expected:
            raise SystemExit("README figure differs from the measured pixel masks")
        print("Pillow README figure: both 10x10 masks verified")
    else:
        file.write_bytes(expected)
