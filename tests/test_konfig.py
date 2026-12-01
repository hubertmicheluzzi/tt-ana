import json, os, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import konfig_anlegen
from xttv_abruf import Quelle


def eingabe(saison):
    k = json.load(open(os.path.join(ROOT, 'konfiguration', '2026-27.json'), encoding='utf-8'))
    art = {('wttv', 'meisterschaft'): 'wttv', ('wttv', 'cup'): 'cup', ('voeb', 'meisterschaft'): 'voeb', ('oettv', 'meisterschaft'): 'oettv', ('wttv', 'nachwuchs'): 'nachwuchs'}
    return {'format': 'tt-ana-setup/1', 'saison': saison, 'mannschaften': [
        {'name': b['label'], 'bereich': art[(b['verband'], b['typ'])], 'liga': b['liga'], 'verein': b['verein'], 'kuerzel': b['fokus'],
         'leagueId': b['leagueId'], 'teamId': b['teamId'], 'einzel': (b.get('grenzen') or {}).get('einzel'),
         'summe3': (b.get('grenzen') or {}).get('summe3'), 'datenweg': b['datenweg']} for b in k['bewerbe']]}, k


class TestKonfig(unittest.TestCase):
    def test_probelauf_gleich(self):
        e, alt = eingabe('2026/27')
        neu, fehler, _ = konfig_anlegen.anlegen(e, Quelle(os.path.join(ROOT, 'tests', 'xml')))
        self.assertEqual(fehler, [])
        self.assertTrue(all('gleich wie bisher' in z for z in konfig_anlegen.vergleich(neu, alt)))
        ug = next(b for b in neu['bewerbe'] if b['label'] == 'UGÄN1')
        self.assertEqual(ug['playoff']['leagueIds'], [])
        self.assertEqual(ug['partien'], [str(i) for i in range(1, 11)])

    def test_fehler_und_links(self):
        e, _ = eingabe('2027/28')
        e['mannschaften'][4]['kuerzel'] = 'DOEB9'
        e['mannschaften'].append({'name': 'W3', 'bereich': 'wttv', 'liga': 'Gruppe III', 'kuerzel': 'DOEB8',
                                  'links': 'https://oettv.xttv.at/ed/index.php?lid=9001'})
        neu, fehler, hinweise = konfig_anlegen.anlegen(e, Quelle(os.path.join(ROOT, 'tests', 'xml')))
        self.assertTrue(any('DOEB9' in f for f in fehler))
        w3 = neu['bewerbe'][-1]
        self.assertEqual((w3['id'], w3['leagueId'], w3['datenweg']), ('w3', 9001, 'action'))

    def test_nachwuchs(self):
        e, _ = eingabe('2027/28')
        e['mannschaften'].append({'name': 'W U15', 'bereich': 'nachwuchs', 'liga': 'U15', 'kuerzel': 'DOEB1', 'einzel': 900})
        neu, fehler, _ = konfig_anlegen.anlegen(e)
        u = neu['bewerbe'][-1]
        self.assertEqual(fehler, [])
        self.assertEqual((u['id'], u['verband'], u['typ'], u['datenweg']), ('wu15', 'wttv', 'nachwuchs', 'action'))
        self.assertNotIn('grenzen', u)                       # Nachwuchs: keine Spielstärke-Grenze
        self.assertIn('partien', u)                          # Spielsystem aus der WTTV-Vorlage

    def test_ergaenzen(self):
        import subprocess, tempfile
        e, _ = eingabe('2026/27')
        e['mannschaften'].append({'name': 'W3', 'bereich': 'wttv', 'liga': 'Gruppe III', 'kuerzel': 'DOEB8', 'leagueId': 9001})
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
            json.dump(e, f)
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'konfig_anlegen.py'), f.name], capture_output=True, text=True)
        os.unlink(f.name)
        self.assertIn('Ergänzt um 1 Mannschaft(en): W3', r.stdout)
        self.assertIn('TESTMODUS', r.stdout)      # ohne --ausfuehren bleibt alles unverändert


if __name__ == '__main__':
    unittest.main()
