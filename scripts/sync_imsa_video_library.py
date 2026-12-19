#!/usr/bin/env python3
"""Refresh the IMSA WeatherTech archive from the official IMSA YouTube channel.

Run manually with YOUTUBE_API_KEY set. Writes imsa-video-library.json.
This collector intentionally focuses on the WeatherTech SportsCar Championship;
it does not mix in support-series races, esports, documentaries, or interviews.
"""
import json
import os
import re
from datetime import datetime
from html import unescape
from pathlib import Path

import requests

CHANNEL_ID = "UC58em84jwiyM20qR-iqBDZw"
CHANNEL_URL = "https://www.youtube.com/@imsaofficial"
API = "https://www.googleapis.com/youtube/v3"
OUTPUT = Path("imsa-video-library.json")
CIRCUITS = (
    "Daytona International Speedway", "Sebring International Raceway",
    "Long Beach Street Circuit", "WeatherTech Raceway Laguna Seca",
    "Detroit Street Circuit", "Mid-Ohio Sports Car Course",
    "Watkins Glen International", "Canadian Tire Motorsport Park",
    "Road America", "Virginia International Raceway",
    "Indianapolis Motor Speedway", "Michelin Raceway Road Atlanta",
    "Circuit of The Americas", "Road Atlanta", "Laguna Seca",
    "Watkins Glen", "Sebring", "Daytona", "Long Beach", "Detroit", "CTMP", "Indy",
    "Mid-Ohio", "Mosport", "VIR", "Indianapolis"
)
EXCLUDED = (
    "win the weekend", "behind the scenes", "sights & sounds",
    "sights and sounds", "interview", "podcast", "press conference",
    "esports", "e-sports", "shop tour", "state of the sport",
    "pilot challenge", "vp racing sportscar challenge", "lamborghini super trofeo", "mustang challenge",
    "mazda mx-5", "porsche carrera cup", "historic sportscar",
)


def api_get(endpoint, key, **params):
    response = requests.get(API + "/" + endpoint, params={**params, "key": key}, timeout=30)
    response.raise_for_status()
    return response.json()


def classify(title):
    value = title.lower()
    if any(term in value for term in EXCLUDED):
        return None
    if not re.search(r"\b(weathertech|imsa)\b", value):
        return None
    if any(term in value for term in ("highlight", "extended highlights", "race recap", "season recap")):
        return "highlights"
    if any(term in value for term in ("qualifying", "practice", "warm-up", "warm up")):
        return "qualifying"
    if any(term in value for term in ("full race", "race", "re-live", "relive", "replay", "streamed")):
        return "full"
    # Some official full-race uploads use only the event name and championship
    # branding in the title. Duration validation below filters short editorial clips.
    if "weathertech championship" in value:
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
    minimum = {"full": 1800, "qualifying": 600, "highlights": 90}.get(video.get("type"), 10**9)
    return seconds >= minimum


def circuit_from_title(title):
    value = title.lower()
    aliases = {
        "sahlen's six hours of the glen": "Watkins Glen International",
        "six hours of the glen": "Watkins Glen International",
        "petit le mans": "Michelin Raceway Road Atlanta",
        "road atlanta": "Michelin Raceway Road Atlanta",
        "laguna seca": "WeatherTech Raceway Laguna Seca",
        "canadian tire motorsport park": "Canadian Tire Motorsport Park",
        "ctmp": "Canadian Tire Motorsport Park",
        "mosport": "Canadian Tire Motorsport Park",
        "indianapolis": "Indianapolis Motor Speedway",
        "indy": "Indianapolis Motor Speedway",
        "virginia international raceway": "Virginia International Raceway",
        "vir": "Virginia International Raceway",
        "watkins glen": "Watkins Glen International",
        "sebring": "Sebring International Raceway",
        "daytona": "Daytona International Speedway",
        "long beach": "Long Beach Street Circuit",
        "detroit": "Detroit Street Circuit",
        "mid-ohio": "Mid-Ohio Sports Car Course",
    }
    for alias, circuit in sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True):
        if alias in value:
            return circuit
    if "season recap" in value:
        return "Season Recap"
    for circuit in sorted(CIRCUITS, key=len, reverse=True):
        if circuit.lower() in value:
            return circuit
    return "Other IMSA"


def session_from_title(title, kind):
    match = re.search(r"\b(race\s*[12]|qualifying\s*[12])\b", title, re.I)
    if match:
        return match.group(1).title()
    if kind == "qualifying":
        return "Qualifying / Practice"
    if kind == "highlights":
        return "Highlights"
    return "Race Replay"


def main():
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set YOUTUBE_API_KEY to a YouTube Data API v3 key before running this script.")

    previous = {}
    if OUTPUT.exists():
        try:
            previous = {
                item["id"]: item
                for item in json.loads(OUTPUT.read_text(encoding="utf-8")).get("videos", [])
            }
        except (ValueError, OSError, KeyError):
            previous = {}

    found = {}
    for season in (2025, 2026):
        token = None
        for _ in range(4):
            payload = api_get(
                "search", key, part="snippet", channelId=CHANNEL_ID,
                type="video", q=f"{season} IMSA WeatherTech",
                order="date", maxResults=50, pageToken=token or "",
            )
            for item in payload.get("items", []):
                snippet = item.get("snippet", {})
                title = unescape(snippet.get("title", "").strip())
                video_id = item.get("id", {}).get("videoId")
                kind = classify(title)
                if not video_id or not kind or not re.search(r"\b" + str(season) + r"\b", title):
                    continue
                circuit = circuit_from_title(title)
                published = snippet.get("publishedAt", "")
                found[video_id] = {
                    "id": video_id,
                    "title": title,
                    "type": kind,
                    "session": session_from_title(title, kind),
                    "series": "imsa",
                    "championship": "IMSA WeatherTech SportsCar Championship",
                    "circuit": circuit,
                    "event": circuit,
                    "season": season,
                    "date": published[:10] if published else f"{season}-01-01",
                    "source": "official",
                }
            token = payload.get("nextPageToken")
            if not token:
                break

    videos = list(found.values())
    for offset in range(0, len(videos), 50):
        batch = videos[offset:offset + 50]
        details = api_get(
            "videos", key, part="contentDetails,statistics",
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

    for video_id, video in previous.items():
        if classify(video.get("title", "")) is not None and acceptable_duration(video):
            found.setdefault(video_id, video)
    found = {video_id: video for video_id, video in found.items() if acceptable_duration(video)}
    output = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "Official IMSA YouTube channel",
        "channelId": CHANNEL_ID,
        "channelUrl": CHANNEL_URL,
        "championship": "IMSA WeatherTech SportsCar Championship",
        "videos": sorted(
            found.values(),
            key=lambda item: (item.get("season", 0), item.get("date", "")),
            reverse=True,
        ),
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(output['videos'])} official IMSA WeatherTech videos to {OUTPUT}.")


if __name__ == "__main__":
    main()
