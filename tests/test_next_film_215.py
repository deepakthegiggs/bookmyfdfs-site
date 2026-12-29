"""Decision 215 (30 Dec 2026): the next film in IMAX gets its page before release, with wording ready for each stage."""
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


class NextFilm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = S.load(ROOT)
        cls.f = S.coming(cls.d)[0]
        cls.day = date.fromisoformat(cls.f["india_release"])
        cls.offers = [g.norm(r) for r in json.loads((ROOT / "data/offers.json").read_text())["offers"]]

    def page(self, days):
        t = date.fromordinal(self.day.toordinal() + days)
        return S.film_page(SimpleNamespace(base="https://bookmyfdfs.in"), self.d, self.f, self.offers, t)

    def test_wording_for_each_stage(self):
        text = {n: html.unescape(re.sub(r"<[^>]+>", "", self.page(n).answer)) for n in (-14, 0, 7, 8)}
        self.assertIn("is reported to open", text[-14])
        self.assertIn("only once booking opens", text[-14])
        for n in (0, 7, 8):
            self.assertIn("was reported to open", text[n])
        self.assertNotIn("after the first week", text[7])
        self.assertIn("after the first week", text[8])

    def test_page_says_what_is_not_known(self):
        self.assertIn("reported for IMAX", self.page(-14).desc)
        self.assertNotRegex(self.page(-14).title, r"(?i)\bevery\b|\bbook now\b")

    def test_every_open_imax_screen_is_listed_once(self):
        b = self.page(-14).body
        for r in S.imax_open(self.d["screens"]):
            self.assertEqual(b.split("</table>")[0].count(g.E(r["name"])), 1, r["name"])

    def test_page_goes_28_days_after_release_and_the_link_on_release_day(self):
        def paths(n):
            t = date.fromordinal(self.day.toordinal() + n)
            return [f["id"] for f in S.coming(self.d) if S.on_page(f, t)], S.next_line(self.d, t)
        self.assertEqual(paths(28)[0], [self.f["id"]])
        self.assertEqual(paths(29)[0], [])
        self.assertTrue(paths(-1)[1])
        self.assertEqual(paths(0)[1], "")


if __name__ == "__main__":
    unittest.main()
