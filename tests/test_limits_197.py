"""Decision 197 (17 Dec 2026): a limit row never repeats the spend rule, a monthly cap is said as the most the offer
gives in a month; a vague spend rule keeps the terms' own words beside it."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402
import plan_pages as P  # noqa: E402


def offers():
    return {r["id"]: g.norm(r) for r in json.loads((ROOT / "data/offers.json").read_text())["offers"]}


class SpendWindow(unittest.TestCase):
    def test_years_still_not_money(self):
        self.assertEqual(g.spend_gate("Valid from 2026 on spends"), "Needs a minimum card spend first (see terms)")

    def test_vague_window_keeps_the_terms_words(self):
        # "first" says no window, so the terms' own words stay in the limit row (capitalised)
        n = "on eligible spends of ₹25,000 or more in the preceding spends quarter"
        self.assertEqual(g.spend_gate(n), "Needs ₹25,000 card spend first")
        self.assertEqual(g.quota_rest(n), "On eligible spends of ₹25,000 or more in the preceding spends quarter")


class LimitRow(unittest.TestCase):
    def test_spend_only_note_is_not_repeated(self):
        self.assertEqual(g.quota_rest("you need to spend INR 25,000 in the previous 3 months"), "")

    def test_other_sentences_stay(self):
        n = ("For BookMyShow movie and non-movie ticket offer, only one complimentary ticket can be availed per day. "
             "Offer eligibility based on spends of ₹10,000 in the previous 3 calendar months.")
        self.assertEqual(g.quota_rest(n), "For BookMyShow movie and non-movie ticket offer, only one complimentary "
                                          "ticket can be availed per day")

    def test_rs_dot_is_not_a_sentence_end(self):
        n = ("With effect from 10th Dec 2026, BookMyShow access benefits will be based on Debit Card spends. To access "
             "complimentary offers minimum spends required will be Rs. 10,000 over the previous 3 calendar months")
        self.assertEqual(g.quota_rest(n), "With effect from 10th Dec 2026, BookMyShow access benefits will be based on "
                                          "Debit Card spends")

    def test_vague_spend_sentence_stays(self):
        # the Spend rule says "(see terms)" for it, so the words stay in the limit row
        self.assertEqual(g.quota_rest("Benefits will be based on Debit Card spends"), "Benefits will be based on Debit Card spends")

    def test_live_rows_never_repeat_the_spend_rule(self):
        for o in offers().values():
            sg = g.spend_gate(o.quota_note)
            lt = g.limit_text(o)
            if sg and not sg.endswith(("first", "(see terms)")):
                self.assertNotIn("spend INR", lt, o.id)
                self.assertNotRegex(lt, r"(?i)(preceding|previous) (\d+ )?(calendar )?(months|spends quarter)", o.id)

    def test_monthly_cap_answers_the_month(self):
        for o in offers().values():
            v = o.raw.get("value") or {}
            if v.get("cap_unit") == "month" and v.get("cap") and not o.monthly_limit:
                cap = f"₹{int(v['cap']):,} a month"
                self.assertIn(cap, g.limit_text(o), o.id)
                self.assertIn(cap, P._this("month", o), o.id)
                self.assertNotIn("No monthly limit", P._this("month", o), o.id)


if __name__ == "__main__":
    unittest.main()
