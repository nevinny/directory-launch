import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/directory-launch/scripts/pairs.py"


class PairTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "baseline.csv"
        self.output = Path(temp.name) / "assignment.csv"

    def cli(self, rows, limit=30, success=True):
        self.source.write_text("stratum,path,impressions,clicks\n" + "\n".join(rows),
                               encoding="utf-8-sig")
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.source),
                                 str(self.output), "--seed", "pilot", "--limit", str(limit)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr)
        return result.stdout

    def test_pairs(self):
        rows = ["a,/a,10,1", "a,/b,15,1", "a,/c,30,1", "a,/d,46,1",
                "b,/e,30,0", "b,/f,0,0", "b,/g,0,0"]
        self.assertIn("pairs=2 unassigned=3", self.cli(rows))
        with self.output.open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, "pair arm path stratum impressions clicks".split())
            data = list(reader)
        self.assertEqual({r["path"] for r in data}, {"/a", "/b", "/f", "/g"})
        for i in ("1", "2"):
            pair = [r for r in data if r["pair"] == i]
            self.assertEqual({r["arm"] for r in pair}, {"treatment", "control"})
            self.assertEqual(len({r["stratum"] for r in pair}), 1)

    def test_reproducible_subset_and_no_overwrite(self):
        rows = [f"zone,/{i},{i//2+10},0" for i in range(40)]
        self.assertIn("pairs=3 unassigned=34", self.cli(rows, 3))
        original = self.output.read_bytes()
        self.cli(rows, 4, success=False)
        self.assertEqual(original, self.output.read_bytes())
        self.output.unlink()
        self.cli(list(reversed(rows)), 3)
        self.assertEqual(original, self.output.read_bytes())

    def test_invalid(self):
        for invalid in ["a,/x,0,0", "a,/%78,0,0", "a,/b,1.2,0", "a,/b,2,-1", "a,/b,0,10",
                        "a,/b,2", "a,/b,,2", ",/b,2,0", "a,/b,1,0,9",
                        "a,//other,1,0", "a,/../page,1,0", "a,/%2e%2e/x,1,0",
                        "a,/%2Fother,1,0", "a,https://host,1,0", "a,/b?q,1,0"]:
            with self.subTest(row=invalid):
                self.cli(["a,/x,0,0", "a,/y,0,0", invalid], success=False)
                self.assertFalse(self.output.exists())
        self.cli(["a,/x,0,0", "a,/y,1,0"], success=False)
        self.assertFalse(self.output.exists())
