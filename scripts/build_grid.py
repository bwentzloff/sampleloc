#!/usr/bin/env python3
"""Build a 1-degree global latitude/longitude grid."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "processed" / "grid.json"


def make_cell(lat_min: int, lon_min: int) -> dict:
    """Create one grid cell with initialized metrics."""
    lat_max = lat_min + 1
    lon_max = lon_min + 1
    return {
        "id": f"{lat_min}_{lon_min}",
        "lat_min": float(lat_min),
        "lat_max": float(lat_max),
        "lon_min": float(lon_min),
        "lon_max": float(lon_max),
        "center": {
            "lat": lat_min + 0.5,
            "lon": lon_min + 0.5,
        },
        "sampling_count": 0,
        "gbif_count": 0,
        "avg_gc": None,
    }


def build_grid() -> list[dict]:
    """Generate all 1-degree cells for Earth."""
    cells = []
    for lat_min in range(-90, 90):
        for lon_min in range(-180, 180):
            cells.append(make_cell(lat_min, lon_min))
    return cells


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    cells = build_grid()
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(cells, f)
    print(f"Wrote {len(cells)} grid cells to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
