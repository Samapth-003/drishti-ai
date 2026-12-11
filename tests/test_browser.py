import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from drishti import extract

class BrowserTests(unittest.TestCase):
    def test_remote_rendering_rejected(self):
        with self.assertRaises(ValueError):
            extract(url="https://example.org",render_local=True)
    def test_fallback_preserves_dom_evidence_and_hash(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"app.html"
            p.write_text("<main></main>")
            with patch("drishti.browser.render",return_value="<main><p>Fresh bulletin</p></main>"):
                r=extract(file=p,fields=["passages"],render_local=True)
                self.assertEqual(r["method"],"local_rendered_dom")
                self.assertNotEqual(r["rendered_sha256"],r["sha256"])
                self.assertEqual(r["evidence"][0]["text"],"Fresh bulletin")

    @unittest.skipUnless(os.getenv("DRISHTI_TEST_BROWSER")=="1","set DRISHTI_TEST_BROWSER=1 with Chromium installed")
    def test_real_inline_javascript(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"app.html"
            p.write_text("<p></p><script>document.querySelector('p').textContent='Fresh bulletin'</script>")
            r=extract(file=p,fields=["passages"],render_local=True)
            self.assertEqual(r["data"],{"passages":["Fresh bulletin"]},r["error"])

    def test_missing_dependency_and_timeout_are_structured(self):
        import subprocess
        from drishti.browser import render
        from drishti.policy import ExtractionError
        with patch("drishti.browser.importlib.util.find_spec",return_value=None):
            with self.assertRaises(ExtractionError) as err:
                render("<p>document</p>")
            self.assertEqual(err.exception.code,"browser_unavailable")
        with patch("drishti.browser.importlib.util.find_spec",return_value=True),patch("drishti.browser.subprocess.run",side_effect=subprocess.TimeoutExpired("render",12)):
            with self.assertRaises(ExtractionError) as err:
                render("<p>document</p>")
            self.assertEqual(err.exception.code,"render_timeout")
