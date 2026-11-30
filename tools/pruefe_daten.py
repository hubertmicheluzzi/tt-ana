#!/usr/bin/env python3
"""Prüft tt-ana/1-Dateien gegen Format und Saison-Konfiguration. Liest nur, ändert nichts.

Aufruf: python3 tools/pruefe_daten.py daten/2026-27/*.json
Rückgabe: 0 = in Ordnung (Warnungen erlaubt), 1 = Fehler gefunden.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ttana_format import pruefe, lade_konfiguration

def main(pfade):
    hier = os.path.dirname(os.path.abspath(__file__))
    fehler_gesamt = 0
    for pfad in pfade:
        with open(pfad, encoding="utf-8") as f:
            d = json.load(f)
        saison = str(d.get("saison", "")).replace("/", "-")
        konf_pfad = os.path.join(hier, "..", "konfiguration", f"{saison}.json")
        bewerbe, _ = lade_konfiguration(konf_pfad) if os.path.exists(konf_pfad) else ({}, None)
        konf = bewerbe.get(d.get("bewerb"))
        F, W = pruefe(d, konf)
        if konf is None:
            W.insert(0, f"Bewerb {d.get('bewerb')!r} nicht in der Saison-Konfiguration")
        print(f"{pfad}: {len(d.get('spiele', []))} Spiele, {len(F)} Fehler, {len(W)} Warnungen")
        for t in F: print("  FEHLER  ", t)
        for t in W: print("  Warnung ", t)
        fehler_gesamt += len(F)
    return 1 if fehler_gesamt else 0

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]))
