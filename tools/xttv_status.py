#!/usr/bin/env python3
"""Merkt sich, ob die XTTV-API erreichbar ist (daten/status/xttv.json).

Nicht erreichbar ist kein Fehler: der Abruf bleibt grün und die alten Daten bleiben. Erst wenn die API länger als
ROT_STUNDEN nicht antwortet (gerechnet ab dem ersten vergeblichen Abruf), endet der Lauf rot.
"""
import json, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROT_STUNDEN = 24
FORMAT = "tt-ana-xttv/1"


def _text(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _zeit(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


def lies(pfad):
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def neu(alt, erreichbar, jetzt):
    """letzterErfolg = letzter gelungener Abruf, ausfallSeit = erster vergeblicher Abruf danach."""
    alt = alt or {}
    if erreichbar:
        return {"format": FORMAT, "erreichbar": True, "letzterErfolg": _text(jetzt), "ausfallSeit": None}
    return {"format": FORMAT, "erreichbar": False, "letzterErfolg": alt.get("letzterErfolg"),
            "ausfallSeit": alt.get("ausfallSeit") or _text(jetzt)}


def schreibe(pfad, status):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)
        f.write("\n")


def zu_lange(status, jetzt):
    return not status["erreichbar"] and (jetzt - _zeit(status["ausfallSeit"])).total_seconds() > ROT_STUNDEN * 3600


def hinweis(status):
    """Satz fürs Protokoll, Zeiten in Wiener Zeit."""
    wien = lambda t: _zeit(t).astimezone(ZoneInfo("Europe/Vienna")).strftime("%d.%m.%Y %H:%M") if t else "unbekannt"
    return f"XTTV nicht erreichbar seit {wien(status['ausfallSeit'])}, letzter Stand von {wien(status['letzterErfolg'])}"
