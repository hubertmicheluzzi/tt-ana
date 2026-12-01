#!/usr/bin/env python3
"""TT-Ana Verlaufsgrafik aller Mannschaften (seiten/verlauf.html), v0.01.

Wie in SUAna: je gespieltem Spiel Sieg 2 + Differenz/10, Remis 1, Niederlage Differenz/10, aufsummiert.
Oben je Mannschaft Liga und Spieler (Stammspieler, in Klammern Ersatz). Reines SVG, kein Skript.
Wird von gen_live.py aufgerufen.
"""
import html
from collections import Counter


LINIE = {'w1': '#1976d2', 'w2': '#ef5350', 'v1': '#f57c00', 'v2': '#ab47bc', 'ugaen1': '#00897b'}
EXTRA = ['#26c6da', '#d4e157', '#ff7043', '#8d6e63', '#ec407a', '#7e57c2', '#9ccc65', '#ffa726', '#29b6f6', '#bdbdbd']
PUNKT = {'S': '#3fb950', 'U': '#58a6ff', 'N': '#f85149'}
VERBAND = {'wttv': 'WTTV', 'voeb': 'VÖB', 'oettv': 'ÖTTV'}


def e(t):
    return html.escape(str(t), quote=True)


def wert(a, b):
    return 2 + (a - b) / 10 if a > b else 1 if a == b else (a - b) / 10


def spieler(daten):
    F, c = daten['fokus'], Counter()
    for s in daten['spiele']:
        if F not in (s['heim'], s['gast']) or s['status'] != 'gespielt':
            continue
        seite = 'heim' if s['heim'] == F else 'gast'
        namen = [q['name'] for q in s['aufstellung' + seite.capitalize()]]
        if not namen:
            namen = sorted({q['name'] for p in s['partien'] if p['art'] != 'Doppel' for q in p[seite]})
        c.update(n for n in namen if n and n != '–')
    namen = [n for n, _ in c.most_common()]
    return namen[:3], namen[3:]


def grafik(alle, bewerbe, W=1000, H=520):
    """SVG mit einer Linie je Mannschaft in alle (dict bid -> Daten)."""
    from gen_live import sicht
    reihen, max_dg1 = {}, 0
    for bid, d in alle.items():
        F = d['fokus']
        eigene = [s for s in d['spiele'] if F in (s['heim'], s['gast'])]
        max_dg1 = max([max_dg1] + [s['runde'] for s in eigene if s['durchgang'] == 1])
        gespielt = sorted((sicht(s, F) for s in eigene if s['status'] == 'gespielt' and s['punkteHeim'] is not None),
                          key=lambda g: (g['durchgang'], g['runde']))
        z, pkte = 0.0, [((1, 0), 0.0, None)]
        for g in gespielt:
            z = round(z + wert(g['a'], g['b']), 1)
            x = 'S' if g['a'] > g['b'] else 'U' if g['a'] == g['b'] else 'N'
            pkte.append(((g['durchgang'], g['runde']), z, (x, g)))
        reihen[bid] = pkte
    max_dg2 = max([0] + [s['runde'] for d in alle.values() for s in d['spiele'] if s['durchgang'] == 2])
    slots = max_dg1 + 1 + max_dg2                     # Platz 0 = Start, dazwischen eine Lücke für den Wechsel DG1 -> DG2

    def slot(dg, r):
        return r if dg == 1 else max_dg1 + 1 + r

    werte = [z for p in reihen.values() for _, z, _ in p]
    lo, hi = min(werte + [0]) - 1, max(werte + [0]) + 1
    L, R, T, B = 44, 96, 16, 34
    X = lambda s: L + s * (W - L - R) / slots
    Y = lambda z: T + (hi - z) * (H - T - B) / (hi - lo)
    svg = []
    schritt = 2 if hi - lo <= 24 else 5
    z = int(lo // schritt) * schritt
    while z <= hi:
        svg.append(f'<line x1="{L}" x2="{W - R + 10}" y1="{Y(z):.1f}" y2="{Y(z):.1f}" {'stroke="#6e7681" stroke-dasharray="4 4"' if z == 0 else 'stroke="#21262d"'}/>'
                   f'<text x="{L - 6}" y="{Y(z) + 4:.1f}" fill="#6e7681" font-size="11" text-anchor="end">{z}</text>')
        z += schritt
    if max_dg2:
        xm = X(max_dg1 + 0.5)
        svg.append(f'<line x1="{xm:.1f}" x2="{xm:.1f}" y1="{T}" y2="{H - B}" stroke="#6e7681" stroke-dasharray="3 5"/>'
                   f'<text x="{(L + xm) / 2:.1f}" y="{T + 10}" fill="#6e7681" font-size="11" text-anchor="middle">1. DURCHGANG</text>'
                   f'<text x="{(xm + W - R) / 2:.1f}" y="{T + 10}" fill="#6e7681" font-size="11" text-anchor="middle">2. DURCHGANG</text>')
    for dg, n in ((1, max_dg1), (2, max_dg2)):
        for r in range(1, n + 1):
            if r % 2 or n <= 11:
                svg.append(f'<text x="{X(slot(dg, r)):.1f}" y="{H - 12}" fill="#6e7681" font-size="11" text-anchor="middle">R{r}</text>')
    etiketten = []
    for bid, p in reihen.items():
        k = bewerbe[bid]
        farbe = LINIE.get(bid) or k.get('farbe') or EXTRA[sorted(alle).index(bid) % len(EXTRA)]
        punkte = [(X(0) if i == 0 else X(slot(*s)), Y(z)) for i, (s, z, _) in enumerate(p)]
        svg.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in punkte)}" fill="none" stroke="{farbe}" stroke-width="2.5" stroke-linejoin="round"/>')
        for (x, y), (_, z, info) in zip(punkte[1:], p[1:]):
            erg, g = info
            titel = f'{k["label"]} · DG{g["durchgang"]} R{g["runde"]} · {g["a"]}:{g["b"]} gegen {g["gegner"]}'
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#0d1117" stroke="{PUNKT[erg]}" stroke-width="2"><title>{e(titel)}</title></circle>')
        x, y = punkte[-1]
        etiketten.append([y, x, farbe, f'{k["label"]}: {p[-1][1]:.1f}'])
    etiketten.sort()
    for i in range(1, len(etiketten)):                # Beschriftungen nicht übereinander
        if etiketten[i][0] - etiketten[i - 1][0] < 15:
            etiketten[i][0] = etiketten[i - 1][0] + 15
    for y, x, farbe, text in etiketten:
        svg.append(f'<text x="{x + 8:.1f}" y="{y + 4:.1f}" fill="{farbe}" font-size="13" font-weight="700" paint-order="stroke" stroke="#161b22" stroke-width="4">{e(text)}</text>')

    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Verlauf" style="width:100%;height:auto;background:#161b22;'
            f'border:1px solid #30363d;border-radius:8px">{"".join(svg)}</svg>')


LEGENDE = ('<b style="color:#3fb950;font-weight:normal">● Sieg</b> · <b style="color:#58a6ff;font-weight:normal">● Remis</b> · '
           '<b style="color:#f85149;font-weight:normal">● Niederlage</b> · Maus auf einen Punkt zeigt das Spiel')


def bauen(alle, bewerbe, k_saison):
    kopf = ''
    for bid in alle:
        k = bewerbe[bid]
        stamm, ersatz = spieler(alle[bid])
        farbe = LINIE.get(bid) or k.get('farbe') or EXTRA[sorted(alle).index(bid) % len(EXTRA)]
        liga = k['liga'] if k['typ'] == 'cup' else f'{VERBAND.get(k["verband"], k["verband"].upper())} {k["liga"]}'
        kopf += (f'<div class="team"><span class="kz" style="color:{farbe}">{e(k["label"])}</span><span class="liga">{e(liga)}</span>'
                 f'<span class="wer"><span class="sp" style="color:{farbe}">{e(", ".join(stamm)) or "–"}</span>' +
                 (f' <span class="ers">({e(", ".join(ersatz))})</span>' if ersatz else '') + '</span></div>\n')
    return (SEITE.replace('__SAISON__', e(k_saison['saison'])).replace('__KOPF__', kopf)
            .replace('__SVG__', grafik(alle, bewerbe)).replace('__LEGENDE__', LEGENDE))


SEITE = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>TT-Ana Verlauf</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;margin:0;padding:16px}
main{max-width:1040px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 12px} .unter a{color:inherit}
.kopf{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin-bottom:12px}
.team{padding:3px 0;font-size:14px} .kz{display:inline-block;min-width:96px;white-space:nowrap;margin-right:6px;font-weight:700} .liga{display:inline-block;min-width:240px;color:var(--dim);font-size:12px;letter-spacing:.04em;text-transform:uppercase}
.ers{color:var(--dim)}
svg{width:100%;height:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}
.gitter{stroke:#21262d} .null{stroke:#6e7681;stroke-dasharray:4 4} .trenn{stroke:#6e7681;stroke-dasharray:3 5}
.ax{fill:#6e7681;font-size:11px} .lab{font-size:13px;font-weight:700;paint-order:stroke;stroke:#161b22;stroke-width:4px}
.leg{font-size:12px;color:var(--dim);margin-top:8px} .leg b{font-weight:normal}
@media (max-width:640px){.kz{width:auto;margin-right:8px}.liga{min-width:0}.wer{display:block}.team{padding:5px 0}
 .bild{overflow-x:auto} .bild svg{min-width:720px}}
</style></head>
<body><main>
<h1>TT-Ana · Verlauf</h1>
<p class="unter">Saison __SAISON__ · <a href="index.html">zur Steuerseite</a></p>
<div class="kopf">
__KOPF__</div>
<div class="bild">__SVG__</div>
<p class="leg">__LEGENDE__</p>
</main></body></html>
'''
