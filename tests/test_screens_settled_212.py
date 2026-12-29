"""Decision 212 (29 Dec 2026): once both films have been out for more than a week, the screen guide leads with what lasts
(which cinemas have which screen) and says which film got the IMAX screens as what was reported before release. Until then it
said, twelve days after release, "For Dune: Part Three, Kolkata has 1 IMAX screen" under a "December 2026" label."""
import html
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402
import screens_pages as S  # noqa: E402

SITE = SimpleNamespace(base="https://bookmyfdfs.in")


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


class Settled(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "data/screens.json").read_text(encoding="utf-8"))
        for f, day in (("doomsday", "2026-12-17"), ("dune3", "2026-12-18")):
            S.film(self.d, f)["india_release"] = day   # the case under test, whatever the file says later

    def pages(self, day):
        return {p.path: p for p in S.pages(SITE, dict(self.d, coming=[]), [], day)}   # the two films' pages only (215)

    def test_starts_after_the_later_films_first_week(self):
        self.assertFalse(S.settled(self.d, date(2026, 12, 25)))
        self.assertTrue(S.settled(self.d, date(2026, 12, 26)))
        S.film(self.d, "dune3")["india_release"] = "2027-01-15"   # a new film in the data starts the count again
        self.assertFalse(S.settled(self.d, date(2027, 1, 20)))

    def test_no_page_says_what_plays_now(self):
        for day in (date(2026, 12, 30), date(2027, 1, 1), date(2027, 3, 1)):
            for path, p in self.pages(day).items():
                t = text(f"{p.hero} {p.answer} {p.desc} {p.body}")
                self.assertIsNone(re.search(r"For Dune: Part Three, |lists \d+ .{0,20}cinemas|\d+ .{0,20}cinemas showing|"
                                            r"Doomsday plays|is out:|have \w+ shows|IMAX screens? for Dune|Dune: Part Three in IMAX", t),
                                  f"{path} {day}")
                self.assertIn("eleased December 2026", text(p.hero))
                self.assertEqual(text(p.answer).count("check the show on your app"), 1, path)
                self.assertRegex(text(p.answer), "Before release, reports gave India's IMAX screens to Dune: Part Three")

    def test_the_city_answer_leads_with_the_screens(self):
        p = self.pages(date(2026, 12, 30))["/screens/kolkata/"]
        n = len(S.imax_open(S.rows_for(self.d, ["Kolkata"])))
        self.assertTrue(text(p.answer).strip().startswith(f"Kolkata has {n} IMAX screen"))
        self.assertIn('id="h-imax">IMAX in Kolkata</h2>', p.body)

    def test_the_new_wording_moves_the_page_date(self):
        a, b = self.pages(date(2026, 12, 25)), self.pages(date(2026, 12, 26))
        for path in a:
            self.assertNotEqual(a[path].answer, b[path].answer, path)
            self.assertNotEqual(a[path].content_key, b[path].content_key, path)
        self.assertEqual({p: x.title for p, x in a.items()}, {p: x.title for p, x in b.items()})   # titles stay

    def test_first_week_wording_is_unchanged(self):
        p = self.pages(date(2026, 12, 20))["/screens/mumbai/"]
        self.assertIn("For Dune: Part Three, Mumbai, Thane and Navi Mumbai have", text(p.answer))
        self.assertIn("December 2026", p.hero)
        self.assertNotIn("released", p.hero)


if __name__ == "__main__":
    unittest.main()
