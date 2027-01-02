"""Decision 196 (7 Dec 2026, owner: "Lets build it ourselves & be on top of the page ranks in both seo and aeo"):
premium screens by city for the release week of Avengers: Doomsday and Dune: Part Three.

Rules, same as the offers:
- Real data only, from data/screens.json. Every screen names the published report(s) that say the cinema has that
  format, with the report's date; we never read booking apps or cinema chains' own sites, and never guess showtimes.
- A cinema's format is a fact about the cinema, not a promise that a film plays there: pages say "screens", and a film
  is tied to a cinema only where a report lists it (Esquire India's Infinity Vision list).
- Ten city pages, one hub. Cities with fewer reports are listed on the hub, not given a thin page of their own.
- No FAQPage markup (the site's rule): questions are visible text; the structured data is MovieTheater items.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import OrderedDict
from datetime import date, datetime
from pathlib import Path

g = None  # fdfs_site, set by it on import

HUB = "/screens/"
# slug, page name, cities in the data, how the city reads in a sentence
CITIES = [
    ("mumbai", "Mumbai", ["Mumbai", "Navi Mumbai", "Thane"], "Mumbai, Thane and Navi Mumbai"),
    ("delhi-ncr", "Delhi NCR", ["Delhi", "Noida", "Gurugram"], "Delhi, Noida and Gurugram"),
    ("bengaluru", "Bengaluru", ["Bengaluru"], "Bengaluru"),
    ("hyderabad", "Hyderabad", ["Hyderabad"], "Hyderabad"),
    ("chennai", "Chennai", ["Chennai"], "Chennai"),
    ("kolkata", "Kolkata", ["Kolkata"], "Kolkata"),
    ("pune", "Pune", ["Pune"], "Pune"),
    ("kochi", "Kochi", ["Kochi"], "Kochi"),
    ("lucknow", "Lucknow", ["Lucknow"], "Lucknow"),
    ("ahmedabad", "Ahmedabad", ["Ahmedabad"], "Ahmedabad"),
]
# format key: (name, one line on what it is). Plain descriptions; the facts that matter carry sources on the page.
FMT = OrderedDict([
    ("imax", ("IMAX", "IMAX's own projection, sound and screen shape.")),
    ("dolby_cinema", ("Dolby Cinema", "Dolby's own hall: Dolby Vision projection and Dolby Atmos sound, certified by Dolby.")),
    ("4dx", ("4DX", "Motion seats and effects such as wind, water and scent, timed to the film.")),
    ("screenx", ("ScreenX", "The picture continues onto the side walls in some scenes.")),
    ("mx4d", ("MX4D", "Motion seats and effects, like 4DX, from another maker (MediaMation).")),
    ("ice", ("ICE", "A large screen with light panels on the side walls that follow the picture.")),
    ("pxl", ("P[XL]", "PVR INOX's own large-format hall.")),
    ("macro_xe", ("Macro XE", "Cinépolis's own large-format hall.")),
    ("epiq", ("EPIQ", "Qube Cinema's premium large-format hall.")),
    ("pcx", ("PCX", "Prasads' own large-format hall in Hyderabad.")),
])

CSS = (".tbl-wrap+.prose{margin-top:12px}.scr-cities{list-style:none;padding:0;display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}"
       ".scr-cities a{display:block;min-height:44px;padding:10px 12px;border:1px solid var(--line);border-radius:12px;"
       "color:var(--text);text-decoration:none;background:var(--surface)}.scr-cities a:hover{background:var(--surface-2)}"
       ".scr-cities b{display:block}.scr-cities span{font-size:var(--t-xs);color:var(--text-2)}"
       ".scr-src{font-size:var(--t-xs);color:var(--text-2)}.scr-iv{columns:2 220px;padding-left:1.2em}"
       ".scr-seat{max-width:340px;width:100%;height:auto;color:var(--text)}"
       ".scr-pay{font-weight:600}.scr-cities .mine a{border-color:var(--accent-line)}.scr-cities em{display:block;"
       "font-style:normal;font-size:var(--t-xs);color:var(--accent-text)}.scr-mine{font-weight:600}")

# the two-ticket sum is on the city pages only (decision 217: the hub stays inside its page budget)
CALC_CSS = (".scr-calc{display:flex;flex-wrap:wrap;align-items:center;gap:8px}.scr-calc input{min-height:44px;width:8em;"
       "padding:0 12px;border:1px solid var(--line);border-radius:12px;background:var(--surface);color:var(--text);font:inherit;font-size:16px}")

SEAT_SVG = ('<svg class="scr-seat" viewBox="0 0 320 210" role="img" aria-labelledby="seat-t">'
            '<title id="seat-t">A general guide: the middle rows, near the centre line, are shaded. Rows near the screen '
            'and the far sides are not.</title>'
            '<path d="M40 14 Q160 2 280 14" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
            '<text x="160" y="32" text-anchor="middle" font-size="11" fill="currentColor">SCREEN</text>'
            '<defs><pattern id="seat-p" width="20" height="20" patternUnits="userSpaceOnUse"><rect x="3" y="4" width="14" '
            'height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.4"/></pattern></defs>'
            '<rect x="88" y="86" width="144" height="62" rx="10" fill="currentColor" opacity=".16"/>'
            '<rect x="37" y="44" width="240" height="160" fill="url(#seat-p)"/>'
            '<path d="M160 40V206" stroke="currentColor" stroke-dasharray="3 4" opacity=".5"/></svg>')

# The city's own language (its state's official language), for the "which version" line. India-first (decision 196,
# owner 16 Dec: "personalised and deeply embedded into our experience").
CITY_LANG = {"mumbai": "Marathi", "delhi-ncr": "Hindi", "bengaluru": "Kannada", "hyderabad": "Telugu", "chennai": "Tamil",
             "kolkata": "Bengali", "pune": "Marathi", "kochi": "Malayalam", "lucknow": "Hindi", "ahmedabad": "Gujarati"}

CALC_JS = ("(function(){var f=document.getElementById('scr-p');if(!f)return;function run(){var p=parseInt(f.value,10);"
           "document.querySelectorAll('[data-cap]').forEach(function(e){var c=+e.getAttribute('data-cap'),o=e.querySelector('.scr-pay');"
           "if(!(p>0)){o.textContent='';return}var cov=Math.min(p,c);o.textContent=' You pay ₹'+(2*p-cov).toLocaleString('en-IN')+"
           "' for two (the offer covers ₹'+cov.toLocaleString('en-IN')+').'})}f.addEventListener('input',run);run()})();")


# Personal, on this device only (decision 196): the city page remembers the visitor's city (fdfs.city.v1) so the hub and
# every page's footer lead with it; and the card offers follow "My cards" (fdfs.cards.v1, the home page's own list of
# card IDs). Nothing is sent anywhere, nothing goes in a URL.
def personal_js() -> str:
    """One script for every city page (so, like plan.js, it has its own budget): the page names its city on the offers
    section's data-mycity / data-mycname."""
    keep = ("var x=document.querySelector('[data-offers]');if(!x)return;"
            "try{if(x.dataset.mycity)localStorage.setItem('fdfs.city.v1',JSON.stringify({s:x.dataset.mycity,n:x.dataset.mycname}))}catch(e){}")
    # With cards saved, it reads /screens/cards.json (one small file for every city: offers are national) and lists the
    # offers those cards can use, matched like the home page's My cards: a product on the offer's list, the bank alone
    # ("not sure which card"), or any card of that bank when the terms don't list products.
    return ("(function(){" + keep +
            "var W=[],m=x.querySelector('.scr-mine');if(!m)return;"
            "try{W=JSON.parse(localStorage.getItem('fdfs.cards.v1')||'[]')}catch(e){}"
            "W=(Array.isArray(W)?W:[]).filter(function(w){return typeof w==='string'});if(!W.length){m.hidden=false;return}"
            "fetch('" + CARDS_JSON + "').then(function(r){return r.json()}).then(function(R){"
            "var M=R.filter(function(o){var P=W.filter(function(w){return w===o.b||w.indexOf(o.b+':')===0});"
            "return P.length&&(!o.p.length||P.some(function(w){return w===o.b||o.p.indexOf(w)>=0}))});"
            "if(!M.length){m.textContent='None of your saved cards has a buy-one-get-one offer we have checked right now. "
            "These have the biggest caps.';m.hidden=false;return}"
            "var u=x.querySelector('ul');u.textContent='';M.forEach(function(o){var l=document.createElement('li'),a=document.createElement('a'),"
            "y=document.createElement('span');l.setAttribute('data-cap',o.c);a.href=o.u;a.textContent=o.w;y.className='scr-pay';"
            "l.appendChild(a);l.appendChild(document.createTextNode(o.t));l.appendChild(y);u.appendChild(l)});"
            "m.textContent='Showing the offers for your saved cards on this device. Check yours is the card the offer names.';"
            "m.hidden=false;var f=document.getElementById('scr-p');if(f)f.dispatchEvent(new Event('input'))}).catch(function(){})})();")


def page_js() -> str:
    """The city pages' script (the two-ticket sum, the saved city, the saved cards' offers): excluded from the page-weight
    tests like plan.js, and capped on its own in test_screens_196."""
    return CALC_JS + personal_js()


HUB_JS = ("(function(){var c;try{c=JSON.parse(localStorage.getItem('fdfs.city.v1')||'null')}catch(e){}"
          "if(!c||!/^[a-z-]{2,20}$/.test(c.s))return;var a=document.querySelector('[data-city=\"'+c.s+'\"]');if(!a)return;"
          "var u=a.parentNode;u.insertBefore(a,u.firstChild);a.classList.add('mine');var t=document.createElement('em');"
          "t.textContent='Your city';a.querySelector('a').appendChild(t)})();")


def load(root: Path) -> dict | None:
    f = Path(root) / "data/screens.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text(encoding="utf-8"))
    for r in d["screens"]:
        for k in r["src"]:
            if k not in d["sources"]:
                raise SystemExit(f"screens.json: {r['cinema']} cites unknown source {k}")
    for k, s in d["sources"].items():
        host = (g.urlparse(s["url"]).hostname or "").lower()
        if s["url"].split(":")[0] != "https" and s["url"].split(":")[0] != "http" or not host:
            raise SystemExit(f"screens.json: source {k} has no web address")
        if any(b in host for b in BLOCKED_HOSTS):
            raise SystemExit(f"screens.json: source {k} is a site we never read ({host})")
    return d


BLOCKED_HOSTS = ("bookmyshow", "district.in", "pvrcinemas", "pvrinox", "inoxmovies", "paytm", "infinityvisiontickets")


def path(slug: str) -> str:
    return f"{HUB}{slug}/"


def sdate(s: dict) -> str:
    if not s.get("date"):
        return "undated"
    d = date.fromisoformat(s["date"])
    return f"{d.day} {d:%b %Y}"


def cite(d: dict, keys) -> str:
    """'Esquire India, 16 Jul 2026' linked to the report; several reports joined."""
    E, ext = g.E, g.ext
    keys = [keys] if isinstance(keys, str) else keys
    # two facts read from one report are two source records; the reader gets the link once (decision 206)
    once: dict = {}
    for k in keys:
        once.setdefault((d["sources"][k]["url"], d["sources"][k].get("date")), k)
    return "; ".join(ext(d["sources"][k]["url"], f'{E(d["sources"][k]["name"])}, {sdate(d["sources"][k])}',
                         sr="source") for k in once.values())


def rows_for(d: dict, cities: list) -> list:
    return [r for r in d["screens"] if r["city"] in cities]


def imax_open(rows: list) -> list:
    return [r for r in rows if r["format"] == "imax" and r["status"] in ("open", "reported")]


def unconfirmed(r: dict, today: date) -> bool:
    """Decision 202: an announced opening whose day has come. Our reports are from before it, so it is neither "opens"
    nor "open" until a report says so and the row's status changes in data/screens.json."""
    return r["status"] == "upcoming" and bool(r.get("opens_on")) and date.fromisoformat(r["opens_on"]) <= today


def moved(r: dict) -> bool:
    """Decision 224: an opening whose first announced day passed, and that newer reports give a later day for."""
    return bool(r.get("missed")) and r["missed"] < (r.get("opens_on") or "")


def with_film(d: dict, r: dict) -> str:
    """'Dune: Part Three' only when the cinema was announced to open with it, on its release day."""
    du = film(d, "dune3")
    return du["title"] if r.get("opens_on") == du["india_release"] else ""


def where(r: dict, multi: bool) -> str:
    bits = [r["area"]] if r.get("area") else []
    if multi:
        bits.append(r["city"])
    return g.E(", ".join(dict.fromkeys(bits)))


def iv_cinemas(d: dict, cities: list) -> list:
    return [c for c in d["infinity_vision"]["cinemas"] if c["city"] in cities]


def film(d: dict, fid: str) -> dict:
    return next(f for f in d["films"] if f["id"] == fid)


def dm(iso_: str) -> str:
    x = date.fromisoformat(iso_[:10])
    return f"{x.day} {x:%b}"


def settled(d: dict, today: date) -> bool:
    """Decision 212: every film here has been out for more than a week. Cinemas often move films between screens after the first
    week and our reports are from before release, so from then on a page leads with what lasts (the screens) and says which
    film got them as what was reported, never as what plays now."""
    return all((today - date.fromisoformat(f["india_release"])).days > 7 for f in d["films"])


def released(d: dict) -> str:
    """'released December 2026', from the films' own dates."""
    ms = list(dict.fromkeys(f"{date.fromisoformat(f['india_release']):%B %Y}" for f in sorted(d["films"], key=lambda f: f["india_release"])))
    return "released " + " and ".join(ms)


def release_line(d: dict) -> str:
    """Both films' dates, each with its reports, and the Dune date conflict said plainly."""
    dd, du = film(d, "doomsday"), film(d, "dune3")
    return (f'<p><strong>Avengers: Doomsday</strong>: India release date {dm(dd["india_release"])}, in '
            f'{", ".join(dd["languages"][:-1])} and {dd["languages"][-1]} ({cite(d, dd["src"]["release"][:2])}). '
            f'<strong>Dune: Part Three</strong>: India release date {dm(du["india_release"])}'
            + (f', in {", ".join(du["languages"][:-1])} and {du["languages"][-1]}' if len(du.get("languages") or []) > 1 else "")
            + f', with paid previews from 5 pm on '
            f'{dm(du["previews"])} ({cite(d, du["src"]["release"])}). {g.E(du["conflict"]["text"])} '
            f'({cite(d, du["conflict"]["src"])})</p>')


def lang_line(d: dict, slug: str, old: bool = False) -> str:
    """Which version to look for in this city: the city's own language against each film's reported languages (the
    release line just above names every language, with its reports)."""
    lang = CITY_LANG.get(slug)
    dd, du = film(d, "doomsday"), film(d, "dune3")
    if not lang or not du.get("languages"):
        return ""
    has = [f["title"] for f in (dd, du) if lang in f["languages"]]
    if len(has) == 2:
        t = f"Reports listed {lang} shows for both films." if old else f"Both films have {lang} shows."
    elif has and old:
        t = f"In {lang}, reports listed only {has[0]}: look for the {lang} show on your app."
    elif has:
        t = f"In {lang}, only {has[0]} is out: look for the {lang} show on your app."
    else:
        t = f"We found no report of a {lang} version of either film."
    return f'<p>{g.E(t)}</p>'


def no_imax_line(d: dict, old: bool = False) -> str:
    """Decision 204: the reports are from before release, and cinemas move films between screens after the first week, so
    "not in IMAX" is said as what was reported then, never as today's schedule."""
    dd = film(d, "doomsday")
    return (f'<p>Before release, reports said Avengers: Doomsday was not in IMAX in India, because Dune: Part Three had the '
            f'IMAX screens ({cite(d, dd["src"]["no_imax"])}). '
            + ("Cinemas often move films between screens after the first week" if old else "That can change after the first week")
            + f', so check the show on your app. {"Doomsday was reported for" if old else "Doomsday plays in"} {", ".join(g.E(x) for x in dd["formats"][:-1])} '
            f'and {g.E(dd["formats"][-1])} ({cite(d, dd["src"]["formats"])}).</p>')


def iv_block(d: dict, slug: str, cities: list, cname: str, old: bool = False) -> str:
    E = g.E
    iv = d["infinity_vision"]
    cs = iv_cinemas(d, cities)
    crit = iv["criteria"]
    lab = iv["app_label"]
    what_ = (f'<p>Infinity Vision is a Marvel Studios certification for large screens, not a projector: a screen at least '
             f'{crit["width_ft"][0]} ft wide ({cite(d, crit["src_45"][:1])}; PVR INOX says {crit["width_ft"][1]} ft, '
             f'{cite(d, crit["src_50"][:1])}), {crit["fl_2d"]} foot-lamberts of brightness for 2D and {crit["fl_3d"]} for 3D, '
             f'and {E(crit["sound"])} sound. On the booking apps these shows are listed as {E(lab["text"])} ({cite(d, lab["src"])}).</p>')
    if cs:
        multi = len({c["city"] for c in cs}) > 1
        lis = "".join(f'<li>{E(c["name"])}{" (" + E(c["city"]) + ")" if multi and c["city"] not in c["name"] else ""}</li>' for c in cs)
        lst = (f'<p>Esquire India {"listed" if old else "lists"} {len(cs)} {E(cname)} cinemas {"for" if old else "showing"} '
               f'Avengers: Doomsday in Infinity Vision '
               f'({cite(d, iv["src"])}):</p><ul class="scr-iv">{lis}</ul>'
               f'<p class="scr-src">The list names the mall, not the chain. Check the show on your app: a list from a magazine '
               f'can miss a cinema or go out of date.</p>')
    elif slug == "hyderabad":
        hp = iv["hyderabad_partial"]
        lst = (f'<p>Siasat {"named" if old else "names"} {hp["count"]} Hyderabad cinemas {"for" if old else "showing"} it in '
               f'Infinity Vision and {"said these were" if old else "says these are"} only some of '
               f'them ({cite(d, hp["src"])}). We haven\'t found a full list.</p>')
    else:
        pi = iv["pvr_inox"]
        lst = (f'<p>We haven\'t found a published list of {E(cname)} cinemas showing it in Infinity Vision. PVR INOX says it has '
               f'{pi["screens"]} Infinity Vision screens across {pi["cinemas"]} cinemas in India ({cite(d, pi["src"])}).</p>')
    return (f'<section class="wrap block" aria-labelledby="h-iv"><div class="sec-head"><h2 id="h-iv">Avengers: Doomsday in '
            f'Infinity Vision</h2></div><div class="prose">{lst}{what_}</div></section>')


def imax_table(d: dict, rows: list, multi: bool, today: date) -> str:
    E = g.E
    out = []
    for r in sorted(rows, key=lambda r: (r["status"] != "open", r["city"], r["name"])):
        kind = "IMAX with Laser" if r["laser"] else "IMAX"
        if r["status"] == "upcoming":
            kind += (f', announced for {dm(r["opens_on"])}; not confirmed open' if unconfirmed(r, today) else
                     f', {"reported to open" if moved(r) else "opens"} {dm(r["opens_on"])}' if r.get("opens_on") else ", opening")
        note = f'<br><span class="scr-src">{E(r["note"])}</span>' if r.get("note") else ""
        out.append([E(r["name"]), where(r, multi), kind + note, cite(d, r["src"])])
    return g.table(out, ["Cinema", "Area", "Screen", "Reported by"], "IMAX screens and the reports that name them")


def other_table(d: dict, rows: list, multi: bool) -> str:
    E = g.E
    order = list(FMT)
    out = []
    for r in sorted(rows, key=lambda r: (order.index(r["format"]), r["name"])):
        note = f'<br><span class="scr-src">{E(r["note"])}</span>' if r.get("note") else ""
        out.append([f'<a href="{HUB}#f-{r["format"]}">{E(FMT[r["format"]][0])}</a>', E(r["name"]), where(r, multi) + note,
                    cite(d, r["src"])])
    return g.table(out, ["Format", "Cinema", "Area", "Reported by"], "Other premium screens and the reports that name them")


def seat_block(d: dict, full: bool) -> str:
    s = d["seating"]
    more = ""
    if full:
        more = (f'<li>THX designs halls so the screen fills a {s["thx_deg"]}° view even from the farthest seat '
                f'({cite(d, s["thx_src"])}). In a hall built that way, the back rows still get a big picture.</li>'
                f'<li>An old SMPTE guideline (EG 18, withdrawn in 2003) aims for a picture filling about {s["smpte_deg"]}° '
                f'of your view and seats you don\'t have to look more than {s["smpte_side_deg"]}° sideways from '
                f'({cite(d, s["smpte_src"])}). That\'s why the far ends of the front rows feel worst.</li>')
    head = ('<div class="sec-head"><h2 id="h-seat">Where to sit</h2>'
            + ("" if full else f'<a class="more" href="{HUB}#h-seat">The full guide</a>') + "</div>")
    return (f'<section class="wrap block" aria-labelledby="h-seat">{head}<div class="prose">{SEAT_SVG if full else ""}<ul>'
            f'<li>IMAX: the best seats are usually near the centre, around the middle rows ({cite(d, s["imax_src"])}).</li>'
            f'{more}<li>4DX and MX4D: every seat moves. Cineworld warns motion seats can cause dizziness '
            f'({cite(d, s["motion_src"])}); we found no official advice on which row to pick.</li></ul>'
            + ('<p class="scr-src">This is a general guide, not a seat map of any one hall. Hall shapes differ.</p>' if full else "")
            + '</div></section>')


CARDS_JSON = "/screens/cards.json"


def _slug(v: str) -> str:
    """home.js slug(): a card product's ID part, so IDs saved by My cards match."""
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFD", str(v).lower())).strip("-")


def bogo_rows(offers: list, today: date) -> list:
    """Every checked movie buy-one-get-one offer with a cap, per app, biggest cap first: the rows behind the
    'Two tickets' list (cards.json). b is the bank key, p the exact card products when the terms list them."""
    out = []
    for k, app in (("bms", "BookMyShow"), ("district", "District")):
        b = sorted([o for o in offers if o.is_movie and o.kind == "bogo" and o.platform == k and g.cap_num(o) > 0],
                   key=lambda o: (g.ease(o) == 2, -g.cap_num(o), o.id))   # decision 218: never leads with an invite-only card
        for i, o in enumerate(b):
            gt = g.gate_short(o, today)
            bank = g.bank_id(o.issuer) if o.is_bank else "none"
            prods = []
            if o.raw.get("card_products"):
                for pr in o.raw["card_products"]:
                    prods += [pr.get("id")] + list(pr.get("aliases") or [])
            elif o.variants_scope == "listed":
                prods = [f"{bank}:{_slug(g.clean_variant(o.issuer, v))}" for v in (o.raw.get("card_variants") or [])]
            out.append({"u": g.offer_path(o.id), "b": bank, "p": [x for x in prods if x], "c": g.cap_num(o), "top": i < 3,
                        "w": f"{g.who(o)} on {app}",
                        "t": f": {g.what(o)}, {g.cap(o)}" + (f" ({gt})" if gt else "") + "."})
    return out


def cards_json(offers: list, today: date) -> str:
    rows = [{k: v for k, v in r.items() if k != "top"} for r in bogo_rows(offers, today)]
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n"


def offers_block(site, offers: list, today: date) -> str:
    """The checked buy-one-get-one offers and what two tickets cost after the cap. The page shows the three biggest caps
    on each app; with "My cards" saved on this device the script swaps in the offers those cards can use."""
    E = g.E
    lines = [f'<li data-cap="{r["c"]}"><a href="{r["u"]}">{E(r["w"])}</a>{E(r["t"])}<span class="scr-pay"></span></li>'
             for r in bogo_rows(offers, today) if r["top"]]
    if not lines:
        return ""
    return (f'<section class="wrap block" aria-labelledby="h-two" data-offers><div class="sec-head"><h2 id="h-two">Two tickets with a '
            f'card offer</h2><a class="more" href="/best-card-for-movie-tickets/">Best card for movie tickets</a></div>'
            f'<div class="prose"><p>Buy-one-get-one card offers cap the free ticket. If a ticket costs more than the cap, you '
            f'pay the difference. Type your ticket price to see what two cost with each offer.</p>'
            f'<p class="scr-calc"><label for="scr-p">Price of one ticket, ₹</label><input id="scr-p" type="number" '
            f'inputmode="numeric" min="1" max="5000" step="1"></p>'
            f'<p class="scr-mine" hidden>Save your cards in <a href="/">My cards</a> to see the offers you can use.</p><ul>{"".join(lines)}</ul>'
            f'<p class="scr-src">From our checked list. Read the terms on the offer\'s page: days, monthly limits and minimums '
            f'apply, and the app shows the final price.</p></div></section>')


def method_block(d: dict, rows: list) -> str:
    stamp = stamp_of(d)
    newer = [r for r in rows if r.get("read_at") and datetime.fromisoformat(r["read_at"]) > stamp]
    of = {r["name"]: r["name"] + ("'" if r["name"].endswith("s") else "'s") for r in newer}
    also = "".join(f", and {g.E(of[r['name']])} on {g.fmt_day(datetime.fromisoformat(r['read_at']).date())}" for r in newer)
    return (f'<section class="wrap block" aria-labelledby="h-how"><div class="sec-head"><h2 id="h-how">How we built this list'
            f'</h2></div><div class="prose"><p>Each screen links the published report that says the cinema has that format: '
            f'news reports, company filings and the format makers\' own announcements. We read them on {g.fmt_day(stamp.date())}{also}. '
            f'We don\'t read booking apps or cinema chains\' own sites, and we don\'t list showtimes. Some reports are years old, '
            f'so a hall may have changed since: the report\'s date is next to every screen. Seen something wrong? '
            f'<a href="/corrections/">Tell us</a>.</p></div></section>')


def other_cities(cur: str) -> str:
    return "".join(f'<li><a href="{path(s)}">{g.E(n)}</a></li>' for s, n, _, _ in CITIES if s != cur)


def theatre_ld(site, rows: list, name: str, today: date) -> dict:
    seen = OrderedDict()
    for r in rows:
        if r["status"] in ("closed", "upcoming"):
            continue
        t = seen.setdefault(r["cinema"], {"@type": "MovieTheater", "name": r["name"],
                                          "address": {"@type": "PostalAddress", "addressLocality": r["city"], "addressCountry": "IN"},
                                          "amenityFeature": []})
        t["amenityFeature"].append({"@type": "LocationFeatureSpecification", "name": FMT[r["format"]][0], "value": True})
    return {"@type": "ItemList", "name": name,
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": t} for i, t in enumerate(seen.values())]}


def stamp_of(d: dict) -> datetime:
    return datetime.fromisoformat(d["checked_at"])


def stamp_for(d: dict, rows: list) -> tuple:
    """(label, time): the whole list's check, or "Updated" when one of these rows was read again since."""
    s = stamp_of(d)
    new = max([datetime.fromisoformat(r["read_at"]) for r in rows if r.get("read_at")] + [s])
    return ("Updated", new) if new > s else ("Checked", s)


def city_page(site, d: dict, spec, offers: list, today: date):
    slug, cname, cities, phrase = spec
    E = g.E
    rows = rows_for(d, cities)
    multi = len(cities) > 1
    im = imax_open(rows)
    up = [r for r in rows if r["format"] == "imax" and r["status"] == "upcoming"]
    late = bool(up) and unconfirmed(up[0], today)
    closed = [r for r in rows if r["format"] == "imax" and r["status"] == "closed"]
    other = [r for r in rows if r["format"] != "imax" and r["status"] in ("open", "reported")]
    ivc = iv_cinemas(d, cities)
    laser = [r for r in im if r["laser"]]
    label, stamp = stamp_for(d, rows)
    old = settled(d, today)
    nxt = next_line(d, today)
    # the answer: which screens for which film, in one breath (once the films have moved on: the screens first)
    if im and old:
        a1 = (f'<strong>{E(phrase)} {"have" if " and " in phrase else "has"} {len(im)} IMAX screen{"s" if len(im) != 1 else ""}'
              f'</strong>' + (f', {len(laser)} with laser' if laser and len(im) > 1 else ", with laser" if laser else "") + ".")
    elif im:
        a1 = (f'<strong>For Dune: Part Three, {E(phrase)} {"have" if " and " in phrase else "has"} {len(im)} IMAX '
              f'screen{"s" if len(im) != 1 else ""}</strong>' + (f', {len(laser)} with laser' if laser and len(im) > 1 else
                                                                 ", with laser" if laser else "") + ".")
    elif late:
        a1 = (f'<strong>We can\'t confirm an open IMAX screen in {E(cname)} yet.</strong> {E(up[0]["name"])} was announced to '
              f'open with one on {dm(up[0]["opens_on"])}{", for " + E(with_film(d, up[0])) if with_film(d, up[0]) else ""}. Our reports are from before that day, so check '
              f'the show on your app.')
    elif up and moved(up[0]):
        a1 = (f'<strong>{E(cname)}\'s new IMAX screen is reported to open on {dm(up[0]["opens_on"])}</strong>, at '
              f'{E(up[0]["name"])}, {E(up[0]["area"])}. It was first announced for {dm(up[0]["missed"])} and delayed.')
    elif up:
        a1 = (f'<strong>{E(cname)} gets IMAX again on {dm(up[0]["opens_on"])}</strong>: {E(up[0]["name"])} opens'
              + (f' with {E(with_film(d, up[0]))}' if with_film(d, up[0]) else "") + ".")
    else:
        a1 = f'<strong>We found no IMAX screen in {E(cname)}.</strong>'
    if up and im:
        a1 += (f' {E(up[0]["name"])} was announced for {dm(up[0]["opens_on"])}; we can\'t confirm it has opened.' if late else
               f' {E(up[0]["name"])} adds one on {dm(up[0]["opens_on"])}.')
    if old:
        a2 = (" Before release, reports gave India's IMAX screens to Dune: Part Three, not Avengers: Doomsday. "
              + (f"Esquire India listed {len(ivc)} cinemas here for Doomsday in Infinity Vision." if ivc else
                 "Doomsday was reported for Infinity Vision, 4DX, ScreenX and other formats."))
    elif ivc:
        a2 = (f' Our last reports before release said Avengers: Doomsday wasn\'t in IMAX in India; Esquire India lists {len(ivc)} cinemas '
              f'here showing it in Infinity Vision.')
    else:
        a2 = (" Our last reports before release said Avengers: Doomsday wasn't in IMAX in India; it plays in Infinity Vision, 4DX, "
              "ScreenX and other formats.")
    answer = a1 + a2 + ("" if late and not im else " Cinemas often move films between screens after the first week, so check the show "
                        "on your app." if old else " IMAX schedules change, so check the show on your app.")
    n_other = len(other)
    kinds = [FMT[k][0] for k in FMT if k != "imax" and any(r["format"] == k for r in other)]
    kinds_s = (", ".join(kinds[:2]) + (" and more" if len(kinds) > 2 else "")) if len(kinds) != 2 else " and ".join(kinds)
    lead = (f"{cname}: {len(im)} IMAX screen{'s' if len(im) != 1 else ''} (Dune: Part Three at release)" if old and im else
            f"{cname}: {len(im)} IMAX screen{'s' if len(im) != 1 else ''} for Dune: Part Three" if im or not up else
            f"{cname}: IMAX announced for {dm(up[0]['opens_on'])} at {up[0]['name']}, not confirmed open" if late else
            f"{cname}: IMAX reported to open {dm(up[0]['opens_on'])} at {up[0]['name']}" if moved(up[0]) else
            f"{cname}: IMAX opens {dm(up[0]['opens_on'])} at {up[0]['name']}" + (f" for {with_film(d, up[0])}" if with_film(d, up[0]) else ""))
    desc = (lead
            + (f", {len(ivc)} Infinity Vision cinemas for Avengers: Doomsday" if ivc else "")
            + (f", {n_other} more premium screen{'s' if n_other != 1 else ''} ({kinds_s})" if n_other else "")
            + ". Every screen with the report that names it, plus where to sit.")
    title = g.fit_title(([f"{cname} IMAX: {up[0]['name']} opening date and screens", f"{cname} IMAX: {up[0]['name']} opening date"]
                         if up and not im and up[0].get("missed") else []) +
                        [f"{cname} IMAX, 4DX and Infinity Vision screens: Dune 3, Doomsday",
                         f"{cname} IMAX and premium screens: Dune 3, Doomsday", f"{cname} IMAX and premium screens"])
    body = (f'<section class="wrap block" aria-labelledby="h-imax"><div class="sec-head"><h2 id="h-imax">'
            f'{f"IMAX in {E(cname)}" if old else "Dune: Part Three in IMAX"}</h2></div>' + (imax_table(d, im + up, multi, today) if im or up else
                              f'<div class="prose"><p>We found no report of an IMAX screen in {E(phrase)}.</p></div>')
            + ('<div class="prose">' + "".join(f'<p>{E(r["name"])}: {E(r["note"] or "")} ({cite(d, r["src"])})</p>' for r in closed)
               + nxt + release_line(d) + lang_line(d, slug, old) + "</div></section>"))
    body += iv_block(d, slug, cities, cname, old)
    if other:
        body += (f'<section class="wrap block" aria-labelledby="h-oth"><div class="sec-head"><h2 id="h-oth">Other premium screens'
                 f'</h2><a class="more" href="{HUB}#formats">What each format is</a></div>{other_table(d, other, multi)}'
                 f'<div class="prose"><p class="scr-src">These cinemas have the format. Whether a film plays in it is up to the '
                 f'cinema: check the show on your app.</p></div></section>')
    body += seat_block(d, full=False)
    ob = offers_block(site, offers, today)
    body += ob.replace(' data-offers>', f' data-offers data-mycity="{slug}" data-mycname="{E(cname)}">', 1) if ob else \
        f'<div hidden data-offers data-mycity="{slug}" data-mycname="{E(cname)}"></div>'
    body += method_block(d, rows)
    body += (f'<section class="wrap block" aria-labelledby="h-more"><div class="sec-head"><h2 id="h-more">Other cities</h2>'
             f'<a class="more" href="{HUB}">All of India</a></div><ul class="links">{other_cities(slug)}</ul></section>')
    ld = [theatre_ld(site, rows, f"Premium screens in {cname}", today)]
    key = json.dumps([rows, ivc, d["films"], "imax-as-reported"] + (["unconfirmed"] if late else []) + (["settled"] if old else []) + ([nxt] if nxt else []), sort_keys=True)
    return g.Page(path(slug), title, desc, f"IMAX and premium screens in {E(cname)}", answer, body,
                  [("Offers", "/"), ("Premium screens", HUB), (cname, path(slug))], label, stamp, key,
                  hero=f'<p class="eyebrow">Doomsday and Dune: Part Three · {released(d) if old else "December 2026"}</p>', css=CSS + CALC_CSS, extra_ld=ld,
                  js=page_js())


def hub_page(site, d: dict, offers: list, today: date):
    E = g.E
    label, stamp = stamp_for(d, d["screens"])
    im = imax_open(d["screens"])
    up = [r for r in d["screens"] if r["format"] == "imax" and r["status"] == "upcoming"]
    icities = sorted({r["city"] for r in im})
    grid = []
    for slug, cname, cities, _ in CITIES:
        rows = rows_for(d, cities)
        a = len(imax_open(rows))
        b = len([r for r in rows if r["format"] != "imax" and r["status"] in ("open", "reported")])
        c = len(iv_cinemas(d, cities))
        u = [r for r in rows if r["format"] == "imax" and r["status"] == "upcoming"]
        lead = f"{a} IMAX" if a or not u else "IMAX not confirmed" if unconfirmed(u[0], today) else f"IMAX from {dm(u[0]['opens_on'])}"
        bits = [lead] + ([f"{c} Infinity Vision"] if c else []) + ([f"{b} other"] if b else [])
        grid.append(f'<li data-city="{slug}"><a href="{path(slug)}"><b>{E(cname)}</b><span>{", ".join(bits)}</span></a></li>')
    covered = {c for _, _, cs, _ in CITIES for c in cs}
    rest = [r for r in d["screens"] if r["city"] not in covered and r["status"] in ("open", "reported", "upcoming")]
    dd = film(d, "doomsday")
    late = bool(up) and unconfirmed(up[0], today)
    old = settled(d, today)
    answer = (f'<strong>Before release, reports gave India\'s IMAX screens to Dune: Part Three, not Avengers: Doomsday.</strong> '
              f'{"Cinemas often move films between screens" if old else "That can change"} after the first week, so check the show on your app. We found reports of '
              f'{len(im)} IMAX screens in {len(icities)} cities' + ("" if not up else f'. {E(up[0]["name"])} in {E(up[0]["city"])} was announced for '
                                                                f'{dm(up[0]["opens_on"])}; we can\'t confirm it has opened' if late
                                                                else f'. {E(up[0]["name"])} in {E(up[0]["city"])} is reported to open with one on '
                                                                     f'{dm(up[0]["opens_on"])}' if moved(up[0])
                                                                else f', plus {E(up[0]["name"])} in {E(up[0]["city"])} from '
                                                                     f'{dm(up[0]["opens_on"])}')
              + ('. Doomsday was reported for Infinity Vision, 4DX, MX4D, ScreenX and ICE.' if old else
                 '. Doomsday\'s biggest screens are Infinity Vision, plus 4DX, MX4D, ScreenX and ICE.') + ' Pick your city for '
                'the halls and the report behind each one.')
    fm = "".join(f'<dt id="f-{k}">{E(n)}</dt><dd>{E(t)}</dd>' for k, (n, t) in FMT.items())
    body = (f'<section class="wrap block" aria-labelledby="h-city"><div class="sec-head"><h2 id="h-city">Pick your city</h2></div>'
            f'<ul class="scr-cities">{"".join(grid)}</ul>{next_line(d, today)}</section>'
            f'<section class="wrap block" aria-labelledby="h-film"><div class="sec-head"><h2 id="h-film">Which screen for which film'
            f'</h2></div><div class="prose">{no_imax_line(d, old)}{release_line(d)}'
            f'<p>{E(dd["conflict"]["text"])} ({cite(d, dd["conflict"]["src"])})</p></div></section>')
    body += iv_block(d, "india", [], "Indian", old).replace(
        "We haven't found a published list of Indian cinemas showing it in Infinity Vision. ",
        "Esquire India lists the Infinity Vision cinemas in Delhi NCR, Mumbai, Bengaluru and Kolkata; they're on those city "
        "pages. ")
    if rest:
        lis = "".join(f'<li><strong>{E(r["city"])}</strong>: {E(r["name"])}, '
                      f'{E("IMAX with Laser" if r["laser"] else FMT[r["format"]][0])}'
                      + (f' ({E(r["note"])})' if r.get("note") else "") + f'. {cite(d, r["src"])}</li>'
                      for r in sorted(rest, key=lambda r: (r["city"], list(FMT).index(r["format"]))))
        body += (f'<section class="wrap block" aria-labelledby="h-rest"><div class="sec-head"><h2 id="h-rest">Other cities</h2>'
                 f'</div><div class="prose"><ul>{lis}</ul></div></section>')
    body += (f'<section class="wrap block" aria-labelledby="formats"><div class="sec-head"><h2 id="formats">What each format is'
             f'</h2></div><div class="prose"><dl>{fm}</dl></div></section>')
    body += seat_block(d, full=True)
    body += method_block(d, d["screens"]).replace("</p></div></section>", " What two tickets cost with a card offer is on each city "
                                           "page.</p></div></section>")
    ld = [{"@type": "ItemList", "name": "Premium screens by city", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": f"{c[1]} IMAX and premium screens", "url": site.base + path(c[0])}
        for i, c in enumerate(CITIES)]}]
    title = g.fit_title(["IMAX, 4DX and Infinity Vision screens in India: Dune 3, Doomsday",
                         "IMAX and premium screens in India: Dune 3, Doomsday"])
    desc = (f"Reports gave India's IMAX screens to Dune: Part Three, not Avengers: Doomsday. {len(im)} IMAX screens in {len(icities)} cities, "
            f"plus Infinity Vision, 4DX and more, with sources.")
    return g.Page(HUB, title, desc, "Premium screens for Doomsday and Dune: Part Three", answer, body,
                  [("Offers", "/"), ("Premium screens", HUB)], label, stamp,
                  json.dumps([d["screens"], d["films"], d["infinity_vision"], "imax-as-reported"] + (["unconfirmed"] if late else []) + (["settled"] if old else []) + ([next_line(d, today)] if next_line(d, today) else []), sort_keys=True),
                  hero=f'<p class="eyebrow">{(released(d)[:1].upper() + released(d)[1:]) if old else "December 2026"} · India</p>', css=CSS, extra_ld=ld,
                  js=HUB_JS)


# ---------------------------------------------------------------- decision 215: a page for the next film in IMAX
def coming(d: dict) -> list:
    """Films with an IMAX release still ahead, or out for 28 days or less (data/screens.json, "coming")."""
    return sorted(d.get("coming") or [], key=lambda f: f["india_release"])


def on_page(f: dict, today: date) -> bool:
    return (today - date.fromisoformat(f["india_release"])).days <= 28


def next_line(d: dict, today: date) -> str:
    """The screen guide's line to the next film's page, while that film is still to open."""
    fs = [f for f in coming(d) if f["imax_in_india"] and date.fromisoformat(f["india_release"]) > today]
    if not fs:
        return ""
    f = fs[0]
    return f'<p>Next: <a href="{path(f["id"])}">{g.E(f["title"])} in IMAX</a>, {dm(f["india_release"])}.</p>'


def film_page(site, d: dict, f: dict, offers: list, today: date):
    """One film's IMAX page, up before release. Its wording is written for each stage: before it opens, its first week,
    and after that, when cinemas often move films between screens."""
    E = g.E
    title, day = f["title"], date.fromisoformat(f["india_release"])
    im = imax_open(d["screens"])
    n_c = len({r["city"] for r in im})
    age = (today - day).days
    when = f"{day.day} {day:%B %Y}"
    langs = g.join_and(f["languages"])
    head = {True: f"{E(title)} is reported to open in IMAX in India on {when}.",
            False: f"{E(title)} was reported to open in IMAX in India on {when}."}[age < 0]
    tail = ("Which of them show it is known only once booking opens, so check your app." if age < 0 else
            "Reports don't say which of them show it, so check your app." if age <= 7 else
            "Cinemas often move films between screens after the first week, so check your app.")
    answer = f"<strong>{head}</strong> We found reports of {len(im)} IMAX screens in {n_c} cities, listed below by city. {tail}"
    links = {c: path(slug) for slug, _, cs, _ in CITIES for c in cs if rows_for(d, cs)}
    rows = []
    for c in sorted({r["city"] for r in im}, key=lambda c: (-len([r for r in im if r["city"] == c]), c)):
        cell = f'<a href="{links[c]}">{E(c)}</a>' if c in links else E(c)
        rs = sorted([r for r in im if r["city"] == c], key=lambda r: r["name"])
        rows.append([cell, "<br>".join(E(r["name"]) + (f', {E(r["area"])}' if r.get("area") else "")
                                       + (" (laser)" if r["laser"] else "") for r in rs)])
    tbl = g.table(rows, ["City", "Cinemas with an IMAX screen"], "IMAX screens in India by city")
    new = ""
    for r in d["screens"]:
        if r["format"] == "imax" and r["status"] == "upcoming" and r.get("opens_on"):
            past = unconfirmed(r, today)
            new += (f'<p><strong>{E(r["city"])}:</strong> {E(r["name"])}, {E(r["area"])}, {"was" if past else "is"} reported to open '
                    f'with an IMAX screen on {dm(r["opens_on"])} ({cite(d, r["src"][:2])}).'
                    + (" We can't confirm it has opened." if past else "") + "</p>")
    src = cite(d, list(dict.fromkeys(f["src"]["release"] + f["src"]["imax"])))
    body = (f'<section class="wrap block" aria-labelledby="h-l"><div class="sec-head"><h2 id="h-l">IMAX screens by city</h2></div>{tbl}'
            f'<div class="prose">{new}<p>Pick your city for the report behind each screen and where to sit.</p></div></section>'
            f'<section class="wrap block" aria-labelledby="h-r"><div class="sec-head"><h2 id="h-r">What\'s been reported</h2></div>'
            f'<div class="prose"><ul><li><strong>Opens:</strong> {when}, in India and worldwide.</li>'
            f'<li><strong>IMAX:</strong> yes, reported.</li><li><strong>Languages:</strong> {E(langs)} '
            f'({cite(d, f["src"]["languages"])}).</li></ul><p>Reports: {src}. Release dates move; we go by the newest report we have, read on {dm(f["read_on"])}.</p></div></section>')
    body += offers_block(site, offers, today)
    stage = "before" if age < 0 else "week" if age <= 7 else "after"
    return g.Page(path(f["id"]), g.fit_title([f"{title} in IMAX: IMAX screens in India, by city", f"{title} in IMAX: screens in India"]),
                  f"{title} {'opens' if age < 0 else 'opened'} on {when}, reported for IMAX. {len(im)} IMAX screens in {n_c} Indian cities, by city, "
                  f"plus card offers for two tickets.",
                  f"{E(title)} in IMAX: which screens in India", answer, body,
                  [("Offers", "/"), ("Premium screens", HUB), (title, path(f["id"]))], "Checked", stamp_of(d),
                  json.dumps([im, f, stage] + ([new] if new else []), sort_keys=True), css=CSS + CALC_CSS, js=page_js())


def pages(site, d: dict | None, offers: list, today: date) -> list:
    if not d:
        return []
    return [hub_page(site, d, offers, today)] + [city_page(site, d, c, offers, today) for c in CITIES
                                                  if rows_for(d, c[2]) or iv_cinemas(d, c[2])] + [film_page(site, d, f, offers, today) for f in coming(d)
                                                   if f["imax_in_india"] and on_page(f, today)]


def llms_lines(base: str, d: dict | None) -> str:
    if not d:
        return ""
    im = imax_open(d["screens"])
    out = (f"- [Premium screens for Avengers: Doomsday and Dune: Part Three]({base}{HUB}): before release, reports gave "
           f"India's IMAX screens to Dune: Part Three, not Doomsday. {len(im)} IMAX screens, Infinity Vision cinemas, 4DX, Dolby Cinema and more, each with the "
           f"report that names it\n")
    for slug, cname, cities, _ in CITIES:
        rows = rows_for(d, cities)
        n = len(imax_open(rows))
        iv = len(iv_cinemas(d, cities))
        up = [r for r in rows if r["format"] == "imax" and r["status"] == "upcoming" and r.get("opens_on")]
        out += (f"- [{cname} IMAX and premium screens]({base}{path(slug)}): "
                + (f"IMAX at {up[0]['name']} reported for {dm(up[0]['opens_on'])}" if up and not n else f"{n} IMAX screen{'s' if n != 1 else ''}")
                + (f", {iv} Infinity Vision cinemas for Doomsday" if iv else "") + ", where to sit, card offers for two tickets\n")
    return out


def search_items(d: dict | None) -> list:
    if not d:
        return []
    items = [{"t": "Premium screens: IMAX, 4DX, Infinity Vision", "s": "Doomsday and Dune: Part Three, by city", "u": HUB,
              "k": "imax 4dx screenx dolby cinema infinity vision doomsday dune screens seats where to sit"}]
    for slug, cname, cities, _ in CITIES:
        items.append({"t": f"{cname} IMAX and premium screens", "s": "Which hall for which film", "u": path(slug),
                      "k": f"{cname} {' '.join(cities)} {' '.join(r['name'] for r in rows_for(d, cities) if r['status'] == 'upcoming')} imax 4dx infinity vision screens".lower()})
    return items
