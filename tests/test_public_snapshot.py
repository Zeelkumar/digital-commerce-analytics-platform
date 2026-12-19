"""Offline regression tests for the published 92-day snapshot. No Google account needed."""
import json
import re
import unittest
from pathlib import Path


class PublicSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        page = (cls.root / "docs/index.html").read_text(encoding="utf-8")
        cls.data = json.loads(re.search(
            r'<script id="dataset" type="application/json">(.*?)</script>', page, re.S
        )[1])

    def test_links(self):
        for name in ("README.md", "VALIDATION.md", "MEASURES.md"):
            for link in re.findall(r'\]\(([^)]+)\)', (self.root / name).read_text()):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((self.root / link).is_file(), link)

    def test_sales(self):
        s, o = self.data["sessions"], self.data["orders"]
        self.assertEqual([sum(r[i] for r in o) for i in (4, 5)], [4436, 306678])
        self.assertEqual([sum(r[i] for r in s) for i in range(4,10)],
                         [360129, 4848, 77020, 14380, 5187, 2778])
        self.assertTrue(all(r[4] >= r[6] >= r[7] >= r[8] >= r[9] and
                            r[4] >= r[5] >= r[9] for r in s))
        self.assertEqual(len({r[0] for r in s}), 92)
        self.assertEqual(len({r[0] for r in o}), 81)

    def test_december(self):
        rows = [r for r in self.data["sessions"] if r[0] // 100 == 202012]
        self.assertEqual([sum(r[i] for r in rows) for i in (4, 5)], [133351, 2115])
        orders = [r for r in self.data["orders"] if r[0] // 100 == 202012]
        self.assertEqual([sum(r[i] for r in orders) for i in (4, 5)], [2299, 157859])

    def test_items(self):
        a, i = self.data["activity"], self.data["items"]
        self.assertEqual([sum(r[k] for r in i) for k in (2, 3)], [19411, 306599])
        self.assertEqual([sum(r[k] for r in a) for k in (2, 3)], [2748246, 667426])
        self.assertTrue(all(str(r[1]) in self.data["products"] for t in (a,i) for r in t))
        # This is a documented limitation of this snapshot, not a required property of future data.
        self.assertEqual(len({r[1] for r in a if r[2]} & {r[1] for r in i}), 0)

    def test_customers(self):
        rows = self.data["customers"]
        self.assertEqual([sum(r[k] for r in rows) for k in (1,2,3)], [270154,306678,4436])
        self.assertEqual(next(r[1:] for r in rows if r[0] == "Repeat purchaser"),
                         [436,75759,1180])
        for cohort, month, offset, active, size, rate in self.data["cohorts"]:
            self.assertEqual(round(100 * active / size, 2), rate)
            if offset == 0:
                self.assertEqual(active, size)
