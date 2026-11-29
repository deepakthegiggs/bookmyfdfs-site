"""The agent connector's booking check (gen/fdfs_mcp.py booking_check) against the cases in
tests/fixtures/booking-cases.json, whose expected answers were set from the issuers' terms first."""
import copy
import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_mcp as m  # noqa: E402

CASES = json.loads((ROOT / "tests/fixtures/booking-cases.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat(CASES["now"])
VERDICT = {"fits the terms": "yes", "doesn't fit": "no", "can't tell": "unknown"}


def ask(c):
    feed = {"generated_at": CASES["now"], "offers": copy.deepcopy(CASES["offers"])}
    o = next(x for x in feed["offers"] if x["id"] == c["offer"])
    if c.get("stale_days"):
        o["checked_at"] = (NOW - timedelta(days=c["stale_days"])).isoformat()
    args = {"cards": [c["card"]], "app": "District" if o["platform"] == "district" else "BookMyShow",
            "booking_date": c["booking"], "tickets": c["tickets"]}
    if c["show"]:
        args["show_date"] = c["show"]
    if c["price"] is not None:
        args["ticket_price"] = c["price"]
    r = m.match_cards(feed, args, NOW)
    hit = next((h for h in r["cards"][0]["offers"] if h["id"] == c["offer"]), None)
    return o, args, r, (hit["booking_check"] if hit else m.booking_check(o, NOW, *m.booking_args(args, NOW)))


class BookingCheck(unittest.TestCase):
    def test_every_case_matches_the_terms(self):
        for c in CASES["cases"]:
            with self.subTest(c["id"]):
                _, _, _, bc = ask(c)
                self.assertEqual(VERDICT[bc["verdict"]], c["expect"], bc)
                if "saving" in c:
                    self.assertEqual(bc.get("saving_estimate"), c["saving"], bc)
                if c.get("missing"):
                    said = bc.get("missing", []) + [bc.get("saving_needs") or ""]
                    self.assertTrue(any(c["missing"].split("_")[0] in x for x in said), bc)
                if c.get("stale"):
                    self.assertTrue(any("re-checked" in u for u in bc.get("unchecked", [])), bc)

    def test_a_ruled_out_offer_is_left_out_and_names_its_rule(self):
        for c in CASES["cases"]:
            if c["expect"] != "no":
                continue
            with self.subTest(c["id"]):
                o, args, r, bc = ask(c)
                self.assertNotIn(c["offer"], [h["id"] for h in r["cards"][0]["offers"]])
                self.assertIn(bc["decided_by"], {"valid_to", "valid_from", "booking_day", "show_day", "show_days",
                                                 "min_tickets", "min_txn"})
                self.assertIn("rule", r["booking"])

    def test_no_saving_is_claimed_without_a_price(self):
        for c in CASES["cases"]:
            if c["price"] is None:
                with self.subTest(c["id"]):
                    self.assertNotIn("saving_estimate", ask(c)[3])

    def test_bad_dates_are_tool_errors(self):
        for args in ({"booking_date": "05/12/2026"}, {"booking_date": "2026-12-05", "show_date": "2026-12-04"},
                     {"ticket_price": 0}, {"tickets": True, "ticket_price": 200}):
            with self.subTest(args), self.assertRaises(m.ToolError):
                m.booking_args(args, NOW)

    def test_day_alone_keeps_the_old_answer(self):
        feed = {"generated_at": CASES["now"], "offers": copy.deepcopy(CASES["offers"])}
        out = m.find_offers(feed, {"day": "saturday"}, NOW)
        self.assertNotIn("booking", out)
        self.assertFalse(any("booking_check" in h for h in out["offers"]))


if __name__ == "__main__":
    unittest.main()
