"""Decision 194 (growth agent, 15 Dec 2026): the calendar's summary names the same 7 days as the list below it.

The browser starts the 7 days on the visitor's today (decision 162). A page built from the 14 Dec check, opened on
15 Dec, listed 15 to 21 Dec under a summary that said "14 Dec to 20 Dec" (and "no offer ends in these 7 days" for the
old window). The server now writes the summary for each later start day into an inert <template>; plan.js swaps the
matching one in. Crawlers and no-JS visitors still read the summary for the checked week, which the static list shows."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
from test_redesign_r1 import R1  # noqa: E402
import fdfs_site as g  # noqa: E402
from datetime import date  # noqa: E402


class CalendarSummaryFollowsTheList(R1):
    def page(self):
        return (self.site() / "calendar/index.html").read_text()

    def test_one_template_per_later_start_day(self):
        t = self.page()
        cells = re.findall(r'<li class="cl-d[^"]*" data-date="([\d-]+)"', t)
        alts = re.findall(r'<template data-cl-ans="([\d-]+)" data-rng="([^"]+)">(.*?)</template>', t, re.S)
        self.assertEqual(len(cells), 14)
        self.assertEqual([a[0] for a in alts], cells[1:8])
        for start, rng, body in alts:
            d = date.fromisoformat(start)
            self.assertTrue(rng.startswith(g.fmt_dm(d) + " to "), rng)
            self.assertTrue(body.startswith(f"<strong>{rng}:</strong> "), body[:60])
            self.assertNotIn("<template", body)

    def test_static_summary_is_the_checked_week(self):
        t = self.page()
        cells = re.findall(r'<li class="cl-d[^"]*" data-date="([\d-]+)"', t)
        first, last = date.fromisoformat(cells[0]), date.fromisoformat(cells[6])
        rng = f"{g.fmt_dm(first)} to {g.fmt_dm(last)}"
        self.assertIn(f'<p class="s-a"><strong>{rng}:</strong>', t)
        self.assertIn(f'aria-label="Offers by day, {rng}"', t)

    def test_script_swaps_the_matching_summary(self):
        js = (ROOT / "gen/plan.js").read_text()
        self.assertIn("template[data-cl-ans=", js)
        self.assertIn("'Offers by day, ' + alt.getAttribute('data-rng')", js)


if __name__ == "__main__":
    unittest.main()
