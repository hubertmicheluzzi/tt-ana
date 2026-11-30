"""Gemeinsame Konstanten und Prüfungen für das Datenformat tt-ana/1 (nur Standardbibliothek)."""
import json, re

FORMAT = "tt-ana/1"
STATUS = {"geplant", "gespielt", "verschoben", "abgesagt"}
SIEGER = {"heim", "gast", None}
DATUM = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ZEIT = re.compile(r"^\d{2}:\d{2}$")
SAETZE = re.compile(r"^\d+:\d+$")


def lade_konfiguration(pfad):
    with open(pfad, encoding="utf-8") as f:
        k = json.load(f)
    return {b["id"]: b for b in k["bewerbe"]}, k


def pruefe(daten, bewerb_konf=None):
    """Liefert (fehler, warnungen) als Listen von Texten. Ändert nichts."""
    F, W = [], []
    def f(t): F.append(t)
    def w(t): W.append(t)

    for feld in ("format", "stand", "quelle", "saison", "bewerb", "fokus", "mannschaften", "spiele", "tabellen"):
        if feld not in daten:
            f(f"Feld fehlt: {feld}")
    if F:
        return F, W
    if daten["format"] != FORMAT:
        f(f"format ist {daten['format']!r}, erwartet {FORMAT!r}")
    codes = {m["code"] for m in daten["mannschaften"]}
    if daten["fokus"] not in codes:
        f(f"fokus {daten['fokus']!r} fehlt in mannschaften")
    erlaubte_nr = set(bewerb_konf["partien"]) if bewerb_konf and bewerb_konf.get("partien") else None

    gesehen = set()
    for i, s in enumerate(daten["spiele"]):
        o = f"Spiel {i + 1} (DG{s.get('durchgang')} R{s.get('runde')})"
        schluessel = (s.get("durchgang"), s.get("runde"), s.get("heim"), s.get("gast"))
        if schluessel in gesehen:
            f(f"{o}: doppelt")
        gesehen.add(schluessel)
        if s.get("durchgang") not in (1, 2):
            f(f"{o}: durchgang muss 1 oder 2 sein")
        if not DATUM.match(str(s.get("datum"))):
            f(f"{o}: datum {s.get('datum')!r} ist kein ISO-Datum")
        if s.get("zeit") is not None and not ZEIT.match(str(s["zeit"])):
            f(f"{o}: zeit {s['zeit']!r} ungültig")
        for seite in ("heim", "gast"):
            if s.get(seite) not in codes:
                f(f"{o}: {seite} {s.get(seite)!r} fehlt in mannschaften")
        if s.get("status") not in STATUS:
            f(f"{o}: status {s.get('status')!r} ungültig")
        if s.get("kampflos") not in (None, "heim", "gast"):
            f(f"{o}: kampflos {s.get('kampflos')!r} ungültig")
        ph, pg = s.get("punkteHeim"), s.get("punkteGast")
        if s.get("status") == "gespielt" and (ph is None or pg is None):
            f(f"{o}: gespielt, aber Endstand fehlt")
        if s.get("status") == "geplant" and (ph is not None or s.get("partien")):
            w(f"{o}: geplant, hat aber schon Ergebnisse")
        siege = {"heim": 0, "gast": 0}
        for p in s.get("partien") or []:
            po = f"{o} Partie {p.get('nr')}"
            if erlaubte_nr and p.get("nr") not in erlaubte_nr and p.get("ersatz") is None:
                f(f"{po}: Nummer nicht in der Spielordnung des Bewerbs")
            if p.get("art") not in ("Einzel", "Doppel"):
                f(f"{po}: art {p.get('art')!r} ungültig")
            n = 1 if p.get("art") == "Einzel" else 2
            for seite in ("heim", "gast"):
                if len(p.get(seite) or []) != n:
                    f(f"{po}: {seite} braucht {n} Spieler")
            sa = p.get("saetze")
            if sa is not None:
                if not SAETZE.match(sa):
                    f(f"{po}: saetze {sa!r} ungültig")
                else:
                    a, b = map(int, sa.split(":"))
                    erwartet = "heim" if a > b else "gast" if b > a else None
                    if p.get("sieger") != erwartet:
                        f(f"{po}: sieger {p.get('sieger')!r} passt nicht zu {sa}")
            if p.get("sieger") in siege:
                siege[p["sieger"]] += 1
        if s.get("partien") and ph is not None and (siege["heim"], siege["gast"]) != (ph, pg) and not s.get("kampflos"):
            w(f"{o}: Endstand {ph}:{pg}, Partien ergeben {siege['heim']}:{siege['gast']}")

    for t in daten["tabellen"]:
        if not DATUM.match(str(t.get("datum"))):
            f(f"Tabelle nach R{t.get('nachRunde')}: datum ungültig")
        if t.get("quelle") not in ("xttv", "berechnet"):
            f(f"Tabelle nach R{t.get('nachRunde')}: quelle muss xttv oder berechnet sein")
        if daten["fokus"] not in {z["mannschaft"] for z in t.get("zeilen", [])}:
            w(f"Tabelle nach R{t.get('nachRunde')}: Fokus-Mannschaft fehlt")
    return F, W
