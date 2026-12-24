"""Build deterministic portable Striker release assets without network or installation."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INSTALL_HELP = '''STRIKER - QUICK INSTALL

Windows: double-click INSTALL.cmd after extracting this archive.
Linux/macOS: run ./install.sh (or sh install.sh).
Requires Node.js 18+; needs no API key or admin privileges.

Default installs the whole skill for your user and the OpenCode /striker command.
Codex: use $striker in a fresh session. OpenCode: /striker <task>.
You can also use @striker in OpenCode V2.

Options: --project, --skills-dir <dir>, --no-opencode-command, --adopt-existing.
The installer verifies files and preserves modified managed copies in backups;
it refuses unrelated same-name files. See docs/install.md in the repository.
If you do not have Node, use the separate striker-skill.zip and copy its
striker folder to your Agent Skills directory manually.
'''

def files_under(path: Path) -> list[Path]:
    return sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"} and not any(part.startswith(".") for part in p.relative_to(path).parts))

def pack(archive: Path, entries: dict[str, tuple[bytes, int]]) -> None:
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, (content, mode) in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = mode << 16
            z.writestr(info, content)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert z.namelist() == sorted(entries)
        for name, (data, _) in entries.items():
            assert z.read(name) == data

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    skill = ROOT / "striker"
    sources = files_under(skill)
    assert skill / "SKILL.md" in sources
    skill_entries = {p.relative_to(ROOT).as_posix(): (p.read_bytes(), 0o100644) for p in sources}
    archive = output / "striker-skill.zip"
    pack(archive, skill_entries)
    installer_entries = dict(skill_entries)
    for p in files_under(ROOT / "install") + [ROOT / "INSTALL.cmd", ROOT / "install.sh", ROOT / "package.json"]:
        mode = 0o100755 if p.suffix in {".sh", ".mjs"} else 0o100644
        installer_entries[p.relative_to(ROOT).as_posix()] = (p.read_bytes(), mode)
    manifest = json.loads(installer_entries["install/payload-manifest.json"][0])
    expected = {key: hashlib.sha256(value[0]).hexdigest() for key,value in installer_entries.items() if key.startswith("striker/") or key == "install/opencode-striker.md"}
    if manifest.get("version") != 1 or manifest.get("files") != expected:
        raise SystemExit("Release payload manifest differs. Run node install/generate-manifest.mjs, review, and commit its update.")
    installer_entries["START-HERE.txt"] = (INSTALL_HELP.encode(), 0o100644)
    installer = output / "striker-installer.zip"
    pack(installer, installer_entries)
    packet = output / "striker-chat-packet.md"
    shutil.copyfile(ROOT / "docs/chat-packet.md", packet)
    assets = [installer, archive, packet]
    (output / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in assets), encoding="utf-8")
    print(f"Verified {len(sources)} skill files; {archive.stat().st_size} bytes. Installer {len(installer_entries)} files; {installer.stat().st_size} bytes.")

if __name__ == "__main__":
    main()
