from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import importlib.util
import json
import sys
import unittest
from drishti import extract

class DocumentTests(TestCase):
    def test_csv_and_json_coordinates(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"r.csv"
            path.write_text('location,total\n"North, East",72\n')
            data=extract(file=path,fields=["tables"])
            self.assertEqual(data["data"]["tables"][0][1],["North, East","72"])
            self.assertEqual(data["evidence"][-1]["locator"],"csv:record=2,column=2")
            path=path.with_suffix(".json")
            path.write_text('{"a/b":["wood","steel"]}')
            data=extract(file=path,fields=["passages"],query="steel")
            self.assertEqual(data["evidence"][0]["locator"],"json-pointer:/a~1b/1")
            path.write_text('{incomplete')
            self.assertEqual(extract(file=path)["error"]["code"],"invalid_document")

    @unittest.skipUnless(sys.platform=="linux" and importlib.util.find_spec("pypdf"), "Linux PDF extra")
    def test_pdf_evidence(self):
        p=Path(__file__).resolve().parents[1]/"datasets/transit.pdf"
        result=extract(file=p,fields=["passages"],query="corridor")
        self.assertEqual(result["evidence"][0]["locator"],"pdf:page=1")
        self.assertIn("Western corridor",result["data"]["passages"][0])

    def test_blank_csv_records_and_duplicate_json_keys(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"skipped.csv"
            p.write_text("name\n\nPlant A\n")
            self.assertEqual(extract(file=p)["evidence"][-1]["locator"],"csv:record=3,column=1")
            p=p.with_suffix(".json")
            p.write_text('{"x":"old","x":"new"}')
            self.assertEqual(extract(file=p)["error"]["code"],"invalid_document")

    def test_document_limits_and_invalid_encoding(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"over.csv"
            p.write_text("a\n"*501)
            self.assertEqual(extract(file=p)["error"]["code"],"document_limit")
            p=p.with_suffix(".json")
            p.write_text("["*55+'"x"'+"]"*55)
            self.assertEqual(extract(file=p)["error"]["code"],"document_limit")
            p.write_bytes(b'\xff')
            self.assertEqual(extract(file=p)["error"]["code"],"invalid_document")

    def test_json_with_an_unpaired_surrogate_stays_encodable(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"broken.json"
            p.write_text('{"a":"canal \\ud800 report","b":"canal opened"}',encoding="utf-8")
            result=extract(file=p,query="canal",fields=["passages"])
            self.assertEqual(result["data"]["passages"],["canal opened"])
            json.dumps(result,ensure_ascii=False).encode("utf-8")
