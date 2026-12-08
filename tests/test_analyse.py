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


if __name__ == '__main__':
    unittest.main()
