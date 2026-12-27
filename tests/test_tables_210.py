"""Decision 210 (27 Dec 2026): on a wide desktop the short facts in an offer table stay on one line. "2nd ticket free" broke
over three lines, and "up to ₹250" and "31 Dec 2026" over two, on every bank, app and weekday page, while the longer
columns beside them had room."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))

import fdfs_site as g  # noqa: E402
import test_accuracy_s1 as s1  # noqa: E402
import test_redesign_r1 as r1  # noqa: E402
from test_pages_p2 import Base  # noqa: E402


class TableCss(unittest.TestCase):
    def test_only_where_seven_columns_fit(self):
        css = (ROOT / "gen/site.css").read_text(encoding="utf-8")
        rule = re.search(r"@media \(min-width:1200px\)\{\.tbl td\[data-l=Benefit\].*", css).group(0)
        for col in ("Benefit", "Cap", "Ends"):
            self.assertIn(f".tbl td[data-l={col}]{{min-width:", rule)


@unittest.skipUnless(g.chrome_path(), "no headless Chrome here")
class TableLayout(Base):
    run_js = r1.Browser.run_js

    def test_short_cells_are_one_line_and_tables_fit(self):
        out, r, *_ = self.build(s1.LIVE, name="tbl210")
        pages = [p for p in ("/bank/hsbc/", "/bank/dbs/", "/bookmyshow-offers/", "/best-card-for-movie-tickets/", "/offers-on/saturday/",
                             "/this-week/") if p in r["pages"]]
        self.assertGreaterEqual(len(pages), 4, r["pages"])
        body = """var P=%s,W=[900,1024,1200,1280],r=[],k=0,J=[];P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0],x[1],function(f,d){var s=scroll(d);
r.push({p:x[0],w:x[1],ok:s[0]<=s[1],over:[].filter.call(d.querySelectorAll('.tbl-wrap'),function(e){return e.scrollWidth>e.clientWidth+1}).length,
two:[].filter.call(d.querySelectorAll('.tbl td[data-l=Benefit]>span,.tbl td[data-l=Cap]>span,.tbl td[data-l=Ends]>span'),function(e){
return /^(2nd ticket free|\\d+%% off|up to ₹[\\d,]+|\\d+ [A-Z][a-z]+ \\d{4})$/.test(e.textContent.trim())&&e.getClientRects().length>1})
.map(function(e){return e.textContent})});one()})}one();""" % __import__("json").dumps(pages)
        res = self.run_js(out, body, budget=30000)
        self.assertEqual(len(res["r"]), 4 * len(pages))
        for x in res["r"]:
            self.assertTrue(x["ok"], x)
            if x["w"] >= 1200:
                self.assertEqual(x["over"], 0, x)
                self.assertEqual(x["two"], [], x)


if __name__ == "__main__":
    unittest.main()
