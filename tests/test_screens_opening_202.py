"""Decision 202 (22 Dec 2026): an announced IMAX opening whose day has passed isn't shown as opening or open until a
report says it opened. Found live on /screens/hyderabad/, which said on 22 Dec "gets IMAX again on 18 Dec"."""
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


class AnnouncedOpening(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "data/screens.json").read_text(encoding="utf-8"))
        self.row = next(r for r in self.d["screens"] if r["cinema"] == "amb-victory" and r["format"] == "imax")
        self.row.update(status="upcoming", opens_on="2026-12-18")   # the case under test, whatever the file says later
        self.spec = next(c for c in S.CITIES if c[0] == "hyderabad")

    def pages(self, day):
        return S.city_page(SITE, self.d, self.spec, [], day), S.hub_page(SITE, self.d, [], day)

    def test_before_the_day_it_opens(self):
        city, hub = self.pages(date(2026, 12, 17))
        self.assertIn("gets IMAX again on 18 Dec", city.answer)
        self.assertIn("IMAX from 18 Dec", hub.body)

    def test_from_the_day_it_is_not_confirmed(self):
        for day in (date(2026, 12, 18), date(2026, 12, 22), date(2027, 2, 1)):
            city, hub = self.pages(day)
            for t in (city.answer, city.desc, city.body, hub.answer, hub.body):
                self.assertNotIn("gets IMAX again", t)
                self.assertNotIn("opens 18 Dec", t)
                self.assertNotIn("IMAX from 18 Dec", t)
            self.assertIn("We can't confirm an open IMAX screen in Hyderabad yet.", city.answer)
            self.assertIn("not confirmed open", city.desc)
            self.assertIn("announced for 18 Dec; not confirmed open", city.body)
            self.assertIn("IMAX not confirmed", hub.body)
            self.assertIn("we can't confirm it has opened", hub.answer)

    def test_structured_data_leaves_it_out(self):
        city, _ = self.pages(date(2026, 12, 22))
        self.assertNotIn("AMB Victory", json.dumps(city.extra_ld))
        self.assertIn("Prasads", json.dumps(city.extra_ld))

    def test_once_a_report_says_open_it_counts(self):
        self.row.update(status="open")
        city, _ = self.pages(date(2026, 12, 22))
        self.assertIn("Hyderabad has 1 IMAX screen", city.answer)
        self.assertNotIn("confirm", city.answer)


if __name__ == "__main__":
    unittest.main()
