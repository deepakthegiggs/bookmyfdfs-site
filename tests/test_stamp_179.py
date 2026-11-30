"""Decision 179 (P5): when any row is carried (its issuer's page didn't read on the day's run, so it keeps its last
read), the home and bank stamps say how many rows were re-read and name the older ones with their own date
("43 of 54 re-read 30 Nov 2026, 06:14 IST" + "Axis Bank last read 28 Nov"), instead of showing only the oldest check.
A carried row is never counted as re-read; every claim carries its own date (no "today" that lies tomorrow)."""
import copy
import json
import re
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_generator import FIX, Base  # noqa: E402


def page(out: Path, path: str) -> str:
    return (out / path.strip("/") / "index.html").read_text() if path.strip("/") else (out / "index.html").read_text()


def stamp(t: str):
    """(kind, iso, visible time, note or None) from a page's hero ticket."""
    m = re.search(r'<p class="s-q"><span class="live"></span>([^<]+) <time datetime="([^"]+)" data-stamp>([^<]+)</time></p>'
                  r'(?:<p class="s-n" data-carried>([^<]+)</p>)?', t)
    return m.groups() if m else None


def carried(fx: dict, issuer: str, days: int) -> dict:
    """The fixture with every `issuer` row's check moved `days` back: what a carried row looks like in the export."""
    fx = copy.deepcopy(fx)
    for o in fx["offers"]:
        if o["issuer"] == issuer:
            o["checked_at"] = (datetime.fromisoformat(o["checked_at"]) - timedelta(days=days)).isoformat()
    return fx


class O:
    def __init__(self, issuer, when):
        self.issuer, self.checked_at = issuer, datetime.fromisoformat(when)


class Unit(unittest.TestCase):
    today = date(2026, 11, 30)

    def test_all_fresh_keeps_the_old_stamp(self):
        rows = [O("A", "2026-11-30T06:14:00+05:30"), O("B", "2026-11-30T06:20:00+05:30")]
        self.assertEqual(g.read_stamp(rows, self.today, lambda o: o.issuer), ("Checked", rows[0].checked_at, ""))

    def test_mixed_counts_and_names_the_older_rows(self):
        rows = [O("Axis", "2026-11-28T07:10:00+05:30")] * 11 + [O("HSBC", "2026-11-30T06:14:00+05:30")] * 43
        kind, at, note = g.read_stamp(rows, self.today, lambda o: o.issuer)
        self.assertEqual(kind, "43 of 54 re-read")
        self.assertEqual(at, rows[-1].checked_at, "the time shown is today's read, never the carried one")
        self.assertEqual(note, "Axis last read 28 Nov")

    def test_several_carried_banks_oldest_first(self):
        rows = [O("Axis", "2026-11-28T07:10:00+05:30"), O("DBS", "2026-11-29T07:10:00+05:30"),
                O("HSBC", "2026-11-30T06:14:00+05:30")]
        self.assertEqual(g.read_stamp(rows, self.today, lambda o: o.issuer)[2], "Axis last read 28 Nov · DBS last read 29 Nov")

    def test_many_carried_banks_collapse_to_a_count(self):
        rows = [O(b, "2026-11-28T07:10:00+05:30") for b in "ABCD"] + [O("E", "2026-11-29T01:00:00+05:30"),
                                                                     O("F", "2026-11-30T06:14:00+05:30")]
        self.assertEqual(g.read_stamp(rows, self.today, lambda o: o.issuer)[2], "5 offers last read 28–29 Nov")

    def test_bank_page_counts_instead_of_naming(self):
        rows = [O("Axis", "2026-11-28T07:10:00+05:30"), O("Axis", "2026-11-30T06:14:00+05:30")]
        self.assertEqual(g.read_stamp(rows, self.today), ("1 of 2 re-read", rows[1].checked_at, "1 offer last read 28 Nov"))

    def test_nothing_re_read_says_last_read_with_the_date(self):
        rows = [O("Axis", "2026-11-28T07:10:00+05:30"), O("Axis", "2026-11-28T08:00:00+05:30")]
        self.assertEqual(g.read_stamp(rows, self.today), ("Last read", rows[0].checked_at, "Not re-read on 30 Nov"))


class Built(Base):
    def test_fixture_with_nothing_carried_has_no_note(self):
        out, _, _ = self.build(name="fresh")
        for p in out.rglob("*.html"):
            self.assertNotIn("data-carried", p.read_text(), p)
        self.assertEqual(stamp(page(out, "/"))[0], "Checked")

    def test_carried_rows_on_home_and_bank_pages(self):
        fx = carried(FIX, "Axis", 2)
        n_axis = sum(o["issuer"] == "Axis" for o in fx["offers"])
        out, r, _ = self.build(fx, name="carry")
        shown = len(json.loads((out / "offers.json").read_text())["offers"])
        kind, at, vis, note = stamp(page(out, "/"))
        self.assertEqual(kind, f"{shown - n_axis} of {shown} re-read")
        self.assertEqual(note, "Axis Bank last read 23 Nov")
        self.assertTrue(at.startswith("2026-11-25"), "the visible time is a 25 Nov read, not the carried 23 Nov one")
        self.assertEqual(vis, g.fmt_stamp(datetime.fromisoformat(at)))
        kind, at, _, note = stamp(page(out, "/bank/axis/"))
        self.assertEqual((kind, note), ("Last read", "Not re-read on 25 Nov"))
        self.assertTrue(at.startswith("2026-11-23"))
        kind, _, _, note = stamp(page(out, "/bank/hsbc/"))
        self.assertEqual((kind, note), ("Checked", None), "a bank with nothing carried keeps the plain stamp")

    def test_date_modified_follows_the_visible_stamp(self):
        out, _, _ = self.build(carried(FIX, "Axis", 2), name="ld")
        for path in ("/", "/bank/axis/"):
            t = page(out, path)
            ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', t, re.S).group(1))
            web = [x for x in ld["@graph"] if x["@type"] == "WebPage"][0]
            self.assertEqual(web["dateModified"], stamp(t)[1], path)

    def test_no_relative_today_on_the_page(self):
        out, _, _ = self.build(carried(FIX, "Axis", 2), name="rel")
        for path in ("/", "/bank/axis/"):
            note = stamp(page(out, path))[3]
            self.assertNotIn("today", note.lower(), path)


if __name__ == "__main__":
    unittest.main()
