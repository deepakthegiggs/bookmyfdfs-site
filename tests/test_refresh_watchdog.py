"""Decision 181: the refresh watchdog retries a late or skipped refresh slot, once per need, inside decision 090."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import refresh_watchdog as w  # noqa: E402

IST = w.IST


def ist(d, hh, mm=0):
    return datetime(2026, 12, d, hh, mm, tzinfo=IST)


def source(start, minutes=17):
    s = start.astimezone(timezone.utc)
    e = s + timedelta(minutes=minutes)
    return f"source: x\nlive run {s:%Y-%m-%dT%H:%M:%SZ} to {e:%Y-%m-%dT%H:%M:%SZ} (UTC), engine abc\n"


def run(created, minutes=20, conclusion="success", status="completed", title="Refresh offers"):
    return w.Run(status, conclusion, created.astimezone(timezone.utc),
                 (created + timedelta(minutes=minutes)).astimezone(timezone.utc), title)


class Watchdog(unittest.TestCase):
    def test_on_time_day_needs_nothing(self):
        src = source(ist(4, 0, 6))
        runs = [run(ist(4, 0, 5)), run(ist(3, 20, 0))]
        for now in (ist(4, 1, 40), ist(4, 18, 0)):
            self.assertEqual(w.decide(now, src, runs).action, "none")

    def test_skipped_night_slot_retries_with_a_live_read(self):
        src = source(ist(3, 0, 6))                      # yesterday's read; 4 Dec 00:05 never came
        d = w.decide(ist(4, 1, 41), src, [run(ist(3, 20, 0))])
        self.assertEqual((d.action, d.live_read), ("dispatch", True))

    def test_no_retry_inside_the_grace_time(self):
        src = source(ist(3, 0, 6))
        self.assertEqual(w.decide(ist(4, 1, 20), src, [run(ist(3, 20, 0))]).action, "none")

    def test_never_while_a_refresh_is_queued_or_running(self):
        src = source(ist(3, 0, 6))
        for status in ("queued", "in_progress"):
            runs = [run(ist(4, 1, 30), status=status, conclusion=None), run(ist(3, 20, 0))]
            self.assertEqual(w.decide(ist(4, 2, 41), src, runs).action, "none")

    def test_read_done_but_build_failed_publishes_without_reading_again(self):
        src = source(ist(4, 0, 6))                      # data kept by the failed run (retain_refresh_data.sh)
        d = w.decide(ist(4, 1, 41), src, [run(ist(4, 0, 5), conclusion="failure"), run(ist(3, 20, 0))])
        self.assertEqual((d.action, d.live_read), ("dispatch", False))

    def test_late_evening_slot_retries_a_publish(self):
        src = source(ist(4, 0, 6))
        d = w.decide(ist(4, 21, 41), src, [run(ist(4, 0, 5)), run(ist(3, 20, 0))])
        self.assertEqual((d.action, d.live_read), ("dispatch", False))
        # a late scheduled 20:00 run that already published covers it
        self.assertEqual(w.decide(ist(4, 22, 41), src, [run(ist(4, 22, 10)), run(ist(4, 0, 5))]).action, "none")

    def test_late_scheduled_evening_run_after_midnight_does_not_cover_the_live_read(self):
        src = source(ist(3, 0, 6))                      # 3 Dec read; the 20:00 run of 3 Dec arrived at 00:30
        d = w.decide(ist(4, 1, 41), src, [run(ist(4, 0, 30))])
        self.assertEqual((d.action, d.live_read), ("dispatch", True))

    def test_two_retries_then_one_alert_then_quiet(self):
        src = source(ist(4, 0, 6))
        runs = [run(ist(4, 2, 41), conclusion="failure", title="Refresh offers (watchdog)"),
                run(ist(4, 1, 41), conclusion="failure", title="Refresh offers (watchdog)"),
                run(ist(4, 0, 5), conclusion="failure")]
        self.assertEqual(w.decide(ist(4, 3, 41), src, runs).action, "give_up")
        self.assertEqual(w.decide(ist(4, 5, 41), src, runs).action, "none")

    def test_read_today_follows_the_ist_day(self):
        src = source(datetime(2026, 12, 3, 19, 56, tzinfo=timezone.utc))   # 01:26 IST on 4 Dec
        self.assertTrue(w.read_today(src, ist(4, 18, 15)))
        self.assertFalse(w.read_today(src, ist(5, 0, 5)))
        self.assertFalse(w.read_today("", ist(4, 18, 15)))

    def test_the_refresh_workflow_guards_the_read_and_names_watchdog_runs(self):
        wf = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "refresh.yml").read_text()
        self.assertIn("refresh_watchdog.py --read-today", wf)
        self.assertEqual(wf.count("steps.budget.outputs.read_today != 'true'"), 2)
        self.assertIn("format('Refresh offers ({0})', inputs.reason)", wf)


if __name__ == "__main__":
    unittest.main()
