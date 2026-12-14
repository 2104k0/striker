"""Does the reference call leave a fresh input? Which rows belong to an identity band?

Run from the checked release of Pillow. The companion bands.c obtains the
source indices directly from the native coefficient code of the same version.
"""
from pathlib import Path
import tempfile

from PIL import Image

from edges import LAN, tiled


def state(im):
    return im._im is not None, im.fp is not None, len(im.tile)


def main():
    assert Image.__version__ == "11.3.0"
    x, y = 277, 173
    data = bytes(v for j in range(y) for i in range(x) for v in (i % 256, j, (i + j) % 256))
    with tempfile.TemporaryDirectory() as work:
        file = Path(work) / "tiled.tif"
        file.write_bytes(tiled(Image.frombytes("RGB", (x, y), data)).getvalue())
        with Image.open(file) as src:
            print("fresh", state(src))
            assert state(src) == (False, True, 198)
            whole = src.resize((81, 59), LAN, None)
            print("after reference", state(src))
            assert state(src) == (True, False, 0)
            # Literal fallback in D1. No proposed API is used here.
            result = Path(work) / "fallback.tif"
            src.resize((81, 59), LAN, None).save(result, format="TIFF")
            with Image.open(result) as reopened:
                assert reopened.tobytes() == whole.tobytes()
        with Image.open(file) as src:
            print("independent open", state(src))
            assert state(src) == (False, True, 198)
            ref = src.resize((81, y), LAN).crop((0, 40, 81, 45))
            # Union of vertical bounds for the nominal 173 -> 173 pass
            # at output rows 40..44, measured by bands.c.
            raw = src.crop((0, 38, x, 48)).resize((81, 10), LAN)
            head = raw.crop((0, 0, 81, 5))
            actual = raw.crop((0, 2, 81, 7))
            bad = sum(a != b for a, b in zip(head.getdata(), ref.getdata(), strict=True))
            print("ten rows instead of five", raw.size, "wrong if kept first five", bad)
            print("green wanted, first, adjusted", *(a.getpixel((0, 0))[1] for a in (ref, head, actual)))
            assert bad == 405 and actual.tobytes() == ref.tobytes()


if __name__ == "__main__":
    main()
