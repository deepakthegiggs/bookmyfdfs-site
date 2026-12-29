"""Decision 213 (29 Dec 2026, owner's ask to cover the most common searches): pages for two common searches that had
none (buy 1 get 1, debit card), and a coupon-code answer on the BookMyShow hub. Every row and count comes from offers
that pass our checks; a page exists only while it has rows."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_generator import FIX, Base  # noqa: E402

LIVE = json.loads((ROOT / "data/offers.json").read_text(encoding="utf-8"))   # the real export
CFG = json.loads((ROOT / "data/site.json").read_text(encoding="utf-8"))


def shown(payload: dict) -> tuple:
    p = Path(__file__).parent / "_tmp213.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    try:
        now, offers = g.load(p)
    finally:
        p.unlink()
    return now, [o for o in offers if g.publishable(o, now, CFG)[0]]


def table_ids(h: str) -> set:
    t = h[h.find("<table"):h.find("</table>")]
    return set(re.findall(r'href="/offer/([a-z0-9-]+)/"', t))


class Slices(Base):
    def check(self, payload, name):
        out, r, _ = self.build(payload, name=name)
        now, offers = shown(payload)
        fresh = [o for o in offers if o.is_movie and o.category != "membership" and g.freshness(o, now) == "fresh"]
        want = {g.BOGO_PATH: {g.offer_slug(o.id) for o in fresh if o.kind == "bogo"},
                g.DEBIT_PATH: {g.offer_slug(o.id) for o in fresh if o.instrument == "debit"}}
        sm, llms, home = ((out / f).read_text() for f in ("sitemap.xml", "llms.txt", "index.html"))
        for path, ids in want.items():
            f = out / path.strip("/") / "index.html"
            if not ids:
                self.assertFalse(f.exists(), f"{path} without rows is a doorway")
                self.assertNotIn(path, sm)
                continue
            h = f.read_text()
            self.assertEqual(table_ids(h), ids, path)
            self.assertIn(path, sm)
            self.assertIn(path, llms)
            self.assertIn(f'href="{path}"', home)
            self.assertNotIn('"FAQPage"', h)
            self.assertNotIn('"Product"', h)
        return out, offers

    def test_live(self):
        out, offers = self.check(LIVE, "live213")
        h = (out / "buy-1-get-1-movie-tickets/index.html").read_text()
        self.assertNotIn("and and", h)
        bms = [o for o in offers if o.is_movie and g.app_key(o.platform) == "bms"]
        hub = (out / "bookmyshow-offers/index.html").read_text()
        self.assertIn("Do BookMyShow card offers need a coupon code?", hub)
        coded = [o for o in bms if o.code]
        if not coded:
            self.assertIn(f"None of these {len(bms)} offers quotes a promo code", hub)
        for o in coded:
            self.assertIn(o.code, hub)

    def test_fixture(self):
        self.check(FIX, "fix213")

    def test_no_debit_offers_no_debit_page(self):
        fx = json.loads(json.dumps(LIVE))
        fx["offers"] = [o for o in fx["offers"] if "debit" not in o["id"] and not any("ebit" in v for v in o.get("card_variants") or [])]
        out, offers = self.check(fx, "nodebit213")
        self.assertFalse(any(o.instrument == "debit" for o in offers))


if __name__ == "__main__":
    unittest.main()
