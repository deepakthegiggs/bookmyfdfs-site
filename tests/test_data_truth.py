"""Decision 179: data-truth checks on the BUILT site, not only inside the generator.

P2: no published row has ended (valid_to before today, IST) or is stale (checked more than STALE_DAYS ago), in
    dist/offers.json and in every row of every built page (`data-valid-to`, `data-checked`). The generator's shown()
    already drops both; this asserts the output, so a regression anywhere between the feed and the HTML fails the build.
    "Today" is the wall clock in IST: if this fails on a push, the published data is out of date (the nightly read
    hasn't run or failed). That is the day's site move, not a test to skip.
P6: near-duplicate indexable pages (5-word shingle Jaccard >= 0.9 on the page's own text). REPORT ONLY until the
    12 Dec decision: it prints the pairs and never fails on them. It fails only if the measure itself breaks.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gen"))
import fdfs_site as g  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
NEAR_DUP = 0.9
SHINGLE = 5


def today_ist(now: datetime | None = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(IST).date()


def _when(s: str) -> datetime:
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=IST)


def truth_violations(dist: Path, now: datetime) -> list[str]:
    """Every published row that has ended or gone stale as of `now`, in the feed and in the built HTML."""
    today, bad = today_ist(now), []
    feed = dist / "offers.json"
    rows = json.loads(feed.read_text(encoding="utf-8")).get("offers", []) if feed.is_file() else []
    for o in rows:
        if o.get("valid_to") and date.fromisoformat(o["valid_to"][:10]) < today:
            bad.append(f"offers.json {o.get('id')}: ended {o['valid_to'][:10]}")
        if o.get("checked_at") and now - _when(o["checked_at"]) > timedelta(days=g.STALE_DAYS):
            bad.append(f"offers.json {o.get('id')}: checked {o['checked_at'][:10]}, over {g.STALE_DAYS} days ago")
    for p in sorted(dist.rglob("*.html")):
        t, rel = p.read_text(encoding="utf-8"), p.relative_to(dist).as_posix()
        for v in set(re.findall(r'data-valid-to="(\d{4}-\d\d-\d\d)', t)):
            if date.fromisoformat(v) < today:
                bad.append(f"{rel}: a row ended {v}")
        for v in set(re.findall(r'data-checked="([^"]+)"', t)):
            if now - _when(v) > timedelta(days=g.STALE_DAYS):
                bad.append(f"{rel}: a row checked {v[:10]}, over {g.STALE_DAYS} days ago")
    return bad


# ---------------------------------------------------------------- P6: near-duplicates
_DROP = re.compile(r"<(script|style|svg|template|noscript)\b.*?</\1>", re.S | re.I)


def indexable(t: str) -> bool:
    if re.search(r'<meta name="robots" content="[^"]*noindex', t):
        return False
    return True


def page_text(t: str) -> str:
    """What makes the page itself: the H1, the answer and <main>. Header, footer and nav are the same on every page
    by design and aren't what a quality classifier compares."""
    h1 = re.search(r"<h1\b.*?</h1>", t, re.S)
    ans = re.search(r'<p class="s-a">.*?</p>', t, re.S)
    main = re.search(r"<main\b.*?</main>", t, re.S)
    s = " ".join(m.group(0) for m in (h1, ans, main) if m)
    s = _DROP.sub(" ", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip().lower()


def shingles(text: str, k: int = SHINGLE) -> set:
    w = re.findall(r"[\w₹%]+", text)
    return {hash(" ".join(w[i:i + k])) for i in range(max(1, len(w) - k + 1))} if w else set()


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def near_duplicates(dist: Path, threshold: float = NEAR_DUP) -> list[tuple[float, str, str]]:
    pages = {}
    for p in sorted(dist.rglob("*.html")):
        rel = "/" + p.relative_to(dist).as_posix().removesuffix("index.html")
        t = p.read_text(encoding="utf-8")
        if rel.startswith("/v2/") or not indexable(t):
            continue
        pages[rel] = shingles(page_text(t))
    out = []
    for a, b in combinations(sorted(pages), 2):
        sa, sb = pages[a], pages[b]
        if min(len(sa), len(sb)) / max(len(sa), len(sb), 1) < threshold:
            continue        # Jaccard can't reach the threshold when the sizes differ this much
        j = jaccard(sa, sb)
        if j >= threshold:
            out.append((round(j, 3), a, b))
    return sorted(out, reverse=True)


class LiveBuild(unittest.TestCase):
    """Builds the committed data (data/offers.json, data/history) once and checks the output."""

    @classmethod
    def setUpClass(cls):
        data = ROOT / "data/offers.json"
        if not data.is_file():
            raise unittest.SkipTest("no data/offers.json in this checkout")
        cls.tmp = Path(tempfile.mkdtemp())
        cls.dist = cls.tmp / "dist"
        hist = ROOT / "data/history"
        if not hist.is_dir():
            hist = cls.tmp / "history"
            hist.mkdir()
        g.build(data, hist, cls.dist, cls.tmp / "state.json", ROOT / "data/site.json", ROOT)
        cls.generated = _when(json.loads(data.read_text(encoding="utf-8"))["generated_at"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_p2_no_ended_or_stale_row_is_published_today(self):
        now = datetime.now(timezone.utc)
        bad = truth_violations(self.dist, now)
        self.assertEqual(bad, [], f"Published data isn't true on {today_ist(now)} (IST); data/offers.json was generated "
                                  f"{self.generated:%d %b %H:%M %Z}. The nightly live read hasn't run or failed: "
                                  "fix that first, it is the day's site move.\n" + "\n".join(bad[:20]))

    def test_p2_holds_at_generation_time(self):
        """The generator's own guard: as of the export's own time, nothing ended or stale reaches the output."""
        self.assertEqual(truth_violations(self.dist, self.generated), [])

    def test_p6_near_duplicates_report(self):
        dups = near_duplicates(self.dist)
        n = sum(1 for p in self.dist.rglob("*.html")
                if not p.relative_to(self.dist).as_posix().startswith("v2/") and indexable(p.read_text(encoding="utf-8")))
        pages = sorted({p for _, a, b in dups for p in (a, b)})
        print(f"\n[P6 report-only] {len(dups)} pairs of indexable pages at shingle similarity >= {NEAR_DUP} "
              f"({len(pages)} of {n} indexable pages):", file=sys.stderr)
        for j, a, b in dups:
            print(f"  {j:.3f}  {a}  ~  {b}", file=sys.stderr)
        near = near_duplicates(self.dist, 0.8)
        print(f"[P6 report-only] for the 12 Dec decision: {len(near)} pairs at >= 0.8, highest "
              f"{near[0][0] if near else 0}", file=sys.stderr)
        self.assertGreater(n, 0)


class Checks(unittest.TestCase):
    """The checks themselves: each must fail on the thing it exists to catch."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def dist(self, rows, pages):
        (self.tmp / "offers.json").write_text(json.dumps({"offers": rows}), encoding="utf-8")
        for rel, t in pages.items():
            f = self.tmp / rel / "index.html"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(t, encoding="utf-8")
        return self.tmp

    def test_p2_catches_an_ended_row_in_the_feed_and_the_html(self):
        now = datetime(2026, 12, 1, 0, 30, tzinfo=IST)
        d = self.dist([{"id": "x", "valid_to": "2026-11-30", "checked_at": "2026-11-30T06:00:00+05:30"},
                       {"id": "y", "valid_to": "2026-12-01", "checked_at": "2026-11-30T06:00:00+05:30"}],
                      {"bank/x": '<tr data-checked="2026-11-30T00:30:00Z" data-valid-to="2026-11-30">'})
        bad = truth_violations(d, now)
        self.assertEqual(len(bad), 2, bad)            # x in the feed and x's table row; y ends today, still valid
        self.assertTrue(all("ended 2026-11-30" in b for b in bad))

    def test_p2_catches_a_stale_row(self):
        now = datetime(2026, 12, 8, 7, 0, tzinfo=IST)
        d = self.dist([{"id": "x", "checked_at": "2026-11-30T06:00:00+05:30"}],
                      {"bank/x": '<tr data-checked="2026-11-30T00:30:00Z">'})
        self.assertEqual(len(truth_violations(d, now)), 2)
        self.assertEqual(truth_violations(d, datetime(2026, 12, 7, 5, 0, tzinfo=IST)), [])

    def test_p6_finds_a_near_copy_and_ignores_noindex_and_different_pages(self):
        words = " ".join(f"w{i}" for i in range(400))
        tpl = '<html><head>{meta}</head><body><h1>Card {n}</h1><main><p>{body}</p></main></body></html>'
        d = self.dist([], {
            "card/a": tpl.format(meta="", n="A", body=words),
            "card/b": tpl.format(meta="", n="A", body=words.replace("w399", "x399")),
            "card/c": tpl.format(meta='<meta name="robots" content="noindex,follow">', n="A", body=words),
            "card/d": tpl.format(meta="", n="D", body=" ".join(f"z{i}" for i in range(400))),
        })
        dups = near_duplicates(d)
        self.assertEqual([(a, b) for _, a, b in dups], [("/card/a/", "/card/b/")])
        self.assertGreaterEqual(dups[0][0], NEAR_DUP)

    def test_page_text_is_the_page_not_the_chrome(self):
        t = ('<header>NAV</header><h1>Title</h1><p class="s-a">Yes &amp; more</p><main><script>x()</script>'
             '<p>Body</p></main><footer>FOOT</footer>')
        self.assertEqual(page_text(t), "title yes & more body")


if __name__ == "__main__":
    unittest.main()
