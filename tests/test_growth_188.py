"""Decision 188 (growth agent, built 9 Dec 2026): the /calendar/ snippet is short whole sentences with the week's facts (range
and check date, how many offers depend on the day and their banks, how many work every day), as the weekday pages
(183) and app hubs (184) have."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402
import plan_pages as P  # noqa: E402

STAMP = datetime(2026, 12, 8, 20, 41, tzinfo=timezone.utc)   # 9 Dec 2026, 02:11 IST


class FakeSite:
    def bank_name(self, issuer):
        return {"DBS": "DBS Bank", "HDFC": "HDFC Bank", "RBL": "RBL Bank"}.get(issuer, issuer)


def offer(issuer):
    return SimpleNamespace(issuer=issuer, is_bank=True)


class CalendarDesc(unittest.TestCase):
    def test_short_sentences_with_banks_once(self):
        tied = [offer("DBS"), offer("HSBC"), offer("HDFC"), offer("RBL"), offer("RBL")]
        d = P.calendar_desc(FakeSite(), "9 Dec to 15 Dec", STAMP, tied, [offer("RBL")] * 12)
        self.assertEqual(d, "Movie ticket offers for 9 Dec to 15 Dec, checked 9 Dec 2026. 5 depend on the day: DBS Bank, "
                            "HSBC, HDFC Bank and RBL Bank. 12 work every day.")
        self.assertLessEqual(len(d), g.DESC_MAX)

    def test_no_tied_offer_says_so_and_fits(self):
        d = P.calendar_desc(FakeSite(), "9 Dec to 15 Dec", STAMP, [], [])
        self.assertEqual(d, "Movie ticket offers for 9 Dec to 15 Dec, checked 9 Dec 2026. No offer is tied to a day this "
                            "week. Booking day vs show day, day by day.")
        self.assertLessEqual(len(d), g.DESC_MAX)

    def test_long_bank_list_never_cut_mid_sentence(self):
        tied = [offer(f"Bank number {i}") for i in range(12)]
        d = P.calendar_desc(FakeSite(), "9 Dec to 15 Dec", STAMP, tied, [offer("RBL")] * 3)
        self.assertLessEqual(len(d), g.DESC_MAX)
        self.assertTrue(d.endswith("."))
        self.assertNotIn("3 work every day", d)   # stops at the first sentence that doesn't fit, never skips one

if __name__ == "__main__":
    unittest.main()
