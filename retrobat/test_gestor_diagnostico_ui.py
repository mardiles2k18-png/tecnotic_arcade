import csv
import tempfile
import unittest
from pathlib import Path

from gestor_diagnostico_ui import archivos_mame, guardar_informe, nombres_mame


class BibliotecaDiagnostico(unittest.TestCase):
    def test_lista_con_dos_copias_y_nombre_visible(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            base = raiz / "roms/mame"
            for carpeta in ("aviones", "otros", "images"):
                (base / carpeta).mkdir(parents=True)
                (base / carpeta / "sonicwi3.7z").touch()
            (base / "gamelist.xml").write_text(
                "<gameList><game><path>./aviones/sonicwi3.7z</path><name>Aero Fighters 3</name></game></gameList>")
            juegos = archivos_mame(raiz)
            self.assertEqual(len(juegos), 2)
            nombres = nombres_mame(raiz)
            self.assertEqual(nombres[juegos[0]], "Aero Fighters 3")
            informe = raiz / "informe.csv"
            guardar_informe(informe, juegos, nombres, {0: {"estado": "arranca", "motor": "mame"}})
            with informe.open(encoding="utf-8-sig", newline="") as entrada:
                filas = list(csv.DictReader(entrada, delimiter=";"))
            self.assertEqual([f["Estado"] for f in filas], ["Arranque comprobado", "Sin comprobar"])
            self.assertNotEqual(filas[0]["Ruta"], filas[1]["Ruta"])


class SistemasArcade(unittest.TestCase):
    def test_lista_juegos_de_otros_sistemas_y_detecta_el_sistema(self):
        from gestor_diagnostico_ui import sistema_de, sistemas_disponibles
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            (raiz / "roms/cps2").mkdir(parents=True)
            (raiz / "roms/cps2/sfa.zip").touch()
            (raiz / "roms/psx").mkdir(parents=True)
            self.assertEqual(sistemas_disponibles(raiz), ["cps2"])
            self.assertEqual([j.name for j in archivos_mame(raiz, "cps2")], ["sfa.zip"])
            self.assertEqual(sistema_de(raiz, raiz / "roms/cps2/sfa.zip"), "cps2")
            self.assertEqual(sistema_de(raiz, None), "mame")
