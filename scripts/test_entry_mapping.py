#!/usr/bin/env python3
"""Regression tests for strict year and venue matching in driver-list discovery."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync_entry_lists", ROOT / "scripts/sync_entry_lists.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

videos = [
    {"id": "sydney25", "date": "2025-05-03", "series": "australia", "circuit": "GT Festival Sydney", "title": "Race 1 GT Festival Sydney"},
    {"id": "bend25", "date": "2025-09-06", "series": "australia", "circuit": "The Bend", "title": "Race 1 The Bend"},
    {"id": "sydney26", "date": "2026-09-19", "series": "australia", "circuit": "GT Festival Sydney", "title": "Race 1 GT Festival Sydney"},
    {"id": "shanghai26", "date": "2026-03-14", "series": "asia", "circuit": "SRO GT Cup Shanghai", "title": "Shanghai Race 1"},
    {"id": "fuji26", "date": "2026-07-11", "series": "asia", "circuit": "Fuji", "title": "Race 1 Fuji"},
    {"id": "okayama26", "date": "2026-08-29", "series": "asia", "circuit": "Okayama", "title": "Race 1 Okayama"},
]

def expect(event, year, region, wanted):
    actual = module.event_video_ids(event, year, region, videos)
    assert actual == wanted, f"{event} {year}: expected {wanted}, got {actual}"

expect("Sydney Motorsport Park", "2025", "australia", ["sydney25"])
expect("Shell V-Power Motorsport Park (The Bend)", "2025", "australia", ["bend25"])
expect("Sydney Motorsport Park", "2026", "australia", ["sydney26"])
expect("Shanghai International Circuit", "2026", "asia", ["shanghai26"])
expect("Fuji International Speedway (SRO GT PowerTour)", "2026", "asia", ["fuji26"])
expect("Okayama International Circuit (SRO GT PowerTour)", "2026", "asia", ["okayama26"])
print("PASS: year-specific venue matching keeps Sydney, The Bend, Shanghai, Fuji, and Okayama separate.")
