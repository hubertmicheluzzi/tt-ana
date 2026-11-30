#!/usr/bin/env python3
"""Übernimmt eingefrorene Archivseiten einer früheren Saison aus SUAna (Repo su9-tt) nach TT-Ana, v0.01.

Namensregel: eigene Spieler mit Rufnamen (Zuordnung aus einer privaten Datei, NICHT im Repo),
Gegner nur mit Anfangsbuchstaben ("S."), Spielorte entfernt. Sonst bleiben die Seiten unverändert.

Testmodus (Standard): zeigt nur, was entstehen würde. Scharf: --ausfuehren schreibt seiten/ar<saison>_<team>_<dg>-<r>.html
Aufruf: python3 tools/archiv_alt.py --quelle <su9-tt/AR/2025> --saison 2526 --rufnamen <privat.json> [--ausfuehren]
privat.json: {"Nachname": "Rufname", ...}; fehlt ein Name, erscheint auch er nur mit Anfangsbuchstaben.
"""
import argparse, glob, html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDNER = {'WTTV': ('w1', 'w2'), 'VÖB': ('v1', 'v2')}
HALBJAHR = {'RAH': 1, 'RAF': 2}
B = r'(?<![A-Za-zÄÖÜäöüß-])'
E = r'(?![a-zäöüß-])'      # Großbuchstabe danach ist erlaubt: alte Seiten kleben manchmal Name und Kürzel zusammen
NAME = re.compile(r'[A-ZÄÖÜ][a-zäöüß]+(?:-[A-ZÄÖÜ][a-zäöüß]+)?')   # Nachname, keine Mannschaftskürzel
MEHR = re.compile(r'[A-ZÄÖÜ][a-zäöüß]+(?:[- ][A-ZÄÖÜ][a-zäöüß]+){0,2}')   # auch "Al Hamwi", "Liu Tieu Phong"
ORT_TEXT = [re.compile(r'(<b>(?:Heim|Auswärts)</b>)\s*·\s*[^<]*'),
            re.compile(r'((?:Heim|Auswärts))\s*·\s*[^<·]*?(?:straße|gasse|Gürtel|platz|weg)\b[^<·]*?(?=\s*<|\s*\d{2}\s)'),
            re.compile(r'\s*\((?:[^()<]*?(?:straße|gasse|Gürtel))\)')]
KEINE_NAMEN = {'Ort', 'Heim', 'Gast', 'Spielort', 'Datum', 'Pos', 'Erg', 'Gegner', 'Freilos', 'Sieg', 'Niederlage', 'Remis',
               'Doppel', 'Einzel', 'Heimsieg', 'Auswärtssieg', 'Heimniederlage', 'Auswärtsniederlage', 'Unentschieden',
               'Auswärts', 'Spielfrei', 'Gesamt', 'Summe', 'Offen', 'Ausstehend', 'Kampflos', 'Endstand'}
WEG_ORT = re.compile(r'<span><b>Ort:</b>\s*(?!(?:H|A|Heim|Auswärts)\s*</span>)[^<]*</span>')
SPIELORT = re.compile(r'(<b>Spielort:</b>\s*(?:Heim|Auswärts))\s*·[^<]*')


def namen_aus(seite):
    """-> (eigene, gegner): Namen aus den Aufstellungszeilen ("SU9: A=… · B=…", "TT143: 1=… · 2=…").
    Gegnernamen können mehrteilig sein ("Al Hamwi"); sie werden als Ganzes gekürzt."""
    eigene, gegner = set(), set()
    for kopf, liste in re.findall(r'<b>([^<:]{2,20}):</b>\s*([^<]*)<', seite):
        kopf = kopf.strip()
        if kopf in KEINE_NAMEN:
            continue
        # angeklebte Teile abtrennen: "C=MicheluzziFJB4: Wurz" / "…Ort: H"
        haupt = re.split(r'(?<=[a-zäöüß)])(?=[A-ZÄÖÜ0-9]{2,8}\d?:)|Ort:', liste)[0]
        for anh in re.findall(r'[A-ZÄÖÜ0-9]{2,8}\d?:\s*([A-ZÄÖÜ][a-zäöüß]+(?: [A-ZÄÖÜ][a-zäöüß]+)*)', liste[len(haupt):]):
            if anh not in KEINE_NAMEN:
                gegner.add(anh)
        eintraege = [re.sub(r'^\w=', '', t.strip()) for t in re.split(r'\s*·\s*', haupt) if t.strip()]
        eintraege = [re.sub(r'\s*\(.*$', '', t).strip() for t in eintraege]
        ziel = eigene if kopf.startswith('SU9') or 'SU9' in kopf else gegner
        ziel.update(t for t in eintraege if MEHR.fullmatch(t) and t not in KEINE_NAMEN)
    # Namen in Spieltabellen (auch Doppel "A/B"), die in keiner Aufstellungszeile stehen
    for zelle in re.findall(r'<td>([^<]{3,60})</td>', seite):
        for t in zelle.split('/'):
            t = re.sub(r'\s*\(.*$', '', t).strip()
            if MEHR.fullmatch(t) and t not in KEINE_NAMEN:
                gegner.add(t)          # eigene werden später wieder abgezogen
    return eigene, gegner


def ersetzen(seite, tabelle):
    """Ersetzt Namen nur im Text und in title-Attributen, nie in Tags, Stil oder Skript."""
    if not tabelle:
        return seite
    muster = re.compile(B + '(' + '|'.join(re.escape(n) for n in sorted(tabelle, key=len, reverse=True)) + ')' + E)
    teile = re.split(r'(<style.*?</style>|<script.*?</script>|<[^>]+>)', seite, flags=re.S)
    for i, t in enumerate(teile):
        if not t:
            continue
        if t.startswith('<style') or t.startswith('<script'):
            continue
        if t.startswith('<'):
            teile[i] = re.sub(r'title="([^"]*)"', lambda m: 'title="' + muster.sub(lambda n: tabelle[n.group(1)], m.group(1)) + '"', t)
        else:
            teile[i] = muster.sub(lambda n: tabelle[n.group(1)], t)
    return ''.join(teile)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quelle', required=True)
    ap.add_argument('--saison', required=True, help='z. B. 2526')
    ap.add_argument('--rufnamen', required=True)
    ap.add_argument('--ausfuehren', action='store_true')
    a = ap.parse_args()
    ruf = json.load(open(a.rufnamen, encoding='utf-8'))
    dateien = []
    for verband, teams in ORDNER.items():
        for team in teams:
            for pfad in glob.glob(os.path.join(a.quelle, verband, team.upper(), 'RA?', 'R*', '*.html')):
                hj, r = pfad.split(os.sep)[-3], int(pfad.split(os.sep)[-2][1:])
                dateien.append((team, HALBJAHR[hj], r, pfad))
    eigene, gegner = set(), set()
    seiten = {}
    for team, dg, r, pfad in dateien:
        s = open(pfad, encoding='utf-8').read()
        e_, g_ = namen_aus(s)
        eigene |= e_; gegner |= g_
        seiten[(team, dg, r)] = s
    gegner -= eigene
    # mehrteilige Gegnernamen kommen in Doppeln auch verkürzt vor ("P./Liu"): erstes Wort ebenfalls kürzen
    gegner |= {n.split(' ')[0] for n in gegner if ' ' in n and len(n.split(' ')[0]) >= 3} - eigene
    tabelle = {n: ruf.get(n) or (n[0] + '.') for n in eigene}
    tabelle.update({n: n[0] + '.' for n in gegner})
    ohne = sorted(n for n in eigene if n not in ruf)
    print(f'{len(seiten)} Seiten, {len(eigene)} eigene Spieler ({len(eigene) - len(ohne)} mit Rufnamen), {len(gegner)} Gegner')
    if ohne:
        print('ohne Rufnamen (nur Anfangsbuchstabe):', len(ohne))
    aus = {}
    for (team, dg, r), s in seiten.items():
        s = WEG_ORT.sub('', s)
        s = SPIELORT.sub(r'\1', s)
        s = ORT_TEXT[0].sub(r'\1', s)
        s = ORT_TEXT[1].sub(r'\1', s)
        s = ORT_TEXT[2].sub('', s)
        s = ersetzen(s, tabelle)
        if 'noindex' not in s:
            s = s.replace('<head>', '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
        banner = ('<div style="background:#3a2f00;color:#ffd54f;font:600 12px/1.4 Segoe UI,Arial,sans-serif;padding:6px 12px;'
                  f'border-bottom:1px solid #6b5a00">ARCHIV · Saison 20{a.saison[:2]}/{a.saison[2:]} · {team.upper()} · DG{dg} R{r} · '
                  'aus SUAna übernommen, Namen gekürzt · <a href="archiv.html" style="color:#fff">Archiv</a> · '
                  '<a href="index.html" style="color:#fff">TT-Ana</a></div>\n')
        s, n = re.subn(r'(<body[^>]*>)', lambda m: m.group(1) + '\n' + banner, s, count=1)
        if not n:
            print('kein <body>:', team, dg, r); sys.exit(1)
        # Kontrolle: kein bekannter Nachname mehr im sichtbaren Text
        rest = [x for x in tabelle if re.search(B + re.escape(x) + E, re.sub(r'<style.*?</style>|<script.*?</script>|<[^>]+>', ' ', s, flags=re.S))]
        if rest:
            print('Name übrig in', team, dg, r, len(rest)); sys.exit(1)
        aus[f'ar{a.saison}_{team}_{dg}-{r}.html'] = s
    if not a.ausfuehren:
        print('TESTMODUS: nichts geschrieben.'); return
    for name, s in aus.items():
        open(os.path.join(ROOT, 'seiten', name), 'w', encoding='utf-8').write(s)
    print(f'Geschrieben: {len(aus)} Seiten')


if __name__ == '__main__':
    main()
