"""Decision 193 (growth agent, 14 Dec 2026): offer tables stack into label/value rows up to 899 px.

Every offer table has 7 or 8 columns. At 768 px (tablet portrait) they squeezed "2nd ticket free" and
"31 Dec 2026" onto three lines each. Stacking them below 900 px reads like the phone layout; at 900 px and
wider the columns have room."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "gen/site.css").read_text(encoding="utf-8")


class TableStack(unittest.TestCase):
    def stack_widths(self, needle):
        return [int(w) for w, body in re.findall(r"@media \(max-width:(\d+)px\)\{([^@]*)", CSS) if needle in body]

    def test_tables_stack_below_900(self):
        self.assertEqual(self.stack_widths(".tbl thead{position:absolute"), [899])

    def test_caption_follows_the_same_breakpoint(self):
        self.assertIn(899, self.stack_widths(".tbl caption{display:block}"))


if __name__ == "__main__":
    unittest.main()
