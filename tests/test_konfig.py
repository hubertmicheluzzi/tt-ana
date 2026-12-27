import contextlib, io, json, os, tempfile, unittest
from unittest import mock

from eingefroren import DATEN, XML
import konfig_anlegen
from xttv_abruf import Quelle


def eingabe(saison):
    with open(os.path.join(DATEN, 'konfiguration', '2026-27.json'), encoding='utf-8') as f:
        k = json.load(f)
    art = {('wttv', 'meisterschaft'): 'wttv', ('wttv', 'cup'): 'cup', ('voeb', 'meisterschaft'): 'voeb', ('oettv', 'meisterschaft'): 'oettv', ('wttv', 'nachwuchs'): 'nachwuchs'}
    return {'format': 'tt-ana-setup/1', 'saison': saison, 'mannschaften': [
        {'name': b['label'], 'bereich': art[(b['verband'], b['typ'])], 'liga': b['liga'], 'verein': b['verein'], 'kuerzel': b['fokus'],
         'leagueId': b['leagueId'], 'teamId': b['teamId'], 'einzel': (b.get('grenzen') or {}).get('einzel'),
         'summe3': (b.get('grenzen') or {}).get('summe3'), 'datenweg': b['datenweg']} for b in k['bewerbe']]}, k


class TestKonfig(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(konfig_anlegen, 'ROOT', DATEN)
        p.start()
        self.addCleanup(p.stop)

    def test_probelauf_gleich(self):
        e, alt = eingabe('2026/27')
        neu, fehler, _ = konfig_anlegen.anlegen(e, Quelle(XML))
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
        neu, fehler, hinweise = konfig_anlegen.anlegen(e, Quelle(XML))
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
        e, _ = eingabe('2026/27')
        e['mannschaften'].append({'name': 'W3', 'bereich': 'wttv', 'liga': 'Gruppe III', 'kuerzel': 'DOEB8', 'leagueId': 9001})
        aus = io.StringIO()
        with tempfile.TemporaryDirectory() as ordner:
            pfad = os.path.join(ordner, 'eingabe.json')
            with open(pfad, 'w', encoding='utf-8') as f:
                json.dump(e, f)
            with mock.patch('sys.argv', ['konfig_anlegen.py', pfad]), mock.patch.dict(os.environ, {'WTTV_API_KEY': ''}), \
                    contextlib.redirect_stdout(aus), self.assertRaises(SystemExit) as ende:
                konfig_anlegen.main()
        self.assertEqual(ende.exception.code, 0)
        self.assertIn('Ergänzt um 1 Mannschaft(en): W3', aus.getvalue())
        self.assertIn('TESTMODUS', aus.getvalue())      # ohne --ausfuehren bleibt alles unverändert


if __name__ == '__main__':
    unittest.main()
