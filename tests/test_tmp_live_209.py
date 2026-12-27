"""Throwaway: live data moved to 28 Dec, measured in Chrome. Never merged to site-src."""
import copy, json, sys, unittest
from datetime import datetime, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_tables_210 as t
D = json.loads((ROOT / "data/offers.json").read_text())
mv = lambda s: (datetime.fromisoformat(s) + timedelta(days=1)).isoformat()
M = copy.deepcopy(D); M["generated_at"] = mv(D["generated_at"])
for o in M["offers"]:
    o["checked_at"] = mv(o["checked_at"]); o["checked_on"] = o["checked_at"][:10]


class Live(t.TableLayout):
    test_short_cells_are_one_line_and_tables_fit = None

    def go(self, data, name):
        out, r, *_ = self.build(data, name=name)
        P = ["/", "/bank/hsbc/", "/bank/dbs/", "/bank/rbl-bank/", "/bookmyshow-offers/", "/district-offers/", "/best-card-for-movie-tickets/", "/offers-on/friday/", "/this-week/", "/card/dbs-vantage/", "/offer/dbs-vantage-bms-50pct/"]
        body = """var P=%s,W=[320,360,390,768,900,1024,1200,1280],r=[],k=0,J=[];P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});
function one(){if(k==J.length)return done({r:r});var x=J[k++];load(x[0],x[1],function(f,d){var s=scroll(d),W=d.documentElement.clientWidth;
r.push({p:x[0],w:x[1],s:s,over:[].map.call(d.querySelectorAll('.tbl-wrap'),function(e){return e.scrollWidth-e.clientWidth}),
out:[].filter.call(d.querySelectorAll('.chips li,.offer li,.s-a,.o-chips li'),function(e){var b=e.getBoundingClientRect();return b.width&&b.right>W+1}).map(function(e){return e.textContent}).slice(0,4),
two:[].filter.call(d.querySelectorAll('.tbl td[data-l=Benefit]>span,.tbl td[data-l=Cap]>span,.tbl td[data-l=Ends]>span'),function(e){return /^(2nd ticket free|\\d+%% off|up to ₹[\\d,]+|\\d+ [A-Z][a-z]+ \\d{4})$/.test(e.textContent.trim())&&e.getClientRects().length>1}).map(function(e){return e.textContent}).slice(0,4)});one()})}one();""" % json.dumps(P)
        res = self.run_js(out, body, budget=90000)
        bad = [x for x in res["r"] if x["s"][0] > x["s"][1] or x["out"] or (x["w"] >= 900 and any(v > 1 for v in x["over"])) or (x["w"] >= 1200 and x["two"])]
        self.assertEqual(len(res["r"]), 8 * len(P))
        self.assertEqual(bad, [], json.dumps(bad, ensure_ascii=False, indent=1))

    def test_28dec(self):
        self.go(M, "tmp28")

    def test_today(self):
        self.go(D, "tmp27")


if __name__ == "__main__":
    unittest.main()
