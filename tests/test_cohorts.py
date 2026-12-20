import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/directory-launch/scripts"))
from cohorts import summarize


class CohortsTest(unittest.TestCase):
    def run_data(self, rows, impressions=9, clicks=2):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "rows.csv"
            src.write_text("date,path,impressions,clicks\n" + rows, encoding="utf-8")
            return summarize(src, date(2026, 1, 1), 3, impressions, clicks)

    def test_return_and_new(self):
        rows = self.run_data("2026-01-15,/a,4,1\n2026-01-01,/a,2,1\n2026-01-08,/b,3,0\n")
        last = {r[1]: r[2:] for r in rows if r[0] == date(2026, 1, 15)}
        self.assertEqual(last[1], (1, 1, 1, 4, 1))
        self.assertEqual(last[2], (1, 0, 0, 0, 0))
        self.assertEqual(last["all"], (2, 1, 1, 4, 1))

    def test_escaped_path(self):
        rows = self.run_data("2026-01-01,/a,4,1\n2026-01-08,/%61,5,1")
        self.assertEqual(rows[3][1:5], (1, 1, 1, 1))
        with self.assertRaises(ValueError):
            self.run_data("2026-01-01,/a,4,1\n2026-01-01,/%61,5,1")

    def test_partial_or_invalid(self):
        for values in ("2026-01-22,/b,9,2", "2026-01-01,/a,9,1",
                       "2026-01-01,/a,5,1\n2026-01-01,/a,4,1", "2026-01-01,//bad,9,2"):
            with self.assertRaises(ValueError):
                self.run_data(values)
