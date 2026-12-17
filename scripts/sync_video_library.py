#!/usr/bin/env python3
"""Sync official GTWC and GT4 race videos from SRO championship archives."""
import json
import os
import re
import time
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse, parse_qs

import requests
from bs4 import BeautifulSoup
from yt_dlp import YoutubeDL

SOURCES = {
    "europe": "https://www.gt-world-challenge-europe.com/videos",
    "america": "https://www.gt-world-challenge-america.com/videos",
    "asia": "https://www.gt-world-challenge-asia.com/videos",
    "australia": "https://www.gt-world-challenge-australia.com/videos",
    "gt4_europe": "https://www.gt4europeanseries.com/videos",
    "gt4_america": "https://www.gt4-america.com/videos",
}
YEAR_RE = re.compile(r"\b(\d{1,2}\s+[A-Za-z]+\s+20(?:25|26))\b")
PAGE_RE = re.compile(r"\b\d+\s+of\s+(\d+)\b", re.I)
SESSION_WORDS = ("qualifying", "practice", "superpole", "pole shootout", "warm up", "preview", "aftermovie", "postcard", "podcast")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GTWCRaceLibrary/1.0; +https://github.com/nickychinlab/gt-race-control)"}


def classify(title):
    text = title.lower()
    if "highlight" in text and "race" in text:
        return "highlights"
    if any(word in text for word in SESSION_WORDS):
        return None
    if re.search(r"\b(race|replay)\b", text):
        return "full"
    return None


def extract_date(anchor):
    for node in [anchor, *list(anchor.parents)[:6]]:
        text = node.get_text(" ", strip=True)
        match = YEAR_RE.search(text)
        if match:
            try:
                return datetime.strptime(match.group(1), "%d %B %Y").date().isoformat()
            except ValueError:
                try:
                    return datetime.strptime(match.group(1), "%d %b %Y").date().isoformat()
                except ValueError:
                    pass
    return None


def extract_video_id(href):
    parsed = urlparse(href)
    query = parse_qs(parsed.query)
    if query.get("v"):
        return query["v"][0]
    match = re.search(r"/embed/([A-Za-z0-9_-]{11})", parsed.path)
    return match.group(1) if match else None


def scrape_region(series, base_url, session):
    first = session.get(base_url, timeout=30)
    first.raise_for_status()
    first_soup = BeautifulSoup(first.text, "html.parser")
    page_match = PAGE_RE.search(first_soup.get_text(" ", strip=True))
    page_count = int(page_match.group(1)) if page_match else 1
    results = {}

    for page_num in range(page_count):
        if page_num == 0:
            soup = first_soup
        else:
            response = session.get(base_url, params={"page_num": page_num}, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

        for anchor in soup.select('a[href*="youtube-nocookie.com/watch"], a[href*="youtube.com/watch"]'):
            title = anchor.get_text(" ", strip=True)
            video_type = classify(title)
            if not video_type:
                continue
            date = extract_date(anchor)
            if not date:
                year_match = re.search(r"\b20(?:25|26)\b", title)
                if not year_match:
                    continue
                date = year_match.group(0) + "-01-01"
            if not date.startswith(("2025-", "2026-")):
                continue
            video_id = extract_video_id(anchor.get("href", ""))
            if not video_id:
                continue
            circuit = re.sub(r"\b(LIVE|REPLAY|HIGHLIGHTS?|EXTENDED HIGHLIGHTS)\b", "", title, flags=re.I)
            circuit = re.sub(r"\s+", " ", circuit).strip(" |:-")
            results[video_id] = {
                "id": video_id,
                "title": title,
                "type": video_type,
                "series": series,
                "championship": "GT4" if series.startswith("gt4_") else "GTWC",
                "circuit": circuit or title,
                "date": date,
            }
        time.sleep(0.15)

    return list(results.values()), page_count


def parse_youtube_duration(value):
    """Convert an ISO-8601 YouTube duration (for example PT1H2M3S) to seconds."""
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value or "")
    if not match:
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def enrich_with_youtube_api(videos, api_key, previous):
    """Fetch duration and view count in batches using the official YouTube Data API."""
    now = datetime.now().astimezone()
    total = len(videos)
    updated = 0
    for offset in range(0, total, 50):
        batch = videos[offset:offset + 50]
        ids = [video["id"] for video in batch]
        response = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={
                "part": "contentDetails,statistics",
                "id": ",".join(ids),
                "key": api_key,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        found = {item["id"]: item for item in payload.get("items", [])}

        for video in batch:
            cached = previous.get(video["id"], {})
            item = found.get(video["id"])
            if item:
                duration = parse_youtube_duration(
                    item.get("contentDetails", {}).get("duration")
                )
                views = item.get("statistics", {}).get("viewCount")
                if duration is not None:
                    video["duration"] = duration
                if views is not None:
                    video["view_count"] = int(views)

            # Never erase good last-known metadata when YouTube omits a field or
            # a video is temporarily unavailable through the API.
            for field in ("duration", "view_count"):
                if video.get(field) is None and cached.get(field) is not None:
                    video[field] = cached[field]

            if video.get("duration") is not None and video.get("view_count") is not None:
                video["metadata_status"] = "complete"
                video.pop("metadata_error", None)
            elif not item:
                video["metadata_status"] = "unavailable"
                video["metadata_error"] = "Video was not returned by YouTube Data API (possibly private, deleted, or unavailable)."
            else:
                video["metadata_status"] = "partial"
                video["metadata_error"] = "YouTube API did not return duration and/or view count."

            video["metadata_checked_at"] = now.isoformat(timespec="seconds")
            updated += 1

        print(f"YouTube Data API: processed {min(offset + 50, total)}/{total} videos.")
        time.sleep(0.1)

    print(f"YouTube Data API metadata sync complete: {updated} videos processed.")


def enrich_video_metadata(videos):
    """Use YouTube Data API first, retaining last-known values on lookup failures."""
    try:
        with open("video-library.json", "r", encoding="utf-8") as file:
            previous = {item["id"]: item for item in json.load(file).get("videos", [])}
    except (OSError, ValueError, KeyError):
        previous = {}

    api_key = os.environ.get("YOUTUBE_API_KEY")
    if api_key:
        try:
            enrich_with_youtube_api(videos, api_key, previous)
            return
        except requests.RequestException as error:
            print(f"YouTube Data API request failed: {error}")
            # Continue to the legacy extractor as a best-effort fallback.
        except (ValueError, KeyError, TypeError) as error:
            print(f"YouTube Data API response could not be processed: {error}")
            # Continue to the legacy extractor as a best-effort fallback.

    print("YOUTUBE_API_KEY is not set or the API failed. Trying yt-dlp fallback.")
    now = datetime.now().astimezone()
    options = {
        "quiet": True,
        "no_warnings": False,
        "skip_download": True,
        "ignoreerrors": False,
        "extractor_retries": 2,
        "socket_timeout": 20,
        "js_runtimes": {"deno": {}},
    }

    class QuietLogger:
        def debug(self, message):
            pass

        def warning(self, message):
            print(f"yt-dlp warning: {message}")

        def error(self, message):
            print(f"yt-dlp error: {message}")

    options["logger"] = QuietLogger()
    with YoutubeDL(options) as ydl:
        for index, video in enumerate(videos, start=1):
            cached = previous.get(video["id"], {})
            for field in ("duration", "view_count"):
                if video.get(field) is None and cached.get(field) is not None:
                    video[field] = cached[field]
            try:
                info = ydl.extract_info(
                    "https://www.youtube.com/watch?v=" + video["id"],
                    download=False,
                )
                if info:
                    if info.get("duration") is not None:
                        video["duration"] = int(info["duration"])
                    if info.get("view_count") is not None:
                        video["view_count"] = int(info["view_count"])
                if video.get("duration") is not None and video.get("view_count") is not None:
                    video["metadata_status"] = "complete"
                    video.pop("metadata_error", None)
                else:
                    video["metadata_status"] = "partial" if info else "unavailable"
                    video["metadata_error"] = "Extractor returned no duration and/or view count."
            except Exception as error:
                video["metadata_status"] = "unavailable"
                video["metadata_error"] = str(error)[:240]
                print(f"Metadata unavailable for {video['id']}: {error}")
            finally:
                video["metadata_checked_at"] = now.isoformat(timespec="seconds")
            if index % 10 == 0:
                print(f"yt-dlp fallback processed {index}/{len(videos)} videos.")
            time.sleep(0.2)

def curated_videos_from_index():
    """Include manually curated videos even when an archive page omits them."""
    index_path = Path("index.html")
    if not index_path.exists():
        return []
    index = index_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\{id:'([^']+)',title:'([^']*)',type:'([^']+)',series:'([^']+)',circuit:'([^']+)',date:'([^']+)'"
    )
    videos = {}
    for match in pattern.finditer(index):
        video_id, title, kind, series, circuit, date = match.groups()
        videos[video_id] = {
            "id": video_id, "title": title, "type": kind,
            "series": series, "circuit": circuit, "date": date,
        }
    return list(videos.values())

def main():
    test_limit = int(os.environ.get("METADATA_TEST_LIMIT", "0") or 0)

    if test_limit > 0:
        # Test metadata against a small sample from the existing library.
        # Keep the complete library intact and merge only the tested updates.
        try:
            with open("video-library.json", "r", encoding="utf-8") as file:
                existing = json.load(file)
        except (OSError, ValueError) as error:
            raise RuntimeError("Metadata test requires an existing video-library.json") from error

        full_video_list = existing.get("videos", [])
        if not full_video_list:
            raise RuntimeError("Metadata test found no existing videos to test.")

        selected = [dict(video) for video in full_video_list[:test_limit]]
        print(f"METADATA TEST MODE: checking {len(selected)} of {len(full_video_list)} existing videos.")
        print("Skipping regional archive scraping for this test.")
        enrich_video_metadata(selected)

        updates = {video["id"]: video for video in selected}
        video_list = [
            {**video, **updates.get(video["id"], {})}
            for video in full_video_list
        ]
        report = existing.get("report", {})
    else:
        session = requests.Session()
        session.headers.update(HEADERS)
        all_videos = {}
        report = {}

        for series, url in SOURCES.items():
            print(f"Scraping {series}: {url}", flush=True)
            videos, pages = scrape_region(series, url, session)
            report[series] = {"pages": pages, "race_videos": len(videos)}
            print(f"Finished {series}: {len(videos)} videos across {pages} pages.", flush=True)
            for video in videos:
                all_videos[video["id"]] = video

        # The hand-maintained dashboard library contains videos that are sometimes
        # absent from the current regional archive pages. Include them in metadata
        # enrichment so every visible library card can receive duration and views.
        curated = curated_videos_from_index()
        for video in curated:
            all_videos.setdefault(video["id"], video)
        print(f"Included {len(curated)} manually curated videos in metadata enrichment.", flush=True)

        video_list = sorted(
            all_videos.values(),
            key=lambda item: (item["date"], item["series"], item["title"]),
            reverse=True,
        )
        enrich_video_metadata(video_list)

    output = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "Official GT World Challenge regional video archives",
        "report": report,
        "videos": video_list,
    }
    with open("video-library.json", "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(json.dumps({"report": report, "total_unique_videos": len(video_list)}, indent=2), flush=True)


if __name__ == "__main__":
    main()

# Scheduled and manual archive synchronization entry point.
