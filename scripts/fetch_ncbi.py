#!/usr/bin/env python3
"""Fetch a small set of NCBI nucleotide records with sequence + geo metadata."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "raw" / "ncbi.json"

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

TARGET_RECORDS = 300
ESEARCH_RETMAX = 500
EFETCH_BATCH_SIZE = 20
REQUEST_DELAY_SECONDS = 0.35

HEADERS = {
    "User-Agent": "observed-biosphere-mvp/0.1 (local static pipeline)",
}

# Small fallback map for records that only provide country metadata.
COUNTRY_CENTROIDS = {
    "argentina": (-38.4, -63.6),
    "australia": (-25.3, 133.8),
    "brazil": (-14.2, -51.9),
    "canada": (56.1, -106.3),
    "chile": (-35.7, -71.5),
    "china": (35.9, 104.2),
    "france": (46.2, 2.2),
    "germany": (51.2, 10.4),
    "india": (20.6, 78.9),
    "japan": (36.2, 138.3),
    "mexico": (23.6, -102.6),
    "south africa": (-30.6, 22.9),
    "spain": (40.5, -3.7),
    "uk": (55.0, -3.4),
    "united kingdom": (55.0, -3.4),
    "usa": (39.8, -98.6),
    "united states": (39.8, -98.6),
}


def search_nuccore_ids() -> list[str]:
    """Find nuccore IDs likely to include sequence and location metadata."""
    terms = [
        # Mitochondrial records frequently include /lat_lon and complete ORIGIN data.
        'lat_lon[All Fields] AND mitochondrion[Filter] AND srcdb_genbank[PROP]',
        # Secondary query to broaden coverage if needed.
        'lat_lon[All Fields] AND "gene"[Title] NOT wgs[All Fields] AND srcdb_genbank[PROP]',
        # Fallback query for country-only records where centroid fallback can apply.
        'country[All Fields] AND "gene"[Title] NOT wgs[All Fields] AND srcdb_genbank[PROP]',
    ]

    seen: set[str] = set()
    collected: list[str] = []

    for term in terms:
        params = {
            "db": "nuccore",
            "retmode": "json",
            "retmax": ESEARCH_RETMAX,
            "term": term,
        }
        response = requests.get(ESEARCH_URL, params=params, headers=HEADERS, timeout=30)
        response.raise_for_status()
        data = response.json()
        ids = data.get("esearchresult", {}).get("idlist", [])

        for item in ids:
            if item not in seen:
                seen.add(item)
                collected.append(item)

        if len(collected) >= ESEARCH_RETMAX:
            break

        time.sleep(REQUEST_DELAY_SECONDS)

    return collected


def parse_lat_lon(value: str) -> tuple[float, float] | None:
    """Parse lat/lon text from NCBI qualifiers and comment metadata."""
    text = value.strip().replace(",", " ")

    # Pattern like: 19.0517 -65.4333
    decimal_pair = re.search(
        r"(-?[0-9]+(?:\.[0-9]+)?)\s+(-?[0-9]+(?:\.[0-9]+)?)",
        text,
    )
    if decimal_pair:
        lat = float(decimal_pair.group(1))
        lon = float(decimal_pair.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return (lat, lon)

    pattern = re.compile(
        r"([0-9]+(?:\.[0-9]+)?)\s*([NS])\s+([0-9]+(?:\.[0-9]+)?)\s*([EW])",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None

    lat = float(match.group(1))
    if match.group(2).upper() == "S":
        lat *= -1

    lon = float(match.group(3))
    if match.group(4).upper() == "W":
        lon *= -1

    return (lat, lon)


def country_to_coordinates(country_qualifier: str | None) -> tuple[float, float] | None:
    """Map a country label like 'USA: California' to a rough centroid."""
    if not country_qualifier:
        return None

    country_name = country_qualifier.split(":", 1)[0].strip().lower()
    return COUNTRY_CENTROIDS.get(country_name)


def extract_sequence(record_text: str) -> str:
    """Extract sequence letters from ORIGIN section of a GenBank record."""
    origin_index = record_text.find("ORIGIN")
    if origin_index == -1:
        return ""

    origin_text = record_text[origin_index + len("ORIGIN") :]
    sequence = re.sub(r"[^acgtACGT]", "", origin_text)
    return sequence.upper()


def parse_genbank_record(record_text: str) -> dict | None:
    """Extract organism, sequence, and coordinates from one GenBank text record."""
    sequence = extract_sequence(record_text)
    if not sequence:
        return None

    organism_match = re.search(r"^\s+ORGANISM\s+(.+)$", record_text, flags=re.MULTILINE)
    organism = organism_match.group(1).strip() if organism_match else "Unknown organism"

    lat_lon_match = re.search(r'/lat_lon="([^"]+)"', record_text)
    if not lat_lon_match:
        # Some records keep location data in structured comments instead of qualifiers.
        lat_lon_match = re.search(r"lat_lon\s*::\s*([^\n\r]+)", record_text, flags=re.IGNORECASE)

    country_match = re.search(r'/country="([^"]+)"', record_text)
    if not country_match:
        country_match = re.search(r'/geo_loc_name="([^"]+)"', record_text)
    if not country_match:
        country_match = re.search(r"geo_loc_name\s*::\s*([^\n\r]+)", record_text, flags=re.IGNORECASE)

    coords = None
    if lat_lon_match:
        coords = parse_lat_lon(lat_lon_match.group(1))
    if coords is None:
        country_text = country_match.group(1) if country_match else None
        coords = country_to_coordinates(country_text)
    if coords is None:
        return None

    return {
        "sequence": sequence,
        "organism": organism,
        "lat": float(coords[0]),
        "lon": float(coords[1]),
    }


def fetch_genbank_batch(id_batch: list[str]) -> str:
    """Download GenBank records for a chunk of IDs."""
    params = {
        "db": "nuccore",
        "id": ",".join(id_batch),
        "rettype": "gb",
        "retmode": "text",
    }
    response = requests.get(EFETCH_URL, params=params, headers=HEADERS, timeout=60)
    response.raise_for_status()
    return response.text


def fetch_ncbi_records() -> list[dict]:
    """Fetch and parse NCBI records until target count is reached."""
    ids = search_nuccore_ids()
    records: list[dict] = []

    for i in range(0, len(ids), EFETCH_BATCH_SIZE):
        batch_ids = ids[i : i + EFETCH_BATCH_SIZE]
        if not batch_ids:
            continue

        text = fetch_genbank_batch(batch_ids)

        # Each GenBank record ends with //
        for block in text.split("\n//"):
            cleaned = block.strip()
            if not cleaned:
                continue
            parsed = parse_genbank_record(cleaned)
            if parsed is not None:
                records.append(parsed)
                if len(records) >= TARGET_RECORDS:
                    return records

        time.sleep(REQUEST_DELAY_SECONDS)

    return records


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    records = fetch_ncbi_records()

    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(records, f)

    print(f"Wrote {len(records)} NCBI records to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
