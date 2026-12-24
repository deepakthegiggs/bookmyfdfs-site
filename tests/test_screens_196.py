"""Decision 196 (7 Dec 2026): premium screens by city under /screens/, from data/screens.json. Every screen names the
report that says the cinema has the format; no booking app or chain site is ever a source; the pages are in the
sitemap, llms.txt and search, and linked from the footer and the bank/app pages."""
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
import screens_pages as S  # noqa: E402
from test_generator import Base  # noqa: E402

DATA = json.loads((ROOT / "data/screens.json").read_text(encoding="utf-8"))


def ld(t):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', t, re.S).group(1))["@graph"]


class Data(unittest.TestCase):
    def test_every_screen_has_a_real_source(self):
        for r in DATA["screens"]:
            self.assertTrue(r["src"], r["cinema"])
            for k in r["src"]:
                s = DATA["sources"][k]
                self.assertRegex(s["url"], r"^https?://[^/]+\.[a-z]+")
                self.assertTrue(s["name"].strip())
            self.assertIn(r["format"], S.FMT)
            self.assertIn(r["status"], ("open", "reported", "upcoming", "closed"))
            if r["status"] == "upcoming":
                self.assertRegex(r["opens_on"] or "", r"^\d{4}-\d\d-\d\d$", r["cinema"])

    def test_no_source_is_a_site_we_never_read(self):
        for k, s in DATA["sources"].items():
            for b in S.BLOCKED_HOSTS:
                self.assertNotIn(b, s["url"].lower(), k)

    def test_load_refuses_a_booking_site_source(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "data").mkdir()
        bad = json.loads(json.dumps(DATA))
        bad["sources"]["s1"]["url"] = "https://in.bookmyshow.com/x"
        (tmp / "data/screens.json").write_text(json.dumps(bad), encoding="utf-8")
        with self.assertRaises(SystemExit):
            S.load(tmp)

    def test_doomsday_is_not_imax_dune_is(self):
        f = {x["id"]: x for x in DATA["films"]}
        self.assertFalse(f["doomsday"]["imax_in_india"])
        self.assertTrue(f["dune3"]["imax_in_india"])
        self.assertIn("conflict", f["dune3"])   # the 17 vs 18 Dec reports are shown, not hidden


class Pages(Base):
    @classmethod
    def setUpClass(cls):
        cls._tmp = Path(tempfile.mkdtemp())
        b = Base()
        b.tmp = cls._tmp
        cls.out, cls.r, _ = b.build()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._tmp)

    def page(self, p):
        return (self.out / p.strip("/") / "index.html").read_text(encoding="utf-8")

    def test_hub_and_ten_cities(self):
        want = [S.HUB] + [S.path(c[0]) for c in S.CITIES]
        for p in want:
            self.assertIn(p, self.r["pages"])
        self.assertEqual(len(S.CITIES), 10)

    def test_every_screen_is_shown_with_its_report(self):
        covered = {c: s for s, _, cs, _ in S.CITIES for c in cs}
        for r in DATA["screens"]:
            t = self.page(S.path(covered[r["city"]]) if r["city"] in covered else S.HUB)
            self.assertIn(g.E(r["name"]), t, r["cinema"])
            for k in r["src"]:
                self.assertIn(g.E(DATA["sources"][k]["url"]), t, (r["cinema"], k))

    def test_infinity_vision_list_is_on_its_city_page(self):
        groups = {c: s for s, _, cs, _ in S.CITIES for c in cs}
        for c in DATA["infinity_vision"]["cinemas"]:
            self.assertIn(g.E(c["name"]), self.page(S.path(groups[c["city"]])), c)

    def test_answers_say_which_film_gets_imax(self):
        hub = self.page(S.HUB)
        self.assertIn("gave India&#x27;s IMAX screens to Dune: Part Three, not Avengers: Doomsday.", hub)
        hyd = self.page(S.path("hyderabad"))
        self.assertIn("AMB Victory Cinemas", re.search(r'<p class="s-a">(.*?)</p>', hyd).group(1))
        self.assertNotIn("0 IMAX", hyd)

    def test_structured_data(self):
        for s, *_ in S.CITIES:
            graph = ld(self.page(S.path(s)))
            types = {x["@type"] for x in graph}
            self.assertNotIn("FAQPage", types)   # the site's rule: no FAQPage padding
            lists = [x for x in graph if x["@type"] == "ItemList"]
            self.assertTrue(lists and all(i["item"]["@type"] == "MovieTheater" for i in lists[0]["itemListElement"]), s)

    def test_external_links_are_the_listed_sources(self):
        urls = {s["url"] for s in DATA["sources"].values()}
        for p in [S.HUB] + [S.path(c[0]) for c in S.CITIES]:
            main = self.page(p).split('<main id="main">')[1].split("</main>")[0]
            for u in re.findall(r'href="(https?://[^"]+)"', main):
                self.assertIn(g.html.unescape(u), urls, p)

    def test_two_ticket_maths_uses_checked_caps(self):
        t = self.page(S.path("mumbai"))
        caps = [int(x) for x in re.findall(r'data-cap="(\d+)"', t)]
        self.assertTrue(caps)
        self.assertTrue(all(c > 0 for c in caps))
        self.assertNotRegex(g.re.sub(r"<script.*?</script>", "", t, flags=re.S), g.BANNED)

    def test_discovery(self):
        sm = (self.out / "sitemap.xml").read_text()
        llms = (self.out / "llms.txt").read_text()
        idx = json.loads((self.out / "search.json").read_text())
        for p in [S.HUB] + [S.path(c[0]) for c in S.CITIES]:
            self.assertIn(f"https://bookmyfdfs.in{p}</loc>", sm)
            self.assertIn(f"https://bookmyfdfs.in{p})", llms)
            self.assertIn(p, {x["u"] for x in idx["items"]})

    def test_linked_from_footer_and_bank_pages(self):
        self.assertIn('href="/screens/"', (self.out / "index.html").read_text())
        bank = next(p for p in self.r["pages"] if p.startswith("/bank/") and p.count("/") == 3)
        self.assertIn("IMAX and premium screens by city", self.page(bank))

    # India first, made personal (16 Dec 2026)
    def test_city_page_remembers_the_city(self):
        t = self.page(S.path("pune"))
        self.assertIn("fdfs.city.v1", t)
        self.assertIn('data-mycity="pune"', t)
        hub = self.page(S.HUB)
        self.assertIn('data-city="pune"', hub)
        self.assertIn("fdfs.city.v1", hub)

    def test_offers_follow_saved_cards(self):
        t = self.page(S.path("mumbai"))
        self.assertIn("data-offers", t)
        self.assertIn("fdfs.cards.v1", t)
        self.assertIn(S.CARDS_JSON, t)
        self.assertLessEqual(t.count("<li data-cap="), 6)   # the page itself lists the three biggest caps per app
        rows = json.loads((self.out / S.CARDS_JSON.strip("/")).read_text())
        self.assertGreaterEqual(len(rows), t.count("<li data-cap="))
        for r in rows:
            self.assertGreater(r["c"], 0)
            self.assertTrue(r["u"].startswith("/offer/") and r["w"] and r["t"].startswith(": "))
            self.assertTrue(all(p.startswith(r["b"] + ":") for p in r["p"]), r)
            self.assertNotRegex(r["w"] + r["t"], g.BANNED)

    def test_page_script_budget_and_privacy(self):
        js = S.page_js()
        self.assertLessEqual(len(gzip.compress(js.encode())), 1024)
        self.assertNotRegex(js, r"XMLHttpRequest|sendBeacon|WebSocket|document\.cookie|location\.(href|search)\s*=")
        self.assertEqual(re.findall(r"fetch\('([^']+)'", js), [S.CARDS_JSON])   # its own file, same site, nothing sent
        for m in re.finditer(r"localStorage\.\w+", js):
            self.assertGreater(js[:m.start()].rfind("try{"), js[:m.start()].rfind("}catch"))
        if shutil.which("node"):
            f = self._tmp / "screens.js"
            f.write_text(js + "\n" + S.HUB_JS)
            r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_language_line_per_city(self):
        self.assertIn("In Tamil, only Avengers: Doomsday is out", self.page(S.path("chennai")))
        self.assertIn("In Telugu, only Avengers: Doomsday is out", self.page(S.path("hyderabad")))
        self.assertIn("Both films have Hindi shows.", self.page(S.path("delhi-ncr")))
        self.assertIn("We found no report of a Bengali version", self.page(S.path("kolkata")))

    def test_footer_link_follows_the_saved_city(self):
        t = (self.out / "index.html").read_text()
        self.assertIn('data-scr="IMAX and premium screens in "', t)
        self.assertIn("a[data-scr]", t)

    def test_regional_sources_back_their_screens(self):
        names = {k: DATA["sources"][k]["name"] for k in ("s72", "s73", "s74", "s75")}
        self.assertEqual(set(names.values()) >= {"Telangana Today", "Deccan Herald"}, True)
        used = {k for r in DATA["screens"] for k in r["src"]}
        self.assertTrue(set(names) <= used)


if __name__ == "__main__":
    unittest.main()
