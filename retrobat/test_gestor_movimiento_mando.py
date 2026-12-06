from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import xml.etree.ElementTree as ET

from gestor_movimiento_mando import aplicar_palanca_izquierda


class MovimientoTest(TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve()
        self.archivo = self.raiz / "emulationstation/.emulationstation/es_settings.cfg"
        self.archivo.parent.mkdir(parents=True)

    def test_solo_digital_con_respaldo_y_excepciones(self):
        original = b"""<config>
        <string name="neogeo[&quot;especial.zip&quot;].analogToDpad" value="0"/>
        <string name="fbneo.analogToDpad" value="2"/>
        <string name="nes.disableautocontrollers" value="1"/>
        </config>"""
        self.archivo.write_bytes(original)
        sistemas = ["neogeo", "fbneo", "nes", "n64", "teknoparrot", "neogeo"]
        cambiados, respaldo = aplicar_palanca_izquierda(self.raiz, sistemas)
        self.assertEqual(cambiados, ("neogeo",))
        self.assertEqual((respaldo / self.archivo.relative_to(self.raiz)).read_bytes(), original)
        opciones = {n.get("name"): n.get("value") for n in ET.parse(self.archivo).getroot()}
        self.assertEqual(opciones, {"neogeo.analogToDpad": "1", "fbneo.analogToDpad": "2",
                         'neogeo["especial.zip"].analogToDpad': "0", "nes.disableautocontrollers": "1"})
        self.assertEqual(aplicar_palanca_izquierda(self.raiz, sistemas), ((), None))

    def test_respeta_modo_manual_global_y_activacion_local(self):
        self.archivo.write_text('<config><string name="global.disableautocontrollers" value="1"/>'
                                '<string name="nes.disableautocontrollers" value="0"/></config>')
        cambios, _ = aplicar_palanca_izquierda(self.raiz, ["nes", "snes"])
        self.assertEqual(cambios, ("nes",))

    def test_mame_independiente_y_libretro_conservan_excepcion(self):
        excepcion = 'mame["manejar.zip"].mame_dpadandstick'
        config = ET.Element("config")
        ET.SubElement(config, "string", name=excepcion, value="1")
        ET.ElementTree(config).write(self.archivo)
        cambios, _ = aplicar_palanca_izquierda(self.raiz, ["mame"])
        self.assertEqual(cambios, ("mame",))
        opciones = {n.get("name"): n.get("value") for n in ET.parse(self.archivo).getroot()}
        self.assertEqual(opciones, {excepcion: "1", "mame.analogToDpad": "1",
                                    "mame.mame_dpadandstick": "0"})

    def test_mame_conserva_preferencia_de_cruceta_en_independiente(self):
        self.archivo.write_text('<config><string name="mame.mame_dpadandstick" value="1"/></config>')
        aplicar_palanca_izquierda(self.raiz, ["mame"])
        opciones = {n.get("name"): n.get("value") for n in ET.parse(self.archivo).getroot()}
        self.assertEqual(opciones, {"mame.mame_dpadandstick": "1", "mame.analogToDpad": "1"})
