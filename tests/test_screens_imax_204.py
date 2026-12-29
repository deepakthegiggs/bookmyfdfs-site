"""Decision 204 (24 Dec 2026): the reports that Avengers: Doomsday has no IMAX in India are from before release, and films
change screens after the first week. So the screen guide says what was reported then and to check the show; it never states
today's IMAX schedule as a fact."""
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
NOW_CLAIM = re.compile(r"(isn't|is not) in IMAX in India|Dune: Part Three (is|has the IMAX screens)\b(?! IMAX)|in release week")


class ImaxAsReported(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "data/screens.json").read_text(encoding="utf-8"))
        self.pages = S.pages(SITE, self.d, [], date(2026, 12, 25))

    def text(self, p):
        return html.unescape(re.sub(r"<[^>]+>", "", f"{p.answer} {p.desc} {p.body}"))

    def test_no_page_states_todays_imax_schedule(self):
        for p in self.pages:
            self.assertIsNone(NOW_CLAIM.search(self.text(p)), p.path)
        self.assertIsNone(NOW_CLAIM.search(S.llms_lines(SITE.base, self.d)))

    def test_every_answer_dates_the_reports_and_says_to_check(self):
        ahead = {S.path(f["id"]) for f in S.coming(self.d)}   # a film still to open has its own wording (decision 215)
        for p in [x for x in self.pages if x.path not in ahead]:
            a = html.unescape(re.sub(r"<[^>]+>", "", p.answer))
            self.assertRegex(a, r"before release|Before release", p.path)
            self.assertNotIn("no IMAX was reported", a, p.path)   # one early report did list IMAX (films[0].conflict)
            self.assertEqual(a.count("check the show on your app"), 1, p.path)

    def test_hub_names_the_reports(self):
        hub = self.pages[0]
        self.assertIn("Before release, reports said Avengers: Doomsday was not in IMAX in India", hub.body)
        for k in S.film(self.d, "doomsday")["src"]["no_imax"]:
            self.assertIn(g.E(self.d["sources"][k]["url"]), hub.body)
        self.assertIn("not Avengers: Doomsday.", g.meta_desc(hub.desc))
        self.assertIn("with sources.", g.meta_desc(hub.desc))


if __name__ == "__main__":
    unittest.main()
