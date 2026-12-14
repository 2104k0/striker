"""Check the proposed crop oracle against two distinct wrong algorithms.

Use Pillow from the test revision. The algorithms here are negative controls;
neither implements streaming nor measures process memory.
"""
from io import BytesIO
from pathlib import Path
import tempfile

from PIL import Image

from edges import LAN, tiled

BOX = (20, 20, 80, 80)
SIZE = (10, 10)


def roundtrip(image):
    encoded = BytesIO()
    image.save(encoded, format="TIFF", compression="raw")
    with Image.open(encoded) as reopened:
        assert reopened.mode == "RGB"
        return reopened.tobytes()


def different(ref, candidate):
    assert candidate.size == SIZE
    actual = roundtrip(candidate)
    bad = [i // 3 for i in range(0, len(ref), 3) if ref[i:i + 3] != actual[i:i + 3]]
    return len(bad), sum(i % SIZE[0] == 0 for i in bad), tuple(actual[:3])


def check(pattern):
    if pattern == "R1":
        data = bytes(v for y in range(100) for x in range(100) for v in (x, y, x + y))
    else:
        # Source stripe lies outside BOX, within support of its first column.
        data = bytes(v for y in range(100) for x in range(100)
                     for v in (255 * (x < 20), 0, 0))
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "tiled.tif"
        path.write_bytes(tiled(Image.frombytes("RGB", (100, 100), data), 16).getvalue())
        with Image.open(path) as src:
            ref = src.resize(SIZE, LAN, BOX).tobytes()
        with Image.open(path) as src:
            cropped = src.crop(BOX).resize(SIZE, LAN)
        with Image.open(path) as src:
            # Evaluate one pixel at a time, using the original image each
            # time but a different local box. All coordinates happen to be
            # exact integers and the grid still has exactly step 6.
            chunks = Image.new("RGB", SIZE)
            for y in range(10):
                for x in range(10):
                    x0, y0 = 20 + 6 * x, 20 + 6 * y
                    box = (x0, y0, x0 + 6, y0 + 6)
                    chunks.paste(src.resize((1, 1), LAN, box), (x, y))
        a, b = different(ref, cropped), different(ref, chunks)
        print(pattern, "ref", tuple(ref[:3]), "crop", a, "local boxes", b)
        return a, b


if __name__ == "__main__":
    a, b = check("R1")
    assert a == (51, 10, (23, 23, 46)) and b == (0, 0, (22, 22, 44))
    a, b = check("contrast")
    assert a == (20, 10, (0, 0, 0)) and b == (0, 0, (17, 0, 0))
