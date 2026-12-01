#!/usr/bin/env python3
"""TT-Ana Regelseite (seiten/regeln.html), v0.01.

Fasst die beiden alten REAna-Seiten (doeb-tt, tt-ugaen1-ana) zusammen und ergänzt
Spielstärke-Grenzen (aus der Konfiguration) und den Cup-Modus. Wird von gen_live.py aufgerufen.
"""
import html

VERBAND = {'wttv': 'WTTV', 'voeb': 'VÖB', 'oettv': 'ÖTTV 2. BL'}


def e(t):
    return html.escape(str(t), quote=True)


def zahl(n):
    return f'{n:,}'.replace(',', '.') if n else '–'


def bauen(bewerbe, k_saison):
    v = k_saison['verbaende']
    zeilen = ''
    for vid in ('wttv', 'voeb', 'oettv'):
        p = v[vid]['punkte']
        zeilen += (f'<tr><td>{VERBAND[vid]}</td><td class="c">{p["sieg"]}</td><td class="c">{p["unentschieden"]}</td>'
                   f'<td class="c">{p["niederlage"]}</td><td class="c">{p["nichtAngetreten"]}</td></tr>')
    punkte = f'<table><thead><tr><th>Bewerb</th><th class="c">Sieg</th><th class="c">Remis</th><th class="c">Niederlage</th><th class="c">nicht angetreten</th></tr></thead><tbody>{zeilen}</tbody></table>'

    gz = ''
    for bid, k in bewerbe.items():
        g = k.get('grenzen')
        if g:
            gz += (f'<tr><td><b>{e(k["label"])}</b></td><td>{e(k["liga"])}</td><td class="c">{g["wert"]}</td>'
                   f'<td class="c">{zahl(g["einzel"])}</td><td class="c">{zahl(g["summe3"])}</td></tr>')
    grenzen = (f'<table><thead><tr><th>Team</th><th>Klasse</th><th class="c">Wert</th><th class="c">je Spieler</th><th class="c">Summe der 3</th></tr></thead>'
               f'<tbody>{gz}</tbody></table>')
    return (SEITE.replace('__SAISON__', e(k_saison['saison'])).replace('__PUNKTE__', punkte).replace('__GRENZEN__', grenzen))


SEITE = '''<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>TT-Ana Regeln</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--text:#c9d1d9;--hell:#e6edf3;--dim:#6e7681;--gelb:#e3b341}
*{box-sizing:border-box} body{font-family:'Segoe UI',Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px;line-height:1.5;margin:0;padding:16px}
main{max-width:860px;margin:0 auto} h1{font-size:20px;color:var(--hell);margin:0 0 2px} .unter{font-size:12px;color:var(--dim);margin:0 0 12px} .unter a{color:inherit}
nav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px} nav a{font-size:12px;color:var(--hell);text-decoration:none;border:1px solid var(--line);border-radius:12px;padding:3px 10px}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px;margin:12px 0}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--hell);margin:0 0 8px} h3{font-size:13px;color:var(--hell);margin:12px 0 4px}
table{border-collapse:collapse;width:100%;font-size:13px;margin:4px 0} th{text-align:left;font-size:11px;color:var(--dim);font-weight:600;border-bottom:1px solid var(--line);padding:4px 6px}
td{border-bottom:1px solid #21262d;padding:5px 6px} .c{text-align:center}
ol,ul{margin:4px 0;padding-left:20px} li{margin:2px 0}
.hinweis{border-left:3px solid var(--gelb);padding:4px 10px;margin:8px 0;font-size:13px;background:#1c2128}
@media (max-width:640px){section{padding:10px 12px} td,th{padding:4px 3px}}
</style></head>
<body><main>
<h1>TT-Ana · Regeln</h1>
<p class="unter">Saison __SAISON__ · <a href="index.html">zur Steuerseite</a> · zusammengefasst aus den Ausschreibungen von WTTV, VÖB und ÖTTV</p>
<nav><a href="#punkte">Punkte</a><a href="#reihung">Tabelle</a><a href="#rangliste">Ranglisten</a><a href="#staerke">Spielstärke</a><a href="#cup">Cup C</a><a href="#bl">2. Bundesliga</a></nav>

<section id="punkte"><h2>01 · Punktesystem</h2>
__PUNKTE__
<div class="hinweis">Im VÖB ist ein Remis nur ein Drittel eines Sieges wert, beim WTTV die Hälfte. In der 2. Bundesliga bringt jedes gespielte Match mindestens 1 Antrittspunkt, ein Remis ist dort zwei Drittel eines Sieges wert. Die Tabelle bleibt dadurch eng, das Spielverhältnis entscheidet oft.</div>
</section>

<section id="reihung"><h2>02 · Tabellenreihung bei Punktegleichstand</h2>
<p>Gilt für WTTV, VÖB und 2. Bundesliga gleich (ÖTTV-Handbuch § 18):</p>
<ol><li><b>Spielverhältnis</b>: gewonnene geteilt durch verlorene Einzel und Doppel, höherer Wert vorne.</li>
<li><b>Anzahl gewonnener Spiele</b>.</li>
<li><b>Satzverhältnis</b> aller Spiele.</li></ol>
<div class="hinweis">Nichtantreten und strafverifizierte Spiele zählen mit dem höchstmöglichen Ergebnis für den Gegner.</div>
</section>

<section id="rangliste"><h2>03 · Einzel- und Doppelrangliste</h2>
<ul><li>Aufnahme in die Einzelrangliste ab Einsatz in mindestens <b>50 %</b> der möglichen Mannschaftsspiele (WTTV, 2. Bundesliga), im VÖB <b>51 %</b>. Bei 11 Runden heißt das im VÖB 6 Einsätze, beim WTTV 5.</li>
<li>Spieler ohne Niederlage stehen vor allen mit Niederlage, gereiht nach Spiele × Siege.</li>
<li>Mit Niederlage: gereiht nach Spiele × (Siege ÷ Niederlagen).</li>
<li>Doppel: gleiche Logik je Doppelpaar, bei Gleichheit mehr Doppelsiege, dann Satzverhältnis.</li>
<li>Ein begonnenes und dann kampflos abgegebenes Einzel zählt als Niederlage.</li></ul>
</section>

<section id="staerke"><h2>04 · Spielstärke-Grenzen</h2>
<p>Maßgeblich ist der Wert zu <b>Saisonbeginn</b> (WTTV: RC-Rangliste vom 1. Juli, VÖB: CRS-Liste), er gilt das ganze Spieljahr. Das Doppel zählt nicht.</p>
__GRENZEN__
<ul><li><b>WTTV (RC)</b>: Ratings Central, Wert ± Standardabweichung. Wer zu Saisonbeginn noch nie gespielt hat, hat keinen Wert. Die Einzelgrenze gilt nicht für die 1. Mannschaft eines Vereins (Ausschreibung 5.2.6).</li>
<li><b>VÖB (CRS)</b>: eigenes System mit Unsicherheit SIK (0 bis 1). Die Summengrenze gilt für die drei Einzelspieler, die Einzelgrenze nicht für die 1. Mannschaft eines Vereins (§ 34 Regulativ).</li>
<li><b>WTTV-Bindung</b>: Je Mannschaft sind 3 bis 5 Spieler auf Position 1 bis 3 gebunden. Nur der Spieler auf Position 3 darf in der nächstniedrigeren Mannschaft spielen, aber nicht gemeinsam mit deren Position 1. Wer in einem Halbjahr dreimal höher spielt, wird dort gebunden.</li></ul>
<div class="hinweis">Beispiel V1: Erik + Georg + Richi kommen auf 47.189 CRS und dürfen nicht gemeinsam spielen. Beispiel Cup C: 1.302 RC sind über der Grenze von 1.300.</div>
</section>

<section id="cup"><h2>05 · WTTV-Cup, Bewerb C</h2>
<ul><li>3er-Mannschaften, Spieler mit höchstens <b>1.300 RC</b> (Stichtag 1. Juli).</li>
<li>Bundesliga-System mit Entscheidungsdoppel: mögliche Ergebnisse 4:0 bis 4:3. Der Spieler auf A3 bzw. B3 muss das 1. Doppel spielen, bei 3:3 folgt ein zweites, anders besetztes Doppel.</li>
<li><b>Doppel-K.O.</b>: Nach der ersten Niederlage geht es auf dem roten Weg (Verliererseite) weiter, nach der zweiten ist man ausgeschieden. Keine Setzung.</li>
<li>Tritt eine Mannschaft nur zu zweit an, geht das 1. Doppel an den Gegner.</li></ul>
</section>

<section id="bl"><h2>06 · 2. Herren-Bundesliga (UGÄN1)</h2>
<h3>Spielsystem</h3>
<p>3 Spieler, 9 Einzel und 1 Doppel, meist auf 2 Tischen. Das Match endet mit dem 6. Siegpunkt (6:0 bis 6:4) oder 5:5. Das Doppel ist Spiel 10 und wird nur gespielt, wenn nach 9 Einzeln noch keiner 6 Siege hat.</p>
<table><thead><tr><th class="c">Spiel</th><th>Heim</th><th>Gast</th></tr></thead><tbody>
<tr><td class="c">1</td><td>A1</td><td>B1</td></tr><tr><td class="c">2</td><td>A2</td><td>B2</td></tr><tr><td class="c">3</td><td>A3 (U23)</td><td>B3 (U23)</td></tr>
<tr><td class="c">4</td><td>A2</td><td>B1</td></tr><tr><td class="c">5</td><td>A1</td><td>B3</td></tr><tr><td class="c">6</td><td>A3</td><td>B2</td></tr>
<tr><td class="c">7</td><td>A2</td><td>B3</td></tr><tr><td class="c">8</td><td>A3</td><td>B1</td></tr><tr><td class="c">9</td><td>A1</td><td>B2</td></tr>
<tr><td class="c">10</td><td colspan="2">Doppel</td></tr></tbody></table>
<h3>Nachwuchsregel (U23)</h3>
<ul><li>Mindestens ein U23-Spieler muss auf Position A3 bzw. B3 spielen, sonst wird das Match 0:6 gewertet (1 Antrittspunkt bleibt).</li>
<li>In höchstens 4 Spielen des Grunddurchgangs darf eine Mannschaft ausnahmsweise nur zu zweit antreten, ohne Strafe.</li>
<li>UGÄN1 hat mit Paul, Leonhard, Elias und Anton genug U23-Spieler, die Pflichtposition ist kein Engpass.</li></ul>
<h3>Der 4. Spieler</h3>
<ul><li>Ein Reservespieler je Match, vor Spielbeginn nominiert. Einwechseln nach Spiel 3 oder nach Spiel 6.</li>
<li>Er übernimmt eine Position bis zum Ende, der ersetzte Spieler darf nicht mehr spielen. A3/B3 nur durch einen anderen U23-Spieler.</li></ul>
<h3>Saison, Play-off, Auf- und Abstieg</h3>
<ul><li>1. Durchgang (September bis Februar): jeder gegen jeden, 15 Runden bei 16 Mannschaften.</li>
<li>2. Durchgang (Februar bis Mai): Plätze 1 bis 8 spielen das obere, 9 bis 16 das untere Play-off. Die Hälfte der Punkte aus dem 1. Durchgang wird mitgenommen, aufgerundet.</li>
<li>1. im oberen Play-off steigt in die 1. Bundesliga auf, der 2. spielt die Qualifikation. Die Plätze 14 bis 16 steigen ab.</li></ul>
</section>
</main></body></html>
'''
