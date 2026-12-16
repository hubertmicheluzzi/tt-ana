import json, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import analyse
from ttana_format import lade_konfiguration


class TestAnalyse(unittest.TestCase):
    def test_zusammenfassung_ohne_interna(self):
        bewerbe, k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        for bid in bewerbe:
            pfad = os.path.join(ROOT, 'daten', '2026-27', f'{bid}.json')
            if not os.path.exists(pfad):
                continue
            d = json.load(open(pfad, encoding='utf-8'))
            t = analyse.zusammenfassung(bid, bewerbe[bid], k, d, '2026-12-01')
            self.assertIn(d['fokus'], t)
            self.assertNotIn('xttvId', t)
            self.assertLess(len(t), 40000, 'Daten für Claude zu lang (Kosten)')

    def test_html_escaped(self):
        h = analyse.nach_html('## Kurzfazit\n**gut** <script>x</script>\n- a & b')
        self.assertIn('<h2>Kurzfazit</h2>', h)
        self.assertIn('<strong>gut</strong>', h)
        self.assertNotIn('<script>', h)
        self.assertIn('<li>a &amp; b</li>', h)

    def test_spielstaerke_v1(self):
        bewerbe, k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        d = json.load(open(os.path.join(ROOT, 'daten', '2026-27', 'v1.json'), encoding='utf-8'))
        t = analyse.spielstaerke_text(bewerbe['v1'], d, '2026-27')
        self.assertIn('Erik + Georg + Richi = 47189', t)   # Huberts Beispiel: nicht erlaubt
        self.assertIn('45500', t)

    def test_durchgang_v1(self):
        # echter Fall 16.12.2026: DÖB 1 hat DG1 mit R11 beendet, R7 spielfrei, Klasse 54 von 55
        bewerbe, k = lade_konfiguration(os.path.join(ROOT, 'konfiguration', '2026-27.json'))
        d = json.load(open(os.path.join(ROOT, 'daten', '2026-27', 'v1.json'), encoding='utf-8'))
        t = analyse.zusammenfassung('v1', bewerbe['v1'], k, d, '2026-12-16')
        if '16.12.2026' not in t:
            self.skipTest('Daten von V1 haben sich seit dem 16.12. geändert')
        self.assertIn('DURCHGANG: 1. Durchgang für DÖB 1 abgeschlossen (10 von 10 Spielen, R7 spielfrei', t)
        self.assertIn('KLASSE: 1. Durchgang zu 54 von 55 Spielen gespielt', t)
        self.assertIn('Tabelle vorläufig', t)

    def test_durchgang_rechnung(self):
        # 3 Mannschaften, nur eigene Spiele (wie VÖB): 3 Runden, A hat R3 frei; Tabelle mit allen 3 Spielen -> vollständig
        def sp(r, h, g, st='gespielt'):
            return {'durchgang': 1, 'runde': r, 'datum': f'2026-10-0{r}', 'heim': h, 'gast': g, 'status': st,
                    'punkteHeim': 6 if st == 'gespielt' else None, 'punkteGast': 2 if st == 'gespielt' else None,
                    'bestaetigt': True, 'partien': []}
        d = {'fokus': 'A', 'spiele': [sp(1, 'A', 'B'), sp(2, 'C', 'A')]}
        zeilen = [{'mannschaft': m, 'spiele': 2} for m in 'ABC']
        t = '\n'.join(analyse.durchgang_text({'typ': 'meisterschaft'}, d, zeilen))
        self.assertIn('abgeschlossen (2 von 2 Spielen, R3 spielfrei)', t)
        self.assertIn('Tabelle = Endstand Hinrunde', t)
        zeilen[1]['spiele'] = 1; zeilen[2]['spiele'] = 1
        t = '\n'.join(analyse.durchgang_text({'typ': 'meisterschaft'}, d, zeilen))
        self.assertIn('2 von 3 Spielen gespielt', t)
        self.assertIn('Tabelle vorläufig', t)
        d['spiele'][1] = sp(2, 'C', 'A', 'geplant')
        t = '\n'.join(analyse.durchgang_text({'typ': 'meisterschaft'}, d, zeilen))
        self.assertIn('läuft (1 von 2 Spielen gespielt, R3 spielfrei, offen: R2)', t)

    def test_beschriftung_unbestaetigt(self):
        h = analyse.seite('v1', {'label': 'V1'}, '#000', 'x', '16.12.2026 01:38', '1-10', '2026-12-16 01:38', '1-11')
        self.assertIn('Stand nach DG1 R11 (R11 noch unbestätigt)', h)
        self.assertIn('content="1-10|2026-12-16 01:38|1-11"', h)
        h = analyse.seite('v1', {'label': 'V1'}, '#000', 'x', '16.12.2026 01:38', '1-11', '2026-12-16 01:38', '1-11')
        self.assertIn('Stand nach DG1 R11 ·', h)
        self.assertIn('content="1-11|2026-12-16 01:38"', h)


class TestAnalyseStand(unittest.TestCase):
    def test_faellig(self):
        import analyse_stand as a
        r = [{'dg': 1, 'r': 8, 'datum': '2026-12-04'}]
        self.assertTrue(a.faellig(None, r, False))
        self.assertFalse(a.faellig(None, [], False))
        self.assertFalse(a.faellig(('1-8', '2026-12-05 10:00'), r, False))
        self.assertTrue(a.faellig(('1-7', '2026-12-05 10:00'), r, False))
        self.assertTrue(a.faellig(('', '2026-12-01 10:00'), r, False))       # alte Seite ohne Marke
        self.assertFalse(a.faellig(('', '2026-12-05 10:00'), r, False))
        self.assertFalse(a.faellig(('r8', '2026-12-05 10:00'), r, True))
        self.assertEqual(a.archiv_name('w2', ('', '2026-12-01 17:59')), 'analyse_w2_2026-12-01.html')
        self.assertEqual(a.runde_text('1-8'), 'DG1 R8')
        # Analyse enthielt R9 schon unbestätigt: Bestätigung von R9 löst keine neue Analyse aus
        r9 = [{'dg': 1, 'r': 9, 'datum': '2026-12-10'}]
        self.assertFalse(a.faellig(('1-8', '2026-12-11 10:00', '1-9'), r9, False))
        self.assertTrue(a.faellig(('1-8', '2026-12-11 10:00', '1-9'), [{'dg': 1, 'r': 10, 'datum': '2026-12-17'}], False))
        self.assertEqual(a.archiv_name('v1', ('1-8', '2026-12-11 10:00', '1-9')), 'analyse_v1_1-9.html')
        self.assertEqual(a.beschriftung('1-8', '1-10'), 'DG1 R10 (R9–R10 noch unbestätigt)')
        self.assertEqual(a.beschriftung('1-10', ''), 'DG1 R10')


if __name__ == '__main__':
    unittest.main()
