"""Tests für tt-ana/1: python3 -m unittest discover tests"""
import copy, json, os, sys, unittest
HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "tools"))
from ttana_format import pruefe, lade_konfiguration

class Format(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bewerbe, _ = lade_konfiguration(os.path.join(HIER, "..", "konfiguration", "2026-27.json"))
        with open(os.path.join(HIER, "..", "daten", "2026-27", "w1.json"), encoding="utf-8") as f:
            cls.w1 = json.load(f)

    def test_echte_daten_ohne_fehler(self):
        for bid in ("w1", "w2", "v1", "v2", "cupc"):
            with open(os.path.join(HIER, "..", "daten", "2026-27", f"{bid}.json"), encoding="utf-8") as f:
                F, _ = pruefe(json.load(f), self.bewerbe[bid])
            self.assertEqual(F, [], bid)

    def _fehler(self, aendern):
        d = copy.deepcopy(self.w1); aendern(d)
        return pruefe(d, self.bewerbe["w1"])[0]

    def test_falscher_sieger(self):
        def a(d):
            p = next(p for s in d["spiele"] for p in s["partien"] if p["sieger"] == "heim")
            p["sieger"] = "gast"
        self.assertTrue(any("passt nicht" in t for t in self._fehler(a)))

    def test_unbekannter_status(self):
        self.assertTrue(self._fehler(lambda d: d["spiele"][0].update(status="past")))

    def test_gespielt_ohne_endstand(self):
        def a(d):
            s = next(s for s in d["spiele"] if s["status"] == "gespielt"); s["punkteHeim"] = None
        self.assertTrue(any("Endstand fehlt" in t for t in self._fehler(a)))

    def test_falsche_partienummer(self):
        def a(d):
            next(p for s in d["spiele"] for p in s["partien"])["nr"] = "X"
        self.assertTrue(any("Spielordnung" in t for t in self._fehler(a)))

    def test_doppelspiel_braucht_zwei(self):
        def a(d):
            p = next(p for s in d["spiele"] for p in s["partien"] if p["art"] == "Doppel"); p["heim"] = p["heim"][:1]
        self.assertTrue(any("braucht 2" in t for t in self._fehler(a)))

if __name__ == "__main__":
    unittest.main()
