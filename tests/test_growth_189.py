"""Decision 189 (growth agent, 10 Dec 2026): pages that list several rows (calendar, app hubs, bank-and-app pages, best
card, weekday pages, card pages) use decision 179's hero stamp, as the home and bank pages do. With one carried issuer,
the calendar said "Checked 9 Dec" (its oldest row) above "from our check on 10 Dec", though most rows were re-read on
10 Dec."""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

TODAY = date(2026, 12, 10)
NEW = datetime(2026, 12, 10, 5, 59, tzinfo=timezone.utc)   # 10 Dec 2026, 11:29 IST
OLD = datetime(2026, 12, 9, 2, 14, tzinfo=timezone.utc)    # 9 Dec 2026, 07:44 IST


class FakeSite:
    now = NEW

    def bank_name(self, issuer):
        return {"IDFC": "IDFC FIRST Bank", "AXIS": "Axis Bank"}.get(issuer, issuer)


def row(issuer, at):
    return SimpleNamespace(issuer=issuer, is_bank=True, checked_at=at)


class ListStamp(unittest.TestCase):
    def test_all_fresh_is_checked_with_the_oldest_read(self):
        self.assertEqual(g.list_stamp(FakeSite(), [row("AXIS", NEW), row("IDFC", NEW)], TODAY), ("Checked", NEW, ""))

    def test_carried_bank_is_named_and_counted_out(self):
        kind, at, note = g.list_stamp(FakeSite(), [row("AXIS", NEW)] * 4 + [row("IDFC", OLD)] * 5, TODAY)
        self.assertEqual(kind, "4 of 9 re-read")
        self.assertEqual(at, NEW)
        self.assertEqual(note, "IDFC FIRST Bank last read 9 Dec")

    def test_one_bank_page_counts_instead_of_naming(self):
        kind, at, note = g.list_stamp(FakeSite(), [row("IDFC", OLD)] * 2, TODAY, by_bank=False)
        self.assertEqual((kind, at, note), ("Last read", OLD, "Not re-read on 10 Dec"))

    def test_no_rows_falls_back_to_now(self):
        self.assertEqual(g.list_stamp(FakeSite(), [], TODAY), ("Checked", NEW, ""))


if __name__ == "__main__":
    unittest.main()
