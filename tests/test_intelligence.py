from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from drishti import extract
from drishti.intent import plan
from drishti.navigation import discover
from drishti.observations import Observations


class ExtractionRegressionTests(unittest.TestCase):
    def test_compound_and_out_of_scope(self):
        self.assertEqual(plan("the report title, overview and release time"), ["title","summary","publication_timestamp"])
        for q in ("open my email account", "please subscribe to your journal", "change a page's background"):
            with self.subTest(q=q):
                self.assertEqual(plan(q), [])

    def test_instruction_topics_are_applied_with_explicit_query_override(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)/"sample.html"
            source.write_text("<p>Freight is delayed.</p><p>Oil prices fell.</p>",encoding="utf-8")
            result = extract(file=source, instruction="Find paragraphs about oil")
            self.assertEqual(result["data"], {"passages":["Oil prices fell."]})
            specific = extract(file=source, instruction="Find paragraphs about oil", query="freight")
            self.assertEqual(specific["data"], {"passages":["Freight is delayed."]})

    def test_repeated_template_with_changed_numbers_or_negation_is_new(self):
        with TemporaryDirectory() as tmp:
            state = Observations(Path(tmp)/"state.db")
            path = Path(tmp)/"report.html"
            original = ("The committee met on Thursday to discuss the annual infrastructure report. "
                        "The board approved 80 new projects across the entire transport network. "
                        "Final details will be released by the planning department on its official website. ")
            def record(content):
                path.write_text("<p>"+content+"</p>",encoding="utf-8")
                return extract(file=path, fields=["passages"], observations=state)["duplicate_status"]
            self.assertEqual(record(original),"new")
            self.assertEqual(record(original + "Archive edition."),"near")
            self.assertEqual(record(original.replace("80","81")),"new")
            self.assertEqual(record(original.replace("approved","did not approve")),"new")

    def test_navigation_ignores_menu_match_and_follows_actual_content(self):
        base = "https://example.org/"
        pages = {base:'<title>Home</title><nav><a href="/news">Steel prices</a></nav>',
                 base+"news":"<title>Steel prices</title><p>Steel prices fell.</p>"}
        def fetch(url):
            return url,pages[url].encode(),"text/html"
        with patch("drishti.navigation.fetch_html",side_effect=fetch):
            result = discover(base, "steel prices", fields=["title"])
        self.assertEqual(result["matches"][0]["data"]["title"], "Steel prices")

    def test_rendered_fallback_keeps_static_evidence(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"app.html"
            p.write_text("<title>Original title</title>")
            with patch("drishti.browser.render", return_value="<p>Live text</p>"):
                result=extract(file=p, fields=["title","passages"], render_local=True)
            self.assertEqual(result["validation_status"],"complete")
            self.assertEqual(result["data"],{"title":"Original title","passages":["Live text"]})
            self.assertEqual({e["field"]:e["origin"] for e in result["evidence"]},
                             {"title":"static","passages":"rendered"})

    def test_article_metadata_preserves_offset_and_json_location(self):
        from drishti.html import extract_fields
        html = """<script type="application/ld+json">
        {"@graph":[{"@type":"Organization","name":"Press"},
                   {"@type":"NewsArticle","headline":"Canal opens","description":"Service resumes",
                    "datePublished":"2026-12-12T08:15:00+05:30","dateModified":"2026-12-13"}]}
        </script><script>ignore me</script>"""
        fields = ["title","summary","publication_timestamp","passages"]
        data, evidence = extract_fields(html, "", fields)
        self.assertEqual(data, {"title":"Canal opens","summary":"Service resumes",
                                "publication_timestamp":"2026-12-12T08:15:00+05:30"})
        self.assertEqual(evidence[-1]["json_pointer"], "/@graph/1/datePublished")
        self.assertIn("script:nth-of-type(1)",evidence[-1]["locator"])

    def test_ambiguous_or_incomplete_articles_keep_missing_fields(self):
        from drishti.html import extract_fields
        for block in ('{"@type":"Article","dateModified":"2026-10-22"}',
                      '{"@type":"NewsArticle","datePublished":"2026-10-22T10:45:00+00:75"}',
                      '{"@type":"Article","datePublished":"2026-10-22","datePublished":"2026-10-23"}',
                      '[{"@type":"Article","datePublished":"2026-11-01"},{"@type":"Article","datePublished":"2026-12-01"}]',
                      '{"@type":"Event","datePublished":"2026-10-22"}', 'incomplete'):
            html = f'<script type="application/ld+json">{block}</script>'
            self.assertEqual(extract_fields(html,"",["publication_timestamp"]), ({},[]))

    def test_upgrade_original_observation_database(self):
        import sqlite3
        from contextlib import closing
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE pages(url TEXT PRIMARY KEY, sha TEXT, dom TEXT, sim TEXT, seen REAL)")
                db.execute("INSERT INTO pages VALUES ('old', 'oldhash', 'oldtree', '1234', 1)")
            Observations(path)
            Observations(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT sha, sketch FROM pages").fetchone(), ("oldhash",None))
