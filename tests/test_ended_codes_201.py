"""Decision 201 (21 Dec 2026): an app hub lists the codes we saw for that app that have ended, with the end date its
source gave and where we saw it. Search showed the District hub ranking for an ended code that the page never named.
These are Spotted leads: never counted, never called checked, no copy button."""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

TODAY = date(2026, 12, 21)


def spot(id_, code, platform="district", valid_to=date(2026, 11, 30)):
    return g.Spot(id=id_, issuer="District", kind="code", platform=platform, headline=f"₹100 off ({code})", quote="q",
                  source_url="https://www.example.com/coupons/", source_name="Example", source_kind="aggregator",
                  spotted_at=datetime(2026, 11, 25, tzinfo=timezone.utc), valid_to=valid_to, code=code)


class EndedCodes(unittest.TestCase):
    def test_only_this_app_ended_codes_once_each(self):
        arch = [spot("a", "DMOVIES100"), spot("b", "dmovies100"), spot("c", "BMS50", platform="bookmyshow"),
                spot("d", None), spot("e", "LATER", valid_to=None)]
        got = [x.code for x in g.ended_codes(arch, "district", TODAY)]
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0].upper(), "DMOVIES100")
        self.assertEqual([x.code for x in g.ended_codes(arch, "bms", TODAY)], ["BMS50"])

    def test_code_not_yet_ended_is_not_listed(self):
        self.assertEqual(g.ended_codes([spot("a", "LIVE", valid_to=TODAY)], "district", TODAY), [])

    def test_section_says_ended_and_unchecked(self):
        html = g.ended_codes_section("District", [spot("a", "DMOVIES100")])
        self.assertIn("<code>DMOVIES100</code>", html)
        self.assertIn("ended 30 Nov", html)
        self.assertIn("not checked against the terms", html)
        self.assertNotIn("verified", html.lower())
        self.assertNotIn("data-copy", html)
        self.assertEqual(g.ended_codes_section("District", []), "")


if __name__ == "__main__":
    unittest.main()
