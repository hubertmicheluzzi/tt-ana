#!/usr/bin/env python3
"""TT-Ana: neue Saison aus der Konfigurationsseite anlegen, v0.01.

Eingabe: das JSON, das seiten/konfiguration.html beim Bestätigen erzeugt (format tt-ana-setup/1).
Vorlage: die neueste vorhandene konfiguration/<saison>.json (Verbände, Partien, Spielsystem, Play-off).

- Gibt es die Saison noch nicht: schreibt konfiguration/<saison>.json.
- Gibt es sie schon (z. B. Probelauf mit 2026/27): schreibt nur konfiguration/entwurf/<saison>.json
  und vergleicht mit der laufenden Datei. Eine laufende Saison wird nie überschrieben.
- Mit XTTV-Schlüssel (WTTV_API_KEY) wird je Mannschaft mit Liga-Nr. geprüft, ob das Kürzel in der Liga
  vorkommt, und die Mannschafts-Nr. ergänzt (nicht für VÖB, das geht über den Mac mini).

Testmodus (Standard): zeigt nur den Bericht. Scharf: --ausfuehren
Aufruf: python3 tools/konfig_anlegen.py eingabe.json [--ausfuehren] [--offline tests/xml]
"""
import argparse, copy, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEREICHE = {'wttv': ('wttv', 'meisterschaft'), 'cup': ('wttv', 'cup'), 'voeb': ('voeb', 'meisterschaft'), 'oettv': ('oettv', 'meisterschaft'),
            'nachwuchs': ('wttv', 'nachwuchs')}
WERT = {'wttv': 'RC', 'voeb': 'CRS'}
VORLAGE_FELDER = ('partien', 'spielformate', 'spielsystem', 'tabellenreihung', 'saisonstruktur', 'playoff')


def neueste_vorlage():
    dateien = sorted(glob.glob(os.path.join(ROOT, 'konfiguration', '[0-9][0-9][0-9][0-9]-[0-9][0-9].json')))
    with open(dateien[-1], encoding='utf-8') as f:
        return json.load(f), os.path.basename(dateien[-1])


def kennung(name, vergeben):
    basis = re.sub(r'[^a-z0-9]', '', name.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue')) or 'team'
    k, i = basis, 2
    while k in vergeben:
        k, i = f'{basis}{i}', i + 1
    return k


def nummern(text):
    """Liga- und Mannschafts-Nr. aus eingefügten XTTV-Links (lid=, tid=)."""
    lid = re.search(r'[?&]lid=(\d+)', text or '')
    tid = re.search(r'[?&]tid=(\d+)', text or '')
    return (int(lid.group(1)) if lid else None), (int(tid.group(1)) if tid else None)


def mannschaft_in_liga(quelle, bid, lid, kuerzel):
    """(gefunden, teamId, alle Kürzel) aus getLeagueResults."""
    codes = {}
    for g in quelle.xml('getLeagueResults', bewerb=bid, leagueId=lid).iter('game'):
        for s in ('home', 'away'):
            c = (g.findtext(f'team_{s}_code') or g.findtext(f'team_{s}_short_name') or '').strip()
            t = (g.findtext(f'team_{s}_id') or '').strip()
            if c:
                codes[c] = int(t) if t.isdigit() else None
    return kuerzel in codes, codes.get(kuerzel), sorted(codes)


def anlegen(eingabe, quelle=None):
    vorlage, vorlage_name = neueste_vorlage()
    saison = eingabe['saison'].strip()
    if not re.fullmatch(r'20\d\d/\d\d', saison):
        raise ValueError(f'TT-Jahr "{saison}" hat nicht die Form 2027/28')
    fehler, hinweise, bewerbe, vergeben = [], [], [], set()
    teams = eingabe.get('mannschaften', [])
    if not 1 <= len(teams) <= 15:
        fehler.append(f'{len(teams)} Mannschaften: erlaubt sind 1 bis 15')
    if len(teams) < 6:
        hinweise.append(f'nur {len(teams)} Mannschaften (geplant sind mindestens 6)')
    for nr, m in enumerate(teams, 1):
        name = (m.get('name') or '').strip()
        wo = f'Block {nr} ({name or "ohne Name"})'
        if not name:
            fehler.append(f'{wo}: Mannschafts-Name fehlt'); continue
        if m.get('bereich') not in BEREICHE:
            fehler.append(f'{wo}: Bereich fehlt'); continue
        verband, typ = BEREICHE[m['bereich']]
        lid, tid = nummern(m.get('links'))
        lid = m.get('leagueId') or lid
        tid = m.get('teamId') or tid
        b = {'id': kennung(name, vergeben), 'label': name, 'verband': verband, 'typ': typ,
             'liga': (m.get('liga') or '').strip(), 'fokus': (m.get('kuerzel') or '').strip(),
             'verein': (m.get('verein') or 'Union Döbling').strip(),
             'datenweg': m.get('datenweg') if m.get('datenweg') in ('macmini', 'action') else ('macmini' if verband == 'voeb' else 'action'),
             'leagueId': lid, 'teamId': tid}
        vergeben.add(b['id'])
        if not b['liga']:
            fehler.append(f'{wo}: Liga fehlt')
        if not b['fokus']:
            fehler.append(f'{wo}: Kürzel in XTTV fehlt (z. B. DOEB3 oder DÖB 1)')
        if not lid:
            hinweise.append(f'{wo}: noch kein Liga-Link, wartet auf die Auslosung')
        if m.get('farbe'):
            b['farbe'] = m['farbe']
        # Spielsystem usw. aus der Vorlage desselben Bereichs
        muster = (next((v for v in vorlage['bewerbe'] if v['verband'] == verband and v['typ'] == typ), None)
                  or next((v for v in vorlage['bewerbe'] if v['verband'] == verband and v['typ'] == 'meisterschaft'), None))
        for feld in VORLAGE_FELDER:
            if muster and feld in muster:
                b[feld] = copy.deepcopy(muster[feld])
        if 'playoff' in b:
            b['playoff']['leagueIds'] = []
        if typ == 'cup':
            b['auslosung'] = []
            b['auslosungHinweis'] = 'Auslosung nach Veröffentlichung eintragen (16 Startplätze in Reihenfolge)'
        # Spielstärke-Grenzen
        einzel, summe = m.get('einzel') or None, m.get('summe3') or None
        if verband in WERT and typ != 'nachwuchs' and (einzel or summe):
            b['grenzen'] = {'wert': WERT[verband], 'einzel': einzel, 'summe3': summe,
                            'regel': f'{b["liga"]}: ' + ', '.join(x for x in (f'{einzel} {WERT[verband]} je Spieler' if einzel else '',
                                                                               f'{summe} {WERT[verband]} für die 3 Einzelspieler' if summe else '') if x),
                            'stichtag': f'{saison[:4]}-07-01', 'hinweis': 'Wert zu Saisonbeginn zählt das ganze Spieljahr; Doppel zählt nicht'}
        # gegen XTTV prüfen
        if quelle and lid and verband != 'voeb':
            try:
                da, team_id, alle = mannschaft_in_liga(quelle, b['id'], lid, b['fokus'])
                if da:
                    if team_id and not tid:
                        b['teamId'] = team_id
                    hinweise.append(f'{wo}: in XTTV gefunden (Liga {lid}, Mannschaft {b["teamId"]})')
                elif alle:
                    fehler.append(f'{wo}: Kürzel {b["fokus"]} kommt in Liga {lid} nicht vor. Vorhanden: {", ".join(alle)}')
                else:
                    hinweise.append(f'{wo}: Liga {lid} hat noch keine Spiele, Kürzel nicht prüfbar')
            except Exception as ex:
                hinweise.append(f'{wo}: XTTV nicht abfragbar ({type(ex).__name__})')
        bewerbe.append(b)
    jahr = int(saison[:4])
    konf = {'format': vorlage['format'], 'saison': saison,
            'zeitraum': {'von': f'{jahr}-07', 'bis': f'{jahr + 1}-06', 'hinweis': 'MS-Jahr: Ende Juli bis Anfang Juni'},
            'verbaende': copy.deepcopy(vorlage['verbaende']), 'bewerbe': bewerbe,
            'hinweis': f'angelegt über die Konfigurationsseite; Vorlage {vorlage_name}'}
    return konf, fehler, hinweise


def vergleich(neu, alt):
    a = {b['label']: b for b in alt['bewerbe']}
    z = []
    for b in neu['bewerbe']:
        o = a.pop(b['label'], None)
        if not o:
            z.append(f'{b["label"]}: neu'); continue
        diff = [k for k in ('verband', 'typ', 'liga', 'fokus', 'leagueId', 'teamId', 'datenweg') if b.get(k) != o.get(k)]
        diff += [f'grenzen.{k}' for k in ('einzel', 'summe3') if (b.get('grenzen') or {}).get(k) != (o.get('grenzen') or {}).get(k)]
        z.append(f'{b["label"]}: ' + ('gleich wie bisher' if not diff else 'abweichend bei ' + ', '.join(diff)))
    z += [f'{l}: fehlt in der Eingabe' for l in a]
    return z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('eingabe')
    ap.add_argument('--ausfuehren', action='store_true')
    ap.add_argument('--offline')
    ap.add_argument('--bericht', help='Bericht zusätzlich in diese Datei schreiben (Markdown)')
    a = ap.parse_args()
    with open(a.eingabe, encoding='utf-8') as f:
        eingabe = json.load(f)
    quelle = None
    if a.offline or os.environ.get('WTTV_API_KEY'):
        from xttv_abruf import Quelle
        quelle = Quelle(a.offline)
    zeilen = []
    try:
        konf, fehler, hinweise = anlegen(eingabe, quelle)
    except Exception as ex:
        konf, fehler, hinweise = None, [str(ex)], []
    if konf:
        datei = konf['saison'].replace('/', '-') + '.json'
        ziel = os.path.join(ROOT, 'konfiguration', datei)
        laufend = os.path.exists(ziel)
        if laufend:
            with open(ziel, encoding='utf-8') as f:
                alt = json.load(f)
            v = vergleich(konf, alt)
            neue = [b for b in konf['bewerbe'] if b['label'] not in {o['label'] for o in alt['bewerbe']}]
            nur_neue = neue and all(x.endswith(': gleich wie bisher') or x.endswith(': neu') for x in v)
            if nur_neue:
                # Ergänzen: bestehende Mannschaften bleiben exakt wie sie sind, nur neue kommen dazu
                ids = {o['id'] for o in alt['bewerbe']}
                for b in neue:
                    b['id'] = kennung(b['label'], ids); ids.add(b['id'])
                alt['bewerbe'] += neue
                konf = alt
                zeilen.append(f'Saison {konf["saison"]} läuft schon. Ergänzt um {len(neue)} Mannschaft(en): '
                              + ', '.join(b['label'] for b in neue) + '. Die bestehenden bleiben unverändert.')
            else:
                ziel = os.path.join(ROOT, 'konfiguration', 'entwurf', datei)
                zeilen.append(f'Saison {konf["saison"]} gibt es schon. Probelauf: nur Entwurf, die laufende Datei bleibt unverändert.'
                              + (' (Ergänzen geht nur, wenn die bestehenden Mannschaften gleich bleiben.)' if neue else ''))
            zeilen += ['', 'Vergleich mit der laufenden Konfiguration:'] + [f'- {x}' for x in v]
        zeilen += ['', f'{len(konf["bewerbe"])} Mannschaften: ' + ', '.join(b['label'] for b in konf['bewerbe'])]
    if hinweise:
        zeilen += ['', 'Hinweise:'] + [f'- {x}' for x in hinweise]
    if fehler:
        zeilen += ['', 'FEHLER (nichts angelegt):'] + [f'- {x}' for x in fehler]
    elif a.ausfuehren:
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        with open(ziel, 'w', encoding='utf-8') as f:
            json.dump(konf, f, ensure_ascii=False, indent=1); f.write('\n')
        zeilen += ['', f'Geschrieben: {os.path.relpath(ziel, ROOT)}']
    else:
        zeilen += ['', 'TESTMODUS: nichts geschrieben. Mit --ausfuehren schreiben.']
    text = '\n'.join(zeilen).strip() + '\n'
    print(text)
    if a.bericht:
        with open(a.bericht, 'w', encoding='utf-8') as f:
            f.write(text)
    sys.exit(1 if fehler else 0)


if __name__ == '__main__':
    main()
