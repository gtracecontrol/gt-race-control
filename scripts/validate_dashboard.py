#!/usr/bin/env python3
"""Fast static checks for the GT Race Control dashboard before GitHub Pages deploy."""
import json
import re
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"


class InlineScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []
        self.current = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script" and not dict(attrs).get("src"):
            self.active = True
            self.current = []

    def handle_data(self, data):
        if self.active:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self.active:
            self.parts.append("".join(self.current))
            self.active = False
            self.current = []


def require(condition, message):
    if not condition:
        raise SystemExit("VALIDATION FAILED: " + message)


def read_entry_data(path, key):
    node_script = (
        "global.window = global; "
        "require(process.argv[1]); "
        "const item = global.GTWC_ENTRY_LISTS?.[process.argv[2]]; "
        "if (!item) process.exit(2); "
        "process.stdout.write(JSON.stringify(item));"
    )
    result = subprocess.run(
        ["node", "-e", node_script, str(path.resolve()), key],
        text=True, capture_output=True
    )
    require(result.returncode == 0, f"could not load driver data for {key}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def main():
    index = INDEX.read_text(encoding="utf-8")
    parser = InlineScripts()
    parser.feed(index)
    require(parser.parts, "no inline dashboard JavaScript was found")

    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as handle:
        handle.write("\n".join(parser.parts))
        script_path = handle.name
    result = subprocess.run(["node", "--check", script_path], text=True, capture_output=True)
    Path(script_path).unlink(missing_ok=True)
    require(result.returncode == 0, "dashboard JavaScript syntax error: " + result.stderr.strip())

    manifest = json.loads((ROOT / "data/entries/manifest.json").read_text(encoding="utf-8"))
    events = manifest.get("events", {})
    video_map = manifest.get("videoMap", {})
    seen = {}
    for key, event in events.items():
        filename = event.get("file", "")
        require(filename and (ROOT / "data/entries" / filename).is_file(), f"missing driver file for {key}")
        for video_id in event.get("videoIds", []):
            require(video_id not in seen, f"video {video_id} is assigned to both {seen.get(video_id)} and {key}")
            seen[video_id] = key
            require(video_map.get(video_id) == key, f"videoMap disagrees with event mapping for {video_id}")
    require(set(video_map) == set(seen), "videoMap contains missing or orphaned mappings")
    paul_key = "2026-circuit-paul-ricard"
    if paul_key in events:
        paul_file = (ROOT / "data/entries" / events[paul_key]["file"]).read_text(encoding="utf-8")
        require('"session": "Official Competition Entry List v2"' in paul_file, "2026 Paul Ricard is not using the official competition entry list")
        require("noticedocument_id=10270" in paul_file, "2026 Paul Ricard source is not the official v2 entry list")
        require('"isComplete": true' in paul_file, "2026 Paul Ricard official entry list is not marked complete")
        paul_data = read_entry_data(ROOT / "data/entries" / events[paul_key]["file"], paul_key)
        paul_entries = paul_data.get("entries", [])
        require(len(paul_entries) == 58, f"2026 Paul Ricard v2 should contain 58 cars, found {len(paul_entries)}")
        require(all(len(car.get("drivers", [])) == 3 for car in paul_entries), "2026 Paul Ricard has a car without all three listed drivers")
        driver_count = sum(len(car.get("drivers", [])) for car in paul_entries)
        require(driver_count == 174, f"2026 Paul Ricard should contain 174 driver slots, found {driver_count}")
        classes = {name: sum(car.get("entryClass") == name for car in paul_entries) for name in ("PRO", "GOLD", "SILVER", "BRONZE")}
        require(classes == {"PRO": 17, "GOLD": 9, "SILVER": 15, "BRONZE": 17}, f"2026 Paul Ricard class totals disagree with official v2: {classes}")
        require("XRrtBlObmKk" in events[paul_key].get("videoIds", []), "2026 Paul Ricard race video is not mapped to its driver list")

    library = json.loads((ROOT / "video-library.json").read_text(encoding="utf-8"))
    ids = [video.get("id") for video in library.get("videos", [])]
    require(len(ids) == len(set(ids)), "video-library.json contains duplicate YouTube IDs")
    # Every event-specific highlight must resolve to a non-empty event driver directory.
    # A season review is a multi-event compilation, not a single event roster.
    multi_event_highlights = {"0F5-fOmu1sg"}
    highlights = [video for video in library.get("videos", []) if video.get("type") == "highlights"]
    missing_highlights = [video for video in highlights if video.get("id") not in video_map and video.get("id") not in multi_event_highlights]
    require(not missing_highlights, "highlights missing driver mappings: " + ", ".join(video.get("id", "?") for video in missing_highlights))
    for video in highlights:
        video_id = video.get("id")
        if video_id in multi_event_highlights:
            continue
        key = video_map.get(video_id)
        require(key in events, f"highlight {video_id} maps to an unknown event")
        entry_path = ROOT / "data/entries" / events[key]["file"]
        entry_data = read_entry_data(entry_path, key)
        require(entry_data.get("entries"), f"highlight {video_id} maps to an empty driver directory")
    require("Number(String(event.start||'').slice(0,4))===year" in index, "season guard is missing from event matching")
    require("libraryOpenYears" in index and "libraryOpenCategories" in index, "library expansion persistence is missing")
    require("formatVideoDuration" in index and "formatVideoViews" in index, "video metadata display is missing")
    require("chatgpt.com" not in index.lower(), "ChatGPT domain unexpectedly appears in dashboard source")

    print(f"PASS: JavaScript syntax, {len(events)} event lists, {len(video_map)} unique driver mappings, {len(ids)} video records.")


if __name__ == "__main__":
    main()
