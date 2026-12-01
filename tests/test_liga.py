import json, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import gen_live, umwandeln_alt
from ttana_format import pruefe
from gen_live import lade_konfiguration

PUNKTE = {'sieg': 2, 'unentschieden': 1, 'niederlage': 0, 'nichtAngetreten': 0}


class TestLigaTabelle(unittest.TestCase):
    def setUp(self):
        self.bewerbe, _ = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        self.konf = self.bewerbe['w1']
        F = self.konf['fokus']
        self.termine = {'spiele': [
            {'gegner': g, 'ha': 'H', 'punkteEigen': 6, 'punkteGegner': 2, 'einzel': [], 'spieler': 'Richi, Max, Bary',
             'durchgang': 1, 'runde': r, 'datum': f'2026-10-0{r}', 'status': 'gespielt', 'bestaetigt': True}
            for r, g in ((1, 'AAA1'), (2, 'BBB1'))]}
        self.liga = [{'durchgang': 1, 'runde': r, 'datum': f'2026-10-0{r}', 'heim': h, 'gast': g, 'status': 'gespielt',
                      'punkteHeim': 6, 'punkteGast': 4} for r, h, g in ((1, 'BBB1', 'CCC1'), (2, 'AAA1', 'CCC1'))]
        self.liga.append({'durchgang': 1, 'runde': 1, 'datum': '2026-10-01', 'heim': F, 'gast': 'AAA1', 'status': 'gespielt',
                          'punkteHeim': 6, 'punkteGast': 2})   # eigenes Spiel: kommt vom Mac mini, nicht doppelt

    def test_nur_eigene_spiele_keine_tabelle(self):
        d = umwandeln_alt.aus_doeb('w1', self.konf, self.termine, None, '2026-10-05')
        tab, quelle = gen_live.aktuelle_tabelle(gen_live.schnitt(d, 1, 1, '2026-10-01'), PUNKTE, self.konf)
        self.assertEqual(tab, [])

    def test_liga_ergibt_tabelle_je_runde(self):
        d = umwandeln_alt.aus_doeb('w1', self.konf, self.termine, None, '2026-10-05', liga=self.liga)
        self.assertEqual(len(d['spiele']), 4)
        self.assertEqual(pruefe(d, self.konf)[0], [])
        tab, _ = gen_live.aktuelle_tabelle(gen_live.schnitt(d, 1, 1, '2026-10-01'), PUNKTE, self.konf)
        self.assertEqual({z['mannschaft']: z['spiele'] for z in tab}, {self.konf['fokus']: 1, 'AAA1': 1, 'BBB1': 1, 'CCC1': 1})
        tab, _ = gen_live.aktuelle_tabelle(gen_live.schnitt(d, 1, 2, '2026-10-02'), PUNKTE, self.konf)
        self.assertEqual(sorted(z['spiele'] for z in tab), [2, 2, 2, 2])

    def test_tabellenstaende_bleiben(self):
        t = {'stand': '2026-10-01', 'tabelle': [{'platz': 1, 'mannschaft': 'AAA1', 'spiele': 1, 'siege': 1, 'unentschieden': 0,
                                                 'niederlagen': 0, 'einzel': '6:2', 'punkte': 2}]}
        d1 = umwandeln_alt.aus_doeb('w1', self.konf, dict(self.termine, spiele=self.termine['spiele'][:1]), t, '2026-10-01')
        d2 = umwandeln_alt.aus_doeb('w1', self.konf, self.termine, dict(t, stand='2026-10-02'), '2026-10-02', alt_tabellen=d1['tabellen'])
        self.assertEqual([x['nachRunde'] for x in d2['tabellen']], [1, 2])


if __name__ == '__main__':
    unittest.main()
