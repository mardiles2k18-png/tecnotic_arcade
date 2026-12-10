from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import gestor_pantalla_juegos as pantalla


class PantallaJuegos(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve()
        self.ajustes = self.raiz / "emulationstation/.emulationstation/es_settings.cfg"
        self.ajustes.parent.mkdir(parents=True)
        self.ajustes.write_text(
            '<?xml version="1.0"?>\n<config>'
            '<string name="xbox.bezel" value="none" />'
            '<string name="cps3.bezel" value="thebezelproject" />'
            '<string name="mame[&quot;sf2.zip&quot;].bezel" value="default" />'
            '<string name="snes.ratio" value="4/3" />'
            '<string name="global.integerscale" value="1" />'
            '<string name="ThemeSet" value="carbon" />'
            '</config>', encoding="utf-8")

    def nombres(self):
        return {n.get("name"): n.get("value") for n in ET.parse(self.ajustes).getroot()}

    def test_quita_el_marco_y_estira_en_todos_los_sistemas(self):
        self.assertEqual(pantalla.leer_estado(self.raiz), {"marco": True, "estirar": False, "pausar": True, "teknoparrot_completa": False})
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            respaldo = pantalla.aplicar(self.raiz, marco=False, estirar=True)
        valores = self.nombres()
        self.assertEqual(valores["global.bezel"], "none")
        self.assertEqual(valores["global.ratio"], "full")
        self.assertFalse([n for n in valores if n.endswith((".bezel", ".ratio", ".integerscale"))
                          and not n.startswith("global.")] )
        self.assertNotIn("global.integerscale", valores)
        self.assertEqual(valores["ThemeSet"], "carbon")
        self.assertTrue(respaldo and respaldo.is_file())
        self.assertEqual(pantalla.leer_estado(self.raiz), {"marco": False, "estirar": True, "pausar": True, "teknoparrot_completa": False})

        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=True, estirar=False)
        valores = self.nombres()
        self.assertNotIn("global.bezel", valores)
        self.assertNotIn("global.ratio", valores)
        self.assertEqual(pantalla.leer_estado(self.raiz), {"marco": True, "estirar": False, "pausar": True, "teknoparrot_completa": False})

    def test_no_pausar_al_perder_el_foco_en_todos_los_sistemas(self):
        texto = self.ajustes.read_text(encoding="utf-8").replace(
            "</config>", '<string name="snes.nopauseonlostfocus" value="0" /></config>')
        self.ajustes.write_text(texto, encoding="utf-8")
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=True, estirar=False, pausar=False)
        valores = self.nombres()
        self.assertEqual(valores["global.nopauseonlostfocus"], "1")
        self.assertNotIn("snes.nopauseonlostfocus", valores)
        self.assertFalse(pantalla.leer_estado(self.raiz)["pausar"])

        # Sin indicar «pausar», se conserva lo que había.
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=False, estirar=False)
        self.assertFalse(pantalla.leer_estado(self.raiz)["pausar"])

        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=True, estirar=False, pausar=True)
        self.assertNotIn("global.nopauseonlostfocus", self.nombres())
        self.assertTrue(pantalla.leer_estado(self.raiz)["pausar"])

    def test_teknoparrot_a_pantalla_completa(self):
        texto = self.ajustes.read_text(encoding="utf-8").replace(
            "</config>", '<string name="teknoparrot[&quot;VT4.teknoparrot&quot;].tp_fsmode" value="0" /></config>')
        self.ajustes.write_text(texto, encoding="utf-8")
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=True, estirar=False, teknoparrot_completa=True)
        valores = self.nombres()
        self.assertEqual(valores["teknoparrot.tp_fsmode"], "1")
        self.assertEqual([n for n in valores if n.endswith(".tp_fsmode")], ["teknoparrot.tp_fsmode"])
        self.assertTrue(pantalla.leer_estado(self.raiz)["teknoparrot_completa"])

        # Sin indicarlo, se conserva.
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=False, estirar=False)
        self.assertTrue(pantalla.leer_estado(self.raiz)["teknoparrot_completa"])

        # Desmarcado vuelve a lo que trae cada juego.
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            pantalla.aplicar(self.raiz, marco=True, estirar=False, teknoparrot_completa=False)
        self.assertNotIn("teknoparrot.tp_fsmode", self.nombres())
        self.assertFalse(pantalla.leer_estado(self.raiz)["teknoparrot_completa"])

    def test_no_cambia_nada_con_retrobat_abierto(self):
        antes = self.ajustes.read_bytes()
        with patch("gestor_categorias.retrobat_abierto", return_value=True), self.assertRaises(ValueError):
            pantalla.aplicar(self.raiz, marco=False, estirar=True)
        self.assertEqual(self.ajustes.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main()
