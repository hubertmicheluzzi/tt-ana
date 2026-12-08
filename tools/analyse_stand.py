"""Stand der Claude-Analysen: welche Runde eine Analyse abdeckt, wann sie fällig ist, ältere Analysen.

Jede Analyse-Seite trägt <meta name="ttana-analyse" content="<runde>|<YYYY-MM-DD HH:MM>">.
<runde> ist z. B. "1-9" (DG1 Runde 9) oder "r3" (Cup Runde 3). Ältere Seiten ohne Marke: nur das Datum
aus "erstellt TT.MM.JJJJ HH:MM".
Fällig ist eine neue Analyse, wenn die letzte fertige Runde der Mannschaft nicht die der Analyse ist
(ohne Marke: wenn die Runde am Tag der Analyse oder später gespielt wurde).
Ältere Analysen liegen als seiten/analyse_<bewerb>_<runde oder datum>.html und werden nie überschrieben.
"""
import os, re
from datetime import date

MARKE = re.compile(r'<meta name="ttana-analyse" content="([^"|]*)\|([^"]*)">')
ERSTELLT = re.compile(r'erstellt (\d\d)\.(\d\d)\.(\d{4}) (\d\d:\d\d)')
ALT = re.compile(r'^analyse_([a-z0-9]+)_(\d+-\d+|r\d+|\d{4}-\d\d-\d\d)\.html$')


def runde_key(r, cup):
    return f'r{r["r"]}' if cup else f'{r["dg"]}-{r["r"]}'


def runde_text(key):
    if not key:
        return ''
    if key.startswith('r'):
        return f'Runde {key[1:]}'
    dg, r = key.split('-')
    return f'DG{dg} R{r}'


def lies(pfad):
    """(runde_key, 'YYYY-MM-DD HH:MM') einer Analyse-Seite, oder None, wenn es sie nicht gibt."""
    if not os.path.exists(pfad):
        return None
    t = open(pfad, encoding='utf-8').read()
    m = MARKE.search(t)
    if m:
        return m.group(1), m.group(2)
    m = ERSTELLT.search(t)
    return ('', f'{m.group(3)}-{m.group(2)}-{m.group(1)} {m.group(4)}') if m else ('', '')


def faellig(info, runden, cup):
    """runden = gen_live.archiv_runden(...). True, wenn eine neue Analyse fällig ist."""
    if not runden:
        return False
    letzte = runden[-1]
    if info is None:
        return True
    key, zeit = info
    if key:
        return key != runde_key(letzte, cup)
    return not zeit or letzte['datum'] >= zeit[:10]


def archiv_name(bid, info):
    key, zeit = info
    return f'analyse_{bid}_{key or zeit[:10] or "alt"}.html'


def kurz_datum(zeit):
    try:
        d = date.fromisoformat(zeit[:10])
        return f'{d.day}.{d.month}.'
    except ValueError:
        return ''


def aeltere(ordner, bid):
    """Ältere Analysen einer Mannschaft: [(datei, beschriftung)], neueste zuerst."""
    aus = []
    for name in os.listdir(ordner) if os.path.isdir(ordner) else []:
        m = ALT.match(name)
        if m and m.group(1) == bid:
            info = lies(os.path.join(ordner, name)) or ('', '')
            text = (f'nach {runde_text(info[0])}' if info[0] else 'Stand') + (f' ({kurz_datum(info[1])})' if info[1] else '')
            aus.append((info[1], name, text))
    return [(n, t) for _, n, t in sorted(aus, reverse=True)]
