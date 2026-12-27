import unittest

from eingefroren import konfiguration, lade
import verlauf_seite


class TestVerlauf(unittest.TestCase):
    def test_seite(self):
        bewerbe, k = konfiguration()
        alle = {b: lade(b) for b in bewerbe}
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
        bewerbe, k = konfiguration()
        h = regeln_seite.bauen(bewerbe, k)
        self.assertIn('noindex', h)
        self.assertIn('45.500', h)
        self.assertIn('Doppel-K.O.', h)


if __name__ == '__main__':
    unittest.main()
