"""Decision 182 (growth agent, 5 Dec 2026): an offer page's title keeps the app, and the benefit where it fits, before
falling back to the bare card name (that fallback went back to "<card> offer" in decision 208); a long multi-card name shortens to "+ N more" instead of being cut mid-word; a flat
rupee amount with no stated cap drops "cap: see terms"."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402


def offer(issuer, variants, kind="bogo", value=None, cap_text="up to ₹250", platform="bms", instrument="credit"):
    return SimpleNamespace(issuer=issuer, card_variants=variants, variants=variants, variants_scope="listed",
                           category="card", instrument=instrument, raw={}, kind=kind, value=value or {},
                           cap_text=cap_text, platform=platform, is_movie=True)


def title(o, tail=""):
    return g.fit_title(g.offer_title_cands(o, tail))


class OfferTitle(unittest.TestCase):
    def test_long_card_name_falls_back_to_the_card(self):
        t = title(offer("HDFC Bank", ["Diners Club Privilege"]))
        self.assertEqual(t, "HDFC Bank Diners Club Privilege offer · FDFS")

    def test_short_name_keeps_benefit_and_cap(self):
        t = title(offer("ICICI", ["Sapphiro"], cap_text="up to ₹500"))
        self.assertEqual(t, "ICICI Sapphiro on BookMyShow: 2nd ticket free, up to ₹500 · FDFS")

    def test_multi_card_name_is_shortened_not_cut_mid_word(self):
        o = offer("RBL Bank", ["Platinum LifeEasy", "Platinum ShopSmart", "World Max", "World Select", "Platinum Maxima Plus"])
        t = title(o)
        self.assertEqual(t, "RBL Bank Platinum LifeEasy + 4 more BookMyShow offer · FDFS")
        for c in o.variants:  # whole card names only
            self.assertNotIn(c[:-1] + " ·", t)

    def test_flat_amount_without_cap_drops_see_terms(self):
        t = title(offer("RBL Bank", ["Insignia"], kind="flat", value={"flat": 500}, cap_text=""))
        self.assertEqual(t, "RBL Bank Insignia on BookMyShow: ₹500 off · FDFS")
        self.assertNotIn("see terms", t)

    def test_two_card_name_falls_back_to_the_cards(self):
        t = title(offer("IDFC FIRST", ["Wealth", "Diamond Reserve"], platform="district"))
        self.assertEqual(t, "IDFC FIRST Wealth / Diamond Reserve offer · FDFS")

    def test_every_title_fits_and_ended_tail_kept(self):
        o = offer("HDFC Bank", ["Diners Club Privilege"])
        t = title(o, " (ended)")
        self.assertTrue(t.endswith("(ended) · FDFS"), t)
        self.assertLessEqual(len(t), 65)


if __name__ == "__main__":
    unittest.main()
