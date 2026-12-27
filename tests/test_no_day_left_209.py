"""Decision 209: an offer whose named days don't come round again before it ends says so everywhere it's answered. From
Mon 28 Dec 2026 DBS Vantage (Friday to Sunday, ends Thu 31 Dec) had no usable day left, while its page said "Yes"."""
import copy
import html
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_generator import FIX, Base  # noqa: E402

SAT = "hsbc-select-bms-saturday-bogo"


def text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", "", t))))


def desc(t):
    return html.unescape(re.search(r'<meta name="description" content="([^"]*)"', t).group(1))


def offer(**kw):
    o = copy.deepcopy(next(x for x in FIX["offers"] if x["id"] == SAT))
    o.update(kw)
    return g.norm(o)


class Rule(unittest.TestCase):
    MON, SUN = date(2026, 12, 28), date(2026, 12, 27)

    def test_only_when_every_named_day_is_past(self):
        wk = offer(days=["fri", "sat", "sun"], valid_to="2026-12-31")
        self.assertFalse(g.no_day_left(wk, self.SUN), "Sunday itself still counts")
        self.assertTrue(g.no_day_left(wk, self.MON))
        self.assertFalse(g.no_day_left(offer(days=["wed", "sat"], valid_to="2026-12-31"), self.MON), "Wed 30 Dec is left")
        self.assertFalse(g.no_day_left(offer(days=["fri", "sat", "sun"], valid_to=None), self.MON))
        self.assertFalse(g.no_day_left(offer(days=["any"], valid_to="2026-12-31"), self.MON))
        self.assertFalse(g.no_day_left(offer(days=[], valid_to="2026-12-31"), self.MON), "no days named: nothing to say")

    def test_the_wording(self):
        for basis, limit in (("booking", "Friday, Saturday or Sunday only"), ("show", "Shows on Friday, Saturday or Sunday only")):
            wk = offer(days=["fri", "sat", "sun"], day_basis=basis, valid_to="2026-12-31", min_tickets=2)
            self.assertTrue(g.key_condition(wk, self.SUN).startswith(limit + ";"), g.key_condition(wk, self.SUN))
            self.assertTrue(g.key_condition(wk, self.MON).startswith(limit + " (none left before it ends);"))
            self.assertNotIn("none left", g.day_rule(wk, self.SUN)[1] + g.gate_short(wk, self.SUN) + g.days_plain(wk, self.SUN))
            self.assertEqual(g.day_rule(wk, self.MON)[1], "Fri & Sat & Sun only · none left before it ends")
            self.assertIn("Friday, Saturday or Sunday" + (" shows" if basis == "show" else "") + ", none left before it ends, for 2+ tickets",
                          g.gate_short(wk, self.MON))
        self.assertEqual(g.gate_short(offer(), self.SUN), "when you book on a Saturday, none left before it ends")
        self.assertEqual(g.gate_short(offer(), date(2026, 12, 26)), "when you book on a Saturday")

    def test_search_example_names_a_day_that_is_left(self):
        wk, sat = offer(days=["fri", "sat", "sun"], valid_to="2026-12-31"), offer(id="x", days=["any"], valid_to="2026-12-31")
        free = offer(id="y", days=["any"], valid_to=None)
        self.assertEqual(g.search_example([wk], self.SUN), "hsbc sun bms")
        self.assertEqual(g.search_example([wk, sat, free], self.MON), "hsbc sat bms")
        self.assertEqual(g.search_example([wk, sat], self.MON), "sat bms")


class Pages(Base):
    """Built Wed 25 Nov 2026 with HSBC's Saturday offer ending Fri 27 Nov, and alone at its bank."""
    def made(self, end, name):
        p = copy.deepcopy(FIX)
        p["offers"] = [o for o in p["offers"] if o["issuer"] != "HSBC" or o["id"] == SAT]
        next(o for o in p["offers"] if o["id"] == SAT)["valid_to"] = end
        return self.build(p, name=name)[0]

    def test_bank_offer_and_feeds_say_it(self):
        a, b = self.made("2026-11-30", "nd209a"), self.made("2026-11-27", "nd209b")
        said = "none left before it ends"
        for p in ("bank/hsbc/index.html", f"offer/{SAT}/index.html"):
            x, y = (f / p for f in (a, b))
            self.assertNotIn(said, text(x.read_text()), p)
            self.assertIn(said, text(y.read_text()), p)
            self.assertLessEqual(len(desc(y.read_text())), 160)
        x, y = (text((f / "bank/hsbc/index.html").read_text()) for f in (a, b))
        self.assertIn("Yes. On 25 Nov 2026", x)
        self.assertIn("Yes, but no day is left to use it. On 25 Nov 2026", y)
        self.assertTrue(desc((b / "bank/hsbc/index.html").read_text()).startswith("Yes, but no day is left to use it: 1 HSBC"))
        self.assertIn("No day is left to use it before it ends on 27 Nov.", desc((b / f"offer/{SAT}/index.html").read_text()))
        self.assertIn("Yes, but no day is left to use it: 1 HSBC", (b / "llms.txt").read_text())
        self.assertIn(said, (b / "llms-full.txt").read_text())

    def test_home_search_example_still_finds_something(self):
        out = self.made("2026-11-27", "nd209c")
        eg = re.search(r'data-eg="([^"]*)"', (out / "index.html").read_text()).group(1)
        self.assertNotEqual(eg, "hsbc sat bms")
        self.assertTrue(eg)


if __name__ == "__main__":
    unittest.main()
