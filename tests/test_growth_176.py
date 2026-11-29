"""Decision 176: a gone offer's title says "(ended)" only when its terms' own end date has passed. An offer whose terms
couldn't be re-confirmed (withdrawn: its page moved or couldn't be read) says "(no longer shown)", like its page does."""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
sys.path.insert(0, str(ROOT / "tests"))
from test_generator import FIX, Base  # noqa: E402


def title(out, path):
    t = (out / path.strip("/") / "index.html").read_text()
    return re.search(r"<title>(.*?)</title>", t).group(1)


class GoneTitles(Base):
    def test_withdrawn_offer_is_not_called_ended(self):
        day2 = copy.deepcopy(FIX)
        day2["offers"] = [o for o in day2["offers"] if o["id"] != "axis-select-district-bogo"]
        out, result, _ = self.build(day2, name="wd176", history={"2026-11-24": FIX, "2026-11-25": day2})
        ti = title(out, "/offer/axis-select-district-bogo/")
        self.assertNotIn("(ended)", ti)
        self.assertIn("(no longer shown)", ti)
        history_page = "/offer/axis-select-district-bogo/"
        self.assertIn(history_page, result["pages"])
        self.assertIn('content="noindex', (out / history_page.strip("/") / "index.html").read_text())
        self.assertNotIn("/v2" + history_page, result["v2"])
        live_feed = json.loads((out / "offers.json").read_text())["offers"]
        self.assertTrue(live_feed)
        for offer in live_feed:
            self.assertIn("/v2/offer/" + offer["id"] + "/", result["v2"])

    def test_expired_offer_keeps_ended(self):
        day2 = copy.deepcopy(FIX)
        day2["generated_at"] = "2027-01-02T06:00:00+00:00"
        for o in day2["offers"]:
            o["checked_at"] = "2027-01-02T11:30:00+05:30"
        out, _, _ = self.build(day2, name="exp176", history={"2026-11-25": FIX, "2027-01-02": day2})
        ti = title(out, "/offer/hsbc-premier-bms-bogo/")
        self.assertIn("(ended)", ti)                       # the short form keeps the marker too
        self.assertNotIn("(no longer shown)", ti)


if __name__ == "__main__":
    unittest.main()
