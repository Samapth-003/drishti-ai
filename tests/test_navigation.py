from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from drishti.navigation import discover
from drishti.observations import Observations
from drishti.policy import ExtractionError

class NavigationTests(unittest.TestCase):
    def test_scoped_priority_reuse_and_layout_change(self):
        base = "https://example.org/"
        pages = {base:'<a href="https://elsewhere.org">rates</a><a href="/help">Help</a><a href="/rates">Rates</a>',
                 base+"rates":"<p>Interest rates rose on Thursday.</p>",base+"help":"<p>Call us</p>"}
        def fake(url):
            return url,pages[url].encode(),"text/html"
        with TemporaryDirectory() as tmp, patch("drishti.navigation.fetch_html",side_effect=fake):
            state = Observations(Path(tmp)/"state")
            a = discover(base,"interest rates",observations=state,max_pages=2)
            self.assertEqual(a["matches"][0]["path"],[base,base+"rates"])
            self.assertFalse(a["strategy_hint"])
            self.assertTrue(discover(base,"interest rates",observations=state)["strategy_hint"])
            pages[base] = "<article>"+pages[base]+"</article>"
            self.assertFalse(discover(base,"interest rates",observations=state)["strategy_hint"])
            self.assertEqual(discover(base,"interest rates",max_pages=1)["status"],"missing")

    def test_breadth_depth_and_bounded_failure(self):
        base="https://example.org/"
        def fake(url):
            if url==base: return url,b'<a href="/one">1</a><a href="/two">2</a>',"text/html"
            raise ExtractionError("robots_disallowed","Blocked")
        with patch("drishti.navigation.fetch_html",side_effect=fake):
            for order,last in (("depth","two"),("breadth","one")):
                r=discover(base,"news",order=order,max_pages=2)
                self.assertEqual(r["errors"],[{"url":base+last,"code":"robots_disallowed"}])
                self.assertEqual(r["stop"],"budget")
