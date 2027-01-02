"""Decision 224 (2 Jan 2027): an IMAX opening that missed its first day and has a newer reported one. /screens/hyderabad/ still
named 18 December when two reports of 28 December gave 8 January. City pages also link the next film's IMAX page."""
import html
import json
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


class MovedOpening(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "data/screens.json").read_text(encoding="utf-8"))
        row = next(r for r in self.d["screens"] if r["cinema"] == "amb-victory" and r["format"] == "imax")
        row.update(status="upcoming", opens_on="2027-01-08", missed="2026-12-18", read_at="2027-01-02T17:50:00+05:30")
        self.d["coming"] = [{"id": "f", "title": "Next Film", "india_release": "2027-01-21", "read_on": "2026-12-30",
                             "languages": ["Hindi", "Tamil"], "imax_in_india": True,
                             "src": {"release": ["s76"], "imax": ["s76"], "languages": ["s77"]}}]

    def pages(self, day):
        return {p.path: p for p in S.pages(SITE, self.d, [], day)}

    def test_before_the_new_day(self):
        ps = self.pages(date(2027, 1, 3))
        hyd, hub, film = ps["/screens/hyderabad/"], ps["/screens/"], ps["/screens/f/"]
        self.assertIn("reported to open on 8 Jan", hyd.answer)
        self.assertIn("first announced for 18 Dec and delayed", hyd.answer)
        self.assertNotRegex(hyd.answer.split("</strong>")[1], "AMB Victory[^.]*Dune")
        self.assertIn("IMAX from 8 Jan", hub.body)
        self.assertIn("is reported to open with one on 8 Jan", hub.answer)
        self.assertIn("is reported to open with an IMAX screen on 8 Jan", film.body)
        self.assertIn("AMB Victory", hyd.title)
        self.assertNotIn("AMB Victory", json.dumps(hyd.extra_ld))   # not open yet: no cinema entry for it

    def test_from_the_new_day_nothing_says_open(self):
        for day in (date(2027, 1, 8), date(2027, 1, 15)):
            ps = self.pages(day)
            hyd = ps["/screens/hyderabad/"]
            self.assertIn("We can't confirm an open IMAX screen in Hyderabad yet", hyd.answer)
            self.assertIn("on 8 Jan. Our reports", hyd.answer)   # no film named: none was announced with the new day
            self.assertIn("We can't confirm it has opened", ps["/screens/f/"].body)
            self.assertIn("we can't confirm it has opened", ps["/screens/"].answer)

    def test_the_page_says_when_the_new_reports_were_read(self):
        ps = self.pages(date(2027, 1, 3))
        hyd, kol = ps["/screens/hyderabad/"], ps["/screens/kolkata/"]
        self.assertIn("and AMB Victory Cinemas' on 2 Jan 2027", html.unescape(hyd.body))
        self.assertNotIn("2 Jan 2027", kol.body)

    def test_every_city_links_the_next_film_until_it_opens(self):
        link = 'href="/screens/f/"'
        for path, p in self.pages(date(2027, 1, 3)).items():
            if path != "/screens/f/":
                self.assertEqual(p.body.count(link), 1, path)
        self.assertNotIn(link, self.pages(date(2027, 1, 21))["/screens/kolkata/"].body)


if __name__ == "__main__":
    unittest.main()
