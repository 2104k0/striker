"""Numerical counterexamples on a small tiled RGB TIFF, using Pillow 11.3.0.

This deliberately loads the complete image: it is an oracle, not a streaming
implementation or a memory benchmark.
"""
from io import BytesIO
from math import ceil, floor, pi, sin
from struct import pack, unpack

from PIL import Image


LAN = Image.Resampling.LANCZOS


def tiled(image, side=16):
    """Build a little-endian, uncompressed, chunky, one-frame, tiled TIFF."""
    w, h = image.size
    blocks = [
        image.crop((x, y, x + side, y + side)).tobytes()
        for y in range(0, h, side)
        for x in range(0, w, side)
    ]
    count, size = len(blocks), side * side * 3
    assert count > 1
    n_fields = 11
    bits = 8 + 2 + 12 * n_fields + 4
    offsets = bits + 6
    sizes = offsets + count * 4
    first = sizes + count * 4
    records = [
        (256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, bits),
        (259, 3, 1, 1), (262, 3, 1, 2), (277, 3, 1, 3), (284, 3, 1, 1),
        (322, 4, 1, side), (323, 4, 1, side),
        (324, 4, count, offsets), (325, 4, count, sizes),
    ]
    assert len(records) == n_fields
    out = BytesIO()
    out.write(pack("<2sHIH", b"II", 42, 8, n_fields))
    for record in records:
        out.write(pack("<HHII", *record))
    out.write(pack("<IHHH", 0, 8, 8, 8))
    for i in range(count):
        out.write(pack("<I", first + i * size))
    out.write(pack("<I", size) * count)
    assert out.tell() == first
    out.write(b"".join(blocks))
    out.seek(0)
    return out


def resize_parts(image, size, margin):
    """Same intended output grid, cropped source and a local floating box."""
    wide, high = size
    sx, sy = image.width / wide, image.height / high
    mx, my = margin
    result = Image.new("RGB", size)
    for y in range(0, high, 5):
        for x in range(0, wide, 7):
            w, h = min(7, wide - x), min(5, high - y)
            a, b, c, d = x * sx, y * sy, (x + w) * sx, (y + h) * sy
            left, top = max(0, floor(a) - mx), max(0, floor(b) - my)
            right = min(image.width, ceil(c) + mx)
            bottom = min(image.height, ceil(d) + my)
            box = (a - left, b - top, c - left, d - top)
            roi = image.crop((left, top, right, bottom))
            result.paste(roi.resize((w, h), LAN, box=box), (x, y))
    return result


def compare(label, ref, result):
    buf = BytesIO()
    result.save(buf, format="TIFF", compression="raw")
    with Image.open(buf) as check:
        assert ref.size == check.size and check.mode == "RGB"
        a, b = ref.tobytes(), check.tobytes()
    bad = [j for j in range(0, len(a), 3) if a[j:j + 3] != b[j:j + 3]]
    maximum = max(abs(x - y) for x, y in zip(a, b))
    print(label, "pixels", len(bad), "max channel delta", maximum)
    if bad:
        j = bad[0]
        print(" first", (j // 3 % ref.width, j // 3 // ref.width),
              tuple(a[j:j + 3]), tuple(b[j:j + 3]))
    return len(bad)


def diagnostics(image):
    """Reproduce a single discrepant pixel with and without box conversion."""
    def f32(z):
        return unpack("f", pack("f", z))[0]

    def sinc(z):
        return sin(z * pi) / (z * pi) if z else 1.0

    def taps(n, m, index, chunk, pad, local, cast):
        first = index // chunk * chunk if local else 0
        count = min(chunk, m - first) if local else m
        a, b = first * (n / m), (first + count) * (n / m)
        base = max(0, floor(a) - pad)
        left, right = cast(a - base), cast(b - base)
        step = cast(right - left) / count
        center = left + (index - first + 0.5) * step
        low = max(0, int(center - 3 * step + 0.5))
        high = min(n - base, int(center + 3 * step + 0.5))
        assert high <= min(n, ceil(b) + pad) - base
        weights, total = {}, 0.0
        for i in range(low, high):
            z = (i - center + 0.5) * (1.0 / step)
            value = sinc(z) * sinc(z / 3) if -3 <= z < 3 else 0.0
            weights[base + i] = value
            total += value
        return {i: int(v / total * (1 << 22) + (0.5 if v >= 0 else -0.5))
                for i, v in weights.items()}

    def emit(acc):
        return max(0, min(255, (acc + (1 << 21)) >> 22))

    def sample(local, cast):
        tx = taps(277, 81, 75, 7, 12, local, cast)
        ty = taps(173, 59, 7, 5, 10, local, cast)
        rows = {j: emit(sum(k * image.getpixel((i, j))[2] for i, k in tx.items()))
                for j in ty}
        return tx, ty, emit(sum(k * rows[j] for j, k in ty.items()))

    whole = sample(False, f32)
    widened = sample(True, float)
    local = sample(True, f32)
    print("blue at (75,7): global, local double, local float",
          whole[2], widened[2], local[2])
    for axis in range(2):
        a, b = whole[axis], local[axis]
        assert a.keys() == b.keys()
        print("XY"[axis], "different integer weights",
              [(i, a[i], b[i]) for i in a if a[i] != b[i]])
    assert whole == widened
    return whole[2], local[2]


def main():
    assert Image.__version__ == Image.core.PILLOW_VERSION == "11.3.0"
    w, h = 277, 173
    size = x, y = (81, 59)
    pixels = bytes(
        (i * 41 + j * 71 + c * 103 + i * j * 13 + i * i * c) & 255
        for j in range(h) for i in range(w) for c in range(3)
    )
    with Image.open(tiled(Image.frombytes("RGB", (w, h), pixels))) as im:
        print("tiles", len(im.tile), "input", im.size, "output", size)
        assert im.tobytes() == pixels
        ref = im.resize(size, LAN)
        hv = im.resize((x, h), LAN).resize(size, LAN)
        vh = im.resize((w, y), LAN).resize(size, LAN)
        full = (ceil(3 * w / x) + 1, ceil(3 * h / y) + 1)
        assert not compare("H then V", ref, hv)
        assert compare("V then H", ref, vh)
        assert compare("margin 3", ref, resize_parts(im, size, (3, 3)))
        split = resize_parts(im, size, full)
        assert compare(f"margin {full}", ref, split)
        assert diagnostics(im) == (ref.getpixel((75, 7))[2], split.getpixel((75, 7))[2])


if __name__ == "__main__":
    main()
