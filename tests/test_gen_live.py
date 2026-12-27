"""Tests für tools/gen_live.py mit eingefrorenen Daten (tests/daten)."""
import os, unittest
from eingefroren import ROOT, konfiguration, lade, vorlage
import gen_live as G
import steuerseite as ST
import cup_baum as CB
from ttana_format import pruefe


class GenLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bewerbe, cls.k = konfiguration()
        cls.vorlage = vorlage()
        cls.erg = {}
        for bid, konf in cls.bewerbe.items():
            cls.erg[bid] = G.bauen(bid, konf, cls.k, lade(bid), cls.vorlage, cls.bewerbe)

    def test_kontrolle_gegen_tabelle(self):
        # Punkte und Spielpunkte des Fokus-Teams müssen zur Tabellenzeile passen
        for bid, (_, i) in self.erg.items():
            if self.bewerbe[bid]["typ"] == "cup":
                continue
            self.assertEqual(i["tabelle"], f'{i["spielpunkte"]} / {i["punkte"]} P', bid)

    def test_elf_sektionen_und_noindex(self):
        for bid, (seite, _) in self.erg.items():
            self.assertIn('name="robots" content="noindex', seite, bid)
            for n in range(1, 12):
                self.assertIn(f'id="s{n:02d}"', seite, bid)
            self.assertNotIn("__", seite.split("<body", 1)[1], bid)  # keine offenen Platzhalter

    def test_zweimal_gleich(self):
        for bid, konf in self.bewerbe.items():
            self.assertEqual(G.bauen(bid, konf, self.k, lade(bid), self.vorlage, self.bewerbe)[0], self.erg[bid][0])

    def test_tabelle_oettv_reihung(self):
        d = {"spiele": [
            {"status": "gespielt", "heim": "A", "gast": "B", "punkteHeim": 6, "punkteGast": 4, "partien": []},
            {"status": "gespielt", "heim": "C", "gast": "D", "punkteHeim": 5, "punkteGast": 5, "partien": []},
            {"status": "gespielt", "heim": "E", "gast": "F", "punkteHeim": 6, "punkteGast": 0, "kampflos": "gast", "partien": []},
        ]}
        z = {r["mannschaft"]: r for r in G.tabelle_berechnen(d, self.k["verbaende"]["oettv"]["punkte"])}
        self.assertEqual((z["A"]["punkte"], z["B"]["punkte"], z["C"]["punkte"], z["F"]["punkte"]), (3, 1, 2, 0))
        self.assertEqual(z["E"]["platz"], 1)  # 3 P, besseres Spielverhältnis als A

    def test_steuerseite(self):
        alle, pr, fa = {}, {}, {}
        for bid in self.erg:
            alle[bid] = lade(bid)
            pr[bid] = pruefe(alle[bid], self.bewerbe[bid])
            fa[bid] = G.farbe(self.bewerbe[bid], self.k["verbaende"][self.bewerbe[bid]["verband"]])
        seite = ST.bauen({b: i for b, (_, i) in self.erg.items()}, self.k, self.bewerbe, alle, pr, fa)
        self.assertIn('content="noindex', seite)
        self.assertNotIn("__", seite.split("<body", 1)[1])
        self.assertEqual(seite.count('class="karte"'), len(self.erg))
        for bid in self.erg:
            self.assertIn(f'href="{bid}.html"', seite)
        # Termine: nur offene Spiele, keine gespielten
        t = ST.termine(alle["w1"], self.bewerbe["w1"])
        self.assertTrue(t and all(x["b"] == "w1" for x in t))

    def test_cup_baum(self):
        k = self.bewerbe["cupc"]
        self.assertEqual(len(k["auslosung"]), 16)
        d = lade("cupc")
        seiten = CB.bauen(d, k, self.k["saison"])
        self.assertEqual(set(seiten), {"cupc_baum.html", "cupc_baum_handy.html"})
        for name, html in seiten.items():
            self.assertIn('content="noindex', html, name)
            self.assertNotIn("__CUPDATEN__", html)
            self.assertNotIn("__EINZEL__", html)
            # eingebetteter Text darf das Skript nicht vorzeitig beenden (Kommentar in einzel.js)
            self.assertIn("<\\/script>", html, name)
            self.assertEqual(html.count("</script>"), 4 if name == "cupc_baum.html" else 3, name)
        # alle Paarungen liegen in der Auslosung
        teams = set(k["auslosung"])
        r1 = [s for s in d["spiele"] if s["runde"] == 1]
        self.assertTrue(all(s["heim"] in teams and s["gast"] in teams for s in r1))

    def test_archiv_schnitt(self):
        d = lade("ugaen1")
        k = self.bewerbe["ugaen1"]
        runden = G.archiv_runden(d, k)
        # R10 ist gespielt, aber noch nicht bestätigt: fehlt im Archiv, auch wenn R11 schon bestätigt ist
        self.assertEqual([r["r"] for r in runden], [1, 2, 3, 4, 5, 6, 7, 8, 9, 11])
        # nach Runde 5: 5 Spiele, 10 Punkte, Rang 9 (wie im alten UGÄNAna-Archiv)
        r5 = runden[4]
        _, i = G.bauen("ugaen1", k, self.k, G.schnitt(d, r5["dg"], r5["r"], r5["datum"]), self.vorlage, self.bewerbe,
                       archiv_stand="DG1 R5")
        self.assertEqual((i["gespielt"], i["punkte"], i["rang"]), (5, 10, 9))

    def test_archiv_alt_ohne_nachnamen(self):
        # die übernommenen 2025/26-Seiten dürfen keine eigenen Nachnamen mehr im Text haben
        import glob, re
        for f in glob.glob(os.path.join(ROOT, "seiten", "ar2526_*.html")):
            s = open(f, encoding="utf-8").read()
            self.assertIn('content="noindex', s, f)
            self.assertNotIn("<b>Ort:</b> ", re.sub(r"<b>Ort:</b> (H|A|Heim|Auswärts)<", "", s), f)


if __name__ == "__main__":
    unittest.main()
