"""Decision 178 (growth agent, 30 Nov 2026): banks are named as people search for them ("ICICI Bank", "AU Bank");
a bank page's answer names its top 3 offers and points to the table for the rest; a filter chip with only
Spotted leads behind it reads "4 spotted", not "0 + 4 spotted"."""
import copy
import html
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_generator import FIX, Base  # noqa: E402


def page(out: Path, path: str) -> str:
    return (out / path / "index.html").read_text()


def clone(base: dict, i: int, issuer: str, cap: int) -> dict:
    o = copy.deepcopy(base)
    o.update(id=f"{issuer.lower().replace(' ', '-')}-card{i}-bms-bogo", issuer=issuer, display_name=f"Card{i}",
             card_variants=[f"Card{i}"], variants_scope="listed", code=None, cap_text=f"up to ₹{cap}")
    if isinstance(o.get("value"), dict) and "max" in o["value"]:
        o["value"]["max"] = cap
    o["per_txn_cap"] = cap
    return o


def hsbc_premier(fx: dict) -> dict:
    return next(o for o in fx["offers"] if o["id"] == "hsbc-premier-bms-bogo")


class BankNames(unittest.TestCase):
    def test_search_names(self):
        site = g.Site.__new__(g.Site)
        site.cfg = {"issuer_names": {"Axis": "Axis Bank"}}
        for issuer, want in [("ICICI", "ICICI Bank"), ("AU", "AU Bank"), ("IndusInd", "IndusInd Bank"),
                             ("IDFC FIRST", "IDFC FIRST Bank"), ("DBS", "DBS Bank"), ("Bandhan", "Bandhan Bank"),
                             ("Axis", "Axis Bank"), ("HDFC Bank", "HDFC Bank"), ("SBI Card", "SBI Card"), ("HSBC", "HSBC"),
                             ("Visa", "Visa")]:
            self.assertEqual(site.bank_name(issuer), want, issuer)

    def test_config_wins(self):
        site = g.Site.__new__(g.Site)
        site.cfg = {"issuer_names": {"ICICI": "ICICI Bank Ltd"}}
        self.assertEqual(site.bank_name("ICICI"), "ICICI Bank Ltd")


class BankPage(Base):
    def test_title_and_h1_use_the_search_name(self):
        out, _, _ = self.build(name="ii178")
        p = page(out, "bank/indusind")
        t = html.unescape(re.search(r"<title>(.*?)</title>", p).group(1))
        self.assertTrue(t.startswith("IndusInd Bank "), t)
        self.assertIn(">Does IndusInd Bank have a", p)

    def test_answer_names_the_top_three_then_points_below(self):
        fx = copy.deepcopy(FIX)
        base = hsbc_premier(fx)
        fx["offers"] += [clone(base, i, "ICICI", 100 * (i + 1)) for i in range(6)]
        out, _, _ = self.build(fx, name="icici178")
        p = page(out, "bank/icici")
        ans = html.unescape(re.search(r'class="s-a">(.*?)</p>', p, re.S).group(1))
        self.assertIn("6 movie offers", ans)
        self.assertIn("and 3 more, listed below", ans)
        self.assertEqual(ans.count("gets the 2nd ticket free"), 3, ans)
        for i in range(6):                                           # the table and cards still list every offer
            self.assertIn(f'id="icici-card{i}-bms-bogo"', p)

    def test_four_offers_are_all_named(self):
        fx = copy.deepcopy(FIX)
        base = hsbc_premier(fx)
        fx["offers"] += [clone(base, i, "ICICI", 100 * (i + 1)) for i in range(4)]
        out, _, _ = self.build(fx, name="icici4")
        ans = re.search(r'class="s-a">(.*?)</p>', page(out, "bank/icici"), re.S).group(1)
        self.assertNotIn("more, listed below", ans)


class SpottedOnlyChip(unittest.TestCase):
    def test_static_chip_and_script(self):
        src = (ROOT / "gen/fdfs_site.py").read_text()
        self.assertIn('<span class="n"{" hidden" if not n and ns else ""}>', src)
        js = (ROOT / "gen/home.js").read_text()
        self.assertIn("$('.n', l).hidden = !c[0] && !!c[1];", js)
        css = (ROOT / "gen/site.css").read_text()
        self.assertIn(".chip .n[hidden]{display:none}", css.replace(".chip .ns[hidden],", ""))
        # the "Book on" tabs hide the spotted count; a tab with only spotted leads shows it, or it would read as empty
        self.assertIn(".frow.tabs .n[hidden]+.ns:not([hidden]){display:inline}", css)


if __name__ == "__main__":
    unittest.main()
