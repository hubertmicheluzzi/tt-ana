#!/usr/bin/env python3
"""TT-Ana Archiv-Übersicht (seiten/archiv.html), v0.01.

Zeigt je Saison und Mannschaft die eingefrorenen Rundenseiten.
- laufende Saison: aus den Runden, die gen_live.py archiviert (ar_<bewerb>_<dg>-<r>.html, Cup ar_<bewerb>_r<r>.html)
- frühere Saisonen: alle Dateien ar<saison>_<team>_<dg>-<r>.html im Ordner seiten (z. B. ar2526_w1_1-3.html)
Wird von gen_live.py aufgerufen.
"""
import analyse_stand
import html, os, re

ALT = re.compile(r'^ar(\d{4})_([a-z0-9]+)_(\d)-(\d+)\.html$')
ALT_TEAMS = {'w1': 'W1', 'w2': 'W2', 'v1': 'V1', 'v2': 'V2'}


def e(t):
    return html.escape(str(t), quote=True)


def dm(iso):
    return f'{iso[8:10]}.{iso[5:7]}.'


def zeile(label, farbe, knoepfe, anker=''):
    return (f'<div class="zeile"{f" id={chr(34)}{anker}{chr(34)}" if anker else ""}><span class="pill" style="--f:{farbe}">{e(label)}</span>'
            f'<div class="runden">{knoepfe or "<span class=leer>noch keine Runde</span>"}</div></div>\n')


def bauen(archive, k_saison, bewerbe, farben, ordner, analysen=None):
    teile = f'<h2>Saison {e(k_saison["saison"])}</h2>\n'
    for bid, runden in archive.items():
        k = bewerbe[bid]
        kn = ''
        for dg in sorted({r['dg'] for r in runden}):
            if k['typ'] != 'cup':
                kn += f'<span class="dg">DG{dg}</span>'
            kn += ''.join(f'<a class="rd" href="{r["datei"]}" title="{e(r["stand"])} · {dm(r["datum"])}">'
                          f'{r["r"]}<small>{dm(r["datum"])}</small></a>' for r in runden if r['dg'] == dg)
        al = ([('analyse_' + bid + '.html', 'aktuell' + (f' ({analysen[bid]})' if analysen[bid] else ''))] if analysen and bid in analysen else []) \
            + analyse_stand.aeltere(ordner, bid)
        if al:
            kn += '<span class="dg">Analysen</span>' + ''.join(f'<a class="an" href="{n}">{e(t)}</a>' for n, t in al)
        teile += zeile(k['label'], farben[bid][0], kn, bid)

    # frühere Saisonen aus den Dateien
    alt = {}
    for name in sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []:
        m = ALT.match(name)
        if m:
            alt.setdefault(m.group(1), {}).setdefault(m.group(2), []).append((int(m.group(3)), int(m.group(4)), name))
    for saison in sorted(alt, reverse=True):
        teile += f'<h2>Saison 20{saison[:2]}/{saison[2:]} <small>übernommen aus SUAna, Namen gekürzt</small></h2>\n'
        for team in sorted(alt[saison], key=lambda t: (list(ALT_TEAMS).index(t) if t in ALT_TEAMS else 99, t)):
            kn = ''
            for dg in sorted({x[0] for x in alt[saison][team]}):
                kn += f'<span class="dg">DG{dg}</span>' + ''.join(
                    f'<a class="rd" href="{n}">{r}</a>' for d, r, n in sorted(alt[saison][team]) if d == dg)
            farbe = '#1976d2' if team.startswith('w') else '#f57c00'
            teile += zeile(ALT_TEAMS.get(team, team.upper()), farbe, kn, f'{team}-{saison}')
    return SEITE.replace('__INHALT__', teile)


SEITE = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>TT-Ana Archiv</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;margin:0;padding:16px}
main{max-width:980px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 8px}
.unter a{color:inherit}
h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#8b949e;border-bottom:1px solid var(--line);padding-bottom:6px;margin:24px 0 10px}
h2 small{text-transform:none;letter-spacing:0;font-weight:normal;color:var(--dim);margin-left:6px}
.zeile{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid #1f2937}
.pill{flex:none;width:58px;text-align:center;border:1px solid var(--f);background:var(--f);color:#fff;border-radius:4px;padding:3px 0;font-size:13px;font-weight:700;white-space:nowrap}
.runden{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.dg{font-size:11px;color:var(--dim);margin:0 2px 0 6px} .dg:first-child{margin-left:0}
.an{display:inline-block;padding:5px 9px;border:1px dashed var(--line);border-radius:6px;color:var(--hell);text-decoration:none;font-size:12px;background:var(--card)}
.rd{display:inline-flex;flex-direction:column;align-items:center;min-width:40px;padding:4px 6px;border:1px solid var(--line);border-radius:6px;color:var(--hell);text-decoration:none;font-weight:700;font-size:13px;background:var(--card)}
.rd small{font-weight:normal;font-size:10px;color:var(--dim)} .rd:hover{border-color:var(--hell)}
.leer{color:var(--dim);font-size:12px}
:target{background:#1c2230}
</style></head>
<body><main>
<h1>TT-Ana · Archiv</h1>
<p class="unter"><a href="index.html">zur Steuerseite</a> · Jede Runde ist so eingefroren, wie sie nach dem Spiel aussah.</p>
__INHALT__</main></body></html>
'''
