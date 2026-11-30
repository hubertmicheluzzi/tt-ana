#!/usr/bin/env python3
"""TT-Ana Cup-Turnierbaum, v0.01: erzeugt cupc_baum.html (PC) und cupc_baum_handy.html aus tt-ana/1.

Grundlage sind die bewährten Seiten des Projekts TT-Cup (Doppel-KO, 16 Startplätze).
Die Seiten bleiben fast unverändert; statt data/*.json nachzuladen, sind die Daten eingebaut.
Auslosung, Kopffarbe und Hervorhebung stehen in konfiguration/<saison>.json beim Cup-Bewerb.
Wird von gen_live.py aufgerufen.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def alt_format(daten, konf, saison):
    """tt-ana/1 -> Format der TT-Cup-Seiten (tt-cup-wttv/1, nur benötigte Felder)."""
    spiele = []
    for s in daten['spiele']:
        y, m, d = s['datum'][:10].split('-')
        einzel = [{'nr': p['nr'], 'art': p['art'],
                   'heim': ' / '.join(q['name'] for q in p['heim']), 'gast': ' / '.join(q['name'] for q in p['gast']),
                   'saetze': p.get('saetze') or '', 'sieger': {'heim': 'H', 'gast': 'G'}.get(p.get('sieger'), '')}
                  for p in s['partien']]
        spiele.append({'gameId': s['id'], 'runde': s['runde'], 'datum': f'{d}.{m}.{y}', 'zeit': s.get('zeit') or '',
                       'heim': s['heim'], 'gast': s['gast'],
                       'gespielt': s['status'] == 'gespielt' and s['punkteHeim'] is not None,
                       'bestaetigt': bool(s.get('bestaetigt')), 'punkteHeim': s['punkteHeim'], 'punkteGast': s['punkteGast'],
                       'einzel': einzel})
    bid = 'c'
    return {
        'data/bewerbe.json': {'saison': saison, 'hervorheben': konf.get('hervorheben', ''),
                              'bewerbe': [{'id': bid, 'name': konf.get('baumName', 'Bewerb C'), 'farbe': konf.get('baumFarbe', '#A6A6A6')}]},
        'data/auslosung.json': {bid: konf['auslosung']},
        f'data/{bid}.json': {'format': 'tt-cup-wttv/1', 'stand': daten.get('stand'), 'spiele': spiele},
    }


def bauen(daten, konf, saison):
    """-> {dateiname: html} oder {} wenn keine Auslosung konfiguriert ist."""
    if not konf.get('auslosung'):
        return {}
    js = json.dumps(alt_format(daten, konf, saison), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    with open(os.path.join(ROOT, 'vorlagen', 'cup_einzel.js'), encoding='utf-8') as f:
        einzel = f.read()
    aus = {}
    for vorlage, ziel in (('cup_baum.html', f'{konf["id"]}_baum.html'), ('cup_baum_handy.html', f'{konf["id"]}_baum_handy.html')):
        with open(os.path.join(ROOT, 'vorlagen', vorlage), encoding='utf-8') as f:
            aus[ziel] = f.read().replace('__CUPDATEN__', js).replace('__EINZEL__', einzel.replace('</', '<\\/'))
    return aus
