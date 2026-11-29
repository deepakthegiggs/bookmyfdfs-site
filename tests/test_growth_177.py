"""Decision 177: when a bank uses one card name for a credit and a debit card ("ICICI Sapphiro"), each gets its own
card page and its own name, so a credit card's offers never sit on a page titled for the debit card (or the other way)."""
import copy
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
from test_generator import FIX, Base  # noqa: E402


def page(out, path):
    f = out / path.strip("/") / "index.html"
    return f.read_text() if f.exists() else None


def title(html):
    return re.search(r"<title>(.*?)</title>", html).group(1)


class CreditAndDebitSameName(Base):
    def both(self):
        pl = copy.deepcopy(FIX)
        cr = next(o for o in pl["offers"] if o["id"] == "hsbc-premier-bms-bogo")
        db = copy.deepcopy(cr)
        db["id"], db["instrument"] = "hsbc-premier-debit-bms-bogo", "debit"
        pl["offers"].append(db)
        return pl

    def test_each_kind_gets_its_own_page(self):
        out, _, _ = self.build(self.both(), name="both177")
        cr, db = page(out, "/card/hsbc-premier/"), page(out, "/card/hsbc-premier-debit/")
        self.assertIsNotNone(cr, "credit card page missing")
        self.assertIsNotNone(db, "debit card page missing")
        self.assertIn("credit card", title(cr).lower())
        self.assertNotIn("debit", title(cr).lower())
        self.assertIn("debit card", title(db).lower())
        self.assertNotEqual(title(cr), title(db))
        self.assertIn("/offer/hsbc-premier-bms-bogo/", cr)
        self.assertNotIn("/offer/hsbc-premier-debit-bms-bogo/", cr)
        self.assertIn("/offer/hsbc-premier-debit-bms-bogo/", db)
        self.assertNotIn('/offer/hsbc-premier-bms-bogo/"', db)
        sm = (out / "sitemap.xml").read_text()
        self.assertIn("/card/hsbc-premier-debit/", sm)

    def test_one_kind_keeps_its_plain_path_and_name(self):
        out, _, _ = self.build(name="one177")
        cr = page(out, "/card/hsbc-premier/")
        self.assertIsNotNone(cr)
        self.assertIsNone(page(out, "/card/hsbc-premier-debit/"))
        self.assertNotIn("credit card movie", title(cr).lower())


if __name__ == "__main__":
    unittest.main()
