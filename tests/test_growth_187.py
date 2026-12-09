"""Decision 187 (growth agent, 9 Dec 2026): on /calendar/, each legend key keeps its swatch next to its words when the
line wraps on a phone (the "Show on this day" swatch used to end the first line, away from its label)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CalendarLegend(unittest.TestCase):
    def test_legend_keys_keep_swatch_with_words(self):
        src = (ROOT / "gen" / "plan_pages.py").read_text()
        self.assertEqual(src.count('<span class="cl-k"><span class="cl-sw'), 2)
        self.assertIn(".cl-k{display:inline-flex", (ROOT / "gen" / "plan-calendar.css").read_text())


if __name__ == "__main__":
    unittest.main()
