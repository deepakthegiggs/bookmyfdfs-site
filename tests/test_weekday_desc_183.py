"""Decision 183: weekday pages' meta description is short whole sentences: the count, then the offers whose terms name
the day (by bank, with the benefit when it fits), then how many work every day. Never "<day> only", since a Fri-Sat-Sun
offer is named for Friday without being exclusive to it, and never cut mid-word."""
import copy
import html
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_generator import FIX, Base  # noqa: E402


def desc(out, path):
    t = (out / path.strip("/") / "index.html").read_text()
    return html.unescape(re.search(r'<meta name="description" content="([^"]*)"', t).group(1))


class WeekdayDesc(Base):
    def test_saturday_snippet_names_the_day_offer_and_fits(self):
        out, r, _ = self.build()
        d = desc(out, "/offers-on/saturday/")
        self.assertLessEqual(len(d), g.DESC_MAX)
        self.assertFalse(d.endswith("…"), d)
        self.assertTrue(re.match(r"\d+ movie ticket offers? work on a Saturday, checked ", d), d)
        self.assertIn("Named for Saturdays in the terms: HSBC", d)
        self.assertIn("(book on a Saturday)", d)
        self.assertNotIn("Saturday only", d)

    def test_many_named_offers_fall_back_to_bank_names(self):
        p = copy.deepcopy(FIX)
        for o in p["offers"]:
            if o.get("days") in (None, [], ["any"]) and o.get("category") != "events":
                o["days"], o["day_basis"] = ["sat"], "booking"
        out, r, _ = self.build(p, name="manysat")
        d = desc(out, "/offers-on/saturday/")
        self.assertLessEqual(len(d), g.DESC_MAX)
        self.assertFalse(d.endswith("…"), d)
        self.assertRegex(d, r"\d+ name Saturday in their terms: ")
        self.assertNotIn("Saturday only", d)


if __name__ == "__main__":
    unittest.main()
