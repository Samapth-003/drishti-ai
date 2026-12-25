"""Command line entry point for DRISHTI."""

import argparse
import json
import sqlite3

from .engine import extract
from .html import FIELDS


def main():
    parser = argparse.ArgumentParser(description="Extract evidence-backed fields from HTML or supported documents.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", help="Path to an HTML, CSV, JSON or PDF file")
    source.add_argument("--url", help="Public HTTPS page")
    parser.add_argument("--query", default="", help="Words or a request used to rank passages and filter tables")
    planner = parser.add_mutually_exclusive_group()
    planner.add_argument("--instruction", help="Infer the requested output fields using the bundled model")
    planner.add_argument("--field", dest="fields", action="append", choices=FIELDS, help="Select a field (repeatable)")
    parser.add_argument("--render-local", action="store_true", help="Render trusted local HTML if fields are missing")
    parser.add_argument("--state", help="SQLite observations database")
    args = parser.parse_args()
    try:
        from .observations import Observations
        result = extract(
            observations=Observations(args.state) if args.state else None,
            render_local=args.render_local, url=args.url, file=args.file,
            fields=args.fields, instruction=args.instruction, query=args.query,
        )
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if result["validation_status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
