"""Decision 205 (24 Dec 2026): from 900 px up, the footer's link groups each take a full row. They sat in a two-column grid
whose first column grew with the guides row, which left the site links and the bank links a strip about 90 px wide, one word
to a line, on every page. Found on the live calendar at 1280 px."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))

import fdfs_site as g  # noqa: E402
import test_redesign_r1 as r1  # noqa: E402
from test_pages_p2 import FIX, Base  # noqa: E402


class FooterCss(unittest.TestCase):
    def test_link_groups_span_the_grid(self):
        css = (ROOT / "gen/site.css").read_text(encoding="utf-8")
        rule = re.search(r"@media \(min-width:900px\)\{\.foot-in\{grid-template-columns:auto 1fr;.*?\n", css).group(0)
        self.assertIn(".foot-banks,.foot-legal{grid-column:1/-1}", rule)


@unittest.skipUnless(g.chrome_path(), "no headless Chrome here")
class FooterLayout(Base):
    run_js = r1.Browser.run_js

    def test_link_rows_are_wide_and_short_on_desktop(self):
        out, *_ = self.build(FIX, name="foot")
        body = """var P=['/','/calendar/','/bank/hsbc/'],W=[360,390,768,1280],r=[],k=0,J=[];
P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0],x[1],function(f,d){var s=scroll(d);
r.push({p:x[0],w:x[1],ok:s[0]<=s[1],n:[].map.call(d.querySelectorAll('.foot-nav'),function(n){var b=n.getBoundingClientRect();
return [n.getAttribute('aria-label'),b.width,b.height]})});one()})}one();"""
        res = self.run_js(out, body, budget=20000)
        self.assertEqual(len(res["r"]), 12)
        for x in res["r"]:
            self.assertTrue(x["ok"], x)
            self.assertGreaterEqual(len(x["n"]), 3, x)
            if x["w"] >= 1280:
                for label, w, h in x["n"]:
                    self.assertGreater(w, 500, x)
                    self.assertLess(h, 130, x)


if __name__ == "__main__":
    unittest.main()
