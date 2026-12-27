"""Tests für tools/xttv_abruf.py mit Offline-XML (tests/xml)."""
import json, unittest
from eingefroren import XML, konfiguration
import xttv_abruf as A
from ttana_format import pruefe


class Abruf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bewerbe, _ = konfiguration()
        cls.daten, cls.gelesen = A.abrufen("cupc", cls.bewerbe["cupc"], A.Quelle(XML), None)

    def test_ohne_fehler(self):
        self.assertEqual(pruefe(self.daten, self.bewerbe["cupc"])[0], [])

    def test_alle_spiele(self):
        self.assertEqual(len(self.daten["spiele"]), 22)
        self.assertEqual(self.daten["fokus"], "DOEB1")

    def test_spielbericht_gelesen(self):
        s = next(s for s in self.daten["spiele"] if s["id"] == 455408)
        self.assertEqual(len(s["partien"]), 5)
        self.assertEqual(s["partien"][3]["art"], "Doppel")
        self.assertEqual([p["name"] for p in s["partien"][3]["gast"]], ["Lukas", "Hubert"])
        self.assertEqual(s["partien"][0]["sieger"], "gast")
        self.assertEqual([p["name"] for p in s["aufstellungGast"]], ["Carsten", "Daniel", "Lukas"])

    def test_keine_nachnamen_keine_ids(self):
        text = json.dumps(self.daten, ensure_ascii=False)
        self.assertNotIn("Testa", text)
        self.assertNotIn("999", text)

    def test_fehlender_bericht_ist_nicht_kampflos(self):
        self.assertFalse(any(s["kampflos"] for s in self.daten["spiele"]))

if __name__ == "__main__":
    unittest.main()
