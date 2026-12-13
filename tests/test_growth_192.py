"""Decision 192 (growth agent, 13 Dec 2026): on /calendar/, the "·" between a card and its app stays with the card name.

At 1280 px the seven day columns are narrow, so "DBS Vantage · BookMyShow" broke with the "·" alone at the start of a
line. A no-break space before the dot keeps it on the card name's line; the break can still fall after it."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
from test_redesign_r1 import R1  # noqa: E402


class CalendarDot(R1):
    def test_dot_never_starts_a_line(self):
        page = (self.site() / "calendar/index.html").read_text()
        names = re.findall(r'<li class="cl-o[^"]*"><a href="[^"]+">([^<]+)</a>', page)
        self.assertTrue(names)
        for n in names:
            self.assertIn(" · ", n)
            self.assertNotIn(" · ", n.replace(" · ", ""))


if __name__ == "__main__":
    unittest.main()
