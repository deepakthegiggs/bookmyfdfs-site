"""Decision 217: find my card. Every card a bank lists gets an answer, including a dated "no movie ticket offer"."""
import copy
import html
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

C = g.CARDS
DATA = json.loads((ROOT / "data/cards.json").read_text(encoding="utf-8"))
CFG = json.loads((ROOT / "data/site.json").read_text(encoding="utf-8"))


def offer(**k):
    base = {"id": "x", "issuer": "HDFC Bank", "category": "card", "kind": "bogo", "platform": "bms", "instrument": "credit",
            "card_variants": ["Infinia"], "variants_scope": "listed", "value": {"max_off": 250}, "cap_text": "up to ₹250",
            "checked_at": "2026-12-30T00:30:00+05:30", "source_url": "https://www.hdfc.bank.in/x", "quotes": {}}
    return g.norm({**base, **k})


def site(offers=()):
    s = g.Site(ROOT, CFG, g.datetime(2026, 12, 30, 9, tzinfo=g.IST), sorted({(o.slug, o.issuer) for o in offers}))
    s.cards_list = DATA
    return s


def bank(bid):
    return next(b for b in DATA["banks"] if b["id"] == bid)


def card(bid, name, side="credit"):
    return next(c for c in bank(bid)["cards"] if c["n"] == name and c["s"] == side)


T = date(2026, 12, 30)


class Data(unittest.TestCase):
    def test_loads_and_names_no_ticketing_site(self):
        self.assertEqual(C.load(ROOT)["v"], 1)
        for b in DATA["banks"]:
            for c in b["cards"]:
                self.assertNotRegex(g.urlparse(c.get("u", "")).hostname or "", r"bookmyshow|district\.in|pvrcinemas|pvrinox|inoxmovies|paytm")

    def test_a_no_needs_a_page_and_a_date(self):
        for bad in ({"n": "A", "s": "credit", "none": "2026-12-29"}, {"n": "A", "s": "credit", "none": "yes", "u": "https://b.in/"}):
            d = {"v": 1, "banks": [{"id": "b", "name": "B", "short": "B", "issuers": ["B"], "cards": [bad]}]}
            with tempfile.TemporaryDirectory() as t:
                (Path(t) / "data").mkdir()
                (Path(t) / "data/cards.json").write_text(json.dumps(d))
                with self.assertRaises(SystemExit):
                    C.load(Path(t))

    def test_no_file_no_pages(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(C.load(Path(t)))
        self.assertEqual(C.pages(site(), None, [], T), [])
        self.assertEqual(C.llms_lines("", site(), None, [], T), "")


class Answers(unittest.TestCase):
    def test_infinia_says_no_with_the_date_and_the_vouchers(self):
        a = C.answer(site(), bank("hdfc-bank"), card("hdfc-bank", "Infinia Metal Edition"), [], T)
        self.assertEqual(a["state"], "none")
        self.assertIn("No movie ticket offer on the bank's page for this card, read 29 Dec 2026", a["text"])
        self.assertIn("PVR (10% off and 5X reward points)", a["text"])
        self.assertEqual(a["u"], "/cards/hdfc-bank/infinia/")

    def test_vouchers_go_after_their_last_day(self):
        a = C.answer(site(), bank("hdfc-bank"), card("hdfc-bank", "Infinia Metal Edition"), [], date(2027, 2, 1))
        self.assertNotIn("voucher", a["text"])

    def test_a_checked_offer_wins(self):
        o = offer()
        a = C.answer(site([o]), bank("hdfc-bank"), card("hdfc-bank", "Infinia Metal Edition"), [o], T)
        self.assertEqual(a["state"], "checked")
        self.assertIn("2nd ticket free, up to ₹250 on BookMyShow", a["text"])

    def test_names_match_whole_never_in_part(self):
        o = offer(card_variants=["Regalia"])
        s, b = site([o]), bank("hdfc-bank")
        self.assertEqual(C.answer(s, b, card("hdfc-bank", "Regalia"), [o], T)["state"], "checked")
        for n in ("Regalia Gold", "Regalia First", "Regalia Activ"):
            self.assertNotEqual(C.answer(s, b, card("hdfc-bank", n), [o], T)["state"], "checked", n)

    def test_debit_and_credit_are_two_cards(self):
        o = offer(card_variants=["Millennia"], instrument="debit")
        s, b = site([o]), bank("hdfc-bank")
        self.assertEqual(C.answer(s, b, card("hdfc-bank", "Millennia", "debit"), [o], T)["state"], "checked")
        self.assertNotEqual(C.answer(s, b, card("hdfc-bank", "Millennia"), [o], T)["state"], "checked")

    def test_every_card_and_select_cards(self):
        every, some = offer(card_variants=[], variants_scope="all"), offer(card_variants=[], variants_scope="unstated")
        s, b, c = site([every]), bank("hdfc-bank"), card("hdfc-bank", "Infinia Metal Edition")
        self.assertIn("covers every HDFC credit card", C.answer(s, b, c, [every], T)["text"])
        a = C.answer(s, b, c, [some], T)
        self.assertEqual(a["state"], "none")
        self.assertIn("select credit cards and doesn't list which", a["text"])

    def test_live_events_offers_are_not_movie_offers(self):
        o = offer(card_variants=[], variants_scope="all", category="events")
        self.assertEqual(C.answer(site([o]), bank("hdfc-bank"), card("hdfc-bank", "Infinia Metal Edition"), [o], T)["state"], "none")

    def test_spotted_has_no_numbers_and_unread_is_never_none(self):
        s = site()
        for b in DATA["banks"]:
            for c in b["cards"]:
                a = C.answer(s, b, c, [], T)
                if a["state"] == "spotted":
                    self.assertNotIn("₹", a["text"])
                    self.assertIn("haven't confirmed", a["text"])
                if not ({"none", "points", "seen"} & set(c)):
                    self.assertTrue(a["text"].startswith("Not checked yet."), (b["id"], c["n"]))

    def test_a_card_the_list_misses_is_added_from_its_offer(self):
        o = offer(card_variants=["Brand New"])
        self.assertIn("Brand New", [c["n"] for c, _ in C.bank_rows(site([o]), bank("hdfc-bank"), [o], T)])


class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.out = t / "out"
        g.build(ROOT / "data/offers.json", ROOT / "data/history", cls.out, t / "s.json", ROOT / "data/site.json")
        cls.idx = json.loads((cls.out / "cards/index.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, p):
        return (self.out / p.strip("/") / "index.html").read_text(encoding="utf-8")

    def test_every_listed_card_is_on_its_banks_page_and_in_the_search(self):
        found = {(self.idx["b"][x[0]][0], x[4]) for x in self.idx["c"]}
        n = 0
        for b in DATA["banks"]:
            t = self.read(C.bank_path(b["id"]))
            for c in b["cards"]:
                self.assertIn(f'id="{C.anchor(c)}"', t, (b["id"], c["n"]))
                n += 1
        self.assertGreaterEqual(len(self.idx["c"]), n)
        self.assertIn(("hdfc-bank", "/cards/hdfc-bank/infinia/"), found)

    def test_search_results_point_at_pages_that_exist(self):
        ids: dict = {}
        for x in self.idx["c"]:
            p, _, h = x[4].partition("#")
            if p not in ids:
                self.assertTrue((self.out / p.strip("/") / "index.html").exists(), p)
                ids[p] = self.read(p)
            if h:
                self.assertIn(f'id="{h}"', ids[p], x[4])
        for x in self.idx["b"]:
            self.assertTrue((self.out / x[3].strip("/") / "index.html").exists(), x)

    def test_infinia_page(self):
        t = html.unescape(self.read("/cards/hdfc-bank/infinia/"))
        self.assertIn("read 29 Dec 2026, has no movie ticket offer", re.sub(r"<[^>]+>", "", t))
        self.assertNotIn("16.5%", t)   # the bank's own total doesn't add up: quote the parts only
        self.assertNotIn("FAQPage", t)

    def test_box_on_home_bank_and_hub(self):
        self.assertIn('data-fc="q"', self.read("/"))
        self.assertIn('data-bank="hdfc-bank"', self.read("/bank/hdfc-bank/"))
        for p in ("/", "/bank/hdfc-bank/", C.HUB, "/cards/hdfc-bank/"):
            self.assertIn('src="/assets/cards.js?v=', self.read(p), p)
            self.assertIn(f'href="{C.HUB}"', self.read(p), p)

    def test_discovery(self):
        for f in ("sitemap.xml", "llms.txt"):
            t = (self.out / f).read_text(encoding="utf-8")
            for p in (C.HUB, "/cards/hdfc-bank/", "/cards/hdfc-bank/infinia/"):
                self.assertIn(p, t, f)
        s = json.loads((self.out / "search.json").read_text(encoding="utf-8"))["items"]
        self.assertTrue(any("Infinia" in x["t"] and x["u"] == "/cards/hdfc-bank/infinia/" for x in s))

    def test_an_issuer_named_card_never_reads_card_card(self):
        self.assertEqual([C.bank_cards("SBI Card"), C.bank_cards("SBI Card", 1), C.bank_cards("HDFC Bank")],
                         ["SBI Cards", "SBI Card", "HDFC Bank cards"])
        for p in self.out.rglob("index.html"):
            self.assertNotRegex(p.read_text(encoding="utf-8"), r"(?:SBI Card|BOBCARD) cards?\b", str(p))
        self.assertIn("Does your SBI Card have a movie ticket offer?", html.unescape(self.read("cards/sbi-card")))
        self.assertIn("Find your BOBCARD credit card", self.read("cards/bobcard"))

    def test_changes_say_what_changed_in_plain_words(self):
        o = offer(valid_to="2026-12-31", card_variants=["Infinia"])
        self.assertEqual(g.changed_words(o, ["min_tickets", "valid_to"]), "minimum tickets and end date (31 Dec 2026)")
        self.assertEqual(g.changed_words(offer(), ["valid_to", "card_variants", "variants_scope"]), "end date (none stated now) and cards")

    def test_script_and_index_stay_small(self):
        import gzip
        self.assertLess(len(gzip.compress((self.out / "assets/cards.js").read_bytes())), 2048)
        self.assertLess(len(gzip.compress((self.out / "cards/index.json").read_bytes())), 24 * 1024)


if __name__ == "__main__":
    unittest.main()
