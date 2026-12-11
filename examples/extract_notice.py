from pathlib import Path

from drishti import extract

repo = Path(__file__).resolve().parents[1]
result = extract(file=repo / "datasets" / "notice.html", query="maintenance schedule")
for passage in result["data"].get("passages", []):
    print(passage)
