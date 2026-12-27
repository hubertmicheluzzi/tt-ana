#!/usr/bin/env python3
"""Führt einen Schritt der Abruf-Action aus und zeigt bei einem Fehler die erste Fehlerzeile gut sichtbar.

Die Zeile steht dann als rote Meldung ganz oben auf der Seite des Laufs (dorthin führt der Link in der Mail)
und noch einmal am Ende des Protokolls. Der Rückgabewert des Befehls bleibt erhalten.

Aufruf: python3 tools/schritt.py "Tests" python3 -m unittest discover -s tests
"""
import re, subprocess, sys

AUSNAHME = re.compile(r"^\s*([A-Za-z_][\w.]*(Error|Exception|Interrupt|Expired))\b(:.*)?$")
TESTKOPF = re.compile(r"^(FAIL|ERROR): (\S+)")


def erste_fehlerzeile(zeilen):
    """Die Zeile, die den Fehler am besten erklärt: gescheiterter Test, FEHLER-Zeile, Absturz, sonst letzte Zeile."""
    for i, z in enumerate(zeilen):
        m = TESTKOPF.match(z)
        if m:
            grund = next((r.strip() for r in zeilen[i + 1:] if AUSNAHME.match(r)), "")
            return f"Test {m.group(2)} gescheitert" + (f": {grund}" if grund else "")
    for z in zeilen:
        if re.search(r"\bFEHLER\b", z):
            return z.strip()
    for z in zeilen:
        if AUSNAHME.match(z):
            return z.strip()
    return next((z.strip() for z in reversed(zeilen) if z.strip()), "keine Ausgabe")


def meldung(art, titel, text):
    """Meldung für GitHub (art: error oder warning), oben auf der Seite des Laufs sichtbar."""
    text = " ".join(str(text).split())[:500].replace("%", "%25")
    print(f"::{art} title={titel}::{text}", flush=True)


def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    titel, befehl = sys.argv[1], sys.argv[2:]
    zeilen = []
    with subprocess.Popen(befehl, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as p:
        for z in p.stdout:
            print(z, end="", flush=True)
            zeilen.append(z.rstrip("\n"))
    if p.returncode:
        print()
        meldung("error", titel, erste_fehlerzeile(zeilen))
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
