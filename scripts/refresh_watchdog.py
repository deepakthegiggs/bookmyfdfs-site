"""Refresh watchdog (decision 181): re-run the offer refresh when GitHub starts a scheduled run late or skips it.

GitHub's cron is best effort. Between 29 Nov and 3 Dec it started "Refresh offers" 1 to 18 hours late, skipped the
2 Dec 00:05 IST slot outright, and on 3 Dec that left the live offers over 48 hours old for about 8 hours.

This runs every hour (its own schedule may be late too; 24 chances a day). It changes nothing itself: when a refresh
slot has passed its grace time and nothing has covered it, it dispatches "Refresh offers" once and exits.

Slots (IST), as in refresh.yml:
  00:05  live read of the official pages + publish. Covered when today's (IST) read is in data/offers.source.txt
         AND a successful refresh run finished after that read (so the read is on the live site).
  20:00  discovery + publish. Covered by any successful refresh run created after 20:00 IST today.

Idempotent and inside decision 090 (each official page read at most twice per IST day; one run = 2 reads):
  * never dispatches while a refresh run is queued or running;
  * asks for a live read only when today's read has not happened (refresh.yml also refuses a second read in one IST
    day, so a late scheduled run arriving after a retry just publishes);
  * at most MAX_RETRIES dispatches per slot. Past that it exits 1 so GitHub emails the owner: a refresh that keeps
    failing needs a person, not more retries.

    python3 scripts/refresh_watchdog.py              # in Actions: GITHUB_TOKEN, GITHUB_REPOSITORY set
    python3 scripts/refresh_watchdog.py --dry-run    # decide and print, dispatch nothing
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Optional

IST = timezone(timedelta(hours=5, minutes=30))
WORKFLOW = "refresh.yml"
LIVE_SLOT, LIVE_GRACE = time(0, 5), timedelta(minutes=90)        # retry from 01:35 IST
EVENING_SLOT, EVENING_GRACE = time(20, 0), timedelta(minutes=90)  # retry from 21:30 IST
MAX_RETRIES = 2
ALERT_WINDOW = timedelta(minutes=70)
MARK = "watchdog"   # in the dispatched run's name, so retries can be counted per slot

LIVE_RUN = re.compile(r"live run (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)")


def parse_ts(s: str) -> datetime:
    return datetime.strptime(s.replace("+00:00", "Z"), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def last_live_read(source_txt: str) -> Optional[tuple[datetime, datetime]]:
    """(start, end) UTC of the official-page read recorded in data/offers.source.txt, or None."""
    m = LIVE_RUN.search(source_txt)
    return (parse_ts(m.group(1)), parse_ts(m.group(2))) if m else None


def read_today(source_txt: str, now: datetime) -> bool:
    """Has today's (IST) official read already happened? (decision 090: one run per IST day reads the pages.)"""
    read = last_live_read(source_txt)
    return bool(read) and read[0].astimezone(IST).date() == now.astimezone(IST).date()


@dataclass
class Run:
    status: str                 # queued / in_progress / completed / ...
    conclusion: Optional[str]   # success / failure / cancelled / ...
    created: datetime
    updated: datetime
    title: str

    @classmethod
    def from_api(cls, r: dict) -> "Run":
        return cls(r["status"], r.get("conclusion"), parse_ts(r["created_at"]), parse_ts(r["updated_at"]),
                   r.get("display_title") or r.get("name") or "")


@dataclass
class Decision:
    action: str                 # "none" / "dispatch" / "give_up"
    live_read: bool = False
    reason: str = ""


def slot_start(day: date, at: time) -> datetime:
    return datetime.combine(day, at, IST)


def decide(now: datetime, source_txt: str, runs: list[Run]) -> Decision:
    if any(r.status != "completed" for r in runs):
        return Decision("none", reason="a refresh run is queued or running")
    today = now.astimezone(IST).date()
    ok = [r for r in runs if r.conclusion == "success"]

    due: Optional[tuple[str, datetime, bool]] = None
    live_start = slot_start(today, LIVE_SLOT)
    if now >= live_start + LIVE_GRACE:
        read = last_live_read(source_txt)
        done_read = read_today(source_txt, now)
        published = done_read and any(r.updated >= read[1] for r in ok)
        if not published:
            due = ("00:05 IST", live_start, not done_read)
    evening_start = slot_start(today, EVENING_SLOT)
    if due is None and now >= evening_start + EVENING_GRACE:
        if not any(r.created >= evening_start for r in ok):
            due = ("20:00 IST", evening_start, False)
    if due is None:
        return Decision("none", reason="every slot that is due has published")

    name, start, live = due
    tries = sum(1 for r in runs if r.created >= start and MARK in r.title.lower())
    if tries >= MAX_RETRIES:
        last = max(r.updated for r in runs if r.created >= start and MARK in r.title.lower())
        # Alert once (the first hourly check after the last retry ended), not every hour until the next slot.
        action = "give_up" if now - last <= ALERT_WINDOW else "none"
        return Decision(action, reason=f"{name} slot still not published after {tries} retries")
    what = "live read + publish" if live else "publish (today's read is done)" if name.startswith("00") else "publish"
    return Decision("dispatch", live_read=live, reason=f"{name} slot not published by {now.astimezone(IST):%H:%M} IST: {what}")


def api(method: str, path: str, body: Optional[dict] = None) -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}",
        data=json.dumps(body).encode() if body is not None else None, method=method,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else {}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--source", default="data/offers.source.txt")
    ap.add_argument("--read-today", action="store_true",
                    help="print true/false: has today's (IST) official read happened? (refresh.yml's guard)")
    ap.add_argument("--ref", default=os.environ.get("GITHUB_REF_NAME", "site-src"))
    args = ap.parse_args(argv)

    now = datetime.now(timezone.utc)
    src = Path(args.source).read_text(encoding="utf-8") if Path(args.source).exists() else ""
    if args.read_today:
        print("true" if read_today(src, now) else "false")
        return 0
    runs = [Run.from_api(r) for r in api("GET", f"actions/workflows/{WORKFLOW}/runs?per_page=30")["workflow_runs"]]
    d = decide(now, src, runs)
    print(f"{now.astimezone(IST):%d %b %H:%M} IST: {d.action}: {d.reason}")
    if d.action == "give_up":
        print("::error::Offer refresh keeps failing; the watchdog stopped retrying. Check the latest Refresh offers run.")
        return 1
    if d.action == "dispatch" and not args.dry_run:
        api("POST", f"actions/workflows/{WORKFLOW}/dispatches",
            {"ref": args.ref, "inputs": {"live_read": d.live_read, "reason": MARK}})
        print(f"dispatched {WORKFLOW} on {args.ref} (live_read={d.live_read})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
