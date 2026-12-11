"""Build one evidence-backed SANKALAN source record from a supplied bulletin."""
import argparse
import json
from pathlib import Path

from drishti import extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path)
    source.add_argument("--url")
    args = parser.parse_args()
    result = extract(file=args.file, url=args.url, fields=["title", "publication_timestamp", "passages"])
    report = {
        "source": result["source_url"],
        "retrieved_at": result["retrieved_at"],
        "published_at": result["data"].get("publication_timestamp"),
        "headline": result["data"].get("title"),
        "passages": result["data"].get("passages", []),
        "evidence": result["evidence"],
        "status": result["validation_status"],
        "error": result["error"],
    }
    print(json.dumps(report, indent=2))
    return int(report["status"] == "error")


if __name__ == "__main__":
    raise SystemExit(main())
