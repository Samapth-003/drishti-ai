import unittest
from pathlib import Path
from unittest.mock import patch

from drishti import extract
from drishti.intent import plan

NOTICE = Path(__file__).resolve().parents[1] / "datasets/notice.html"


class InstructionTests(unittest.TestCase):
    def test_compound_request_chooses_fields_and_preserves_evidence(self):
        result = extract(file=NOTICE, instruction="headline and publication date")
        self.assertEqual(set(result["data"]), {"title", "publication_timestamp"})
        self.assertEqual({entry["field"] for entry in result["evidence"]}, set(result["data"]))
        self.assertIsNone(result["confidence"])

    def test_unsupported_request_abstains_before_fetch(self):
        with patch("drishti.engine.fetch_html") as fetch:
            result = extract(url="https://example.org", instruction="bake cupcakes")
        fetch.assert_not_called()
        self.assertEqual(result["error"]["code"], "unsupported_instruction")
        self.assertEqual(result["data"], {})

    def test_no_ambiguous_field_overrides(self):
        with self.assertRaises(ValueError):
            extract(file=NOTICE, fields=["title"], instruction="get the abstract")

    def test_limits_and_empty(self):
        for text in (None, "", "x" * 1001):
            with self.subTest(text=str(text)[:8]), self.assertRaises(ValueError):
                plan(text)

    def test_shipped_model_can_be_retrained(self):
        import importlib.util
        from drishti.intent import model
        script=importlib.util.spec_from_file_location("train",(NOTICE.parents[1]/"scripts/train.py"))
        trainer=importlib.util.module_from_spec(script)
        script.loader.exec_module(trainer)
        self.assertEqual(trainer.train(),model())
