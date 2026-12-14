"""Erzeugt die komplette statische Website in docs/ (GitHub Pages)."""
import json, re, shutil, sys
from datetime import date, timedelta
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

sys.path.insert(0, str(Path(__file__).parent))
import holidays as H
from content.articles import ARTICLES
from content.laender import LAND, CLAIMS_DE
from content.oesterreich import LAND_AT, CLAIMS_AT
from content.werkzeuge import URLAUBSPLANER
from content.landesgesetze import gesetz_html, GESETZE_DE
from content.shop import PRODUCTS, SHOP_LIVE

ROOT = Path(__file__).parent
FRISTEN = json.loads((ROOT / "content" / "fristen.json").read_text(encoding="utf-8"))   # Vorschriften und Beispiele des Fristenrechners
OUT = ROOT / "docs"
SITE = "https://kalenderkompass24.de"
V = "20261124c"
UPDATED = "November 2026"
CHECKED = "2. November 2026"          # sichtbare Prüfzeile auf Ratgeber-, Feiertags- und Ferienseiten
CHECKED_ISO = "2026-11-02"
CHECKED_NEW = "3. November 2026"      # Seiten, die am 3.11.2026 inhaltlich überarbeitet wurden
CHECKED_0411 = "4. November 2026"     # Seiten, die am 4.11.2026 inhaltlich ausgebaut wurden
CHECKED_0511 = "5. November 2026"     # neue Seite Mein Kalender
LASTMOD = "2026-11-04"                # lastmod in der Sitemap (Seiten ohne inhaltliche Änderung seither)
CHECKED_1811 = "18. November 2026"    # Seiten, die am 18.11.2026 neu entstanden oder inhaltlich geändert wurden
LASTMOD_1811 = "2026-11-18"
LASTMOD_2411 = "2026-11-24"           # Seiten, die am 24.11.2026 zusammengelegt oder inhaltlich geändert wurden
METHODIK = "/quellen-methodik.html"
RIS = "https://www.ris.bka.gv.at/"
TODAY = date(2026, 11, 4)        # Build-Stand: nächste Feiertage auf der Startseite, laufende Ferien
CUR = 2027                      # Hauptjahr der Seite (Planung läuft aufs nächste Jahr)
YEARS = [2026, 2027, 2028]
DATA_YEARS = range(2025, 2031)

M_AT = ["Jänner","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"]
M_DE = ["Januar"] + M_AT[1:]
MS_AT = ["Jän","Feb","Mär","Apr","Mai","Jun","Jul","Aug","Sep","Okt","Nov","Dez"]
MS_DE = ["Jan"] + MS_AT[1:]
WDL = ["Montag","Dienstag","Mittwoch","Donnerstag","Freitag","Samstag","Sonntag"]
WDS = ["Mo","Di","Mi","Do","Fr","Sa","So"]

# Seit 24.11.2026 je Land eine Feiertags- und eine Schulferienseite, je eine Seite für Kalenderwochen und Druckkalender
FT_URL = {"at": "/feiertage-oesterreich.html", "de": "/feiertage-deutschland.html"}
SF_URL = {"at": "/schulferien-oesterreich.html", "de": "/schulferien-deutschland.html"}
KW_URL = "/kalenderwochen.html"
BR_URL = "/brueckentage.html"
PRINT_URL = "/kalender-zum-ausdrucken.html"

NAV = [("/", "Feiertage"), ("/mein-kalender.html", "Mein Kalender"), (BR_URL, "Fenstertage"), ("/urlaubsplaner.html", "Urlaubsplaner"),
       (SF_URL["at"], "Schulferien"), ("/familienplaner.html", "Familienplaner"), (KW_URL, "Kalenderwochen"), (PRINT_URL, "Kalender drucken")]

env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True, trim_blocks=True, lstrip_blocks=True)
PAGES = []  # (path, priority) für die Sitemap


def mnames(country): return M_AT if country == "at" else M_DE
def mshort(country): return MS_AT if country == "at" else MS_DE
def fmt(d, country, wd=True, year=True):
    s = f"{d.day}. {mnames(country)[d.month-1]}" + (f" {d.year}" if year else "")
    return (WDL[d.weekday()] + ", " + s) if wd else s


def write(path, template, **ctx):
    base = dict(site=SITE, v=V, updated=UPDATED, nav=NAV, active=ctx.get("active", path), jsonld=[], ads=True,
                lang_at=True, years=YEARS, year=CUR, robots=None, region_attr=None, year_attr=None, og_title=None,
                checked=None, sources=None, skip_ads=(), extra_html=None, mk=False, fr=False, shop_live=SHOP_LIVE,
                ft_url=FT_URL, sf_url=SF_URL, kw_url=KW_URL, print_url=PRINT_URL, br_url=BR_URL)
    m = re.fullmatch(r"[a-z-]+?-(20\d\d)(-[a-z-]+)?\.html", path)
    if "year" not in ctx and m and int(m.group(1)) in YEARS:
        base["year"] = int(m.group(1))       # Jahresseiten zeigen immer ihr eigenes Jahr
    base.update(ctx)
    base["path"] = "/" if path == "index.html" else "/" + path
    # Anzeigenplätze nur auf indexierbaren Seiten; Einwilligung/Statistik (consent.js) bleibt überall gleich
    base["slots"] = bool(base["ads"]) and "noindex" not in (base["robots"] or "")
    if template == "tool.html":
        # Erste Anzeige erst nach dem ersten Erklärabschnitt unter dem Werkzeug
        body = base.get("body") or ""
        cut = body.find("<h2", body.find("<h2") + 1) if body.count("<h2") > 1 else -1
        base["body_first"], base["body_rest"] = (body[:cut], body[cut:]) if cut > 0 else (body, "")
    html = env.get_template(template).render(**base)
    (OUT / path).write_text(html, encoding="utf-8")
    if base.get("robots") is None:
        PAGES.append((base["path"], ctx.get("priority", 0.6), ctx.get("lastmod", LASTMOD)))


def rows_for(country, region, year):
    out = []
    for h in H.region_holidays(country, region, year):
        d = h["date"]
        out.append({"day": f"{d.day}. {mnames(country)[d.month-1]}", "wd": WDL[d.weekday()], "name": h["name"],
                    "note": h["note"], "kind": h["kind"], "weekend": d.weekday() >= 5, "date": d})
    return out


def bridge_view(country, region, year):
    res = []
    for b in H.bridge_days(country, region, year):
        take = " + ".join(f"{WDS[d.weekday()]} {d.day}. {mshort(country)[d.month-1]}" for d in b["days"])
        d0 = b["days"][0]
        res.append({"dt": f"{d0.day:02d}.{d0.month:02d}.", "take": take, "holiday": b["holiday"], "vacation": b["vacation"], "free": b["free"],
                    "from": fmt(b["start"], country, year=False), "to": fmt(b["end"], country, year=False), "raw": b})
    return res


def band_view(country, region, year):
    hol = {h["date"]: h for h in H.region_holidays(country, region, year)}
    br = {d for b in H.bridge_days(country, region, year) for d in b["days"]}
    months = []
    for m in range(1, 13):
        cells = []
        for dd in range(1, 32):
            try:
                d = date(year, m, dd)
            except ValueError:
                cells.append({"cls": "d x", "title": ""}); continue
            cls, title = "d", f"{WDS[d.weekday()]} {dd}. {mshort(country)[m-1]}"
            if d.weekday() >= 5: cls += " we"
            h = hol.get(d)
            if h and h["kind"] == "legal": cls += " ho"; title += f" – {h['name']}"
            elif h: cls += " pa"; title += f" – {h['name']}"
            if d in br: cls += " br"; title += " – Fenstertag" if country == "at" else " – Brückentag"
            cells.append({"cls": cls, "title": title})
        months.append({"label": mshort(country)[m-1], "cells": cells})
    return {"year": year, "months": months}


def region_name(country, region):
    if country == "at": return H.AT_REGIONS[region] if region else "Österreich"
    return H.DE_REGIONS[region][0] if region else "Deutschland"


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i+1, "name": n, "item": SITE + h} for i, (h, n) in enumerate(items)]}


def holiday_ld(country, region, year, rows):
    return {"@context": "https://schema.org", "@type": "ItemList",
            "name": f"Feiertage {year} {region_name(country, region)}",
            "itemListElement": [{"@type": "ListItem", "position": i+1,
                                 "name": f"{r['name']}: {r['day']} {year} ({r['wd']})"}
                                for i, r in enumerate([x for x in rows if x["kind"] == "legal"])]}


# ---------------------------------------------------------------- Daten-JSON
def build_data():
    h = {}
    for y in DATA_YEARS:
        for country, regions in (("at", [""] + list(H.AT_REGIONS)), ("de", [""] + list(H.DE_REGIONS))):
            for r in regions:
                h[f"{country}:{r}:{y}"] = [[x["date"].isoformat(), x["name"], x["kind"], x["note"]]
                                          for x in H.region_holidays(country, r, y)]
    data = {"countries": {"at": {"label": "Österreich", "regions": H.AT_REGIONS},
                          "de": {"label": "Deutschland", "regions": {k: v[0] for k, v in H.DE_REGIONS.items()}}},
            "art": H.REGION_ARTICLE, "h": h}
    (OUT / "data").mkdir(exist_ok=True)
    (OUT / "data" / "feiertage.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    import ferien as F
    sf = {f"{c}:{slug}": [[p["name"], p["start"].isoformat(), p["end"].isoformat()] for p in F.periods(c, slug)]
          for c in ("at", "de") for slug in F.regions(c)}
    (OUT / "data" / "fristen.json").write_text(json.dumps(FRISTEN, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "data" / "schulferien.json").write_text(json.dumps({"schuljahr": F.SCHOOLYEAR, "bis": F.SY_END.isoformat(), "f": sf}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ---------------------------------------------------------------- Texte je Region
def region_facts(country, region, year):
    name = region_name(country, region)
    in_name = H.region_in(region, name)
    rows = H.region_holidays(country, region, year)
    legal = [r for r in rows if r["kind"] == "legal"]
    wkd = [r for r in legal if r["date"].weekday() < 5]
    facts = []
    if country == "at":
        facts.append(f"{H.cap(in_name)} gelten wie in ganz Österreich die 13 gesetzlichen Feiertage nach § 7 Arbeitsruhegesetz. "
                     f"{year} fallen davon {len(wkd)} auf einen Werktag von Montag bis Freitag.")
        pats = [r for r in rows if r["kind"] == "patron"]
        for p in pats:
            facts.append(f"Der {p['name'].split(' (')[0]} am {fmt(p['date'], 'at')} ist {in_name} kein gesetzlicher Feiertag. "
                         "Geschäfte haben geöffnet, an den Schulen ist aber in der Regel unterrichtsfrei. Ob Betriebe oder Dienststellen freigeben, regeln Kollektivvertrag, Betriebsvereinbarung oder Dienstrecht.")
        facts.append("Der 24. und der 31. Dezember sind keine Feiertage. Viele Kollektivverträge sehen an diesen Tagen aber ganz oder ab Mittag frei vor.")
        facts.append("Den Karfreitag gibt es in Österreich seit 2019 nicht mehr als Feiertag. Stattdessen kann jede und jeder einen persönlichen Feiertag festlegen, der vom Urlaub abgezogen wird.")
    else:
        code = H.DE_REGIONS[region][1]
        extra = [r["name"] for r in legal if r["name"] not in {
            "Neujahr", "Karfreitag", "Ostermontag", "Tag der Arbeit", "Christi Himmelfahrt", "Pfingstmontag",
            "Tag der Deutschen Einheit", "1. Weihnachtsfeiertag", "2. Weihnachtsfeiertag"}]
        facts.append(f"{H.cap(H.region_nom(region, name))} hat {year} {len(legal)} gesetzliche Feiertage, {len(wkd)} davon an Werktagen von Montag bis Freitag. "
                     + (f"Zusätzlich zu den neun bundesweiten Feiertagen gilt hier: {', '.join(extra)}." if extra
                        else "Es gelten nur die neun bundesweit einheitlichen Feiertage."))
        note = H.de_partial_notes(code)
        if note: facts.append(note)
        if code == "BB":
            facts.append("Ostersonntag und Pfingstsonntag sind in Brandenburg ausdrücklich gesetzliche Feiertage. Für Beschäftigte, die sonntags arbeiten, ist das wegen der Zuschläge relevant.")
        facts.append("Fällt ein Feiertag auf ein Wochenende, gibt es keinen Ersatztag. Der 24. und 31. Dezember sind keine gesetzlichen Feiertage.")
    return facts


# ---------------------------------------------------------------- Urlaubsblöcke je Land (DE-Länderseiten)
def best_block(country, region, year, k, around, prefer=None):
    """Längster freier Block mit genau k Urlaubstagen (Mo–Fr ohne gesetzlichen Feiertag), der einen der
    Feiertage in `around` enthält. Alle Urlaubstage liegen im Jahr `year`; vor und nach dem Block liegt ein
    Arbeitstag. Bei Gleichstand gewinnt der Block mit dem höheren Wert `prefer(take)` (z. B. mehr schulfreie
    Urlaubstage), danach der frühere."""
    off = set()
    for y in (year - 1, year, year + 1):
        off |= H.off_days(country, region, y)
    wk = lambda d: H.is_workday(d, off)
    best = None
    lo, hi = min(around) - timedelta(30), max(around) + timedelta(30)
    starts = [lo + timedelta(i) for i in range((hi - lo).days + 1)]
    for a in starts:
        if not wk(a - timedelta(1)) or a > min(around): continue
        for i in range(0, 40):
            b = a + timedelta(i)
            if not any(a <= h <= b for h in around): continue
            if not wk(b + timedelta(1)): continue
            take = [a + timedelta(j) for j in range(i + 1) if wk(a + timedelta(j))]
            if len(take) > k: break
            if len(take) != k or take[0].year != year or take[-1].year != year: continue
            free = i + 1
            score = (free, prefer(take) if prefer else 0)
            if best is None or score > best["score"]:
                best = {"from": a, "to": b, "take": take, "free": free, "vacation": k, "score": score}
    return best


def check_block(country, region, blk):
    """Unabhängige Gegenrechnung über die Feiertagsliste (nicht über off_days)."""
    names = {h["date"] for y in (blk["from"].year - 1, blk["from"].year, blk["to"].year + 1)
             for h in H.region_holidays(country, region, y) if h["kind"] == "legal"}
    work = lambda d: d.weekday() <= 4 and d not in names
    n = (blk["to"] - blk["from"]).days + 1
    assert n == blk["free"], blk
    assert sum(work(blk["from"] + timedelta(i)) for i in range(n)) == blk["vacation"] == len(blk["take"]), blk
    assert work(blk["from"] - timedelta(1)) and work(blk["to"] + timedelta(1)), blk


def school_free(country, slug, days):
    """Zahl der Tage aus `days`, die in amtlichen Schulferien oder an schulfreien Tagen liegen; None außerhalb des Schuljahres."""
    import ferien as F
    if any(d < F.SY_START or d > F.SY_END for d in days): return None
    ps = F.periods(country, slug)
    return sum(any(p["start"] <= d <= p["end"] for p in ps) for d in days)


def de_plan_html(slug, year):
    """Berechneter Abschnitt „Urlaub planen“ für eine deutsche Länderseite: je Feiertag (Mo–Fr) der beste Block
    mit einem und mit vier Urlaubstagen, dazu wie viele der Urlaubstage schulfrei sind."""
    name, code = H.DE_REGIONS[slug]
    in_name = H.region_in(slug, name)
    legal = [h for h in H.region_holidays("de", slug, year) if h["kind"] == "legal"]
    wkd = [h for h in legal if h["date"].weekday() < 5]
    wke = [h for h in legal if h["date"].weekday() >= 5]
    groups = []
    for h in wkd:
        if groups and (h["date"] - groups[-1][-1]["date"]).days <= 4: groups[-1].append(h)
        else: groups.append([h])
    sd = lambda d: f"{WDS[d.weekday()]} {d.day}. {MS_DE[d.month-1]}"
    rng = lambda b: (f"{b['from'].day}.–{fmt(b['to'], 'de', wd=False, year=b['to'].year != year)}" if b["from"].month == b["to"].month
                     else f"{fmt(b['from'], 'de', wd=False, year=False)} – {fmt(b['to'], 'de', wd=False, year=b['to'].year != year)}")
    rows, longest, fam_rows = [], None, []
    for g in groups:
        around = [h["date"] for h in g]
        pref = lambda take: school_free("de", slug, take) or 0
        one, four = best_block("de", slug, year, 1, around, pref), best_block("de", slug, year, 4, around, pref)
        for b in (one, four):
            if b: check_block("de", slug, b)
        sf = school_free("de", slug, four["take"]) if four else None
        fam_rows.append((g, sf))
        if four and (longest is None or four["free"] > longest[1]["free"]): longest = (g, four)
        label = " und ".join(h["name"] for h in g)
        c1 = f"{sd(one['take'][0])} → {one['free']} Tage ({rng(one)})" if one else "–"
        c4 = f"{' + '.join(sd(d) for d in four['take'])} → {four['free']} Tage ({rng(four)})" if four else "–"
        cs = ("Schuljahr 2027/28 noch nicht in unseren Daten" if sf is None else
              "keiner schulfrei" if sf == 0 else "alle schulfrei" if sf == 4 else f"{sf} von 4 schulfrei")
        rows.append(f"<tr><td><strong>{label}</strong><div class='small muted'>{', '.join(sd(h['date']) for h in g)}</div></td><td>{c1}</td><td>{c4}</td><td>{cs}</td></tr>")
    we_txt = (", ".join(f"{h['name']} ({WDL[h['date'].weekday()]})" for h in wke[:-1]) + (" und " if len(wke) > 1 else "") + f"{wke[-1]['name']} ({WDL[wke[-1]['date'].weekday()]})") if wke else ""
    g, lb = longest
    fams = [(sf, gg) for gg, sf in fam_rows if sf]
    if fams:
        top = max(f[0] for f in fams)
        names_top = [" und ".join(h["name"] for h in gg) for sf, gg in fams if sf == top]
        fam = (f"Für Eltern passt {year} am besten der Block rund um {' sowie '.join(names_top)}: Dort {'sind alle vier Urlaubstage' if top == 4 else 'ist einer der vier Urlaubstage' if top == 1 else f'sind {top} der vier Urlaubstage'} auch schulfrei.")
    else:
        fam = "Keiner der Vier-Tage-Blöcke fällt in die Schulferien – Eltern müssen für diese Tage eine Betreuung einplanen oder den Urlaub an die Ferien anpassen."
    # Erklärung der Spalten steht einmal über allen Ländern (de_main_html)
    return f"""
<h4>Urlaub {year} {in_name}: die ergiebigsten Termine</h4>
{('<p>Aufs Wochenende ' + ('fällt ' if len(wke) == 1 else 'fallen ') + we_txt + '.</p>') if wke else ''}
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Feiertag</th><th scope="col">1 Urlaubstag</th><th scope="col">4 Urlaubstage</th><th scope="col">davon schulfrei</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>Den längsten Block mit vier Urlaubstagen gibt es rund um {' und '.join(h['name'] for h in g)}: {lb['free']} Tage vom {fmt(lb['from'], 'de', year=False)} bis {fmt(lb['to'], 'de', year=lb['to'].year != year)}. {fam}</p>
"""


# ---------------------------------------------------------------- Seiten
def build_home():
    t = TODAY
    # Statisch nur Datumsangaben (ohne „in X Tagen“), damit die Seite ohne JavaScript nie veraltet wirkt;
    # app.js ersetzt den Kasten im Browser durch den tagesaktuellen Countdown für das gewählte Bundesland.
    nxt = [r for y in (t.year, t.year+1) for r in H.region_holidays("at", "", y) if r["date"] >= t][:3]
    iw = TODAY.isocalendar()
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "Kalenderkompass 24", "url": SITE + "/",
           "inLanguage": "de", "description": "Feiertage, Brückentage und Urlaubsplanung für Österreich und Deutschland."}]
    # Feiertagstabelle, Fenstertage und .ics stehen seit 24.11.2026 nur noch auf den Länderseiten (FT_URL)
    write("index.html", "home.html", title=f"Feiertage, Fenster- & Brückentage {CUR}: Österreich & Deutschland",
          description=f"Alle Feiertage {CUR} mit Fenstertagen (Österreich) und Brückentagen (Deutschland) für jedes Bundesland – mit eigenem Kalender, Urlaubsplaner und Export.",
          next_list=[{"name": r["name"], "date": fmt(r["date"], "at")} for r in nxt], next_sheet={"month": M_AT[nxt[0]["date"].month-1], "day": nxt[0]["date"].day, "wd": WDS[nxt[0]["date"].weekday()] + " · KW " + str(nxt[0]["date"].isocalendar()[1])}, next_asof=fmt(t, "at", wd=False), band=band_view("at", "", CUR),
          year_attr=CUR,
          at_regions=list(H.AT_REGIONS.items()), de_regions=[(k, v[0]) for k, v in H.DE_REGIONS.items()],
          articles=ARTICLES, kw={"week": iw[1], "year": iw[0]}, jsonld=ld, priority=1.0, active="/", mk=True, lastmod=LASTMOD_2411,
          skip_ads=("half", "sky"))   # Seitenleisten-Anzeigen lägen direkt neben Brückentagen und Urlaubsplaner


def sd(d, country):
    """Kurzes Datum mit Wochentag: „Do 27. Mai“."""
    return f"{WDS[d.weekday()]} {d.day}. {mshort(country)[d.month-1]}"


def jlist(xs):
    return (", ".join(xs[:-1]) + " und " + xs[-1]) if len(xs) > 1 else (xs[0] if xs else "")


def region_choice(country, years=YEARS, default=CUR):
    """Jahr (Schaltflächen mit Sprungmarke #jahr-JJJJ) und Bundesland für die Länderseiten."""
    regs = H.AT_REGIONS if country == "at" else {k: v[0] for k, v in H.DE_REGIONS.items()}
    first = "ganz Österreich" if country == "at" else "bundesweit"
    opts = f'<option value="">{first}</option>' + "".join(f'<option value="{k}">{v}</option>' for k, v in regs.items())
    return year_buttons(years, default) + f'<label>Bundesland<select data-region>{opts}</select></label>'


def year_buttons(years, default):
    btns = "".join(f'<button type="button" class="btn ghost" id="jahr-{y}" data-set-year="{y}" aria-pressed="{"true" if y == default else "false"}">{y}</button>'
                   for y in years)
    return f'<div class="jahr-wahl"><span id="jahr-wahl-titel">Jahr</span><div class="jahre" role="group" aria-labelledby="jahr-wahl-titel">{btns}</div></div>'


def at_main_html():
    """Österreich-Seite unterhalb der Werkzeuge: Jahresvergleich, Landespatrone, Hintergrund, Bundesländer."""
    c = "at"
    by = {y: {h["name"]: h["date"] for h in H.region_holidays(c, "", y)} for y in YEARS}
    names = [h["name"] for h in H.region_holidays(c, "", CUR)]
    assert all(set(by[y]) == set(names) for y in YEARS) and len(names) == 13
    cell = lambda d: f"<td class='date{' muted' if d.weekday() >= 5 else ''}'>{sd(d, c)}</td>"
    comp = "".join(f"<tr><td>{n}</td>{''.join(cell(by[y][n]) for y in YEARS)}</tr>" for n in names)
    nums = []
    for y in YEARS:
        rows = H.region_holidays(c, "", y)
        we = [h for h in rows if h["date"].weekday() >= 5]
        mofr = [h for h in rows if h["date"].weekday() in (0, 4)]
        nums.append(f"<tr><td><strong>{y}</strong></td><td>{len(rows) - len(we)}</td><td>{len(we)}</td><td>{len(mofr)}</td>"
                    f"<td>{len(H.bridge_days(c, '', y))}</td><td>{fmt(H.easter(y), c, wd=False, year=False)}</td></tr>")
    pats = {}
    for slug, lst in H.AT_PATRONS.items():
        for (m, d), n in lst:
            pats.setdefault((m, d, n), []).append(slug)
    prow = "".join(f"<tr><td class='date'>{d}. {M_AT[m-1]}</td><td>{n.split(' (')[0]}</td><td>{', '.join(f'<a href=\"#{s}\">{H.AT_REGIONS[s]}</a>' for s in sorted(ss, key=lambda s: H.AT_REGIONS[s]))}</td>"
                   + "".join(f"<td>{WDS[date(y, m, d).weekday()]}</td>" for y in YEARS) + "</tr>"
                   for (m, d, n), ss in sorted(pats.items()))
    yh = "".join(f'<th scope="col">{y}</th>' for y in YEARS)
    regions = "".join(f'<section id="{slug}" class="land"><h3>{name}</h3>{LAND_AT[slug]}</section>' for slug, name in H.AT_REGIONS.items())
    tiles = "".join(f'<li><a href="#{slug}">{name}</a></li>' for slug, name in H.AT_REGIONS.items())
    return f"""
<h2>Die Feiertage 2026, 2027 und 2028 im Vergleich</h2>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Feiertag</th>{yh}</tr></thead><tbody>{comp}</tbody></table></div>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Jahr</th><th scope="col">Feiertage Mo–Fr</th><th scope="col">am Wochenende</th><th scope="col">am Montag oder Freitag</th><th scope="col">Fenstertage</th><th scope="col">Ostersonntag</th></tr></thead><tbody>{''.join(nums)}</tbody></table></div>
<p class="small muted">Ausgegraut: Feiertag am Samstag oder Sonntag – einen Ersatztag gibt es dafür nicht. Feiertage am Montag oder Freitag bringen ein langes Wochenende ohne Urlaub; Feiertage am Dienstag, Mittwoch oder Donnerstag sind die Kandidaten für Fenstertage.</p>

<h2>Landespatrone und schulfreie Tage</h2>
<p>Diese Tage sind in Österreich keine gesetzlichen Feiertage. Geschäfte haben offen, an Schulen ist in der Regel frei, und manche Betriebe und Behörden geben frei.</p>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Datum</th><th scope="col">Tag</th><th scope="col">Bundesland</th>{yh}</tr></thead><tbody>{prow}</tbody></table></div>
{at_hintergrund_html(CUR)}
<h2 id="bundeslaender">Die neun Bundesländer</h2>
<ul class="tiles no-print">{tiles}</ul>
{regions}
"""


def at_hintergrund_html(year):
    return f"""
<h2 id="hintergrund">Woher die österreichischen Feiertage kommen</h2>
<p>Zehn der 13 Feiertage sind kirchlichen Ursprungs: Heilige Drei Könige, Ostermontag, Christi Himmelfahrt, Pfingstmontag, Fronleichnam, Mariä Himmelfahrt, Allerheiligen, Mariä Empfängnis, Christtag und Stefanitag. Die beweglichen davon hängen am Ostersonntag – {year} ist das der {fmt(H.easter(year), 'at', wd=False)}. Weltlich sind Neujahr, der <strong>Staatsfeiertag</strong> am 1. Mai und der <strong>Nationalfeiertag</strong> am 26. Oktober. Er erinnert an den 26. Oktober 1955, an dem der Nationalrat das Bundesverfassungsgesetz über die immerwährende Neutralität beschloss.</p>
<p>Der <strong>Karfreitag</strong> war bis 2018 nur für Angehörige der evangelischen Kirchen, der Altkatholischen und der Methodistischen Kirche ein Feiertag. Nachdem der Europäische Gerichtshof diese Regel im Jänner 2019 als Diskriminierung beurteilt hatte, wurde sie gestrichen. Seitdem gibt es den <a href="/persoenlicher-feiertag-oesterreich.html">persönlichen Feiertag</a>: einen Urlaubstag pro Jahr, den alle Beschäftigten mit drei Monaten Vorlauf selbst festlegen können.</p>

<h2>Was an Feiertagen gilt</h2>
<p>Grundlage ist das Arbeitsruhegesetz (ARG). An den 13 Feiertagen haben Arbeitnehmerinnen und Arbeitnehmer Anspruch auf ununterbrochene Ruhe von mindestens 24 Stunden und behalten ihr Entgelt. Wer an einem Feiertag arbeiten muss, bekommt zusätzlich zum fortgezahlten Entgelt die geleistete Arbeit bezahlt (§ 9 ARG). Eine Besonderheit ist der 8. Dezember: Geschäfte dürfen an Mariä Empfängnis öffnen, sofern der Tag nicht auf einen Sonntag fällt; Beschäftigte im Handel können die Arbeit an diesem Tag aber ablehnen. Die Landespatrone sind keine Feiertage im Sinn des ARG – ob Betriebe freigeben, regeln Kollektivvertrag, Betriebsvereinbarung oder Dienstrecht. Der 24. und der 31. Dezember sind ebenfalls keine Feiertage, viele Kollektivverträge sehen aber ganz oder ab Mittag frei vor.</p>
"""


def de_main_html():
    """Deutschland-Seite unterhalb der Werkzeuge: Matrix mit Terminen 2026–2028, Länderbilanz, Hintergrund, Länder."""
    c, year = "de", CUR
    codes = [v[1] for v in H.DE_REGIONS.values()]
    allh, dates = {}, {}
    for y in YEARS:
        for slug, (name, code) in H.DE_REGIONS.items():
            for r in H.region_holidays(c, slug, y):
                if r["kind"] != "legal": continue          # schulfreie Tage (z. B. Buß- und Bettag in Bayern) sind keine Feiertage
                dates.setdefault(r["name"], {})[y] = r["date"]
                if y == year: allh.setdefault((r["date"], r["name"]), set()).add(code)
    assert all(len(v) == len(YEARS) for v in dates.values()), dates
    mrows = "".join(
        f"<tr><td><strong>{n}</strong><div class='small muted'>{' · '.join(f'{y}: {sd(dates[n][y], c)}' for y in YEARS)}</div></td>"
        + "".join(f"<td>{'<span class=\"yes\" aria-label=\"ja\">●</span>' if cd in s else '<span class=\"muted\" aria-label=\"nein\">–</span>'}</td>" for cd in codes) + "</tr>"
        for (d, n), s in sorted(allh.items()))
    heads = "".join(f'<th scope="col" title="{v[0]}">{v[1]}</th>' for v in H.DE_REGIONS.values())
    legend = "Kürzel: " + ", ".join(f"{v[1]} = {v[0]}" for v in H.DE_REGIONS.values()) + ". Mariä Himmelfahrt in Bayern gilt in Gemeinden mit überwiegend katholischer Bevölkerung."

    nat = {h["name"] for h in H.region_holidays(c, "", year)}
    per, where = [], {}
    for slug, (name, code) in H.DE_REGIONS.items():
        legal = {y: [h for h in H.region_holidays(c, slug, y) if h["kind"] == "legal"] for y in YEARS}
        extra = [h for h in legal[year] if h["name"] not in nat]
        for h in extra: where.setdefault(h["name"], []).append(name)
        per.append((slug, name, len(legal[year]), {y: sum(h["date"].weekday() < 5 for h in legal[y]) for y in YEARS}, extra))
    rows = "".join(f"<tr><td><a href='#{slug}'>{name}</a></td><td>{n}</td>" + "".join(f"<td>{w[y]}</td>" for y in YEARS)
                   + f"<td>{', '.join(h['name'] for h in ex) or '–'}</td></tr>" for slug, name, n, w, ex in per)
    mx, mn = max(p[3][year] for p in per), min(p[3][year] for p in per)
    most = [p[1] for p in per if p[3][year] == mx]; least = [p[1] for p in per if p[3][year] == mn]
    nat_we = [h for h in H.region_holidays(c, "", year) if h["date"].weekday() >= 5]
    yh = "".join(f'<th scope="col">Mo–Fr {y}</th>' for y in YEARS)

    tiles = "".join(f'<li><a href="#{slug}">{name}</a></li>' for slug, (name, code) in H.DE_REGIONS.items())
    laender = []
    for slug, (name, code) in H.DE_REGIONS.items():
        facts = region_facts(c, slug, year)[:-1]     # der letzte Satz gilt für alle Länder und steht im Hintergrund
        if slug == "bayern": facts = [f for f in facts if "Augsburg" not in f]   # steht mit Fundstelle im Gesetzesabschnitt
        own = (LAND.get(slug) or "").replace("<h3>", "<h4>").replace("</h3>", "</h4>")
        laender.append(f'<section id="{slug}" class="land"><h3>{name}</h3>' + "".join(f"<p>{f}</p>" for f in facts)
                       + own + gesetz_html(slug) + (de_plan_html(slug, year) if own else "") + "</section>")   # Urlaubsblöcke wie bisher nur bei Ländern mit eigenem Text
    return f"""
<h2>Welcher Feiertag gilt wo?</h2>
<p>Ein roter Punkt bedeutet: gesetzlicher Feiertag im jeweiligen Land. Unter jedem Feiertag stehen seine Termine 2026, 2027 und 2028.</p>
<div class="scroll"><table class="tbl matrix"><thead><tr><th scope="col">Feiertag</th>{heads}</tr></thead><tbody>{mrows}</tbody></table></div>
<p class="small muted">{legend}</p>

<h2>Feiertage je Bundesland</h2>
<p>Die Zahl der gesetzlichen Feiertage schwankt in Deutschland zwischen {min(p[2] for p in per)} und {max(p[2] for p in per)}. Entscheidend für die freien Tage ist aber, wie viele davon auf einen Werktag fallen: {year} sind das am meisten in {jlist(most)} ({mx}), am wenigsten in {jlist(least)} ({mn}). Bundesweit {'liegt einer' if len(nat_we) == 1 else 'liegen ' + str(len(nat_we))} der neun gemeinsamen Feiertage {year} auf einem Wochenende{(': ' + jlist([h['name'] for h in nat_we])) if nat_we else ''}. Einen Ersatztag gibt es dafür in keinem Land.</p>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Bundesland</th><th scope="col">Feiertage</th>{yh}<th scope="col">zusätzlich zu den neun bundesweiten</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted">Gezählt sind landesweite gesetzliche Feiertage; Bayern mit Mariä Himmelfahrt, das dort in Gemeinden mit überwiegend katholischer Bevölkerung gilt. Brandenburg zählt Ostersonntag und Pfingstsonntag ausdrücklich als Feiertage mit, die immer auf einen Sonntag fallen.</p>
<h3>2026: zwei Samstage im Herbst</h3><p>Der 3. und der 31. Oktober liegen 2026 beide auf einem Samstag. Beim Vergleich zweier Stellen mit einer Montag-bis-Freitag-Woche macht der zusätzliche Reformationstag im betreffenden Bundesland in diesem Jahr daher keinen weiteren freien Werktag aus. In der Spalte mit den Feiertagen wird er dennoch gezählt.</p>
<h3>2028: eine Urlaubsentscheidung im Oktober</h3><p>Der 3. Oktober fällt auf einen Dienstag. Wer normalerweise Montag bis Freitag arbeitet und Montag, den 2. Oktober, freinimmt, hat vom 30. September bis 3. Oktober vier Tage zusammenhängend frei. Vier Wochen später ergibt sich dieselbe Konstellation am 30. und 31. Oktober ausschließlich dort, wo der Reformationstag arbeitsfrei ist.</p>
{de_hintergrund_html(year, where)}
<h2 id="laender">Die 16 Länder</h2>
<ul class="tiles no-print">{tiles}</ul>
<p>Je Land steht unten, was gilt; bei {len(LAND)} Ländern dazu, was ein und was vier Urlaubstage rund um jeden Feiertag an einem Werktag {year} bringen. Fünftagewoche; 24. und 31. Dezember als Arbeitstage; Feiertage einzelner Gemeinden nicht berücksichtigt. „davon schulfrei“: Urlaubstage, an denen nach dem amtlichen Ferienkalender auch die Schulen des Landes geschlossen sind. Andere Urlaubsmengen rechnet der <a href="/urlaubsplaner.html">Urlaubsplaner</a> durch.</p>
{''.join(laender)}
"""


def de_hintergrund_html(year, where):
    w = lambda n: jlist(sorted(where.get(n, [])))
    e = H.easter(year)
    fl = e + timedelta(60)
    bb = H.buss_und_bettag(year)
    assert where.get("Buß- und Bettag") == ["Sachsen"] and where.get("Weltkindertag") == ["Thüringen"]
    assert sorted(where.get("Internationaler Frauentag")) == ["Berlin", "Mecklenburg-Vorpommern"]
    return f"""
<h2 id="hintergrund">Rechtsgrundlage: die Feiertagsgesetze der Länder</h2>
<p>Für Feiertage sind in Deutschland die Länder zuständig. Jedes der 16 Länder hat ein eigenes Sonn- und Feiertagsgesetz, das die gesetzlichen Feiertage aufzählt und regelt, was an ihnen erlaubt ist. Nur der Tag der Deutschen Einheit ist bundesrechtlich festgelegt: Artikel 2 Absatz 2 des Einigungsvertrags bestimmt den 3. Oktober als gesetzlichen Feiertag. Das Grundgesetz schützt die Sonntage und die staatlich anerkannten Feiertage „als Tage der Arbeitsruhe und der seelischen Erhebung“ (Art. 140 GG in Verbindung mit Art. 139 der Weimarer Reichsverfassung), legt aber selbst keine Feiertage fest.</p>
<p>Daraus folgt eine praktische Regel: Für Beschäftigte zählen die Feiertage am Arbeitsort, nicht am Wohnort. Wer in Mainz wohnt und in Frankfurt arbeitet, hat an Allerheiligen keinen freien Tag; wer in Leipzig wohnt und in Halle arbeitet, hat am Buß- und Bettag keinen. Fällt ein Feiertag auf ein Wochenende, entfällt er ersatzlos. Der 24. und der 31. Dezember sind in keinem Land gesetzliche Feiertage; viele Tarifverträge stellen sie aber ganz oder ab Mittag frei.</p>

<h2>Die Zusatzfeiertage und woher sie kommen</h2>
<ul>
<li><strong>Heilige Drei Könige (6. Januar)</strong> – in {w('Heilige Drei Könige')}. Das Fest der Erscheinung des Herrn (Epiphanias) erinnert an die Sterndeuter aus dem Osten, die nach dem Matthäusevangelium dem neugeborenen Jesus Gaben brachten.</li>
<li><strong>Internationaler Frauentag (8. März)</strong> – in {w('Internationaler Frauentag')}. Berlin hat ihn 2019 eingeführt, Mecklenburg-Vorpommern 2023. Der erste Frauentag fand 1911 statt, seit 1921 wird er am 8. März begangen.</li>
<li><strong>Fronleichnam</strong> – in {w('Fronleichnam')}, {year} am {fmt(fl, 'de', year=False)}. Das katholische Fest des Leibes und Blutes Christi liegt 60 Tage nach Ostern, immer an einem Donnerstag. In einzelnen katholischen Gemeinden Sachsens (Oberlausitz) und Thüringens (Eichsfeld) ist es zusätzlich Feiertag.</li>
<li><strong>Mariä Himmelfahrt (15. August)</strong> – im Saarland landesweit, in Bayern in Gemeinden mit überwiegend katholischer Bevölkerung. Gefeiert wird die Aufnahme Marias in den Himmel.</li>
<li><strong>Weltkindertag (20. September)</strong> – nur in Thüringen, seit 2019. Die Vereinten Nationen hatten 1954 empfohlen, einen Tag für Kinder einzuführen.</li>
<li><strong>Reformationstag (31. Oktober)</strong> – in {w('Reformationstag')}. Er erinnert an Martin Luthers 95 Thesen von 1517. 2017 war er zum 500. Jubiläum einmalig bundesweit frei; Bremen, Hamburg, Niedersachsen und Schleswig-Holstein haben ihn 2018 dauerhaft eingeführt.</li>
<li><strong>Allerheiligen (1. November)</strong> – in {w('Allerheiligen')}. Die katholische Kirche gedenkt an diesem Tag aller Heiligen; viele Familien besuchen die Gräber ihrer Angehörigen.</li>
<li><strong>Buß- und Bettag</strong> – nur in Sachsen, {year} am {fmt(bb, 'de', year=False)}. Er liegt immer am Mittwoch vor dem 23. November. In den übrigen Ländern wurde er ab 1995 abgeschafft, um die Arbeitgeber bei der Finanzierung der Pflegeversicherung zu entlasten; Beschäftigte in Sachsen tragen dafür einen höheren Anteil am Pflegeversicherungsbeitrag. In Bayern ist an diesem Tag schulfrei.</li>
<li><strong>Augsburger Hohes Friedensfest (8. August)</strong> – nur im Stadtgebiet von Augsburg. Die Stadt feiert seit 1650 das Ende der Benachteiligung der Protestanten nach dem Dreißigjährigen Krieg. Weil es nicht im ganzen Land gilt, rechnen wir es nicht mit.</li>
</ul>
<p>Ostersonntag und Pfingstsonntag sind überall Sonntage und damit ohnehin arbeitsfrei; Brandenburg nennt sie zusätzlich ausdrücklich als Feiertage, was für Zuschläge bei Sonntagsarbeit eine Rolle spielen kann. Wie wir rechnen und welche Quellen wir nutzen, steht unter <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>; Brücken- und Urlaubstage für jedes Land findest du bei den <a href="{BR_URL}#jahr-{year}">Brückentagen {year}</a>.</p>
"""


def build_feiertage(country):
    import ferien as F
    year = CUR
    rows = rows_for(country, "", year)
    bl = bridge_view(country, "", year)
    wk = len([r for r in rows if r["kind"] == "legal" and r["date"].weekday() < 5])
    path = FT_URL[country].lstrip("/")
    if country == "at":
        cname, crumbs = "Österreich", [("/", "Start"), (FT_URL["at"], "Feiertage Österreich")]
        ctx = dict(title="Feiertage Österreich 2026–2028: alle 13 Termine, Fenstertage & Landespatrone | Kalenderkompass 24",
                   description=f"Die 13 gesetzlichen Feiertage in Österreich für 2026, {year} und 2028 mit Wochentag, Fenstertagen, Landespatronen und den Besonderheiten aller neun Bundesländer.",
                   h1="Feiertage in Österreich",
                   lead=f"Österreich hat 13 gesetzliche Feiertage, bundesweit einheitlich. {year} fallen {wk} davon auf einen Werktag, dazu kommen {len(bl)} Fenstertage. Jahr und Bundesland wählst du oben; darunter stehen die Landespatrone und die Besonderheiten jedes Bundeslandes.",
                   regions_id="bundeslaender", regions_label="Die neun Bundesländer", in_country="in Österreich", bt="Fenstertage",
                   bridge_note=None, main_html=at_main_html(), other=(FT_URL["de"], "Feiertage Deutschland"),
                   sources=[("Arbeitsruhegesetz § 7 im RIS", RIS), F.SRC_AT], checked=CHECKED_0411, lang_at=True)
    else:
        cname, crumbs = "Deutschland", [("/", "Start"), (FT_URL["de"], "Feiertage Deutschland")]
        ctx = dict(title="Feiertage Deutschland 2026–2028: alle Bundesländer im Vergleich | Kalenderkompass 24",
                   description=f"Feiertage in Deutschland für 2026, {year} und 2028: die 9 bundesweiten Feiertage, welcher Feiertag in welchem Bundesland gilt, und die Besonderheiten aller 16 Länder.",
                   h1="Feiertage in Deutschland",
                   lead=f"Neun Feiertage gelten bundesweit, {year} liegen {wk} davon auf Werktagen. Alle weiteren legen die Länder fest – Jahr und Land wählst du oben, die Übersicht zeigt, wo welcher Feiertag gilt.",
                   regions_id="laender", regions_label="Die 16 Länder", in_country="in Deutschland", bt="Brückentage",
                   bridge_note=f"Ohne gewähltes Land: nur die neun bundesweiten Feiertage. Landesfeiertage verändern die Brückentage – alle Länder im Vergleich stehen bei den <a href=\"{BR_URL}#jahr-{year}\">Brückentagen {year}</a>.",
                   main_html=de_main_html(), other=(FT_URL["at"], "Feiertage Österreich"),
                   sources=None, checked=CHECKED_0411, lang_at=False)
    write(path, "feiertage.html", **ctx, country=country, country_name=cname, wahl=region_choice(country),
          band=band_view(country, "", year), rows=rows, bridge_list=bl, crumbs=crumbs,
          region_attr=f"{country}::{year}", year_attr=year, lastmod=LASTMOD_2411,
          jsonld=[crumbs_ld(crumbs), holiday_ld(country, "", year, rows)], active="/", priority=0.9)


def bridge_table(year):
    """Fenster- und Brückentage eines Jahres: eine Zeile je Termin, dazu, wo er gilt (statt einer Liste je Land)."""
    groups = {}
    def add(b, country, slug=None, name=None):
        r = b["raw"]
        g = groups.setdefault((tuple(r["days"]), r["holiday"], r["start"], r["end"]), {"b": r, "at": False, "de": []})
        if country == "at": g["at"] = True
        else: g["de"].append((slug, name))
    at = bridge_view("at", "", year)
    for b in at: add(b, "at")
    per = {}
    for slug, (name, code) in H.DE_REGIONS.items():
        bl = bridge_view("de", slug, year)
        per[name] = len(bl)
        for b in bl: add(b, "de", slug, name)
    short = lambda d: f"{WDS[d.weekday()]} {d.day}.{d.month}."
    rows = []
    for key in sorted(groups):
        g = groups[key]; b = g["b"]
        where = (["Österreich"] if g["at"] else []) + (
            ["Deutschland: alle 16 Länder"] if len(g["de"]) == 16 else
            ["Deutschland: " + ", ".join(f"<a href='{FT_URL['de']}#{s}'>{n}</a>" for s, n in g["de"])] if g["de"] else [])
        rows.append(f"<tr><td class='date'>{' + '.join(short(d) for d in b['days'])}</td><td>{b['holiday']}</td>"
                    f"<td><strong>{b['vacation']} → {b['free']}</strong><div class='small muted'>{short(b['start'])}–{short(b['end'])}</div></td><td>{'<br>'.join(where)}</td></tr>")
    mx, mn = max(per.values()), min(per.values())
    most = [n for n, v in per.items() if v == mx]; least = [n for n, v in per.items() if v == mn]
    return (f"<h2 id='jahr-{year}'>Alle Fenster- und Brückentage {year}</h2>"
            f"<p>{year} hat Österreich {len(at)} Fenstertage. In Deutschland {'kommt' if len(most) == 1 else 'kommen'} {jlist(most)} auf {mx} Brückentage, {jlist(least)} auf {mn}.</p>"
            f"<div class='scroll'><table class='tbl'><thead><tr><th scope='col'>Urlaub nehmen</th><th scope='col'>rund um</th><th scope='col'>Urlaub → frei</th><th scope='col'>gilt in</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>")


BRIDGE_YEARS = (2027, 2028)


def build_bridges():
    guide = {
        2027: """<h2>Vier Urlaubstage im Jänner oder drei einzelne lange Wochenenden?</h2>
<p>In Österreich lassen sich rund um den 6. Jänner zwei Vorschläge aus der Tabelle verbinden.
Mit Urlaub am 4., 5., 7. und 8. Jänner reicht die freie Zeit bei einer Arbeitswoche von Montag bis Freitag
vom 1. bis zum 10. Jänner. Das sind zehn zusammenhängende Kalendertage. Beim Addieren der beiden
Tabellenzeilen würde man den 6. Jänner doppelt zählen.</p>
<p>Wer lieber einzelne Tage nimmt, kann den 7. Mai, den 28. Mai und den 25. Oktober wählen.
Jeder dieser Termine ergibt in Österreich vier freie Tage am Stück. Für ein Treffen mit Freunden
aus mehreren deutschen Bundesländern bietet sich der 7. Mai an: Christi Himmelfahrt am Vortag
gilt in allen 16 Ländern.</p>""",
        2028: """<h2>Zwei Möglichkeiten für eine gemeinsame Herbstreise</h2>
<p>Wer in Deutschland von Montag bis Freitag arbeitet, kann am Montag, dem 2. Oktober,
einen Urlaubstag einsetzen. Zusammen mit dem Wochenende und dem Tag der Deutschen Einheit
ergibt das vier freie Tage vom 30. September bis zum 3. Oktober. In Österreich ist der
3. Oktober ein Arbeitstag. Für denselben Reisezeitraum sind dort zwei Urlaubstage nötig.</p>
<p>In Österreich lassen sich der Nationalfeiertag am Donnerstag, dem 26. Oktober, und Allerheiligen
am Mittwoch, dem 1. November, verbinden. Mit Urlaub am 27., 30. und 31. Oktober werden daraus
sieben freie Tage am Stück. Für gemeinsame Pläne mit einem deutschen Arbeitsort prüfe zusätzlich,
ob Allerheiligen dort ein gesetzlicher Feiertag ist.</p>""",
    }
    tool = ("<p class='jump no-print'>" + " ".join(f"<a class='btn ghost' href='#jahr-{y}'>{y}</a>" for y in BRIDGE_YEARS) + "</p>"
            "<p>In Österreich sind die Fenstertage in allen Bundesländern dieselben, weil die gesetzlichen Feiertage überall gleich sind. In Deutschland hängen die Brückentage "
            "von den Landesfeiertagen ab. Jeder Termin steht in der Tabelle seines Jahres nur einmal, mit allen Ländern, in denen er gilt. "
            f"Die Feiertage selbst stehen bei den Feiertagen in <a href='{FT_URL['at']}'>Österreich</a> und <a href='{FT_URL['de']}'>Deutschland</a>.</p>"
            "<p class='small muted'>Urlaub → frei: nötige Urlaubstage → freie Tage am Stück, darunter der freie Zeitraum. Fünftagewoche von Montag bis Freitag; "
            "Landespatrone in Österreich und Feiertage einzelner Gemeinden zählen nicht mit.</p>")
    body = "".join(bridge_table(y) + guide[y] for y in BRIDGE_YEARS) + """<p>Weitere Zeiträume mit deinem Urlaubskontingent berechnet der
<a href="/urlaubsplaner.html">Urlaubsplaner</a>. Die Zählweise erklärt der
<a href="/fenstertag-zwickeltag-brueckentag.html">Ratgeber zu Brücken- und Fenstertagen</a>.</p>"""
    crumbs = [("/", "Start"), (BR_URL, "Fenster- und Brückentage")]
    write(BR_URL.lstrip("/"), "tool.html",
          title="Fenster- & Brückentage 2027 und 2028: Österreich & Deutschland | Kalenderkompass 24",
          description="Alle Brückentage 2027 und 2028: die Fenstertage in Österreich und die Brückentage jedes deutschen Bundeslandes – mit freien Tagen pro Urlaubstag.",
          h1="Fenster- und Brückentage 2027 und 2028", lead="Mit wenig Urlaub viel frei: alle Fenstertage in Österreich und die Brückentage in jedem deutschen Bundesland, für 2027 und 2028.",
          tool=tool, body=body, crumbs=crumbs, show_picker=False, related=[a for a in ARTICLES if a["slug"] in ("ferien-planen", "fenstertag-zwickeltag-brueckentag")],
          jsonld=[crumbs_ld(crumbs)], lastmod=LASTMOD_2411, active=BR_URL, priority=0.9)


def build_planner():
    tool = f"""<div class="planner" data-planner>
  <div class="row"><label class="range">Wie viele Urlaubstage willst du einsetzen?<output data-budget-out>10</output><input type="range" min="1" max="30" value="10" data-budget aria-label="Urlaubstage"></label></div>
  <p class="plan-sum" data-plan-sum>Wähle Bundesland und Jahr – der Planer zeigt sofort die effizientesten Termine.</p>
  <div class="band" style="border:0;padding:0;margin:10px 0 16px"><div class="yr" data-plan-band></div>
  <div class="legend"><span><i style="background:var(--red)"></i>Feiertag</span><span><i style="background:var(--sea)"></i>vorgeschlagener Urlaubstag</span><span><i style="background:var(--card);box-shadow:inset 0 0 0 2px var(--ink)"></i>weiterer Fenster-/Brückentag</span></div></div>
  <ol class="bridges" data-plan-list></ol>
  <p class="fr-knoepfe no-print"><button class="btn ghost" type="button" data-share="link">Link kopieren</button><button class="btn ghost" type="button" data-share="text">Ergebnis kopieren</button></p>
  <p class="small muted" data-share-msg role="status"></p>
</div>"""
    body = URLAUBSPLANER
    crumbs = [("/", "Start"), ("/urlaubsplaner.html", "Urlaubsplaner")]
    write("urlaubsplaner.html", "tool.html", title=f"Urlaubsplaner {CUR}: aus wenig Urlaub viele freie Tage machen | Kalenderkompass 24",
          description=f"Urlaubsplaner {CUR} für Österreich und Deutschland: Gib deine Urlaubstage ein und finde die Termine mit den meisten freien Tagen in deinem Bundesland.",
          h1="Urlaubsplaner", lead="Gib ein, wie viele Urlaubstage du einsetzen willst. Der Planer legt sie dorthin, wo sie mit Feiertagen und Wochenenden die meisten freien Tage ergeben.",
          tool=tool, body=body, crumbs=crumbs, show_picker=True, show_year=True, year_attr=CUR, lastmod=LASTMOD_1811,
          related=[a for a in ARTICLES if a["slug"] in ("ferien-planen", "urlaubsanspruch-oesterreich-deutschland", "persoenlicher-feiertag-oesterreich")],
          jsonld=[crumbs_ld(crumbs), {"@context": "https://schema.org", "@type": "WebApplication", "name": "Urlaubsplaner", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}, "url": SITE + "/urlaubsplaner.html"}],
          active="/urlaubsplaner.html", priority=0.9,
          skip_ads=("half", "sky"))   # Seitenleisten-Anzeigen lägen direkt neben Planer und Ergebnisliste


def build_mein_kalender():
    tool = '<div class="mk" data-mk></div>'
    body = f"""<h2>So funktioniert Mein Kalender</h2>
<p>Tipp auf einen Tag, wähle eine Kategorie und schreib einen kurzen Text dazu – fertig. Für Urlaube oder Schulwochen gibst du zusätzlich ein Enddatum an. Die gesetzlichen Feiertage deines Bundeslandes stehen schon drin und bleiben immer <strong>rot</strong>; Fenstertage (in Deutschland: Brückentage) sind schwarz umrandet. Deine eigenen Einträge erscheinen in den Farben deiner Kategorien – auch im Jahresband auf der Startseite.</p>
<h2>Deine Farben – passend zu deinem bisherigen Kalender</h2>
<p>Wenn du schon einen Kalender am Handy oder am Computer verwendest, musst du dich nicht umgewöhnen. Unter „Farben und Kategorien“ benennst du die Kategorien so wie dort und übernimmst die Farben: aus den Paletten von Google Kalender und Apple Kalender oder mit dem Farbwähler als beliebige eigene Farbe. Bis zu acht Kategorien sind möglich.</p>
<h2>Aufs Handy, als PDF oder auf Papier</h2>
<ul>
<li><strong>Aufs Handy:</strong> „Als Kalenderdatei (.ics)“ lädt alle Einträge – auf Wunsch mit den Feiertagen – als Datei herunter. Auf dem iPhone öffnest du sie und tippst auf „Alle hinzufügen“; bei Google Kalender importierst du sie am Computer unter Einstellungen → Importieren. Die Kategorie wird als Kategorie mitgegeben, die Farbe legt die Kalender-App selbst fest.</li>
<li><strong>Als PDF oder auf Papier:</strong> „Monat drucken“ öffnet den Druckdialog deines Browsers; dort wählst du einen Drucker oder „Als PDF sichern“. Die Farben werden mitgedruckt.</li>
<li><strong>Sicherung:</strong> „Sicherung speichern“ legt eine kleine Datei mit allen Einträgen und Farben ab. Mit „Sicherung laden“ holst du sie auf einem anderen Gerät oder nach dem Löschen der Browserdaten zurück.</li>
</ul>
<h2>Datenschutz: Deine Einträge bleiben bei dir</h2>
<p>Mein Kalender braucht kein Konto. Alle Einträge werden nur im Speicher deines Browsers auf diesem Gerät abgelegt (localStorage) und nie an unseren oder einen anderen Server übertragen. Löschst du die Browserdaten, sind auch die Einträge weg – deshalb gibt es die Sicherung. Ein anderes Gerät sieht deine Einträge erst, wenn du dort die Sicherung lädst.</p>"""
    crumbs = [("/", "Start"), ("/mein-kalender.html", "Mein Kalender")]
    write("mein-kalender.html", "tool.html", title=f"Mein Kalender {CUR}: eigene Termine in deinen Farben | Kalenderkompass 24",
          description="Eigener Kalender mit Feiertagen deines Bundeslandes: Termine, Urlaub und Schule in selbst gewählten Farben eintragen, als .ics aufs Handy, drucken oder als PDF – ohne Anmeldung.",
          h1="Mein Kalender", lead="Feiertage deines Bundeslandes plus deine eigenen Termine – in deinen Farben, ohne Anmeldung. Die Einträge bleiben in deinem Browser.",
          tool=tool, body=body, crumbs=crumbs, show_picker=True, show_year=False, mk=True,
          jsonld=[crumbs_ld(crumbs), {"@context": "https://schema.org", "@type": "WebApplication", "name": "Mein Kalender", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}, "url": SITE + "/mein-kalender.html"}],
          active="/mein-kalender.html", priority=0.9, checked=CHECKED_0511,
          skip_ads=("half", "sky"))   # Seitenleisten-Anzeigen lägen direkt neben dem Kalender


def build_shop():
    # Ohne funktionierenden Kauf wird die Seite gar nicht gebaut (404) – „In Vorbereitung“-Seiten wertet AdSense
    # als Inhalt ohne Mehrwert. Wieder an über SHOP_FREIGEGEBEN in content/shop.py.
    if not SHOP_LIVE:
        return
    cards = []
    for pr in PRODUCTS:
        buy = (f'<a class="btn" href="{pr["checkout"]}" rel="noopener" data-shop-buy="{pr["slug"]}">Kaufen · {pr["price"]}</a>' if pr["checkout"] and pr["price"]
               else '<span class="small muted">In Vorbereitung</span>')
        cards.append(f'<li class="shop-item"><h3>{pr["title"]}</h3><p>{pr["text"]}</p><p class="small muted">{pr["format"]}</p>{buy}</li>')
    tool = '<ul class="shop">' + "".join(cards) + "</ul>"
    body = """<h2>Kostenlos oder gekauft?</h2>
<p>Alle Werkzeuge auf Kalenderkompass 24 bleiben kostenlos: Feiertage, Fenstertage, Urlaubsplaner und <a href="/mein-kalender.html">Mein Kalender</a> mit Druck, PDF und Kalenderdatei. Die Druckvorlagen im Shop sind zusätzlich gestaltete Wandkalender und Planer in Druckqualität für alle, die etwas Fertiges an die Wand hängen wollen.</p>
<h2>Bezahlung und Rechnung</h2>
<p>Die Bezahlung läuft über die gesicherte Bezahlseite unseres Zahlungsanbieters. Er stellt die Rechnung mit Umsatzsteuer aus und liefert den Download-Link per E-Mail. Auf dieser Website selbst werden keine Zahlungsdaten eingegeben oder gespeichert.</p>"""
    crumbs = [("/", "Start"), ("/shop.html", "Shop")]
    write("shop.html", "tool.html", title="Shop: Wandkalender und Planer zum Ausdrucken | Kalenderkompass 24",
          description="Druckvorlagen von Kalenderkompass 24: Wandkalender, Familienplaner und Urlaubsplan fürs Team als PDF.",
          h1="Shop", lead="Wandkalender und Planer im Kalenderblatt-Stil als druckfertige PDF-Vorlagen.",
          tool=tool, body=body, crumbs=crumbs, show_picker=False, active="/shop.html",
          robots=None if SHOP_LIVE else "noindex,nofollow", ads=SHOP_LIVE)


def build_familie():
    tool = """<section class="box" aria-labelledby="blanko-titel">
<h2 id="blanko-titel">Familienkalender 2027 mit 6 Spalten zum Ausdrucken</h2>
<p>Das Musterblatt für Januar passt auf eine A4-Seite. Tragt oben die Namen und darunter für jeden Tag die Termine ein.
Bei vier Personen bleiben zum Beispiel zwei Spalten für Fahrdienste und gemeinsame Termine.
Samstage und Sonntage sind grau hinterlegt.</p>
<p><a class="btn" href="/assets/familienkalender-januar-2027-6-spalten.pdf" download>Januar 2027 herunterladen (PDF, 1 Seite)</a></p>
</section>
<h2>Eigenen Familienplaner gestalten</h2>
<p>Wenn Feiertage, Schulferien oder Geburtstage schon beim Drucken eingetragen sein sollen, wähle unten dein Bundesland und die Personen aus.</p>
<div class="familie" data-familie>
<form class="fform" data-fform onsubmit="return false">
  <div class="fgrid">
    <label>Bundesland<select name="region"><option>wird geladen …</option></select></label>
    <label>Jahr<select name="year"><option value="2026">2026</option><option value="2027">2027</option><option value="2028">2028</option></select></label>
    <label>Monate<select name="month"><option value="all">alle 12 Monate</option>""" + "".join(f'<option value="{i}">{n}</option>' for i, n in enumerate(M_AT)) + """</select></label>
    <label>Überschrift<input type="text" name="title" maxlength="30" placeholder="z. B. Familie Huber"></label>
  </div>
  <fieldset class="flay"><legend>Darstellung</legend>
    <label><input type="radio" name="layout" value="spalten"> Spalte pro Person (A4 hoch)</label>
    <label><input type="radio" name="layout" value="raster"> Monatsraster (A4 quer)</label>
    <label><input type="checkbox" name="ferien"> Schulferien einzeichnen</label>
  </fieldset>
  <h3>Familie &amp; Geburtstage</h3>
  <p class="small muted">Bis zu sechs Personen bekommen eine eigene Spalte. Weitere Personen – etwa Großeltern – erscheinen mit ihrem Geburtstag bei den Terminen. Fotos bleiben auf deinem Gerät.</p>
  <ul class="people" data-people></ul>
  <p><button type="button" class="btn ghost" data-add>+ Person hinzufügen</button></p>
</form>
<div class="fpreview"><div data-fstage class="fstage"></div><p class="small muted" data-finfo></p>
  <p class="factions"><button type="button" class="btn" data-fpdf>PDF herunterladen</button> <button type="button" class="linkbtn" data-freset>Alles zurücksetzen</button></p>
  <p class="small muted" data-fnote></p><p class="small" data-fmsg role="status"></p></div>
</div>
<script src="/assets/familie.js?v=""" + V + """" defer></script>"""
    product = next(p for p in PRODUCTS if p["slug"] == "familienplaner-2027")
    stripe_offer = env.get_template("shop-family.html").render()
    if stripe_offer:
        tool = tool.replace("</section>", stripe_offer + "</section>", 1)
    elif SHOP_LIVE and product["checkout"] and product["price"]:
        from markupsafe import escape
        buy_link = (f'<p><a class="btn" href="{escape(product["checkout"])}" data-shop-buy="{product["slug"]}">'
                    f'Familienplaner 2027 kaufen · {escape(product["price"])}</a></p>')
        tool = tool.replace("</section>", '<h3>Regionaler Familienplaner für das ganze Jahr</h3>'
                            '<p>Zwölf Monatsblätter in A4 und A3 mit fünf Namensspalten, Feiertagen und regionalen Schulferien.</p>'
                            + buy_link + "</section>", 1)
    import ferien as F
    body = """<h2>So entsteht dein Familienplaner</h2>
<ol><li><strong>Bundesland wählen:</strong> Die gesetzlichen Feiertage und die amtlichen Schulferien deines Bundeslandes werden automatisch eingetragen.</li>
<li><strong>Familie eintragen:</strong> Name, Geburtstag und – wenn du willst – ein Foto. Jede Person bekommt eine eigene Spalte mit Foto im Kopf.</li>
<li><strong>Prüfen und drucken:</strong> Die Vorschau zeigt jede Seite genau so, wie sie gedruckt wird. Ein Klick erzeugt ein PDF mit allen zwölf Monaten.</li></ol>
<h2>Warum ein Familienplaner auf Papier?</h2>
<p>Ein gedruckter Planer an der Kühlschranktür ist für alle sichtbar – auch für Kinder ohne Handy und für Großeltern, die zu Besuch sind. Wer wann Training hat, wer abgeholt werden muss und wann der nächste Geburtstag ansteht, sieht man auf einen Blick. Die Spalte pro Person verhindert, dass Termine untergehen.</p>
<h2>Geburtstage mit Foto</h2>
<p>Am Geburtstag erscheint das Foto der Person direkt im Kalender – bei eigener Spalte in dieser Spalte, sonst bei den Terminen. Gibst du das Geburtsjahr ein, steht bei Personen ohne eigene Spalte auch das Alter dabei („Oma Geburtstag (75)“). Ideal für Großeltern, Paten und Freunde der Kinder.</p>
<h2>Deine Fotos bleiben bei dir</h2>
<p>Fotos werden direkt in deinem Browser quadratisch zugeschnitten und verkleinert. Sie werden nicht hochgeladen und nicht an uns übertragen; gespeichert werden sie nur im lokalen Speicher deines Browsers, damit du später weitermachen kannst. „Alles zurücksetzen“ löscht sie wieder.</p>
<h2>Tipps zum Drucken</h2>
<p>Drucke im Format A4 mit 100 % Skalierung („Tatsächliche Größe“). Auf etwas stärkerem Papier (100–120 g/m²) halten Kugelschreiber und Fineliner gut und nichts schlägt durch. Gelocht passt der Planer in jeden Ordner; mit einer Klemmleiste wird er zum Wandkalender.</p>
<h2>Was im Planer steht – und woher es kommt</h2>
<ul>
<li><strong>Gesetzliche Feiertage</strong> deines Bundeslandes, rot markiert. Sie kommen aus derselben Datenquelle wie unsere Feiertagstabellen und werden aus den Feiertagsgesetzen berechnet; bewegliche Feiertage leiten sich vom Osterdatum ab.</li>
<li><strong>Landespatrone und schulfreie Tage</strong> erscheinen als Hinweis; das Datum selbst wird aber nicht wie bei gesetzlichen Feiertagen rot hervorgehoben – in Österreich etwa der Leopolditag in Wien und Niederösterreich, in Bayern der Buß- und Bettag. Für Beschäftigte sind das Arbeitstage, für Schulkinder in der Regel nicht.</li>
<li><strong>Schulferien</strong> werden auf Wunsch farbig hinterlegt. Wir verwenden nur amtlich veröffentlichte Termine: für Österreich den Ferienkalender auf oesterreich.gv.at, für Deutschland den Ferienkalender der Kultusministerkonferenz. Enthalten ist derzeit das Schuljahr {F_SY}, also bis zum Ende der Sommerferien {CUR}. Spätere Ferien ergänzen wir, sobald sie veröffentlicht sind; geschätzte Termine gibt es bei uns nicht.</li>
<li><strong>Geburtstage</strong> aus deinen Eingaben, mit Foto oder mit den Initialen in einem farbigen Kreis.</li>
</ul>
<p>Schulautonome Tage legt jede Schule selbst fest. Sie stehen in keinem amtlichen Kalender und fehlen deshalb auch im Planer – am besten gleich nach Schulbeginn in die Notizspalte eintragen.</p>
<h2>Zwei Darstellungen</h2>
<p><strong>Spalte pro Person (A4 hoch):</strong> Jeder Monat bekommt eine Seite mit einer Zeile pro Tag. Bis zu sechs Personen haben eine eigene Spalte mit Foto und Namen im Kopf, rechts bleibt Platz für Termine und Notizen. Diese Ansicht eignet sich für Familien mit Kindern, die eigene Termine haben – Training, Musikschule, Elternabend.</p>
<p><strong>Monatsraster (A4 quer):</strong> Klassisches Kalenderblatt mit sieben Spalten von Montag bis Sonntag. Feiertage, Ferienbeginn und Geburtstage stehen direkt im Tagesfeld. Das Raster ist übersichtlicher, wenn vor allem die ganze Familie gemeinsame Termine einträgt.</p>
<h2>Beispiel: eine Familie in Wien</h2>
<p>Zwei Erwachsene, zwei Schulkinder, dazu die Großeltern mit Geburtstag. Die vier Familienmitglieder bekommen je eine Spalte, die Großeltern erscheinen nur an ihrem Geburtstag bei den Terminen – mit Alter, wenn das Geburtsjahr eingetragen ist. Mit eingeschalteten Schulferien sieht man im Februar sofort die Semesterferien, im November den Leopolditag als schulfreien Tag, an dem die Eltern arbeiten. Wer in einem anderen Bundesland arbeitet als die Kinder zur Schule gehen, wählt das Bundesland der Schule: Die Ferien sind für die Planung meist wichtiger als die wenigen Feiertage, die sich unterscheiden.</p>
<h2>Häufige Fragen</h2>
<p><strong>Kann ich später weitermachen?</strong> Ja. Deine Eingaben bleiben im lokalen Speicher dieses Browsers, bis du „Alles zurücksetzen“ wählst oder die Browserdaten löschst. Auf einem anderen Gerät beginnst du neu.</p>
<p><strong>Muss ich immer das ganze Jahr drucken?</strong> Nein. Unter „Monate“ wählst du einen einzelnen Monat, etwa wenn du den Planer monatlich neu ausdrucken willst. Zur Auswahl stehen die Jahre 2026 bis 2028.</p>
<p><strong>Kann ich Personen ohne eigene Spalte anlegen?</strong> Ja. Ab der siebten Person – oder wenn du die Spalte abwählst – erscheint die Person nur mit ihrem Geburtstag bei den Terminen.</p>
<h2>Grenzen</h2>
<ul>
<li>Pro Planer gibt es ein Bundesland. Für Familien mit Schulkindern in zwei Ländern lässt sich ein zweiter Planer erstellen.</li>
<li>Namen werden im Druck gekürzt, wenn sie sehr lang sind; die Überschrift hat höchstens 30 Zeichen.</li>
<li>Feiertage einzelner Gemeinden, betriebliche Schließtage und Regelungen aus Kollektiv- oder Tarifverträgen sind nicht enthalten.</li>
<li>Das PDF entsteht in deinem Browser. Auf älteren Geräten kann das bei zwölf Monaten mit vielen Fotos etwas dauern.</li>
</ul>
<p class="small muted">Feiertage nach den Feiertagsgesetzen, Schulferien nach oesterreich.gv.at und der Kultusministerkonferenz. Wie wir rechnen, steht unter <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>. Alle Angaben ohne Gewähr.</p>""".replace("{F_SY}", F.SCHOOLYEAR).replace("{CUR}", str(CUR))
    crumbs = [("/", "Start"), ("/familienplaner.html", "Familienplaner")]
    write("familienplaner.html", "tool.html", title="Familienkalender 2027 zum Ausdrucken – Januar mit 6 Spalten | Kalenderkompass 24",
          description="Januar 2027 mit sechs leeren Spalten als druckfertiges A4-Musterblatt laden. Alternativ einen Planer mit Ferien, Feiertagen und Namen gestalten.",
          h1="Familienplaner 2027", lead="Lade die fertige Druckvorlage herunter oder gestalte einen Kalender für deine Familie.",
          tool=tool, body=body, crumbs=crumbs, show_picker=False, related=[a for a in ARTICLES if a["slug"] in ("ferien-planen",)],
          jsonld=[crumbs_ld(crumbs), {"@context": "https://schema.org", "@type": "WebApplication", "name": "Familienplaner", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"}, "url": SITE + "/familienplaner.html"}],
          active="/familienplaner.html", priority=0.9, lastmod="2026-11-22",
          skip_ads=("half", "sky"))   # Seitenleisten-Anzeigen lägen direkt neben dem Formular


def build_workdays():
    a, b = date(CUR, 1, 1), date(CUR, 12, 31)
    tool = f"""<div class="planner" data-workdays>
  <div class="row"><label class="range" style="flex:0 1 200px">Von<input type="date" name="from" min="2025-01-01" max="2030-12-31" value="{a.isoformat()}"></label>
  <label class="range" style="flex:0 1 200px">Bis<input type="date" name="to" min="2025-01-01" max="2030-12-31" value="{b.isoformat()}"></label></div>
  <div data-workdays-out style="margin-top:12px" aria-live="polite"><p class="plan-sum">Wähle zwei Daten.</p></div>
  <p class="fr-knoepfe no-print"><button class="btn ghost" type="button" data-share="link">Link kopieren</button><button class="btn ghost" type="button" data-share="text">Ergebnis kopieren</button></p>
  <p class="small muted" data-share-msg role="status"></p>
</div>"""
    at = sum(1 for i in range((b - a).days + 1) if (d := a + timedelta(i)).weekday() < 5 and d not in H.off_days("at", "wien", CUR))
    def wd_month(country, region, y, m):
        off = H.off_days(country, region, y); d = date(y, m, 1); n = 0
        while d.month == m:
            n += d.weekday() < 5 and d not in off; d += timedelta(1)
        return n
    de_tot = {name: sum(wd_month("de", slug, CUR, m) for m in range(1, 13)) for slug, (name, code) in H.DE_REGIONS.items()}
    lo, hi = min(de_tot.values()), max(de_tot.values())
    lo_n = ", ".join(k for k, v in de_tot.items() if v == lo); hi_n = ", ".join(k for k, v in de_tot.items() if v == hi)
    rows = "".join(f"<tr><td>{M_AT[m-1]}</td><td>{wd_month('at', 'wien', CUR, m)}</td><td>{wd_month('de', 'bayern', CUR, m)}</td><td>{wd_month('de', 'berlin', CUR, m)}</td></tr>" for m in range(1, 13))
    def wd_range(country, region, a0, b0):
        off = H.off_days(country, region, a0.year) | H.off_days(country, region, b0.year)
        return sum(H.is_workday(a0 + timedelta(i), off) for i in range((b0 - a0).days + 1))
    ex_q1 = wd_range("at", "wien", date(CUR, 1, 1), date(CUR, 3, 31))
    ex_by, ex_be = wd_range("de", "bayern", date(CUR, 5, 1), date(CUR, 6, 30)), wd_range("de", "berlin", date(CUR, 5, 1), date(CUR, 6, 30))
    ex_mar_at, ex_mar_be = wd_month("at", "wien", CUR, 3), wd_month("de", "berlin", CUR, 3)
    ex_xmas = wd_range("at", "wien", date(CUR, 12, 20), date(CUR + 1, 1, 7))
    assert date(CUR, 12, 25).weekday() >= 5 and date(CUR, 12, 26).weekday() >= 5
    # Kernaussagen der Beispiele (Text ist für 2027 formuliert)
    assert H.easter(CUR) + timedelta(1) <= date(CUR, 3, 31) and ex_by == ex_be - 1 and ex_mar_at > ex_mar_be, (ex_by, ex_be, ex_mar_at, ex_mar_be)
    body = f"""<p class="note">Der Rechner unterstützt 2025 bis 2030. Bei mehrjährigen Zeiträumen berücksichtigt er die Feiertage jedes eingeschlossenen Jahres. Ohne vollständige Daten wird kein Ergebnis ausgegeben.</p><h2>Arbeitstage {CUR} im Überblick</h2>
<p>In Wien hat {CUR} {at} Arbeitstage von Montag bis Freitag. In Deutschland hängt die Zahl vom Bundesland ab: Am wenigsten Arbeitstage hat {CUR} {lo_n} mit {lo}, am meisten {hi_n} mit {hi}. Der Grund sind unterschiedlich viele Feiertage – zwischen 10 und 13 – und die Frage, ob sie auf ein Wochenende fallen.</p>
<h2>Arbeitstage {CUR} pro Monat</h2>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Monat</th><th scope="col">Wien</th><th scope="col">Bayern</th><th scope="col">Berlin</th></tr></thead><tbody>{rows}
<tr><td><strong>Jahr</strong></td><td><strong>{at}</strong></td><td><strong>{de_tot['Bayern']}</strong></td><td><strong>{de_tot['Berlin']}</strong></td></tr></tbody></table></div>
<p class="small muted">Montag bis Freitag ohne gesetzliche Feiertage. Für Bayern mit Mariä Himmelfahrt (gilt nur in Gemeinden mit überwiegend katholischer Bevölkerung{'; fällt ' + str(CUR) + ' auf ' + WDL[date(CUR, 8, 15).weekday()] if date(CUR, 8, 15).weekday() >= 5 else ''}), ohne das Augsburger Friedensfest.</p>
<h2>Arbeitstage, Werktage, Kalendertage</h2>
<ul><li><strong>Kalendertage</strong> sind alle Tage, auch Wochenenden und Feiertage.</li>
<li><strong>Werktage</strong> sind im rechtlichen Sinn meist Montag bis Samstag ohne Feiertage. Der Urlaubsanspruch in Österreich wird teils in Werktagen angegeben (30 Werktage = 5 Wochen).</li>
<li><strong>Arbeitstage</strong> sind die Tage, an denen tatsächlich gearbeitet wird – bei einer Fünftagewoche Montag bis Freitag ohne Feiertage. Diese zählt der Rechner.</li></ul>
<h2>Wofür man Arbeitstage braucht</h2>
<p><strong>Projektplanung:</strong> Wie viele Arbeitstage bleiben bis zur Deadline? <strong>Tagessätze:</strong> Wer ein Monatsgehalt durch die Arbeitstage teilt, erhält den Wert eines Arbeitstags – praktisch etwa bei unbezahltem Urlaub oder anteiliger Bezahlung. <strong>Fristen:</strong> Manche Fristen laufen in Arbeitstagen, die meisten gesetzlichen Fristen aber in Kalendertagen – hier lohnt sich ein genauer Blick.</p>
<p>Der Rechner zählt Anfangs- und Enddatum mit. Er berücksichtigt Samstage und Sonntage sowie die gesetzlichen Feiertage des gewählten Bundeslandes – nicht aber Urlaub, Krankenstand, betriebliche Schließtage oder Feiertage einzelner Gemeinden.</p>
<h2>So rechnet der Rechner</h2>
<p>Der Rechner geht jeden Tag zwischen Anfangs- und Enddatum einzeln durch – beide Tage eingeschlossen. Ein Tag zählt als Arbeitstag, wenn er ein Montag bis Freitag ist und kein gesetzlicher Feiertag des gewählten Bundeslandes. Die Feiertage stammen aus derselben Datei wie unsere Feiertagstabellen: feste Termine aus den Feiertagsgesetzen, bewegliche aus dem Osterdatum. Landespatrone in Österreich und schulfreie Tage wie der Buß- und Bettag in Bayern sind keine gesetzlichen Feiertage und zählen deshalb als Arbeitstage. Fällt ein Feiertag auf ein Wochenende, ändert er nichts, weil Samstag und Sonntag ohnehin nicht gezählt werden.</p>
<p>Gerechnet wird vollständig in deinem Browser; das gewählte Bundesland merkt sich die Seite lokal, sonst wird nichts gespeichert oder übertragen. „Link kopieren“ erzeugt eine Adresse, die Land, Bundesland und beide Daten enthält – praktisch, um eine Rechnung weiterzugeben.</p>
<h2>Drei Beispiele für {CUR}</h2>
<p><strong>Ein Quartal in Wien:</strong> Vom 1. Jänner bis 31. März {CUR} zählt der Rechner {ex_q1} Arbeitstage. Abgezogen sind Neujahr ({WDL[date(CUR, 1, 1).weekday()]}) und Heilige Drei Könige ({WDL[date(CUR, 1, 6).weekday()]}); der Ostermontag fällt mit dem {fmt(H.easter(CUR) + timedelta(1), 'at', wd=False, year=False)} gerade noch ins erste Quartal.</p>
<p><strong>Gleicher Zeitraum, anderes Land:</strong> Vom 1. Mai bis 30. Juni {CUR} hat Bayern {ex_by} Arbeitstage, Berlin {ex_be}. Der Unterschied ist Fronleichnam am {fmt(H.easter(CUR) + timedelta(60), 'de', year=False)}, der in Bayern gilt, in Berlin nicht. Wer Projekte über Landesgrenzen plant, sollte deshalb immer das Land des Arbeitsorts wählen.</p>
<p><strong>Tageswert berechnen:</strong> Teilt man ein Monatsentgelt durch die Arbeitstage des Monats, erhält man einen rechnerischen Wert pro Arbeitstag. Der März {CUR} hat in Wien {ex_mar_at}, in Berlin {ex_mar_be} Arbeitstage, weil in Berlin zusätzlich der Frauentag und der Karfreitag frei sind – bei gleichem Gehalt ergibt sich in Berlin also ein höherer rechnerischer Tageswert. Viele Verträge, Kollektiv- und Tarifverträge verwenden für Abzüge oder anteilige Zahlungen allerdings feste Teiler statt der tatsächlichen Arbeitstage; maßgeblich ist immer die Regel im eigenen Vertrag.</p>
<p><strong>Über den Jahreswechsel:</strong> Vom 20. Dezember {CUR} bis 7. Jänner {CUR + 1} hat Wien {ex_xmas} Arbeitstage. Der Rechner nimmt dafür die Feiertage beider Jahre: Mariä Empfängnis liegt davor, Christtag und Stefanitag {CUR} fallen aufs Wochenende, Neujahr {CUR + 1} ist ein {WDL[date(CUR + 1, 1, 1).weekday()]} und Heilige Drei Könige {CUR + 1} ein {WDL[date(CUR + 1, 1, 6).weekday()]}.</p>
<p><strong>Anfang und Ende zählen mit:</strong> Von Montag bis Freitag derselben Woche sind es fünf Arbeitstage, nicht vier. Wer „bis“ ausschließlich meint, etwa bei einer Abgabe am Morgen des Enddatums, wählt den Vortag als Ende.</p>
<h2>Grenzen des Rechners</h2>
<ul>
<li><strong>Fünftagewoche:</strong> Gezählt wird Montag bis Freitag. Wer an Samstagen arbeitet, in Schichten oder in Teilzeit an bestimmten Tagen, muss das Ergebnis anpassen – bei Teilzeit etwa nur die eigenen Arbeitstage zählen.</li>
<li><strong>Keine Halbtage:</strong> Der 24. und der 31. Dezember sind keine gesetzlichen Feiertage und zählen voll, auch wenn viele Betriebe dort früher schließen.</li>
<li><strong>Keine Gemeindefeiertage:</strong> Feiertage, die nur in einzelnen Orten gelten – das Augsburger Friedensfest oder Fronleichnam in Teilen Sachsens und Thüringens –, sind nicht enthalten. Mariä Himmelfahrt in Bayern ist enthalten, obwohl er nur in Gemeinden mit überwiegend katholischer Bevölkerung gilt.</li>
<li><strong>Keine persönlichen Abwesenheiten:</strong> Urlaub, Krankenstand, Zeitausgleich und betriebliche Schließtage kennt der Rechner nicht.</li>
<li><strong>Fristen:</strong> Gesetzliche Fristen laufen meist in Kalendertagen, Wochen oder Monaten und haben eigene Regeln für Wochenenden und Feiertage. Dafür gibt es den <a href="/fristenrechner.html">Fristenrechner</a>: Er zählt nach der jeweiligen Vorschrift und zeigt, warum sich ein Fristende verschiebt.</li>
</ul>
<p>Mehr zu Kalender-, Werk- und Arbeitstagen und zur Berechnung von Fristen im Beitrag <a href="/tage-richtig-zaehlen.html">Tage richtig zählen</a>.</p>"""
    crumbs = [("/", "Start"), ("/arbeitstage-rechner.html", "Arbeitstage-Rechner")]
    write("arbeitstage-rechner.html", "tool.html", title="Arbeitstage-Rechner: Arbeitstage zwischen zwei Daten zählen | Kalenderkompass 24",
          description="Arbeitstage zwischen zwei Daten berechnen – mit den Feiertagen deines Bundeslandes in Österreich oder Deutschland.",
          h1="Arbeitstage-Rechner", lead="Wie viele Arbeitstage liegen zwischen zwei Daten? Der Rechner zieht Wochenenden und die Feiertage deines Bundeslandes ab.",
          tool=tool, body=body, crumbs=crumbs, show_picker=True, show_year=False, lastmod=LASTMOD_1811,
          related=[a for a in ARTICLES if a["slug"] in ("tage-richtig-zaehlen", "urlaubsanspruch-oesterreich-deutschland")],
          jsonld=[crumbs_ld(crumbs)], active="/", priority=0.8)


def fristen_svg():
    """Eigene Grafik: die Tage rund um das Fristende des ersten Beispiels (aus holidays.py gerechnet)."""
    b = FRISTEN["beispiele"][0]
    roh, ende = date.fromisoformat(b["roh"]), date.fromisoformat(b["ende"])
    off = {h["date"]: h["name"] for h in H.region_holidays(b["land"], b["region"], roh.year) if h["kind"] == "legal"}
    kf = H.easter(roh.year) - timedelta(days=2)
    days = [roh + timedelta(i) for i in range(-1, (ende - roh).days + 2)]
    w, gap = 96, 8
    out = [f'<svg class="fr-grafik" viewBox="0 0 {len(days) * (w + gap) - gap} 150" role="img" aria-labelledby="fr-g-t fr-g-d" xmlns="http://www.w3.org/2000/svg">',
           '<title id="fr-g-t">Verschiebung des Fristendes über Karfreitag und Ostern 2027</title>',
           f'<desc id="fr-g-d">Rechnerisches Ende am {fmt(roh, "at")}; Karfreitag, Samstag, Sonntag und Ostermontag verschieben; letzter Tag der Frist ist {fmt(ende, "at")}.</desc>']
    for i, d in enumerate(days):
        x = i * (w + gap)
        why = "Karfreitag" if d == kf else "Samstag" if d.weekday() == 5 else "Sonntag" if d.weekday() == 6 else off.get(d, "")
        assert (roh <= d < ende) == bool(why) or d == ende and not why, (d, why)
        cls = "z" if d == ende else "f" if why else "n"
        out.append(f'<rect class="{cls}" x="{x + 1}" y="26" width="{w - 2}" height="92" rx="6"/>')
        out.append(f'<text class="k" x="{x + w / 2}" y="52" text-anchor="middle">{WDS[d.weekday()]}</text>')
        out.append(f'<text class="g" x="{x + w / 2}" y="82" text-anchor="middle">{d.day}.{d.month}.</text>')
        if why or d == ende:
            out.append(f'<text class="k" x="{x + w / 2}" y="106" text-anchor="middle">{"letzter Tag" if d == ende else why}</text>')
        if d == roh: out.append(f'<text class="k" x="{x + w / 2}" y="16" text-anchor="middle">rechnerisches Ende</text>')
        if d == ende: out.append(f'<text class="k s" x="{x + w / 2}" y="16" text-anchor="middle">Fristende</text>')
        if roh <= d < ende:
            out.append(f'<path class="p" d="M{x + w / 2 - 14} 136 h{w + gap + 20} m-7 -5 l7 5 l-7 5"/>')
    return "".join(out) + "</svg>"


def build_fristen():
    R, B, abruf = FRISTEN["regeln"], FRISTEN["beispiele"], date.fromisoformat(FRISTEN["abruf"])
    ids = {r["id"] for r in R}
    for i, b in enumerate(B):
        assert b["regel"] in ids and b["einheit"] in ("tage", "wochen", "monate", "jahre"), b["titel"]
        check_weekdays(b["text"], date.fromisoformat(b["start"]).year, f"Fristen-Beispiel {i + 1}")
        for k in ("roh", "ende"):   # rechnerisches und tatsächliches Ende müssen im Text stehen
            d = date.fromisoformat(b[k])
            assert f"{d.day}. {M_DE[d.month - 1]}" in b["text"], (b["titel"], k)
    b0 = B[0]
    opt = "".join(f'<option value="{r["id"]}"{" selected" if r["id"] == b0["regel"] else ""}>{r["kurz"]} – {r["name"]}</option>' for r in R if r["land"] == "at")
    tool = f"""<form class="planner" data-fristen novalidate>
  <div class="row">
    <label class="fr-feld">Land<select name="land"><option value="at">Österreich</option><option value="de">Deutschland</option></select></label>
    <label class="fr-feld">Bundesland<select name="region"><option value="">ganz Österreich</option></select></label>
    <label class="fr-feld fr-breit">Welche Vorschrift gilt?<select name="regel">{opt}</select></label>
  </div>
  <div class="row">
    <label class="fr-feld">Fristbeginn: Tag des Ereignisses<input type="date" name="start" value="{b0['start']}" min="2026-01-01" max="2030-12-20" required></label>
    <label class="fr-feld fr-schmal">Länge<input type="number" name="n" value="{b0['n']}" min="1" max="999" step="1" inputmode="numeric" required></label>
    <label class="fr-feld">Einheit<select name="einheit"><option value="tage">Tage</option><option value="wochen" selected>Wochen</option><option value="monate">Monate</option><option value="jahre">Jahre</option></select></label>
    <label class="fr-feld">Der erste Tag<select name="modus"><option value="ereignis">zählt nicht mit (Zustellung, Zugang)</option><option value="tagesbeginn">zählt mit (Beginn um 0 Uhr, § 187 Abs. 2 BGB)</option></select></label>
  </div>
  <div data-fr-aus aria-live="polite"><p class="plan-sum">Der Rechner braucht JavaScript. Ohne JavaScript: Beispiel 1 unten zeigt die Rechnung für die voreingestellten Werte – letzter Tag ist {fmt(date.fromisoformat(b0['ende']), 'at')}.</p></div>
  <p class="fr-knoepfe no-print"><button class="btn" type="button" data-fr="link">Link kopieren</button><button class="btn ghost" type="button" data-fr="text">Ergebnis kopieren</button><button class="btn ghost" type="button" data-fr="ics">Fristende in den Kalender (.ics)</button><button class="btn ghost" type="button" data-fr="druck">Drucken</button></p>
  <p class="small muted" data-fr-meldung role="status"></p>
</form>"""
    ja = lambda v: '<td class="yes">ja</td>' if v else "<td>–</td>"
    rows = "".join(
        f'<tr data-land="{r["land"]}"><td><strong>{r["kurz"]}</strong><br>{", ".join(f"""<a href="{u}" rel="noopener">{n}</a>""" for n, u in r["quellen"])}</td>'
        f'<td>{"Österreich" if r["land"] == "at" else "Deutschland"}</td><td>{r["gilt"]}</td>{ja(r["sa"])}{ja(r["so"])}{ja(r["ft"])}'
        f'{"<td>ist Feiertag</td>" if r["land"] == "de" else ja(r["kf"])}{ja(r["d24"])}<td>{r["hinweis"]}</td></tr>' for r in R)
    bsp = "".join(f'<li><strong>{b["titel"]}.</strong> {b["text"]} <button class="linkbtn" type="button" data-fr-beispiel="{i}">Im Rechner öffnen</button></li>' for i, b in enumerate(B))
    stand = fmt(abruf, "at", wd=False)
    zahlwort = {5: "Fünf", 6: "Sechs", 7: "Sieben", 8: "Acht", 9: "Neun", 10: "Zehn"}[len(B)]
    body = f"""<h2>{zahlwort} Rechenbeispiele zum Anklicken</h2>
<p>Die Zustell- und Ereignistage sind angenommen, die Rechnung ist echt: Jedes Beispiel läuft in unseren Tests durch dieselbe Funktion wie der Rechner, und der Build bricht ab, wenn ein Wochentag im Text nicht zum Kalender passt.</p>
<ol class="fr-beispiele">{bsp}</ol>
<figure class="fr-figur">{fristen_svg()}<figcaption class="small muted">Beispiel 1: Vier Wochen ab Freitag, 26. Februar 2027, enden rechnerisch am Karfreitag. Nach § 33 Abs. 2 AVG zählen Karfreitag, Samstag, Sonntag und Ostermontag nicht als letzter Tag.</figcaption></figure>
<h2>So rechnet der Rechner</h2>
<ol>
<li><strong>Der Tag des Ereignisses zählt nicht mit.</strong> Das steht in § 902 Abs. 1 ABGB, § 32 Abs. 1 AVG und § 187 Abs. 1 BGB fast wortgleich. Die Ausnahme im deutschen Recht: Ist der Beginn eines Tages maßgebend, etwa bei einer Frist „ab 1. März“, zählt dieser Tag mit (§ 187 Abs. 2 BGB).</li>
<li><strong>Tage werden gezählt, Wochen, Monate und Jahre nicht.</strong> Eine Frist nach Wochen, Monaten oder Jahren endet an dem Tag, der nach Benennung oder Zahl dem Ereignistag entspricht – zwei Wochen ab Mittwoch also am übernächsten Mittwoch, ein Monat ab dem 13. am 13. des Folgemonats. Fehlt der Tag im letzten Monat, endet die Frist am Monatsletzten (§ 902 Abs. 2 ABGB, § 188 Abs. 2 und 3 BGB). Ein Monat ist deshalb je nach Lage 28 bis 31 Tage lang.</li>
<li><strong>Erst am Ende wird geprüft, ob der letzte Tag verschiebt.</strong> Samstage, Sonntage und Feiertage innerhalb der Frist zählen normal mit. Nur wenn der letzte Tag auf einen der Tage fällt, die die gewählte Vorschrift nennt, rückt das Ende auf den nächsten Tag, der nicht dazugehört. Welche Tage das sind, zeigt die Tabelle.</li>
</ol>
<p>Die Feiertage kommen aus derselben Datei wie unsere <a href="{FT_URL['at']}">Feiertagstabellen</a>; den Karfreitag berechnet der Rechner aus dem Osterdatum. Alles läuft in deinem Browser. Die Adresse der Seite ändert sich beim Rechnen nicht – nur wenn du „Link kopieren“ wählst, entsteht ein Link, der deine Eingaben enthält.</p>
<h2>Welche Vorschrift verschiebt das Fristende an welchem Tag?</h2>
<p>Aus den Gesetzestexten zusammengestellt, jede Zeile mit Link zur amtlichen Fassung. Abgerufen und vollständig gelesen am {stand}.</p>
<div class="fr-filter no-print"><label class="fr-feld">Land<select data-fr-land><option value="">beide</option><option value="at">Österreich</option><option value="de">Deutschland</option></select></label>
<label class="fr-feld fr-breit">Suche in der Tabelle<input type="search" data-fr-suche placeholder="z. B. Bescheid, Karfreitag, Postlauf"></label><span class="small muted" data-fr-zahl role="status">{len(R)} Vorschriften</span></div>
<div class="scroll"><table class="tbl fr-tabelle" data-fr-tabelle><thead><tr><th scope="col">Vorschrift</th><th scope="col">Land</th><th scope="col">Gilt für</th><th scope="col">Samstag</th><th scope="col">Sonntag</th><th scope="col">Feiertag</th><th scope="col">Karfreitag</th><th scope="col">24. Dez.</th><th scope="col">Besonderheit</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small muted">„ja“ heißt: Fällt der letzte Tag der Frist auf diesen Tag, endet sie erst am nächsten Tag, der nicht dazugehört. In Deutschland ist der Karfreitag in allen Ländern gesetzlicher Feiertag. In Österreich ist er das nicht, verschiebt ein Fristende aber trotzdem – warum, steht im nächsten Abschnitt.</p>
<h2>Was dabei auffällt</h2>
<ul>
<li><strong>Der Karfreitag verschiebt in Österreich überall, aber aus zwei verschiedenen Gründen.</strong> AVG, BAO, ZPO und StPO nennen ihn ausdrücklich. § 903 ABGB nennt ihn nicht – im Zivilrecht steht er in der Liste, die Österreich nach Art. 11 des Europäischen Fristenübereinkommens notifiziert hat (Tage, die im Sinn des Art. 5 gesetzliche Feiertage sind oder wie solche behandelt werden). Ein gesetzlicher Feiertag für Beschäftigte ist er trotzdem nicht. Beispiele 1 und 2 enden deshalb beide am 30. März 2027.</li>
<li><strong>Der echte Unterschied ist der 24. Dezember.</strong> Er steht nur in § 33 AVG und § 108 BAO. In allen anderen Vorschriften der Tabelle ist er ein gewöhnlicher Tag – auch in Deutschland. Derselbe Monat ab 24. November 2027 endet beim Finanzamt am 27. Dezember, aus einem Vertrag am 24. Dezember (Beispiele 6 und {len(B)}).</li>
<li><strong>In Deutschland entscheidet das Bundesland.</strong> Fronleichnam, Reformationstag oder Allerheiligen verschieben nur dort, wo sie gesetzliche Feiertage sind (Beispiele 4 und 5). In Österreich sind die 13 Feiertage überall gleich; Landespatrone verschieben nichts.</li>
<li><strong>Das frühere Sondergesetz gibt es nicht mehr.</strong> Das Bundesgesetz über die Hemmung des Fristenablaufes durch Samstage und den Karfreitag (BGBl. Nr. 37/1961) ist laut RIS mit Ablauf des 31. Dezember 2011 außer Kraft getreten. Den Samstag deckt im Zivilrecht Art. 5 des Europäischen Fristenübereinkommens ab, das im RIS mit Inkrafttreten 28. April 1983 geführt wird (BGBl. Nr. 254/1983).</li>
</ul>
<h2 id="grenzen">Grenzen des Rechners</h2>
<ul>
<li><strong>Der Fristbeginn kommt von dir.</strong> Der Rechner rechnet ab dem Tag, den du eingibst. Wann eine Frist zu laufen beginnt, bestimmen eigene Vorschriften: In Deutschland gilt etwa ein schriftlicher Verwaltungsakt, der im Inland mit der Post übermittelt wird, am vierten Tag nach der Aufgabe zur Post als bekannt gegeben, außer er ist nicht oder später zugegangen (<a href="https://www.gesetze-im-internet.de/vwvfg/__41.html" rel="noopener">§ 41 Abs. 2 VwVfG</a>, <a href="https://www.gesetze-im-internet.de/ao_1977/__122.html" rel="noopener">§ 122 Abs. 2 AO</a>). Diesen Tag musst du selbst bestimmen und eingeben.</li>
<li><strong>Keine Kündigungsfristen.</strong> Kündigungsfristen und -termine aus Arbeits-, Miet- oder anderen Verträgen deckt der Rechner nicht ab; dafür gelten eigene Regeln, die wir hier nicht abbilden.</li>
<li><strong>Nur Fristen, die vorwärts laufen.</strong> Rückwärts gerechnete Fristen („spätestens drei Monate vorher“) rechnet er nicht; das Europäische Fristenübereinkommen nimmt sie in Art. 1 ausdrücklich aus.</li>
<li><strong>Keine Stundenfristen, keine Hemmung, keine Unterbrechung, keine verlängerten Fristen.</strong></li>
<li><strong>Sonderregeln einzelner Gesetze</strong> gehen vor – in der Tabelle stehen nur die allgemeinen Vorschriften. Für Verfahren vor deutschen Landesbehörden gelten die Verwaltungsverfahrensgesetze der Länder, die wir nicht einzeln gelesen haben.</li>
<li><strong>Feiertage einzelner Gemeinden</strong> sind nicht in den Daten: das Augsburger Friedensfest, Fronleichnam in Teilen Sachsens und Thüringens. Fällt ein Fristende auf einen solchen Tag, weist der Rechner darauf hin. Mariä Himmelfahrt in Bayern ist enthalten, gilt aber nur in Gemeinden mit überwiegend katholischer Bevölkerung (Art. 1 Abs. 1 Nr. 2 Bayerisches Feiertagsgesetz).</li>
<li><strong>Zeitraum:</strong> Fristen, die zwischen 1. Jänner 2026 und 20. Dezember 2030 beginnen und enden.</li>
<li><strong>Rechenhilfe, keine Rechtsberatung.</strong> Der Rechner zeigt, was die verlinkten Vorschriften ergeben. Ob sie auf deine Frist anwendbar sind und wann sie begonnen hat – etwa der Tag der Zustellung –, musst du selbst klären; bei wichtigen Fristen nicht bis zum letzten Tag warten.</li>
</ul>
<h2>Quellen</h2>
<p>Österreich: konsolidierte Fassungen aus dem Rechtsinformationssystem des Bundes (RIS), gelesen über dessen offene Datenschnittstelle; die Links führen zur jeweiligen Bestimmung im RIS. Deutschland: gesetze-im-internet.de (Bundesministerium der Justiz). Abrufdatum für alle Vorschriften: {stand}. Feiertage: <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>.</p>"""
    crumbs = [("/", "Start"), ("/fristenrechner.html", "Fristenrechner")]
    write("fristenrechner.html", "tool.html", title="Fristenrechner: Fristende mit Begründung für Österreich und Deutschland | Kalenderkompass 24",
          description="Fristende berechnen nach ABGB, AVG, BAO, ZPO, BGB und VwVfG – mit den Feiertagen deines Bundeslandes, Schritt-für-Schritt-Begründung, teilbarem Link und Kalender-Export.",
          h1="Fristenrechner", lead="Wann läuft eine Frist ab? Der Rechner zählt nach der gewählten Vorschrift, verschiebt das Ende über Wochenende und Feiertage deines Bundeslandes – und sagt, warum.",
          tool=tool, body=body, crumbs=crumbs, show_picker=False, show_year=False, fr=True, checked=CHECKED_1811, lastmod=LASTMOD_1811,
          related=[a for a in ARTICLES if a["slug"] in ("tage-richtig-zaehlen", "schaltjahr-verstehen")],
          jsonld=[crumbs_ld(crumbs)], active="", priority=0.8)


def redirects():
    """Alte Adresse → (neues Ziel samt Sprungmarke, Linktext). Weiterleitungsseiten: noindex, canonical aufs Ziel,
    meta refresh, kein Werbe- oder Statistikcode, nicht in der Sitemap und nirgends intern verlinkt."""
    import ferien as F
    r = {
        # 18.11.2026: „Monatsplanung“ war allgemeine Planungshilfe ohne eigenen Datenkern; die Arbeitstage je Monat stehen im Arbeitstage-Rechner.
        "monatsplanung.html": ("/arbeitstage-rechner.html", "zum Arbeitstage-Rechner"),
    }
    # 24.11.2026: Jahres- und Länderseiten mit gleichem Kern zusammengelegt (je Land eine Feiertags- und eine Schulferienseite)
    for c, regs in (("at", H.AT_REGIONS), ("de", {k: v[0] for k, v in H.DE_REGIONS.items()})):
        cslug, cname = ("oesterreich", "Österreich") if c == "at" else ("deutschland", "Deutschland")
        for y in YEARS:
            r[f"feiertage-{y}-{cslug}.html"] = (f"{FT_URL[c]}#jahr-{y}", f"zu den Feiertagen in {cname}")
        for slug, name in regs.items():
            for y in (2027, 2028):
                # 2028: Jahr per Abfrage (?jahr=2028) – app.js wählt es; canonical bleibt die Adresse ohne Abfrage
                r[f"feiertage-{y}-{slug}.html"] = (f"{FT_URL[c]}{'' if y == CUR else f'?jahr={y}'}#{slug}", f"zu den Feiertagen in {cname}, Abschnitt {name}")
            r[f"schulferien-{F.SY_SLUG}-{slug}.html"] = (f"{SF_URL[c]}#{slug}", f"zu den Schulferien in {cname}, Abschnitt {name}")
    r[f"schulferien-{F.SY_SLUG}.html"] = (SF_URL["at"], "zu den Schulferien in Österreich")
    r["sommerferien-2027.html"] = (f"{SF_URL['de']}#sommerferien", "zum Sommerferien-Vergleich")
    for y in (2027, 2028):
        r[f"kalender-{y}-zum-ausdrucken.html"] = (f"{PRINT_URL}#jahr-{y}", "zum Kalender zum Ausdrucken")
    for y in YEARS:
        r[f"kalenderwochen-{y}.html"] = (f"{KW_URL}#jahr-{y}", "zu den Kalenderwochen")
    for y in BRIDGE_YEARS:
        r[f"brueckentage-{y}.html"] = (f"{BR_URL}#jahr-{y}", "zu den Fenster- und Brückentagen")
    return r


REDIRECTS = redirects()


def build_redirects():
    for src, (target, label) in REDIRECTS.items():
        assert not (OUT / src).exists(), f"{src}: Weiterleitung würde eine gebaute Seite überschreiben"
        canon = re.sub(r"\?[^#]*", "", target)
        (OUT / src).write_text(f"""<!doctype html>
<html lang="de-AT"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Weitergeleitet | Kalenderkompass 24</title>
<meta name="robots" content="noindex,follow"><link rel="canonical" href="{SITE}{canon}">
<meta http-equiv="refresh" content="0; url={target}"></head>
<body><p>Diese Seite ist umgezogen: <a href="{target}">weiter {label}</a>.</p></body></html>
""", encoding="utf-8")


def check_links():
    """Selbsttest: Keine gebaute Seite verlinkt eine Weiterleitung; jede Sprungmarke eines Ziels existiert."""
    files = {f.name: f.read_text(encoding="utf-8") for f in OUT.glob("*.html")}
    has_id = lambda html, frag: re.search(rf"""\bid=["']{re.escape(frag)}["']""", html) is not None
    bad = []
    for name, html in files.items():
        if name in REDIRECTS: continue
        for href in re.findall(r'href=["\']/([^"\'#?]+\.html)', html):
            if href in REDIRECTS: bad.append(f"{name} → /{href}")
        for href, frag in re.findall(r'href=["\']/([^"\'#?]+\.html)#([^"\']+)', html):
            if href in files and not has_id(files[href], frag): bad.append(f"{name} → /{href}#{frag} (Sprungmarke fehlt)")
    for src, (target, label) in REDIRECTS.items():
        page, _, frag = re.sub(r"\?[^#]*", "", target).lstrip("/").partition("#")
        if page not in files: bad.append(f"{src}: Ziel {page} fehlt")
        elif frag and not has_id(files[page], frag): bad.append(f"{src}: Sprungmarke #{frag} fehlt in {page}")
    if bad:
        sys.exit("Link-Selbsttest fehlgeschlagen:\n" + "\n".join(bad[:40]))
    print(f"Link-Selbsttest: {len(REDIRECTS)} Weiterleitungen mit gültigem Ziel, keine interne Verlinkung darauf")


def build_kw():
    tool = (f"<div class='planner'><div class='kw-now' data-kw-now><b>KW</b></div><p class='small muted' style='margin:6px 0 0'>Aktuelle Kalenderwoche nach ISO 8601</p></div>"
            f"<p class='jump no-print'>" + " ".join(f"<a class='btn ghost' href='#jahr-{y}'>{y}</a>" for y in YEARS) + "</p>")
    text = {
        2026: """<h3>Den letzten Wochenbericht 2026 richtig beschriften</h3>
<p>Der Montag nach Weihnachten ist der 28. Dezember. Sein Sonntag liegt bereits am 3. Jänner 2027. Für den gesamten Bericht lautet die Kennung trotzdem 2026-W53. Wer Sonntagszahlen dem Kalenderjahr des Datums zuordnet, würde diese eine Berichtswoche auf zwei Jahre verteilen.</p>
<p>Für eine fortlaufende Wochenliste folgt auf 2026-W53 unmittelbar 2027-W01. Die Tabelle für den Anschluss steht unter <a href="#iso">Jahreswechsel 2027 und ISO-Zählweise</a>.</p>""",
        2027: """<h3 id="iso">Wann eine neue Berichtswoche beginnt</h3>
<p>Freitag, der 1. Jänner 2027, gehört noch zu KW 53 des Vorjahres. Montag, der 4. Jänner, eröffnet KW 1. Bei einem Wochendienst von Freitag bis Donnerstag verteilen sich die sieben Tage deshalb auf zwei Wochenblätter: drei Tage auf 2026-W53 und vier auf 2027-W01.</p>
<p>Eine ISO-Woche beginnt montags. Der erste Donnerstag eines Jahres liegt immer in KW 1. Für den Datenaustausch gehört zur Nummer deshalb auch das ISO-Wochenjahr. Am 1. Jänner können Kalenderjahr und Wochenjahr verschieden sein.</p>""",
        2028: """<h3>Den Schalttag im Wochenplan finden</h3>
<p>Dienstag, der 29. Februar 2028, liegt in KW 9. Auf dasselbe Wochenblatt gehören Montag, der 28. Februar, und Mittwoch, der 1. März. Für eine Übergabe mit Frist bis Freitag dieser Woche lautet das Datum 3. März. Ein zweites Blatt nur wegen des Monatswechsels würde drei Arbeitstage vom Wochenanfang trennen.</p>
<p>Am Jahresanfang gehören Samstag und Sonntag, der 1. und 2. Jänner, noch zu 2027-W52. Die erste volle Arbeitswoche beginnt am 3. Jänner. <a href="#iso">So wird das Wochenjahr bestimmt.</a></p>""",
    }
    body = []
    for year in YEARS:
        weeks = date(year, 12, 28).isocalendar()[1]
        rows = []
        for w in range(1, weeks + 1):
            mon = date.fromisocalendar(year, w, 1); sun = mon + timedelta(6)
            rows.append(f"<tr data-kw-row='{year}-{w}'><td class='date'>KW {w}</td><td>{fmt(mon,'at',wd=False)}</td><td>{fmt(sun,'at',wd=False)}</td></tr>")
        body.append(f"<h2 id='jahr-{year}'>Alle {weeks} Kalenderwochen {year}</h2><div class='scroll'><table class='tbl'><thead><tr><th>Woche</th><th>Montag</th><th>Sonntag</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
                    + text[year])
    crumbs = [("/", "Start"), (KW_URL, "Kalenderwochen")]
    write(KW_URL.lstrip("/"), "tool.html", title="Kalenderwochen 2026, 2027 und 2028: alle KW mit Datum | Kalenderkompass 24",
          description="Alle Kalenderwochen 2026, 2027 und 2028 mit Start- und Enddatum nach ISO 8601 – und welche KW gerade ist.",
          h1="Kalenderwochen 2026 bis 2028", lead="Welche Kalenderwoche ist heute? Hier stehen alle Wochen der Jahre 2026, 2027 und 2028 mit Datum von Montag bis Sonntag.",
          tool=tool, body="".join(body), crumbs=crumbs, show_picker=False, related=[], jsonld=[crumbs_ld(crumbs)],
          active=KW_URL, lastmod=LASTMOD_2411, priority=0.8)


def print_grid(country, region, year):
    hol = {h["date"]: h for h in H.region_holidays(country, region, year)}
    out = []
    for m in range(1, 13):
        d = date(year, m, 1); cells = ["<td></td>"] * d.weekday()
        while d.month == m:
            h = hol.get(d); style = ""
            if h and h["kind"] == "legal": style = " style='color:var(--red);font-weight:700'"
            elif d.weekday() >= 5: style = " class='muted'"
            cells.append(f"<td{style}{' title=\"'+h['name']+'\"' if h else ''}>{d.day}</td>")
            d += timedelta(1)
        weeks = [cells[i:i+7] for i in range(0, len(cells), 7)]
        body = "".join("<tr>" + "".join(w) + "</tr>" for w in weeks)
        out.append(f"<div><h3 style='margin:0 0 6px;font-size:1rem'>{mnames(country)[m-1]}</h3><table class='mini'><thead><tr>{''.join('<th>'+x+'</th>' for x in WDS)}</tr></thead><tbody>{body}</tbody></table></div>")
    return "".join(out)


def build_print():
    from markupsafe import Markup
    year, years = CUR, (2027, 2028)
    hlist = "".join(f"<li>{r['day']}: {r['name']}</li>" for r in rows_for("at", "", year))
    tool = (f"<style>.months{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:18px}}"
            ".mini{border-collapse:collapse;width:100%;font-size:.82rem;text-align:center}.mini th{color:var(--muted);font-weight:600}.mini td,.mini th{padding:3px}"
            "@media print{.months{grid-template-columns:repeat(4,1fr);gap:8px}.mini{font-size:9pt}h1{font-size:18pt}}</style>"
            f"<div class='picker no-print' style='margin:0 0 14px'>{year_buttons(years, year)}</div>"
            f"<p class='no-print'><button class='btn' type='button' data-print>Drucken oder als PDF speichern</button></p>"
            f"<div class='months' data-print-cal>{print_grid('at', '', year)}</div>"
            f"<h2 style='font-size:1.1rem'>Feiertage <span data-year-label>{year}</span> <span data-region-in>in Österreich</span></h2><ul style='columns:2;font-size:.9rem' data-print-list>{hlist}</ul>")
    body = """<h2>Für jedes Bundesland</h2>
<p>Ohne Auswahl zeigt der Kalender die bundesweiten Feiertage Österreichs. Wählst du oben Land und Bundesland – auch in Deutschland –, tragen Kalender und Liste die Feiertage dort ein; mit den Schaltflächen wechselst du zwischen 2027 und 2028.</p>
<p>Tipp: Im Druckdialog „Querformat“ wählen. Werbung und Navigation werden beim Druck automatisch ausgeblendet.</p>"""
    crumbs = [("/", "Start"), (PRINT_URL, "Kalender zum Ausdrucken")]
    write(PRINT_URL.lstrip("/"), "tool.html", title="Kalender 2027 und 2028 zum Ausdrucken – mit Feiertagen (A4, PDF) | Kalenderkompass 24",
          description="Kostenloser Jahreskalender 2027 oder 2028 zum Ausdrucken auf A4 – mit den Feiertagen deines Bundeslandes, als PDF speicherbar.",
          h1=Markup(f"Kalender <span data-year-label>{year}</span> zum Ausdrucken"), lead="Das ganze Jahr auf einer A4-Seite, Feiertage in Rot. Kostenlos drucken oder als PDF speichern.",
          tool=tool, body=body, crumbs=crumbs, show_picker=True, show_year=False, year_attr=year, related=[a for a in ARTICLES if a["slug"] == "tage-richtig-zaehlen"],
          jsonld=[crumbs_ld(crumbs)], active=PRINT_URL, lastmod=LASTMOD_2411, priority=0.8)


# ---------------------------------------------------------------- Fenstertage Österreich (Ratgeber, Hauptjahr)
def leave_block(a, b, country="at", region=""):
    """Freier Block von a bis b: benötigte Urlaubstage = Arbeitstage (Mo–Fr ohne gesetzliche Feiertage) darin."""
    off = set()
    for y in range(a.year - 1, b.year + 2):
        off |= H.off_days(country, region, y)
    days = [a + timedelta(i) for i in range((b - a).days + 1)]
    take = [d for d in days if H.is_workday(d, off)]
    # Block muss an beiden Enden an freie Tage stoßen, sonst wäre er nicht maximal gewählt
    assert not H.is_workday(a, off) and not H.is_workday(b, off), (a, b)
    return {"from": a, "to": b, "free": len(days), "take": take, "vacation": len(take)}


def fenstertage_body(year=CUR):
    import ferien as F
    c = "at"
    f = lambda d, wd=True, y=False: fmt(d, c, wd=wd, year=y)
    hol = H.region_holidays(c, "", year)
    wk = [h for h in hol if h["date"].weekday() < 5]
    we = [h for h in hol if h["date"].weekday() >= 5]
    br = H.bridge_days(c, "", year)
    singles = [b for b in br if b["vacation"] == 1]
    e = H.easter(year)
    assert e == date(2027, 3, 28) and year == 2027, "Texte unten sind für 2027 geschrieben"
    # Kernaussagen, auf die sich der Text stützt
    assert [b["days"][0] for b in singles] == [date(2027, 5, 7), date(2027, 5, 28), date(2027, 10, 25)], singles
    assert date(2027, 8, 15).weekday() == 6 and date(2027, 11, 1).weekday() == 0 and date(2027, 12, 8).weekday() == 2

    rows = "".join(f"<tr class='{'we' if h['date'].weekday() >= 5 else ''}'><td class='date'>{f(h['date'], wd=False)}</td><td>{WDL[h['date'].weekday()]}</td><td>{h['name']}</td>"
                   f"<td>{'Wochenende – kein Ersatztag' if h['date'].weekday() >= 5 else ('langes Wochenende' if h['date'].weekday() in (0, 4) else 'Fenstertag möglich')}</td></tr>" for h in hol)
    brows = "".join(f"<tr><td class='date'>{' + '.join(f(d) for d in b['days'])}</td><td>{b['holiday']}</td><td>{b['vacation']}</td>"
                    f"<td>{b['free']} ({f(b['start'], wd=False)} – {f(b['end'], wd=False)})</td></tr>" for b in br)
    plans = [
        ("Jahresstart", date(2027, 1, 1), date(2027, 1, 10), "Neujahr (Freitag) und Heilige Drei Könige (Mittwoch) rahmen die erste Woche ein."),
        ("Karwoche", date(2027, 3, 20), date(2027, 3, 29), "Die ganze Karwoche frei bis Ostermontag; der Karfreitag ist ein Arbeitstag."),
        ("Osterwoche", date(2027, 3, 27), date(2027, 4, 4), "Variante nach Ostern: Dienstag bis Freitag nach Ostermontag."),
        ("Christi Himmelfahrt", date(2027, 5, 1), date(2027, 5, 9), "Staatsfeiertag fällt auf Samstag, der Donnerstag ist frei."),
        ("Pfingsten + Fronleichnam", date(2027, 5, 15), date(2027, 5, 30), "Zwei Feiertage in zwei Wochen: Pfingstmontag und Fronleichnam."),
        ("Nationalfeiertag + Allerheiligen", date(2027, 10, 23), date(2027, 11, 1), "Dienstag 26. Oktober und Montag 1. November."),
        ("Mariä Empfängnis", date(2027, 12, 4), date(2027, 12, 12), "Feiertag am Mittwoch, zwei Tage davor und danach."),
        ("Weihnachten bis Dreikönig", date(2027, 12, 25), date(2028, 1, 9), "Christtag und Stefanitag fallen aufs Wochenende; Neujahr 2028 ist ein Samstag, Heilige Drei Könige 2028 ein Donnerstag."),
    ]
    pl = [(n, leave_block(a, b), t) for n, a, b, t in plans]
    prow = "".join(f"<tr><td><strong>{n}</strong><div class='small muted'>{t}</div></td><td class='date'>{f(x['from'], wd=False)} – {fmt(x['to'], c, wd=False, year=x['to'].year != year)}</td>"
                   f"<td>{x['vacation']}</td><td>{x['free']}</td><td>{f"{x['free'] / x['vacation']:.1f}".replace('.', ',')}</td></tr>" for n, x, t in pl)
    by = {n: x for n, x, t in pl}
    combo = [by[k] for k in ("Jahresstart", "Karwoche", "Christi Himmelfahrt", "Pfingsten + Fronleichnam", "Nationalfeiertag + Allerheiligen")]
    cv, cf = sum(x["vacation"] for x in combo), sum(x["free"] for x in combo)

    # Bundesländer-Tabelle: Landespatron, Wochentag, Semester- und Sommerferien
    srows = []
    for slug, name in H.AT_REGIONS.items():
        pats = [h for h in H.region_holidays(c, slug, year) if h["kind"] == "patron"]
        pt = "<br>".join(f"{p['name'].split(' (')[0]}: {f(p['date'])}" for p in pats)
        sem = next(p for p in F.periods(c, slug) if p["name"] == "Semesterferien")
        su = F.summer(c, slug)
        srows.append(f"<tr><td><a href='{FT_URL['at']}#{slug}'>{name}</a></td><td>{pt}</td>"
                     f"<td>{sem['start'].day}.–{f(sem['end'], wd=False)}</td><td>{'Ost' if su['start'] == date(2027, 7, 3) else 'West'} (ab {f(su['start'], wd=False)})</td></tr>")
    return f"""
<p>Ein <strong>Fenstertag</strong> ist ein Arbeitstag, der zwischen einem Feiertag und dem Wochenende liegt. Wer ihn freinimmt, verbindet beides zu einem langen Block. In Österreich gelten {year} bundesweit dieselben 13 gesetzlichen Feiertage; {len(wk)} davon fallen auf einen Werktag, {len(we)} aufs Wochenende. Daraus ergeben sich {len(singles)} klassische Fenstertage, an denen ein einziger Urlaubstag vier freie Tage bringt, und {len(br) - len(singles)} Zwickel aus je zwei Arbeitstagen. Alles auf dieser Seite ist aus denselben Daten berechnet wie unsere Feiertagstabellen – Ostersonntag {year} ist der {f(e, wd=False)}.</p>

<h2>Die Fenstertage {year} auf einen Blick</h2>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Urlaub nehmen</th><th scope="col">rund um</th><th scope="col">Urlaubstage</th><th scope="col">freie Tage am Stück</th></tr></thead><tbody>{brows}</tbody></table></div>
<p>Die drei Einzel-Fenstertage sind <strong>Freitag, 7. Mai</strong> (nach Christi Himmelfahrt am 6. Mai), <strong>Freitag, 28. Mai</strong> (nach Fronleichnam am 27. Mai) und <strong>Montag, 25. Oktober</strong> (vor dem Nationalfeiertag am Dienstag, 26. Oktober). Heilige Drei Könige und Mariä Empfängnis fallen auf einen Mittwoch – da sind es jeweils zwei Tage davor oder danach.</p>

<h2>Fenstertag, Zwickeltag, Brückentag: drei Wörter, eine Sache</h2>
<p><strong>Fenstertag</strong> sagt man in Österreich: Der Tag ist wie ein Fenster zwischen zwei freien Blöcken. <strong>Zwickeltag</strong> ist vor allem in Ostösterreich und Bayern üblich – der Tag ist zwischen Feiertag und Wochenende „eingezwickt“. <strong>Brückentag</strong> ist der Begriff in Deutschland und in der Schweiz. Gemeint ist immer dasselbe.</p>

<h2>Alle Feiertage {year} und was sie bringen</h2>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Datum</th><th scope="col">Wochentag</th><th scope="col">Feiertag</th><th scope="col">Wirkung</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>{year} ist kein starkes Feiertagsjahr: Der Staatsfeiertag ({f(date(2027, 5, 1))}), Mariä Himmelfahrt ({f(date(2027, 8, 15))}) sowie Christtag und Stefanitag fallen aufs Wochenende. Einen Ersatztag gibt es in Österreich dafür nicht. Dafür liegen Ostermontag, Pfingstmontag und Allerheiligen auf einem Montag und bringen ohne Urlaub ein langes Wochenende.</p>

<h2>Urlaub effizient planen: freie Tage pro Urlaubstag</h2>
<p>Ein einzelner Urlaubstag am Montag bringt drei freie Tage – das ist der Normalfall. Gut ist alles, was deutlich darüber liegt. Die folgenden Blöcke sind die ergiebigsten des Jahres; gezählt sind Urlaubstage bei einer Fünftagewoche (Montag bis Freitag), der 24. und 31. Dezember als normale Arbeitstage.</p>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Block</th><th scope="col">Zeitraum</th><th scope="col">Urlaubstage</th><th scope="col">frei</th><th scope="col">Tage je Urlaubstag</th></tr></thead><tbody>{prow}</tbody></table></div>
<p><strong>Beispielplan mit {cv} Urlaubstagen:</strong> Jahresstart, Karwoche, Christi Himmelfahrt, Pfingsten mit Fronleichnam und die Woche um den Nationalfeiertag ergeben zusammen {cf} freie Tage. Das ist der gesetzliche Mindesturlaub von fünf Wochen – in der Praxis wird man einen Teil davon für den Sommer behalten. Der <a href="/urlaubsplaner.html">Urlaubsplaner</a> rechnet das für jede andere Zahl von Urlaubstagen durch.</p>
<p><strong>Mit Schulkindern</strong> lohnen sich andere Blöcke: Die Osterferien dauern in ganz Österreich vom 20. bis 29. März 2027, die Pfingstferien vom 15. bis 17. Mai. Der Pfingstblock mit Fronleichnam überlappt also mit schulfreien Tagen – die Kinder sind in der Woche danach allerdings wieder in der Schule.</p>

<h2>Landespatrone und Ferien nach Bundesland</h2>
<p>Die gesetzlichen Feiertage sind in allen neun Bundesländern gleich. Unterschiede gibt es bei den Landespatronen: Ihre Festtage sind keine gesetzlichen Feiertage, an den Schulen ist aber in der Regel unterrichtsfrei. Für Eltern können sie deshalb wie ein zusätzlicher Fenstertag wirken – oder wie ein Betreuungsproblem.</p>
<div class="scroll"><table class="tbl"><thead><tr><th scope="col">Bundesland</th><th scope="col">Landespatron {year}</th><th scope="col">Semesterferien</th><th scope="col">Sommerferien</th></tr></thead><tbody>{''.join(srows)}</tbody></table></div>
<ul>
<li><strong>Josefitag, Freitag 19. März</strong> (Kärnten, Steiermark, Tirol, Vorarlberg): direkt vor den Osterferien. Schulkinder haben dort elf Tage am Stück frei.</li>
<li><strong>Florianitag, Dienstag 4. Mai</strong> (Oberösterreich): in der Woche von Christi Himmelfahrt.</li>
<li><strong>Rupertitag, Freitag 24. September</strong> (Salzburg): langes Schulwochenende kurz nach Schulbeginn.</li>
<li><strong>Martinitag, Donnerstag 11. November</strong> (Burgenland) und <strong>Leopolditag, Montag 15. November</strong> (Wien, Niederösterreich).</li>
<li><strong>Tag der Volksabstimmung</strong> in Kärnten (10. Oktober): {year} ein Sonntag, er entfällt also.</li>
</ul>
<p>Salzburg, Tirol und Vorarlberg haben ihre Semesterferien 2027 um eine Woche in die dritte Februarwoche verlegt. Quelle der Ferientermine: <a href="{F.SRC_AT[1]}" rel="noopener">{F.SRC_AT[0]}</a>.</p>

<h2>Der persönliche Feiertag als Fenstertag</h2>
<p>Seit 2019 darf jede Arbeitnehmerin und jeder Arbeitnehmer einmal pro Urlaubsjahr einen Urlaubstag einseitig festlegen (§ 7a Arbeitsruhegesetz) – mit mindestens drei Monaten Vorlauf, schriftlich. Für den begehrten 7. Mai heißt das: Meldung bis Anfang Februar. Für den 25. Oktober reicht Juli. Details im Beitrag <a href="/persoenlicher-feiertag-oesterreich.html">Persönlicher Feiertag in Österreich</a>.</p>

<h2>Muss der Arbeitgeber am Fenstertag freigeben?</h2>
<p>Nein. Ein Fenstertag ist ein ganz normaler Arbeitstag. Wer frei haben möchte, nimmt Urlaub oder baut Zeitguthaben ab.</p>
<ul>
<li><strong>Österreich:</strong> Der Zeitpunkt des Urlaubs wird zwischen Arbeitgeber und Arbeitnehmer vereinbart (§ 4 Urlaubsgesetz). Keine Seite kann ihn allein festlegen – mit Ausnahme des persönlichen Feiertags.</li>
<li><strong>Deutschland:</strong> Der Arbeitgeber legt den Urlaub fest, muss aber die Wünsche der Beschäftigten berücksichtigen, sofern keine dringenden betrieblichen Gründe entgegenstehen (§ 7 Abs. 1 Bundesurlaubsgesetz).</li>
</ul>
<p>Viele Betriebe schließen an beliebten Fenstertagen trotzdem. Dann wird der Tag meist als Betriebsurlaub verbucht, der in Österreich vereinbart werden muss. Manche Kollektivverträge regeln den 24. und 31. Dezember gesondert; das ist hier nicht eingerechnet.</p>
<div class="note">Tipp: Beliebte Fenstertage sind im Team schnell vergeben. Wer früh im Jahr plant, hat die besten Chancen. Die Brückentage aller deutschen Länder stehen bei den <a href="{BR_URL}#jahr-{year}">Brückentagen {year}</a>, wie wir rechnen unter <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>.</div>
"""


def ferien_planen_table(year=CUR):
    """Tabelle für den Ratgeber „Urlaub planen“: 1 und 4 Urlaubstage rund um die Frühjahrsfeiertage, AT und NRW."""
    e = H.easter(year)
    sets = [("Ostern", {"at": [e + timedelta(1)], "de": [e - timedelta(2), e + timedelta(1)]}),
            ("Christi Himmelfahrt", {"at": [e + timedelta(39)], "de": [e + timedelta(39)]}),
            ("Pfingstmontag", {"at": [e + timedelta(50)], "de": [e + timedelta(50)]}),
            ("Fronleichnam", {"at": [e + timedelta(60)], "de": [e + timedelta(60)]})]
    reg = {"at": "", "de": "nordrhein-westfalen"}
    def cell(c, around, k):
        b = best_block(c, reg[c], year, k, around)
        check_block(c, reg[c], b)
        return f"{b['free']} Tage ({fmt(b['from'], c, wd=False, year=False)} – {fmt(b['to'], c, wd=False, year=False)})"
    for c in ("at", "de"):   # alle Tage müssen dort gesetzliche Feiertage sein
        off = H.off_days(c, reg[c], year)
        assert all(d in off for _, a in sets for d in a[c]), c
    rows = "".join(f"<tr><td><strong>{n}</strong></td><td>{cell('at', a['at'], 1)}</td><td>{cell('at', a['at'], 4)}</td>"
                   f"<td>{cell('de', a['de'], 1)}</td><td>{cell('de', a['de'], 4)}</td></tr>" for n, a in sets)
    return (f"<div class='scroll'><table class='tbl'><thead><tr><th scope='col'>{year}</th><th scope='col'>Österreich: 1 Urlaubstag</th><th scope='col'>Österreich: 4 Urlaubstage</th>"
            f"<th scope='col'>NRW: 1 Urlaubstag</th><th scope='col'>NRW: 4 Urlaubstage</th></tr></thead><tbody>{rows}</tbody></table></div>")


def build_methodik():
    import ferien as F
    body = f"""
<p>Kalenderkompass 24 schreibt Feiertage nicht von anderen Seiten ab. Wir berechnen sie aus den Rechtsgrundlagen, übernehmen Schulferien nur aus amtlichen Veröffentlichungen und prüfen das Ergebnis bei jedem Build automatisch. Hier steht, welche Quellen wir verwenden, wie die Berechnung funktioniert und wo die Grenzen liegen.</p>

<h2>Rechtsgrundlagen Österreich</h2>
<ul>
<li><strong>Arbeitsruhegesetz (ARG), § 7 Abs. 2:</strong> zählt die 13 Feiertage auf, an denen Arbeitnehmerinnen und Arbeitnehmer Anspruch auf Feiertagsruhe haben – Neujahr, Heilige Drei Könige, Ostermontag, Staatsfeiertag, Christi Himmelfahrt, Pfingstmontag, Fronleichnam, Mariä Himmelfahrt, Nationalfeiertag, Allerheiligen, Mariä Empfängnis, Christtag und Stefanitag. Sie gelten in allen Bundesländern gleich.</li>
<li><strong>Feiertagsruhegesetz 1957:</strong> legt dieselben Tage als Feiertage im Sinn des öffentlichen Rechts fest.</li>
<li><strong>§ 7a ARG – persönlicher Feiertag:</strong> seit 2019 an Stelle des früheren Karfreitags-Feiertags für Angehörige bestimmter Kirchen. Er ist ein Urlaubstag, kein zusätzlicher Feiertag.</li>
<li><strong>Schulzeitgesetz 1985:</strong> regelt Unterrichtsjahr, Ferien und schulfreie Tage an Bundesschulen; für Pflichtschulen gelten die Schulzeit-Ausführungsgesetze der Länder. Danach ist unter anderem der Festtag des Landespatrons schulfrei. Wir schreiben deshalb „an Schulen in der Regel unterrichtsfrei“ – einen Feiertag für Beschäftigte begründet er nicht.</li>
</ul>
<p>Alle Bundesgesetze sind im Rechtsinformationssystem des Bundes kostenlos abrufbar: <a href="{RIS}" rel="noopener">RIS – ris.bka.gv.at</a>.</p>

<h2>Rechtsgrundlagen Deutschland</h2>
<p>In Deutschland sind Feiertage Ländersache. Jedes der 16 Länder hat ein eigenes Sonn- und Feiertagsgesetz; nur der Tag der Deutschen Einheit am 3. Oktober ist bundesrechtlich festgelegt (Einigungsvertrag). Neun Feiertage gelten in allen Ländern, dazu kommen je nach Land Heilige Drei Könige, Frauentag, Fronleichnam, Mariä Himmelfahrt, Weltkindertag, Reformationstag, Allerheiligen oder Buß- und Bettag. Auf den Seiten der Länder mit eigenem Länderteil verlinken wir das jeweilige Landesgesetz direkt. Feiertage, die nur in einzelnen Gemeinden gelten – etwa Fronleichnam in Teilen Sachsens und Thüringens oder das Hohe Friedensfest in Augsburg –, nennen wir als Hinweis, rechnen sie aber nicht mit.</p>

<h2>Schulferien</h2>
<ul>
<li><strong>Österreich:</strong> Ferienkalender auf oesterreich.gv.at, der die Termine des Bildungsministeriums und die Verordnungen der Länder zusammenfasst (<a href="{F.SRC_AT[1]}" rel="noopener">{F.SRC_AT[0]}</a>).</li>
<li><strong>Deutschland:</strong> Ferienkalender der Kultusministerkonferenz (KMK), eingelesen aus den dort veröffentlichten Kalenderdateien (<a href="{F.SRC_DE[1]}" rel="noopener">{F.SRC_DE[0]}</a>).</li>
</ul>
<p>Wir zeigen nur Schuljahre, die amtlich veröffentlicht sind – derzeit {F.SCHOOLYEAR}. Schätzungen für spätere Jahre gibt es bei uns nicht. Schulautonome Tage legt jede Schule selbst fest; sie stehen in keinem amtlichen Kalender und sind nicht enthalten.</p>

<h2>Fristen</h2>
<p>Der <a href="/fristenrechner.html">Fristenrechner</a> stützt sich auf §§ 902 und 903 ABGB, Art. 5 und 11 des Europäischen Übereinkommens über die Berechnung von Fristen samt der Notifikation Österreichs im Ratifikationstext (BGBl. Nr. 254/1983), §§ 32 und 33 AVG, § 108 BAO, §§ 125 und 126 ZPO und § 84 StPO für Österreich sowie §§ 187 bis 193 BGB, § 222 ZPO, § 31 VwVfG, § 108 AO, § 26 SGB X, § 57 VwGO, § 16 FamFG und §§ 42, 43 StPO für Deutschland. Die österreichischen Bestimmungen haben wir am {CHECKED_1811} in der konsolidierten Fassung über die offene Datenschnittstelle des RIS gelesen, die deutschen auf gesetze-im-internet.de. Jede Zeile der Tabelle auf der Rechnerseite verlinkt die Bestimmung.</p>

<h2>Wie wir die Termine berechnen</h2>
<p>Feste Feiertage wie der 26. Oktober stehen direkt im Gesetz. Die beweglichen Feiertage hängen am Ostersonntag. Diesen berechnen wir mit der Gaußschen Osterformel in der heute üblichen Fassung für den gregorianischen Kalender (dem sogenannten anonymen Algorithmus, wie ihn etwa Jean Meeus beschreibt). Für {CUR} ergibt sie Sonntag, {fmt(H.easter(CUR), 'at', wd=False)}. Davon abgeleitet:</p>
<ul>
<li>Karfreitag: 2 Tage vor Ostern (in Deutschland Feiertag, in Österreich nicht)</li>
<li>Ostermontag: 1 Tag nach Ostern</li>
<li>Christi Himmelfahrt: 39 Tage nach Ostern, immer ein Donnerstag</li>
<li>Pfingstmontag: 50 Tage nach Ostern</li>
<li>Fronleichnam: 60 Tage nach Ostern, immer ein Donnerstag</li>
<li>Buß- und Bettag (Sachsen): der Mittwoch vor dem 23. November</li>
</ul>
<p><strong>Fenster- und Brückentage</strong> sind bei uns Folgen von einem oder zwei Arbeitstagen (Montag bis Freitag, kein gesetzlicher Feiertag), die zwischen einem gesetzlichen Feiertag und einem Wochenende oder einem weiteren Feiertag liegen. Landespatrone und andere schulfreie Tage zählen dabei nicht als frei, weil sie für Beschäftigte normale Arbeitstage sind. „Freie Tage je Urlaubstag“ ist die Länge des freien Blocks geteilt durch die dafür nötigen Urlaubstage bei einer Fünftagewoche.</p>

<h2>So prüfen wir</h2>
<p>Bei jedem Build laufen Selbsttests: Ostertermine von 2000 bis 2038 gegen bekannte Daten, der Buß- und Bettag gegen eine zweite, unabhängige Rechnung, die Zahl der bundesweiten Feiertage, die Fenstertage {CUR} in Österreich und alle Datumsangaben in den Bundesländer-Texten gegen die Datentabellen. Schlägt ein Test fehl, wird die Seite nicht erzeugt.</p>
<p>Dazu kommt eine eigene Testreihe gegen amtliche Quellen (Stand {CHECKED_1811}):</p>
<ul>
<li><strong>Ostern 1980 bis 2031</strong> gegen die Osterfesttabelle der Physikalisch-Technischen Bundesanstalt (<a href="https://www.ptb.de/cms/ptb/fachabteilungen/abt4/fb-44/ag-441/darstellung-der-gesetzlichen-zeit/wann-ist-ostern.html" rel="noopener">PTB – Wann ist Ostern?</a>), alle 52 Jahre; ebenso die dort genannten Abstände für Christi Himmelfahrt, Pfingsten und Fronleichnam. Auch die Osterrechnung im Browser wird gegen diese Tabelle geprüft.</li>
<li><strong>Österreich 2026 bis 2028</strong> Tag für Tag gegen die 13 Feiertage des § 7 Abs. 2 Arbeitsruhegesetz.</li>
<li><strong>Bayern und Berlin 2027 und 2028</strong> Tag für Tag gegen Art. 1 des Bayerischen Feiertagsgesetzes und die Feiertagsliste der Berliner Senatsverwaltung für Inneres.</li>
<li><strong>Die übrigen 14 deutschen Länder</strong> sind in dieser Testreihe nur mit der Zahl ihrer Feiertage 2027 festgehalten. Ihre Landesgesetze haben wir am {CHECKED_1811} nicht erneut abgerufen; ein Tag-für-Tag-Abgleich steht für sie noch aus.</li>
<li><strong>Fristenrechner:</strong> jede Rechenregel, alle Beispiele der Seite und jeder Starttag des Jahres 2027 für jede Vorschrift – das Ergebnis darf nie auf einen Tag fallen, der nach der gewählten Vorschrift verschiebt.</li>
</ul>

<h2>Stand und Grenzen</h2>
<p>Letzte inhaltliche Prüfung: {CHECKED_1811}. Nicht enthalten sind Regelungen aus Kollektiv- und Tarifverträgen (etwa zum 24. und 31. Dezember), betriebliche Schließtage und Feiertage einzelner Gemeinden. Alle Angaben erfolgen ohne Gewähr und ersetzen keine Rechtsberatung. Einen Fehler gefunden? Schreib an <a href="mailto:office@adstern.com">office@adstern.com</a> – wir prüfen jeden Hinweis.</p>
"""
    crumbs = [("/", "Start"), (METHODIK, "Quellen & Methodik")]
    write("quellen-methodik.html", "page.html", title="Quellen & Methodik: so berechnen wir Feiertage und Ferien | Kalenderkompass 24",
          description="Rechtsgrundlagen, amtliche Ferienquellen und Rechenweg von Kalenderkompass 24: Arbeitsruhegesetz, Schulzeitgesetz, Feiertagsgesetze der Länder, KMK und Osterformel.",
          h1="Quellen & Methodik", lead="Woher unsere Feiertags- und Feriendaten stammen, wie wir rechnen und wie wir prüfen.",
          body=body, related=[], crumbs=crumbs, jsonld=[crumbs_ld(crumbs)], active="", priority=0.5, checked=CHECKED_1811, lastmod=LASTMOD_1811)


def check_claims():
    """Selbsttest: Datumsangaben in den österreichischen Bundesländer-Texten stimmen mit holidays.py/ferien.py überein."""
    import ferien as F
    for slug, cl in CLAIMS_AT.items():
        text = LAND_AT[slug]
        m, d = cl["patron"]
        pats = [h for h in H.region_holidays("at", slug, CUR) if h["kind"] == "patron"]
        p = next(h for h in pats if (h["date"].month, h["date"].day) == (m, d))
        wd = WDL[p["date"].weekday()]
        assert wd in text and f"{d}. {M_AT[m-1]}" in text, (slug, wd)
        sem = next(x for x in F.periods("at", slug) if x["name"] == "Semesterferien")
        assert f"{sem['start'].day}." == cl["sem"][0] and f"{sem['end'].day}. Februar" == cl["sem"][1], slug
        assert f"{cl['sem'][0]} bis Samstag, {cl['sem'][1]} 2027" in text, slug
        su = F.summer("at", slug)
        assert f"{su['start'].day}. Juli" == cl["summer"] and cl["summer"] in text, slug
        assert f"{su['end'].day}. September" in text, slug
    print("Länder-Selbsttest AT: Landespatron, Semester- und Sommerferien stimmen mit den Daten überein")


WD_RE = "|".join(WDL)
MO_RE = "|".join(M_DE)


def check_weekdays(text, year, where):
    """Jede Angabe „Wochentag, Tag. Monat [Jahr]“ und „Tag. Monat … auf einen Wochentag“ muss zum Kalender passen."""
    plain = re.sub(r"<[^>]+>", " ", text)
    n = 0
    for wd, d, m, y in re.findall(rf"\b({WD_RE}),? (?:der |den |dem )?(\d{{1,2}})\. ({MO_RE})(?:,? (20\d\d))?", plain):
        real = WDL[date(int(y or year), M_DE.index(m) + 1, int(d)).weekday()]
        assert real == wd, f"{where}: {wd}, {d}. {m} {y or year} ist ein {real}"; n += 1
    for d, m, y, wd in re.findall(rf"\b(\d{{1,2}})\. ({MO_RE})(?: (20\d\d))?[^.<]{{0,60}}?auf (?:einen|ein) ({WD_RE})\b", plain):
        real = WDL[date(int(y or year), M_DE.index(m) + 1, int(d)).weekday()]
        assert real == wd, f"{where}: {d}. {m} {y or year} ist ein {real}, nicht {wd}"; n += 1
    return n


def check_claims_de():
    """Selbsttest: Datums- und Zahlangaben in den deutschen Länder-Texten stimmen mit holidays.py/ferien.py überein."""
    import ferien as F
    assert set(CLAIMS_DE) == set(LAND), "jeder deutsche Ländertext braucht Pflichtangaben in CLAIMS_DE"
    total = 0
    for slug, cl in CLAIMS_DE.items():
        text = LAND[slug]
        total += check_weekdays(text, CUR, slug)
        word, n = cl["count"]
        legal = [h for h in H.region_holidays("de", slug, CUR) if h["kind"] == "legal"]
        assert f"{word} gesetzliche Feiertage" in text or f"{word} Feiertage" in text, (slug, word)
        assert len(legal) == n, (slug, len(legal), n)
        ps = F.periods("de", slug)
        for name, a, b in cl["ferien"]:
            a, b = date.fromisoformat(a), date.fromisoformat(b)
            assert any(p["name"] == name and p["start"] == a and p["end"] == b for p in ps), (slug, name, a, b)
            assert f"{b.day}. {M_DE[b.month-1]}" in text, (slug, name, "Enddatum fehlt im Text")
            total += 1
        for d in cl["frei"]:
            d = date.fromisoformat(d)
            assert any(p["start"] <= d <= p["end"] for p in ps), (slug, d, "nicht schulfrei")
            total += 1
    print(f"Länder-Selbsttest DE: {total} Datums- und Ferienangaben stimmen mit den Daten überein")


def build_articles():
    for a in ARTICLES:
        crumbs = [("/", "Start"), ("/" + a["slug"] + ".html", a["title"])]
        related = [x for x in ARTICLES if x["slug"] != a["slug"]][:3]
        ld = [crumbs_ld(crumbs), {"@context": "https://schema.org", "@type": "Article", "headline": a["title"],
              "description": a["description"], "inLanguage": "de", "datePublished": "2026-10-29", "dateModified": CHECKED_ISO,
              "author": {"@type": "Organization", "name": "AdStern", "slogan": "Strategie. Kreation. Digitale Ideen.", "url": SITE + "/about.html"},
              "publisher": {"@type": "Organization", "name": "AdStern", "slogan": "Strategie. Kreation. Digitale Ideen."}, "mainEntityOfPage": SITE + "/" + a["slug"] + ".html"}]
        fenster = a["slug"] == "fenstertag-zwickeltag-brueckentag"
        if fenster: ld[1]["dateModified"] = "2026-11-03"
        neu = a["slug"] in ("urlaubsanspruch-oesterreich-deutschland", "ferien-planen")   # am 4.11.2026 ausgebaut
        if neu: ld[1]["dateModified"] = LASTMOD
        frist = a["slug"] in ("tage-richtig-zaehlen", "schaltjahr-verstehen")   # am 18.11.2026 überarbeitet (Fristen)
        if frist: ld[1]["dateModified"] = LASTMOD_1811
        write(a["slug"] + ".html", "page.html", title=f"{a['title']} | Kalenderkompass 24", description=a["description"],
              h1=a["title"], lead=a["teaser"], body=fenstertage_body() if fenster else a["body"].replace("<!--PLAN-->", ferien_planen_table()), related=related, crumbs=crumbs, jsonld=ld,
              active="", priority=0.8 if fenster else 0.7, checked=CHECKED_NEW if fenster else CHECKED_0411 if neu else CHECKED_1811 if frist else CHECKED,
              lastmod=LASTMOD_1811 if frist else LASTMOD, sources=[("Arbeitsruhegesetz im RIS", RIS)] if fenster else None)


LEGAL_ADDR = "AdStern – Strategie. Kreation. Digitale Ideen.<br>Seilerstätte 8, 1010 Wien, Österreich<br>E-Mail: <a href='mailto:office@adstern.com'>office@adstern.com</a><br>Web: <a href='https://www.adstern.com'>www.adstern.com</a>"


def build_legal():
    write("imprint.html", "page.html", title="Impressum | Kalenderkompass 24", description="Impressum und Offenlegung von Kalenderkompass 24.",
          h1="Impressum", body=f"""<h2>Medieninhaber und Diensteanbieter</h2>
<p><strong>AdStern – Strategie. Kreation. Digitale Ideen.</strong><br>Johannes Peter<br>Seilerstätte 8<br>1010 Wien<br>Österreich</p>
<p><a href="mailto:office@adstern.com">office@adstern.com</a></p>
<h2>Unternehmensangaben</h2><dl><dt><strong>Unternehmensgegenstand</strong></dt><dd>Werbeagentur</dd>
<dt><strong>UID-Nummer</strong></dt><dd>ATU54682507</dd>
<dt><strong>GISA-Zahl</strong></dt><dd>31741743</dd>
<dt><strong>Gewerbestandort</strong></dt><dd>Seilerstätte 8, 1010 Wien</dd>
<dt><strong>Mitgliedschaft</strong></dt><dd>Mitglied der Fachgruppe Werbung und Marktkommunikation</dd>
<dt><strong>Aufsichts- und Gewerbebehörde</strong></dt><dd><a href="https://www.wien.gv.at/kontakt/mba0108">Magistratisches Bezirksamt für den 1. und 8. Bezirk, Wien</a></dd>
<dt><strong>Gewerberechtliche Vorschrift</strong></dt><dd><a href="https://www.ris.bka.gv.at/GeltendeFassung.wxe?Abfrage=Bundesnormen&amp;Gesetzesnummer=10007517">Gewerbeordnung 1994 (RIS)</a></dd></dl>
<h2>Grundlegende Blattlinie gemäß § 25 Mediengesetz</h2><p>Kalenderkompass24 informiert über Feiertage, Schulferien und Brückentage in Österreich und Deutschland und bietet Werkzeuge zur Familien- und Urlaubsplanung.</p>
<h2>Kontaktformular</h2>
<form action="https://www.viennabyalocal.com/kontakt.php" method="post" accept-charset="UTF-8" aria-label="Kontaktformular" style="display:grid;gap:.85rem;max-width:34rem">
 <input type="hidden" name="site" value="kalenderkompass24.de"><input type="hidden" name="language" value="de">
 <div hidden aria-hidden="true"><label>Website URL <input name="company_url" tabindex="-1" autocomplete="off"></label></div>
 <label style="display:grid;gap:.25rem">Name (optional)<input name="sender_name" autocomplete="name" type="text" maxlength="120" style="font:inherit;width:100%;box-sizing:border-box;padding:.55em"></label>
 <label style="display:grid;gap:.25rem">Deine E-Mail-Adresse (Pflichtfeld)<input name="email" autocomplete="email" type="email" required maxlength="254" style="font:inherit;width:100%;box-sizing:border-box;padding:.55em"></label>
 <label style="display:grid;gap:.25rem">Deine Nachricht (Pflichtfeld)<textarea name="message" rows="5" required maxlength="6000" style="font:inherit;width:100%;box-sizing:border-box;padding:.55em"></textarea></label>
 <p>AdStern verwendet deine Angaben zur Bearbeitung deiner Anfrage. <a href="/privacy.html">Datenschutzerklärung</a></p>
 <button type="submit" style="justify-self:start;padding:.65em 1.2em;font:inherit">Nachricht senden</button>
</form>
<h2>Haftung</h2><p>Alle Angaben wurden sorgfältig nach den geltenden Feiertagsgesetzen berechnet und geprüft, erfolgen aber ohne Gewähr. Rechtliche Hinweise in den Ratgebern ersetzen keine Rechtsberatung.</p>""",
          ads=False, robots="noindex,follow", active="")
    write("about.html", "page.html", title="Über Kalenderkompass 24: Herausgeber, Methode und Datenquellen", description="Wer Kalenderkompass 24 herausgibt, woher die Feiertags- und Feriendaten stammen, wie sie berechnet und bei jedem Build automatisch geprüft werden.",
          h1="Über Kalenderkompass 24", lead="Feiertage, Brückentage und Urlaubsplanung – genau, schnell und ohne Anmeldung.", checked=CHECKED_1811, lastmod=LASTMOD_1811,
          body=f"""<p>Kalenderkompass 24 beantwortet Fragen, die sich jedes Jahr wieder stellen: Wann ist der nächste Feiertag? Welche Brückentage gibt es? Wann sind Schulferien? Und wie hole ich aus meinem Urlaub die meisten freien Tage heraus? Die Seite deckt Österreich und Deutschland ab, jedes Bundesland einzeln, und funktioniert ohne Anmeldung.</p>
<h2>Herausgeber</h2>
<p>Kalenderkompass 24 ist ein Angebot von AdStern.</p><p><strong>AdStern – Strategie. Kreation. Digitale Ideen.</strong><br>Seilerstätte 8, 1010 Wien.</p><p>AdStern ist Medieninhaber und Herausgeber und verantwortet alle Inhalte; die vollständigen Angaben stehen im <a href="/imprint.html">Impressum</a>. Die Seite ist unabhängig von Behörden, Kirchen und Interessenverbänden und finanziert sich über Werbung. Anzeigen sind als „Werbung“ gekennzeichnet und vom redaktionellen Inhalt getrennt.</p>
<h2>Was du hier findest</h2>
<ul><li>Gesetzliche Feiertage für alle 9 österreichischen Bundesländer und alle 16 deutschen Länder, mit Landespatronen und regionalen Besonderheiten</li>
<li>Brückentage und einen Urlaubsplaner, der Urlaubstage rund um Feiertage optimal verteilt</li>
<li>Amtliche Schulferien-Termine mit Zeitstrahl und Kalender-Export</li>
<li>Einen Fristenrechner, der das Fristende nach der gewählten Vorschrift berechnet und jede Verschiebung begründet</li>
<li>Kalenderwochen, Arbeitstage-Rechner, Familienplaner und Kalender zum Ausdrucken</li>
<li>Ratgeber zu Urlaubsanspruch, Fristen und Feiertagsregeln</li></ul>
<h2>Woher die Daten kommen</h2>
<p><strong>Feiertage</strong> werden nicht abgeschrieben, sondern aus den Rechtsgrundlagen berechnet: für Österreich aus § 7 Abs. 2 Arbeitsruhegesetz, für Deutschland aus den Feiertagsgesetzen der 16 Länder und – für den 3. Oktober – aus dem Einigungsvertrag. Bewegliche Feiertage wie Ostermontag, Christi Himmelfahrt, Pfingstmontag oder Fronleichnam leiten wir vom Osterdatum ab, das mit der Gaußschen Osterformel für den gregorianischen Kalender berechnet wird. Der Buß- und Bettag in Sachsen ist der Mittwoch vor dem 23. November.</p>
<p><strong>Schulferien</strong> übernehmen wir ausschließlich aus amtlichen Quellen: für Österreich aus dem Ferienkalender auf oesterreich.gv.at, für Deutschland aus den Kalenderdateien der Kultusministerkonferenz. Wir zeigen nur Schuljahre, die dort bereits veröffentlicht sind – keine Schätzungen.</p>
<p><strong>Rechtliche Hinweise</strong> in den Ländertexten und Ratgebern stützen sich auf die Gesetzestexte selbst, wie sie im Rechtsinformationssystem des Bundes (RIS), auf gesetze-im-internet.de und in den Landesrechtsportalen veröffentlicht sind. Wo wir Gesetzblätter oder Landtagsdrucksachen zitieren, verlinken wir sie direkt. Einen Überblick über alle Quellen gibt die Seite <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>.</p>
<h2>Wann wir aktualisieren</h2>
<p>Feiertage berechnen wir für die Jahre {YEARS[0]} bis {YEARS[-1]} im Voraus; Schulferien ergänzen wir, sobald ein neues Schuljahr amtlich veröffentlicht ist. Ändert ein Land sein Feiertagsgesetz – wie Berlin 2019 und Mecklenburg-Vorpommern 2023 mit dem Frauentag oder Thüringen 2019 mit dem Weltkindertag –, passen wir Daten und Texte an. Jede inhaltlich geprüfte Seite trägt ein sichtbares Prüfdatum.</p>
<h2>Wie wir rechnen</h2>
<p>Alle Tabellen, Kalender, Brückentage und Urlaubsvorschläge entstehen aus einer einzigen Datenquelle. Brückentage sind bei uns ein oder zwei Arbeitstage zwischen einem gesetzlichen Feiertag und einem Wochenende; Landespatrone und andere schulfreie Tage zählen dabei nicht als frei, weil sie für Beschäftigte Arbeitstage sind. Urlaubsblöcke rechnen wir mit einer Fünftagewoche, den 24. und 31. Dezember als normale Arbeitstage. Werkzeuge wie der Urlaubsplaner oder der Arbeitstage-Rechner verwenden im Browser dieselben Daten wie die gedruckten Tabellen.</p>
<h2>So prüfen wir: Selbsttests bei jedem Build</h2>
<p>Die Seite wird von einem Programm aus den Daten erzeugt. Bevor sie veröffentlicht wird, laufen automatische Selbsttests; schlägt einer fehl, entsteht keine neue Fassung der Seite. Geprüft werden unter anderem:</p>
<ul>
<li>die Osterformel gegen bekannte Ostertermine aus den Jahren 2000 bis 2038,</li>
<li>der Buß- und Bettag gegen eine zweite, unabhängige Rechnung über den ersten Advent,</li>
<li>die Zahl der Feiertage: 13 in Österreich, 9 bundesweit in Deutschland,</li>
<li>die Fenstertage {CUR} in Österreich, auf die sich unser Fenstertage-Ratgeber stützt,</li>
<li>jede Datumsangabe in den Bundesländer-Texten: Wochentage, Landespatrone, Ferienbeginn und -ende werden gegen die Datentabellen gerechnet,</li>
<li>jeder berechnete Urlaubsblock mit einer zweiten Zählung der Arbeitstage,</li>
<li>dass Jahresseiten in Titel und Überschriften nur ihr eigenes Jahr nennen.</li>
</ul>
<p>Eine zweite Testreihe vergleicht die Rechnung mit amtlichen Quellen: die Osterformel mit der Osterfesttabelle der Physikalisch-Technischen Bundesanstalt für 1980 bis 2031, die österreichischen Feiertage 2026 bis 2028 mit § 7 Abs. 2 Arbeitsruhegesetz, Bayern und Berlin mit dem Bayerischen Feiertagsgesetz und der Liste der Berliner Senatsverwaltung. Was diese Reihe abdeckt und was nicht, steht unter <a href="/quellen-methodik.html">Quellen &amp; Methodik</a>. Vor der Veröffentlichung prüfen wir die Seiten außerdem in einem Browser auf Smartphone- und Desktop-Breite.</p>
<h2>Korrekturen</h2>
<p>Stellt sich eine Angabe als falsch heraus, ändern wir die Datenquelle oder den Text, bauen die Seite neu und setzen das Prüfdatum der betroffenen Seite neu. Am {CHECKED_1811} haben wir so den Abschnitt über Samstage und den Karfreitag am Fristende im Beitrag <a href="/tage-richtig-zaehlen.html">Tage richtig zählen</a> präzisiert und die Seite „Monatsplanung“ aufgelöst, weil sie nichts enthielt, was nicht im Arbeitstage-Rechner steht.</p>
<h2>Grenzen</h2>
<p>Nicht enthalten sind Feiertage einzelner Gemeinden (etwa das Hohe Friedensfest in Augsburg – wir weisen auf solche Fälle hin), schulautonome Tage, betriebliche Schließtage und Regelungen aus Kollektiv- oder Tarifverträgen. Landespatrone sind in Österreich keine gesetzlichen Feiertage; wir zeigen sie getrennt an. Unsere Ratgeber erklären die Rechtslage allgemein und ersetzen keine Rechtsberatung.</p>
<h2>KI-Werkzeuge und Prüfung</h2><p>Die Texte entstehen mit Unterstützung von KI-Werkzeugen; jede Berechnung ist durch die automatisierten Selbsttests abgesichert, und jeder Text wird vor der Veröffentlichung in einem eigenen Prüfdurchgang gegen die verlinkten Quellen geprüft. Ein Redaktionsteam gibt es nicht; verantwortlich ist AdStern.</p>
<h2>Deine Daten</h2><p>Alle Werkzeuge rechnen in deinem Browser. Was du eingibst, verlässt dein Gerät nicht. Werbung und Statistik laufen nur im Rahmen deiner Auswahl im Einwilligungsdialog, Details in der <a href="/privacy.html">Datenschutzerklärung</a>.</p>
<h2>Fehler gefunden?</h2><p>Schreib uns an <a href="mailto:office@adstern.com">office@adstern.com</a>. Wir prüfen jeden Hinweis und korrigieren Fehler so schnell wie möglich. Stand der Daten: {UPDATED}.</p>""",
          active="", priority=0.3)
    write("privacy.html", "page.html", title="Datenschutz | Kalenderkompass 24", description="Datenschutzerklärung von Kalenderkompass 24.",
          h1="Datenschutzerklärung", lead="Stand: 18. November 2026", ads=False, robots="noindex,follow", active="", body=f"""
<h2>Verantwortlicher</h2><p>{LEGAL_ADDR}</p>
<h3>Kontaktformular</h3><p>Wenn du das Formular im Impressum absendest, werden deine E-Mail-Adresse, deine Nachricht, der freiwillig angegebene Name und die Website, von der du schreibst, über das World4You-Webhosting von AdStern an office@adstern.com übermittelt. AdStern verwendet diese Angaben zur Bearbeitung deiner Anfrage. Zum Schutz vor automatisiertem Versand zählt der Server Anfragen je pseudonymisierter IP-Kennung in einem Zeitfenster von 15 Minuten.</p>
<h2>Hosting</h2><p>Die Website wird über GitHub Pages (GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, USA) ausgeliefert. Beim Aufruf verarbeitet GitHub technisch notwendige Verbindungsdaten wie IP-Adresse, aufgerufene Adresse, Browserinformationen und Zeitpunkt, um die Seite auszuliefern und vor Angriffen zu schützen. Rechtsgrundlage ist unser berechtigtes Interesse an einem sicheren Betrieb (Art. 6 Abs. 1 lit. f DSGVO). GitHub ist nach dem EU-US Data Privacy Framework zertifiziert. Die Schriften liegen auf unserem eigenen Server; es wird keine Verbindung zu Google Fonts aufgebaut.</p>
<h2>Werkzeuge</h2><p>Kalender, Planer und Rechner arbeiten ausschließlich in deinem Browser. Deine Eingaben werden nicht an uns übertragen. Damit die Seite sich dein Bundesland merkt, speichern wir es im lokalen Speicher deines Browsers (localStorage). In „Mein Kalender“ gilt dasselbe für deine Einträge, Kategorien und Farben; sie verlassen dein Gerät nur, wenn du selbst eine Kalenderdatei oder Sicherung herunterlädst. Im Familienplaner gilt dasselbe für Namen, Geburtstage und Fotos: Fotos werden im Browser verkleinert, nicht hochgeladen und nur lokal gespeichert; das PDF entsteht auf deinem Gerät. Diese Speicherung ist für die von dir gewünschte Funktion erforderlich (§ 165 Abs. 3 TKG 2021). Du kannst sie jederzeit über die Browser-Einstellungen löschen.</p>
<p><strong>Teilbare Links:</strong> Im Urlaubsplaner, im Arbeitstage-Rechner und im Fristenrechner kannst du mit „Link kopieren“ eine Adresse erzeugen, die deine Auswahl enthält (Land, Bundesland, Jahr, Zahl der Urlaubstage, Datumsangaben, Länge und Art der Frist). Beim Rechnen selbst ändert sich die Adresse nicht. Wird ein solcher Link geöffnet, ist die Adresse samt dieser Werte – wie bei jedem Seitenaufruf – Teil der Verbindungsdaten beim Hoster und der Seitenadresse, die Google für Anzeigen und – nur mit deiner Einwilligung – für die Statistik verarbeitet (siehe unten). Namen oder andere persönliche Angaben enthält der Link nicht.</p>
<h2>Einwilligungsverwaltung</h2><p>Für Werbung und Statistik nutzen wir die Einwilligungsverwaltung „Datenschutz &amp; Mitteilungen“ von Google (Google Ireland Limited, Gordon House, Barrow Street, Dublin 4, Irland), eine nach dem IAB Transparency &amp; Consent Framework zertifizierte Lösung. Beim ersten Besuch kannst du dort zustimmen, ablehnen oder einzelne Zwecke und Anbieter auswählen. Deine Auswahl kannst du jederzeit über „Datenschutz-Einstellungen“ im Seitenfuß ändern oder widerrufen.</p>
<h2 id="statistik-fenster">Übergangsfenster für die Statistik</h2><p>Derzeit wird der Einwilligungsdialog von Google nicht bei jedem Besuch angezeigt. Damit du trotzdem selbst entscheiden kannst, zeigen wir in diesem Fall ein eigenes kleines Fenster unten auf der Seite: Liefert der Google-Dialog etwa drei Sekunden nach dem Aufruf keine Entscheidung und wird er nicht angezeigt, fragen wir dich, ob wir Google Analytics zur Reichweitenmessung verwenden dürfen. „Zustimmen“ und „Ablehnen“ sind gleichwertig; schließt du das Fenster mit „×“ oder triffst du keine Auswahl, bleibt die Statistik aus. Das Fenster betrifft nur Google Analytics: Es holt keine Einwilligung für Werbung, Werbe-Cookies oder Personalisierung ein, und die Werbe-Einstellungen im Google Consent Mode bleiben dabei auf „abgelehnt“. Stimmst du zu, laden wir Google Analytics 4 wie unten beschrieben (Google-Signale und Werbepersonalisierung aus). Lehnst du ab oder widerrufst du, schalten wir Google Analytics ab und löschen die Analytics-Cookies (_ga und _ga_…) unserer Domain.</p>
<p>Deine Auswahl speichern wir im lokalen Speicher deines Browsers (localStorage) unter dem Schlüssel „kk24-statistik“: eine Versionsnummer, deine Auswahl („ja“ oder „nein“) und den Zeitpunkt. Hast du im Google-Dialog entschieden, vermerken wir dort nur den Zeitpunkt dieser Entscheidung, damit wir dich nicht doppelt fragen. Nach 12 Monaten fragen wir erneut. Diese Speicherung ist unbedingt erforderlich, um deine Entscheidung zu beachten (§ 165 Abs. 3 TKG 2021); sie wird weder an uns noch an Google übertragen. Rechtsgrundlage für Google Analytics ist auch hier deine Einwilligung (Art. 6 Abs. 1 lit. a DSGVO, § 165 Abs. 3 TKG 2021). Widerrufen oder ändern kannst du sie jederzeit mit Wirkung für die Zukunft über „Datenschutz-Einstellungen“ unten auf jeder Seite, auch hier.</p>
<p>Sobald die Einwilligungsverwaltung von Google angezeigt wird und eine Entscheidung liefert, hat sie Vorrang: Dann gilt allein deine Auswahl im Google-Dialog, unser Fenster erscheint nicht mehr, und eine im Übergangsfenster gespeicherte Wahl wird gelöscht – ebenso, wenn die Einwilligungsverwaltung meldet, dass die DSGVO für deinen Aufruf nicht gilt. Lehnst du im Google-Dialog die Statistik ab, löschen wir zusätzlich die Analytics-Cookies (_ga und _ga_…) unserer Domain. Ist in deinem Browser „Global Privacy Control“ aktiv, bleibt Google Analytics aus, und wir fragen nicht nach. Auf Impressum, Datenschutzerklärung und Fehlerseite laden wir weder Werbung noch Google Analytics; dort kannst du deine Auswahl im Übergangsfenster nur ansehen, ändern oder widerrufen.</p>
<h2>Google AdSense</h2><p>Wir finanzieren die Seite über Anzeigen von Google AdSense (Google Ireland Limited). Google und die im Einwilligungsdialog genannten Werbepartner können dabei IP-Adresse, Geräte- und Browserinformationen, besuchte Seiten sowie Interaktionen mit Anzeigen verarbeiten und Cookies oder ähnliche Technologien einsetzen, um Anzeigen auszuliefern, zu messen und Betrug zu verhindern. Personalisierte Anzeigen erscheinen nur mit deiner Einwilligung (Art. 6 Abs. 1 lit. a DSGVO, § 165 Abs. 3 TKG 2021). Wichtig: Auch nicht personalisierte Anzeigen, die nur zum Seiteninhalt passen, verwenden Cookies oder vergleichbare Kennungen (Häufigkeitsbegrenzung, Berichte, Betrugsabwehr) und erscheinen daher nur mit deiner Einwilligung zum Speichern und Abrufen von Informationen auf deinem Gerät. Ohne diese Einwilligung sind nur eingeschränkte Anzeigen möglich – ohne Werbe-Cookies, ohne lokale Speicherung zu Werbezwecken und ohne Personalisierung; technisch notwendige Daten wie die IP-Adresse verarbeitet Google dabei weiterhin für Auslieferung und Betrugsschutz. Der Werbe-Code von Google wird auf allen Inhaltsseiten geladen, auch auf den nicht indexierten Bundesland-Seiten (etwa Vorschau-Jahresseiten); dort kann Google automatisch Anzeigen platzieren, auf indexierten Seiten zusätzlich zu unseren festen Werbeplätzen. Auf Impressum, Datenschutzerklärung und Fehlerseite wird er nicht geladen. Ist in deinem Browser „Global Privacy Control“ aktiv, fordern wir keine Anzeigen an: Der Werbe-Code von Google wird auf unseren Inhaltsseiten zwar geladen, Anzeigenanfragen bleiben aber angehalten, und alle Google-Speicher- und Messfunktionen bleiben auf „abgelehnt“. Mehr dazu: <a href="https://policies.google.com/technologies/partner-sites?hl=de" rel="noopener">Datennutzung durch Google auf Partner-Websites</a>, <a href="https://policies.google.com/privacy?hl=de" rel="noopener">Datenschutzerklärung von Google</a>, <a href="https://adssettings.google.com" rel="noopener">Google-Anzeigeneinstellungen</a>.</p>
<p>Drittanbieter wie Google nutzen Werbe-Cookies, um dir Anzeigen auf Basis deiner bisherigen Besuche auf Kalenderkompass 24 und anderen Websites zu zeigen. Personalisierte Google-Werbung lässt sich in den <a href="https://adssettings.google.com" rel="noopener">Google-Anzeigeneinstellungen</a> abschalten; andere teilnehmende Anbieter kannst du über <a href="https://www.youronlinechoices.com/at/" rel="noopener">youronlinechoices.com</a> oder <a href="https://www.aboutads.info/choices/" rel="noopener">aboutads.info</a> ablehnen.</p>
<h2>Google Analytics</h2><p>Mit deiner Einwilligung im Google-Dialog (Zweck „Informationen auf einem Gerät speichern und/oder abrufen“ und Anbieter Google) verwenden wir Google Analytics 4 von Google Ireland Limited, um zu verstehen, welche Seiten genutzt werden. Zusätzlich muss der Google-Dialog deine Zustimmung zur Statistik (Analyse-Speicherung im Google Consent Mode) melden; bis dahin stehen alle Google-Speicher- und Messfunktionen auf „abgelehnt“. Solange der Google-Dialog nicht angezeigt wird und keine Entscheidung liefert, tritt an die Stelle dieser Zustimmungen deine Auswahl im <a href="#statistik-fenster">Übergangsfenster für die Statistik</a>. Fehlt eine dieser Zustimmungen oder ist sie unklar, wird Google Analytics nicht geladen. Bei Aufrufen außerhalb des Geltungsbereichs der DSGVO (laut Google-Dialog) wird Google Analytics nur geladen, wenn der Dialog die Statistik ausdrücklich erlaubt oder als nicht einwilligungspflichtig meldet und keinen US-Widerspruch (Opt-out nach US-Bundesstaatenrecht) anzeigt. Widerrufst oder änderst du deine Einwilligung, endet die Messung sofort: Google Analytics wird abgeschaltet und sendet keine weiteren Daten; erst nach einer erneuten Zustimmung misst es wieder. Google-Signale und Werbepersonalisierung sind in unserer Analytics-Einbindung deaktiviert. Google speichert in Google Analytics 4 keine vollständigen IP-Adressen. Die Ereignisdaten werden nach der im Google-Analytics-Konto eingestellten Speicherdauer gelöscht, höchstens nach 14 Monaten. Eingaben in unsere Werkzeuge werden nicht übermittelt. Rechtsgrundlage ist deine Einwilligung (Art. 6 Abs. 1 lit. a DSGVO, § 165 Abs. 3 TKG 2021); widerrufen kannst du sie jederzeit über „Datenschutz-Einstellungen“.</p>
<h2>Übermittlung in Drittländer</h2><p>Google und GitHub können Daten auch in den USA verarbeiten. Beide Unternehmen sind nach dem EU-US Data Privacy Framework zertifiziert; die Übermittlung stützt sich auf den Angemessenheitsbeschluss der EU-Kommission.</p>
<h2>Kontakt per E-Mail</h2><p>Schreibst du uns, verwenden wir deine Adresse und Nachricht nur zur Bearbeitung deiner Anfrage (Art. 6 Abs. 1 lit. b oder f DSGVO) und löschen sie, wenn sie nicht mehr gebraucht werden und keine Aufbewahrungspflicht besteht.</p>
<h2>Deine Rechte</h2><p>Du hast das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Datenübertragbarkeit und Widerspruch sowie das Recht, eine Einwilligung jederzeit zu widerrufen. Deine Einwilligung zu Werbung und Statistik kannst du jederzeit selbst über „Datenschutz-Einstellungen“ unten auf jeder Seite ändern oder widerrufen.</p><h2>Beschwerde bei der Datenschutzbehörde</h2><p>Wenn du meinst, dass die Verarbeitung deiner Daten gegen das Datenschutzrecht verstößt, kannst du dich direkt an die zuständige Aufsichtsbehörde wenden:<br>Österreichische Datenschutzbehörde, Barichgasse 40–42, 1030 Wien<br>E-Mail: <a href="mailto:dsb@dsb.gv.at">dsb@dsb.gv.at</a> · Web: <a href="https://www.dsb.gv.at" rel="noopener">www.dsb.gv.at</a></p>""")
    write("404.html", "page.html", title="Seite nicht gefunden | Kalenderkompass 24", description="Diese Seite gibt es nicht.",
          h1="Diese Seite gibt es nicht", lead="Vielleicht hilft dir einer dieser Links weiter.", ads=False, robots="noindex",
          body=f"<ul><li><a href='/'>Feiertage und Brückentage</a></li><li><a href='{FT_URL["at"]}'>Feiertage Österreich</a></li><li><a href='{FT_URL["de"]}'>Feiertage Deutschland</a></li><li><a href='/urlaubsplaner.html'>Urlaubsplaner</a></li></ul>", active="")


def build_static():
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "assets").iterdir():
        shutil.copy(f, OUT / "assets" / f.name)
    (OUT / "assets" / "icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect x="3" y="6" width="26" height="23" rx="3" fill="#fff" stroke="#141414" stroke-width="2.4"/><rect x="3" y="6" width="26" height="7" rx="3" fill="#C4122F"/><text x="16" y="25.5" text-anchor="middle" font-family="Georgia,serif" font-size="11" font-weight="700" fill="#141414">24</text></svg>')
    (OUT / "CNAME").write_text("kalenderkompass24.de\n")
    (OUT / ".nojekyll").write_text("")
    (OUT / "google9bf1079fd4bf073e.html").write_text("google-site-verification: google9bf1079fd4bf073e.html")
    (OUT / "ads.txt").write_text("google.com, pub-7811071715414905, DIRECT, f08c47fec0942fa0\n")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{lm}</lastmod><priority>{pr}</priority></url>" for p, pr, lm in PAGES)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')


def check_years():
    """Selbsttest: Auf jeder Jahresseite dürfen Titel und Überschriften nur das eigene Jahr nennen."""
    bad = []
    for f in OUT.glob("*.html"):
        m = re.fullmatch(r"[a-z-]+?-(20\d\d)(-[a-z-]+)?\.html", f.name)
        if not m: continue
        y = m.group(1)
        html = f.read_text(encoding="utf-8")
        for tag in re.findall(r"<(?:title|h1|h2)[^>]*>(.*?)</(?:title|h1|h2)>", html, re.S):
            text = re.sub(r"<[^>]+>", "", tag)
            others = {x for x in re.findall(r"\b20\d\d\b", text) if x != y and "/" not in text}
            if others: bad.append(f"{f.name}: „{text.strip()[:80]}“")
    if bad:
        sys.exit("Jahres-Selbsttest fehlgeschlagen:\n" + "\n".join(bad[:30]))
    print("Jahres-Selbsttest: alle Jahresseiten nennen nur ihr eigenes Jahr")


def main():
    H.selftest()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    build_data()
    build_home()
    for c in ("at", "de"): build_feiertage(c)
    build_bridges()
    build_planner(); build_workdays(); build_fristen(); build_familie(); build_mein_kalender(); build_shop()
    build_kw(); build_print()
    import build_ferien; build_ferien.run(write, fmt, mshort, crumbs_ld, TODAY, SITE, SF_URL, FT_URL, env.get_template("macros.html").module)
    check_claims(); check_claims_de()
    build_articles(); build_methodik(); build_legal(); build_redirects(); build_static()
    check_years(); check_links()
    print(f"{len(PAGES)} indexierbare Seiten in {OUT}")


if __name__ == "__main__":
    main()
