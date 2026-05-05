#!/usr/bin/env python3
"""Fetch a small real-world sample from GBIF Occurrence API."""

from __future__ import annotations

import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "raw" / "gbif.json"
GBIF_URL = "https://api.gbif.org/v1/occurrence/search"
TARGET_RECORDS = 1000
PAGE_SIZE = 300
REQUEST_DELAY_SECONDS = 0.2

HEADERS = {
    "User-Agent": "observed-biosphere-mvp/0.1 (local static pipeline)",
}


def to_record(item: dict) -> dict | None:
    """Normalize a GBIF record to the fields we need."""
    lat = item.get("decimalLatitude")
    lon = item.get("decimalLongitude")
    if lat is None or lon is None:
        return None

    species = item.get("species") or item.get("scientificName") or "Unknown species"
    return {
        "lat": float(lat),
        "lon": float(lon),
        "species": species,
    }


def fetch_gbif_records() -> list[dict]:
    """Fetch records in pages until we reach target size or no data remains."""
    records: list[dict] = []
    offset = 0

    while len(records) < TARGET_RECORDS:
        remaining = TARGET_RECORDS - len(records)
        limit = PAGE_SIZE if remaining > PAGE_SIZE else remaining

        params = {
            "hasCoordinate": "true",
            "limit": limit,
            "offset": offset,
        }
        response = requests.get(GBIF_URL, params=params, headers=HEADERS, timeout=30)
        response.raise_for_status()

        payload = response.json()
        results = payload.get("results", [])
        if not results:
            break

        for item in results:
            normalized = to_record(item)
            if normalized is not None:
                records.append(normalized)
                if len(records) >= TARGET_RECORDS:
                    break

        offset += len(results)
        time.sleep(REQUEST_DELAY_SECONDS)

    return records


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    records = fetch_gbif_records()

    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(records, f)

    print(f"Wrote {len(records)} GBIF records to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
