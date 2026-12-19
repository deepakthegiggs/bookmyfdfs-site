"""Decision 199 (19 Dec 2026): the guide's "offer is over" answer quotes only limits shared by every cardholder
(a first-N or first-come count). A per-card monthly maximum is a cap that one card uses up, so it is never shown as
proof that an offer stops for everyone."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402


class SharedQuota(unittest.TestCase):
    def test_first_n_and_first_come_are_shared(self):
        for q in ("Only the first 2,000 HSBC Credit Cardholders booking on a Saturday can avail the offer",
                  "The offer will be applicable for first 1,000 transactions per month",
                  "The number of free tickets available daily are limited and customers can avail this offer on a "
                  "First Come First Serve basis"):
            self.assertTrue(g.shared_quota(q), q)

    def test_per_card_caps_and_counts_are_not(self):
        for q in ("Maximum discount per card per month is capped at INR 500",
                  "Maximum discount per card in a calendar month is INR1000",
                  "Platinum Choice 10% discount, up to Rs. 100 All days 15 times/year",
                  "One complimentary movie ticket upto ₹500 on BookMyShow every 6 months in a financial year"):
            self.assertFalse(g.shared_quota(q), q)


def quota_section(rows):
    offers = [g.norm(r) for r in rows]
    secs = {i: a for i, _, a in g.guide_sections(SimpleNamespace(days=[]), offers)}
    return secs


class GuideQuotes(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT / "data/offers.json").read_text())["offers"]

    def test_every_quota_quote_is_a_shared_limit(self):
        secs = quota_section(self.rows)
        for key in ("quota", "fail"):
            html = secs.get(key, "")
            self.assertNotIn("Maximum discount per card", html, key)

    def test_per_card_cap_alone_gives_no_quota_section(self):
        # Bandhan Elite Debit's only "quota" quote is a per-card monthly maximum
        rows = [r for r in self.rows if r["id"] == "bandhan-elite-debit-bms-bogo"]
        if not rows:
            self.skipTest("row not in today's data")
        self.assertNotIn("quota", quota_section(rows))

    def test_a_first_come_quota_still_gets_its_section(self):
        rows = [r for r in self.rows if r["id"] == "indusind-crest-bms-bogo"]
        if not rows:
            self.skipTest("row not in today's data")
        self.assertIn("First Come First Serve", quota_section(rows).get("quota", ""))


if __name__ == "__main__":
    unittest.main()
