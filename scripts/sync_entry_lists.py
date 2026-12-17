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
        if region in ("europe", "asia") and meeting_id in (73, 74, 230, 231, 233, 236, 238, 240):
            print(f"Noticeboard probe {region} #{meeting_id}: HTTP {response.status_code}, bytes={len(response.content)}, has_noticeboard={'noticeboard' in response.text.lower()}")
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
            # Event locations include individual countries, not just regional labels.
            match = re.search(
                r"Noticeboard\s*,\s*(.+?)\s*,\s*.*?\b(2025|2026)\b",
                page_title, re.I
            )
            if match:
                title = match.group(1).strip()
        if region in ("europe", "asia") and meeting_id in (73, 74, 230, 231, 233, 236, 238, 240):
            page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
            print(f"Noticeboard title probe {region} #{meeting_id}: title={title!r}, page_title={page_title!r}, headings={headings[:4]!r}")
        year_match = re.search(r"\b(2025|2026)\b", title)
        if not year_match and soup.title:
            year_match = re.search(r"\b(2025|2026)\b", soup.title.get_text(" ", strip=True))
        if not title or not year_match:
            return None
        docs = []
        for a in soup.select("a[href]"):
            href = urljoin(url, a.get("href", ""))
            # SRO noticeboards put the document title in the table row and
            # use a generic "View" anchor for the actual PDF link.
            label = ""
            for parent in a.parents:
                if getattr(parent, "name", "") not in ("tr", "li", "div", "section"):
                    continue
                candidate_label = parent.get_text(" ", strip=True)
                if 8 <= len(candidate_label) <= 300:
                    label = candidate_label
                    if any(term in norm(candidate_label) for term in (
                        "entry list", "entrylist", "list of competitors",
                        "competitors drivers and cars", "official entry list"
                    )):
                        break
            if not label:
                label = a.parent.get_text(" ", strip=True) if a.parent else a.get_text(" ", strip=True)
            combined = norm(label + " " + href)
            if not href.lower().split("?")[0].endswith(".pdf") and "noticedocument_id=" not in href.lower():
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
            if region in ("europe", "asia") and meeting_id in (73, 74, 230, 231, 233, 236, 238, 240):
                page_title = soup.title.get_text(" ", strip=True) if soup.title else ""
                print(f"Noticeboard probe {region} #{meeting_id}: title={title!r}, page_title={page_title!r}, no matching entry-list PDFs")
            return None
        docs.sort(key=lambda item: item[0], reverse=True)
        year = year_match.group(1)
        return {
            "region": region, "meeting_id": meeting_id, "year": year,
            "title": title, "page_url": url, "documents": docs
        }
    except requests.RequestException:
        return None



def entry_list_index_boards(region, year):
    """Read the official event-specific entry-list index where noticeboards omit PDFs."""
    base_url = REGIONS[region] + "/entry-lists"
    try:
        response = SESSION.get(base_url, timeout=18)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        season_id = None
        for option in soup.select("select option"):
            option_label = option.get_text(" ", strip=True)
            if re.search(r"\b" + re.escape(str(year)) + r"\b", option_label):
                season_id = option.get("value")
                break
        if not season_id:
            # Known Asia archive season IDs are used only as a fallback.
            if region == "asia" and year == "2025":
                season_id = "9"
            elif region == "asia" and year == "2026":
                season_id = "10"
            else:
                print(f"No official {region} entry-list season selector found for {year}.")
                return []
        index_url = base_url + "?filter_season_id=" + str(season_id)
        response = SESSION.get(index_url, timeout=18)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        boards = []
        for row in soup.select("tr"):
            cells = row.find_all(["td", "th"])
            if len(cells) < 3:
                continue
            # Some regional tables link the circuit name in the first column
            # and the actual PDF in the final "List" column.
            list_links = cells[-1].select("a[href]")
            row_links = row.select("a[href]")
            link = next((
                a for a in list_links
                if any(term in norm(a.get_text(" ", strip=True)) for term in ("view", "list", "pdf"))
            ), None)
            if not link and list_links:
                link = list_links[0]
            if not link:
                link = next((a for a in row_links if a.get_text(" ", strip=True)), None)
            if not link:
                continue
            href = urljoin(index_url, link.get("href", ""))
            if not href.lower().split("?")[0].endswith(".pdf") and "noticedocument_id=" not in href.lower():
                continue
            event = cells[0].get_text(" ", strip=True)
            date_text = " ".join(cell.get_text(" ", strip=True) for cell in cells[1:])
            if not event or norm(event) in ("race", "season"):
                continue
            event = re.split(r"\s*/\s*", event)[0].strip()
            label = row.get_text(" ", strip=True) or "Official event entry list"
            boards.append({
                "region": region, "meeting_id": 0, "year": str(year),
                "title": event, "page_url": index_url,
                "documents": [(3, label, href)]
            })
        print(f"{region.title()} official entry-list index {year}: found {len(boards)} event PDFs.")
        return boards
    except requests.RequestException as error:
        print(f"Could not read {region} official entry-list index for {year}: {error}")
        return []

def parse_table_rows(pdf_path):
    """Extract event entry rows from SRO PDFs with one- or two-row headers."""
    parsed = []
    table_settings = [
        None,
        {"vertical_strategy": "text", "horizontal_strategy": "text"},
        {"vertical_strategy": "lines", "horizontal_strategy": "text"},
        {"vertical_strategy": "text", "horizontal_strategy": "lines"},
    ]

    def normalize_header(cells):
        values = [norm(cell) for cell in cells]
        compact = []
        i = 0
        while i < len(values):
            value = values[i]
            if value in ("driver", "car") and i + 1 < len(values) and values[i + 1] in ("1", "2", "3", "#", "number"):
                compact.append(value + " " + values[i + 1])
                i += 2
                continue
            compact.append(value)
            i += 1
        return compact

    def find_col(headers, *names):
        for i, value in enumerate(headers):
            if value in names:
                return i
        return None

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
                candidates = []
                for header_index in range(min(12, len(rows))):
                    candidates.append((header_index, rows[header_index]))
                    # SRO PDFs often split the header labels and sublabels over two rows.
                    if header_index + 1 < len(rows) and len(rows[header_index]) == len(rows[header_index + 1]):
                        merged = [
                            " ".join(x for x in (rows[header_index][i], rows[header_index + 1][i]) if x)
                            for i in range(len(rows[header_index]))
                        ]
                        candidates.append((header_index + 1, merged))
                for header_end, header in candidates:
                    h = normalize_header(header)
                    number_col = next((
                        i for i, cell in enumerate(header)
                        if re.fullmatch(r"(?:car\s*)?#|car number|number|car no\.?", str(cell or "").strip(), re.I)
                    ), None)
                    if number_col is None:
                        number_col = find_col(h, "car number", "number", "car no", "car no.")
                    team_col = find_col(h, "team", "team name", "entrant", "entrant name", "entrant team", "team entrant")
                    car_col = find_col(h, "car make model", "car model", "make model", "car make", "car make model type")
                    if car_col is None:
                        car_col = find_col(h, "car")
                    class_col = find_col(h, "class", "category", "championship", "entry class", "cup", "igtc cat")
                    driver_cols = [i for i, value in enumerate(h) if re.fullmatch(r"driver ?[123](?: name)?", value)]
                    if not driver_cols and "starting driver" in h:
                        driver_cols = [h.index("starting driver")]
                    if None in (number_col, team_col, car_col, class_col) or not driver_cols:
                        continue
                    max_col = max(number_col, team_col, car_col, class_col, *driver_cols)
                    for row in rows[header_end + 1:]:
                        if len(row) <= max_col:
                            continue
                        number = row[number_col].strip().lstrip("#")
                        team = row[team_col].strip()
                        car = row[car_col].strip()
                        entry_class = row[class_col].strip().upper()
                        if not number or not team or not car or not entry_class or norm(number) in ("qt", "total", "no"):
                            continue
                        if not re.fullmatch(r"[0-9]{1,4}[A-Za-z]?", number):
                            continue
                        drivers = []
                        for driver_col in driver_cols:
                            name = row[driver_col].strip() if driver_col < len(row) else ""
                            if not name or norm(name) in ("tba", "to be advised", "driver"):
                                continue
                            next_driver = min([x for x in driver_cols if x > driver_col] or [len(h)])
                            rating_col = next((i for i in range(driver_col + 1, min(next_driver, len(h))) if h[i] in ("cat", "grade", "category", "driver category")), None)
                            nationality_col = next((i for i in range(driver_col + 1, min(next_driver, len(h))) if h[i] in ("nat", "nationality", "lic")), None)
                            rating = row[rating_col].strip().upper()[:1] if rating_col is not None and rating_col < len(row) else ""
                            nationality = row[nationality_col].strip().upper() if nationality_col is not None and nationality_col < len(row) else ""
                            drivers.append({"name": name, "category": rating, "nationality": nationality})
                        if drivers:
                            parsed.append({
                                "number": number, "team": team, "car": car,
                                "entryClass": entry_class, "drivers": drivers
                            })
                    if parsed:
                        return parsed
            if not parsed:
                sample_text = (page.extract_text() or "").replace(chr(10), " | ")[:900]
                print(f"PDF extraction diagnostic: text={sample_text!r}")
                if tables:
                    print(f"PDF table diagnostic: {tables[0][:3]!r}")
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
    """Match videos to one event using a full venue phrase or an explicit venue alias.

    Do not split an event name into generic words: that caused Sydney/The Bend and
    Fuji/Okayama/Shanghai entry lists to claim the same videos.
    """
    event_name = norm(event)
    aliases = {event_name} if event_name else set()
    venue_aliases = {
        "shell v power motorsport park the bend": {"the bend"},
        "fuji international speedway": {"fuji"},
        "okayama international circuit": {"okayama"},
        "pertamina mandalika international circuit": {"mandalika"},
        "sepang international circuit": {"sepang"},
        "phillip island grand prix circuit": {"phillip island"},
        "crowdstrike 24 hours of spa": {"spa24h", "spa 24h", "spa francorchamps"},
        "circuit paul ricard": {"paul ricard"},
        "circuit of the americas": {"circuit of the americas", "cota"},
        "hidden valley raceway": {"hidden valley"},
        "adelaide parklands circuit": {"adelaide"},
        "sydney motorsport park": {"sydney"},
        "queensland raceway": {"queensland"},
        "mount panorama circuit": {"mount panorama", "bathurst"},
        "indianapolis motor speedway": {"indianapolis"},
        "nurburgring": {"nurburgring"},
        "shanghai international circuit": {"shanghai"},
        "beijing street circuit": {"beijing"},
        "sandown international raceway": {"sandown"},
    }
    for venue, values in venue_aliases.items():
        if venue in event_name or event_name in venue:
            aliases.update(norm(value) for value in values)
    aliases = {alias for alias in aliases if len(alias) >= 4}
    matched = []
    for video in videos:
        if str(video.get("date", "")).startswith(year) and video.get("series") == region:
            haystack = norm(video.get("circuit", "") + " " + video.get("title", ""))
            if any(alias in haystack for alias in aliases):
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
    noticeboard_found = list(found)
    for region in REGIONS:
        for year in YEARS:
            for index_board in entry_list_index_boards(region, year):
                index_video_ids = set(event_video_ids(index_board["title"], year, region, videos))
                if not index_video_ids:
                    continue
                matched_board = None
                for board in noticeboard_found:
                    if board["region"] != region or board["year"] != year:
                        continue
                    if index_video_ids.intersection(event_video_ids(board["title"], year, region, videos)):
                        matched_board = board
                        break
                if matched_board:
                    matched_board["documents"].extend(index_board["documents"])
                    matched_board["documents"].sort(key=lambda item: item[0], reverse=True)
                else:
                    found.append(index_board)

    # Start from the last known-good manifest. A failed scrape must never erase
    # verified event mappings or replace a working driver list with an empty file.
    manifest_path = OUT / "manifest.json"
    previous = {}
    if manifest_path.exists():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            previous = {}
    events = {}
    video_map = {}
    for key, item in previous.get("events", {}).items():
        filename = item.get("file", "")
        if filename and (OUT / filename).exists():
            existing_text = (OUT / filename).read_text(encoding="utf-8")
            # Do not preserve an old Bronze Test authorization list as a race entry list.
            if "bronze test" in existing_text.lower():
                print(f"  Removing preliminary Bronze Test mapping {key}.")
                continue
            events[key] = item
            for video_id in item.get("videoIds", []):
                video_map[video_id] = key

    # Keep the hand-verified Monza list even if the noticeboard is unavailable.
    monza_file = OUT / "2025-monza.js"
    if monza_file.exists():
        monza_ids = ["UP0qpxS0uCg", "nqOV1JTp4Ak"]
        events["2025-monza"] = {
            "file": "2025-monza.js", "event": "Monza", "season": 2025,
            "series": "europe", "videoIds": monza_ids
        }
        for video_id in monza_ids:
            video_map[video_id] = "2025-monza"

    added = 0
    for board in sorted(found, key=lambda x: (x["region"], x["year"], x["meeting_id"])):
        region, year = board["region"], board["year"]
        event = re.sub(r"\s+20(?:25|26)$", "", board["title"], flags=re.I).strip()
        key = f"{year}-{slug(event)}"
        entries = []
        chosen_url = ""
        chosen_label = ""
        # Try all official entry-list candidates, not just the first PDF link.
        for score, label, pdf_url in board["documents"]:
            # A Bronze Test authorization list is not the event race entry list.
            if "bronze test" in label.lower():
                print(f"  Skipping non-race Bronze Test document for {event}.")
                continue
            temp = OUT / f".{key}.pdf"
            try:
                response = SESSION.get(pdf_url, timeout=35)
                response.raise_for_status()
                temp.write_bytes(response.content)
                candidate = parse_table_rows(temp)
                if len(candidate) >= 2:
                    entries, chosen_url, chosen_label = candidate, pdf_url, label
                    break
                print(f"  Parser found {len(candidate)} cars in {label} for {event}; trying next official document.")
            except Exception as error:
                print(f"  Could not parse {label} for {event}: {error}")
            finally:
                temp.unlink(missing_ok=True)
        if len(entries) < 2:
            print(f"Skipped {event} ({year}): no reliable structured entry rows extracted; preserving any existing list.")
            continue

        video_ids = event_video_ids(event, year, region, videos)
        if not video_ids:
            print(f"Parsed {event} ({year}) but found no matching race/highlight videos; preserving data for a later match.")
            continue

        # Do not overwrite a manually verified event file with a smaller or
        # less complete automatic extraction.
        existing = events.get(key)
        if existing:
            existing_file = OUT / existing.get("file", "")
            if existing_file.exists():
                try:
                    existing_text = existing_file.read_text(encoding="utf-8")
                    existing_count = existing_text.count('"number"')
                    if existing_count >= len(entries):
                        for video_id in video_ids:
                            video_map[video_id] = key
                        existing["videoIds"] = sorted(set(existing.get("videoIds", []) + video_ids))
                        continue
                except OSError:
                    pass

        source_label = chosen_label or "Official event entry list"
        payload = {
            "season": int(year), "series": f"GT World Challenge {region.title()}",
            "event": event, "session": "Event entry list", "videoIds": video_ids,
            "source": chosen_url, "sourceLabel": source_label, "entries": entries
        }
        filename = key + ".js"
        js = "window.GTWC_ENTRY_LISTS = window.GTWC_ENTRY_LISTS || {};" + chr(10)
        js += "window.GTWC_ENTRY_LISTS[" + json.dumps(key) + "] = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";" + chr(10)
        (OUT / filename).write_text(js, encoding="utf-8")
        events[key] = {"file": filename, "event": event, "season": int(year), "series": region, "videoIds": video_ids}
        for video_id in video_ids:
            video_map[video_id] = key
        added += 1
        print(f"Added {event} {year}: {len(entries)} cars, {len(video_ids)} videos.")
        time.sleep(0.1)

    # Recalculate every event's video IDs from strict venue aliases. This also
    # removes stale and overlapping IDs left by earlier broad-token matching.
    video_map = {}
    for key, item in events.items():
        expected_ids = event_video_ids(
            item.get("event", ""), str(item.get("season", "")),
            item.get("series", ""), videos
        )
        item["videoIds"] = expected_ids
        for video_id in expected_ids:
            if video_id in video_map:
                raise RuntimeError(
                    f"Ambiguous video mapping for {video_id}: "
                    f"{video_map[video_id]} and {key}"
                )
            video_map[video_id] = key

    # Never write an empty manifest after an upstream parsing or availability failure.
    if not events:
        raise RuntimeError("No verified event lists are available; refusing to publish an empty manifest.")
    manifest = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "Official SRO regional event noticeboards and event entry-list PDFs",
        "events": events, "videoMap": video_map
    }
    if previous.get("events", {}) == events and previous.get("videoMap", {}) == video_map:
        print("Verified event mappings are unchanged; leaving the manifest untouched.")
    else:
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    print(f"Manifest contains {len(events)} event lists and maps {len(video_map)} race/highlight videos; added {added} new event lists.")


if __name__ == "__main__":
    main()
