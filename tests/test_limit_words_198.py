"""Decision 198 (18 Dec 2026): a monthly cap with no stated number of uses is said in plain words, the same on the
receipt's limit row and in the checks list, and never as "no limit"."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402
import plan_pages as P  # noqa: E402

PLAIN = "The terms don't say how many bookings a month"


def offers():
    return [g.norm(r) for r in json.loads((ROOT / "data/offers.json").read_text())["offers"]]


class MonthCapWords(unittest.TestCase):
    def test_plain_words_on_both_rows(self):
        seen = 0
        for o in offers():
            if g.month_cap(o) and not o.monthly_limit:
                seen += 1
                for text in (g.limit_text(o), P._this("month", o)):
                    self.assertIn(PLAIN, text, o.id)
                    self.assertNotIn("uses a month not stated", text, o.id)
                    self.assertNotRegex(text, r"(?i)\bno limit\b", o.id)
        if not seen:
            self.skipTest("no live row has a monthly cap without a uses limit")

    def test_stated_uses_keep_the_count(self):
        for o in offers():
            if o.monthly_limit:
                self.assertNotIn(PLAIN, g.limit_text(o), o.id)


if __name__ == "__main__":
    unittest.main()
