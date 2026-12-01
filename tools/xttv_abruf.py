#!/usr/bin/env python3
"""Holt Bewerbe mit datenweg "action" (Cup C, UGÄN1) über die XTTV-API und schreibt tt-ana/1.

- getLeagueResults: alle Spiele der Liga (Termine, Endstände)
- getGameDetails:   Einzel und Doppel gespielter Spiele; nur neu gelesen, wenn sich der Endstand ändert
- Schlüssel aus der Umgebungsvariable WTTV_API_KEY (GitHub-Secret); er wird nie ausgegeben.
- Namensregel: nur der erste Vorname, nie Nachnamen; XTTV-Spieler-IDs werden nicht veröffentlicht.

Testmodus (Standard): zeigt nur, was entstehen würde. Scharf: --ausfuehren
Ohne Netz testen:     --offline <ordner> liest <bewerb>_results.xml und game_<id>.xml aus dem Ordner.

Aufruf: python3 tools/xttv_abruf.py [--bewerb ugaen1] [--ausfuehren] [--offline tests/xml]
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttana_format import FORMAT, pruefe, lade_konfiguration

BASE = "https://oettv.xttv.at/xml/v1/"
UA = {"User-Agent": "tt-ana/1 (github actions)"}
HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)


class Quelle:
    def __init__(self, offline=None):
        self.offline = offline
        self.key = os.environ.get("WTTV_API_KEY", "").strip()
        self.abfragen = 0

    def xml(self, methode, bewerb=None, **params):
        if self.offline:
            name = f"{bewerb}_results.xml" if methode == "getLeagueResults" else f"game_{params.get('gameId')}.xml"
            pfad = os.path.join(self.offline, name)
            if not os.path.exists(pfad):
                raise RuntimeError(f"{name} fehlt im Offline-Ordner")
            return ET.parse(pfad).getroot()
        if not self.key:
            raise RuntimeError("WTTV_API_KEY fehlt (GitHub: Settings > Secrets and variables > Actions)")
        q = urllib.parse.urlencode({"apikey": self.key, **params})
        req = urllib.request.Request(BASE + methode + ".php?" + q, headers=UA)
        letzter = None
        for versuch in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    self.abfragen += 1
                    time.sleep(0.3)
                    return ET.fromstring(r.read())
            except Exception as e:  # URL enthält den Schlüssel: nur Fehlerart ausgeben
                letzter = type(e).__name__ + (f": HTTP {e.code}" if hasattr(e, "code") else "")
                time.sleep(3 * (versuch + 1))
        raise RuntimeError(f"{methode} fehlgeschlagen ({letzter})")


def x(el, tag):
    return (el.findtext(tag) or "").strip()


def zahl(el, tag):
    try:
        return int(x(el, tag))
    except ValueError:
        return None


def iso(datum):
    t, m, j = datum.split(".")
    return f"{j}-{m}-{t}"


NAMENS_PARTIKEL = {"van", "von", "vom", "der", "den", "de", "di", "da", "del", "la", "le", "ten", "ter", "zu"}


def vorname(p):
    """Erster Vorname aus first_name (Namensregel: nie Nachnamen)."""
    v = x(p, "first_name").split()
    return v[0] if v else "?"


def naechste(pos):
    return chr(ord(pos) + 1) if pos.isalpha() else str(int(pos) + 1) if pos.isdigit() else pos


def seite(pos_text, spieler, doppel):
    teile = [t for t in pos_text.replace("/", " ").replace(",", " ").split() if t]
    if doppel and len(teile) == 1:
        teile = [teile[0], naechste(teile[0])]
    return [spieler[t] for t in teile if t in spieler]


def partien_aus(g, nummern):
    """getGameDetails -> (partien, aufstellungHeim, aufstellungGast)

    Welche Positionen Heim und welche Gast sind, steht in den Spielen selbst (player_home/player_away):
    bei der Bundesliga Heim = Zahlen, in der WTTV-Meisterschaft umgekehrt.
    Leere Positionen (w.o., Spieler nicht angetreten) zählen nicht: kein Spieler, kein Spiel in der Bilanz
    (wie in der offiziellen XTTV-Rangliste)."""
    spieler, leer = {}, set()
    for p in g.iter("player"):
        pos = x(p, "position")
        if not pos:
            continue
        spieler[pos] = {"name": vorname(p), "xttvId": None}
        if not x(p, "first_name").strip():
            leer.add(pos)
    partien, pos_heim, pos_gast = [], [], []
    for gr in g.iter("game_result"):
        try:
            nr = int(x(gr, "number"))
            a, b = (int(v) for v in x(gr, "result").split(":"))
        except ValueError:
            continue
        doppel = x(gr, "type").lower().startswith("double")
        ph, pg = x(gr, "player_home"), x(gr, "player_away")
        h, gg = seite(ph, spieler, doppel), seite(pg, spieler, doppel)
        if not doppel:
            pos_heim += [t for t in ph.split() if t in spieler]
            pos_gast += [t for t in pg.split() if t in spieler]
        n = 2 if doppel else 1
        if len(h) != n or len(gg) != n:
            continue
        if any(q["name"] == "?" for q in h + gg):
            continue                                   # w.o.: zählt nicht
        regulaer = nummern and 0 < nr <= len(nummern)
        partien.append({"nr": nummern[nr - 1] if regulaer else str(nr), "art": "Doppel" if doppel else "Einzel",
                        "heim": h, "gast": gg, "saetze": f"{a}:{b}", "saetzeDetail": None,
                        "sieger": "heim" if a > b else "gast" if b > a else None,
                        "ersatz": None if regulaer or not nummern else True})
    if not pos_heim and not pos_gast:                  # keine Einzel lesbar: alte Regel (Heim = Zahlen)
        pos_heim = [p for p in spieler if p.isdigit() and int(p) <= 4]
        pos_gast = [p for p in spieler if p.isalpha() and len(p) == 1 and p <= "D"]
    def reihe(ps):
        # Reihenfolge der ersten Einsätze = Aufstellung 1-3; Einwechsel-/Reservepositionen danach
        geordnet = list(dict.fromkeys(ps))
        haupt = [p for p in geordnet if p not in leer][:3]
        return [spieler[p] for p in sorted(haupt, key=lambda p: (len(p), p))]
    return partien, reihe(pos_heim), reihe(pos_gast)


def spiele_xml(bid, konf, quelle):
    """Spiele der Liga; Play-off-Ligen (konf playoff.leagueIds) zählen als 2. Durchgang."""
    for g in quelle.xml("getLeagueResults", bewerb=bid, leagueId=konf["leagueId"]).iter("game"):
        yield g, None
    for lid in (konf.get("playoff") or {}).get("leagueIds", []):
        for g in quelle.xml("getLeagueResults", bewerb=bid, leagueId=lid).iter("game"):
            yield g, 2


LESER = 2   # bei Änderungen am Lesen der Spielberichte erhöhen: dann werden alle Berichte neu gelesen


def abrufen(bid, konf, quelle, alt):
    alt_spiele = {s["id"]: s for s in (alt or {}).get("spiele", []) if s.get("id")} if (alt or {}).get("leser") == LESER else {}
    mannschaften, spiele, neu_gelesen = {}, [], 0
    for g, dg_fest in spiele_xml(bid, konf, quelle):
        gid = zahl(g, "game_id")
        heim = x(g, "team_home_code") or x(g, "team_home_short_name")
        gast = x(g, "team_away_code") or x(g, "team_away_short_name")
        mannschaften[heim] = {"code": heim, "name": x(g, "team_home_short_name") or None, "xttvId": zahl(g, "team_home_id")}
        mannschaften[gast] = {"code": gast, "name": x(g, "team_away_short_name") or None, "xttvId": zahl(g, "team_away_id")}
        gespielt = x(g, "played") == "1"
        ph, pg = (zahl(g, "matches_won_home"), zahl(g, "matches_won_away")) if gespielt else (None, None)
        s = {"id": gid, "durchgang": dg_fest or zahl(g, "period_nr") or 1, "runde": zahl(g, "round_nr"),
             "datum": iso(x(g, "date")), "zeit": x(g, "time") or None, "datumGenau": True,
             "heim": heim, "gast": gast, "platztausch": False,
             "status": "gespielt" if gespielt else "geplant", "verschobenVon": None, "kampflos": None,
             "bestaetigt": x(g, "confirmed") == "1", "punkteHeim": ph, "punkteGast": pg,
             "aufstellungHeim": [], "aufstellungGast": [], "partien": []}
        vorher = alt_spiele.get(gid)
        if gespielt and vorher and (vorher["punkteHeim"], vorher["punkteGast"]) == (ph, pg) and vorher["partien"]:
            for k in ("partien", "aufstellungHeim", "aufstellungGast"):
                s[k] = vorher[k]
        elif gespielt and gid:
            try:
                d = quelle.xml("getGameDetails", bewerb=bid, gameId=gid)
                if d.tag != "game":
                    innen = d.find(".//game")
                    d = innen if innen is not None else d
                s["partien"], s["aufstellungHeim"], s["aufstellungGast"] = partien_aus(d, konf.get("partien"))
                neu_gelesen += 1
                # Bericht gelesen, aber ohne Partien: vermutlich nicht angetreten
                if not s["partien"] and ph is not None and ph != pg:
                    s["kampflos"] = "gast" if ph > pg else "heim"
            except Exception as e:
                print(f"  {bid}: Details zu {heim}-{gast} nicht lesbar ({e})")
                if vorher:
                    for k in ("partien", "aufstellungHeim", "aufstellungGast"):
                        s[k] = vorher[k]
        if vorher and not s["kampflos"] and vorher.get("kampflos") and s["partien"] == vorher["partien"]:
            s["kampflos"] = vorher["kampflos"]
        spiele.append(s)
    spiele.sort(key=lambda s: (s["durchgang"], s["runde"] or 0, s["datum"]))
    fokus = konf["fokus"]
    if fokus not in mannschaften:
        kandidaten = [c for c, m in mannschaften.items() if m["xttvId"] == konf.get("teamId")]
        if kandidaten:
            print(f"  {bid}: Mannschaftscode laut API ist {kandidaten[0]!r}, Konfiguration hat {fokus!r}")
            fokus = kandidaten[0]
    return {"format": FORMAT, "stand": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "quelle": "xttv-api", "saison": "2026/27", "bewerb": bid, "fokus": fokus,
            "mannschaften": sorted(mannschaften.values(), key=lambda m: m["code"]),
            "spiele": spiele, "tabellen": (alt or {}).get("tabellen", []), "leser": LESER}, neu_gelesen


def liga_spiele(bid, konf, quelle):
    """Nur die Ergebnisse der ganzen Liga, ohne Spielberichte (1 Abfrage). Für Mannschaften, deren eigene
    Spiele über den Mac mini kommen: damit lassen sich Tabellen nach jeder Runde berechnen."""
    aus = []
    for g, dg_fest in spiele_xml(bid, konf, quelle):
        gespielt = x(g, "played") == "1"
        aus.append({"durchgang": dg_fest or zahl(g, "period_nr") or 1, "runde": zahl(g, "round_nr"), "datum": iso(x(g, "date")),
                    "heim": x(g, "team_home_code") or x(g, "team_home_short_name"),
                    "gast": x(g, "team_away_code") or x(g, "team_away_short_name"),
                    "status": "gespielt" if gespielt else "geplant",
                    "punkteHeim": zahl(g, "matches_won_home") if gespielt else None,
                    "punkteGast": zahl(g, "matches_won_away") if gespielt else None})
    return aus


def liga_ergaenzen(bewerbe, quelle, ziel, schreiben):
    """WTTV-Mannschaften mit datenweg macmini: Liga-Ergebnisse nach daten/<saison>/liga/<bid>.json."""
    for bid, konf in bewerbe.items():
        if konf.get("datenweg") != "macmini" or konf.get("verband") != "wttv" or not konf.get("leagueId"):
            continue
        try:
            spiele = liga_spiele(bid, konf, quelle)
        except Exception as e:
            print(f"  {bid}: Liga-Ergebnisse nicht lesbar ({e})")
            continue
        print(f"  {bid}: Liga-Ergebnisse {sum(s['status'] == 'gespielt' for s in spiele)} gespielt von {len(spiele)}")
        if schreiben:
            os.makedirs(os.path.join(ziel, "liga"), exist_ok=True)
            with open(os.path.join(ziel, "liga", f"{bid}.json"), "w", encoding="utf-8") as f:
                json.dump({"bewerb": bid, "leagueId": konf["leagueId"], "spiele": spiele}, f, ensure_ascii=False, indent=1)
                f.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bewerb", action="append", help="nur diesen Bewerb (mehrfach möglich)")
    ap.add_argument("--ausfuehren", action="store_true")
    ap.add_argument("--offline")
    ap.add_argument("--saison", default="2026-27")
    a = ap.parse_args()
    bewerbe, _ = lade_konfiguration(os.path.join(ROOT, "konfiguration", f"{a.saison}.json"))
    auswahl = a.bewerb or [b for b, k in bewerbe.items() if k.get("datenweg") == "action"]
    quelle = Quelle(a.offline)
    ziel = os.path.join(ROOT, "daten", a.saison)
    ok = fehler = 0
    for bid in auswahl:
        konf = bewerbe[bid]
        pfad = os.path.join(ziel, f"{bid}.json")
        alt = json.load(open(pfad, encoding="utf-8")) if os.path.exists(pfad) else None
        try:
            neu, gelesen = abrufen(bid, konf, quelle, alt)
        except Exception as e:
            print(f"  {bid}: FEHLER {e}")
            fehler += 1
            continue
        F, W = pruefe(neu, konf)
        vergleich = lambda d: {k: v for k, v in (d or {}).items() if k != "stand"}
        geaendert = vergleich(neu) != vergleich(alt)
        print(f"  {bid}: {len(neu['spiele'])} Spiele, {gelesen} Spielberichte gelesen, "
              f"{len(F)} Fehler, {len(W)} Warnungen, {'geändert' if geaendert else 'unverändert'}")
        for t in F: print("     FEHLER ", t)
        if F:
            fehler += 1
            continue
        if a.ausfuehren and geaendert:
            os.makedirs(ziel, exist_ok=True)
            with open(pfad, "w", encoding="utf-8") as f:
                json.dump(neu, f, ensure_ascii=False, indent=1)
                f.write("\n")
        ok += 1
    if not a.bewerb:
        liga_ergaenzen(bewerbe, quelle, ziel, a.ausfuehren)
    if not a.ausfuehren:
        print("TESTMODUS: nichts geschrieben. Mit --ausfuehren schreiben.")
    print(f"{ok} von {len(auswahl)} Bewerben in Ordnung; {quelle.abfragen} API-Abfragen")
    sys.exit(1 if ok == 0 else 0)


if __name__ == "__main__":
    main()
