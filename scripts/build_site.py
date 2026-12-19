#!/usr/bin/env python3
"""Prepare the public-facing static site files for Cloudflare Workers."""

from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

REQUIRED_FILES = (
    "index.html",
    "party-config.js",
    "video-library.json",
    "dtm-video-library.json",
    "imsa-video-library.json",
)
REQUIRED_DIRS = (
    "data",
    "assets",
)


def main() -> int:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    missing.extend(name for name in REQUIRED_DIRS if not (ROOT / name).is_dir())
    if missing:
        print("Build failed. Required website content is missing:", ", ".join(missing), file=sys.stderr)
        return 1

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    for name in REQUIRED_FILES:
        shutil.copy2(ROOT / name, DIST / name)

    for name in REQUIRED_DIRS:
        shutil.copytree(ROOT / name, DIST / name)

    copied = sum(1 for path in DIST.rglob("*") if path.is_file())
    print(f"Prepared {copied} website files in {DIST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
