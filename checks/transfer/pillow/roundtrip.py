"""Check storage contracts on the official 11.3.0 build with libtiff.

This is a small round-trip on a new image, not a streaming implementation.
"""
from io import BytesIO
from pathlib import Path
from random import Random
import tempfile

from PIL import Image, TiffImagePlugin


def encode(im, method, use_fd):
    """Turn on the existing big_tiff option, then decode the actual output."""
    with tempfile.TemporaryDirectory() as folder:
        buf = Path(folder) / "result.tif" if use_fd else BytesIO()
        im.save(buf, format="TIFF", compression=method, big_tiff=True)
        result = buf.read_bytes() if use_fd else buf.getvalue()
        endian = {b"II": "little", b"MM": "big"}[result[:2]]
        version = int.from_bytes(result[2:4], endian)
        with Image.open(BytesIO(result)) as decoded:
            assert decoded.mode == im.mode and decoded.size == im.size
            assert decoded.info["compression"] == method
            a, b = im.tobytes(), decoded.tobytes()
            different = sum(a[i:i + 3] != b[i:i + 3] for i in range(0, len(a), 3))
            print(method, "fd" if use_fd else "memory", version, different)
            return version, different


class WatchFirstWrite(BytesIO):
    """Change the last sample at the first Python write, synchronously."""
    def __init__(self, im):
        super().__init__()
        self.im = im
        self.target = im.width - 1, im.height - 1
        self.original = im.getpixel(self.target)
        self.count = 0
        self.first = None

    def write(self, data):
        if not self.count:
            self.first = len(data)
            self.im.im.putpixel(self.target, tuple(255 - v for v in self.original))
        self.count += 1
        return super().write(data)


def main():
    assert Image.__version__ == Image.core.PILLOW_VERSION == "11.3.0"
    print(Image.core.libtiff_version.splitlines()[0])
    assert not TiffImagePlugin.WRITE_LIBTIFF
    try:
        Image._decompression_bomb_check((32768, 32768))  # dimensions only
    except Image.DecompressionBombError:
        print("max pixels", Image.MAX_IMAGE_PIXELS, "1 GiPixel rejected")
    else:
        raise AssertionError("stock pixel check expected")

    width, height = 277, 173
    image = Image.frombytes("RGB", (width, height), Random(71).randbytes(width * height * 3))
    # Resize a JPEG-in-TIFF input, then compare the effect of copying its
    # compression choice against a lossless destination.
    original = BytesIO()
    image.save(original, format="TIFF", compression="jpeg")
    with Image.open(original) as loaded:
        method = loaded.info["compression"]
        assert method == "jpeg"
        ref = loaded.resize((81, 59), Image.Resampling.LANCZOS)
    for fd in (True, False):
        assert encode(ref, "raw", fd) == (43, 0)
        assert encode(ref, "tiff_lzw", fd) == (42, 0)
        version, bad = encode(ref, method, fd)
        assert version == 42 and bad > 0

    sink = WatchFirstWrite(image)
    image.save(sink, format="TIFF", compression="tiff_lzw")
    assert sink.count > 1 and image.getpixel(sink.target) != sink.original
    with Image.open(sink) as check:
        print("writes", sink.count, sink.first, len(sink.getvalue()),
              "last", sink.original, image.getpixel(sink.target), check.getpixel(sink.target))
        assert check.getpixel(sink.target) == sink.original


if __name__ == "__main__":
    main()
