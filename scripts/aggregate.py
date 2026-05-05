#!/usr/bin/env python3
"""Aggregate GBIF and NCBI records into grid cells."""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRID_PATH = ROOT / "data" / "processed" / "grid.json"
GBIF_PATH = ROOT / "data" / "raw" / "gbif.json"
NCBI_PATH = ROOT / "data" / "raw" / "ncbi.json"
OUTPUT_PATH = ROOT / "data" / "processed" / "cells.json"


def load_json(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def cell_id_for_point(lat: float, lon: float) -> str | None:
    """Map lat/lon point to a 1-degree cell id."""
    if lat < -90 or lat > 90 or lon < -180 or lon > 180:
        return None

    # Clamp boundary values into the last valid cell.
    lat_cell = int(math.floor(lat))
    lon_cell = int(math.floor(lon))

    if lat_cell == 90:
        lat_cell = 89
    if lon_cell == 180:
        lon_cell = 179

    return f"{lat_cell}_{lon_cell}"


def gc_content(sequence: str) -> float | None:
    """Compute GC fraction as (G + C) / sequence length."""
    if not sequence:
        return None
    seq = sequence.upper()
    length = len(seq)
    if length == 0:
        return None

    gc_count = seq.count("G") + seq.count("C")
    return gc_count / length


def aggregate() -> list[dict]:
    grid = load_json(GRID_PATH)
    gbif = load_json(GBIF_PATH)
    ncbi = load_json(NCBI_PATH)

    by_id = {cell["id"]: cell for cell in grid}
    gc_sums: dict[str, float] = {}

    for record in gbif:
        lat = record.get("lat")
        lon = record.get("lon")
        if lat is None or lon is None:
            continue

        cell_id = cell_id_for_point(float(lat), float(lon))
        if cell_id is None:
            continue

        cell = by_id.get(cell_id)
        if cell is None:
            continue

        cell["gbif_count"] += 1

    for record in ncbi:
        lat = record.get("lat")
        lon = record.get("lon")
        sequence = record.get("sequence", "")
        if lat is None or lon is None:
            continue

        cell_id = cell_id_for_point(float(lat), float(lon))
        if cell_id is None:
            continue

        cell = by_id.get(cell_id)
        if cell is None:
            continue

        cell["sampling_count"] += 1

        gc = gc_content(sequence)
        if gc is not None:
            gc_sums[cell_id] = gc_sums.get(cell_id, 0.0) + gc

    for cell_id, cell in by_id.items():
        count = cell["sampling_count"]
        if count > 0 and cell_id in gc_sums:
            cell["avg_gc"] = gc_sums[cell_id] / count
        else:
            cell["avg_gc"] = None

    return list(by_id.values())


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cells = aggregate()

    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(cells, f)

    print(f"Wrote {len(cells)} aggregated cells to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
