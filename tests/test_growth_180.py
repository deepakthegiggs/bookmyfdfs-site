"""Decision 180 (growth agent, 4 Dec 2026): a bank x app page ("Axis Bank on District") is linked from its app hub
and from its sibling app page, not only from its bank page."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402


def stub() -> "g.Site":
    site = g.Site.__new__(g.Site)
    site.cfg = {"issuer_names": {"Axis": "Axis Bank"}}
    site.apps = [("/bookmyshow-offers/", "BookMyShow"), ("/district-offers/", "District")]
    site.banks = [("axis", "Axis"), ("hdfc-bank", "HDFC Bank")]
    site.bank_apps = {"axis": ["bms", "district"]}
    site.week = None
    return site


class BankAppLinks(unittest.TestCase):
    def test_app_hub_links_its_bank_app_pages_only(self):
        h = g.related_links(stub(), "/district-offers/")
        self.assertIn('href="/bank/axis/district/">Axis Bank on District<', h)
        self.assertNotIn("/bank/axis/bookmyshow/", h)

    def test_sibling_app_page_links_the_other_app(self):
        h = g.related_links(stub(), "/bank/axis/district/")
        self.assertIn('href="/bank/axis/bookmyshow/">Axis Bank on BookMyShow<', h)
        self.assertNotIn('href="/bank/axis/district/"', h)

    def test_other_pages_unchanged(self):
        for skip in ("/bank/axis/", "/bank/hdfc-bank/", "/this-week/", ""):
            self.assertNotIn("/bank/axis/district/", g.related_links(stub(), skip), skip)

    def test_no_bank_app_pages_no_extra_links(self):
        site = stub()
        site.bank_apps = {}
        self.assertNotIn(" on District<", g.related_links(site, "/district-offers/"))


if __name__ == "__main__":
    unittest.main()
