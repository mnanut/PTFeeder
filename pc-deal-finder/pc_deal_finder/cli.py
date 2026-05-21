"""Command-line entry point for pc-deal-finder."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from .rank import rank, to_markdown
from .scraper import Listing, listing_to_dict, scrape

DEFAULT_QUERIES = [
    "gaming pc 14700",
    "gaming pc 14900",
    "gaming pc 7800x3d",
    "gaming pc 7950x3d",
    "gaming pc 9800x3d",
    "gaming pc 9950x3d",
    "gaming pc ddr5",
    "desktop computer ddr5",
]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="pc-deal-finder")
    p.add_argument("--location", default="kitchener", help="FB Marketplace location slug")
    p.add_argument("--radius", type=int, default=40, help="search radius in km")
    p.add_argument("--max-price", type=int, default=None, help="upper price filter (CAD)")
    p.add_argument("--queries", nargs="*", default=None, help="override default queries")
    p.add_argument("--headed", action="store_true", help="run with visible browser window")
    p.add_argument(
        "--no-details",
        action="store_true",
        help="skip opening individual listings (faster, but title-only matching)",
    )
    p.add_argument("--out-dir", default="out", help="directory to write json/md results")
    p.add_argument("--debug", action="store_true", help="save per-search screenshots")
    return p.parse_args(argv)


async def run(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    debug_dir = str(out_dir) if args.debug else None

    queries = args.queries or DEFAULT_QUERIES

    listings: list[Listing] = await scrape(
        location=args.location,
        queries=queries,
        radius_km=args.radius,
        max_price=args.max_price,
        headless=not args.headed,
        fetch_details=not args.no_details,
        debug_dir=debug_dir,
    )

    raw_path = out_dir / "results.json"
    raw_path.write_text(json.dumps([listing_to_dict(l) for l in listings], indent=2))
    print(f"[cli] wrote {len(listings)} raw listings to {raw_path}")

    ranked = rank(listings)
    md = to_markdown(ranked)
    md_path = out_dir / "report.md"
    md_path.write_text(md)
    print(f"[cli] wrote ranked report to {md_path}")
    print()
    print(md)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
