"""Decision 184 (growth agent, 7 Dec 2026): the app hub's meta description is short whole sentences (count and check
date, the top cap with its bank, then the banks or their count), so the 160-character snippet no longer stops after a
brand gloss. Every name and cap comes from the rows."""
import copy
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_pages_r1 import BASE, Plan, page  # noqa: E402
from test_review_s1 import visible  # noqa: E402


class FakeSite:
    def bank_name(self, issuer):
        return {"IDFC FIRST": "IDFC FIRST Bank", "Axis": "Axis Bank", "AU": "AU Bank", "ICICI": "ICICI Bank"}.get(issuer, issuer)


def offer(issuer, cap=250, kind="bogo"):
    return SimpleNamespace(issuer=issuer, variants=["Wealth"], variants_scope="listed", category="card",
                           instrument="credit", raw={}, quota_note=None, kind=kind, value={"free_cap": cap},
                           cap_text=f"up to ₹{cap}", platform="district", is_movie=True, is_bank=True)


class AppDesc(unittest.TestCase):
    def test_short_sentences_name_top_cap_and_banks(self):
        rows = [offer("IDFC FIRST", 500), offer("Axis", 300), offer("AU", 200)]
        d = g.app_desc(FakeSite(), "District", "7 Dec 2026", rows)
        self.assertEqual(d, "3 District movie ticket offers, terms checked 7 Dec 2026. 2nd ticket free on 3, with no card "
                            "spend first. From IDFC FIRST Bank, Axis Bank and AU Bank.")
        self.assertLessEqual(len(d), g.DESC_MAX)
        self.assertNotIn("Film · Deals", d)

    def test_tied_top_caps_name_every_bank_once(self):
        """Where no offer gives the 2nd ticket free, the snippet still names the top cap."""
        rows = [offer(b, c, "flat") for b, c in (("HSBC", 750), ("ICICI", 750), ("ICICI", 750), ("Axis", 250))]
        for i, o in enumerate(rows):
            o.id, o.value = str(i), {"flat": o.value["free_cap"]}
        d = g.app_desc(FakeSite(), "BookMyShow", "7 Dec 2026", rows)
        self.assertIn("Top cap: ₹750 off up to ₹750 (HSBC and ICICI Bank).", d)

    def test_many_banks_fall_back_to_a_count_and_stay_whole(self):
        rows = [offer(f"Bank{i} Long Name", 500 - i) for i in range(10)]
        d = g.app_desc(FakeSite(), "BookMyShow", "7 Dec 2026", rows)
        self.assertTrue(d.endswith("10 banks, compared by what you need."), d)
        self.assertLessEqual(len(d), g.DESC_MAX)
        self.assertEqual(g.meta_desc(d), d)

    def test_offers_that_need_card_spend_are_not_counted_as_easy(self):
        rows = [offer("Axis"), offer("AU")]
        rows[0].quota_note = "you need to spend INR 25,000 in the previous 3 months"
        self.assertIn("2nd ticket free on 2, 1 with no card spend first.", g.app_desc(FakeSite(), "District", "7 Dec 2026", rows))

    def test_no_offers(self):
        self.assertEqual(g.app_desc(FakeSite(), "District", "7 Dec 2026", []),
                         "No District movie ticket offer passes our checks on 7 Dec 2026.")


class HubAnswer(Plan):
    def bms(self, payload):
        return [o for o in payload["offers"] if o["platform"] == "bms" and o["category"] != "events"]

    def test_long_hub_answer_names_top_three_then_points_below(self):
        fx = copy.deepcopy(BASE)
        base = self.bms(fx)[0]
        for i in range(6):
            o = copy.deepcopy(base)
            o["id"] = f"{base['id']}-x{i}"
            fx["offers"].append(o)
        n = len(self.bms(fx))
        out, _ = self.make(fx, name="hub184")
        t = page(out, "/bookmyshow-offers/")
        ans = visible(re.search(r'<p class="s-a">.*?</p>', t, re.S).group(0))
        self.assertIn(f"{n} card offers on BookMyShow, checked against the banks' terms", ans)   # decision 213 wording
        self.assertIn(f"and {n - 3} more, listed below", ans)
        self.assertEqual(len(re.findall(r"<tr data-checked", t)), n)   # the table still lists every offer

    def test_short_hub_answer_names_every_offer(self):
        out, _ = self.make(name="hub184s")
        ans = visible(re.search(r'<p class="s-a">.*?</p>', page(out, "/district-offers/"), re.S).group(0))
        self.assertNotIn("more, listed below", ans)


if __name__ == "__main__":
    unittest.main()
