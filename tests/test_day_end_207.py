"""Decision 207: a list for a date never shows an offer whose terms end before that date. On 26 Dec 2026 the calendar
listed DBS Vantage (ends 31 Dec) under "Book this day" on Fri 1 Jan, and the home strip counted it there too."""
import copy
import html
import json
import re
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
import plan_pages as P  # noqa: E402
import test_accuracy_s1 as s1  # noqa: E402  (modules, so their own browser tests don't run twice)
import test_day_filter as df  # noqa: E402
from test_generator import FIX, Base  # noqa: E402

SAT, EVERY = "hsbc-select-bms-saturday-bogo", "hsbc-premier-bms-bogo"


def text(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", "", t))))


def ending(fix, **ends):
    p = copy.deepcopy(fix)
    for o in p["offers"]:
        if o["id"].replace("-", "_") in ends:
            o["valid_to"] = ends[o["id"].replace("-", "_")]
    return p


class Calendar(unittest.TestCase):
    TODAY = date(2026, 11, 25)      # Wednesday

    def data(self, n=14):
        p = ending(FIX, hsbc_select_bms_saturday_bogo="2026-11-30", hsbc_premier_bms_bogo="2026-11-30")
        self.offers = [g.norm(o) for o in p["offers"]]
        return P.calendar_data(self.offers, self.TODAY, n)

    def test_no_day_lists_an_offer_after_its_end(self):
        c = self.data()
        days = {x["date"]: x for x in c["days"]}
        self.assertIn(SAT, [o.id for o in days[date(2026, 11, 28)]["book"]])
        self.assertNotIn(SAT, [o.id for o in days[date(2026, 12, 5)]["book"]], "the Saturday after it ends")
        self.assertIn(EVERY, [o.id for o in days[date(2026, 11, 30)]["every"]], "the last day itself still counts")
        self.assertNotIn(EVERY, [o.id for o in days[date(2026, 12, 1)]["every"]])
        for x in c["days"]:
            for o in x["book"] + x["show"] + x["every"] + x["resets"]:
                self.assertTrue(g.runs_on(o, x["date"]), (o.id, x["date"]))

    def test_an_ended_offer_has_no_monthly_restart(self):
        first = next(x for x in self.data()["days"] if x["date"] == date(2026, 12, 1))
        self.assertEqual([o.id for o in first["resets"]], ["indusind-eazydiner-platinum-bms-bogo"])

    def test_the_summary_counts_what_still_runs(self):
        c = self.data()
        now, later = P._cal_answer(c["days"][:7], c, c["movie"])[1], P._cal_answer(c["days"][6:13], c, c["movie"])[1]
        self.assertIn("2 work every day", now)
        self.assertIn("the monthly limit restarts for 1 offer.", now)
        self.assertIn("1 works every day", later)
        self.assertIn("No offer is tied to a day this week.", later)


class Pages(Base):
    P_END = dict(hsbc_select_bms_saturday_bogo="2026-11-30", hsbc_premier_bms_bogo="2026-11-27")

    def test_calendar_page_says_until_and_before_the_restart(self):
        out, *_ = self.build(ending(FIX, **self.P_END), name="cal207")
        t = (out / "calendar/index.html").read_text()
        for m in re.finditer(r'<li class="cl-d[^"]*" data-date="([\d-]+)".*?(?=<li class="cl-d|</ol>)', t, re.S):
            if m.group(1) > "2026-11-30":
                self.assertNotIn(f"/offer/{SAT}/", m.group(0), m.group(1))
        v = text(t)
        self.assertIn("until 27 Nov", v)
        self.assertIn("Ends 27 Nov, before the next restart.", v)

    def test_weekday_page_counts_only_offers_with_such_a_day_left(self):
        """HSBC Premier ends Fri 27 Nov: it doesn't work on Saturday 28 Nov, and the page says why it's missing."""
        base, *_ = self.build(name="wd207a")
        out, *_ = self.build(ending(FIX, **self.P_END), name="wd207b")
        a, b = (text((x / "offers-on/saturday/index.html").read_text()) for x in (base, out))
        n = [int(re.search(r"(\d+) checked movie offers? works? on a Saturday|(\d+) checked movie offers? work on a Saturday", t).group(1)) for t in (a, b)]
        self.assertEqual(n[1], n[0] - 1)
        self.assertNotIn("Not counted here", a)
        self.assertRegex(b, r"Not counted here, because the terms end before Saturday, 28 Nov: HSBC Premier.*?\(ends 27 Nov\)")

    def test_weekday_page_stays_up_when_its_day_offer_has_no_day_left(self):
        out, r, _ = self.build(ending(FIX, hsbc_select_bms_saturday_bogo="2026-11-27"), name="wd207c")
        self.assertIn("/offers-on/saturday/", r["pages"])
        t = (out / "offers-on/saturday/index.html").read_text()
        self.assertNotIn('id="h-only"', t)
        self.assertIn("(ends 27 Nov)", text(t))

    def test_weekday_page_builds_when_nothing_is_left(self):
        p = ending(FIX, hsbc_select_bms_saturday_bogo="2026-11-27")
        p["offers"] = [o for o in p["offers"] if o["id"] == SAT or "any" not in (o.get("days") or [])]
        out, r, _ = self.build(p, name="wd207d")
        self.assertIn("/offers-on/saturday/", r["pages"])

    def test_home_strip_counts_by_date(self):
        base, *_ = self.build(name="home207a")
        out, *_ = self.build(ending(FIX, **self.P_END), name="home207b")
        a, b = (json.loads(re.search(r"data-counts='([^']+)'", (x / "index.html").read_text()).group(1)) for x in (base, out))
        # built Wed 25 Nov: HSBC Premier (to Fri 27) is gone from Sat, Sun, Mon and Tue; the Saturday card still has 28 Nov
        self.assertEqual({k: a[k] - b[k] for k in a}, {"wed": 0, "thu": 0, "fri": 0, "sat": 1, "sun": 1, "mon": 1, "tue": 1})


class DayRule(unittest.TestCase):
    """HSBC's Saturday offer ends Thu 31 Dec 2026: from Sun 27 Dec its chip can't promise "next Sat 2 Jan"."""
    def test_no_next_day_after_the_end(self):
        o = g.norm(next(x for x in FIX["offers"] if x["id"] == SAT))
        self.assertEqual(str(o.valid_to), "2026-12-31")
        self.assertEqual(g.day_rule(o, date(2026, 12, 26))[1], "Book on Saturdays only · Sat 26 Dec")
        self.assertEqual(g.day_rule(o, date(2026, 12, 27))[1], "Book on Saturdays only · none left before it ends")
        self.assertTrue(g.gate(o, date(2026, 12, 27)).startswith("Book on a Saturday (none left before it ends)."))


@unittest.skipUnless(g.chrome_path(), "needs headless Chrome")
class GuardInTheBrowser(s1.P1Browser):
    """A page built on Sat 26 Dec and opened on Sun 27 Dec: the date isn't rolled to 2 Jan, after the offer ends."""
    def test_fresh_after_the_saturday_moves_to_the_next_one(self):
        p = copy.deepcopy(s1.LIVE)
        p["generated_at"] = "2026-12-26T06:00:00+00:00"
        for o in p["offers"]:
            o["checked_at"], o["checked_on"] = "2026-12-26T06:00:00+00:00", "2026-12-26"
        out, *_ = self.build(p, name="guard207")
        dom = self.run_page(out, f"bank/hsbc/?fdfs_now={self.ms(2026, 12, 27, 6)}")
        self.assertIn("Book on Saturdays only · Sat 26 Dec", text(dom))
        self.assertNotIn(">2 Jan<", dom)

    test_stale_hides_the_hero_rule_marks_rows_and_freezes_dates = None


@unittest.skipUnless(g.chrome_path(), "needs headless Chrome")
class StripInTheBrowser(df.Browser):
    """The strip's caption and the filtered list drop an offer from the first date after it ends."""
    def test_every_day_count_matches_the_filtered_list(self):
        ends = {o["id"]: o.get("valid_to") for o in s1.LIVE["offers"]}
        self.assertEqual(ends[EVERY], "2026-12-31")
        out, _ = self.live()
        r = self.run_harness(out, datetime(2026, 12, 28, 6, tzinfo=timezone.utc))      # Mon 28 Dec, 11:30 IST
        for x in r["days"]:
            self.assertEqual(x["cap"].split()[0].replace("No", "0"), str(len(x["vis"])), x)
            self.assertEqual(EVERY in x["vis"], x["date"] <= "2026-12-31", x["date"])

    test_dates_roll_over_at_midnight_ist = None
    test_360_scrolls_inside_the_strip_not_the_page = None


if __name__ == "__main__":
    unittest.main()
