# Regeln UGÄN1 · ÖTTV 2. Herren-Bundesliga 2026/27

Auszug aus REAna (Projekt TT-2.Herren-Bundesliga), von Hubert am 30.11.2026 übergeben.
Quelle: ÖTTV-Bundesligabestimmungen Herren 2026/27, Tabellenerklärung XTTV (Handbuch C § 18).

## Punktesystem (§ 4, § 5)

| Ergebnis | 2. Bundesliga | WTTV | VÖB |
| --- | --- | --- | --- |
| Sieg | 3 | 2 | 3 |
| Unentschieden 5:5 | 2 | 1 | 1 |
| Niederlage | 1 (Antrittspunkt) | 0 | 0 |
| Nicht angetreten | 0 | 0 | 0 |

## Spielsystem (§ 5.2)

3 Spieler, 9 Einzel + 1 Doppel, 2 Tische. A = Heim, B = Gast.

| Spiel | Heim | Gast |
| --- | --- | --- |
| 1 | A1 | B1 |
| 2 | A2 | B2 |
| 3 | A3 (U23) | B3 (U23) |
| 4 | A2 | B1 |
| 5 | A1 | B3 |
| 6 | A3 | B2 |
| 7 | A2 | B3 |
| 8 | A3 | B1 |
| 9 | A1 | B2 |
| 10 | Doppel | Doppel |

- Das Match endet mit dem 6. Siegpunkt: 6:0 bis 6:4 oder 5:5.
- Das Doppel (Spiel 10) wird nur gespielt, wenn nach 9 Einzeln niemand 6 Siege hat.
- 5. Satz normal bis 11 (die 6-Punkte-Regel gilt nur in der 1. Bundesliga).

## U23-Pflicht (§ 9)

Mindestens 1 U23-Spieler auf A3/B3, sonst 0:6 strafverifiziert (1 Antrittspunkt bleibt).
Ausnahme: in höchstens 4 Spielen des Grunddurchgangs mit nur 2 Spielern.

## 4. Spieler (§ 5.2)

Ein nominierter Reservespieler (AR/BR), Einwechslung vor Spiel 4 oder vor Spiel 7.
Der ersetzte Spieler darf danach nicht mehr spielen. A3/B3 nur durch einen anderen Nachwuchsspieler.
Die XTTV-API vergibt Ersatzspielen eigene Nummern (z. B. 11, 12, 16): im Format tt-ana/1 Feld `ersatz`.

## Tabellenreihung (XTTV)

Punkte → Spielverhältnis (Quotient gewonnen ÷ verloren) → gewonnene Spiele → Satzverhältnis.
Strafverifizierte und kampflose Spiele zählen mit dem höchstmöglichen Resultat.

## Saisonstruktur (§ 2.2, § 4)

- Durchgang 1 (Sep–Feb): jeder gegen jeden, 15 Runden.
- Durchgang 2 (Feb–Mai): Play-off oben (Plätze 1–8) und unten (9–16), neue Liga-ID.
- Bonuspunkte: die Hälfte der Punkte aus Durchgang 1, aufgerundet.
- 1. oben: Aufstieg; 2. oben: Qualifikation; 14.–16.: Abstieg.
