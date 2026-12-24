"""Build the portable skill ZIP and chat packet; no network or installation."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    skill = ROOT / "striker"
    sources = sorted(p for p in skill.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"} and not any(part.startswith(".") for part in p.relative_to(skill).parts))
    assert skill / "SKILL.md" in sources
    archive = output / "striker-skill.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sources:
            name = path.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_bytes())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert z.namelist() == [p.relative_to(ROOT).as_posix() for p in sources]
        for p in sources:
            assert z.read(p.relative_to(ROOT).as_posix()) == p.read_bytes()
    packet = output / "striker-chat-packet.md"
    shutil.copyfile(ROOT / "docs/chat-packet.md", packet)
    assets = [archive, packet]
    (output / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in assets), encoding="utf-8")
    print(f"Verified {len(sources)} skill files; {archive.stat().st_size} bytes")

if __name__ == "__main__":
    main()
