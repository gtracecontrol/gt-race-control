#!/usr/bin/env python3
"""Build event-specific GTWC driver lists from official SRO noticeboards.

Only PDFs linked from the regional event noticeboards are accepted. If a PDF
cannot be parsed confidently, that event is skipped rather than guessed.
"""
import concurrent.futures
import json
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import pdfplumber
import requests
from bs4 import BeautifulSoup

REGIONS = {
    "europe": "https://www.gt-world-challenge-europe.com",
    "america": "https://www.gt-world-challenge-america.com",
    "asia": "https://www.gt-world-challenge-asia.com",
    "australia": "https://www.gt-world-challenge-australia.com",
}
YEARS = ("2025", "2026")
MEETING_IDS = range(1, 351)
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GTWCRaceControl/1.0; +https://github.com/nickychinlab/gt-race-control)"}
OUT = Path("data/entries")
SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def norm(value):
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def slug(value):
    return norm(value).replace(" ", "-")


def noticeboard(region, meeting_id):
    url = f"{REGIONS[region]}/noticeboard?meeting_id={meeting_id}"
    try:
        response = SESSION.get(url, timeout=14)
        if response.status_code != 200 or "noticeboard" not in response.text.lower():
            return None
        soup = BeautifulSoup(response.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        # SRO noticeboards commonly have a generic page title and the actual
        # circuit/season in a separate heading (for example "Adelaide Parklands Circuit 2026").
        headings = [
            node.get_text(" ", strip=True)
            for node in soup.select("h1, h2, h3")
            if node.get_text(" ", strip=True)
        ]
        title = next(
            (value for value in headings
             if re.search(r"\b(2025|2026)\b", value)
             and "noticeboard" not in value.lower()),
            ""
        )
        if not title and soup.title:
            page_title = soup.title.get_text(" ", strip=True)
            match = re.search(
                r"Noticeboard\s*,\s*(.+?)\s*,\s*(?:Australia|United States(?: of America)?|USA|Europe|Asia)\s*,\s*[^|]*?\b(2025|2026)\b",
                page_title, re.I
            )
            if match:
                title = match.group(1).strip()
        year_match = re.search(r"\b(2025|2026)\b", title)
        if not title or not year_match:
            return None
        docs = []
        for a in soup.select("a[href]"):
            label = a.get_text(" ", strip=True)
            href = urljoin(url, a.get("href", ""))
            combined = norm(label + " " + href)
            if not href.lower().split("?")[0].endswith(".pdf"):
                continue
            if any(term in combined for term in (
                "entry list", "entrylist", "competitors drivers and cars",
                "list of competitors", "final entry list", "official entry list"
            )):
                # Prefer final/amended official lists over provisional lists.
                score = 0
                if "final" in combined: score += 5
                if "amended" in combined: score += 4
                if "official" in combined: score += 3
                if "list of competitors" in combined or "competitors drivers and cars" in combined: score += 2
                if "provisional" in combined: score -= 5
                docs.append((score, label or "Official event entry list", href))
        if not docs:
            return None
        docs.sort(key=lambda item: item[0], reverse=True)
        year = year_match.group(1)
        return {
            "region": region, "meeting_id": meeting_id, "year": year,
            "title": title, "page_url": url, "documents": docs
        }
    except requests.RequestException:
        return None


def parse_table_rows(pdf_path):
    parsed = []
    table_settings = [
        None,
        {"vertical_strategy": "text", "horizontal_strategy": "text"},
        {"vertical_strategy": "lines", "horizontal_strategy": "text"},
        {"vertical_strategy": "text", "horizontal_strategy": "lines"},
    ]
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = []
            for settings in table_settings:
                try:
                    extracted = page.extract_tables(table_settings=settings) if settings else page.extract_tables()
                    tables.extend(extracted or [])
                except Exception:
                    continue
            for table in tables:
                if not table:
                    continue
                rows = [[re.sub(r"\s+", " ", str(cell or "")).strip() for cell in row] for row in table]
                for header_index, header in enumerate(rows[:12]):
                    h = [norm(cell) for cell in header]
                    if not any(x in ("team", "team name", "entrant", "entrant name", "entrant team") for x in h):
                        continue
                    if not any(x in ("#", "car #", "car number", "number", "car no", "car no.") for x in h):
                        continue
                    driver_cols = [i for i, value in enumerate(h) if re.fullmatch(r"driver ?[123](?: name)?", value)]
                    if not driver_cols:
                        continue
                    def col(*names):
                        for i, value in enumerate(h):
                            if value in names:
                                return i
                        return None
                    number_col = col("#", "car #", "car number", "number", "car no", "car no.")
                    team_col = col("team", "team name", "entrant", "entrant name", "entrant team")
                    car_col = col("car", "car make model", "car model", "make model", "car make")
                    class_col = col("class", "category", "championship", "entry class")
                    if None in (number_col, team_col, car_col, class_col):
                        continue
                    for row in rows[header_index + 1:]:
                        if len(row) <= max(number_col, team_col, car_col, class_col, *driver_cols):
                            continue
                        number = row[number_col].strip().lstrip("#")
                        team = row[team_col]
                        car = row[car_col]
                        entry_class = row[class_col].upper()
                        if not number or not team or not car or not entry_class or norm(number) in ("qt", "total"):
                            continue
                        drivers = []
                        for driver_col in driver_cols:
                            name = row[driver_col] if driver_col < len(row) else ""
                            if not name or norm(name) in ("tba", "to be advised", "driver"):
                                continue
                            next_driver = min([x for x in driver_cols if x > driver_col] or [len(h)])
                            rating_col = next((i for i in range(driver_col + 1, min(next_driver, len(h))) if h[i] in ("cat", "grade", "category", "driver category")), None)
                            rating = row[rating_col].upper()[:1] if rating_col is not None and rating_col < len(row) else ""
                            nationality_col = next((i for i in range(driver_col + 1, min(next_driver, len(h))) if h[i] in ("nat", "nationality", "lic")), None)
                            nationality = row[nationality_col].upper() if nationality_col is not None and nationality_col < len(row) else ""
                            drivers.append({"name": name, "category": rating, "nationality": nationality})
                        if drivers:
                            parsed.append({
                                "number": number, "team": team, "car": car,
                                "entryClass": entry_class, "drivers": drivers
                            })
                    if parsed:
                        return parsed
    return parsed


def videos_from_sources():
    videos = {}
    library_path = Path("video-library.json")
    if library_path.exists():
        try:
            for item in json.loads(library_path.read_text(encoding="utf-8")).get("videos", []):
                videos[item.get("id")] = item
        except (ValueError, OSError):
            pass
    # Also include the manually curated videos that may not yet be in the archive scrape.
    index = Path("index.html").read_text(encoding="utf-8")
    pattern = re.compile(r"\{id:'([^']+)',title:'([^']*)',type:'([^']+)',series:'([^']+)',circuit:'([^']+)',date:'([^']+)'")
    for match in pattern.finditer(index):
        video_id, title, kind, series, circuit, date = match.groups()
        videos[video_id] = {"id": video_id, "title": title, "type": kind, "series": series, "circuit": circuit, "date": date}
    return list(videos.values())


def event_video_ids(event, year, region, videos):
    event_name = norm(event)
    ignored = {"circuit", "international", "speedway", "raceway", "grand", "prix", "park", "hours", "round", "event"}
    aliases = {event_name}
    aliases.update(token for token in event_name.split() if len(token) >= 3 and token not in ignored)
    for suffix in ("international circuit", "international speedway", "grand prix circuit", "grand prix", "raceway", "circuit", "international", "park"):
        aliases = {re.sub(r"\b" + re.escape(suffix) + r"\b", "", item).strip() for item in aliases}
    aliases = {item for item in aliases if len(item) >= 3 and item not in ignored}
    matched = []
    for video in videos:
        if str(video.get("date", "")).startswith(year) and video.get("series") == region:
            haystack = norm(video.get("circuit", "") + " " + video.get("title", ""))
            if any(alias in haystack or haystack in alias for alias in aliases):
                matched.append(video["id"])
    return sorted(set(matched))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print("Discovering official 2025-2026 SRO event noticeboards...")
    found = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
        futures = [pool.submit(noticeboard, region, meeting_id)
                   for region in REGIONS for meeting_id in MEETING_IDS]
        for future in concurrent.futures.as_completed(futures):
            result = future.result()
            if result:
                found.append(result)
    print(f"Found {len(found)} event noticeboards in the requested seasons.")
    videos = videos_from_sources()
    events = {}
    video_map = {}
    # Preserve the hand-verified Monza list even when the noticeboard scraper
    # cannot parse that PDF revision. This also guarantees a valid manifest.
    monza_file = OUT / "2025-monza.js"
    if monza_file.exists():
        monza_ids = ["UP0qpxS0uCg", "nqOV1JTp4Ak"]
        events["2025-monza"] = {
            "file": "2025-monza.js", "event": "Monza", "season": 2025,
            "series": "europe", "videoIds": monza_ids
        }
        for video_id in monza_ids:
            video_map[video_id] = "2025-monza"
    for board in sorted(found, key=lambda x: (x["region"], x["year"], x["meeting_id"])):
        region, year = board["region"], board["year"]
        event = re.sub(r"\s+20(?:25|26)$", "", board["title"], flags=re.I).strip()
        key = f"{year}-{slug(event)}"
        pdf_url = board["documents"][0][2]
        label = board["documents"][0][1]
        temp = OUT / f".{key}.pdf"
        try:
            response = SESSION.get(pdf_url, timeout=35)
            response.raise_for_status()
            temp.write_bytes(response.content)
            entries = parse_table_rows(temp)
        except Exception as error:
            print(f"Could not parse {event} ({year}): {error}")
            entries = []
        finally:
            temp.unlink(missing_ok=True)
        if len(entries) < 2:
            print(f"Skipped {event} ({year}): no reliable structured entry rows extracted.")
            continue
        video_ids = event_video_ids(event, year, region, videos)
        if not video_ids:
            continue
        source_label = label or "Official event entry list"
        payload = {
            "season": int(year), "series": f"GT World Challenge {region.title()}",
            "event": event, "session": "Event entry list", "videoIds": video_ids,
            "source": pdf_url, "sourceLabel": source_label, "entries": entries
        }
        # Keep the existing hand-verified Monza list rather than replacing it with
        # a different PDF revision or parser output.
        if key == "2025-monza":
            existing = OUT / "2025-monza.js"
            if existing.exists():
                events[key] = {"file": "2025-monza.js", "event": event, "season": int(year), "series": region, "videoIds": video_ids}
                for video_id in video_ids:
                    video_map[video_id] = key
                continue
        filename = key + ".js"
        js = "window.GTWC_ENTRY_LISTS = window.GTWC_ENTRY_LISTS || {};\n"
        js += "window.GTWC_ENTRY_LISTS[" + json.dumps(key) + "] = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n"
        (OUT / filename).write_text(js, encoding="utf-8")
        events[key] = {"file": filename, "event": event, "season": int(year), "series": region, "videoIds": video_ids}
        for video_id in video_ids:
            video_map[video_id] = key
        print(f"Added {event} {year}: {len(entries)} cars, {len(video_ids)} videos.")
        time.sleep(0.1)
    manifest = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "Official SRO regional event noticeboards and event entry-list PDFs",
        "events": events, "videoMap": video_map
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest contains {len(events)} event lists and maps {len(video_map)} race/highlight videos.")


if __name__ == "__main__":
    main()
