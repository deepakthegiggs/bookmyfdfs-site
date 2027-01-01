"""Decision 217 (30 Dec 2026, owner: "Eg I own hdfc infinia and majorly I check for that specific card offer rather than
bank offer alone"): find my card. Every card a bank lists gets an answer, including "no movie ticket offer".

Rules:
- data/cards.json holds the banks' own card lists: the name, credit/debit/prepaid/forex, the card's page, and what we
  read there with the date. It never holds an offer we checked: those come from the shown offers, matched by the exact
  card name and card type ("Elite" is not "Elite Plus").
- "No movie ticket offer" is said only with the date we read the bank's page for that card. A page we couldn't open, or
  haven't, reads "Not checked yet": never "none".
- A benefit seen on a bank's page that the checks haven't confirmed is "Spotted", with the bank's page and no numbers.
- One page a bank, not one a card: a card gets its own page only when there is something to say (page: in the data), or
  through page_card() when it has a checked offer.
- No FAQPage markup, no scores, no "best".
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

g = None  # fdfs_site, set by it on import

HUB = "/cards/"
INDEX = "/cards/index.json"
SIDES = ("credit", "debit", "prepaid", "forex")
SIDE_WORD = {"credit": "credit card", "debit": "debit card", "prepaid": "prepaid card", "forex": "forex card"}
BLOCKED_HOSTS = ("bookmyshow", "district.in", "pvrcinemas", "pvrinox", "inoxmovies", "paytm")

CSS = (".fc{position:relative;max-width:560px;margin:0 0 16px}.fc label{display:block;font-weight:700;margin:0 0 6px}"
       ".fc input{width:100%;min-height:48px;padding:0 14px;border:1px solid var(--line);border-radius:14px;background:var(--surface);"
       "color:var(--text);font:inherit;font-size:16px}"
       ".cl{list-style:none;margin:0;padding:0}.cl li{padding:10px 0;border-top:1px solid var(--line)}.cl b{display:block}"
       ".cl span{font-size:var(--t-sm,.9rem);color:var(--text-2)}.cl li:target{outline:2px solid var(--accent-line);outline-offset:4px;border-radius:8px}"
       ".cn{columns:2 240px;padding-left:1.2em}.cn li{break-inside:avoid;padding:2px 0}")
# The results list, shared by the home search, the bank pages and /cards/: small enough to ride with the script.
R_CSS = (".fc-r{list-style:none;margin:8px 0 12px;padding:0;border:1px solid var(--line);border-radius:14px;background:var(--surface);overflow:hidden}"
         ".fc-r[hidden]{display:none}.fc-r a,.fc-r p{display:block;margin:0;min-height:44px;padding:10px 14px;color:var(--text);text-decoration:none}"
         ".fc-r li+li{border-top:1px solid var(--line)}.fc-r a:hover{background:var(--surface-2)}.fc-r b{display:block}"
         ".fc-r span{font-size:var(--t-xs);color:var(--text-2)}")

# One script for every place that has a [data-fc] box. It reads /cards/index.json once, on first use, from this site;
# what is typed stays in the page.
FIND_JS = ("(function(){var B=document.querySelectorAll('[data-fc]');if(!B.length)return;var I=null,P=null,"
           "c=document.createElement('style');c.textContent=R_CSS_JSON;document.head.appendChild(c);"
           "var S=/^(credit|debit|prepaid|forex|card|cards|bank|offer|offers|movie|movies|ticket|tickets|the|my|on|for)$/,"
           "Z=/ (credit|debit|prepaid|forex) card$/i;"
           "function N(s){return s.toLowerCase().replace(/&/g,' and ').replace(/\\+/g,' plus ').replace(/[^a-z0-9₹]+/g,' ').trim()}"
           "function load(){return P||(P=fetch('" + INDEX + "').then(function(r){return r.json()}).then(function(j){"
           "I=j.c.map(function(x){var b=j.b[x[0]];return{b:b,n:x[1],s:x[2],a:j.a[x[3]]||x[3],u:x[4],k:' '+N(b[1]+' '+b[2]+' '+x[1]+' '+(x[5]||'')),w:N(x[1].replace(Z,'')),o:N(x[1].replace(Z,'').replace(b[2],''))}})},"
           "function(){P=null}))}"
           "[].forEach.call(B,function(f){var q=document.getElementById(f.dataset.fc),r=f.querySelector('.fc-r'),bank=f.dataset.bank,min=+f.dataset.min||1;if(!q||!r)return;"
           "function li(a,b,u){var l=document.createElement('li'),e=document.createElement(u?'a':'p'),t=document.createElement('b');if(u)e.href=u;t.textContent=a;e.appendChild(t);"
           "if(b){var s=document.createElement('span');s.textContent=b;e.appendChild(s)}l.appendChild(e);r.appendChild(l)}"
           "function show(){var v=N(q.value),all=v.split(' '),w=all.filter(function(y){return y&&!S.test(y)});r.textContent='';"
           "if(!w.length||v.length<min){r.hidden=true;return}if(!I){load().then(function(){if(I)show()});return}"
           "var side=/\\bdebit\\b/.test(v)?1:/\\bcredit\\b/.test(v)?0:-1,"
           "M=I.filter(function(x){return(!bank||x.b[0]===bank)&&(side<0||x.s===side)&&w.every(function(y){return x.k.indexOf(' '+y)>-1})}),"
           "z=w.join(' ');M.sort(function(a,b){function p(x){return x.w===z||x.o===z?0:x.w.indexOf(z)===0||x.o.indexOf(z)===0?1:2}return p(a)-p(b)});"
           # the home box also searches offers, so a bank name alone lists offers there and only points at the bank's cards
           "var only=M.length>5&&M.every(function(x){return x.b[0]===M[0].b[0]});"
           "M.slice(0,f.dataset.max?+f.dataset.max:6).forEach(function(x){li(x.n,x.a,x.u)});"
           "if(only)li('All '+M[0].b[1]+' cards','',M[0].b[3]);"
           "if(!M.length){if(f.dataset.quiet){r.hidden=true;return}li('No card by that name in our list',bank?'Check the name printed on your card':'Check the name printed on your card, or pick your bank below')}r.hidden=false}"
           "q.addEventListener('focus',load,{once:true});q.addEventListener('input',show);if(!q.value&&!f.dataset.quiet){"
           "var u=/[?&]q=([^&]*)/.exec(location.search);if(u)try{q.value=decodeURIComponent(u[1].replace(/\\+/g,' ')).slice(0,80)}catch(e){}}if(q.value)show()})})();")
FIND_JS = FIND_JS.replace("R_CSS_JSON", json.dumps(R_CSS))
SCRIPT = "/assets/cards.js"


def load(root: Path) -> dict | None:
    f = Path(root) / "data/cards.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    seen = set()
    for b in d["banks"]:
        if b["id"] in seen:
            raise SystemExit(f"cards.json: {b['id']} is listed twice")
        seen.add(b["id"])
        names = set()
        for c in b["cards"]:
            if c["s"] not in SIDES:
                raise SystemExit(f"cards.json: {b['id']} {c['n']}: unknown card type {c['s']}")
            k = anchor(c)
            if k in names:
                raise SystemExit(f"cards.json: {b['id']} lists {c['n']} ({c['s']}) twice")
            names.add(k)
            for x in ("none", "points"):
                if x in c and (not c.get("u") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", c[x])):
                    raise SystemExit(f"cards.json: {b['id']} {c['n']}: '{x}' needs the bank's page and the date it was read")
        for r in b["cards"] + b.get("vouchers", []):
            if r.get("u"):
                host = (g.urlparse(r["u"]).hostname or "").lower()
                if not r["u"].startswith("https://") or any(x in host for x in BLOCKED_HOSTS):
                    raise SystemExit(f"cards.json: {b['id']}: not a bank page we may use ({r['u']})")
    return d


def slugify(s: str) -> str:
    s = s.lower().replace("+", " plus ").replace("&", " and ").replace("₹", "r")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def anchor(c: dict) -> str:
    return f"{slugify(c['n'])}-{c['s']}"


def bank_path(bid: str) -> str:
    return f"{HUB}{bid}/"


def own_path(b: dict, c: dict) -> str:
    """A card's own page. Under its bank's list, not /card/: those pages are for cards with a checked offer."""
    return f"{bank_path(b['id'])}{c['page']}/"


_DROP = {"credit", "debit", "card", "cards", "bank", "the"}


def key(b: dict, name: str) -> str:
    """How a card in an offer's terms and a card on the bank's list are matched: the whole name, minus "card" and this
    bank's own words ("FIRST Select" is IDFC FIRST's Select; "Regalia First" stays itself at HDFC). Exact, never "contains"."""
    def words(s):
        return re.sub(r"[^a-z0-9₹]+", " ", s.lower().replace("+", " plus ").replace("&", " and ")).split()
    drop = _DROP | {w for i in [b["short"], b["name"], *b["issuers"]] for w in words(i)} - {"of"}
    w = words(name)
    return " ".join(x for x in w if x not in drop) or " ".join(w)


def keys(b: dict, c: dict) -> set:
    return {key(b, x) for x in [c["n"]] + c.get("aka", [])}


def offer_keys(b: dict, o, v: str) -> set:
    """A card named in an offer, also with the network its terms give: PNB's LUXURA is a RuPay card and a Visa card with
    different offers."""
    net = o.raw.get("network")
    return {key(b, v)} | ({key(b, f"{v} {net}")} if net else set())


def offers_for(b: dict, c: dict, offers: list) -> tuple[list, list, list]:
    """(offers that name this card, offers on every card of this bank, offers on 'select' cards the terms don't list)."""
    if c["s"] not in ("credit", "debit"):
        return [], [], []
    ks = keys(b, c)
    mine = [o for o in offers if o.is_bank and o.is_movie and o.issuer in b["issuers"] and o.instrument == c["s"]]
    own = [o for o in mine if o.variants_scope == "listed" and any(offer_keys(b, o, v) & ks for v in o.variants)]
    return (own, [o for o in mine if o.variants_scope == "all"], [o for o in mine if o.variants_scope == "unstated"])


def said(o, today: date) -> str:
    """One offer in one line: what you save, on which app, what to do first, how often, and an end that is near
    ('2nd ticket free, up to ₹250 on District: use the card once the month before; once a month')."""
    gate, often = g.gate_short(o, today), g.often(o)
    end = g.ends_text(o.valid_to, today).partition(" ·")[0] if o.valid_to and (o.valid_to - today).days <= g.CD_DAYS else ""
    if end == "Last day":
        end = "today is the last day"
    more = [x for x in (gate, g.low(often) if often else "", g.low(end) if end else "") if x]
    return f"{g.what(o)}, {g.cap(o)} on {g.app_name(o)}" + (f": {'; '.join(more)}" if more else "")


def gone_for(site, b: dict, c: dict) -> list:
    """Decision 218: the last checked offers for this very card that we no longer show, the latest end first."""
    if c["s"] not in ("credit", "debit"):
        return []
    ks = keys(b, c)
    own = [o for o in getattr(site, "gone_offers", []) if o.is_bank and o.is_movie and o.issuer in b["issuers"]
           and o.instrument == c["s"] and o.variants_scope == "listed" and any(offer_keys(b, o, v) & ks for v in o.variants)]
    return sorted(own, key=lambda o: (o.valid_to or date.min, o.checked_at, o.id), reverse=True)


def day(iso_: str) -> str:
    return g.fmt_day(date.fromisoformat(iso_))


def vouchers_for(b: dict, c: dict, today: date) -> list:
    """Gift voucher deals the bank's page ties to this card by name (not the 'other cards' groups)."""
    return [v for v in b.get("vouchers", []) if c["n"] in v.get("cards", []) and v["s"] == c["s"] and date.fromisoformat(v["to"]) >= today]


def voucher_text(vs: list) -> str:
    """'gift vouchers for PVR (10% off and 5X reward points) and Cinepolis (…) until 31 Jan 2027'"""
    until = f" until {day(max(v['to'] for v in vs))}"
    if len({v["what"] for v in vs}) == 1:
        return f"{vs[0]['what']} on {g.join_and([v['brand'] for v in vs])} gift vouchers{until}"
    return "gift vouchers for " + g.join_and([f"{v['brand']} ({v['what']})" for v in vs]) + until


def answer(site, b: dict, c: dict, offers: list, today: date) -> dict:
    """One card's answer: {"state", "text" (plain), "u" (the best page for it)}. States: checked, spotted, none, points, open."""
    own, every, maybe = offers_for(b, c, offers)
    here = f"{bank_path(b['id'])}#{anchor(c)}"
    tail = ""
    if every and not own:
        o = min(every, key=g.use_order)
        tail = f" {b['short']}'s offer for every {c['s']} card counts: {g.what(o)}, {g.cap(o)} on {g.app_name(o)}."
    if maybe and not own and not every:
        o = maybe[0]
        tail = (f" {b['short']}'s offer for select {c['s']} cards has no usable day left before it ends on {g.fmt_day(o.valid_to)}."
                if g.no_day_left(o, today) else f" {b['short']} also has an offer for select {c['s']} cards and doesn't list which.")
    if not own and not every and not maybe and c["s"] in ("credit", "debit"):   # decision 218: the bank-wide offer that just ended
        old = [o for o in getattr(site, "gone_offers", []) if o.is_bank and o.is_movie and o.issuer in b["issuers"] and o.instrument == c["s"]
               and o.variants_scope in ("all", "unstated") and o.valid_to and o.valid_to < today]
        if old:
            o = max(old, key=lambda o: (o.valid_to, o.id))
            tail = f" {b['short']}'s offer for {'every' if o.variants_scope == 'all' else 'select'} {c['s']} card{'' if o.variants_scope == 'all' else 's'} ended {g.fmt_day(o.valid_to)}."
    vs = vouchers_for(b, c, today)
    if vs:
        tail += f" Also {voucher_text(vs)}."
    if own:
        rows = sorted(own, key=g.use_order)
        text = ". ".join(t[:1].upper() + t[1:] for t in (said(o, today) for o in rows))
        paths = [p for o in rows for v in o.variants if offer_keys(b, o, v) & keys(b, c)
                 for p in [g.card_path_of(o, v)] if g.site_card_name(site, p)]
        return {"state": "checked", "text": f"{text[:1].upper()}{text[1:]}.{tail}", "u": (paths or [g.offer_path(rows[0].id)])[0], "rows": rows}
    if every:
        o = min(every, key=g.use_order)
        t = said(o, today)
        return {"state": "checked", "text": f"{t[:1].upper()}{t[1:]}. It covers every {b['short']} {c['s']} card.",
                "u": g.offer_path(o.id), "rows": every}
    u = own_path(b, c) if c.get("page") else here
    gone = gone_for(site, b, c)
    read = max(c.get("none", ""), c.get("points", ""))
    if gone and read <= gone[0].checked_at.astimezone(g.IST).date().isoformat():      # decision 218: say it ended and when, never "spotted" or "not checked", which reads as if it might still work
        o = gone[0]
        was = f"{g.what(o)}, {g.cap(o)} on {g.app_name(o)}"
        over = bool(o.valid_to and o.valid_to < today)
        text = (f"Ended {g.fmt_day(o.valid_to)}: {was}. We'll show a new one once the bank publishes its terms." if over else
                f"Not shown now: {was}. We couldn't confirm it on the bank's page again after {day(o.checked_at.astimezone(g.IST).date().isoformat())}.")
        paths = [p for v in o.variants for p in [g.card_path_of(o, v)] if offer_keys(b, o, v) & keys(b, c) and p in site.gone_paths]
        return {"state": "ended", "text": f"{text}{tail}", "u": (paths or [g.offer_path(o.id)])[0], "rows": gone}
    if "seen" in c and (not c.get("seen_to") or date.fromisoformat(c["seen_to"]) >= today):
        on = f" on {g.join_and(c['seen'])}" if c["seen"] else ""
        return {"state": "spotted", "text": f"Spotted: the bank describes a movie offer{on}. We haven't confirmed its terms yet.{tail}", "u": u}
    if c.get("seen") and c.get("seen_to"):   # decision 222: the bank's own page gave the last day, and it has passed
        return {"state": "ended", "text": f"Ended {day(c['seen_to'])}, the last day on the bank's page: a movie offer on {g.join_and(c['seen'])}. We hadn't checked its terms.{tail}",
                "u": u, "rows": []}
    if "none" in c:
        return {"state": "none", "text": f"No movie ticket offer on the bank's page for this card, read {day(c['none'])}.{tail}", "u": u}
    if "points" in c:
        return {"state": "points", "text": f"No money off tickets on the bank's page for this card, only points or cashback on the spend, read {day(c['points'])}.{tail}", "u": u}
    return {"state": "open", "text": f"Not checked yet.{tail}", "u": u}


def row_text(c: dict, a: dict) -> str:
    """The same answer on the bank's own page, where the section heading already says the first half."""
    _, dot, rest = a["text"].partition(". ")
    if a["state"] == "spotted":
        first = f"On {g.join_and(c['seen'])}." if c["seen"] else ""
        return " ".join(x for x in (first, rest.partition("terms yet.")[2].strip()) if x)
    if a["state"] == "ended":
        return a["text"]
    if a["state"] in ("none", "points"):
        return " ".join(x for x in ("Points or cashback on the spend only." if a["state"] == "points" else "", f"Read {day(c[a['state']])}.", rest) if x)
    return rest if a["state"] == "open" else a["text"]


def bank_cards(name: str, n: int = 2) -> str:
    """'HDFC Bank cards', but 'SBI Cards' and 'BOBCARD credit cards': a name that already ends in Card doesn't say it twice."""
    many = "s" if n != 1 else ""
    if name == "BOBCARD":
        return f"{name} credit card{many}"
    return f"{name}{many}" if name.endswith(" Card") else f"{name} card{many}"


def called(b: dict, c: dict) -> str:
    """The card's name as someone would say it: 'ICICI Coral credit card', 'SBI Card ELITE'."""
    if c.get("call"):
        return f"{c['call']} {SIDE_WORD[c['s']]}"
    n = c["n"] if b["short"].split()[0].lower() in c["n"].lower().split() else f"{b['short']} {c['n']}"
    return n if re.search(r"\bcard\b", c["n"], re.I) else f"{n} {SIDE_WORD[c['s']]}"


def bank_rows(site, b: dict, offers: list, today: date) -> list:
    """[(card, answer)] for a bank: its own list plus any card an offer names that the list misses."""
    rows = [(c, answer(site, b, c, offers, today)) for c in b["cards"]]
    have = {(k, c["s"]) for c in b["cards"] for k in keys(b, c)}
    for o in sorted(offers + getattr(site, "gone_offers", []), key=lambda o: o.id):
        if o.is_bank and o.is_movie and o.issuer in b["issuers"] and o.variants_scope == "listed":
            for v in o.variants:
                mine = {(k, o.instrument) for k in offer_keys(b, o, v)}
                if not mine & have:
                    have |= mine
                    c = {"n": g.variant_name(v), "s": o.instrument, "aka": [v]}
                    rows.append((c, answer(site, b, c, offers, today)))
    return rows


def all_banks(site, d: dict, offers: list) -> list:
    """The banks with a card list, then banks we know only from their checked offers (no page here, only in the search)."""
    have = {i for b in d["banks"] for i in b["issuers"]}
    out = list(d["banks"])
    for o in sorted(offers + getattr(site, "gone_offers", []), key=lambda o: o.issuer):
        if o.is_bank and o.is_movie and o.issuer not in have:
            have.add(o.issuer)
            out.append({"id": o.slug, "name": site.bank_name(o.issuer), "short": o.issuer, "issuers": [o.issuer], "cards": [], "bare": True})
    return out


def index_json(site, d: dict, offers: list, today: date) -> str:
    """{"b": [[id, name, short, page]], "a": {code: text}, "c": [[bank, card, side, answer or code, page, other names]]}.
    The two answers most cards share are sent once."""
    banks, cards, codes = [], [], {}
    for i, b in enumerate(all_banks(site, d, offers)):
        banks.append([b["id"], b["name"], b["short"], f"/bank/{b['id']}/" if b.get("bare") else bank_path(b["id"])])
        for c, a in bank_rows(site, b, offers, today):
            t = codes.setdefault(a["text"], str(len(codes)))
            row = [i, called(b, c), SIDES.index(c["s"]), t, a["u"]]
            aka = " ".join(x for x in [c["n"]] + c.get("aka", []) if x.lower() not in called(b, c).lower())
            cards.append(row + [aka] if aka else row)
    return json.dumps({"b": banks, "a": {v: k for k, v in codes.items()}, "c": cards}, ensure_ascii=False, separators=(",", ":")) + "\n"


def script_tag() -> str:
    return f'<script src="{SCRIPT}?v={g.content_hash(FIND_JS)[:8]}" defer></script>'


def find_box(b: dict | None = None) -> str:
    """The search box. Without JavaScript the form opens /cards/, where every bank's list is a link."""
    E = g.E
    lab = (f"Find your {bank_cards(b['short'], 1)}" + (", for example Infinia" if b["id"] == "hdfc-bank" else "")) if b else "Find your card, for example HDFC Infinia"
    data = f' data-bank="{b["id"]}"' if b else ""
    return (f'<form class="fc" action="{HUB}" role="search" data-fc="fc-q"{data}><label for="fc-q">{E(lab)}</label>'
            f'<input id="fc-q" name="q" type="search" autocomplete="off" spellcheck="false" enterkeyhint="search" maxlength="80">'
            f'<ul class="fc-r" hidden></ul></form>')


def home_results() -> str:
    """Under the home page's own search box: the answer for the card typed there, including a card with no offer."""
    return '<div data-fc="q" data-min="3" data-max="4" data-quiet="1"><ul class="fc-r" hidden aria-label="Your card"></ul></div>'


def home_link(d: dict | None) -> str:
    n = sum(len(b["cards"]) for b in d["banks"])
    return (f'<p class="days-cal"><a href="{HUB}">Find your card in the list of {n}, with or without an offer {g.icon("arrow")}</a></p>')


def for_bank(d: dict | None, issuer: str) -> dict | None:
    return next((b for b in d["banks"] if issuer in b["issuers"]), None) if d else None


def bank_section(site, issuer: str) -> str:
    """On /bank/<bank>/: the search box and the way to the bank's full card list."""
    b = for_bank(getattr(site, "cards_list", None), issuer)
    if not b:
        return ""
    return (f'<section class="wrap block" aria-labelledby="h-fc"><div class="sec-head"><h2 id="h-fc">Have a different {g.E(bank_cards(b["short"], 1))}?</h2>'
            f'<a class="more" href="{bank_path(b["id"])}">All {len(b["cards"])} cards</a></div>{find_box(b)}'
            + "".join(f'<p><a href="{own_path(b, c)}">Does {g.E(c.get("call") or c["n"])} have a movie offer?</a></p>' for c in b["cards"] if c.get("page"))
            + f"</section>{script_tag()}")


def still_listed(site, issuer: str, today: date) -> list:
    """Decision 222: [(card, apps)] the bank's own pages still describe a movie offer for, though none of its offers passes
    our checks now. Spotted: named, never counted or given a number."""
    b = for_bank(getattr(site, "cards_list", None), issuer)
    return [(c, c["seen"]) for c, a in (bank_rows(site, b, site.offers, today) if b else []) if a["state"] == "spotted" and c["seen"]]


def still_listed_text(issuer: str, rows: list) -> str:
    """'HSBC's own pages still describe a movie offer for Taj (BookMyShow) and TravelOne (District). We haven't confirmed those terms.'"""
    if not rows:
        return ""
    names = [f"{c['n']} ({g.join_and(apps)})" for c, apps in rows[:4]] + ([f"{len(rows) - 4} more"] if len(rows) > 4 else [])
    return f"{issuer}'s own pages still describe a movie offer for {g.join_and(names)}. We haven't confirmed those terms yet."


def li(c: dict, a: dict, short: bool = False) -> str:
    E = g.E
    kind = f' <span>{E(SIDE_WORD[c["s"]])}{", closed to new applicants" if c.get("closed") else ""}</span>'
    name = f'<a href="{a["u"]}">{E(c["n"])}</a>' if "#" not in a["u"] else E(c["n"])
    src = f' {g.ext(c["u"], "Bank page", sr="official page")}' if c.get("u") and a["state"] in ("spotted", "none", "points") else ""
    return f'<li id="{anchor(c)}"><b>{name}{kind}</b><span>{E(row_text(c, a) if short else a["text"])}{src}</span></li>'


def vouchers_block(b: dict, today: date) -> str:
    """Gift voucher deals on the bank's own page: quoted, dated, never called a ticket offer."""
    E = g.E
    vs = [v for v in b.get("vouchers", []) if date.fromisoformat(v["to"]) >= today]
    if not vs:
        return ""
    groups: dict = {}
    for v in vs:
        groups.setdefault(v.get("group") or g.join_and(v["cards"]), []).append(v)
    rows = [[E(k), "<br>".join(f'{g.ext(v["u"], E(v["brand"]), sr="official page")}: “{E(v["quote"])}”' for v in x), E(day(max(v["to"] for v in x)))]
            for k, x in groups.items()]
    return (f'<section class="wrap block" aria-labelledby="h-v"><div class="sec-head"><h2 id="h-v">Cinema gift vouchers</h2></div>'
            f'<div class="prose"><p>{E(b["short"])} also lists deals on cinema gift vouchers. You buy the voucher first and use it to pay '
            f'later, so this isn\'t money off at the ticket checkout. Read {E(day(max(v["read"] for v in vs)))}.</p></div>'
            + g.table(rows, ["Cards", "What the bank's page says", "Valid till"], f"{E(b['name'])} gift voucher deals") + "</section>")


def bank_page(site, b: dict, offers: list, today: date):
    E = g.E
    rows = bank_rows(site, b, offers, today)
    by = {s: [(c, a) for c, a in rows if a["state"] == s] for s in ("checked", "ended", "spotted", "none", "points", "open")}
    n, nc = len(rows), len(by["checked"])
    none = by["none"] + by["points"]
    path = bank_path(b["id"])
    bp = next((f"/bank/{o.slug}/" for o in offers if o.is_bank and o.issuer in b["issuers"] and any(s == o.slug for s, _ in site.banks)), None)
    first = (f"<strong>{nc} of the {n} {E(bank_cards(b['name']))} on this list {'has' if nc == 1 else 'have'} a movie ticket offer we checked.</strong>"
             if nc else f"<strong>None of the {n} {E(bank_cards(b['name']))} on this list has a movie ticket offer we have checked yet.</strong>")
    bits = []
    if by["ended"]:
        k = len(by["ended"])
        bits.append(f"{k} had an offer that ended or that we no longer show")
    if by["spotted"]:
        k = len(by["spotted"])
        bits.append(f"{k} more {'has' if k == 1 else 'have'} an offer on the bank's page that we haven't confirmed yet")
    if none:
        k = len(none)
        bits.append(f"{k} {'has' if k == 1 else 'have'} no ticket offer on {'its' if k == 1 else 'their'} own page")
    if by["open"]:
        bits.append(f"{len(by['open'])} we haven't checked yet")
    ans = first + (f" {E(g.join_and(bits))}." if bits else "") + " Find yours below."
    secs = f'<section class="wrap block" aria-label="Find your card">{find_box(b)}</section>'

    def sec(hid, title, items, intro=""):
        if not items:
            return ""
        return (f'<section class="wrap block" aria-labelledby="{hid}"><div class="sec-head"><h2 id="{hid}">{E(title)}</h2>'
                f'<p class="meta">{len(items)} card{"s" if len(items) != 1 else ""}</p></div>'
                + (f'<div class="prose"><p>{intro}</p></div>' if intro else "") + f'<ul class="cl">{"".join(li(c, a, True) for c, a in items)}</ul></section>')
    secs += sec("h-c", "Cards with a movie ticket offer", by["checked"], f'Checked against the bank\'s terms. <a href="{bp}">See every condition</a>.' if bp else "")
    secs += sec("h-g", "Ended or no longer shown", by["ended"], "A linked card shows what the terms said, and current offers to use instead.")
    secs += sec("h-s", "Spotted, not confirmed yet", by["spotted"], "The bank's own page describes a movie benefit. Read its terms before you rely on it.")
    secs += vouchers_block(b, today)
    secs += sec("h-n", "Cards with no movie ticket offer", none, "We read the bank's page for each of these cards on the date shown.")
    if by["open"]:
        lis = "".join(f'<li id="{anchor(c)}">{E(c["n"])} ({E(SIDE_WORD[c["s"]])}{", closed to new applicants" if c.get("closed") else ""})'
                      + (f'. {E(row_text(c, a))}' if row_text(c, a) else "") + "</li>" for c, a in by["open"])
        secs += (f'<section class="wrap block" aria-labelledby="h-u"><div class="sec-head"><h2 id="h-u">Not checked yet</h2>'
                 f'<p class="meta">{len(by["open"])} cards</p></div><div class="prose"><p>These are on the bank\'s list. We haven\'t read their terms, '
                 f'so we can\'t say yes or no.</p></div><ul class="cn">{lis}</ul></section>')
    more = (f'<li><a href="{HUB}">Every bank\'s cards</a></li>' + (f'<li><a href="{bp}">{E(b["name"])} movie offers</a></li>' if bp else "")
            + '<li><a href="/best-card-for-movie-tickets/">Best card for movie tickets</a></li>'
            + "".join(f'<li><a href="{p}">{E(lab)}</a></li>' for p, lab in site.slices))
    secs += (f'<section class="wrap block" aria-labelledby="h-mo"><div class="sec-head"><h2 id="h-mo">More</h2></div><ul class="links">{more}</ul></section>')
    title = g.fit_title_n([f"{bank_cards(b['name'])}: which have a movie ticket offer?", f"{bank_cards(b['name'])} with a movie offer", f"{bank_cards(b['short'])} with a movie offer"], 65)
    names = [c["n"] for c, _ in by["checked"]][:4]
    desc = (f"All {n} {bank_cards(b['name'])} we found, and whether each has a movie ticket offer. "
            + (f"Checked offers: {g.join_and(names + ([f'{nc - 4} more'] if nc > 4 else []))}. " if names else "")
            + "Find your card by name, including cards with no offer.")
    # the shown dates are content here: a card re-read on a new day is news to its holder
    k = json.dumps([[c["n"], c["s"], a["text"]] for c, a in rows], ensure_ascii=False) + json.dumps([v for v in b.get("vouchers", []) if date.fromisoformat(v["to"]) >= today], sort_keys=True)
    return g.Page(path, title, desc, f"Does your {E(bank_cards(b['name'], 1))} have a movie ticket offer?", ans, secs + script_tag(),
                  [("Offers", "/"), ("Find your card", HUB), (bank_cards(b['name']), path)], "Updated", site.now, k, css=CSS)


def hub_page(site, d: dict, offers: list, today: date):
    E = g.E
    lis, tot, chk = "", 0, 0
    for b in sorted(d["banks"], key=lambda b: b["name"].lower()):
        rows = bank_rows(site, b, offers, today)
        nc = sum(a["state"] == "checked" for _, a in rows)
        tot, chk = tot + len(rows), chk + nc
        lis += (f'<li><b><a href="{bank_path(b["id"])}">{E(b["name"])}</a></b><span>{len(rows)} cards'
                + (f', {nc} with a checked offer' if nc else "") + "</span>"
                + "".join(f' <span><a href="{own_path(b, c)}">{E(c.get("call") or c["n"])}</a></span>' for c in b["cards"] if c.get("page")) + "</li>")
    ans = (f"<strong>Type your card's name to see if it has a movie ticket offer.</strong> We list {tot} cards from {len(d['banks'])} banks. "
           f"{chk} have an offer we checked. For the rest we say what the bank's page says, or that we haven't checked it yet.")
    body = (f'<section class="wrap block" aria-label="Find your card">{find_box()}</section>'
            f'<section class="wrap block" aria-labelledby="h-b"><div class="sec-head"><h2 id="h-b">Or pick your bank</h2></div><ul class="cl">{lis}</ul></section>'
            f'<section class="wrap block" aria-labelledby="h-h"><div class="sec-head"><h2 id="h-h">What the answers mean</h2></div><div class="prose"><ul>'
            f'<li><strong>An offer with its cap:</strong> we checked it against the bank\'s terms.</li>'
            f'<li><strong>Spotted:</strong> the bank\'s page describes a movie offer and we haven\'t confirmed its terms.</li>'
            f'<li><strong>No movie ticket offer:</strong> we read the bank\'s page for that card on the date shown and it has none.</li>'
            f'<li><strong>Not checked yet:</strong> we know the card exists and haven\'t read its terms.</li></ul>'
            f'<p>Can\'t find your bank? We haven\'t listed its cards yet. <a href="/how-we-check/">How we check</a></p></div></section>')
    title = g.fit_title_n(["Find your card: does it have a movie ticket offer?", "Find your card's movie offer"], 65)
    desc = (f"Search {tot} credit and debit cards from {len(d['banks'])} Indian banks by name and see if yours has a movie ticket offer, "
            f"including cards with none.")
    k = lis + ans
    return g.Page(HUB, title, desc, "Does your card have a <em>movie offer?</em>", ans, body + script_tag(),
                  [("Offers", "/"), ("Find your card", HUB)], "Updated", site.now, k, css=CSS)


def card_page(site, b: dict, c: dict, offers: list, today: date):
    """A card people search for by name that has no checked ticket offer of its own but does have something to say."""
    E = g.E
    a = answer(site, b, c, offers, today)
    call = c.get("call") or f"{b['short']} {c['n']}"
    path = own_path(b, c)
    vs = vouchers_for(b, c, today)
    vt = (f" {b['short']} does list {'two gift voucher deals' if len(vs) == 2 else 'a gift voucher deal' if len(vs) == 1 else f'{len(vs)} gift voucher deals'} "
          f"for it until {day(max(v['to'] for v in vs))}: " + "; ".join(f"{v['brand']} vouchers with {v['what']}" for v in vs) + ".") if vs else ""
    if a["state"] == "checked":
        ans = f"<strong>Yes.</strong> {E(a['text'])}"
    elif a["state"] == "none":
        ans = f"<strong>Not on the ticket itself.</strong> {E(b['name'])}'s page for this card, read {E(day(c['none']))}, has no movie ticket offer.{E(vt)}"
    else:
        ans = f"<strong>We can't say yet.</strong> {E(a['text'])}"
    secs = ""
    if a["state"] == "checked":
        secs += ('<section class="wrap block" aria-labelledby="h-o"><div class="sec-head"><h2 id="h-o">The offer</h2></div><div class="rc-grid">'
                 + "".join(g.mini_receipt(site, o, today) for o in a["rows"]) + "</div></section>")
    if vs:
        rows = [[g.ext(v["u"], E(v["brand"]) + " gift voucher", sr="official page"), E(v["what"]), f'“{E(v["quote"])}”', E(day(v["to"]))] for v in vs]
        cap = c.get("cap")
        secs += (f'<section class="wrap block" aria-labelledby="h-v"><div class="sec-head"><h2 id="h-v">What {E(call)} gets on cinema vouchers</h2></div>'
                 + g.table(rows, ["Voucher", "Benefit", "In the bank's words", "Valid till"], f"{E(call)} gift voucher deals, read {E(day(max(v['read'] for v in vs)))}")
                 + '<div class="prose"><ul><li>You buy the voucher first and use it to pay later. It isn\'t a discount at the ticket checkout.</li>'
                 + (f'<li>{E(cap["text"])} {g.ext(cap["u"], "The bank’s terms", sr="official terms")}: “{E(cap["quote"])}”</li>' if cap else "")
                 + '<li>The bank\'s page doesn\'t say where each voucher can be used. Check that on the voucher before you buy.</li></ul></div></section>')
    # the same bank's cards that do have a checked ticket offer: what someone with two cards should use instead
    sib = [(x, y) for x, y in bank_rows(site, b, offers, today) if y["state"] == "checked" and x is not c]
    if sib:
        secs += (f'<section class="wrap block" aria-labelledby="h-s"><div class="sec-head"><h2 id="h-s">{E(bank_cards(b["short"]))} that do have a ticket offer</h2></div>'
                 f'<ul class="cl">{"".join(li(x, y) for x, y in sib)}</ul></section>')
    ways = "".join(f'<li><a href="{p}">{E(n)} offers</a></li>' for p, n in site.apps) + "".join(f'<li><a href="{p}">{E(lab)}</a></li>' for p, lab in site.slices)
    secs += (f'<section class="wrap block" aria-labelledby="h-w"><div class="sec-head"><h2 id="h-w">Have another card?</h2></div>'
             f'{find_box()}<ul class="links"><li><a href="{bank_path(b["id"])}">Every {E(b["name"])} card</a></li>{ways}</ul></section>')
    read = c.get("none") or c.get("points")
    if read and c.get("u"):
        secs += (f'<section class="wrap block" aria-labelledby="h-r"><div class="sec-head"><h2 id="h-r">What we read</h2></div><div class="prose"><p>'
                 f'{g.ext(c["u"], E(b["name"]) + "’s page for this card", sr="official page")}, on {E(day(read))}. '
                 f'If the bank adds a movie offer, it will show here once we have checked its terms. <a href="/corrections/">Tell us if this is wrong</a>.</p></div></section>')
    title = g.fit_title_n([f"{call} movie offer: BookMyShow, District and PVR", f"{call} movie ticket offer", f"{call} movie offer"], 65)
    desc = re.sub(r"<[^>]+>", "", ans)
    k = json.dumps([a["text"], vs, [[x["n"], y["text"]] for x, y in sib]], ensure_ascii=False, sort_keys=True)
    return g.Page(path, title, desc, f"Does {E(call)} have a <em>movie ticket offer?</em>", ans, secs + script_tag(),
                  [("Offers", "/"), ("Find your card", HUB), (bank_cards(b['name']), bank_path(b["id"])), (call, path)],
                  "Updated", site.now, k, css=g.OFFER_CSS + g.P2_CSS + CSS)


def pages(site, d: dict | None, offers: list, today: date) -> list:
    if not d:
        return []
    return ([hub_page(site, d, offers, today)] + [bank_page(site, b, offers, today) for b in d["banks"]]
            + [card_page(site, b, c, offers, today) for b in d["banks"] for c in b["cards"] if c.get("page")])


def llms_lines(base: str, site, d: dict | None, offers: list, today: date) -> str:
    if not d:
        return ""
    out = f"- [Find your card]({base}{HUB}): every card we know by name, with its movie ticket offer or the date we read that it has none\n"
    for b in d["banks"]:
        rows = bank_rows(site, b, offers, today)
        out += f"- [{bank_cards(b['name'])}]({base}{bank_path(b['id'])}): {len(rows)} cards by name, {sum(a['state'] == 'checked' for _, a in rows)} with a checked movie offer\n"
        for c in b["cards"]:
            if c.get("page"):
                out += f"- [{c.get('call') or c['n']} movie offer]({base}{own_path(b, c)}): {answer(site, b, c, offers, today)['text']}\n"
    return out


def search_items(site, d: dict | None, offers: list, today: date) -> list:
    """The header search also finds a card with no checked offer, and says so. Cards with one are already in the index."""
    if not d:
        return []
    items = [{"t": "Find your card", "s": "Every card by name, with or without an offer", "u": HUB, "k": "my card list which card no offer"}]
    for b in d["banks"]:
        items.append({"t": bank_cards(b['name']), "s": "Every card on the bank's list", "u": bank_path(b["id"]), "k": f"{b['name']} {b['short']} all cards list".lower()})
        for c, a in bank_rows(site, b, offers, today):
            if a["state"] in ("none", "points", "ended") or c.get("page"):
                items.append({"t": called(b, c), "s": "No movie ticket offer" if a["state"] in ("none", "points") else "Offer no longer shown" if a["state"] == "ended" else "See what we know",
                              "u": a["u"], "k": f"{b['name']} {' '.join(c.get('aka', []))}".lower()})
    return items
