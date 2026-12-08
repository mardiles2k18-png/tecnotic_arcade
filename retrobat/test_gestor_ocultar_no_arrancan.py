import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from gestor_ocultar_no_arrancan import leer_ocultos, mostrar_no_arrancan, ocultar_no_arrancan
from gestor_sin_funcionar import guardar_pruebas


def visibles(carpeta):
    texto = (carpeta / "gamelist.xml").read_text(encoding="utf-8")
    import xml.etree.ElementTree as ET
    lista = ET.fromstring(texto)
    return {n.findtext("path"): (n.findtext("hidden") or "false") for n in lista.findall("game")}


class OcultarNoArrancan(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.raiz = Path(self.temporal.name).resolve()
        self.cps2 = self.raiz / "roms" / "cps2"
        self.naomi = self.raiz / "roms" / "naomi"
        for carpeta in (self.cps2, self.naomi):
            carpeta.mkdir(parents=True)
        for ruta in (self.cps2 / "1944.zip", self.cps2 / "1944d.zip", self.naomi / "malo.zip"):
            ruta.write_bytes(b"PK")
        (self.cps2 / "gamelist.xml").write_text(
            '<?xml version="1.0"?><gameList><game><path>./1944.zip</path><name>1944</name></game>'
            '<game><path>./1944d.zip</path><name>1944 Phoenix</name></game></gameList>', encoding="utf-8")
        guardar_pruebas(self.raiz, {self.cps2 / "1944.zip": {"estado": "falla"},
                                    self.cps2 / "1944d.zip": {"estado": "arranca"},
                                    self.naomi / "malo.zip": {"estado": "falla"}})
        self.cerrado = patch("gestor_categorias.retrobat_abierto", return_value=False)
        self.cerrado.start()

    def tearDown(self):
        self.cerrado.stop()
        self.temporal.cleanup()

    def test_oculta_en_todos_los_sistemas_sin_mover_archivos_y_se_puede_deshacer(self):
        cuentas, mostrados = ocultar_no_arrancan(self.raiz)
        self.assertEqual((cuentas, mostrados), ({"cps2": 1, "naomi": 1}, 0))
        self.assertEqual(visibles(self.cps2), {"./1944.zip": "true", "./1944d.zip": "false"})
        self.assertEqual(visibles(self.naomi), {"./malo.zip": "true"})  # sin ficha previa: se crea oculta
        self.assertTrue((self.cps2 / "1944.zip").is_file())
        ajustes = (self.raiz / "emulationstation/.emulationstation/es_settings.cfg").read_text(encoding="utf-8")
        self.assertIn('name="ShowHiddenGames" value="false"', ajustes)
        self.assertEqual(leer_ocultos(self.raiz), {"roms/cps2/1944.zip", "roms/naomi/malo.zip"})

        self.assertEqual(mostrar_no_arrancan(self.raiz), 2)
        self.assertEqual(visibles(self.cps2)["./1944.zip"], "false")
        self.assertEqual(leer_ocultos(self.raiz), set())

    def test_si_despues_arranca_vuelve_al_menu(self):
        ocultar_no_arrancan(self.raiz)
        guardar_pruebas(self.raiz, {self.naomi / "malo.zip": {"estado": "arranca"}})
        cuentas, mostrados = ocultar_no_arrancan(self.raiz)
        self.assertEqual((cuentas, mostrados), ({"cps2": 1}, 1))
        self.assertEqual(visibles(self.naomi), {"./malo.zip": "false"})
        registro = json.loads((self.raiz / "user/tecnotics-gestor/ocultos-no-arrancan.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["ocultos"], ["roms/cps2/1944.zip"])

    def test_exige_retrobat_cerrado(self):
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            with self.assertRaises(ValueError):
                ocultar_no_arrancan(self.raiz)


if __name__ == "__main__":
    unittest.main()
