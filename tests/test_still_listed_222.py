"""Decision 222: a bank page with no checked offer left still says which of the bank's cards have one on the bank's own
pages; a spotted offer whose last day has passed says so; lists don't start with a card only a bank's wealth customers hold."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))

import cards_pages as cp  # noqa: E402
import fdfs_site as g  # noqa: E402
from test_gone_pages_203 import FIX, HSBC, on  # noqa: E402
from test_pages_p2 import Base, read, vis  # noqa: E402


class FakeSite:
    gone_offers: list = []
    gone_paths: set = set()


BANK = {"id": "b", "name": "B Bank", "short": "B", "issuers": ["B"], "cards": []}


class SpottedEnds(unittest.TestCase):
    def state(self, card, day):
        return cp.answer(FakeSite(), BANK, {"n": "Gold", "s": "credit", "u": "https://b.example/gold", **card}, [], day)

    def test_a_passed_last_day_reads_as_ended_not_unchecked(self):
        c = {"seen": ["District"], "seen_to": "2026-12-31"}
        self.assertEqual(self.state(c, date(2026, 12, 31))["state"], "spotted")
        a = self.state(c, date(2027, 1, 1))
        self.assertEqual(a["state"], "ended")
        self.assertIn("Ended 31 Dec 2026", a["text"])
        self.assertIn("District", a["text"])

    def test_no_last_day_stays_spotted(self):
        self.assertEqual(self.state({"seen": ["BookMyShow"]}, date(2027, 1, 1))["state"], "spotted")


class GoneBankPage(Base):
    def test_names_the_cards_the_bank_still_describes(self):
        now = on("2027-01-02", HSBC)
        out, *_ = self.build(now, name="still222", history={"2026-11-25": FIX, "2027-01-02": now})
        v = vis(read(out, "/bank/hsbc/"))
        site = type("S", (), {"cards_list": cp.load(ROOT), "gone_offers": [], "gone_paths": set(), "offers": []})()
        rows = cp.still_listed(site, "HSBC", date(2027, 1, 2))
        if rows and "Find your HSBC card" in v:   # the build read the card lists
            self.assertIn("HSBC's own pages still describe a movie offer for", v)
            self.assertIn("We haven't confirmed those terms yet", v)
        self.assertNotIn("<strong>Yes", read(out, "/bank/hsbc/"))
        for page in Path(out).rglob("index.html"):   # every card search box comes with its styles (2 Jan: HSBC's and DBS's didn't)
            t = page.read_text(encoding="utf-8")
            if 'class="fc"' in t:
                self.assertIn(".fc input{", t, page)

    def test_text_names_no_more_than_four(self):
        rows = [({"n": f"C{i}"}, ["BookMyShow"]) for i in range(6)]
        t = cp.still_listed_text("B", rows)
        self.assertIn("C3 (BookMyShow) and 2 more", t)
        self.assertEqual(cp.still_listed_text("B", []), "")


class Holders(unittest.TestCase):
    def test_every_line_has_the_banks_words_its_page_and_a_date(self):
        for oid, h in g.HOLDERS.items():
            self.assertTrue(h["who"] and h["proof"], oid)
            date.fromisoformat(h["read"])
            for quote, url in h["proof"]:
                self.assertTrue(quote and url.startswith("https://"), oid)
                self.assertFalse(any(x in url for x in cp.BLOCKED_HOSTS), oid)

    def test_the_offers_own_record_wins(self):
        o = type("O", (), {"id": "rbl-insignia-500off-bms", "raw": {"plain": {"often": "x"}}})()
        self.assertEqual(g.plain(o), {"often": "x"})
        o.raw = {}
        self.assertIn("Insignia", g.plain(o)["who"])


class Lists(unittest.TestCase):
    def test_or(self):
        self.assertEqual(g.join_or(["A"]), "A")
        self.assertEqual(g.join_or(["A", "B"]), "A or B")
        self.assertEqual(g.join_or(["A", "B", "C"]), "A, B or C")


if __name__ == "__main__":
    unittest.main()
