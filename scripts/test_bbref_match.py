"""Pruebas del cruce con Baseball Reference. Uso: python -m unittest discover -s scripts"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bbref_match import SeasonIndex  # noqa: E402


def row(name, team, war, slug=None):
    return {"n": name, "t": team, "war": war, "h": f"/players/x/{slug}.shtml" if slug else None}


def index(*rows):
    return SeasonIndex(rows, "n", "t", "h")


class SeasonIndexTest(unittest.TestCase):
    def war(self, idx, name, team):
        r = idx.find(name, team)
        return r and r["war"]

    def test_un_solo_equipo_con_acentos_y_marcas(self):
        self.assertEqual(self.war(index(row("José Ramírez#", "CLE", 5.0, "a")), "Jose Ramirez", "CLE"), 5.0)

    def test_cambio_usa_el_total_en_cualquier_orden(self):
        rows = [row("Tarik Skubal", "2TM", 5.0, "s"), row("Tarik Skubal", "DET", 3.0, "s"), row("Tarik Skubal", "LAD", 2.0, "s")]
        for rs in (rows, rows[::-1]):
            for team in ("DET", "LAD"):
                self.assertEqual(self.war(index(*rs), "Tarik Skubal", team), 5.0)

    def test_tramos_sin_total_no_devuelven_un_parcial(self):
        idx = index(row("Luis Arraez", "SFG", 3.0, "l"), row("Luis Arraez", "PHI", -0.1, "l"))
        self.assertIsNone(idx.find("Luis Arraez", "PHI"))

    def test_homonimos_se_separan_por_equipo(self):
        idx = index(row("Max Muncy", "LAD", 4.1, "m1"), row("Max Muncy", "ATH", -1.2, "m2"))
        self.assertEqual(self.war(idx, "Max Muncy", "LAD"), 4.1)
        self.assertEqual(self.war(idx, "Max Muncy", "ATH"), -1.2)

    def test_abreviaturas_de_equipo(self):
        self.assertEqual(self.war(index(row("Junior Caminero", "TBR", 5.7, "c")), "Junior Caminero", "TB"), 5.7)

    def test_jugador_ausente(self):
        self.assertIsNone(index().find("Nadie", "TB"))


if __name__ == "__main__":
    unittest.main()
