# TT-Ana

Tischtennis-Meisterschaft mit Analysen: führt DoebAna, die Cup-Seite und UGÄNAna in einem Projekt zusammen.

**Stand:** v0.02 (30.11.2026): Datenformat tt-ana/1, Saison-Konfiguration 2026/27, Prüfskript. Noch kein Generator, noch keine Seiten.

## Konzept

Das Gesamtkonzept wird als Dokument geführt: <https://claude.ai/artifact/JzGMEucU5koA8XivM24kPC>
Kurzfassung der Entscheidungen: [KONZEPT.md](KONZEPT.md)

## Ordner

| Ordner | Inhalt |
| --- | --- |
| `konfiguration/` | Teil A: Mannschaften und Liga-IDs je MS-Jahr (Ende Juli bis Anfang Juni) |
| `daten/` | Eingangsdaten im Format tt-ana/1 (vom Mac mini und von GitHub Actions) |
| `tools/` | Prüfung (`pruefe_daten.py`), Umwandlung der Altdaten (`umwandeln_alt.py`), später Generator und Abrufe |
| `tools/macmini/` | Hilfsskripte, die auf dem Mac mini laufen |
| `vorlagen/` | Seitenvorlagen (11 Sektionen, PC und Handy) |
| `seiten/` | erzeugte Seiten (nie von Hand ändern) |
| `archiv/` | eingefrorene Seiten ohne Datengrundlage (2025/26, UGÄN1 R1–R3) |
| `tests/` | Tests (`python3 -m unittest discover -s tests`), nur mit eingefrorenen Daten aus `tests/daten/`, nie mit `daten/` |
| `doku/` | Beschreibung des Datenformats ([tt-ana/1](doku/datenformat_tt-ana-1.md)) |

## Regeln

- Seiten werden nur erzeugt, nie von Hand gepflegt.
- Keine Zugangsdaten im Repo: Schlüssel liegen als GitHub-Secrets bzw. in `~/.tt-sync-env` auf dem Mac mini.
- Namensregel: eigene Spieler mit Rufname, Gegner nur mit Vorname, nie Nachnamen.
- Öffentlich nur eine Status-Ampel; technische Details bleiben privat.
- Suchmaschinen sind ausgesperrt (`robots.txt`, später zusätzlich `noindex` in jeder Seite).

## Wann kommt eine rote Mail vom Datenabruf?

Nur, wenn jemand etwas tun muss: ein Test scheitert, ein Programm stürzt ab, Daten sind ungültig, der Schlüssel wird abgelehnt
oder XTTV ist länger als 24 Stunden nicht erreichbar. Der Grund steht oben auf der Seite des Laufs (Link in der Mail).
Ein kürzerer Ausfall von XTTV bleibt grün, die Steuerseite zeigt dann den letzten Stand (`daten/status/xttv.json`).
