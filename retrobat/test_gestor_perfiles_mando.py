"""Pruebas de persistencia del asistente de mandos."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import xml.etree.ElementTree as ET

from gestor_perfiles_mando import guardar_perfil
from gestor_teknoparrot_controles import ES_INPUT


class PerfilMandoTest(TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve()
        self.archivo = self.raiz / ES_INPUT
        self.archivo.parent.mkdir(parents=True)
        self.guid = "030000005e0400008e02000000007801"
        self.nodo = ET.fromstring(f'<inputConfig type="joystick" deviceGUID="{self.guid}" deviceName="Mando"><input name="a" type="button" id="1" value="1"/></inputConfig>')

    def test_actualiza_solo_mando_elegido_y_respalda(self):
        otro = ET.fromstring('<inputConfig type="keyboard"><input name="a" id="40"/></inputConfig>')
        xml = ET.Element("inputList")
        xml.append(otro)
        antiguo = ET.fromstring(ET.tostring(self.nodo))
        antiguo[0].set("id", "8")
        xml.append(antiguo)
        xml.append(ET.Comment("ajuste personal"))
        original = ET.tostring(xml)
        self.archivo.write_bytes(original)
        respaldo = guardar_perfil(self.raiz, self.nodo)
        self.assertEqual((respaldo / ES_INPUT).read_bytes(), original)
        self.assertIn(b"ajuste personal", self.archivo.read_bytes())
        perfiles = ET.parse(self.archivo).getroot()
        self.assertEqual(len(perfiles), 2)
        self.assertEqual(perfiles[0][0].get("id"), "40")
        self.assertEqual(perfiles[1][0].get("id"), "1")
        self.assertIsNone(guardar_perfil(self.raiz, self.nodo))

    def test_crea_y_conserva_dos_mandos_con_mismo_nombre(self):
        guardar_perfil(self.raiz, self.nodo)
        self.nodo.set("deviceGUID", "03000000790000000600000000000000")
        guardar_perfil(self.raiz, self.nodo)
        self.assertEqual(len(ET.parse(self.archivo).getroot()), 2)

    def test_archivo_danado_se_conserva(self):
        self.archivo.write_bytes(b"<inputList>")
        with self.assertRaises(ValueError):
            guardar_perfil(self.raiz, self.nodo)
        self.assertEqual(self.archivo.read_bytes(), b"<inputList>")

    def test_no_admite_perfil_vacio(self):
        self.nodo.remove(self.nodo[0])
        with self.assertRaises(ValueError):
            guardar_perfil(self.raiz, self.nodo)
        self.assertFalse(self.archivo.exists())
