"""Decision 206 (25 Dec 2026): a bank page's "Which cards?" list names each single-card offer once, as a link in one group per
app, instead of a line each ("listed in the terms" fifteen times on the ICICI page). A report cited for two facts is linked once."""
import html
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))

import fdfs_site as g  # noqa: E402
import screens_pages as sp  # noqa: E402
import test_redesign_r1 as r1  # noqa: E402
from test_pages_p2 import Base  # noqa: E402

LIVE = json.loads((ROOT / "data/offers.json").read_text(encoding="utf-8"))


def section(page: str) -> str:
    return re.search(r'<div class="which">.*?</section>', page, re.S).group(0)


class WhichCards(Base):
    def pages(self):
        out, *_ = self.build(LIVE, name="which")
        return out, {p.parent.name: p.read_text(encoding="utf-8") for p in out.glob("bank/*/index.html")
                     if '<div class="which">' in p.read_text(encoding="utf-8")}

    def test_every_named_card_is_still_there_once(self):
        out, pages = self.pages()
        self.assertTrue(pages)
        for slug, t in pages.items():
            links = re.findall(r'href="(/card/[^"]+)"', section(t))
            self.assertEqual(len(links), len(set(links)), slug)
            for u in links:
                self.assertTrue((out / u.strip("/") / "index.html").exists(), u)
        # every card page this bank's offers lead to is linked from the section
        for card in out.glob("card/*/index.html"):
            c = card.read_text(encoding="utf-8")
            if 'content="noindex' in c:
                continue
            banks = [s for s in pages if f'href="/card/{card.parent.name}/"' in section(pages[s])]
            self.assertEqual(len(banks), 1, card.parent.name)

    def test_no_run_of_near_identical_lines(self):
        _, pages = self.pages()
        for slug, t in pages.items():
            sec = section(t)
            solo = [x for x in re.findall(r"<li>(.*?)</li>", sec, re.S)
                    if re.search(r": listed in the terms: [^,.]+\. Card page:", html.unescape(x))]
            apps = [re.sub(r"<[^>]+>", "", x).split(":")[0] for x in solo]
            for a in set(apps):
                self.assertLess(apps.count(a), 3, (slug, a))
            for n, block in re.findall(r"<p>[^<]*?: (\d+) cards with an offer of their own, named in the terms\.</p></div>"
                                       r'<ul class="links">(.*?)</ul>', sec, re.S):
                self.assertEqual(int(n), block.count("<li>"), slug)
                self.assertGreaterEqual(int(n), 3, slug)


class CiteOnce(unittest.TestCase):
    D = {"sources": {"a": {"name": "Paper", "url": "https://paper.example/x", "date": "2026-03-13"},
                     "b": {"name": "Paper", "url": "https://paper.example/x", "date": "2026-03-13"},
                     "c": {"name": "Other", "url": "https://other.example/y", "date": None}}}

    def test_one_report_is_linked_once_in_order(self):
        t = sp.cite(self.D, ["a", "b", "c"])
        self.assertEqual(re.findall(r'href="([^"]+)"', t), ["https://paper.example/x", "https://other.example/y"])
        self.assertEqual(sp.cite(self.D, "a").count("<a "), 1)


@unittest.skipUnless(g.chrome_path(), "no headless Chrome here")
class WhichLayout(Base):
    run_js = r1.Browser.run_js

    def test_no_overflow(self):
        out, *_ = self.build(LIVE, name="whichl")
        paths = [f"/bank/{p.parent.name}/" for p in sorted(out.glob("bank/*/index.html"))
                 if '<ul class="links"><li><a href="/card/' in p.read_text(encoding="utf-8")][:4]
        if not paths:
            self.skipTest("no bank has 3 single-card offers today")
        body = "var P=" + json.dumps(paths) + """,W=[320,360,390,768,1280],r=[],k=0,J=[];
P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0],x[1],function(f,d){var s=scroll(d);
r.push({p:x[0],w:x[1],ok:s[0]<=s[1]});one()})}one();"""
        res = self.run_js(out, body, budget=20000)
        self.assertEqual(len(res["r"]), len(paths) * 5)
        for x in res["r"]:
            self.assertTrue(x["ok"], x)


if __name__ == "__main__":
    unittest.main()
