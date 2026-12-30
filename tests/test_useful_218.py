"""Decision 218 (30 Dec 2026, owner: "always think from user and value perspective"): each offer says in plain words what
to do first and how often it works, lists are ordered by what helps, and an offer that ended says so."""
import copy
import html
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "gen"), str(ROOT / "tests")]
import fdfs_site as g  # noqa: E402
import cards_pages as C  # noqa: E402
from test_pages_r1 import BASE, Plan, page  # noqa: E402
from test_review_s1 import visible  # noqa: E402

T = date(2026, 12, 30)
PLAIN = {"first": "Use the card once the month before", "before": True, "often": "Once a month", "also": ["Book in the District app"],
         "unsaid": "The terms don't say if fees count", "read": "2026-12-30",
         "proof": [["any transaction in the previous calendar month", "https://www.example.bank.in/card"]]}


def offer(**kw):
    r = {"id": "x-star-bms", "issuer": "HDFC Bank", "category": "card", "instrument": "credit", "kind": "bogo", "platform": "bms",
         "value": {"free_cap": 300}, "cap_text": "up to ₹300", "card_variants": ["Star"], "variants_scope": "listed", "state": "terms_verified",
         "source_url": "https://www.example.bank.in/t.pdf", "checked_at": "2026-12-30T03:00:00+05:30",
         "quotes": {"value": "Buy 1 Get 1 up to Rs. 300"}}
    r.update(kw)
    return g.norm(r)


class PlainWords(Plan):
    def test_the_card_says_what_to_do_first_and_how_often(self):
        o = offer(plain=PLAIN, quota_note="raw words from a PDF")
        chips = [t for _, t, _ in g.card_chips(o, T)]
        self.assertIn("Use the card once the month before", chips)
        self.assertIn("Once a month", chips)
        self.assertEqual(g.key_condition(o, T), "Use the card once the month before; once a month")
        self.assertEqual(g.gate_short(o, T), "use the card once the month before")
        lines = g.terms_lines(o, [])
        self.assertIn("The terms don't say if fees count", lines)
        self.assertNotIn("raw words from a PDF", lines)          # the bank's words are quoted, not repeated as ours

    def test_an_offer_without_plain_words_reads_as_before(self):
        o = offer(quota_note="Only the first 2,000 cardholders", monthly_limit=2)
        self.assertEqual((g.needs(o), g.often(o)), ([], "Twice a month"))
        self.assertIn("Only the first 2,000 cardholders", g.terms_lines(o, []))

    def test_words_from_another_page_carry_its_link_and_the_day_we_read_it(self):
        o = offer(plain=PLAIN)
        h = g.quotes_html(o)
        self.assertIn("any transaction in the previous calendar month", h)
        self.assertIn("read by our team on 30 Dec 2026", h)
        self.assertEqual(g.other_pages(o), ["https://www.example.bank.in/card"])

    def test_the_offer_page_and_the_feed_carry_them(self):
        fx = copy.deepcopy(BASE)
        row = next(o for o in fx["offers"] if o["category"] != "events")
        row["plain"] = PLAIN
        out, _ = self.make(fx, name="plain218")
        t = html.unescape(visible(page(out, f"/offer/{row['id']}/")))
        for x in ("Do this first", PLAIN["first"], "What we don't know", PLAIN["unsaid"]):
            self.assertIn(x, t)
        got = next(o for o in json.loads((out / "offers.json").read_text())["offers"] if o["id"] == row["id"])
        self.assertTrue(got["what_you_need"] and got["not_known"] == PLAIN["unsaid"])


class Order(unittest.TestCase):
    def test_a_big_cap_on_a_small_percentage_is_not_a_big_saving(self):
        self.assertEqual(g.off_two(offer(kind="pct", value={"pct": 20, "cap": 5000})), 160)
        self.assertEqual(g.off_two(offer(value={"free_cap": 750})), 400)
        self.assertEqual(g.off_two(offer(kind="flat", value={"flat": 500})), 500)

    def test_the_note_says_the_price_the_order_uses(self):
        self.assertIn(f"₹{g.TWO_SEATS} tickets", g.ORDER_NOTE)
        js = (ROOT / "gen/plan.js").read_text(encoding="utf-8")
        self.assertIn(g.ORDER_NOTE, js)                           # the sort control says the same rule


class Ended(unittest.TestCase):
    B = {"id": "hdfc-bank", "name": "HDFC Bank", "short": "HDFC", "issuers": ["HDFC Bank"],
         "cards": [{"n": "Star", "s": "credit", "seen": ["BookMyShow"], "u": "https://www.example.bank.in/star"}, {"n": "Moon", "s": "credit"}]}

    def site(self, gone):
        return SimpleNamespace(gone_offers=gone, gone_paths=set(), cards=[], banks=[], cfg={})

    def test_a_card_whose_offer_ended_says_so_with_the_day(self):
        o = offer(valid_to="2026-12-30")
        a = C.answer(self.site([o]), self.B, self.B["cards"][0], [], date(2026, 12, 31))
        self.assertEqual(a["state"], "ended")
        self.assertTrue(a["text"].startswith("Ended 30 Dec 2026: 2nd ticket free"), a["text"])
        self.assertNotIn("Spotted", a["text"])

    def test_an_unread_page_is_never_called_ended(self):
        a = C.answer(self.site([offer()]), self.B, self.B["cards"][0], [], date(2027, 1, 7))
        self.assertTrue(a["text"].startswith("Not shown now:"), a["text"])
        self.assertIn("after 30 Dec 2026", a["text"])

    def test_other_cards_of_the_bank_hear_that_the_select_cards_offer_ended(self):
        o = offer(card_variants=[], variants_scope="unstated", valid_to="2026-12-30")
        a = C.answer(self.site([o]), self.B, self.B["cards"][1], [], date(2026, 12, 31))
        self.assertEqual(a["state"], "open")
        self.assertIn("HDFC's offer for select credit cards ended 30 Dec 2026.", a["text"])

    def test_the_last_day_is_said_in_the_answer(self):
        o = offer(valid_to="2026-12-31")
        s = self.site([])
        s.site_card_name = lambda p: None
        s = SimpleNamespace(**{**vars(s)})
        self.assertIn("today is the last day", C.said(o, date(2026, 12, 31)))
        self.assertIn("ends in 1 day", C.said(o, T))


if __name__ == "__main__":
    unittest.main()
