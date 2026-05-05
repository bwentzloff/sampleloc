#!/usr/bin/env python3
"""Prepare static site assets from processed data."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "data" / "processed" / "cells.json"
TARGET_PATH = ROOT / "site" / "assets" / "cells.json"


def main() -> None:
    TARGET_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE_PATH, TARGET_PATH)
    print(f"Copied {SOURCE_PATH} -> {TARGET_PATH}")


if __name__ == "__main__":
    main()
