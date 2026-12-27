#!/usr/bin/env python3
"""TT-Ana-Generator: baut aus tt-ana/1 je Bewerb eine LIVE-Seite mit 11 Sektionen.

Liest nur:  konfiguration/<saison>.json, daten/<saison>/<bewerb>.json, vorlagen/live.html
Schreibt:   seiten/<bewerb>.html und seiten/index.html (vorläufige Übersicht)

Testmodus (Standard): baut alles im Speicher, zeigt die Kontrollzahlen, schreibt nichts.
Scharf:               --ausfuehren
Ein zweiter Lauf mit denselben Daten ändert nichts (keine Zeitstempel außer dem Datenstand).

Regeln (aus DoebAna übernommen):
- Ergebnisse immer aus Sicht der Fokus-Mannschaft; Positionen aus den Daten, nie aus Heim/Gast.
- Namen so, wie sie in den Daten stehen (bereits gefiltert: Rufname bzw. Vorname).
- Kampflos nur, wenn die Daten es ausdrücklich melden; fehlende Partien = "Einzel ausstehend".
- Tabelle: die zuletzt vom Verband gelieferte; sonst aus allen Ligaspielen berechnet.
"""
import argparse, html, json, math, os, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttana_format import lade_konfiguration, pruefe
import xttv_status, steuerseite, cup_baum, archiv_seite, verlauf_seite, regeln_seite, konfig_seite, uebersicht_seite, analyse_stand

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WTAG = ['Mo.', 'Di.', 'Mi.', 'Do.', 'Fr.', 'Sa.', 'So.']
BADGE = {'S': 'badge-win', 'U': 'badge-draw', 'N': 'badge-loss'}
MPC = {'S': 'win', 'U': 'draw', 'N': 'loss'}
FARBEN = {  # Grundfarbe, helle Schrift
    'blau': ('#1976d2', '#90caf9'), 'orange': ('#f57c00', '#ffcc80'),
    'oettv': ('#00897b', '#80cbc4'), 'cup': ('#8e24aa', '#ce93d8'),
}
SEKTIONEN = [('s01', 'ERG'), ('s02', 'LEIS'), ('s03', 'VERL'), ('s04', 'STAT'), ('s05', 'TAB'), ('s06', 'DEMN'),
             ('s07', 'MTX'), ('s08', 'ANA'), ('s09', 'GEG'), ('s10', 'KEN'), ('s11', 'ARC')]
ZAHL = {1: 'ein', 2: 'zwei', 3: 'drei', 4: 'vier', 5: 'fünf', 6: 'sechs', 7: 'sieben', 8: 'acht', 9: 'neun', 10: 'zehn'}
ORD = {2: 'zweite', 3: 'dritte', 4: 'vierte', 5: 'fünfte', 6: 'sechste', 7: 'siebte', 8: 'achte'}


def e(t):
    return html.escape(str(t if t is not None else '–'), quote=False)


def dmy(iso, kurz=False):
    y, m, d = iso[:10].split('-')
    return f'{d}.{m}.' if kurz else f'{d}.{m}.{y}'


def wtag(iso):
    return WTAG[date.fromisoformat(iso[:10]).weekday()]


def res(a, b):
    return 'S' if a > b else 'U' if a == b else 'N'


def liste(namen):
    namen = list(namen)
    return namen[0] if len(namen) == 1 else ', '.join(namen[:-1]) + ' und ' + namen[-1]


def namen(sp):
    return ' / '.join(p['name'] for p in sp)


def farbe(konf, verband):
    if konf['typ'] == 'cup':
        return FARBEN['cup']
    return FARBEN.get(verband.get('farbschema') or 'oettv', FARBEN['oettv'])


# ------------------------------------------------------------------ Sicht der Fokus-Mannschaft
def sicht(s, F):
    """Spiel aus Sicht von F: dict mit gegner, ha, a (eigen), b (Gegner), partien aus F-Sicht."""
    heim = s['heim'] == F
    seite, gseite = ('heim', 'gast') if heim else ('gast', 'heim')
    partien = []
    for p in s['partien']:
        sa = p.get('saetze')
        if sa and not heim:
            x, y = sa.split(':'); sa = f'{y}:{x}'
        partien.append({'nr': p['nr'], 'art': p['art'], 'wir': namen(p[seite]), 'gegner': namen(p[gseite]),
                        'wir_l': [q['name'] for q in p[seite]], 'saetze': sa or '–',
                        'sieg': None if p.get('sieger') is None else p['sieger'] == seite, 'ersatz': p.get('ersatz')})
    return {'roh': s, 'runde': s['runde'], 'durchgang': s['durchgang'], 'datum': s['datum'], 'zeit': s.get('zeit'),
            'ha': 'H' if heim else 'A', 'gegner': s['gast'] if heim else s['heim'],
            'a': s['punkteHeim'] if heim else s['punkteGast'], 'b': s['punkteGast'] if heim else s['punkteHeim'],
            'gespielt': s['status'] == 'gespielt' and s['punkteHeim'] is not None,
            'status': s['status'], 'bestaetigt': s.get('bestaetigt'), 'platztausch': s.get('platztausch'),
            'kampflos': s.get('kampflos'), 'partien': partien,
            'aufstellung': [q['name'] for q in (s['aufstellungHeim'] if heim else s['aufstellungGast'])]}


def einzel_fehlen(g):
    return g['gespielt'] and not g['partien'] and not g['kampflos']


# ------------------------------------------------------------------ Tabelle
def tabelle_berechnen(daten, punkte, bis_datum=None):
    """Tabelle aus allen gespielten Ligaspielen (ÖTTV-Reihung: Punkte, Spielverhältnis, gew. Spiele, Sätze)."""
    t = {}
    for s in daten['spiele']:
        if s['status'] != 'gespielt' or s['punkteHeim'] is None or (bis_datum and s['datum'] > bis_datum):
            continue
        for seite, a, b in (('heim', s['punkteHeim'], s['punkteGast']), ('gast', s['punkteGast'], s['punkteHeim'])):
            z = t.setdefault(s[seite], {'mannschaft': s[seite], 'spiele': 0, 'siege': 0, 'unentschieden': 0,
                                        'niederlagen': 0, 'sg': 0, 'sv': 0, 'satz_g': 0, 'satz_v': 0, 'punkte': 0})
            z['spiele'] += 1; z['sg'] += a; z['sv'] += b
            x = res(a, b)
            z[{'S': 'siege', 'U': 'unentschieden', 'N': 'niederlagen'}[x]] += 1
            nicht_angetreten = s.get('kampflos') == seite
            z['punkte'] += punkte['nichtAngetreten'] if nicht_angetreten else punkte[{'S': 'sieg', 'U': 'unentschieden', 'N': 'niederlage'}[x]]
            for p in s['partien']:
                if p.get('saetze'):
                    h, g = map(int, p['saetze'].split(':'))
                    z['satz_g'] += h if seite == 'heim' else g
                    z['satz_v'] += g if seite == 'heim' else h
    q = lambda g, v: g / v if v else float('inf') if g else 0
    zeilen = sorted(t.values(), key=lambda z: (-z['punkte'], -q(z['sg'], z['sv']), -z['sg'], -q(z['satz_g'], z['satz_v']), z['mannschaft']))
    for i, z in enumerate(zeilen, 1):
        z['platz'] = i; z['einzel'] = f"{z['sg']}:{z['sv']}"
    return zeilen


def playoff_tabelle(daten, punkte, konf):
    """2. Durchgang als Play-off (2. Bundesliga): Gruppe nach dem Endstand des 1. Durchgangs,
    halbe Punkte aus dem 1. Durchgang (aufgerundet) als Bonus. None, solange es keinen 2. Durchgang gibt."""
    po = konf.get('playoff')
    if not po or not any(s['durchgang'] == 2 for s in daten['spiele']):
        return None
    dg1 = tabelle_berechnen(dict(daten, spiele=[s for s in daten['spiele'] if s['durchgang'] == 1]), punkte)
    platz = {z['mannschaft']: z['platz'] for z in dg1}
    bonus = {z['mannschaft']: math.ceil(z['punkte'] / 2) for z in dg1}
    p_f = platz.get(daten['fokus'])
    gruppe = next((g for g in po['gruppen'] if p_f and g['von'] <= p_f <= g['bis']), po['gruppen'][0])
    teams = [m for m, p in platz.items() if gruppe['von'] <= p <= gruppe['bis']]
    dg2 = tabelle_berechnen(dict(daten, spiele=[s for s in daten['spiele'] if s['durchgang'] == 2 and s['heim'] in teams and s['gast'] in teams]), punkte)
    zeilen = {z['mannschaft']: z for z in dg2}
    for m in teams:
        z = zeilen.setdefault(m, {'mannschaft': m, 'spiele': 0, 'siege': 0, 'unentschieden': 0, 'niederlagen': 0,
                                  'sg': 0, 'sv': 0, 'satz_g': 0, 'satz_v': 0, 'punkte': 0})
        z['bonus'] = bonus.get(m, 0)
        z['punkte'] += z['bonus']
    q = lambda g, v: g / v if v else float('inf') if g else 0
    aus = sorted(zeilen.values(), key=lambda z: (-z['punkte'], -q(z['sg'], z['sv']), -z['sg'], -q(z['satz_g'], z['satz_v']), z['mannschaft']))
    for i, z in enumerate(aus, gruppe['von']):
        z['platz'] = i; z['einzel'] = f"{z['sg']}:{z['sv']}"
    return aus, f"{gruppe['name']}, Punkte inkl. Bonus aus dem 1. Durchgang ({po['bonus']})"


def aktuelle_tabelle(daten, punkte, konf=None):
    po = playoff_tabelle(daten, punkte, konf) if konf else None
    if po:
        return po
    if daten['tabellen']:
        tb = max(daten['tabellen'], key=lambda t: (t['durchgang'], t['nachRunde'], t['datum']))
        return tb['zeilen'], f"Verband, Stand {dmy(tb['datum'])}" if tb['quelle'] == 'xttv' else f"berechnet (TT-Verwaltung), Stand {dmy(tb['datum'])}"
    if all(daten['fokus'] in (s['heim'], s['gast']) for s in daten['spiele']):
        return [], 'Für diesen Stand gibt es keine Tabelle.'
    return tabelle_berechnen(daten, punkte), 'aus allen Ligaspielen berechnet'


# ------------------------------------------------------------------ regelbasierte Texte
def bester_gegner(g):
    st = {}
    for z in g['partien']:
        if z['art'] == 'Einzel' and z['sieg'] is not None:
            v = st.setdefault(z['gegner'], [0, 0]); v[0 if not z['sieg'] else 1] += 1
    if not st:
        return None
    name, (w, l) = max(st.items(), key=lambda kv: (kv[1][0], -kv[1][1]))
    return (name, w, l) if w >= 2 else None


def kommentar(g, verlauf, pts, cnt, rang):
    a, b = g['a'], g['b']; x = res(a, b); heim = g['ha'] == 'H'
    kopf = ('Heim' if heim else 'Auswärts') + {'S': 'sieg', 'U': 'remis', 'N': 'niederlage'}[x]
    gg = ('gegen ' if heim else 'bei ') + g['gegner']
    stand = (f'Nach {len(verlauf)} Spiel{"en" if len(verlauf) > 1 else ""}: {cnt["S"]}S-{cnt["U"]}U-{cnt["N"]}N, '
             f'{pts} Punkt{"" if pts == 1 else "e"}' + (f', Rang {rang}.' if rang else '.'))
    if g['kampflos']:
        wer = 'der Gegner ist' if (g['kampflos'] == 'gast') == heim else 'wir sind'
        return f'{kopf} {a}:{b} {gg}, kampflos: {wer} nicht angetreten. Die Spielerstatistik bleibt unverändert. {stand}'
    if einzel_fehlen(g):
        return f'{kopf} {a}:{b} {gg}. Die Einzelergebnisse sind noch nicht übermittelt; die Auswertung folgt automatisch. {stand}'
    serie = 1
    for vg in reversed(verlauf[:-1]):
        if res(vg['a'], vg['b']) == x: serie += 1
        else: break
    wort = {'S': 'Sieg', 'U': 'Unentschieden', 'N': 'Niederlage'}[x]
    if len(verlauf) == 1:
        zusatz = ' zum Saisonstart'
    elif serie >= 2:
        zusatz = f', {"der" if x == "S" else "das" if x == "U" else "die"} {ORD.get(serie, str(serie) + ".")} {wort} in Folge'
    elif x == 'S':
        zusatz = ' nach zuletzt ' + {'N': 'einer Niederlage', 'U': 'einem Unentschieden'}.get(res(verlauf[-2]['a'], verlauf[-2]['b']), 'einem Sieg')
    else:
        zusatz = ''
    saetze = [f'{kopf} {a}:{b} {gg}{zusatz}.']
    st = {}
    for z in g['partien']:
        if z['art'] == 'Einzel' and z['sieg'] is not None:
            v = st.setdefault(z['wir'], [0, 0]); v[0 if z['sieg'] else 1] += 1
    alle = [p for p, (w, l) in st.items() if l == 0 and w >= 2]
    ohne = [p for p, (w, l) in st.items() if w == 0]
    sonst = [(p, w) for p, (w, l) in st.items() if p not in alle and w > 0]
    if alle:
        saetze.append(f'{liste(alle)} {"gewann" if len(alle) == 1 else "gewannen"} alle Einzel.')
    if sonst:
        anz = lambda w: 'einen Punkt' if w == 1 else f'{ZAHL.get(w, w)} Punkte'
        dz = ' dazu' if alle else ''
        if len({w for p, w in sonst}) == 1:
            w = sonst[0][1]
            saetze.append(f'{sonst[0][0]} holte{dz} {anz(w)}.' if len(sonst) == 1 else f'{liste(p for p, _ in sonst)} holten{dz} je {anz(w)}.')
        else:
            saetze.append(f'Punkte holten{dz} ' + ', '.join(f'{p} {anz(w)}' for p, w in sonst[:-1]) + f' und {sonst[-1][0]} {anz(sonst[-1][1])}.')
    if ohne:
        saetze.append(f'{liste(ohne)} {"blieb" if len(ohne) == 1 else "blieben"} ohne Einzelsieg.')
    for z in [z for z in g['partien'] if z['art'] == 'Doppel'][:2]:
        saetze.append(f'Das Doppel {z["wir"].replace(" / ", "/")} {"gewann" if z["sieg"] else "verlor"} {z["saetze"]}.')
    f_n = sum(1 for z in g['partien'] if z['sieg'] is False and z['saetze'] == '2:3')
    f_s = sum(1 for z in g['partien'] if z['sieg'] and z['saetze'] == '3:2')
    if f_n >= 2:
        saetze.append(f'{ZAHL.get(f_n, f_n).capitalize()} Spiele gingen erst im fünften Satz verloren.')
    elif f_s >= 2:
        saetze.append(f'{ZAHL.get(f_s, f_s).capitalize()} Spiele wurden im fünften Satz gewonnen.')
    bg = bester_gegner(g)
    if bg and bg[2] == 0:
        saetze.append(f'Bei {g["gegner"]} blieb {bg[0]} ungeschlagen.')
    saetze.append(stand)
    return ' '.join(saetze)


def einschaetzung(nx, ng, eig):
    if not ng or not eig:
        return ''
    t = (f'{nx["gegner"]} steht auf Rang {ng["platz"]} mit {ng["punkte"]} Punkten aus {ng["spiele"]} Spielen '
         f'({ng["siege"]}S-{ng["unentschieden"]}U-{ng["niederlagen"]}N, Spielverhältnis {ng["einzel"]}).')
    diff = eig['platz'] - ng['platz']
    if diff >= 3:
        t += ' Ein klar höher platzierter Gegner: ein Punkt wäre ein Erfolg.'
    elif diff <= -3:
        t += f' {eig["mannschaft"]} liegt deutlich besser und geht als Favorit ins Spiel.'
    else:
        t += ' Ein Gegner auf Augenhöhe: das Spiel ist offen.'
    if nx['ha'] == 'H':
        t += ' Heimvorteil.'
    return t


def bemerkung(g):
    if g['kampflos']:
        return 'kampflos'
    if einzel_fehlen(g):
        return 'Einzelergebnisse ausstehend'
    bg = bester_gegner(g)
    if not bg:
        return ''
    return f'{bg[0]} ungeschlagen ({bg[1]} Siege)' if bg[2] == 0 else f'{bg[0]} stärkster Spieler'


def sektion(sid, kopf, inhalt):
    return f'<section id="{sid}" class="section">\n  <div class="sec-header">{kopf}</div>\n{inhalt}\n</section>\n'


def tabelle_html(kopf, zeilen):
    th = ''.join(f'<th{" class=\"c\"" if c else ""}>{t}</th>' for t, c in kopf)
    return f'  <div style="overflow-x:auto"><table>\n    <thead><tr>{th}</tr></thead>\n    <tbody>\n{zeilen}    </tbody>\n  </table></div>'


# ------------------------------------------------------------------ Seite
def bauen(bid, konf, k_saison, daten, vorlage, alle_bewerbe, archiv=None, archiv_stand=None):
    """archiv: Liste (datei, label) für S11; archiv_stand: Text wie 'DG1 R3' wenn die Seite eine Archivseite ist."""
    verband = k_saison['verbaende'][konf['verband']]
    punkte = verband['punkte']
    F = daten['fokus']
    cup = konf['typ'] == 'cup'
    eigene = sorted((sicht(s, F) for s in daten['spiele'] if F in (s['heim'], s['gast'])),
                    key=lambda g: (g['durchgang'], g['datum'], g['runde']))
    gespielt = [g for g in eigene if g['gespielt']]
    kommend = [g for g in eigene if not g['gespielt'] and g['status'] in ('geplant', 'verschoben')]
    liga = f'{verband["name"]} · {konf["liga"]}'
    sysnote = f'{verband["name"]}: Sieg {punkte["sieg"]}, Unentschieden {punkte["unentschieden"]}, Niederlage {punkte["niederlage"]}'

    tab, tab_quelle = ([], '') if cup else aktuelle_tabelle(daten, punkte, konf)
    playoff = bool(tab) and 'bonus' in tab[0]
    anzahl = len(daten['mannschaften']) if playoff else len(tab)
    eig = next((z for z in tab if z['mannschaft'] == F), None)
    rang = eig['platz'] if eig else None

    pts = 0; sp = [0, 0]; cnt = {'S': 0, 'U': 0, 'N': 0}; st = {}; dbl = [0, 0]
    ver = mth = mtb = geg = ''
    verlauf = []
    for g in eigene:
        dg = f'R{g["runde"]}' if cup else f'{g["durchgang"]}.{g["runde"]}'
        pt = ' <span style="font-size:10px;color:var(--text-dim)">(PT)</span>' if g['platztausch'] else ''
        if not g['gespielt']:
            if g['status'] == 'verschoben' or (gespielt and g['datum'] < gespielt[-1]['datum']):
                ver += (f'      <tr><td>{dg}</td><td>{dmy(g["datum"], True)}</td><td>{g["ha"]}</td><td>{e(g["gegner"])}{pt}</td>'
                        f'<td class="c">–</td><td class="c" style="color:var(--text-dim)">{"verschoben" if g["status"] == "verschoben" else "offen"}</td><td class="c num">{pts}</td></tr>\n')
            continue
        a, b = g['a'], g['b']; x = res(a, b)
        pts += punkte['nichtAngetreten'] if g['kampflos'] == ('heim' if g['ha'] == 'H' else 'gast') else punkte[{'S': 'sieg', 'U': 'unentschieden', 'N': 'niederlage'}[x]]
        cnt[x] += 1; sp[0] += a; sp[1] += b
        verlauf.append(g)
        zus = (' <span style="font-size:10px;color:var(--text-dim)">(kl.)</span>' if g['kampflos']
               else ' <span style="font-size:10px;color:var(--text-dim)">(Einzel ausstehend)</span>' if einzel_fehlen(g) else '')
        ub = '' if g['bestaetigt'] else ' <span style="font-size:9px;color:var(--text-dim)">(unbest.)</span>'
        ver += (f'      <tr><td>{dg}</td><td>{dmy(g["datum"], True)}</td><td>{g["ha"]}</td><td>{e(g["gegner"])}{pt}{zus}</td>'
                f'<td class="c"><span class="badge {BADGE[x]}">{a}:{b}</span></td><td class="c {MPC[x]}">{x}{ub}</td><td class="c num">{pts}</td></tr>\n')
        mth += f'<th class="c">{e(g["gegner"])}</th>'
        mtb += f'<td class="c"><span class="badge {BADGE[x]}">{a}:{b}</span></td>'
        geg += (f'      <tr><td>{e(g["gegner"])}</td><td class="c">{dg}</td><td class="c">{g["ha"]}</td>'
                f'<td class="c"><span class="badge {BADGE[x]}">{a}:{b}</span></td>'
                f'<td style="font-size:11px;color:var(--text-muted)">{e(bemerkung(g))}</td></tr>\n')
        for z in g['partien']:
            if z['sieg'] is None:
                continue
            if z['art'] == 'Doppel':
                dbl[0 if z['sieg'] else 1] += 1
                for p in z['wir_l']:
                    st.setdefault(p, [0, 0, 0, 0])[2 if z['sieg'] else 3] += 1
            else:
                st.setdefault(z['wir'], [0, 0, 0, 0])[0 if z['sieg'] else 1] += 1

    T = konf['label']
    teile = []
    letzte = gespielt[-1] if gespielt else None
    rd = (f'Runde {letzte["runde"]}' if cup else f'DG{letzte["durchgang"]} R{letzte["runde"]}') + f' · {dmy(letzte["datum"])}' if letzte else 'vor Saisonbeginn'

    # S01 Ergebnis
    if letzte:
        a, b = letzte['a'], letzte['b']; rr = res(a, b)
        inhalt = f'''  <div class="result-big"><div>
    <div class="result-meta">{"Heim" if letzte["ha"] == "H" else "Auswärts"} · {e(letzte["gegner"])}</div>
    <div style="display:flex;align-items:center;gap:10px;margin-top:4px"><span class="result-score">{a} : {b}</span><span class="badge {BADGE[rr]}">{rr}</span></div>
    <div class="result-meta" style="margin-top:3px">{wtag(letzte["datum"])} {dmy(letzte["datum"])} · {e(letzte["zeit"])} · {"bestätigt" if letzte["bestaetigt"] else "noch nicht bestätigt"}</div>
  </div></div>
  <p class="result-comment auto">{e(kommentar(letzte, verlauf, pts, cnt, rang))}</p>'''
    else:
        inhalt = '  <p class="leer">Noch kein Spiel gespielt.</p>'
    teile.append(sektion('s01', f'{e(T)} · {e(liga)} · {rd}', inhalt))

    # S02 Spielerleistung der letzten Runde
    per = {}
    for z in (letzte or {}).get('partien', []):
        if z['sieg'] is None:
            continue
        for p in (z['wir_l'] if z['art'] == 'Doppel' else [z['wir']]):
            v = per.setdefault(p, {'es': 0, 'en': 0, 'ds': 0, 'dn': 0, 'det': []})
            if z['art'] == 'Doppel':
                v['ds' if z['sieg'] else 'dn'] += 1; v['det'].append(f'(D: {z["saetze"]})')
            else:
                v['es' if z['sieg'] else 'en'] += 1; v['det'].append(f'{z["saetze"]} gg. {e(z["gegner"])}')
    rows = ''.join(f'      <tr><td>{e(p)}</td><td class="c win">{v["es"]}</td><td class="c loss">{v["en"]}</td>'
                   + (f'<td class="c {"win" if v["ds"] else "loss"}">{v["ds"]}:{v["dn"]}</td>' if v['ds'] + v['dn'] else '<td class="c">–</td>')
                   + f'<td style="font-size:11px;color:var(--text-muted)">{" · ".join(v["det"])}</td></tr>\n' for p, v in per.items())
    teile.append(sektion('s02', f'LEIS · Spielerleistung · {rd}',
                         (tabelle_html([('Spieler', 0), ('E-S', 1), ('E-N', 1), ('D', 1), ('Detail', 0)], rows) if rows else '  <p class="leer">Keine Einzelergebnisse.</p>')
                         + '\n  <div class="hinweis">E = Einzel · D = Doppel (Siege:Niederlagen) · Ergebnisse aus Sicht von ' + e(F) + '</div>'))

    # S03 Saisonverlauf
    teile.append(sektion('s03', 'VERL · Saisonverlauf',
                         tabelle_html([('Runde' if cup else 'DG.R', 0), ('Datum', 0), ('H/A', 0), ('Gegner', 0), ('Erg', 1), ('MP', 1), ('P', 1)], ver)
                         + f'\n  <div class="hinweis">Sp {len(gespielt)} · S {cnt["S"]} · U {cnt["U"]} · N {cnt["N"]} · P {pts} · Spielpunkte {sp[0]}:{sp[1]} · {sysnote}</div>'
                         + (f'\n  <div style="margin-top:12px;overflow-x:auto"><div style="min-width:520px">{verlauf_seite.grafik({bid: daten}, {bid: konf}, W=900, H=340)}</div></div>'
                            f'\n  <div class="hinweis">{verlauf_seite.LEGENDE} · <a href="verlauf.html" style="color:inherit">alle Mannschaften</a></div>' if gespielt else '')))

    # S04 Spielerstatistik
    rows = ''
    for p, (es, en, ds, dn) in sorted(st.items(), key=lambda kv: (-(kv[1][0] + kv[1][2]), kv[0])):
        pct = f'{round(100 * es / (es + en))}%' if es + en else '–'
        dc = f'<td class="c win">{ds}</td><td class="c loss">{dn}</td>' if ds + dn else '<td class="c">–</td><td class="c">–</td>'
        rows += (f'      <tr><td>{e(p)}</td><td class="c win">{es}</td><td class="c loss">{en}</td><td class="c">{pct}</td>'
                 f'{dc}<td class="c num">{es + ds}/{es + en + ds + dn}</td></tr>\n')
    teile.append(sektion('s04', 'STAT · Spielerstatistik kumuliert',
                         tabelle_html([('Spieler', 0), ('E-S', 1), ('E-N', 1), ('E-%', 1), ('D-S', 1), ('D-N', 1), ('Ges', 1)], rows)
                         + '\n  <div class="hinweis">Ges = Siege/Spiele (Einzel + Doppel)</div>'))

    # S05 Tabelle
    if cup:
        teile.append(sektion('s05', 'TAB · Cup', f'  <p class="leer">Im Cup gibt es keine Tabelle. Den ganzen Bewerb zeigt der <a href="{bid}_baum.html" style="color:var(--team-hell)">Turnierbaum</a>.</p>' if konf.get('auslosung') else '  <p class="leer">Im Cup gibt es keine Tabelle.</p>'))
    elif not tab:
        teile.append(sektion('s05', f'TAB · {e(liga)}', f'  <p class="leer">{e(tab_quelle)} Der Verband liefert nur den aktuellen Stand; ab jetzt wird er je Runde mitgespeichert.</p>'))
    else:
        tr = ''
        for z in tab:
            cells = (f'<td class="c">{z["spiele"]}</td><td class="c win">{z["siege"]}</td><td class="c">{z["unentschieden"]}</td>'
                     f'<td class="c">{z["niederlagen"]}</td><td class="c">{z["einzel"]}</td>'
                     + (f'<td class="c">{z["bonus"]}</td>' if playoff else ''))
            if z['mannschaft'] == F:
                tr += (f'      <tr class="highlight-row"><td class="c"><span class="pos-badge">{z["platz"]}</span></td>'
                       f'<td><strong>{e(z["mannschaft"])}</strong></td>{cells}<td class="c num"><strong>{z["punkte"]}</strong></td></tr>\n')
            else:
                tr += (f'      <tr><td class="c"><span class="pos-badge{" top3" if z["platz"] <= 3 else ""}">{z["platz"]}</span></td>'
                       f'<td>{e(z["mannschaft"])}</td>{cells}<td class="c num">{z["punkte"]}</td></tr>\n')
        teile.append(sektion('s05', f'TAB · {e(liga)}',
                             tabelle_html([('#', 1), ('Mannschaft', 0), ('Sp', 1), ('S', 1), ('U', 1), ('N', 1), ('Spiele', 1)] + ([('Bonus', 1)] if playoff else []) + [('P', 1)], tr)
                             + f'\n  <div class="hinweis">Tabelle {e(tab_quelle)} · {sysnote}</div>'))

    # S06 Nächstes Spiel
    if kommend:
        nx = kommend[0]
        ng = next((z for z in tab if z['mannschaft'] == nx['gegner']), None)
        info = f'{F} – {nx["gegner"]}' if nx['ha'] == 'H' else f'{nx["gegner"]} – {F}'
        stat = (f'Rang {ng["platz"]} · {ng["spiele"]} Sp · {ng["siege"]}S-{ng["unentschieden"]}U-{ng["niederlagen"]}N · {ng["einzel"]} · {ng["punkte"]} P') if ng else ''
        inhalt = f'''  <div class="next-match">
    <div class="next-match-title">Nächstes Spiel · {f'Runde {nx["runde"]}' if cup else f'DG{nx["durchgang"]} R{nx["runde"]}'}</div>
    <div class="next-match-info">{e(info)}</div>
    <div class="next-match-sub">{wtag(nx["datum"])} {dmy(nx["datum"])} · {e(nx["zeit"])} · {"Heimspiel" if nx["ha"] == "H" else "Auswärtsspiel"}{" · verschoben" if nx["status"] == "verschoben" else ""}</div>
  </div>
  <div style="margin-bottom:8px"><strong style="font-size:13px;color:#e6edf3">{e(nx["gegner"])}</strong><span style="font-size:11px;color:var(--text-dim);margin-left:6px">{stat}</span></div>
  <p class="auto" style="font-size:13px;line-height:1.6">{e(einschaetzung(nx, ng, eig))}</p>'''
    else:
        inhalt = '  <p class="leer">Kein weiteres Spiel geplant.</p>'
    teile.append(sektion('s06', 'DEMN · Nächste Partie & Gegnereinschätzung', inhalt))

    # S07 Ergebnismatrix
    teile.append(sektion('s07', 'MTX · Ergebnismatrix',
                         f'  <div style="overflow-x:auto"><table><thead><tr><th>Team</th>{mth}<th class="c">Σ</th></tr></thead>'
                         f'<tbody><tr><td><strong>{e(F)}</strong></td>{mtb}<td class="c num">{pts} P</td></tr></tbody></table></div>'))

    # S08 Einzelpunkte der letzten Runde
    if letzte and letzte['partien']:
        trs = ''
        for z in letzte['partien']:
            w = z['sieg']
            nr = f'{z["nr"]}{"*" if z["ersatz"] else ""}'
            trs += (f'      <tr><td class="c" style="font-size:11px;color:var(--text-dim)">{e(nr)}</td><td{" class=\"winner\"" if w else ""}>{e(z["wir"])}</td>'
                    f'<td class="c"><span class="badge {"badge-win" if w else "badge-loss" if w is False else "badge-draw"}">{e(z["saetze"])}</span></td>'
                    f'<td{" class=\"winner\"" if w is False else ""}>{e(z["gegner"])}</td><td class="c" style="font-size:11px;color:var(--text-dim)">{"D" if z["art"] == "Doppel" else "E"}</td></tr>\n')
        fehlt = ''
        if letzte['a'] + letzte['b'] > sum(1 for z in letzte['partien'] if z['sieg'] is not None):
            fehlt = ' · nicht alle Partien übermittelt (z. B. w.o.)'
        inhalt = (f'  <div style="font-size:12px;color:var(--text-muted);margin-bottom:8px">{e(F)} – {e(letzte["gegner"])} · <strong>{letzte["a"]}:{letzte["b"]}</strong> · Aufstellung: {e(", ".join(letzte["aufstellung"]) or "–")}</div>\n'
                  + tabelle_html([('Nr', 1), (e(F), 0), ('Ergebnis', 1), (e(letzte['gegner']), 0), ('Art', 1)], trs)
                  + f'\n  <div class="hinweis">Ergebnisse aus Sicht von {e(F)} · * = Ersatzspiel{fehlt}</div>')
    else:
        inhalt = '  <p class="leer">Keine Einzelergebnisse.</p>'
    if archiv_stand is None and os.path.exists(os.path.join(ROOT, 'seiten', f'analyse_{bid}.html')):
        inhalt += f'\n  <div class="hinweis"><a href="analyse_{bid}.html" style="color:inherit">Claude-Analyse der Saison lesen</a></div>'
    teile.append(sektion('s08', f'ANA · Einzelpunkte · {rd}', inhalt))

    # S09 Gegnerprofile
    teile.append(sektion('s09', 'GEG · Gegnerprofile',
                         tabelle_html([('Gegner', 0), ('Runde' if cup else 'DG.R', 1), ('H/A', 1), ('Erg', 1), ('Bemerkung', 0)], geg)))

    # S10 Kennzahlen
    es = sum(v[0] for v in st.values()); en = sum(v[1] for v in st.values())
    plan = len(eigene)
    kontrolle = f' · Kontrolle Tabelle: {eig["einzel"]} / {eig["punkte"]} P' if eig else ''
    teile.append(sektion('s10', 'KEN · Saisonkennzahlen', f'''  <table>
    <thead><tr><th>Kennzahl</th><th class="c">Wert</th><th>Kennzahl</th><th class="c">Wert</th></tr></thead>
    <tbody>
      <tr><td>Spiele gesamt</td><td class="c num">{len(gespielt)}</td><td>Mannschaftspunkte</td><td class="c num">{pts}</td></tr>
      <tr><td>Siege</td><td class="c win">{cnt["S"]}</td><td>Spielpunkte</td><td class="c num">{sp[0]}:{sp[1]}</td></tr>
      <tr><td>Unentschieden</td><td class="c draw">{cnt["U"]}</td><td>Einzel-Gewinnquote</td><td class="c num">{round(100 * es / (es + en)) if es + en else 0}%</td></tr>
      <tr><td>Niederlagen</td><td class="c loss">{cnt["N"]}</td><td>Doppel-Gewinnquote</td><td class="c num">{round(100 * dbl[0] / sum(dbl)) if sum(dbl) else 0}%</td></tr>
      <tr><td>Tabellenplatz</td><td class="c num">{f"{rang}/{anzahl}" if rang else "–"}</td><td>Spiele gespielt</td><td class="c num">{len(gespielt)}/{plan}</td></tr>
    </tbody>
  </table>
  <div class="hinweis">Einzel {es}:{en} · Doppel {dbl[0]}:{dbl[1]}{kontrolle}</div>'''))

    # S11 Archiv
    if archiv:
        links = ' '.join(f'<a href="{d}" class="sec-btn" style="display:inline-block;margin:2px">{e(l)}</a>' for d, l in archiv)
        inhalt = (f'  <p class="leer" style="margin-bottom:6px">Eingefrorener Stand nach jeder Runde. '
                  f'<a href="archiv.html#{bid}" style="color:var(--team-hell)">Alle Archive</a> · <a href="{bid}.html" style="color:var(--team-hell)">LIVE</a></p>\n  <div>{links}</div>')
    else:
        inhalt = '  <p class="leer">Noch keine abgeschlossene Runde im Archiv.</p>'
    teile.append(sektion('s11', 'ARC · Archiv', inhalt))

    grund, hell = farbe(konf, verband)
    knoepfe = ''
    for ob, ok in alle_bewerbe.items():
        fg = farbe(ok, k_saison['verbaende'][ok['verband']])[0]
        knoepfe += (f'    <a href="{ob}.html" class="team-btn btn-team{" aktiv" if ob == bid else ""}" style="--btn-farbe:{fg}">'
                    f'{e(ok["label"])}</a>\n')
    knoepfe += '    <a href="index.html" class="team-btn btn-arc">Übersicht</a>\n'
    seite = (vorlage.replace('__FARBE__', grund).replace('__FARBE_HELL__', hell)
             .replace('__TITEL__', e(f'TT-Ana · {T} · {rd}'))
             .replace('__STAND__', e(f'Datenstand: {dmy(daten["stand"])}'))
             .replace('__TEAMS__', knoepfe)
             .replace('__SEKTIONEN__', ''.join(f'  <a href="#{sid}" class="sec-btn">{k}</a>\n' for sid, k in SEKTIONEN))
             .replace('__INHALT__', ''.join(teile)))
    if archiv_stand:
        seite = seite.replace('<body>\n', '<body>\n' + archiv_banner(f'{T} · Stand nach {archiv_stand}', bid), 1)
    return seite, {'bewerb': bid, 'fokus': F, 'gespielt': len(gespielt), 'punkte': eig['punkte'] if playoff and eig else pts, 'spielpunkte': f'{sp[0]}:{sp[1]}',
                   'rang': rang, 'mannschaften': anzahl, 'tabelle': f'{eig["einzel"]} / {eig["punkte"]} P' if eig else '–',
                   'letzte': rd, 'stand': daten['stand']}


# ------------------------------------------------------------------ Archiv je Runde
def archiv_banner(text, bid):
    return ('<div style="background:#3a2f00;color:#ffd54f;font:600 12px/1.4 Segoe UI,Arial,sans-serif;padding:6px 12px;'
            'border-bottom:1px solid #6b5a00">ARCHIV · ' + e(text) + ' · eingefroren · '
            f'<a href="{bid}.html" style="color:#fff">zur LIVE-Seite</a> · <a href="archiv.html#{bid}" style="color:#fff">Archiv</a></div>\n')


def archiv_runden(daten, konf):
    """Runden der Fokus-Mannschaft, die fertig sind, in Spielfolge."""
    F, cup = daten['fokus'], konf['typ'] == 'cup'
    aus = []
    for s in sorted(daten['spiele'], key=lambda s: (s['durchgang'], s['datum'], s['runde'])):
        if F not in (s['heim'], s['gast']) or s['status'] != 'gespielt' or s['punkteHeim'] is None:
            continue
        # fertig = bestätigt und Einzelspiele da (oder kampflos); ohne Einzelspiele erst nach 14 Tagen (z. B. w.o.)
        alt_genug = (date.today() - date.fromisoformat(s['datum'][:10])).days > 14
        if not s.get('bestaetigt') or not (s['partien'] or s.get('kampflos') or alt_genug):
            continue
        dg, r = s['durchgang'], s['runde']
        aus.append({'dg': dg, 'r': r, 'datum': s['datum'][:10],
                    'datei': f'ar_{konf["id"]}_r{r}.html' if cup else f'ar_{konf["id"]}_{dg}-{r}.html',
                    'label': f'R{r}' if cup else f'{dg}.{r}', 'stand': f'Runde {r}' if cup else f'DG{dg} R{r}'})
    return aus


def schnitt(daten, dg, r, bis):
    """Kopie der Daten 'nach Runde r von Durchgang dg': Spiele späterer Runden ungespielt, spätere Tabellen weg."""
    d = json.loads(json.dumps(daten))
    for s in d['spiele']:
        if (s['durchgang'], s['runde']) > (dg, r):
            s.update(status='geplant', punkteHeim=None, punkteGast=None, partien=[], kampflos=None, bestaetigt=False,
                     aufstellungHeim=[], aufstellungGast=[])
    d['tabellen'] = [t for t in d['tabellen'] if (t['durchgang'], t['nachRunde']) == (dg, r)]   # nur ein Stand genau dieser Runde
    d['stand'] = bis
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--saison', default='2026-27')
    ap.add_argument('--bewerb', action='append')
    ap.add_argument('--ausfuehren', action='store_true')
    a = ap.parse_args()
    bewerbe, k_saison = lade_konfiguration(os.path.join(ROOT, 'konfiguration', f'{a.saison}.json'))
    vorlage = open(os.path.join(ROOT, 'vorlagen', 'live.html'), encoding='utf-8').read()
    vorhanden = {b: k for b, k in bewerbe.items() if os.path.exists(os.path.join(ROOT, 'daten', a.saison, f'{b}.json'))}
    ziel = os.path.join(ROOT, 'seiten')
    infos, seiten, alle, pruef, neu_archiv, archive = {}, {}, {}, {}, {}, {}
    for bid in (a.bewerb or vorhanden):
        with open(os.path.join(ROOT, 'daten', a.saison, f'{bid}.json'), encoding='utf-8') as f:
            daten = alle[bid] = json.load(f)
        pruef[bid] = pruefe(daten, bewerbe[bid])
        # Archiv: vorhandene Seiten bleiben eingefroren, fehlende fertige Runden werden angelegt
        runden = archiv_runden(daten, bewerbe[bid])
        links = []
        for rd in runden:
            if not os.path.exists(os.path.join(ziel, rd['datei'])):
                neu_archiv[rd['datei']] = bauen(bid, bewerbe[bid], k_saison, schnitt(daten, rd['dg'], rd['r'], rd['datum']), vorlage, vorhanden,
                                                archiv=links + [(rd['datei'], rd['label'])], archiv_stand=rd['stand'])[0]
            links.append((rd['datei'], rd['label']))
        archive[bid] = runden
        seiten[bid], infos[bid] = bauen(bid, bewerbe[bid], k_saison, daten, vorlage, vorhanden, archiv=links)
        i = infos[bid]
        print(f'{bid}: {i["gespielt"]} Spiele, {i["punkte"]} P, Spielpunkte {i["spielpunkte"]}, Rang {i["rang"]}/{i["mannschaften"]}'
              f' · Kontrolle Tabelle {i["tabelle"]} · {i["letzte"]}')
    if not a.ausfuehren:
        print(f'Archiv: {len(neu_archiv)} neue Rundenseite(n): {", ".join(sorted(neu_archiv)) or "-"}')
        print('TESTMODUS: nichts geschrieben. Mit --ausfuehren schreiben.')
        return
    os.makedirs(ziel, exist_ok=True)
    geaendert = 0
    dateien = {f'{b}.html': s for b, s in seiten.items()}
    dateien.update(neu_archiv)
    for b in seiten:
        if bewerbe[b]['typ'] == 'cup':
            dateien.update(cup_baum.bauen(alle[b], bewerbe[b], k_saison['saison']))
    if not a.bewerb:
        farben = {b: farbe(bewerbe[b], k_saison['verbaende'][bewerbe[b]['verband']]) for b in infos}
        status_pfad = os.path.join(ROOT, 'daten', 'status', 'macmini.json')
        geraet = None
        if os.path.exists(status_pfad):
            with open(status_pfad, encoding='utf-8') as f:
                geraet = json.load(f)
        xttv = xttv_status.lies(os.path.join(ROOT, 'daten', 'status', 'xttv.json'))
        analysen = {}
        for b in infos:
            st = analyse_stand.lies(os.path.join(ziel, f'analyse_{b}.html'))
            if st:
                analysen[b] = analyse_stand.kurz_datum(st[1])
        dateien['index.html'] = steuerseite.bauen(infos, k_saison, bewerbe, alle, pruef, farben, geraet, analysen, xttv)
        dateien['archiv.html'] = archiv_seite.bauen(archive, k_saison, bewerbe, farben, ziel, analysen)
        dateien['verlauf.html'] = verlauf_seite.bauen(alle, bewerbe, k_saison)
        dateien['regeln.html'] = regeln_seite.bauen(bewerbe, k_saison)
        dateien['konfiguration.html'] = konfig_seite.bauen(bewerbe, k_saison)
        geplant = uebersicht_seite.geplante_aufstellungen(
            os.path.join(ROOT, 'daten', a.saison, 'geplant', 'aufstellungen.json'))
        dateien['uebersicht.html'] = uebersicht_seite.bauen(alle, bewerbe, k_saison, geplant)
        dateien['spieler.html'] = uebersicht_seite.bauen_spieler(alle, bewerbe, k_saison)
    for name, inhalt in dateien.items():
        pfad = os.path.join(ziel, name)
        if not os.path.exists(pfad) or open(pfad, encoding='utf-8').read() != inhalt:
            open(pfad, 'w', encoding='utf-8').write(inhalt); geaendert += 1
    print(f'{geaendert} von {len(dateien)} Seiten geändert')


if __name__ == '__main__':
    main()
