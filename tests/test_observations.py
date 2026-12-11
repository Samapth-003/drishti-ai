from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from drishti import extract
from drishti.observations import Observations

class ObservationTests(unittest.TestCase):
    def test_new_duplicate_and_change(self):
        with TemporaryDirectory() as tmp:
            journal = Observations(Path(tmp)/"state.db")
            page = Path(tmp)/"notice.html"
            page.write_text("<h1>Port reopening</h1><p>The north gate opens at noon.</p>")
            first = extract(file=page, fields=["title"], observations=journal)
            self.assertEqual(first["duplicate_status"],"new")
            copied = extract(file=page, fields=["title"], observations=journal)
            self.assertEqual(copied["duplicate_status"],"exact")
            page.write_text("<article><h1>Port closed</h1></article>")
            changed = extract(file=page, fields=["title"], observations=journal)
            self.assertTrue(changed["change"]["body_changed"])
            self.assertTrue(changed["change"]["structure_changed"])
            self.assertIsNone(first["change"]["body_changed"])
