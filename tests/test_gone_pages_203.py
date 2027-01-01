"""Decision 203: a bank's or an exact card's page stays at its address after its last checked offer goes. It says no offer
passes our checks now, what the last ones were and how each went, and points to current offers. Before, the address became
a 404 the night the last offer ended (31 Dec: HSBC and DBS). An offer record's "last checked" date is its own last read."""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))

import fdfs_site as g  # noqa: E402
from test_pages_p2 import FIX, Base, read, vis  # noqa: E402


def on(day: str, drop=()) -> dict:
    """The fixture re-read on `day`, without the offers in `drop`."""
    p = copy.deepcopy(FIX)
    p["generated_at"] = f"{day}T06:00:00+00:00"
    p["offers"] = [o for o in p["offers"] if o["id"] not in drop]
    for o in p["offers"]:
        o["checked_at"] = f"{day}T11:30:00+05:30"
    return p


HSBC = {o["id"] for o in FIX["offers"] if o["issuer"] == "HSBC"}


class GonePages(Base):
    def ended(self, day="2027-01-02"):
        now = on(day, HSBC)
        out, *_ = self.build(now, name="ended" + day, history={"2026-11-25": FIX, day: now})
        return out

    def test_bank_page_stays_and_says_the_offers_ended(self):
        out = self.ended()
        t = read(out, "/bank/hsbc/")
        v = vis(t)
        self.assertIn("passes our checks now", v)
        self.assertIn("ended on 31 Dec 2026", v)
        self.assertIn("Current offers instead", v)
        self.assertNotIn("<strong>Yes", t)
        self.assertNotIn('"@type":"Offer"', t)
        for oid in HSBC:
            self.assertIn(f'href="/offer/{oid}/"', t)
        self.assertNotIn("noindex", t)
        self.assertIn("/bank/hsbc/<", (out / "sitemap.xml").read_text())
        self.assertRegex((out / "llms.txt").read_text(), r"/bank/hsbc/\): HSBC[^\n]*ended on 31 Dec 2026")
        self.assertIn("/bank/hsbc/", {x["u"] for x in json.loads((out / "search.json").read_text())["items"]})

    def test_card_page_stays_as_a_noindex_record(self):
        out = self.ended()
        t = read(out, "/card/hsbc-premier/")
        self.assertIn("ended on 31 Dec 2026", vis(t))
        self.assertIn('content="noindex,follow"', t)
        self.assertNotIn("/card/hsbc-premier/", (out / "sitemap.xml").read_text() + (out / "llms.txt").read_text())

    def test_live_lists_never_show_a_gone_bank(self):
        out = self.ended()
        foot = re.search(r"<footer.*?</footer>", read(out, "/"), re.S).group(0)
        self.assertNotIn("/bank/hsbc/", foot)
        self.assertNotIn("/bank/hsbc/", read(out, "/bookmyshow-offers/").split("<main", 1)[1].split("</main>")[0])

    def test_offer_record_dates_its_own_last_check_and_links_the_bank(self):
        t = read(self.ended(), "/offer/hsbc-premier-bms-bogo/")
        stamp = re.search(r"Last checked (\d+ \w+ \d{4})", vis(t)).group(1)
        self.assertIn(f"when we last checked ({stamp})", vis(t))
        self.assertNotIn("(2 Jan 2027)", vis(t))
        self.assertIn('href="/bank/hsbc/"', t)

    def test_terms_not_reconfirmed_never_reads_as_ended(self):
        now = on("2026-11-27", HSBC)
        out, *_ = self.build(now, name="wd203", history={"2026-11-25": FIX, "2026-11-27": now})
        v = vis(read(out, "/bank/hsbc/"))
        self.assertIn("couldn't re-confirm the terms", v.replace("’", "'").replace("&#x27;", "'"))
        self.assertIn("Terms not re-confirmed", v)
        self.assertNotRegex(v, r"[Ee]nded on")

    def test_a_publish_after_midnight_with_no_new_read_says_ended(self):
        """1 Jan 2027, 02:29 IST: the data was read on 31 Dec, the offers ended at midnight and left the data before the build."""
        now = {**on("2026-12-31", HSBC), "ended_by": "2027-01-01"}
        out, *_ = self.build(now, name="late203", history={"2026-11-25": FIX, "2026-12-31": on("2026-12-31")})
        for p in ("/bank/hsbc/", "/card/hsbc-premier/", "/offer/hsbc-premier-bms-bogo/"):
            v = vis(read(out, p))
            self.assertIn("ended on 31 Dec 2026", v, p)
            self.assertNotIn("re-confirm", v, p)

    def test_a_yes_stops_being_a_yes_when_its_last_offer_ends(self):
        """The page is static between publishes: the word itself carries the day, and only when every offer has one."""
        out, *_ = self.build(name="until203")
        t = read(out, "/bank/hsbc/")
        self.assertIn('<strong data-until="2026-12-31">Yes.</strong>', t)
        self.assertEqual(t.count(g.UNTIL_JS), 1)
        t = read(out, "/bank/axis/")                 # offers with no end date: nothing to count down to
        self.assertNotIn("data-until", t)

    def test_bank_page_leaves_the_index_after_90_days(self):
        self.assertNotIn("noindex", read(self.ended("2027-03-31"), "/bank/hsbc/"))
        out = self.ended("2027-04-01")
        self.assertIn('content="noindex,follow"', read(out, "/bank/hsbc/"))
        self.assertNotIn("/bank/hsbc/<", (out / "sitemap.xml").read_text())

    def test_a_bank_with_one_offer_left_keeps_its_live_page(self):
        keep = sorted(HSBC)[-1]
        now = on("2026-11-27", HSBC - {keep})
        out, *_ = self.build(now, name="one203", history={"2026-11-25": FIX, "2026-11-27": now})
        self.assertNotIn('class="gone-badge"', read(out, "/bank/hsbc/"))

    def test_nothing_gone_nothing_new(self):
        out, *_ = self.build(name="none203")
        for p in list((out / "bank").rglob("index.html")) + list((out / "card").rglob("index.html")):
            self.assertNotIn("gone-badge", p.read_text(encoding="utf-8"), str(p))


from test_redesign_r1 import Browser  # noqa: E402


class GoneLayout(Browser):
    def test_yes_turns_at_midnight_in_india(self):
        out, *_ = self.build(name="untiljs")
        at = [int(g._dt(x).timestamp() * 1000) for x in ("2026-12-31T23:59:00+05:30", "2027-01-01T00:01:00+05:30")]
        body = """var T=%s,r=[],k=0;function one(){if(k==T.length)return done({r:r});load('/bank/hsbc/?fdfs_now='+T[k++],390,function(f,d){
r.push(d.querySelector('.s-a strong').textContent);one()})}one();""" % at
        self.assertEqual(self.run_js(out, body, budget=9000)["r"], ["Yes.", "Not any more."])

    def test_gone_pages_never_scroll_sideways(self):
        now = on("2027-01-02", HSBC)
        out, *_ = self.build(now, name="gonelay", history={"2026-11-25": FIX, "2027-01-02": now})
        paths, widths = ["/bank/hsbc/", "/card/hsbc-premier/", "/offer/hsbc-premier-bms-bogo/"], [320, 360, 390, 768, 1280]
        ms = int(g._dt(now["generated_at"]).timestamp() * 1000)
        body = """var P=%s,W=%s,r=[],k=0,J=[];P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0]+'?fdfs_now=%d',x[1],function(f,d){var s=scroll(d);
r.push([x[0],x[1],s[0]<=s[1]]);one()})}one();""" % (json.dumps(paths), widths, ms)
        res = self.run_js(out, body, budget=20000)
        self.assertEqual(len(res["r"]), len(paths) * len(widths))
        for p, w, ok in res["r"]:
            self.assertTrue(ok, (p, w))


if __name__ == "__main__":
    unittest.main()
