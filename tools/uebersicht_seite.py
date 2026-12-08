#!/usr/bin/env python3
"""TT-Ana Übersicht (seiten/uebersicht.html) und Spieler-Bilanz (seiten/spieler.html), v0.01.

Ersetzt die Startseite von doeb-termine: kommende Spiele aller Mannschaften als farbige Karten,
nach Monaten gruppiert, mit geplanter Aufstellung; darunter die letzten Ergebnisse.
Die Spieler-Bilanz fasst Einzel und Doppel der eigenen Spieler über alle Mannschaften zusammen.
Reines HTML/CSS, kein Skript. Wird von gen_live.py aufgerufen.
"""
import html
import json
import os
from datetime import date, timedelta

MONATE = ['Jänner', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']
TAGE = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
VERBAND = {'wttv': 'WTTV', 'voeb': 'VÖB', 'oettv': 'ÖTTV'}


def e(t):
    return html.escape(str(t), quote=True)


def farbe_von(bid, k, alle):
    from verlauf_seite import LINIE, EXTRA
    return LINIE.get(bid) or k.get('farbe') or EXTRA[sorted(alle).index(bid) % len(EXTRA)]


def liga_text(k):
    return k['liga'] if k['typ'] == 'cup' else f'{VERBAND.get(k["verband"], k["verband"].upper())} {k["liga"]}'


def geplante_aufstellungen(pfad):
    try:
        with open(pfad, encoding='utf-8') as f:
            return json.load(f).get('bewerbe', {})
    except (OSError, ValueError):
        return {}


def spiele_liste(alle, bewerbe, geplant):
    """Alle Spiele der eigenen Mannschaften aus deren Sicht, mit geplanter Aufstellung."""
    from gen_live import sicht
    aus = []
    for bid, d in alle.items():
        F, k = d['fokus'], bewerbe[bid]
        plan = {(g.get('durchgang') or 1, g.get('runde')): g['spieler'] for g in geplant.get(bid, [])}
        for s in d['spiele']:
            if F not in (s['heim'], s['gast']) or not s.get('datum'):
                continue
            g = sicht(s, F)
            g['bid'] = bid
            g['cup'] = k['typ'] == 'cup'
            if not g['gespielt'] and not g['aufstellung']:
                g['aufstellung'] = (plan.get((s['durchgang'], s['runde']))
                                   or (plan.get((1, s['runde'])) if g['cup'] else None) or [])
            aus.append(g)
    return aus


def karte(g, k, farbe):
    d = date.fromisoformat(g['datum'][:10])
    runde = f'Runde {g["runde"]}' if g['cup'] else f'DG{g["durchgang"]} R{g["runde"]}'
    zeit = f' · {g["zeit"]}' if g.get('zeit') else ''
    if g['gespielt']:
        x = 'sieg' if g['a'] > g['b'] else 'remis' if g['a'] == g['b'] else 'nied'
        mitte = f'<div class="erg {x}">{g["a"]}:{g["b"]}</div>'
    else:
        mitte = ''
    spieler = f'<div class="sp">{e(", ".join(g["aufstellung"]))}</div>' if g['aufstellung'] else '<div class="sp leer">Aufstellung offen</div>'
    return (f'<a class="karte" href="{g["bid"]}.html" style="--f:{farbe}"><div class="kz">{e(k["label"])}</div>'
            f'<div class="geg">{e(g["gegner"])}</div>{mitte}{spieler}'
            f'<div class="meta">{TAGE[d.weekday()]} {d.day}.{d.month}.{zeit} ({g["ha"]}) · {runde}</div></a>')


def nach_monat(liste, bewerbe, farben, absteigend=False):
    gruppen = {}
    for g in sorted(liste, key=lambda g: (g['datum'], g.get('zeit') or ''), reverse=absteigend):
        gruppen.setdefault(g['datum'][:7], []).append(g)
    teile = []
    for m, gs in gruppen.items():
        j, mo = int(m[:4]), int(m[5:7])
        teile.append(f'<h3>{MONATE[mo - 1]} {j}</h3><div class="karten">'
                     + ''.join(karte(g, bewerbe[g['bid']], farben[g['bid']]) for g in gs) + '</div>')
    return '\n'.join(teile)


def bauen(alle, bewerbe, k_saison, geplant, heute=None):
    heute = (heute or date.today()).isoformat()
    farben = {bid: farbe_von(bid, bewerbe[bid], alle) for bid in alle}
    liste = spiele_liste(alle, bewerbe, geplant)
    kommend = [g for g in liste if not g['gespielt'] and g['status'] != 'abgesagt' and g['datum'][:10] >= heute]
    vergangen = [g for g in liste if g['gespielt']]
    # je Mannschaft das letzte Ergebnis, dazu alle Ergebnisse der letzten 14 Tage
    letzte_je = {}
    for g in vergangen:
        if g['datum'] > letzte_je.get(g['bid'], {'datum': ''})['datum']:
            letzte_je[g['bid']] = g
    ab = (date.fromisoformat(heute) - timedelta(days=14)).isoformat()
    letzte = [g for g in vergangen if g['datum'][:10] >= ab or letzte_je.get(g['bid']) is g]
    legende = ''.join(f'<span><i style="background:{farben[bid]}"></i><b>{e(bewerbe[bid]["label"])}</b> {e(liga_text(bewerbe[bid]))}</span>'
                      for bid in alle)
    return (SEITE.replace('__SAISON__', e(k_saison['saison'])).replace('__LEGENDE__', legende)
            .replace('__KOMMEND__', nach_monat(kommend, bewerbe, farben) or '<p class="leer">Keine Termine eingetragen.</p>')
            .replace('__VERGANGEN__', nach_monat(letzte, bewerbe, farben, absteigend=True) or '<p class="leer">Noch keine Ergebnisse.</p>'))


# ------------------------------------------------------------------ Spieler-Bilanz
def bilanz(alle, bewerbe):
    from gen_live import sicht
    sp, dp = {}, {}
    for bid, d in alle.items():
        F = d['fokus']
        for s in d['spiele']:
            if F not in (s['heim'], s['gast']) or s['status'] != 'gespielt':
                continue
            g = sicht(s, F)
            for p in g['partien']:
                if p['sieg'] is None:
                    continue
                namen = [n for n in p['wir_l'] if n and n not in ('?', '–')]
                for n in namen:
                    z = sp.setdefault(n, {'name': n, 'teams': [], 'e': [0, 0], 'd': [0, 0], 'spiele': []})
                    if bid not in z['teams']:
                        z['teams'].append(bid)
                    z['e' if p['art'] != 'Doppel' else 'd'][0 if p['sieg'] else 1] += 1
                    z['spiele'].append((s['datum'][:10], bid, g['gegner'], p, ' / '.join(x for x in namen if x != n)))
                if p['art'] == 'Doppel' and len(namen) == 2:
                    key = ' / '.join(sorted(namen))
                    z = dp.setdefault(key, {'name': key, 'teams': [], 's': 0, 'n': 0})
                    if bid not in z['teams']:
                        z['teams'].append(bid)
                    z['s' if p['sieg'] else 'n'] += 1
    return sp, dp


def bauen_spieler(alle, bewerbe, k_saison):
    farben = {bid: farbe_von(bid, bewerbe[bid], alle) for bid in alle}
    chip = lambda bid: f'<span class="chip" style="background:{farben[bid]}">{e(bewerbe[bid]["label"])}</span>'
    sp, dp = bilanz(alle, bewerbe)
    zeilen = []
    for z in sorted(sp.values(), key=lambda z: (-(z['e'][0] + z['d'][0]), z['e'][1] + z['d'][1], z['name'])):
        es, en = z['e']; ds, dn = z['d']
        quote = round(100 * es / (es + en)) if es + en else None
        details = ''.join(
            f'<tr><td>{dt[8:10]}.{dt[5:7]}.</td><td>{chip(bid)}</td><td>{e(geg)}</td>'
            f'<td>{"Doppel" if p["art"] == "Doppel" else "Einzel"}: {e(p["gegner"])}{" (mit " + e(mit) + ")" if mit else ""}</td>'
            f'<td class="c {"s" if p["sieg"] else "n"}">{e(p["saetze"])}</td></tr>'
            for dt, bid, geg, p, mit in sorted(z['spiele'], key=lambda x: x[0], reverse=True))
        zeilen.append(
            f'<details><summary><span class="name">{e(z["name"])}</span><span class="chips">{"".join(chip(b) for b in z["teams"])}</span>'
            f'<span class="z"><b>{es}:{en}</b><small>Einzel</small></span><span class="z"><b>{ds}:{dn}</b><small>Doppel</small></span>'
            f'<span class="z"><b>{f"{quote} %" if quote is not None else "–"}</b><small>Einzel-Quote</small></span>'
            f'<span class="balken"><i style="width:{quote or 0}%"></i></span></summary>'
            f'<table>{details}</table></details>')
    doppel = ''.join(
        f'<tr><td>{e(z["name"])}</td><td>{"".join(chip(b) for b in z["teams"])}</td><td class="c"><b>{z["s"]}:{z["n"]}</b></td></tr>'
        for z in sorted(dp.values(), key=lambda z: (-z['s'], z['n'], z['name'])))
    return (SPIELER.replace('__SAISON__', e(k_saison['saison'])).replace('__SPIELER__', '\n'.join(zeilen) or '<p class="leer">Noch keine Spiele.</p>')
            .replace('__DOPPEL__', f'<table class="dp"><thead><tr><th>Paar</th><th>Mannschaft</th><th class="c">S:N</th></tr></thead><tbody>{doppel}</tbody></table>'))


KOPF = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>__TITEL__</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#8b949e;--sieg:#3fb950;--nied:#f85149;--remis:#58a6ff}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;margin:0;padding:16px}
main{max-width:1040px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 12px} .unter a{color:inherit}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--hell);margin:0 0 4px}
h3{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);margin:16px 0 8px;padding-bottom:4px;border-bottom:1px solid var(--line)}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:12px 0}
.leer{color:var(--dim);font-size:13px}
'''

SEITE = KOPF.replace('__TITEL__', 'TT-Ana Übersicht') + '''.legende{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--dim)}
.legende span{display:inline-flex;align-items:center;gap:6px} .legende i{width:11px;height:11px;border-radius:3px;display:inline-block} .legende b{color:var(--hell)}
.karten{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.karte{display:flex;flex-direction:column;gap:3px;background:var(--f);color:#fff;text-decoration:none;border-radius:10px;padding:10px 12px;min-height:96px;box-shadow:0 1px 3px rgba(0,0,0,.4);text-shadow:0 1px 2px rgba(0,0,0,.45)}
.karte .kz{font-size:12px;font-weight:700;opacity:.85} .karte .geg{font-size:18px;font-weight:800;line-height:1.15}
.karte .sp{font-size:12.5px;font-weight:600} .karte .sp.leer{color:inherit;opacity:.8;font-weight:400;font-style:italic}
.karte .meta{font-size:12px;opacity:.9;margin-top:auto;padding-top:4px}
.karte .erg{font-size:20px;font-weight:800;padding:1px 8px;border-radius:6px;background:rgba(0,0,0,.28);align-self:flex-start}
.erg.sieg{color:#b9f6c6} .erg.nied{color:#ffc9bf} .erg.remis{color:#ffe9a8}
@media (max-width:900px){.karten{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:640px){.karten{grid-template-columns:repeat(2,minmax(0,1fr))}.karte .geg{font-size:16px}section{padding:10px}}
</style></head>
<body><main>
<h1>TT-Ana · Übersicht</h1>
<p class="unter">Saison __SAISON__ · <a href="index.html">Steuerseite</a> · <a href="spieler.html">Spieler-Bilanz</a> · Aufstellungen aus der TT-Verwaltung · eine Karte führt zur LIVE-Seite</p>
<section><div class="legende">__LEGENDE__</div></section>
<section><h2>Kommende Spiele</h2>
__KOMMEND__
</section>
<section><h2>Letzte Ergebnisse</h2>
__VERGANGEN__
</section>
</main></body></html>
'''

SPIELER = KOPF.replace('__TITEL__', 'TT-Ana Spieler-Bilanz') + '''details{border-bottom:1px solid var(--line)} details:last-child{border-bottom:none}
summary{display:grid;grid-template-columns:minmax(90px,1.2fr) 2fr repeat(3,72px);gap:4px 10px;align-items:center;padding:8px 2px;cursor:pointer;list-style:none}
summary::-webkit-details-marker{display:none}
.name{font-weight:800;font-size:15px;color:var(--hell)} .chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{color:#fff;border-radius:5px;padding:1px 6px;font-size:11px;font-weight:700;white-space:nowrap}
.z{text-align:right} .z b{display:block;font-size:14px;color:var(--hell)} .z small{font-size:10px;color:var(--dim);text-transform:uppercase;letter-spacing:.04em}
.balken{grid-column:1 / -1;height:4px;border-radius:2px;background:#5c2b2b;overflow:hidden} .balken i{display:block;height:100%;background:var(--sieg)}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:4px 0 10px} td,th{padding:4px 6px;border-bottom:1px solid #21262d;text-align:left}
th{font-size:11px;color:var(--dim);font-weight:600} .c{text-align:center} td.s{color:var(--sieg);font-weight:700} td.n{color:var(--nied);font-weight:700}
@media (max-width:640px){summary{grid-template-columns:1fr repeat(3,58px)}.chips{grid-column:1 / -1;order:5}td,th{padding:4px 3px}}
</style></head>
<body><main>
<h1>TT-Ana · Spieler-Bilanz</h1>
<p class="unter">Saison __SAISON__ · <a href="uebersicht.html">Übersicht</a> · <a href="index.html">Steuerseite</a> · Einzel und Doppel über alle Mannschaften; ein Klick auf einen Namen zeigt die Spiele. Gleicher Vorname gilt als derselbe Spieler.</p>
<section><h2>Spieler</h2>
__SPIELER__
</section>
<section><h2>Doppelpaare</h2>
__DOPPEL__
</section>
</main></body></html>
'''
