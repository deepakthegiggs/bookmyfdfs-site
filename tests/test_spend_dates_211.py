"""Decision 211 (28 Dec 2026): a card-spend rule says which dates count. 25 of 54 movie offers need card spend first, and the
site said "Needs ₹20,000 card spend first" without saying that the IDFC FIRST terms count this calendar month for the next one.
Dates appear only where the terms name calendar months; any other wording is quoted, with no date."""
import copy
import html
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
import plan_pages as P  # noqa: E402
import test_redesign_r1 as r1  # noqa: E402
from test_generator import FIX  # noqa: E402
from test_pages_p2 import Base  # noqa: E402

LIVE = json.loads((ROOT / "data/offers.json").read_text(encoding="utf-8"))   # the real export
THREE = "Benefit is applicable upon achieving ₹25,000 spends in the preceding 3 calendar months"
NEXT = "Note: Spend ₹20,000 in the current calendar month to avail the benefit in the next month, effective 18th June 2026"
QUARTER = "on eligible spends of ₹25,000 or more in the preceding spends quarter"
PLAIN3 = "you need to spend INR 25,000 in the previous 3 months"
DEC, JAN = date(2026, 12, 28), date(2027, 1, 1)


def offer(note, **kw):
    o = copy.deepcopy(next(x for x in FIX["offers"] if x["id"] == "hsbc-premier-bms-bogo"))
    o.update({"quota_note": note, "valid_to": None, **kw})
    return g.norm(o)


def text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", "", t))))


class Rule(unittest.TestCase):
    def test_three_calendar_months(self):
        o = offer(THREE)
        self.assertEqual(g.spend_dates(o, DEC), (date(2026, 9, 1), date(2026, 11, 30)))
        self.assertEqual(g.spend_dates(o, JAN), (date(2026, 10, 1), date(2026, 12, 31)))
        self.assertEqual(g.spend_dates(o, date(2028, 3, 9)), (date(2027, 12, 1), date(2028, 2, 29)))

    def test_this_month_for_the_next(self):
        o = offer(NEXT)
        self.assertEqual(g.spend_dates(o, JAN), (date(2026, 12, 1), date(2026, 12, 31)))
        self.assertEqual(g.spend_counts(o, DEC), "To book in December, spend from 1 Nov to 30 Nov; to book in January, spend from 1 Dec to 31 Dec")

    def test_no_date_where_the_terms_name_no_calendar_month(self):
        for note, words in ((QUARTER, "the preceding spends quarter"), (PLAIN3, "the previous 3 months")):
            o = offer(note)
            self.assertIsNone(g.spend_dates(o, JAN))
            said = g.spend_counts(o, DEC)
            self.assertIn(f"“{words}”", said)
            self.assertNotRegex(said, r"\d (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)")
        self.assertIsNone(g.spend_counts(offer(None), DEC), "no spend rule, no row")
        self.assertIsNone(g.spend_dates(offer("Only the first 2,000 cardholders in a calendar month"), JAN))

    def test_a_rule_that_starts_later(self):
        o = offer("With effect from 1 0 th Feb 2027, minimum spends required will be Rs. 10,000 over the previous 3 calendar months")
        self.assertIsNone(g.spend_dates(o, JAN))
        self.assertEqual(g.spend_dates(o, date(2027, 2, 1)), (date(2026, 11, 1), date(2027, 1, 31)))

    def test_amounts(self):
        for note, n in ((THREE, 25000), (NEXT, 20000), ("Applicable on spends of 25K in previous 3 calendar months", 25000),
                        ("effective 1st Nov 2026, spends of 25,000", 25000), ("spend more", None)):
            self.assertEqual(g.spend_amount(note), n, note)

    def test_an_offer_that_ends_before_next_month_is_left_out(self):
        o = offer(THREE, valid_to="2026-12-31")
        self.assertEqual(P.spend_groups([o], DEC), ([], []))
        self.assertNotIn("January", g.spend_counts(o, DEC))

    def test_home_notice_only_in_the_last_days_of_a_month(self):
        os_ = [offer(THREE), offer(NEXT, id="x"), offer(QUARTER, id="y")]
        self.assertEqual(P.spend_home(os_, date(2026, 12, 24)), "")
        self.assertIn("For bookings in January, 2 offers count card spend up to 31 Dec", text(P.spend_home(os_, date(2026, 12, 25))))
        self.assertEqual(P.spend_home(os_, JAN), "")
        self.assertEqual(P.spend_home([offer(QUARTER)], DEC), "")

    def test_calendar_marks_the_last_day_of_the_month_only(self):
        days = P.calendar_data([offer(THREE), offer(QUARTER, id="y")], DEC, 14)["days"]
        self.assertEqual({x["date"].isoformat(): len(x["spend"]) for x in days if x["spend"]}, {"2026-12-31": 1})


class Pages(Base):
    def test_checklist_examples_are_offers_someone_can_still_use(self):
        d = copy.deepcopy(LIVE)
        day = g.norm(d["offers"][0]).checked_at.astimezone(g.IST).date()
        o = next(x for x in d["offers"] if x["category"] != "events" and not x["valid_to"])
        last = day + __import__("datetime").timedelta(days=1)
        o.update({"days": [P.DAYS[(day.weekday() + 3) % 7]], "day_basis": "booking", "valid_to": last.isoformat()})
        out, *_ = self.build(d, name="ex211")
        for p in [out / "calendar/index.html", *list(out.glob("offer/*/index.html"))[:5]]:
            for ex in re.findall(r'<span class="bp-ex">(.*?)</span>', p.read_text(encoding="utf-8")):
                self.assertNotIn(g.offer_path(o["id"]), ex, p)

    def test_every_spend_rule_is_answered_and_every_date_is_from_the_terms(self):
        out, r, *_ = self.build(LIVE, name="sp211")
        live = {o["id"]: g.norm(o) for o in LIVE["offers"]}
        cal = (out / "calendar/index.html").read_text(encoding="utf-8")
        sec = re.search(r'(?s)<section[^>]* id="spend".*?</section>', cal)
        gated = [o for o in live.values() if o.is_movie and g.spend_gate(o.quota_note)]
        if not gated:
            self.skipTest("no spend rule in today's data")
        for o in gated:
            page = (out / g.offer_path(o.id).strip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn("<dt>Which spend counts</dt>", page, o.id)
            self.assertIn(g.offer_path(o.id), sec.group(0), o.id)
        for q in re.findall(r"<q>(.*?)</q>", sec.group(0)):
            self.assertTrue(any(html.unescape(q) in g.tidy_pdf_text(o.quota_note) for o in gated), q)


@unittest.skipUnless(g.chrome_path(), "no headless Chrome here")
class Layout(Base):
    run_js = r1.Browser.run_js

    def test_nothing_runs_past_the_edge(self):
        out, r, *_ = self.build(LIVE, name="splay211")
        pages = [p for p in ("/calendar/", "/bank/axis/", "/bank/icici/", "/bank/idfc-first/", "/") if p in r["pages"]]
        body = """var P=%s,W=[320,360,390,768,900,1280],r=[],k=0,J=[];P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0],x[1],function(f,d){var s=scroll(d);
r.push({p:x[0],w:x[1],ok:s[0]<=s[1],over:[].filter.call(d.querySelectorAll('#spend .tbl-wrap'),function(e){return e.scrollWidth>e.clientWidth+1}).length});
one()})}one();""" % json.dumps(pages)
        for x in self.run_js(out, body, budget=30000)["r"]:
            self.assertTrue(x["ok"], x)
            self.assertEqual(x["over"], 0, x)


if __name__ == "__main__":
    unittest.main()
