import copy, json, math, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import gen_live
from ttana_format import lade_konfiguration


def spiel(dg, r, heim, gast, a, b):
    return {'id': None, 'durchgang': dg, 'runde': r, 'datum': f'2027-0{2 + r // 5}-{10 + r % 5:02d}', 'zeit': None, 'datumGenau': True,
            'heim': heim, 'gast': gast, 'platztausch': False, 'status': 'gespielt', 'verschobenVon': None, 'kampflos': None,
            'bestaetigt': True, 'punkteHeim': a, 'punkteGast': b, 'aufstellungHeim': [], 'aufstellungGast': [], 'partien': []}


class TestPlayoff(unittest.TestCase):
    def setUp(self):
        self.bewerbe, self.k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        self.konf = self.bewerbe['ugaen1']
        self.punkte = self.k['verbaende']['oettv']['punkte']
        d = json.load(open(os.path.join(ROOT, 'daten', '2026-27', 'ugaen1.json'), encoding='utf-8'))
        # 1. Durchgang fertig spielen: Heim gewinnt 6:4
        for s in d['spiele']:
            if s['status'] != 'gespielt':
                s.update(status='gespielt', punkteHeim=6, punkteGast=4, partien=[])
        self.d = d

    def test_ohne_dg2_normale_tabelle(self):
        self.assertIsNone(gen_live.playoff_tabelle(self.d, self.punkte, self.konf))

    def test_playoff(self):
        d = copy.deepcopy(self.d)
        dg1 = gen_live.tabelle_berechnen(d, self.punkte)
        F = d['fokus']
        p_f = next(z['platz'] for z in dg1 if z['mannschaft'] == F)
        von = 1 if p_f <= 8 else 9
        gruppe = [z['mannschaft'] for z in dg1 if von <= z['platz'] <= von + 7]
        andere = [m for m in gruppe if m != F]
        d['spiele'].append(spiel(2, 1, F, andere[0], 6, 2))          # Sieg: 3 Punkte
        d['spiele'].append(spiel(2, 2, andere[1], F, 5, 5))          # Remis: 2 Punkte
        tab, quelle = gen_live.aktuelle_tabelle(d, self.punkte, self.konf)
        self.assertEqual(len(tab), 8)
        self.assertEqual({z['mannschaft'] for z in tab}, set(gruppe))
        self.assertEqual(tab[0]['platz'], von)
        eig = next(z for z in tab if z['mannschaft'] == F)
        dg1_p = next(z['punkte'] for z in dg1 if z['mannschaft'] == F)
        self.assertEqual(eig['bonus'], math.ceil(dg1_p / 2))
        self.assertEqual(eig['punkte'], math.ceil(dg1_p / 2) + 3 + 2)
        self.assertIn('Play-off', quelle)
        html, info = gen_live.bauen('ugaen1', self.konf, self.k, d, open(os.path.join(ROOT, 'vorlagen', 'live.html'), encoding='utf-8').read(), self.bewerbe)
        self.assertIn('Bonus', html)
        self.assertEqual(info['punkte'], eig['punkte'])


if __name__ == '__main__':
    unittest.main()
