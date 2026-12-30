"""P3 (decisions 150-157): saved offers, the sort control, the deal calendar (/calendar/) and the "Before you pay"
checklist. Kept out of fdfs_site.py so parallel work there merges cleanly. fdfs_site binds itself as `g` at import.

Rules this module keeps (tests/test_plan_p3.py checks them):
- No price inputs, no computed rupee outcome, no "cheaper"/"better value" wording, no platform sort (owner, 26 Nov).
- The calendar's dates come from the export's generated_at (IST). The browser only re-labels "today" and past days.
- Booking-day offers and show-day offers are listed separately. A monthly reset is marked only on the 1st of a month,
  and only for an offer whose quoted terms say "calendar month". Anything else: no reset date.
- Each checklist item links to a real offer that has that condition, or says none has it.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

g = None   # fdfs_site, bound by fdfs_site at import (avoids a circular import)

PLAN_JS_SRC = (Path(__file__).resolve().parent / "plan.js").read_text(encoding="utf-8")


def _css(name: str) -> str:
    src = (Path(__file__).resolve().parent / name).read_text(encoding="utf-8")
    return re.sub(r"\s*\n\s*", "", re.sub(r"/\*.*?\*/", "", src, flags=re.S)).strip()


CAL_CSS = _css("plan-calendar.css")     # /calendar/ only
BP_CSS = _css("plan-checklist.css")     # offer pages and /calendar/ (the checklist)
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SORTS = (("use", "Easiest to use"), ("ends", "Ends soonest"), ("cap", "Highest stated cap"))


def plan_js() -> str:
    return g._min_js(PLAN_JS_SRC)


# ---------------------------------------------------------------- data for the browser
def label(o) -> str:
    return f"{g.who(o)} on {g.app_name(o)}"


def stated_cap(o) -> int | None:
    """The rupee cap the terms state (free ticket cap or benefit cap). A flat amount is a benefit, not a cap."""
    v = o.value
    n = v.get("free_cap") or v.get("cap")
    return int(n) if isinstance(n, (int, float)) and n > 0 else None


def plan_data(offers: list, gone: dict | None = None) -> str:
    """var FDFS_PLAN (offer IDs are already URL-safe slugs, so the browser builds /offer/<id>/ itself):
    o = live offers {id: [label, stated cap or null, end date or null]}; g = offers that had a page
    and are gone {id: label}, so a saved ID that is no longer listed still gets its name and history link."""
    o = {x.id: [label(x), stated_cap(x), x.valid_to.isoformat() if x.valid_to else None] for x in offers}
    gn = {}
    for oid, raw in sorted((gone or {}).items()):
        if oid not in o:
            gn[oid] = label(g.norm(raw))
    lit = json.dumps({"o": o, "g": gn}, ensure_ascii=False,
                     sort_keys=True, separators=(",", ":")).replace("<", "\\u003c")
    return f"var FDFS_PLAN={lit};"


def page_js(offers: list, gone: dict | None = None) -> str:
    return plan_data(offers, gone) + "\n" + plan_js()


def save_button(o, gone: bool = False) -> str:
    """The offer page's Save toggle. Hidden until plan.js runs (a control that can't work is never shown)."""
    return (f'<button type="button" class="sv sv-l" data-sv="{g.E(o.id)}"{" data-gone" if gone else ""} aria-pressed="false" '
            f'hidden>{HEART}<span class="sv-t">Save</span><span class="sr"> this offer</span></button>')   # name starts with the visible text


HEART = ('<svg class="ic sv-i" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13.6S1.8 9.9 1.8 5.7A3.1 3.1 0 0 1 8 4.4a3.1 3.1 0 0 1 '
         '6.2 1.3C14.2 9.9 8 13.6 8 13.6z" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>')


# ---------------------------------------------------------------- "Before you pay" (5 checks)
def month_quote(o) -> str | None:
    """The quoted span that puts the limit on a CALENDAR month (not a spend rule). None if the terms don't say so."""
    for k in ("monthly_limit", "value", "cap_text", "quota_note", "days"):
        q = o.quotes.get(k)
        for s in (q if isinstance(q, list) else [q]):
            if isinstance(s, str) and re.search(r"calendar month", s, re.I) and not re.search(r"spend", s, re.I):
                return s
    return None


def _redeem(o) -> str | None:
    if o.code:
        return f"apply the code {o.code}"
    h = o.raw.get("how_to_redeem") or {}
    if isinstance(h, dict) and h.get("method") == "pick_offer" and h.get("label"):
        return f"pick “{h['label']}” in the offers list"
    how = next((x for x in g.plain(o).get("also", []) if g.re.search(r"\b(?:pick|use code)\b", x, g.re.I)), None)   # decision 218
    if how:
        return g.low(how)
    return None


CHECKS = (
    ("day", "Booking day or show day?",
     "Some terms count the day you book, others the day of the show. Pick your date by the one that counts.",
     lambda o: o.day_basis in ("booking", "show")),
    ("month", "Monthly benefit left?",
     "A monthly limit counts every use on that card. If you've used it this month, the next booking won't get it.",
     lambda o: bool(o.monthly_limit)),
    ("pay", "Whole payment on the card",
     "Pay the full amount with the eligible card. A wallet or a split payment can lose the offer.",
     lambda o: "full_payment_on_card" in o.conditions or "no_wallet" in o.conditions),
    ("min", "Minimum tickets",
     "Some offers need 2 or more tickets in one booking.",
     lambda o: bool(o.min_tickets and o.min_tickets >= 2)),
    ("see", "See the discount before you pay",
     "Apply the code or pick the offer, then check the discount shows on the payment page before you pay.",
     lambda o: _redeem(o) is not None),
)


def _this(key: str, o) -> str:
    """What this offer's terms say for one check."""
    if key == "day":
        return g.basis_text(o)
    if key == "month":
        if o.monthly_limit:
            return g.often(o)
        if g.often(o):
            return g.limit_text(o)
        mc = g.month_cap(o)  # decision 197: a monthly cap is a monthly limit on the benefit
        # decision 198: same plain words as the limit row; never "no limit", which reads as a promise
        return f"The benefit is {mc}. The terms don't say how many bookings a month" if mc else "No monthly limit stated in the terms"
    if key == "pay":
        bits = [g.CONDITIONS[c] for c in ("full_payment_on_card", "no_wallet") if c in o.conditions]
        return ". ".join(bits) if bits else "Not stated in the terms"
    if key == "min":
        return g.min_text(o)
    r = _redeem(o)
    return r[0].upper() + r[1:] if r else "The terms we hold don't say how to apply it"


def _example(key: str, o) -> str:
    if key == "day":
        t = g.basis_text(o).split(".")[0]
        return t[0].lower() + t[1:]
    if key == "month":
        return g.low(g.often(o))
    if key == "pay":
        return "full payment on the card" if "full_payment_on_card" in o.conditions else "not with wallet payments"
    if key == "min":
        return f"{o.min_tickets}+ tickets in one booking"
    return _redeem(o)


def checklist(offers: list, this=None, open_: bool = False, head: str = "Before you pay") -> str:
    """Plain HTML, no FAQ markup. Each check links to a real example offer with that condition (never this one)."""
    movie = sorted([o for o in offers if o.is_movie], key=g.home_order)
    li = ""
    for key, title, line, has in CHECKS:
        ex = next((o for o in movie if has(o) and (this is None or o.id != this.id)), None)
        bits = []
        if this is not None:
            bits.append(f'<span class="bp-this"><strong>This offer:</strong> {g.E(_this(key, this))}.</span>')
        if ex:
            bits.append(f'<span class="bp-ex">Example: <a href="{g.offer_path(ex.id)}">{g.E(label(ex))}</a> '
                        f'({g.E(_example(key, ex))})</span>')
        elif this is None or not has(this):
            bits.append('<span class="bp-ex">No offer we list has this condition right now.</span>')
        li += (f'<li data-bp="{key}"><span class="bp-n" aria-hidden="true"></span><div><p class="bp-h">{g.E(title)}</p>'
               f'<p>{g.E(line)}</p><p class="bp-x">{" ".join(bits)}</p></div></li>')
    return (f'<details class="bp"{" open" if open_ else ""}><summary><span class="bp-s">{g.E(head)}</span>'
            f'<span class="bp-c">{"" if open_ else "5 checks"}</span></summary><ol class="bp-l">{li}</ol>'
            f'<p class="bp-f">Your app shows the final price and whether the offer applied.</p></details>')


# ---------------------------------------------------------------- the deal calendar (/calendar/)
def _short(o) -> str:
    # Decision 192: a no-break space before the dot keeps "·" with the card name, so a narrow day column
    # never starts a line with "·" (seen on the 1280 px calendar, design.md items 5 and 12).
    return f"{g.who(o)}\u00a0· {g.app_name(o)}"


def _pill(o, tag: str = "", cls: str = "") -> str:
    t = f'<span class="cl-t">{g.E(tag)}</span>' if tag else ""
    return (f'<li class="cl-o{(" " + cls) if cls else ""}"><a href="{g.offer_path(o.id)}">{g.E(_short(o))}</a>'
            f'<span class="cl-v">{g.E(g.what(o))}, {g.E(g.cap(o))}</span>{t}</li>')


def _bank(o) -> str:
    return g.bank_label(g.bank_id(o.issuer), o.issuer) if o.is_bank else g.who(o)


def _list(items: list, limit: int, cls: str = "cl-ul") -> str:
    """Pills [(offer, tag, class)]. Past `limit`, grouped by bank into closed <details> (still crawlable links), so a busy
    day never stacks 20 cards. Groups keep the page order (home_order) inside, banks A to Z."""
    if len(items) <= limit:
        return f'<ul class="{cls}">' + "".join(_pill(*x) for x in items) + "</ul>"
    groups: dict = {}
    for x in items:
        groups.setdefault(_bank(x[0]), []).append(x)
    return '<div class="cl-gs">' + "".join(
        f'<details class="cl-g"><summary><span class="cl-gb">{g.E(b)}</span><span class="cl-gn">{len(xs)} offer{"s" if len(xs) != 1 else ""}'
        f'</span></summary><ul class="cl-ul">{"".join(_pill(*x) for x in xs)}</ul></details>'
        for b, xs in sorted(groups.items(), key=lambda kv: kv[0].lower())) + "</div>"


def _fold(lis: str, n: int, what: str) -> str:
    """A long list of quotes folds behind one summary."""
    ul = f'<ul class="cl-q">{lis}</ul>'
    return ul if n <= 6 else f'<details class="cl-g cl-fold"><summary><span class="cl-gb">Show the {n} {what}</span></summary>{ul}</details>'


def week(today: date, n: int = 7) -> list:
    return [today + timedelta(days=i) for i in range(n)]


SPARE_DAYS = 7   # decision 162: 7 more days, kept out of view, so the browser can start the 7 days on the visitor's today


def calendar_data(offers: list, today: date, n: int = 7) -> dict:
    """Per day: book (day-specific booking offers), show (show-day offers), ends, resets, and the every-day offers still
    running. Plus the every-day and no-days groups, said once. Pure: tests call it directly.
    Decision 207: a day never lists an offer whose terms end before it (DBS Vantage ends 31 Dec, so not on Fri 1 Jan)."""
    movie = sorted([o for o in offers if o.is_movie], key=g.home_order)
    every = [o for o in movie if "any" in o.days]
    nodays = [o for o in movie if "any" not in o.days and not g.day_keys(o)]
    resets = [(o, month_quote(o)) for o in movie if o.monthly_limit and month_quote(o)]
    rolling = [o for o in movie if o.monthly_limit and not month_quote(o)]
    days = []
    for d in week(today, n):
        k = DAYS[d.weekday()]
        named = [o for o in movie if "any" not in o.days and k in g.day_keys(o) and g.runs_on(o, d)]
        days.append({"date": d, "key": k,
                     "book": [o for o in named if o.day_basis != "show"],
                     "show": [o for o in named if o.day_basis == "show"],
                     "every": [o for o in every if g.runs_on(o, d)],
                     "ends": [o for o in movie if o.valid_to == d],
                     "resets": [o for o, _ in resets if g.runs_on(o, d)] if d.day == 1 else [],
                     "spend": [o for *_, os_ in spend_groups(movie, d)[0] for o in os_] if (d + timedelta(days=1)).day == 1 else []})
    return {"days": days, "every": every, "nodays": nodays, "resets": resets, "rolling": rolling, "movie": movie}


# ---------------------------------------------------------------- decision 211: card spend that counts, in dates
SPEND_LINK = ' <a href="/calendar/#spend">Which months count for your next booking</a>.'


def spend_groups(offers: list, today: date) -> tuple[list, list]:
    """(dated, undated). dated: [(bank, amount, dates for a booking this month or None, dates for next month, offers)],
    only for terms that name calendar months and offers still running next month. undated: the other spend rules."""
    nxt, groups, undated = g.month_start(today, 1), {}, []
    for o in sorted([o for o in offers if o.is_movie and g.spend_gate(o.quota_note)], key=lambda o: (_bank(o).lower(), o.id)):
        w = g.spend_dates(o, nxt)
        if not w:
            undated.append(o)
        elif g.runs_on(o, nxt):
            groups.setdefault((_bank(o), g.spend_amount(o.quota_note), g.spend_dates(o, today), w), []).append(o)
    return [(*k, v) for k, v in sorted(groups.items(), key=lambda kv: (kv[0][3][0], kv[0][0], -(kv[0][1] or 0)))], undated


def _spend_quote(o) -> str:
    """The sentence of the quoted note that holds the spend rule."""
    note = g.tidy_pdf_text(o.quota_note)
    return next((x for x in re.split(r"(?<=\.)\s+(?=[A-Z])", note)
                 if "spend" in x.lower() and re.search(r"months?|quarter", x, re.I)), note)


def _undated_line(offers: list) -> str:
    """'ICICI Bank (12 offers): “the preceding spends quarter”.' for each bank and wording."""
    by: dict = {}
    for o in offers:
        by.setdefault((_bank(o), g.spend_words(o)), []).append(o)
    return "; ".join(f"{b} ({len(v)} offer{'s' if len(v) != 1 else ''}): " + (f"“{w}”" if w else "no dates in the terms")
                     for (b, w), v in by.items())


def spend_section(offers: list, today: date) -> str:
    """/calendar/#spend: the days of card spend that count for a booking this month and next, per card."""
    dated, undated = spend_groups(offers, today)
    if not dated and not undated:
        return ""
    now, nxt = g.month_start(today), g.month_start(today, 1)
    rows = []
    for bank, amount, w0, w1, os_ in dated:
        cards = ", ".join(f'<a href="{g.offer_path(o.id)}">{g.E(g.who(o))}</a>' for o in os_)
        rows.append([cards, f"₹{amount:,}" if amount else "See the terms", g.E(g.dm_range(*w0)) if w0 else "No spend rule yet",
                     g.E(g.dm_range(*w1)), f"<q>{g.E(_spend_quote(os_[0]))}</q> {g.E(g.who(os_[0]))}"])
    tbl = g.table(rows, ["Card", "Spend", f"To book in {now:%B}", f"To book in {nxt:%B}", "Terms, one example"],
                  "Card spend each offer counts, by booking month", [x[4][0] for x in dated]) if rows else ""
    waived = any("new_card_spend_waiver" in o.conditions for *_, os_ in dated for o in os_)
    un = (f'<p class="cl-p cl-un">Dates not given: {g.E(_undated_line(undated))}. The wording we hold doesn\'t say which dates that '
          f'covers, so we show none. Ask the bank.</p>{_list([(o, "", "") for o in undated], 6, "cl-ul cl-list")}') if undated else ""
    return (f'<section class="wrap block" id="spend" aria-labelledby="h-sp"><div class="sec-head"><h2 id="h-sp">Card spend that counts</h2></div>'
            f'<p class="cl-p">Some offers work only after the card has spent a set amount in earlier months.'
            + (f' These terms name calendar months, so we can give the dates. The bank decides which payments count as spend'
               f'{", and some terms waive the minimum on a new card: see the offer" if waived else ""}.' if rows else "")
            + f'</p>{tbl}{un}</section>')


def spend_line(offers: list, today: date) -> str:
    """A bank page's line under its table: the spend dates for next month's bookings, or that the terms give none."""
    dated, undated = spend_groups(offers, today)
    nxt = g.month_start(today, 1)
    by: dict = {}
    for _, amount, _, w, os_ in dated:
        by.setdefault(w, []).append((amount, len(os_)))
    bits = []
    for w, xs in by.items():
        n = sum(c for _, c in xs)
        amt = " or ".join(f"₹{a:,}" for a in sorted({a for a, _ in xs if a}, reverse=True))
        bits.append(f"To book in {nxt:%B}, {n} offer{'s' if n != 1 else ''} here need{'s' if n == 1 else ''} "
                    f"{amt or 'card'} spent on the card from {g.dm_range(*w)}.")
    words = sorted({g.spend_words(o) for o in undated if g.spend_words(o)})
    if words:
        n = len([o for o in undated if g.spend_words(o)])
        bits.append(f"{n} offer{'s' if n != 1 else ''} here count{'s' if n == 1 else ''} spend in {g.join_and([f'“{w}”' for w in words])}; "
                    f"the wording we hold doesn't give the dates.")
    return (f'<p class="also">{g.E(" ".join(bits))} <a href="/calendar/#spend">Card spend that counts, by month</a></p>'
            if bits else "")


SPEND_NOTICE_DAYS = 7


def spend_home(offers: list, today: date) -> str:
    """Home, in the last days of a month only: how many offers count spend up to the month's last day for next month."""
    nxt = g.month_start(today, 1)
    last = nxt - timedelta(days=1)
    n = sum(len(x[4]) for x in spend_groups(offers, today)[0])
    if not n or (last - today).days >= SPEND_NOTICE_DAYS:
        return ""
    return (f'<p class="days-n">For bookings in {nxt:%B}, {n} offer{"s" if n != 1 else ""} count{"s" if n == 1 else ""} card spend up to '
            f'{g.fmt_dm(last)}: <a href="/calendar/#spend">see the dates</a>.</p>')


def _day_cell(x: dict, spare: bool = False) -> str:
    d, k, n_every = x["date"], x["key"], len(x["every"])
    parts = ""
    if x["book"]:
        parts += '<p class="cl-h">Book this day</p>' + _list(
            [(o, ("show any day" if "any" in o.show_days else "") if o.day_basis == "booking" else
              "terms don't say booking or show day", "cl-key") for o in x["book"]], 4)
    if x["show"]:
        parts += '<p class="cl-h">Show on this day</p>' + _list([(o, "book any time before", "cl-show") for o in x["show"]], 4)
    marks = ""
    for o in x["ends"]:
        marks += f'<li class="cl-m cl-end">Ends: <a href="{g.offer_path(o.id)}">{g.E(_short(o))}</a></li>'
    if x["spend"]:   # decision 211
        n = len(x["spend"])
        marks += (f'<li class="cl-m cl-end">Last day of card spend for {g.month_start(d, 1):%B}: <a href="#spend">{n} offer'
                  f'{"s" if n != 1 else ""}</a></li>')
    if x["resets"]:
        n = len(x["resets"])
        marks += (f'<li class="cl-m cl-reset">New calendar month: <a href="#monthly">{n} monthly limit'
                  f'{"s restart" if n != 1 else " restarts"}</a></li>')
    if marks:
        parts += f'<ul class="cl-ms">{marks}</ul>'
    if n_every:
        parts += f'<p class="cl-e"><a href="#every-day">+ {n_every} every-day offer{"s" if n_every != 1 else ""}</a></p>'
    if not (x["book"] or x["show"]):
        parts = '<p class="cl-none">No offer tied to this day.</p>' + parts
    return (f'<li class="cl-d{" cl-x" if spare else ""}" data-date="{d.isoformat()}" data-k="{k}"><h3 class="cl-dh"><time datetime="{d.isoformat()}">'
            f'<span class="cl-wd">{g.DAY[k][:3]}</span> <span class="cl-dn">{d.day}</span> <span class="cl-mo">{d:%b}</span></time>'
            f'<span class="cl-today" hidden></span></h3>{parts}</li>')


def calendar_desc(site, rng: str, stamp, tied: list, every: list) -> str:
    """The calendar's snippet (decision 188): short whole sentences with the week's facts, as the weekday pages
    (decision 183) and app hubs (decision 184) have, instead of a description of what the page does.
    Every count and bank comes from the rows on the page; names use site.bank_name (decision 178)."""
    def name(o) -> str:
        return site.bank_name(o.issuer) if o.is_bank else g.who(o)
    s1 = f"Movie ticket offers for {rng}, checked {g.fmt_day(stamp.astimezone(g.IST).date())}."
    if tied:
        n = len(tied)
        s2 = (f"{n} depend{'s' if n == 1 else ''} on the day: "
              f"{g.join_and(list(dict.fromkeys(name(o) for o in tied)))}.")
    else:
        s2 = "No offer is tied to a day this week."
    s3 = f"{len(every)} work every day." if len(every) > 1 else ""
    out = ""
    for x in (s1, s2, s3, "Booking day vs show day, day by day."):
        if not x:
            continue
        if len(f"{out} {x}".strip()) > g.DESC_MAX:
            break
        out = f"{out} {x}".strip()
    return out


def _cal_answer(days: list, c: dict, movie: list):
    """(range, answer html, tied offers) for one 7-day window of the calendar (decision 194)."""
    first, last = days[0]["date"], days[-1]["date"]
    every, nodays = days[0]["every"], [o for o in c["nodays"] if g.runs_on(o, first)]   # decision 207: still running that day
    rng = f"{g.fmt_dm(first)} to {g.fmt_dm(last)}"
    tied = sorted({o.id: o for x in days for o in x["book"] + x["show"]}.values(), key=g.home_order)
    reset_day, resets = next(((x["date"], x["resets"]) for x in days if x["resets"]), (None, []))
    ends = [o for x in days for o in x["ends"]]
    bits = []
    for o in tied:
        ks = sorted(g.day_keys(o), key=g.DAY_IDX.get)
        dd = [x["date"] for x in days if x["key"] in ks and g.runs_on(o, x["date"])]
        when = " and ".join(f"{g.DAY[DAYS[d.weekday()]]}, {g.fmt_dm(d)}" for d in dd)
        verb = "book on" if o.day_basis == "booking" else "for shows on" if o.day_basis == "show" else "on"
        bits.append(f"{g.who(o)} ({verb} {when})")
    if movie:
        answer = (f"<strong>{g.E(rng)}:</strong> "
                  + ((f"{len(tied)} offer{'s' if len(tied) != 1 else ''} depend{'s' if len(tied) == 1 else ''} on the day: "
                      f"{g.E(g.join_and(bits))}. " if len(tied) <= 3 else
                      f"{len(tied)} offers depend on the day: see each day below. ") if tied else "No offer is tied to a day this week. ")
                  + f"{len(every)} work{'s' if len(every) == 1 else ''} every day"
                  + (f"; {len(nodays)} don't name days" if nodays else "") + ". "
                  + (f"A new calendar month starts {g.fmt_dm(reset_day)}: the monthly limit restarts for "
                     f"{len(resets)} offer{'s' if len(resets) != 1 else ''}. " if reset_day else "")
                  + (f"{len(ends)} end{'s' if len(ends) == 1 else ''} in these 7 days." if ends else "No offer ends in these 7 days."))
    else:
        answer = f"<strong>{g.E(rng)}:</strong> no movie offer passes our checks right now."
    return rng, answer, tied


def calendar_page(site, offers: list, today: date):
    c = calendar_data(offers, today, 7 + SPARE_DAYS)
    movie, all_days = c["movie"], c["days"]
    days = all_days[:7]
    rng, answer, tied = _cal_answer(days, c, movie)
    # Decision 194: the browser starts the 7 days on the visitor's today (decision 162), so a page built from an
    # earlier check showed "14 Dec to 20 Dec" over a list of 15 to 21 Dec. The answer for each later start day is
    # written into an inert <template>; plan.js swaps it in with the list, so the summary always matches the days shown.
    alts = "".join(f'<template data-cl-ans="{w[0]["date"].isoformat()}" data-rng="{g.E(r)}">{a}</template>'
                   for w in (all_days[i:i + 7] for i in range(1, len(all_days) - 6))
                   for r, a, _ in [_cal_answer(w, c, movie)])
    grid = "".join(_day_cell(x, i >= 7) for i, x in enumerate(all_days))
    # decision 207: an offer that ends inside the 14 dates says so where the page lists it without a date
    until = lambda o: f"until {g.fmt_dm(o.valid_to)}" if o.valid_to and o.valid_to <= all_days[-1]["date"] else ""
    every = _list([(o, until(o), "") for o in c["every"]], 6, "cl-ul cl-list") if c["every"] else ""
    nod = _list([(o, until(o), "") for o in c["nodays"]], 6, "cl-ul cl-list") if c["nodays"] else ""
    first_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    over = lambda o: f" Ends {g.fmt_dm(o.valid_to)}, before the next restart." if not g.runs_on(o, first_next) else ""
    mq = "".join(f'<li><a href="{g.offer_path(o.id)}">{g.E(_short(o))}</a>: {g.E(g.low(g.often(o)))}. '
                 f'<q>{g.E(q)}</q>{g.E(over(o))}</li>' for o, q in c["resets"])
    roll = "".join(f'<li><a href="{g.offer_path(o.id)}">{g.E(_short(o))}</a>: {g.E(g.low(g.often(o)))}.</li>'
                   for o in c["rolling"])
    body = (f'<section class="wrap block" aria-labelledby="h-cal"><div class="sec-head"><h2 id="h-cal">The next 7 days</h2>'
            f'<p class="meta">Dates in IST, from our check on {g.E(g.fmt_day(site.now.astimezone(g.IST).date()))}</p></div>'
            f'<p class="cl-key-l"><span class="cl-k"><span class="cl-sw cl-sw-b" aria-hidden="true"></span>Book this day: the day you book counts.</span> '
            f'<span class="cl-k"><span class="cl-sw cl-sw-s" aria-hidden="true"></span>Show on this day: the day of the show counts.</span></p>'
            f'<ol class="cal" aria-label="Offers by day, {g.E(rng)}">{grid}</ol>'
            f'<p class="cl-stale" data-cl-stale hidden>These 7 days have passed. The plan updates after our next check. '
            f'<a href="/">See the current offers</a>.</p>{alts}</section>'
            + (f'<section class="wrap block" id="every-day" aria-labelledby="h-ev"><div class="sec-head"><h2 id="h-ev">Every day</h2></div>'
               f'<p class="cl-p">Their terms say any day of the week, so the date doesn\'t matter.</p>{every}</section>'
               if every else "")
            + (f'<section class="wrap block" aria-labelledby="h-nd"><div class="sec-head"><h2 id="h-nd">Days not stated</h2></div>'
               f'<p class="cl-p">The terms we read don\'t name days. Check the terms before you pick a date.</p>'
               f'{nod}</section>' if nod else "")
            + f'<section class="wrap block" id="monthly" aria-labelledby="h-mo"><div class="sec-head"><h2 id="h-mo">Monthly limits</h2></div>'
            + (f'<p class="cl-p">These terms put the limit on a calendar month, so it restarts on the 1st:</p>{_fold(mq, len(c["resets"]), "quotes")}'
               if mq else '<p class="cl-p">No offer we list puts its limit on a calendar month.</p>')
            + (f'<p class="cl-p">These have a monthly limit, but the terms don\'t say when the month starts, so we show no reset date:</p>'
               f'{_fold(roll, len(c["rolling"]), "offers")}' if roll else "")
            + f'</section>{spend_section(movie, today)}'
            f'<section class="wrap block" aria-labelledby="h-ck"><div class="sec-head"><h2 id="h-ck">Before you pay</h2></div>'
            f'{checklist([o for o in offers if not g.no_day_left(o, today)] or offers, open_=True, head="Five checks for this weekend")}</section>'
            f'<section class="wrap block"><ul class="links"><li><a href="/">Every offer that passes our checks</a></li>'
            f'<li><a href="/how-we-check/">How we check</a></li></ul></section>')
    key = g.facts(movie) + days[0]["date"].isoformat()
    stamp = g.stamp_of(movie) if movie else site.now
    desc = calendar_desc(site, rng, stamp, tied, c["every"]) if movie else (
        f"Movie ticket offers for {rng}, day by day: which to book on which day, booking day vs show day, "
        f"and when monthly limits restart. From the official terms.")
    kind, shown_at, note = g.list_stamp(site, movie, today) if movie else ("Updated", stamp, "")   # decision 189
    return g.Page("/calendar/", "Movie ticket offers this week: plan by day · FDFS", desc,
                  "Movie ticket offers this week, <em>day by day.</em>", answer, body,
                  [("Offers", "/"), ("Calendar", "/calendar/")], kind, shown_at, key, stamp_note=note,
                  css=CAL_CSS + BP_CSS, js=plan_js())
