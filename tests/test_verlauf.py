import json, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import gen_live  # noqa: F401  (lädt den Pfad)
import verlauf_seite
from ttana_format import lade_konfiguration


class TestVerlauf(unittest.TestCase):
    def test_seite(self):
        bewerbe, k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        alle = {b: json.load(open(os.path.join(ROOT, 'daten', '2026-27', f'{b}.json'), encoding='utf-8'))
                for b in bewerbe if os.path.exists(os.path.join(ROOT, 'daten', '2026-27', f'{b}.json'))}
        h = verlauf_seite.bauen(alle, bewerbe, k)
        self.assertIn('noindex', h)
        for b in alle:
            self.assertIn(f'>{bewerbe[b]["label"]}: ', h)

    def test_wert_wie_suana(self):
        self.assertAlmostEqual(verlauf_seite.wert(6, 4), 2.2)
        self.assertEqual(verlauf_seite.wert(5, 5), 1)
        self.assertAlmostEqual(verlauf_seite.wert(1, 6), -0.5)


    def test_regeln(self):
        import regeln_seite
        bewerbe, k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        h = regeln_seite.bauen(bewerbe, k)
        self.assertIn('noindex', h)
        self.assertIn('45.500', h)
        self.assertIn('Doppel-K.O.', h)


if __name__ == '__main__':
    unittest.main()
