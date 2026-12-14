from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import gestor_arcade_bloqueo as arcade
import gestor_medios


class OpcionesArcade(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve()
        (self.raiz / "retrobat.exe").write_bytes(b"")
        self.ajustes = self.raiz / "emulationstation/.emulationstation/es_settings.cfg"
        self.ajustes.parent.mkdir(parents=True)
        self.ajustes.write_text(
            '<?xml version="1.0"?>\n<config>'
            '<string name="snes.nopauseonlostfocus" value="0" />'
            '<string name="mame.emulator" value="libretro" />'
            '<string name="ThemeSet" value="carbon" />'
            '</config>', encoding="utf-8")
        (self.raiz / "retrobat.ini").write_text(
            "[RetroBat]\nAppLauncher=\"C:\\otro\\app.exe\"\nDisableWindowsInterface=0\n"
            "[EmulationStation]\nInterfaceMode=0\nFullscreen=1\n", encoding="utf-16")
        self.mapeos = self.raiz / "user/inputmapping"
        self.mapeos.mkdir(parents=True)
        cerrado = patch("gestor_categorias.retrobat_abierto", return_value=False)
        cerrado.start()
        self.addCleanup(cerrado.stop)

    def ajustes_es(self):
        return {n.get("name"): n.get("value") for n in ET.parse(self.ajustes).getroot()}

    def test_estado_inicial_sin_opciones(self):
        self.assertEqual(arcade.leer_estado(self.raiz), {
            "al_frente": False, "windows_completa": False, "menu_restringido": False,
            "mame_independiente": False})

    def test_juego_adelante_instala_el_ayudante_sin_pisar_otro_lanzador(self):
        arcade.aplicar(self.raiz, al_frente=True, windows_completa=True, menu_restringido=False)
        retrobat = gestor_medios._leer_ini(self.raiz, "RetroBat")
        self.assertEqual(retrobat["applauncher"], '"C:\\otro\\app.exe"')
        self.assertIn("juego-al-frente.cmd", retrobat["applauncher2"])
        self.assertTrue(retrobat["applauncher2"].endswith("-nowindow"))
        self.assertEqual(retrobat["disablewindowsinterface"], "2")
        ayudante = self.raiz / "user/tecnotics-gestor"
        self.assertTrue((ayudante / "juego-al-frente.ps1").is_file())
        self.assertEqual(json.loads((ayudante / "juego-al-frente.json").read_text()),
                         {"al_frente": True, "windows_completa": True})
        valores = self.ajustes_es()
        self.assertEqual(valores["global.nopauseonlostfocus"], "1")
        self.assertNotIn("snes.nopauseonlostfocus", valores)
        self.assertEqual(valores["ThemeSet"], "carbon")
        estado = arcade.leer_estado(self.raiz)
        self.assertTrue(estado["al_frente"] and estado["windows_completa"])

        # Guardar de nuevo usa el mismo lanzador; quitar ambas opciones lo libera.
        arcade.aplicar(self.raiz, al_frente=False, windows_completa=True, menu_restringido=False)
        retrobat = gestor_medios._leer_ini(self.raiz, "RetroBat")
        self.assertIn("juego-al-frente.cmd", retrobat["applauncher2"])
        self.assertNotIn("applauncher3", retrobat)
        self.assertEqual(retrobat["disablewindowsinterface"], "0")
        arcade.aplicar(self.raiz, al_frente=False, windows_completa=False, menu_restringido=False)
        retrobat = gestor_medios._leer_ini(self.raiz, "RetroBat")
        self.assertEqual(retrobat.get("applauncher2", ""), "")
        self.assertEqual(retrobat["applauncher"], '"C:\\otro\\app.exe"')
        self.assertNotIn("global.nopauseonlostfocus", self.ajustes_es())

    def test_menu_restringido_y_vuelta_atras_conserva_atajos_propios(self):
        propio = "default:\n  start: exit_emulator\n  a: menu_toggle\n"
        (self.mapeos / "controller_hotkeys.yml").write_text(propio, encoding="utf-8")
        arcade.aplicar(self.raiz, al_frente=False, windows_completa=False, menu_restringido=True)
        self.assertEqual(gestor_medios._leer_ini(self.raiz, "EmulationStation")["interfacemode"], "1")
        self.assertEqual(gestor_medios._leer_ini(self.raiz, "EmulationStation")["fullscreen"], "1")
        self.assertEqual(gestor_medios._leer_ini(self.raiz, "RetroBat")["disablewindowsinterface"], "3")
        self.assertEqual(self.ajustes_es()["global.disable_controlcenter"], "1")
        for nombre in arcade.ARCHIVOS_ATAJOS:
            texto = (self.mapeos / nombre).read_text(encoding="utf-8")
            self.assertIn("start: exit_emulator", texto)
            self.assertNotIn("menu_toggle", texto)
        self.assertEqual((self.mapeos / ("controller_hotkeys.yml" + arcade.SUFIJO_RESPALDO)).read_text(), propio)
        self.assertTrue(arcade.leer_estado(self.raiz)["menu_restringido"])

        arcade.aplicar(self.raiz, al_frente=False, windows_completa=False, menu_restringido=False)
        self.assertEqual(gestor_medios._leer_ini(self.raiz, "EmulationStation")["interfacemode"], "0")
        self.assertEqual(gestor_medios._leer_ini(self.raiz, "RetroBat")["disablewindowsinterface"], "0")
        self.assertNotIn("global.disable_controlcenter", self.ajustes_es())
        self.assertEqual((self.mapeos / "controller_hotkeys.yml").read_text(), propio)
        self.assertFalse((self.mapeos / "retroarch_controller_hotkeys.yml").exists())
        self.assertFalse(arcade.leer_estado(self.raiz)["menu_restringido"])

    def test_avisa_mame_independiente(self):
        self.ajustes.write_text('<?xml version="1.0"?>\n<config><string name="mame.emulator" value="mame64" />'
                                '</config>', encoding="utf-8")
        self.assertTrue(arcade.leer_estado(self.raiz)["mame_independiente"])

    def test_no_guarda_con_retrobat_abierto(self):
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            with self.assertRaises(ValueError):
                arcade.aplicar(self.raiz, al_frente=True, windows_completa=False, menu_restringido=True)
        self.assertFalse((self.mapeos / "controller_hotkeys.yml").exists())


if __name__ == "__main__":
    unittest.main()
