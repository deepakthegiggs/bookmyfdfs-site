"""Decision 195 (growth agent, 16 Dec 2026): an offer page's meta description is short whole sentences in the order a
searcher decides by (benefit and cap, the condition, how often, which days, end date, check date) instead of
repeating the title and "<card> only". A card scope the terms don't list stays said; every word comes from the row."""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

TODAY = date(2026, 12, 16)


def offer(**kw):
    base = dict(issuer="Axis Bank", variants=["Privilege"], card_variants=["Privilege"], variants_scope="listed",
                category="card", instrument="credit", raw={}, kind="bogo", value={}, cap_text="up to ₹250",
                platform="district", is_movie=True, days=["any"], day_basis=None, show_days=[], monthly_limit=1,
                valid_to=None, valid_from=None, quota_note=None, requires_purchase=False, min_tickets=None,
                checked_at=datetime(2026, 12, 16, 8, 30, tzinfo=timezone.utc))
    base.update(kw)
    return SimpleNamespace(**base)


def desc(o):
    name = f"{g.who(o)} on {g.app_name(o)}: {g.what_full(o)}"
    return g.offer_desc(o, name, TODAY)


class OfferDesc(unittest.TestCase):
    def test_no_title_repeat_or_card_only(self):
        d = desc(offer())
        self.assertTrue(d.startswith("Axis Bank Privilege on District: 2nd ticket free, up to ₹250. Once a month, any day."), d)
        self.assertNotIn(" only.", d)
        self.assertIn("Checked against the official terms on 16 Dec 2026.", d)
        self.assertIn("No end date stated in the terms.", d)

    def test_unlisted_scope_is_said_once(self):
        o = offer(issuer="HSBC", variants=[], card_variants=[], variants_scope="unstated", days=["sat"],
                  day_basis="booking", platform="bms")
        d = desc(o)
        self.assertEqual(d.count("Select HSBC"), 1)
        self.assertIn("The terms don't list which cards.", d)
        self.assertIn("Book on a Saturday, once a month.", d)

    def test_days_and_end_date(self):
        o = offer(issuer="DBS Bank", variants=["Vantage"], days=["fri", "sat", "sun"], monthly_limit=2, min_tickets=2,
                  kind="pct", value={"pct": 50}, cap_text="up to ₹500", platform="bms", valid_to=date(2026, 12, 31))
        d = desc(o)
        self.assertIn("Buy 2+ tickets in one booking, twice a month, Fridays, Saturdays and Sundays.", d)
        self.assertIn("Valid until 31 Dec 2026.", d)
        self.assertNotIn("No end date", d)

    def test_flat_without_cap_has_no_see_terms(self):
        d = desc(offer(kind="flat", value={"flat": 500}, cap_text="", platform="bms"))
        self.assertIn(": ₹500 off. ", d)
        self.assertNotIn("see terms", d)

    def test_meta_keeps_whole_sentences(self):
        o = offer(variants=["Platinum LifeEasy", "Platinum ShopSmart", "World Max", "World Select"], issuer="RBL Bank")
        m = g.meta_desc(desc(o))
        self.assertLessEqual(len(m), g.DESC_MAX)
        self.assertTrue(m.endswith("."), m)


if __name__ == "__main__":
    unittest.main()
