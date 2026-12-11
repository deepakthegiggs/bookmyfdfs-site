"""Decision 190 (growth agent, 11 Dec 2026): an offer card's action row never squeezes.

The row holds Details, Terms & history, WhatsApp and Share/Copy link. It was forced onto one line
(`flex-wrap:nowrap` with shrinkable items), so on a narrow card (the 3-column grid at 1280 px, phones) the items shrank
below their text: "Details" ran into "Terms & history", which broke over three lines. Now nothing shrinks; the two share
controls stay together and move to their own line when the card is too narrow."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_redesign_r1 import NOW, VERIFIED, Browser, R1  # noqa: E402


class Static(R1):
    def test_share_controls_sit_together_at_the_end_of_the_row(self):
        t = (self.site() / "index.html").read_text()
        for oid in VERIFIED:
            act = re.search(r'<div class="o-act">.*?</div>\s*</article>', self.card(t, oid), re.S).group(0)
            shr = re.search(r'<span class="o-shr">(.*?)</span></div>\s*</article>', act, re.S)
            self.assertIsNotNone(shr, oid)
            self.assertIn("wa.me/?text=", shr.group(1))
            self.assertIn('class="share js-only"', shr.group(1))
            self.assertLess(act.index('class="o-page"'), act.index('class="o-shr"'))

    def test_the_row_may_wrap_and_nothing_in_it_shrinks(self):
        css = (ROOT / "gen/site.css").read_text()
        self.assertNotIn(".offer .o-act{flex-wrap:nowrap", css)
        self.assertIn(".offer .o-act>*{flex:none}", css)


class Layout(Browser):
    W = (320, 360, 390, 768, 1080, 1280)
    # Details' chevron is a rotated square, so the summary's scroll width is 2 px over its box at every width; a
    # squeezed item (the bug this guards) is tens of pixels short, so 4 px of slack keeps the test on the real failure.

    def test_no_action_overlaps_another_or_breaks_over_lines(self):
        out = self.site()
        res = self.run_js(out, """var r=[],J=[],P=['/','/bank/hsbc/'],W=%s;
P.forEach(function(p){W.forEach(function(w){J.push([p,w])})});var k=0;
function one(){if(k==J.length)return done({r:r});var j=J[k++];load(j[0]+'?fdfs_now=%d',j[1],function(f,d){
var bad=[],n=0;[].forEach.call(d.querySelectorAll('.offer .o-act'),function(a){if(a.offsetParent===null)return;n++;
var kids=[a.querySelector('.o-terms summary'),a.querySelector('.o-page'),a.querySelector('.o-shr')].filter(function(e){return e&&e.offsetParent!==null});
var R=kids.map(function(e){return e.getBoundingClientRect()});
kids.forEach(function(e,i){if(e.scrollWidth>e.clientWidth+4)bad.push(['overflow',e.className||e.tagName,e.scrollWidth,e.clientWidth]);
if(R[i].height>50)bad.push(['lines',e.className||e.tagName,Math.round(R[i].height)]);
for(var m=i+1;m<R.length;m++){var A=R[i],B=R[m];if(A.left<B.right-1&&B.left<A.right-1&&A.top<B.bottom-1&&B.top<A.bottom-1)bad.push(['overlap',i,m])}});
var ab=a.getBoundingClientRect();R.forEach(function(b){if(b.right>ab.right+1)bad.push(['past card',Math.round(b.right),Math.round(ab.right)])})});
r.push({p:j[0],w:j[1],n:n,bad:bad.slice(0,6)});one()},1200)}one();""" % (list(self.W), NOW), budget=30000)
        for x in res["r"]:
            self.assertGreater(x["n"], 0, x)
            self.assertEqual(x["bad"], [], x)


if __name__ == "__main__":
    unittest.main()
