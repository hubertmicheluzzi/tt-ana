#!/usr/bin/env python3
"""Wandelt die bisherigen Daten in tt-ana/1 um: doeb-termine (W1, W2, V1, V2) und cup (Cup C).

Testmodus (Standard): zeigt nur, was entstehen würde, schreibt nichts.
Scharf:               --ausfuehren  schreibt daten/<saison>/<bewerb>.json

Aufruf: python3 tools/umwandeln_alt.py --doeb <doeb-termine/data> [--cup <cup/data>] [--ausfuehren]
In der Abruf-Action nur mit --doeb (Cup C kommt dort direkt von der API).
Zweck: das Format an echten Daten erproben. Später liefern Mac mini und Action direkt tt-ana/1.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttana_format import FORMAT, pruefe, lade_konfiguration

STATUS = {"past": "gespielt", "upcoming": "geplant"}


def spieler(text):
    return [{"name": n.strip(), "xttvId": None} for n in text.split("/")] if text else []


def tabelle_neu(t, quelle, nach_runde):
    return {"durchgang": 1, "nachRunde": nach_runde, "datum": t["stand"], "quelle": quelle,
            "zeilen": [{k: z[k] for k in ("platz", "mannschaft", "spiele", "siege", "unentschieden",
                                          "niederlagen", "einzel", "punkte")} for z in t["tabelle"]]}


def aus_doeb(bid, konf, termine, tabellen, stand, liga=None, alt_tabellen=None):
    F = konf["fokus"]
    codes, spiele = {F}, []
    for s in termine["spiele"]:
        heim, gast = (F, s["gegner"]) if s["ha"] == "H" else (s["gegner"], F)
        codes.add(s["gegner"])
        fh = s["ha"] == "H"
        pe, pg = s["punkteEigen"], s["punkteGegner"]
        partien = []
        for e in s.get("einzel") or []:
            eig, geg = spieler(e["spieler"]), spieler(e["gegner"])
            a, b = e["saetze"].split(":") if e.get("saetze") else (None, None)
            partien.append({
                "nr": e["nr"], "art": e["art"],
                "heim": eig if fh else geg, "gast": geg if fh else eig,
                "saetze": e["saetze"] if fh or not e.get("saetze") else f"{b}:{a}",
                "saetzeDetail": None,
                "sieger": None if e.get("sieg") is None else ("heim" if e["sieg"] == fh else "gast"),
                "ersatz": None})
        aufst = [{"name": n.strip(), "xttvId": None} for n in (s.get("spieler") or "").split(",") if n.strip()]
        spiele.append({
            "id": None, "durchgang": s["durchgang"], "runde": s["runde"],
            "datum": s["datum"], "zeit": s.get("zeit"), "datumGenau": s.get("datumGenau", True),
            "heim": heim, "gast": gast, "platztausch": s.get("hinweis") == "PT",
            "status": STATUS.get(s["status"], s["status"]), "verschobenVon": None, "kampflos": None,
            "bestaetigt": s.get("bestaetigt", False),
            "punkteHeim": pe if fh else pg, "punkteGast": pg if fh else pe,
            "aufstellungHeim": aufst if fh else [], "aufstellungGast": [] if fh else aufst,
            "partien": partien})
    # Spiele der übrigen Liga (nur Ergebnisse, aus XTTV über die Action), damit Tabellen je Runde stimmen
    for s in liga or []:
        if F in (s["heim"], s["gast"]):
            continue
        codes.update((s["heim"], s["gast"]))
        spiele.append(dict(s, id=None, zeit=None, datumGenau=True, platztausch=False, verschobenVon=None, kampflos=None,
                           bestaetigt=s["status"] == "gespielt", aufstellungHeim=[], aufstellungGast=[], partien=[]))
    # Tabellen-Stände sammeln: frühere Stände (andere Runde) bleiben erhalten
    tabs = [t for t in (alt_tabellen or [])]
    if tabellen:
        for z in tabellen["tabelle"]:
            codes.add(z["mannschaft"])
        nach = max([s["runde"] for s in spiele if s["status"] == "gespielt" and F in (s["heim"], s["gast"])] or [0])
        tabs = [t for t in tabs if (t["durchgang"], t["nachRunde"]) != (1, nach)]
        tabs.append(tabelle_neu(tabellen, "berechnet" if konf["verband"] == "wttv" else "xttv", nach))
        tabs.sort(key=lambda t: (t["durchgang"], t["nachRunde"]))
    return {"format": FORMAT, "stand": stand, "quelle": "macmini-nextcloud", "saison": "2026/27",
            "bewerb": bid, "fokus": F,
            "mannschaften": [{"code": c, "name": None, "xttvId": None} for c in sorted(codes)],
            "spiele": sorted(spiele, key=lambda x: (x["durchgang"], x["runde"], x["datum"])), "tabellen": tabs}


def aus_cup(bid, konf, cup):
    def iso(d):
        t, m, j = d.split(".")
        return f"{j}-{m}-{t}"
    spiele = []
    for s in cup["spiele"]:
        partien = [{"nr": e["nr"], "art": e["art"], "heim": spieler(e["heim"]), "gast": spieler(e["gast"]),
                    "saetze": e.get("saetze"), "saetzeDetail": None,
                    "sieger": {"H": "heim", "G": "gast"}.get(e.get("sieger")), "ersatz": None}
                   for e in s.get("einzel") or []]
        spiele.append({
            "id": s["gameId"], "durchgang": 1, "runde": s["runde"], "datum": iso(s["datum"]),
            "zeit": s.get("zeit") or None, "datumGenau": True, "heim": s["heim"], "gast": s["gast"],
            "platztausch": False, "status": "gespielt" if s["gespielt"] else "geplant",
            "verschobenVon": None, "kampflos": None, "bestaetigt": s["bestaetigt"],
            "punkteHeim": s["punkteHeim"] if s["gespielt"] else None,
            "punkteGast": s["punkteGast"] if s["gespielt"] else None,
            "aufstellungHeim": [], "aufstellungGast": [], "partien": partien})
    return {"format": FORMAT, "stand": cup["stand"], "quelle": "xttv-api", "saison": "2026/27",
            "bewerb": bid, "fokus": konf["fokus"],
            "mannschaften": [{"code": m["code"], "name": m.get("verein"), "xttvId": m["id"]} for m in cup["mannschaften"]],
            "spiele": spiele, "tabellen": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doeb", required=True)
    ap.add_argument("--cup")
    ap.add_argument("--ausfuehren", action="store_true")
    a = ap.parse_args()
    hier = os.path.dirname(os.path.abspath(__file__))
    bewerbe, _ = lade_konfiguration(os.path.join(hier, "..", "konfiguration", "2026-27.json"))
    termine = json.load(open(os.path.join(a.doeb, "termine.json"), encoding="utf-8"))
    tabellen = json.load(open(os.path.join(a.doeb, "tabellen.json"), encoding="utf-8"))
    ergebnis = {}
    daten_ordner = os.path.join(hier, "..", "daten", "2026-27")
    def lies(*teile):
        p = os.path.join(daten_ordner, *teile)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    for bid in ("w1", "w2", "v1", "v2"):
        ergebnis[bid] = aus_doeb(bid, bewerbe[bid], termine["bewerbe"][bid], tabellen["bewerbe"].get(bid), termine["stand"],
                                 liga=lies("liga", f"{bid}.json").get("spiele"), alt_tabellen=lies(f"{bid}.json").get("tabellen"))
    if a.cup:
        ergebnis["cupc"] = aus_cup("cupc", bewerbe["cupc"], json.load(open(os.path.join(a.cup, "c.json"), encoding="utf-8")))
    ziel = os.path.join(hier, "..", "daten", "2026-27")
    fehler = 0
    for bid, d in ergebnis.items():
        F, W = pruefe(d, bewerbe[bid])
        fehler += len(F)
        print(f"{bid}: {len(d['spiele'])} Spiele, {sum(len(s['partien']) for s in d['spiele'])} Partien, "
              f"{len(d['tabellen'])} Tabelle(n) · {len(F)} Fehler, {len(W)} Warnungen")
        for t in F + W: print("   ", t)
    # geplante Aufstellungen aller doeb-termine-Bewerbe (auch Cups) für die Übersichtsseite
    KENNUNG = {"cupsenb": "wcupsenb"}
    geplant = {"quelle": "doeb-termine/data/termine.json", "stand": termine.get("stand"), "bewerbe": {}}
    for bid, b in termine["bewerbe"].items():
        liste = [{"durchgang": s.get("durchgang"), "runde": s.get("runde"), "datum": s.get("datum"), "gegner": s.get("gegner"),
                  "spieler": [n.strip() for n in s["spieler"].split(",") if n.strip()]}
                 for s in b.get("spiele", []) if s.get("status") == "upcoming" and s.get("spieler")]
        geplant["bewerbe"][KENNUNG.get(bid, bid)] = liste
    print(f"geplante Aufstellungen: {sum(len(v) for v in geplant['bewerbe'].values())}")
    if not a.ausfuehren:
        print("TESTMODUS: nichts geschrieben. Mit --ausfuehren schreiben.")
        return
    os.makedirs(os.path.join(daten_ordner, "geplant"), exist_ok=True)
    with open(os.path.join(daten_ordner, "geplant", "aufstellungen.json"), "w", encoding="utf-8") as f:
        json.dump(geplant, f, ensure_ascii=False, indent=1)
        f.write("\n")
    if fehler:
        print("ABBRUCH: Fehler gefunden, nichts geschrieben."); sys.exit(1)
    os.makedirs(ziel, exist_ok=True)
    for bid, d in ergebnis.items():
        with open(os.path.join(ziel, f"{bid}.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.write("\n")
    print(f"Geschrieben: {len(ergebnis)} Dateien nach daten/2026-27/")

if __name__ == "__main__":
    main()
