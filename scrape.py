#!/usr/bin/env python3
"""CLI entry point for the web scraper toolkit.

Usage:
    python scrape.py                      # uses config.yaml
    python scrape.py --config other.yaml
    python scrape.py --engine playwright  # override engine from CLI
    python scrape.py --quiet
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Make `src/` importable without installation.
sys.path.insert(0, str(Path(__file__).parent / "src"))

from scraper import Config, Scraper  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Config-driven web scraper.")
    parser.add_argument("--config", default="config.yaml", help="Path to YAML config.")
    parser.add_argument("--engine", choices=["requests", "playwright"],
                        help="Override the rendering engine from config.")
    parser.add_argument("--quiet", action="store_true", help="Only log warnings/errors.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    cfg = Config.from_yaml(args.config)
    if args.engine:
        cfg.engine = args.engine

    rows = Scraper(cfg).run_and_save()
    print(f"\nScraped {len(rows)} records -> {cfg.output.csv_path}, {cfg.output.xlsx_path}")
    if rows:
        print("Sample:", rows[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
