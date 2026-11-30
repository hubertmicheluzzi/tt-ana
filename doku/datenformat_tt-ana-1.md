# Datenformat tt-ana/1 · Entwurf v0.01 (30.11.2026)

Eine Datei je Bewerb und MS-Jahr: `daten/<saison>/<bewerb>.json`, z. B. `daten/2026-27/w1.json`.
Alle Datenwege liefern dasselbe Format: der Export vom Mac mini (W1, W2, V1, V2) und die
GitHub Action (Cup C, UGÄN1). Der Generator liest nur diese Dateien.

## Grundregeln

1. **Neutral statt Vereinssicht.** Spiele stehen mit `heim` und `gast` wie in der XTTV-API.
   Die Sicht der Fokus-Mannschaft (Sieg/Niederlage, H/A, „eigene Spieler“) berechnet der Generator.
   So passt dasselbe Format für den Cup-Baum, für Ligatabellen aus allen Spielen und für fremde Vereine.
2. **Sonderfälle sind eigene Felder**, nie Text in einem Hinweis: kampflos, Platztausch, Verschiebung, Ersatzspiel.
3. **Spieler haben eine ID**, wenn bekannt (`xttvId`). Angezeigt wird nur `name`, und der folgt schon der
   Namensregel: eigene Spieler Rufname, Gegner nur Vorname, nie Nachnamen.
4. **Tabellen je Runde** werden mitgeschrieben, nicht nur die aktuelle. Daraus entstehen Rangverlauf und Archiv.
5. **Datum ISO** (`2026-09-25`), Uhrzeit Ortszeit Wien (`18:00`), Zeitstempel `stand` in UTC mit `Z`.
6. Felder ohne Wert sind `null`, nicht weggelassen. Unbekannte Felder liest der Generator nicht.

## Aufbau

```json
{
  "format": "tt-ana/1",
  "stand": "2026-11-29T15:47:02Z",
  "quelle": "macmini-nextcloud",
  "saison": "2026/27",
  "bewerb": "w1",
  "fokus": "DOEB3",
  "mannschaften": [ { "code": "DOEB3", "name": "Union Döbling 3", "xttvId": null } ],
  "spiele": [ … ],
  "tabellen": [ … ]
}
```

| Feld | Bedeutung |
| --- | --- |
| `quelle` | `macmini-nextcloud` oder `xttv-api` |
| `bewerb` | ID aus der Saison-Konfiguration (`konfiguration/<saison>.json`) |
| `fokus` | Mannschaftscode, aus dessen Sicht ausgewertet wird (bei UGÄN1 der fremde Verein) |

### Spiel

| Feld | Typ | Bedeutung |
| --- | --- | --- |
| `id` | Zahl/null | XTTV-gameId (meid), falls bekannt |
| `durchgang` | 1/2 | Hin- oder Rückrunde |
| `runde` | Zahl | Rundennummer im Durchgang |
| `datum`, `zeit` | Text | geplanter oder tatsächlicher Termin |
| `datumGenau` | ja/nein | false = nur Rundenwoche bekannt |
| `heim`, `gast` | Code | laut Spielplan (nominell) |
| `platztausch` | ja/nein | gespielt beim nominellen Gast |
| `status` | Text | `geplant`, `gespielt`, `verschoben`, `abgesagt` |
| `verschobenVon` | Datum/null | ursprünglicher Termin |
| `kampflos` | null/`heim`/`gast` | welche Seite nicht angetreten ist |
| `bestaetigt` | ja/nein | Ergebnis vom Verband bestätigt |
| `punkteHeim`, `punkteGast` | Zahl/null | Endstand in Spielen (z. B. 6:3) |
| `aufstellungHeim`, `aufstellungGast` | Liste | Spieler in Positionsreihenfolge (A, B, C bzw. 1, 2, 3) |
| `partien` | Liste | Einzel und Doppel, leer solange nicht erfasst |

### Partie

| Feld | Bedeutung |
| --- | --- |
| `nr` | Nummer laut Bewerb: `I`…`IX`, `IIIA` (Meisterschaft), `1`…`7` (Cup), Bundesliga laut REAna |
| `art` | `Einzel` oder `Doppel` |
| `heim`, `gast` | Liste von Spielern (Einzel 1, Doppel 2) |
| `saetze` | Satzstand als Text, z. B. `"3:1"` |
| `saetzeDetail` | Liste der Satzergebnisse, z. B. `["11:7","9:11"]`, oder null |
| `sieger` | `heim`, `gast` oder null |
| `ersatz` | bei eingewechselten Spielen die Nummer der ersetzten Partie oder `true`, wenn unbekannt; sonst null |

### Spieler

`{ "name": "Max", "xttvId": null }` – `name` ist schon gefiltert (Namensregel).
XTTV-Spieler-IDs werden im öffentlichen Repo nicht gespeichert (`null`), weil sie über die XTTV-Seiten zum vollen Namen führen.

### Tabelle (eine je Runde)

```json
{ "durchgang": 1, "nachRunde": 7, "datum": "2026-11-29", "quelle": "xttv",
  "zeilen": [ { "platz": 1, "mannschaft": "SGWF8", "spiele": 8, "siege": 6,
                "unentschieden": 1, "niederlagen": 1, "einzel": "45:27", "punkte": 13 } ] }
```

`quelle` ist `xttv` (vom Verband) oder `berechnet` (aus den Ergebnissen). Fehlt eine ältere Runde,
rechnet der Generator sie aus den Spielen nach.

## Unterschiede zu den alten Formaten

| Alt | tt-ana/1 |
| --- | --- |
| doeb-termine/1: `ha`, `gegner`, `punkteEigen` (Vereinssicht) | `heim`, `gast`, `punkteHeim` (neutral), Sicht über `fokus` |
| `hinweis: "PT"` | `platztausch: true` |
| kampflos nur über eine Handliste im Generator | `kampflos: "heim"/"gast"` |
| `status: past/upcoming` | `geplant/gespielt/verschoben/abgesagt` |
| `spieler: "Richi, Max, Bary"` als Text | `aufstellungHeim/Gast` als Liste mit ID |
| eine Tabelle (aktueller Stand) | Tabelle je Runde |
| tt-cup-wttv/1: `einzel`, `sieger: "H"` | `partien`, `sieger: "heim"` |

Prüfen: `python3 tools/pruefe_daten.py daten/2026-27/w1.json`
