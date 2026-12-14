#!/usr/bin/env python3
"""Build the Checkmk extension package (.mkp) from package/ without a Checkmk site.

Produces the same layout as `mkp package`: a gzipped tar holding
`info` (Python literal), `info.json`, and one tar per package part.

Usage:
    python3 scripts/build_mkp.py [--version X.Y.Z] [--out-dir dist]
"""

import argparse
import io
import json
import pprint
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "package"

# Directories under package/ that map to Checkmk package parts.
PARTS = ("cmk_addons_plugins", "agents", "lib")

FIELD_ORDER = (
    "title",
    "name",
    "description",
    "version",
    "version.packaged",
    "version.min_required",
    "version.usable_until",
    "author",
    "download_url",
    "files",
)


def _tarinfo(name: str, size: int, mtime: int) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.size = size
    info.mtime = mtime
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.type = tarfile.REGTYPE
    return info


def _part_files(part: str) -> list[str]:
    base = PKG / part
    return sorted(
        str(p.relative_to(base))
        for p in base.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    )


def _part_tar(part: str, files: list[str], mtime: int) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for rel in files:
            data = (PKG / part / rel).read_bytes()
            tar.addfile(_tarinfo(rel, len(data), mtime), io.BytesIO(data))
    return buf.getvalue()


def build(version: str | None, out_dir: Path) -> Path:
    manifest = json.loads((PKG / "manifest.json").read_text())
    if version:
        manifest["version"] = version.lstrip("v")
    files = {part: _part_files(part) for part in PARTS if (PKG / part).is_dir()}
    files = {part: f for part, f in files.items() if f}
    manifest["files"] = files

    missing = [k for k in FIELD_ORDER if k not in manifest]
    if missing:
        sys.exit(f"manifest.json is missing: {', '.join(missing)}")
    manifest = {k: manifest[k] for k in FIELD_ORDER}

    mtime = int(time.time())
    members = [
        ("info", (pprint.pformat(manifest) + "\n").encode()),
        ("info.json", json.dumps(manifest, separators=(",", ":")).encode()),
        *((f"{part}.tar", _part_tar(part, f, mtime)) for part, f in files.items()),
    ]

    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{manifest['name']}-{manifest['version']}.mkp"
    with tarfile.open(out, mode="w:gz", format=tarfile.GNU_FORMAT) as tgz:
        for name, data in members:
            tgz.addfile(_tarinfo(name, len(data), mtime), io.BytesIO(data))

    print(f"Built {out}")
    for part, f in files.items():
        for rel in f:
            print(f"  {part}/{rel}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", help="override the version in package/manifest.json")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "dist")
    args = ap.parse_args()
    build(args.version, args.out_dir)
