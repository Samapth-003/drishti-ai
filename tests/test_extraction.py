import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from drishti import extract

from drishti.html import extract_fields
from drishti.policy import MAX_BYTES


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "datasets" / "notice.html"


class StaticExtractionTests(unittest.TestCase):
    def test_extracts_expected_values_with_evidence(self):
        result = extract(file=FIXTURE, query="when is maintenance")
        self.assertEqual(result["validation_status"], "complete")
        self.assertEqual(result["data"]["title"], "River Gauge Maintenance Notice")
        self.assertEqual(result["data"]["publication_timestamp"], "2026-06-12T09:30:00+05:30")
        self.assertEqual(result["data"]["tables"][0][1], ["East embankment", "08:00–10:30"])
        self.assertIn("Maintenance begins at 08:00", " ".join(result["data"]["passages"]))
        self.assertEqual(set(result["data"]), {item["field"] for item in result["evidence"]})
        self.assertTrue(all(item["locator"] for item in result["evidence"]))
        self.assertEqual(len(result["sha256"]), 64)
        self.assertIsNone(result["confidence"])

    def test_marks_missing_fields_without_guessing(self):
        result = extract(file=FIXTURE, query="volcano", fields=["passages", "tables"])
        self.assertEqual(result["validation_status"], "missing")
        self.assertEqual(result["missing_fields"], ["passages", "tables"])
        self.assertEqual(result["data"], {})

    def test_no_implicit_publication_timestamp(self):
        html = '<time datetime="2026-06-14">14 June</time><meta property="article:published_time" content="2026-06-15T07:30">'
        data, evidence = extract_fields(html, "", ["publication_timestamp"])
        self.assertEqual((data, evidence), ({}, []))

    def test_explicit_date_only_considered_at_original_precision(self):
        html = '<time itemprop="datePublished" datetime="2026-06-14">14 June</time>'
        data, evidence = extract_fields(html, "", ["publication_timestamp"])
        self.assertEqual(data["publication_timestamp"], "2026-06-14")
        self.assertEqual(evidence[0]["text"], "2026-06-14")

    def test_ignores_hidden_passages_and_preserves_inline_words(self):
        html = '<main><p>embank<b>ment</b><br>level</p><p hidden>secret</p><p>visible</p></main>'
        data, _ = extract_fields(html, "", ["passages"])
        self.assertEqual(data["passages"], ["embankment level", "visible"])

    def test_recovers_simple_table_with_optional_end_tags(self):
        html = "<table><tr><th>Station<th>Window<tr><td>East<td>morning</table>"
        data, _ = extract_fields(html, "", ["tables"])
        self.assertEqual(data["tables"], [[["Station", "Window"], ["East", "morning"]]])

    def test_returns_structured_error_for_oversized_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "too_big.html"
            path.write_bytes(b"x" * (MAX_BYTES + 1))
            result = extract(file=path)
        self.assertEqual(result["validation_status"], "error")
        self.assertEqual(result["error"]["code"], "response_too_large")

    def test_reports_unavailable_file(self):
        with TemporaryDirectory() as directory:
            result = extract(file=Path(directory) / "missing.html")
        self.assertEqual(result["error"]["code"], "file_unavailable")

    def test_invalid_url_omits_credentials(self):
        result = extract(url="https://alice:sensitive@example.com/")
        self.assertEqual(result["error"]["code"], "invalid_url")
        self.assertNotIn("sensitive", json.dumps(result))

    def test_cli_outputs_json(self):
        process = subprocess.run(
            [sys.executable, "-m", "drishti", "--file", str(FIXTURE), "--field", "title"],
            cwd=ROOT, env=os.environ, capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(process.stdout)["data"]["title"], "River Gauge Maintenance Notice")


if __name__ == "__main__":
    unittest.main()
