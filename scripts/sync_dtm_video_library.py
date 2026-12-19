#!/usr/bin/env python3
"""Refresh the DTM library from the official DTM YouTube channel.

Run manually with YOUTUBE_API_KEY set. This script writes dtm-video-library.json
and is intentionally separate from the production GTWC archive workflow.
"""
import json
import os
import re
from html import unescape
from datetime import datetime
from pathlib import Path

import requests

CHANNEL_ID = "UCwKq447rYMVI5dAQWMmFnfg"
CHANNEL_URL = "https://www.youtube.com/@DTM"
API = "https://www.googleapis.com/youtube/v3"
OUTPUT = Path("dtm-video-library.json")
CIRCUITS = (
    "Red Bull Ring", "Zandvoort", "Lausitzring", "Norisring",
    "Oschersleben", "Nürburgring", "Sachsenring", "Hockenheimring",
    "Hockenheim", "Assen", "Spa-Francorchamps", "Brands Hatch",
    "Monza", "Imola", "Spielberg"
)


def api_get(endpoint, key, **params):
    response = requests.get(API + "/" + endpoint, params={**params, "key": key}, timeout=30)
    response.raise_for_status()
    return response.json()


def classify(title):
    value = title.lower()
    # Keep the archive focused on actual sessions and race coverage, not documentaries,
    # interviews, short-form clips, eSports, team radio, or behind-the-scenes features.
    excluded = (
        "behind the grid", "behind the scenes", "team radio", "interview",
        "press conference", "press-conference", "media conference",
        "podcast", "esports", "e-sports", "teaser", "shorts"
    )
    if any(word in value for word in excluded):
        return None
    if any(word in value for word in (
        "highlight", "season review", "season recap", "recap",
        "best of crashes", "best of overtakes", "best of the champion",
        "best of season"
    )):
        return "highlights"
    if any(word in value for word in ("qualifying", "practice", "superpole", "warm-up", "warm up")):
        return "qualifying"
    if any(word in value for word in ("race", "re-live", "relive", "replay", "rennen")):
        return "full"
    return None


def acceptable_duration(video):
    duration = video.get("duration")
    if duration is None:
        return True
    try:
        seconds = int(duration)
    except (TypeError, ValueError):
        return False
    if video.get("type") == "full":
        return seconds >= 1800
    if video.get("type") == "qualifying":
        return seconds >= 600
    if video.get("type") == "highlights":
        return seconds >= 90
    return False


def circuit_from_title(title, kind):
    if kind == "highlights" and "season review" in title.lower():
        return "Season Review"
    for circuit in sorted(CIRCUITS, key=len, reverse=True):
        if circuit.lower() in title.lower():
            return circuit
    return "Other DTM"


def session_from_title(title, kind):
    if kind == "highlights":
        return "Season Review" if "season review" in title.lower() else "Highlights"
    match = re.search(r"\b(race\s*[12]|rennen\s*[12])\b", title, re.I)
    if match:
        return match.group(1).title()
    return "Qualifying / Practice" if kind == "qualifying" else "Race Replay"


def main():
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set YOUTUBE_API_KEY to a YouTube Data API v3 key before running this script.")

    previous = {}
    if OUTPUT.exists():
        try:
            previous = {item["id"]: item for item in json.loads(OUTPUT.read_text(encoding="utf-8")).get("videos", [])}
        except (ValueError, OSError, KeyError):
            previous = {}

    found = {}
    for season in (2025, 2026):
        token = None
        for _ in range(3):
            payload = api_get(
                "search",
                key,
                part="snippet",
                channelId=CHANNEL_ID,
                type="video",
                q=str(season),
                order="date",
                maxResults=50,
                pageToken=token or "",
            )
            for item in payload.get("items", []):
                snippet = item.get("snippet", {})
                title = unescape(snippet.get("title", "").strip())
                video_id = item.get("id", {}).get("videoId")
                kind = classify(title)
                if not video_id or not kind or not re.search(r"\b" + str(season) + r"\b", title):
                    continue
                circuit = circuit_from_title(title, kind)
                published = snippet.get("publishedAt", "")
                date = published[:10] if published else f"{season}-01-01"
                found[video_id] = {
                    "id": video_id,
                    "title": title,
                    "type": kind,
                    "session": session_from_title(title, kind),
                    "series": "dtm",
                    "championship": "DTM",
                    "circuit": circuit,
                    "event": circuit,
                    "season": season,
                    "date": date,
                    "source": "official",
                }
            token = payload.get("nextPageToken")
            if not token:
                break

    videos = list(found.values())
    for offset in range(0, len(videos), 50):
        batch = videos[offset:offset + 50]
        details = api_get(
            "videos",
            key,
            part="contentDetails,statistics",
            id=",".join(video["id"] for video in batch),
        )
        by_id = {item["id"]: item for item in details.get("items", [])}
        for video in batch:
            detail = by_id.get(video["id"], {})
            duration = detail.get("contentDetails", {}).get("duration", "")
            match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
            if match:
                hours, minutes, seconds = (int(part or 0) for part in match.groups())
                video["duration"] = hours * 3600 + minutes * 60 + seconds
            views = detail.get("statistics", {}).get("viewCount")
            if views is not None:
                video["view_count"] = int(views)
            cached = previous.get(video["id"], {})
            for field in ("duration", "view_count"):
                if video.get(field) is None and cached.get(field) is not None:
                    video[field] = cached[field]

    # Keep previously indexed official videos if search temporarily omits them,
    # but do not carry forward short clips or editorial content rejected by the classifier.
    for video_id, video in previous.items():
        if classify(video.get("title", "")) is not None and acceptable_duration(video):
            found.setdefault(video_id, video)
    found = {video_id: video for video_id, video in found.items() if acceptable_duration(video)}
    output = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "Official DTM YouTube channel",
        "channelId": CHANNEL_ID,
        "channelUrl": CHANNEL_URL,
        "videos": sorted(found.values(), key=lambda item: (item.get("season", 0), item.get("date", "")), reverse=True),
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(output['videos'])} official DTM videos to {OUTPUT}.")


if __name__ == "__main__":
    main()
