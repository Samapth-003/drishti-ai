"""Command line entry point for DRISHTI."""

import argparse
import json

from .engine import extract
from .html import FIELDS


def main():
    parser = argparse.ArgumentParser(description="Extract evidence-backed fields from static HTML.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", help="Path to a UTF-8 HTML file")
    source.add_argument("--url", help="Public HTTPS page")
    parser.add_argument("--query", default="", help="Words or a request used to rank passages and filter tables")
    parser.add_argument("--field", dest="fields", action="append", choices=FIELDS, help="Select a field (repeatable)")
    args = parser.parse_args()
    try:
        result = extract(url=args.url, file=args.file, fields=args.fields or FIELDS, query=args.query)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 1 if result["validation_status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
