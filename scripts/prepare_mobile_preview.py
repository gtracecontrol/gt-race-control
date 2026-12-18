#!/usr/bin/env python3
"""Prepare a clean, tracked-file-only asset directory for the mobile preview."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".preview-assets"
CONFIG_IN = ROOT / "wrangler.jsonc"
CONFIG_OUT = ROOT / "wrangler-preview.json"

if DEST.exists():
    shutil.rmtree(DEST)
DEST.mkdir(parents=True)

tracked = subprocess.check_output(
    ["git", "ls-files", "-z"], cwd=ROOT
).decode("utf-8").split(chr(0))

excluded_dirs = {".github", "scripts", "supabase"}
excluded_files = {
    ".gitignore", "README.md", "WATCH_PARTY_SETUP.md",
    "wrangler.jsonc", "worker.js",
}
for rel in tracked:
    if not rel:
        continue
    path = Path(rel)
    if path.parts[0] in excluded_dirs or path.parts[0].startswith("."):
        continue
    if rel in excluded_files or path.suffix.lower() in {".md"}:
        continue
    source = ROOT / path
    if not source.is_file():
        continue
    target = DEST / path
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)

config = json.loads(CONFIG_IN.read_text(encoding="utf-8"))
config["assets"]["directory"] = "./.preview-assets"
CONFIG_OUT.write_text(json.dumps(config, indent=2) + chr(10), encoding="utf-8")
print(f"Prepared {sum(1 for p in DEST.rglob('*') if p.is_file())} preview assets.")
