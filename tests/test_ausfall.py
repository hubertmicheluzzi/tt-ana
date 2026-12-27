"""XTTV nicht erreichbar = grün mit Hinweis, erst nach 24 Stunden rot; echte Fehler sofort rot. Ohne Netz."""
import contextlib, io, os, shutil, tempfile, unittest, urllib.error
from datetime import datetime, timedelta, timezone
from unittest import mock

from eingefroren import DATEN, XML
import schritt, xttv_abruf as A, xttv_status as S


class Ausfall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        shutil.copytree(os.path.join(DATEN, "konfiguration"), os.path.join(self.root, "konfiguration"))
        shutil.copytree(os.path.join(DATEN, "2026-27"), os.path.join(self.root, "daten", "2026-27"))
        self.status = os.path.join(self.root, "daten", "status", "xttv.json")
        self.umgebung = os.path.join(self.root, "github_env")
        self.uhr = 0.0

    def lauf(self, antwort):
        """Ein ganzer Abruf mit --ausfuehren; antwort ersetzt urlopen, die Uhr läuft nur im Kopf."""
        def warten(sekunden):
            self.uhr += sekunden
        aus = io.StringIO()
        with open(self.umgebung, "w"):
            pass
        with mock.patch.object(A, "ROOT", self.root), mock.patch("sys.argv", ["xttv_abruf.py", "--ausfuehren"]), \
                mock.patch.dict(os.environ, {"WTTV_API_KEY": "geheim", "GITHUB_ENV": self.umgebung}), \
                mock.patch.object(A.time, "sleep", warten), mock.patch.object(A.time, "monotonic", lambda: self.uhr), \
                mock.patch.object(A.urllib.request, "urlopen", antwort), \
                contextlib.redirect_stdout(aus), self.assertRaises(SystemExit) as ende:
            A.main()
        self.assertEqual(ende.exception.code, 0)            # rot wird erst der letzte Schritt der Action
        with open(self.umgebung, encoding="utf-8") as f:
            return f.read(), aus.getvalue()

    def tot(self, *a, timeout=0, **k):
        self.uhr += timeout
        raise urllib.error.URLError("timed out")

    def daten(self):
        ordner = os.path.join(self.root, "daten", "2026-27")
        aus = {}
        for n in sorted(os.listdir(ordner)):
            with open(os.path.join(ordner, n), encoding="utf-8") as f:
                aus[n] = f.read()
        return aus

    def test_kurzer_ausfall_ist_kein_fehler(self):
        erfolg = datetime.now(timezone.utc) - timedelta(hours=12)
        S.schreibe(self.status, S.neu(None, True, erfolg))
        vorher = self.daten()
        rot, text = self.lauf(self.tot)
        self.assertEqual(rot, "")
        self.assertEqual(self.daten(), vorher)
        self.assertLessEqual(self.uhr, 120)                 # nach 1-2 Minuten aufgeben, nicht erst nach 20
        self.assertIn("XTTV nicht erreichbar", text)
        st = S.lies(self.status)
        self.assertFalse(st["erreichbar"])
        self.assertEqual(st["letzterErfolg"], S._text(erfolg))

    def test_langer_ausfall_wird_rot(self):
        jetzt = datetime.now(timezone.utc)
        alt = S.neu(S.neu(None, True, jetzt - timedelta(hours=37)), False, jetzt - timedelta(hours=25))
        S.schreibe(self.status, alt)
        rot, _ = self.lauf(self.tot)
        self.assertIn("XTTV_ROT=XTTV nicht erreichbar seit", rot)
        self.assertEqual(S.lies(self.status)["ausfallSeit"], alt["ausfallSeit"])

    def test_gesperrter_schluessel_ist_sofort_rot(self):
        def gesperrt(*a, **k):
            raise urllib.error.HTTPError("https://x/?apikey=geheim", 403, "Forbidden", {}, None)
        rot, text = self.lauf(gesperrt)
        self.assertIn("HTTP 403", rot)
        self.assertNotIn("geheim", rot + text)
        self.assertFalse(os.path.exists(self.status))

    def test_wieder_erreichbar(self):
        jetzt = datetime.now(timezone.utc)
        S.schreibe(self.status, S.neu(None, False, jetzt - timedelta(hours=30)))
        with open(os.path.join(XML, "cupc_results.xml"), "rb") as f:
            xml = f.read()
        self.lauf(lambda *a, **k: contextlib.closing(io.BytesIO(xml)))
        st = S.lies(self.status)
        self.assertTrue(st["erreichbar"])
        self.assertIsNone(st["ausfallSeit"])

    def test_24_stunden_grenze(self):
        t = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
        st = S.neu(S.neu(None, True, t - timedelta(hours=12)), False, t)
        self.assertFalse(S.zu_lange(st, t + timedelta(hours=24)))
        self.assertTrue(S.zu_lange(st, t + timedelta(hours=24, minutes=1)))
        self.assertIn("seit 22.12.2026 13:00, letzter Stand von 22.12.2026 01:00", S.hinweis(st))


class ErsteFehlerzeile(unittest.TestCase):
    def test_zeilen(self):
        f = schritt.erste_fehlerzeile
        self.assertEqual(f(["....F", "FAIL: test_x (test_a.B.test_x)", "Traceback (most recent call last):", "  File ...",
                            "AssertionError: 1 != 2", "", "FAILED (failures=1)"]),
                         "Test test_x gescheitert: AssertionError: 1 != 2")
        self.assertEqual(f(["w1.json: 3 Spiele, 1 Fehler, 0 Warnungen", "  FEHLER   Spiel 1: doppelt", "Ende"]), "FEHLER   Spiel 1: doppelt")
        self.assertEqual(f(["Traceback (most recent call last):", "  x", "KeyError: 'spiele'"]), "KeyError: 'spiele'")


if __name__ == "__main__":
    unittest.main()
