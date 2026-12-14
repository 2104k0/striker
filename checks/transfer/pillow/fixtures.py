"""How sensitive are the three existing tiled RGB fixtures named by C2?

Use the wheel documented in diagnostics.md with the 11.3.0 checkout.
The images here are intentionally small; this does not test peak memory.
"""
from math import ceil
from pathlib import Path
import sys

from PIL import Image

from edges import LAN, compare, resize_parts

NAMES = ("tiff_tiled_raw.tif", "tiff_tiled_planar_raw.tif", "tiff_tiled_planar_lzw.tiff")


def check(images):
    assert Image.__version__ == Image.core.PILLOW_VERSION == "11.3.0"
    with Image.open(images / "tiff_adobe_deflate.png") as ref:
        assert ref.mode == "RGB" and ref.size == (278, 374)
        for name in NAMES:
            with Image.open(images / name) as im:
                print(name, im.size, im.tag_v2[322], im.tag_v2[323],
                      im.tag_v2[284], len(im.tile))
                assert im.mode == ref.mode and im.size == ref.size
                assert im.tobytes() == ref.tobytes()
        # All three decode to the same sample array. Run the same two
        # negative controls on it against the native one-shot result.
        for size in [(139, 187), (97, 131)]:
            expected = ref.resize(size, LAN)
            h_then_v = ref.resize((size[0], ref.height), LAN).resize(size, LAN)
            v_then_h = ref.resize((ref.width, size[1]), LAN).resize(size, LAN)
            margin = tuple(ceil(3 * n / out) + 1 for n, out in zip(ref.size, size))
            local = resize_parts(ref, size, margin)
            print(size, margin)
            assert not compare("horizontal first", expected, h_then_v)
            assert compare("vertical first", expected, v_then_h)
            bad = compare("local box", expected, local)
            if size == (139, 187):
                assert not bad
            else:
                assert bad


if __name__ == "__main__":
    check(Path(sys.argv[1]) / "Tests" / "images")
