"""Tests für tt-ana/1: python3 -m unittest discover tests"""
import copy, unittest
from eingefroren import konfiguration, lade
from ttana_format import pruefe

class Format(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bewerbe, _ = konfiguration()
        cls.w1 = lade("w1")

    def test_echte_daten_ohne_fehler(self):
        for bid in ("w1", "w2", "v1", "v2", "cupc"):
            F, _ = pruefe(lade(bid), self.bewerbe[bid])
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
