#!/usr/bin/env python3
"""Run the full local static build pipeline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [
    "fetch_gbif.py",
    "fetch_ncbi.py",
    "build_grid.py",
    "aggregate.py",
    "build_site.py",
]


def run_script(name: str) -> None:
    script_path = ROOT / "scripts" / name
    print(f"\n=== Running {name} ===")
    subprocess.run([sys.executable, str(script_path)], cwd=ROOT, check=True)


def main() -> None:
    for script in SCRIPTS:
        run_script(script)

    print("\nPipeline complete. Open site/index.html in a browser.")


if __name__ == "__main__":
    main()
