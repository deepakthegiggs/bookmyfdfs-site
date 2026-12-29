"""Decision 214 (30 Dec 2026): the guide is the page for a card offer that didn't apply. Checks come in the order a person
would try them, the spend table gives dates from the terms, and the code table holds only what the terms say to enter or pick."""
import html
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

TODAY = date(2026, 12, 30)


def secs(rows, today=TODAY):
    return {i: (q, a) for i, q, a in g.guide_sections(SimpleNamespace(days=[]), [g.norm(r) for r in rows], today)}


class Guide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "data/offers.json").read_text())["offers"]
        cls.secs = secs(cls.rows)

    def test_the_first_check_is_the_first_reason(self):
        order = [i for i in self.secs if i in ("spend", "month", "code", "app", "days", "min", "bogo", "caps")]
        self.assertEqual(order, [i for i in ("spend", "month", "code", "app", "days", "min", "bogo", "caps") if i in self.secs])

    def test_spend_table_gives_the_dates_of_the_booking_months(self):
        row = [r for r in self.rows if r["id"] == "axis-privilege-district-bogo"]
        if not row:
            self.skipTest("row not in today's data")
        a = secs(row)["spend"][1]
        self.assertIn("To book in December", a)
        self.assertIn("1 Oct to 31 Dec", a)
        self.assertIn("₹25,000", a)

    def test_terms_without_dates_are_said_not_guessed(self):
        row = [r for r in self.rows if r["id"] == "icici-coral-card-bms-25pct"]
        if not row:
            self.skipTest("row not in today's data")
        a = secs(row)["spend"][1]
        self.assertNotIn("<table", a)
        self.assertIn("don't give dates", html.unescape(a))

    def test_every_code_and_choice_is_in_the_terms(self):
        by = {r["id"]: r for r in self.rows}
        q, a = self.secs.get("code", ("", ""))
        for oid, do in re.findall(r'<a href="/offer/([^"/]+)/">.*?data-l="What to do"><span>(.*?)</span>', a, re.S):
            want = html.unescape(re.sub(r"<[^>]+>", "", do))
            want = want.removeprefix("Enter ").removeprefix("Pick ").strip("“”")
            quotes = json.dumps(by[oid]["quotes"], ensure_ascii=False)
            self.assertIn(want.lower(), quotes.lower().replace('\\"', '"'), oid)

    def test_no_section_without_an_offer(self):
        self.assertEqual(secs([]), {})


if __name__ == "__main__":
    unittest.main()
