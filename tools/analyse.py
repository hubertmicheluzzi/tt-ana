#!/usr/bin/env python3
"""TT-Ana Claude-Analyse je Mannschaft (seiten/analyse_<bewerb>.html), v0.01.

Läuft über die GitHub Action "Claude-Analyse" (Knopf "Run workflow", Mannschaft auswählen).
Schickt eine kompakte Zusammenfassung der Saisondaten an Claude und baut daraus eine Seite.

Datenschutz: es gehen nur die Daten raus, die auch auf den öffentlichen Seiten stehen
(Rufnamen/gekürzte Namen, Ergebnisse, Tabelle). Keine xttvId, keine Spielorte, keine Notizen.

Testmodus (Standard): zeigt nur, was an Claude ginge, und schätzt die Kosten. Kein Schlüssel nötig.
Scharf:               --ausfuehren   (braucht ANTHROPIC_API_KEY, kommt aus dem GitHub Secret)
"""
import argparse, html, json, os, re, sys
from collections import defaultdict
from itertools import combinations
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttana_format import lade_konfiguration
from gen_live import sicht, aktuelle_tabelle, res, farbe, archiv_runden
import analyse_stand
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELL = 'claude-opus-5-5'
EFFORT = 'medium'
MAX_TOKENS = 16000
PREIS_EIN, PREIS_AUS = 4.0, 20.0          # Dollar je Million Token (Claude Opus 5.5)
ACTIONS_URL = 'https://github.com/hubertmicheluzzi/tt-ana/actions/workflows/analyse.yml'

SYSTEM = """Du bist ein erfahrener Tischtennis-Trainer und Mannschaftsführer in Wien und schreibst für die eigene Mannschaft eine Saisonanalyse.
Schreib auf Deutsch (österreichisch, locker, aber sachlich), direkt an die Mannschaft gerichtet.

Regeln:
- Verwende nur die Daten aus der Nachricht. Erfinde keine Ergebnisse, Namen oder Zahlen. Wenn etwas fehlt, sag es kurz.
- Nenne Spielerinnen und Spieler nur mit den Namen, die in den Daten stehen. Keine Nachnamen ergänzen.
- Keine Spielorte, keine Uhrzeiten von Trainings, nichts Privates.
- Rechne nach, bevor du Zahlen nennst (Bilanzen, Punkte, Abstände in der Tabelle).
- Halte die Spielstärke-Grenzen ein (Abschnitt SPIELSTÄRKE in den Daten): schlag nur Aufstellungen vor, die dort als erlaubt gelten.
  Wer über der Einzelgrenze liegt, darf in dieser Mannschaft nicht spielen. Bei einer Summengrenze zählen die drei Einzelspieler, das Doppel zählt nicht.
  Weise auf Spieler hin, die knapp an einer Grenze liegen.
- Abschnitt DURCHGANG/KLASSE in den Daten: Ist unser Durchgang abgeschlossen, enthält "Form und Tabelle" ein ausdrückliches Fazit
  zum Durchgang (Bilanz S-U-N und Punkte, Platz, Vergleich mit dem Saisonziel, falls eines in den Daten steht; sonst mit dem,
  was nach der Tabelle realistisch ist) und sagt klar, ob die Tabelle schon endgültig ist oder noch Spiele anderer Mannschaften fehlen.
  Eine spielfreie Runde ist kein fehlendes Spiel.

Aufbau (genau diese Überschriften, jeweils mit "## " am Zeilenanfang):
## Kurzfazit
## Form und Tabelle
## Spielerinnen und Spieler
## Doppel
## Nächster Gegner
## Aufstellung und Spielstärke
## Tipps für die nächsten Runden

Format: nur einfacher Text. Überschriften mit "## ", Aufzählungen mit "- ", Hervorhebung mit **fett**. Keine Tabellen, kein HTML, keine Links.
Länge: insgesamt etwa 500 bis 800 Wörter."""


# ------------------------------------------------------------------ Daten kompakt zusammenfassen
def bilanzen(daten):
    """Einzel- und Doppelbilanz je Mannschaft und Name aus allen Partien."""
    b = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for s in daten['spiele']:
        if s['status'] != 'gespielt':
            continue
        for p in s['partien']:
            if p.get('sieger') not in ('heim', 'gast'):
                continue
            for seite in ('heim', 'gast'):
                namen = [q['name'] for q in p[seite] if q.get('name')]
                if not namen:
                    continue
                schluessel = ' / '.join(namen) if p['art'] == 'Doppel' else namen[0]
                schluessel = ('D ' if p['art'] == 'Doppel' else '') + schluessel
                b[s[seite]][schluessel][0 if p['sieger'] == seite else 1] += 1
    return b


def bilanz_text(eintraege):
    z = sorted(eintraege.items(), key=lambda x: (x[0].startswith('D '), -(x[1][0] + x[1][1]), -x[1][0]))
    return ', '.join(f'{n} {s}:{n_}' for n, (s, n_) in z) or '–'


def zusammenfassung(bid, konf, k_saison, daten, heute):
    F = daten['fokus']
    verband = k_saison['verbaende'][konf['verband']]
    pk = verband['punkte']
    z = [f'Mannschaft: {F} ({konf["label"]}), Saison {k_saison["saison"]}',
         f'Bewerb: {konf.get("liga") or konf["label"]}, Verband {verband["name"]}, Typ {konf["typ"]}',
         f'Punkteregel: Sieg {pk["sieg"]}, Unentschieden {pk["unentschieden"]}, Niederlage {pk["niederlage"]}',
         f'Datenstand: {daten.get("stand", "")[:10]}, heute {heute}', '']

    if konf['typ'] == 'cup':
        nl = sum(1 for s in daten['spiele'] if F in (s['heim'], s['gast']) and s['status'] == 'gespielt' and s['punkteHeim'] is not None
                 and res(*((s['punkteHeim'], s['punkteGast']) if s['heim'] == F else (s['punkteGast'], s['punkteHeim']))) == 'N')
        z.append('MODUS: Doppel-K.O. Nach der ersten Niederlage geht es auf der Verliererseite ("roter Weg") weiter, '
                 'nach der zweiten Niederlage ist man ausgeschieden.')
        z.append(f'Unsere Niederlagen bisher: {nl}' + (' -> wir sind auf dem roten Weg, die nächste Niederlage bedeutet das Aus' if nl == 1 else ''))
        z.append('')
    if konf.get('playoff'):
        po = konf['playoff']
        z.append('MODUS: Im 2. Durchgang wird die Liga geteilt: ' + ', '.join(f'Plätze {g["von"]}-{g["bis"]} {g["name"]}' for g in po['gruppen'])
                 + f'. Bonus: {po["bonus"]}. Danach jeder gegen jeden in der eigenen Gruppe.')
        z.append('')
    if konf['typ'] != 'cup':
        zeilen, quelle = aktuelle_tabelle(daten, pk, konf)
        z.extend(durchgang_text(konf, daten, zeilen))
        z.append(f'TABELLE ({quelle}): Platz Mannschaft Spiele S-U-N Spielpunkte Punkte')
        for t in zeilen:
            z.append(f'{t["platz"]}. {t["mannschaft"]} {t["spiele"]} {t["siege"]}-{t["unentschieden"]}-{t["niederlagen"]} '
                     f'{t.get("einzel", "")} {t["punkte"]}{"  <- wir" if t["mannschaft"] == F else ""}')
        z.append('')

    eigene = sorted((sicht(s, F) for s in daten['spiele'] if F in (s['heim'], s['gast'])),
                    key=lambda g: (g['datum'], g['runde']))
    z.append(f'UNSERE SPIELE ({F}):')
    for g in eigene:
        kopf = f'DG{g["durchgang"]} R{g["runde"]} {g["datum"]} {"Heim" if g["ha"] == "H" else "Auswärts"} gegen {g["gegner"]}'
        if not g['gespielt']:
            z.append(f'- {kopf}: noch offen ({g["status"]})')
            continue
        x = {'S': 'Sieg', 'U': 'Unentschieden', 'N': 'Niederlage'}[res(g['a'], g['b'])]
        kl = f', kampflos ({g["kampflos"]})' if g['kampflos'] else ''
        z.append(f'- {kopf}: {g["a"]}:{g["b"]} {x}{kl}; Aufstellung: {", ".join(g["aufstellung"]) or "–"}')
        for p in g['partien']:
            erg = 'gewonnen' if p['sieg'] else 'verloren' if p['sieg'] is False else 'offen'
            z.append(f'    {p["nr"]} {p["art"]}: {p["wir"]} – {p["gegner"]} {p["saetze"]} {erg}{" (Ersatz)" if p["ersatz"] else ""}')
    z.append('')

    z.append(spielstaerke_text(konf, daten, k_saison['saison'].replace('/', '-')))
    alle_b = bilanzen(daten)
    z.append(f'UNSERE BILANZEN (gewonnen:verloren, D = Doppel): {bilanz_text(alle_b.get(F, {}))}')
    z.append('')

    # nächster Gegner: Ergebnisse und Bilanzen dieses Gegners
    offen = [g for g in eigene if not g['gespielt'] and g['status'] != 'abgesagt']
    if offen:
        n = offen[0]
        G = n['gegner']
        z.append(f'NÄCHSTES SPIEL: DG{n["durchgang"]} R{n["runde"]} {n["datum"]} {"Heim" if n["ha"] == "H" else "Auswärts"} gegen {G}')
        frueher = [g for g in eigene if g['gespielt'] and g['gegner'] == G]
        for g in frueher:
            z.append(f'  Bisher gegen {G}: {g["datum"]} {g["a"]}:{g["b"]}')
        z.append(f'  Ergebnisse von {G}:')
        for s in sorted(daten['spiele'], key=lambda s: s['datum']):
            if G in (s['heim'], s['gast']) and s['status'] == 'gespielt' and s['punkteHeim'] is not None:
                gs = sicht(s, G)
                z.append(f'    {gs["datum"]} gegen {gs["gegner"]} {gs["a"]}:{gs["b"]}; Aufstellung: {", ".join(gs["aufstellung"]) or "–"}')
        z.append(f'  Bilanzen von {G}: {bilanz_text(alle_b.get(G, {}))}')
        z.append('')
        if len(offen) > 1:
            z.append('WEITERE OFFENE SPIELE: ' + '; '.join(f'{g["datum"]} gegen {g["gegner"]}' for g in offen[1:6]))
            z.append('')

    # alle anderen Ergebnisse kurz (Stärke der Gegner)
    z.append('ALLE ERGEBNISSE DES BEWERBS (Datum Heim – Gast Ergebnis):')
    for s in sorted(daten['spiele'], key=lambda s: (s['datum'], s['heim'])):
        if s['status'] == 'gespielt' and s['punkteHeim'] is not None and F not in (s['heim'], s['gast']):
            z.append(f'{s["datum"]} {s["heim"]} – {s["gast"]} {s["punkteHeim"]}:{s["punkteGast"]}')
    return '\n'.join(z) + '\n'


def durchgang_text(konf, daten, zeilen):
    """Zeilen DURCHGANG und KLASSE: ist unser Durchgang fertig (mit Spielfrei-Runde), wie weit ist die ganze Klasse,
    ist die Tabelle vorläufig oder endgültig. Für alle Ligen (nicht Cup); bei Play-off nur im 1. Durchgang."""
    F = daten['fokus']
    teams = {t['mannschaft'] for t in zeilen} or {x for s in daten['spiele'] for x in (s['heim'], s['gast'])}
    n = len(teams)
    if n < 2:
        return []
    gespielt = lambda s: s['status'] == 'gespielt' and s['punkteHeim'] is not None
    eigene = [s for s in daten['spiele'] if F in (s['heim'], s['gast'])]
    eg = [s for s in eigene if gespielt(s)]
    dg = max((s['durchgang'] for s in eg), default=1)
    if konf.get('playoff') and dg > 1:
        return []                                              # 2. Durchgang in Gruppen, eigene Logik
    pro_team, pro_dg = n - 1, n * (n - 1) // 2
    runden_dg = n if n % 2 else n - 1                          # ungerade Mannschaftszahl: jede Runde hat eine Mannschaft frei
    runden_dg = max([runden_dg] + [s['runde'] for s in daten['spiele'] if s['durchgang'] == dg])
    im_dg = [s for s in eigene if s['durchgang'] == dg]
    fertig = [s for s in im_dg if gespielt(s)]
    offen = [s for s in im_dg if not gespielt(s) and s['status'] != 'abgesagt']
    frei = sorted(set(range(1, runden_dg + 1)) - {s['runde'] for s in im_dg})
    frei_t = (', ' + ', '.join(f'R{r}' for r in frei) + ' spielfrei') if frei else ''
    unbest = sorted(s['runde'] for s in fertig if not s.get('bestaetigt'))
    unbest_t = ('; Ergebnis ' + ', '.join(f'R{r}' for r in unbest) + ' noch nicht bestätigt') if unbest else ''
    if len(fertig) >= pro_team and not offen:
        zeile = f'DURCHGANG: {dg}. Durchgang für {F} abgeschlossen ({len(fertig)} von {pro_team} Spielen{frei_t}{unbest_t}).'
    else:
        zeile = (f'DURCHGANG: {dg}. Durchgang für {F} läuft ({len(fertig)} von {pro_team} Spielen gespielt{frei_t}{unbest_t}'
                 + (f', offen: {", ".join(f"R{s["runde"]}" for s in sorted(offen, key=lambda s: s["runde"]))}' if offen else '') + ').')
    z = [zeile]

    # Klasse: alle Spiele da (WTTV) -> direkt zählen; nur eigene Spiele (VÖB) -> aus der Spalte "spiele" der Tabelle
    alle_da = any(F not in (s['heim'], s['gast']) for s in daten['spiele'])
    if alle_da:
        k = sum(1 for s in daten['spiele'] if s['durchgang'] == dg and gespielt(s))
    elif zeilen:
        summe = sum(t['spiele'] for t in zeilen) // 2
        k = summe - pro_dg * (dg - 1)                          # frühere Durchgänge gelten als vollständig
        if dg > 1 and summe < pro_dg * (dg - 1):
            k = None
    else:
        k = None
    ende = 'Endstand Hinrunde' if dg == 1 else f'Endstand {dg}. Durchgang'
    if k is None:
        z.append(f'KLASSE: Stand des {dg}. Durchgangs der ganzen Klasse unbekannt (keine Tabelle), Tabelle als vorläufig behandeln.')
    elif k >= pro_dg:
        z.append(f'KLASSE: {dg}. Durchgang vollständig ({pro_dg} von {pro_dg} Spielen, {n} Mannschaften), Tabelle = {ende}.')
    else:
        z.append(f'KLASSE: {dg}. Durchgang zu {k} von {pro_dg} Spielen gespielt ({n} Mannschaften; noch offen: {pro_dg - k} '
                 f'Spiel{"" if pro_dg - k == 1 else "e"}, Tabelle vorläufig).')
    if zeilen:
        wir = next((t for t in zeilen if t['mannschaft'] == F), None)
        if wir and wir['spiele'] < len([s for s in eg if s['durchgang'] <= dg]):
            z.append(f'HINWEIS: Die Tabelle enthält erst {wir["spiele"]} unserer {len(eg)} gespielten Spiele (Verbandstabelle noch nicht nachgezogen).')
    z.append('')
    return z


def einzelspieler(s, seite):
    return sorted({q['name'] for p in s['partien'] if p['art'] == 'Einzel' for q in p[seite] if q.get('name')})


def spielstaerke_text(konf, daten, saison):
    g = konf.get('grenzen')
    pfad = os.path.join(ROOT, 'konfiguration', f'spielstaerke_{saison}.json')
    if not g or not os.path.exists(pfad):
        return ''
    with open(pfad, encoding='utf-8') as fh:
        st = json.load(fh)
    werte, art = st.get(g['wert'].lower(), {}), g['wert']
    F = daten['fokus']
    z = [f'SPIELSTÄRKE ({art}, Stand {st["stichtag"]}, gilt das ganze Spieljahr): {g["regel"]}',
         f'  Einzelgrenze: {g["einzel"] or "keine"} · Summe der 3 Einzelspieler: {g["summe3"] or "keine"} · Doppel zählt nicht']
    pool = []
    for s in daten['spiele']:
        if F in (s['heim'], s['gast']):
            seite = 'heim' if s['heim'] == F else 'gast'
            for n in einzelspieler(s, seite) + [q['name'] for q in s['aufstellung' + seite.capitalize()]]:
                if n and n != '–' and n not in pool:
                    pool.append(n)
    pool.sort(key=lambda n: -werte.get(n, 0))
    for n in pool:
        w = werte.get(n)
        if w is None:
            z.append(f'  {n}: kein {art}-Wert (hatte zu Saisonbeginn noch keine Spiele), für die Grenze nicht relevant')
            continue
        frei = None if not g['einzel'] else g['einzel'] - w
        lage = '' if frei is None else ' -> NICHT einsetzbar (über der Einzelgrenze)' if frei < 0 else f', {frei} unter der Grenze' + (' (knapp)' if frei < 50 * (1 if art == 'RC' else 20) else '')
        z.append(f'  {n}: {w}{lage}')
    if g['summe3']:
        ok = [n for n in pool if n in werte and (not g['einzel'] or werte[n] <= g['einzel'])]
        kombis = sorted(combinations(ok, 3), key=lambda c: -sum(werte[n] for n in c))
        verboten = [c for c in kombis if sum(werte[n] for n in c) > g['summe3']]
        z.append(f'  Dreier-Kombinationen über {g["summe3"]} (NICHT erlaubt): ' +
                 ('; '.join(f'{" + ".join(c)} = {sum(werte[n] for n in c)}' for c in verboten) or 'keine'))
        erlaubt = [c for c in kombis if sum(werte[n] for n in c) <= g['summe3']]
        if erlaubt:
            c = erlaubt[0]
            z.append(f'  Stärkste erlaubte Dreier-Kombination: {" + ".join(c)} = {sum(werte[n] for n in c)}; alle übrigen Kombinationen sind erlaubt')
    return '\n'.join(z) + '\n\n'


# ------------------------------------------------------------------ Claude
def frage_claude(text):
    import anthropic                                       # erst hier, damit der Testmodus ohne Paket läuft
    client = anthropic.Anthropic()                         # liest ANTHROPIC_API_KEY aus der Umgebung
    with client.beta.messages.stream(
        model=MODELL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        output_config={'effort': EFFORT},
        betas=['server-side-fallback-2026-07-01'],
        fallbacks='default',                               # lehnt das Modell ab, springt serverseitig ein Ersatzmodell ein
        messages=[{'role': 'user', 'content': 'Hier die Daten der Saison. Schreib die Analyse.\n\n' + text}],
    ) as stream:
        antwort = stream.get_final_message()
    if antwort.stop_reason == 'refusal':
        raise RuntimeError('Claude hat die Analyse abgelehnt.')
    teile = [b.text for b in antwort.content if b.type == 'text']
    if not teile:
        raise RuntimeError(f'keine Antwort erhalten (stop_reason {antwort.stop_reason})')
    u = antwort.usage
    kosten = (u.input_tokens * PREIS_EIN + u.output_tokens * PREIS_AUS) / 1e6
    print(f'Token: {u.input_tokens} hinein, {u.output_tokens} heraus · ca. {kosten:.2f} $ · stop_reason {antwort.stop_reason}')
    return '\n'.join(teile).strip()


# ------------------------------------------------------------------ Seite
def inline(t):
    t = html.escape(t, quote=False)
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)


def nach_html(text):
    """Einfacher Text (## / - / **) -> HTML. Alles wird escaped, Claude kann kein HTML einschleusen."""
    aus, liste, absatz = [], False, []

    def absatz_zu():
        if absatz:
            aus.append(f'<p>{inline(" ".join(absatz))}</p>'); absatz.clear()
    for z in text.splitlines():
        z = z.rstrip()
        if z.startswith('- ') or z.startswith('* '):
            absatz_zu()
            if not liste:
                aus.append('<ul>'); liste = True
            aus.append(f'<li>{inline(z[2:].strip())}</li>'); continue
        if liste:
            aus.append('</ul>'); liste = False
        if z.startswith('#'):
            absatz_zu(); aus.append(f'<h2>{inline(z.lstrip("#").strip())}</h2>')
        elif not z.strip():
            absatz_zu()
        else:
            absatz.append(z.strip())
    absatz_zu()
    if liste:
        aus.append('</ul>')
    return '\n'.join(aus)


def seite(bid, konf, f, analyse, zeit, key='', iso='', gespielt=''):
    stand = f' · Stand nach {analyse_stand.beschriftung(key, gespielt)}' if key or gespielt else ''
    marke = f'{key}|{iso}' + (f'|{gespielt}' if gespielt and gespielt != key else '')
    return (SEITE.replace('__TITEL__', html.escape(konf['label']))
            .replace('__MARKE__', f'<meta name="ttana-analyse" content="{marke}">')
            .replace('__STAND__', stand)
            .replace('__FARBE__', f).replace('__BID__', bid).replace('__ZEIT__', zeit)
            .replace('__ACTIONS__', ACTIONS_URL).replace('__INHALT__', nach_html(analyse)))


SEITE = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">__MARKE__<title>TT-Ana Analyse __TITEL__</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681;--f:__FARBE__}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:15px;line-height:1.55;margin:0;padding:16px}
main{max-width:760px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px;display:flex;gap:10px;align-items:center}
.pill{border:1px solid var(--f);background:var(--f);color:#fff;border-radius:4px;padding:2px 10px;font-size:14px}
.unter{font-size:12px;color:var(--dim);margin:0 0 14px} .unter a{color:inherit}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--hell);border-left:3px solid var(--f);padding-left:8px;margin:22px 0 8px}
ul{padding-left:20px;margin:6px 0} li{margin:3px 0} p{margin:6px 0} strong{color:var(--hell)}
.fuss{margin-top:26px;padding-top:10px;border-top:1px solid var(--line);font-size:12px;color:var(--dim)} .fuss a{color:inherit}
</style></head>
<body><main>
<h1><span class="pill">__TITEL__</span> Claude-Analyse</h1>
<p class="unter">erstellt __ZEIT____STAND__ · <a href="__BID__.html">Status</a> · <a href="index.html">Steuerseite</a> · <a href="archiv.html#__BID__">frühere Analysen</a></p>
__INHALT__
<p class="fuss">Von Claude aus den Ergebnisdaten geschrieben, kann Fehler enthalten. Eine neue Analyse entsteht automatisch, sobald die nächste Runde fertig ist (beim Datenabruf zweimal täglich). Sofort neu erstellen: <a href="__ACTIONS__">GitHub → Claude-Analyse → Run workflow</a> (nur mit Anmeldung).</p>
</main></body></html>
'''


def letzte_gespielte(daten, cup):
    """Runden-Key der letzten gespielten Runde der eigenen Mannschaft, bestätigt oder nicht."""
    F = daten['fokus']
    g = [s for s in daten['spiele'] if F in (s['heim'], s['gast']) and s['status'] == 'gespielt' and s['punkteHeim'] is not None]
    if not g:
        return ''
    s = max(g, key=lambda s: (s['durchgang'], s['datum'], s['runde']))
    return analyse_stand.runde_key({'dg': s['durchgang'], 'r': s['runde']}, cup)


def finde(eingabe, bewerbe):
    """Kennung oder Name, egal wie geschrieben: "W2", "w2", "Cup C", "cupc", "UGÄN" -> Kennung oder None."""
    norm = lambda t: ''.join(str(t).lower().split())
    e = norm(eingabe)
    if not e:
        return None
    for bid, k in bewerbe.items():
        if e in (norm(bid), norm(k['label'])):
            return bid
    passend = [bid for bid, k in bewerbe.items() if norm(k['label']).startswith(e) or norm(bid).startswith(e)]
    return passend[0] if len(passend) == 1 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bewerb', nargs='?', default='')
    ap.add_argument('--faellig', action='store_true', help='nur die Kennungen ausgeben, für die eine neue Analyse fällig ist')
    ap.add_argument('--saison', default='2026-27')
    ap.add_argument('--ausfuehren', action='store_true')
    ap.add_argument('--finde', action='store_true', help='nur die Kennung zur Eingabe ausgeben')
    a = ap.parse_args()
    bewerbe, k_saison = lade_konfiguration(os.path.join(ROOT, 'konfiguration', f'{a.saison}.json'))
    if a.faellig:
        for bid, k in bewerbe.items():
            dp = os.path.join(ROOT, 'daten', a.saison, f'{bid}.json')
            if not os.path.exists(dp):
                continue
            with open(dp, encoding='utf-8') as fh:
                runden = archiv_runden(json.load(fh), k)
            if analyse_stand.faellig(analyse_stand.lies(os.path.join(ROOT, 'seiten', f'analyse_{bid}.html')), runden, k['typ'] == 'cup'):
                print(bid)
        return
    gefunden = finde(a.bewerb, bewerbe)
    if not gefunden:
        sys.exit(f'Mannschaft "{a.bewerb}" nicht eindeutig gefunden. Möglich: '
                 + ', '.join(k['label'] for k in bewerbe.values()))
    if a.finde:
        print(gefunden)
        return
    a.bewerb = gefunden
    konf = bewerbe[a.bewerb]
    with open(os.path.join(ROOT, 'daten', a.saison, f'{a.bewerb}.json'), encoding='utf-8') as fh:
        daten = json.load(fh)
    wien = timezone(timedelta(hours=1))
    jetzt = datetime.now(wien)
    text = zusammenfassung(a.bewerb, konf, k_saison, daten, jetzt.strftime('%Y-%m-%d'))
    schaetzung = (len(SYSTEM) + len(text)) / 3.2           # grob: ~3,2 Zeichen je Token bei deutschem Text
    print(f'{a.bewerb}: {len(text)} Zeichen Daten, ca. {schaetzung:.0f} Token hinein, '
          f'geschätzt {(schaetzung * PREIS_EIN + 6000 * PREIS_AUS) / 1e6:.2f} $ je Analyse')
    if not a.ausfuehren:
        print('TESTMODUS: nichts an Claude geschickt. Das ginge raus:\n')
        print(text)
        return
    if not os.environ.get('ANTHROPIC_API_KEY'):
        sys.exit('ANTHROPIC_API_KEY fehlt (GitHub → Settings → Secrets and variables → Actions).')
    analyse = frage_claude(text)
    f = farbe(konf, k_saison['verbaende'][konf['verband']])[0]
    pfad = os.path.join(ROOT, 'seiten', f'analyse_{a.bewerb}.html')
    alt = analyse_stand.lies(pfad)
    if alt:                                                # bisherige Analyse bleibt als ältere Analyse erhalten
        name = analyse_stand.archiv_name(a.bewerb, alt)
        if os.path.exists(os.path.join(ROOT, 'seiten', name)) and alt[1]:   # ältere Analyse nie überschreiben
            name = f'analyse_{a.bewerb}_{alt[1][:10]}.html'
        shutil.copyfile(pfad, os.path.join(ROOT, 'seiten', name))
        print(f'bisherige Analyse aufgehoben: seiten/{name}')
    runden = archiv_runden(daten, konf)
    cup = konf['typ'] == 'cup'
    key = analyse_stand.runde_key(runden[-1], cup) if runden else ''
    gespielt = letzte_gespielte(daten, cup)
    with open(pfad, 'w', encoding='utf-8') as fh:
        fh.write(seite(a.bewerb, konf, f, analyse, jetzt.strftime('%d.%m.%Y %H:%M'), key, jetzt.strftime('%Y-%m-%d %H:%M'), gespielt))
    print(f'geschrieben: seiten/analyse_{a.bewerb}.html')


if __name__ == '__main__':
    main()
