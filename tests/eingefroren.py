"""Eingefrorener Stand für die Tests (tests/daten, Kopie vom 26.12.2026).

Tests lesen nie daten/ oder konfiguration/: dort ändert jeder Abruf und jede neue Mannschaft etwas.
Die laufenden Daten prüft im Abruf der Schritt "Daten prüfen" (tools/pruefe_daten.py).
Neue Kopie nur bewusst anlegen und dann die erwarteten Werte in den Tests anpassen.
"""
import json, os, sys

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
DATEN = os.path.join(HIER, "daten")            # enthält 2026-27/ und konfiguration/
XML = os.path.join(HIER, "xml")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ttana_format import lade_konfiguration


def konfiguration():
    return lade_konfiguration(os.path.join(DATEN, "konfiguration", "2026-27.json"))


def lade(bid):
    with open(os.path.join(DATEN, "2026-27", f"{bid}.json"), encoding="utf-8") as f:
        return json.load(f)


def vorlage():
    with open(os.path.join(ROOT, "vorlagen", "live.html"), encoding="utf-8") as f:
        return f.read()
