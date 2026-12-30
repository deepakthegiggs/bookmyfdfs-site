"""Decision 200 (20 Dec 2026): a day rule is part of the key condition and of the answer clause. An offer limited to
some days (Friday to Sunday, Wednesday shows) said only "Buy 2+ tickets" or "Once a month" in bank, card and offer
answers, so a reader could plan a Tuesday booking that the terms rule out. Show days are called shows only when the
terms count the show day; the single booking day stays with the gate ("Book on a Saturday")."""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

TODAY = date(2026, 12, 20)


def offer(**kw):
    base = {"id": "t-offer", "issuer": "DBS", "platform": "bookmyshow", "kind": "pct", "category": "card",
            "days": [], "day_basis": None, "show_days": [], "min_tickets": None, "monthly_limit": None,
            "quota_note": None, "conditions": [], "excludes": [], "quotes": {}, "source_url": "https://example.bank.in/t"}
    rows = json.loads((ROOT / "data/offers.json").read_text())["offers"]
    r = copy.deepcopy(rows[0])
    r.pop("plain", None)
    r.update(base)
    r.update(kw)
    return g.norm(r)


class DayLimit(unittest.TestCase):
    def test_days_without_basis_name_no_basis(self):
        o = offer(days=["fri", "sat", "sun"], min_tickets=2)
        self.assertEqual(g.day_limit(o), "Friday, Saturday or Sunday only")
        self.assertEqual(g.key_condition(o, TODAY), "Friday, Saturday or Sunday only; buy 2+ tickets in one booking")
        self.assertEqual(g.gate_short(o, TODAY), "on a Friday, Saturday or Sunday, for 2+ tickets in one booking")

    def test_multi_day_booking_basis_is_not_called_booking(self):
        o = offer(days=["fri", "sat", "sun"], day_basis="booking")
        self.assertEqual(g.day_limit(o), "Friday, Saturday or Sunday only")

    def test_show_days(self):
        o = offer(days=["fri", "sat", "sun"], day_basis="show", min_tickets=2)
        self.assertEqual(g.key_condition(o, TODAY), "Shows on Friday, Saturday or Sunday only; buy 2+ tickets in one booking")
        self.assertEqual(g.gate_short(o, TODAY), "for Friday, Saturday or Sunday shows and 2+ tickets in one booking")
        w = offer(days=["wed"], day_basis="show", monthly_limit=1)
        self.assertEqual(g.key_condition(w, TODAY), "Wednesday shows only; once a month")
        self.assertEqual(g.gate_short(w, TODAY), "for Wednesday shows")

    def test_single_booking_day_stays_with_the_gate(self):
        o = offer(days=["sat"], day_basis="booking", show_days=["any"], monthly_limit=1)
        self.assertIsNone(g.day_limit(o))
        self.assertTrue(g.key_condition(o, TODAY).startswith("Book on a Saturday"))
        self.assertEqual(g.gate_short(o, TODAY), "when you book on a Saturday")

    def test_any_day_and_unstated_days_add_nothing(self):
        for days in (["any"], []):
            o = offer(days=days, monthly_limit=2)
            self.assertIsNone(g.day_limit(o))
            self.assertEqual(g.key_condition(o, TODAY), "Twice a month")

    def test_day_column_tables_do_not_repeat_the_day(self):
        o = offer(days=["wed"], day_basis="show", monthly_limit=1)
        self.assertEqual(g.key_col(o, TODAY), "Once a month")

    def test_every_day_limited_row_names_its_days(self):
        rows = json.loads((ROOT / "data/offers.json").read_text())["offers"]
        for r in rows:
            o = g.norm(r)
            keys = g.day_keys(o)
            if not keys or "any" in o.days or (o.day_basis == "booking" and len(keys) == 1):
                continue
            kc = g.key_condition(o, TODAY)
            for k in keys:
                self.assertIn(g.DAY[k], kc, o.id)


if __name__ == "__main__":
    unittest.main()
