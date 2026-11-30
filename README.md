# TT-Ana

Tischtennis-Meisterschaft mit Analysen: führt DoebAna, die Cup-Seite und UGÄNAna in einem Projekt zusammen.

**Stand:** Grundstruktur (v0.01, 30.11.2026). Noch kein Generator, noch keine Seiten.

## Konzept

Das Gesamtkonzept wird als Dokument geführt: <https://claude.ai/artifact/JzGMEucU5koA8XivM24kPC>
Kurzfassung der Entscheidungen: [KONZEPT.md](KONZEPT.md)

## Ordner

| Ordner | Inhalt |
| --- | --- |
| `konfiguration/` | Teil A: Mannschaften und Liga-IDs je MS-Jahr (Ende Juli bis Anfang Juni) |
| `daten/` | Eingangsdaten im Format tt-ana/1 (vom Mac mini und von GitHub Actions) |
| `tools/` | Generator und Abrufe (Python 3, nur Standardbibliothek) |
| `tools/macmini/` | Hilfsskripte, die auf dem Mac mini laufen |
| `vorlagen/` | Seitenvorlagen (11 Sektionen, PC und Handy) |
| `seiten/` | erzeugte Seiten (nie von Hand ändern) |
| `archiv/` | eingefrorene Seiten ohne Datengrundlage (2025/26, UGÄN1 R1–R3) |
| `tests/` | Testskripte (Playwright) |

## Regeln

- Seiten werden nur erzeugt, nie von Hand gepflegt.
- Keine Zugangsdaten im Repo: Schlüssel liegen als GitHub-Secrets bzw. in `~/.tt-sync-env` auf dem Mac mini.
- Namensregel: eigene Spieler mit Rufname, Gegner nur mit Vorname, nie Nachnamen.
- Öffentlich nur eine Status-Ampel; technische Details bleiben privat.
- Suchmaschinen sind ausgesperrt (`robots.txt`, später zusätzlich `noindex` in jeder Seite).
