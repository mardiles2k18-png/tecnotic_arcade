from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import gestor_mandos_model2 as model2


def plantilla(p1, p2, largo=108):
    datos = bytearray(largo)
    for offsets, codigos, mando in ((model2.DIRECCIONES[0], p1, 1), (model2.DIRECCIONES[1], p2, 2)):
        for offset, codigo in zip(offsets, codigos):
            datos[offset] = codigo
            datos[offset + 1] = mando
    datos[16] = 0x10
    return bytes(datos)


class MandosModel2(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve()
        self.ajustes = self.raiz / "emulationstation/.emulationstation/es_settings.cfg"
        self.ajustes.parent.mkdir(parents=True)
        self.ajustes.write_text('<?xml version="1.0"?>\n<config><string name="ThemeSet" value="carbon" />'
                                '<string name="model2.m2_joystick_autoconfig" value="dynamic" /></config>',
                                encoding="utf-8")
        self.plantillas = self.raiz / "emulators/m2emulator/templatescfg/xinput"
        self.plantillas.mkdir(parents=True)
        self.vf2 = plantilla(model2.CRUCETA, model2.CRUCETA)
        self.vcop = plantilla(model2.PALANCA, model2.PALANCA)
        # Un juego de carreras con la cruceta solo en el jugador 1 no se toca.
        self.sgt24h = plantilla(model2.CRUCETA, (0xC8, 0xD0, 0xCB, 0xCD), largo=80)
        for nombre, datos in (("vf2", self.vf2), ("vcop", self.vcop), ("sgt24h", self.sgt24h)):
            (self.plantillas / f"{nombre}.input").write_bytes(datos)

    def aplicar(self, palanca):
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            return model2.aplicar(self.raiz, palanca=palanca)

    def test_activa_plantillas_y_mueve_con_la_palanca_solo_en_juegos_de_cruceta(self):
        self.assertEqual(model2.leer_estado(self.raiz), {"activo": False, "palanca": False, "disponible": True})
        cambiados, respaldo = self.aplicar(True)
        self.assertEqual(cambiados, ("vf2",))
        self.assertTrue(respaldo and respaldo.is_file())
        vf2 = (self.plantillas / "vf2.input").read_bytes()
        self.assertEqual(tuple(vf2[o] for o in model2.DIRECCIONES[0]), model2.PALANCA)
        self.assertEqual(tuple(vf2[o] for o in model2.DIRECCIONES[1]), model2.PALANCA)
        self.assertEqual((vf2[1], vf2[41], vf2[16]), (1, 2, 0x10))
        self.assertEqual((self.plantillas / "vcop.input").read_bytes(), self.vcop)
        self.assertEqual((self.plantillas / "sgt24h.input").read_bytes(), self.sgt24h)
        valores = {n.get("name"): n.get("value") for n in ET.parse(self.ajustes).getroot()}
        self.assertEqual(valores["model2.m2_joystick_autoconfig"], "template")
        self.assertEqual(valores["ThemeSet"], "carbon")
        self.assertEqual(model2.leer_estado(self.raiz), {"activo": True, "palanca": True, "disponible": True})

        # Volver a la cruceta deja las plantillas de RetroBat como estaban.
        self.assertEqual(self.aplicar(False)[0], ())
        self.assertEqual((self.plantillas / "vf2.input").read_bytes(), self.vf2)
        self.assertEqual(model2.leer_estado(self.raiz)["palanca"], False)

    def test_no_cambia_nada_con_retrobat_abierto(self):
        antes = self.ajustes.read_bytes()
        with patch("gestor_categorias.retrobat_abierto", return_value=True), self.assertRaises(ValueError):
            model2.aplicar(self.raiz, palanca=True)
        self.assertEqual(self.ajustes.read_bytes(), antes)
        self.assertEqual((self.plantillas / "vf2.input").read_bytes(), self.vf2)

    def test_avisa_si_no_hay_model2(self):
        vacia = self.raiz / "otra"
        (vacia / "emulationstation/.emulationstation").mkdir(parents=True)
        with patch("gestor_categorias.retrobat_abierto", return_value=False), self.assertRaises(ValueError):
            model2.aplicar(vacia, palanca=True)


if __name__ == "__main__":
    unittest.main()
