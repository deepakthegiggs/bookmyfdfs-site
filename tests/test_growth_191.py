"""Decision 191 (growth agent, 12 Dec 2026): shared offer text ends each sentence with one full stop.

A booking-day offer whose show can be any day (Select HSBC credit cards, Saturdays) has a key condition that is already
a sentence: "Book on a Saturday (12 Dec). The show can be any day." The WhatsApp text on its card and the offer page's
plan row added another full stop after it, so the message a visitor sent read "The show can be any day.. Valid until
31 Dec." Every other key condition is a phrase with no stop and keeps getting one."""
import re
import sys
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
import fdfs_site as g  # noqa: E402
from test_redesign_r1 import R1  # noqa: E402

SAT = "hsbc-select-bms-saturday-bogo"


class FullStop(unittest.TestCase):
    def test_adds_a_stop_only_when_there_is_none(self):
        self.assertEqual(g.full_stop("Twice a month"), "Twice a month.")
        self.assertEqual(g.full_stop("The show can be any day."), "The show can be any day.")
        self.assertEqual(g.full_stop("Ready?"), "Ready?")

    def test_the_booking_day_condition_is_already_a_sentence(self):
        o = g.norm({"days": ["sat"], "day_basis": "booking", "show_days": ["any"]})
        k = g.key_condition(o, date(2026, 12, 12))
        self.assertTrue(k.endswith("any day."), k)
        self.assertEqual(g.full_stop(k), k)


class Shared(R1):
    def test_no_double_stop_in_any_whatsapp_text(self):
        out = self.site()
        pages = [out / "index.html", out / f"offer/{SAT}/index.html"]
        seen = 0
        for p in pages:
            t = p.read_text()
            for m in re.finditer(r'wa\.me/\?text=([^"\s]+)', t):
                text = unquote(m.group(1).replace("&amp;", "&"))
                self.assertNotRegex(text, r"[^.]\.\.(\s|$)", f"{p.parent.name}: {text}")
                seen += SAT in text
        self.assertGreaterEqual(seen, 1, "the Saturday offer's share text was not found")

    def test_the_saturday_offer_still_says_the_show_can_be_any_day(self):
        t = (self.site() / "index.html").read_text()
        card = self.card(t, SAT)
        text = unquote(re.search(r'wa\.me/\?text=([^"\s]+)', card).group(1))
        self.assertIn("The show can be any day. ", text)


if __name__ == "__main__":
    unittest.main()
