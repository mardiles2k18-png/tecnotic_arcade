"""Juegos de TeknoParrot instalados: perfil y ejecutable como RetroBat, ajustes y lectura de la prueba."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import xml.etree.ElementTree as ET

import gestor_teknoparrot as tp
import gestor_teknoparrot_biblioteca as bib

PLANTILLA = """<?xml version="1.0" encoding="utf-8"?>
<GameProfile xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">
  <GameName>{titulo}</GameName><GamePath>{ruta}</GamePath><ExecutableName>{exe}</ExecutableName>
  <ConfigValues>
    <FieldInformation><CategoryName>General</CategoryName><FieldName>Windowed</FieldName>
      <FieldValue>{ventana}</FieldValue><FieldType>Bool</FieldType></FieldInformation>
    <FieldInformation><CategoryName>General</CategoryName><FieldName>Input API</FieldName>
      <FieldValue>DirectInput</FieldValue><FieldType>Dropdown</FieldType>
      <FieldOptions><string>DirectInput</string><string>XInput</string></FieldOptions></FieldInformation>
  </ConfigValues>
</GameProfile>"""


class BibliotecaTest(TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)
        self.emulador = self.raiz / "emulators" / "teknoparrot"
        (self.emulador / "GameProfiles").mkdir(parents=True)
        (self.emulador / "UserProfiles").mkdir()
        self.roms = self.raiz / "roms" / "teknoparrot"
        self.roms.mkdir(parents=True)
        (self.raiz / "system" / "tools").mkdir(parents=True)
        (self.raiz / "emulationstation" / ".emulationstation").mkdir(parents=True)
        (self.raiz / "emulationstation" / ".emulationstation" / "es_systems.cfg").write_text(
            "<systemList><system><name>teknoparrot</name><path>~/../roms/teknoparrot</path>"
            "<extension>.teknoparrot .zip</extension></system></systemList>", encoding="utf-8")
        (self.raiz / "system" / "tools" / "teknoparrotInfo.yml").write_text(
            "RaidenIII:\n  executable: game.exe\nInitial D Zero:\n  profile: IDZ\n", encoding="utf-8")

    def perfil(self, id_, titulo, exe="game.exe", ventana="1", usuario=None):
        (self.emulador / "GameProfiles" / f"{id_}.xml").write_text(
            PLANTILLA.format(titulo=titulo, ruta="", exe=exe, ventana=ventana), encoding="utf-8")
        if usuario is not None:
            (self.emulador / "UserProfiles" / f"{id_}.xml").write_text(
                "\ufeff" + PLANTILLA.format(titulo=titulo, ruta=usuario, exe=exe, ventana="0"), encoding="utf-8")
        return tp.perfiles_locales(self.emulador, self.raiz / "system" / "tools" / "teknoparrotInfo.yml")

    def test_reconoce_perfil_por_titulo_lista_y_ruta_guardada(self):
        self.perfil("RaidenIII", "Raiden III")
        self.perfil("IDZ", "Initial D Arcade Stage Zero")
        perfiles = self.perfil("Contra", "Contra Evolution", usuario=r"D:\RetroBat\roms\teknoparrot\Contra X.TeknoParrot\AMContra.exe")
        yml = bib.info_yml(self.raiz)
        for carpeta, esperado in (("Raiden III.TeknoParrot", "RaidenIII"), ("Initial D Zero.TeknoParrot", "IDZ"),
                                  ("Contra X.TeknoParrot", "Contra")):
            with self.subTest(carpeta):
                self.assertEqual(bib.encontrar_perfil(self.emulador, self.roms / carpeta, perfiles, yml), (esperado, True))

    def test_ejecutable_guardado_y_busqueda_como_retrobat(self):
        self.perfil("RaidenIII", "Raiden III", usuario=r"D:\otro\game.exe")
        carpeta = self.roms / "Raiden III.TeknoParrot"
        (carpeta / "sub").mkdir(parents=True)
        (carpeta / "sub" / "game.exe").write_bytes(b"x")
        juego = bib.JuegoTP(carpeta, "Raiden III", perfil="RaidenIII", guardado=r"D:\otro\game.exe")
        plantilla = ET.parse(self.emulador / "GameProfiles" / "RaidenIII.xml").getroot()
        exe, como = bib.ejecutable_efectivo(juego, plantilla, {}, self.emulador)
        self.assertEqual(exe, carpeta / "sub" / "game.exe")
        self.assertIn("busca", como)
        juego.guardado = str(carpeta / "sub" / "game.exe")
        self.assertEqual(bib.ejecutable_efectivo(juego, plantilla, {}, self.emulador)[1], "Guardado en el perfil del juego")

    def test_cambiar_ajuste_crea_perfil_con_respaldo(self):
        self.perfil("RaidenIII", "Raiden III", ventana="1")
        juego = bib.JuegoTP(self.roms / "Raiden III.TeknoParrot", "Raiden III", perfil="RaidenIII")
        bib.cambiar_campo(self.raiz, juego, "Windowed", "0")
        xml = ET.parse(self.emulador / "UserProfiles" / "RaidenIII.xml").getroot()
        self.assertEqual(bib.leer_campos(xml)[0].valor, "0")
        self.assertEqual(xml.tag, "GameProfile")
        with self.assertRaises(ValueError):
            bib.cambiar_campo(self.raiz, juego, "No existe", "1")

    def test_cambiar_ajuste_conserva_perfil_con_bom(self):
        self.perfil("RaidenIII", "Raiden III", usuario=r"C:\x\game.exe")
        juego = bib.JuegoTP(self.roms / "Raiden III.TeknoParrot", "Raiden III", perfil="RaidenIII")
        bib.cambiar_campo(self.raiz, juego, "Input API", "XInput")
        xml = ET.parse(self.emulador / "UserProfiles" / "RaidenIII.xml").getroot()
        self.assertEqual(xml.findtext("GamePath"), r"C:\x\game.exe")
        self.assertEqual([c.valor for c in bib.leer_campos(xml)], ["0", "XInput"])

    def test_pantalla_por_juego(self):
        (self.raiz / "emulationstation" / ".emulationstation" / "es_settings.cfg").write_text(
            '<?xml version="1.0"?>\n<config><string name="teknoparrot.tp_fsmode" value="1" /></config>', encoding="utf-8")
        juego = bib.JuegoTP(self.roms / "Raiden III.TeknoParrot", "Raiden III",
                            campos=[bib.Campo("General", "Windowed", "1", "Bool")])
        general, por_juego = bib.ajuste_pantalla(self.raiz)
        self.assertEqual(bib.texto_pantalla(juego, general, por_juego), "Pantalla completa (RetroBat)")
        bib.pantalla_juego(self.raiz, juego, False)
        general, por_juego = bib.ajuste_pantalla(self.raiz)
        self.assertEqual(bib.texto_pantalla(juego, general, por_juego), "En ventana (RetroBat)")
        self.assertEqual(bib.texto_pantalla(juego, "", {}), "En ventana")


class InterpretarPruebaTest(TestCase):
    def test_ventana_estable_es_jugable(self):
        res = bib.interpretar({"estable": (1, "Raiden III", 1280, 720, "D3D", "game.exe")})
        self.assertEqual(res["estado"], "arranca")

    def test_copia_no_admitida(self):
        res = bib.interpretar({"avisos": ["Unsupported CRC, please use a compatible dump"], "termino": True})
        self.assertEqual(res["estado"], "falla")
        self.assertIn("CRC", res["motivo"])

    def test_ventana_breve_queda_sin_confirmar(self):
        self.assertEqual(bib.interpretar({"ventana_breve": True, "termino": True})["estado"], "sin_probar")

    def test_sin_ventana_y_cierre(self):
        self.assertIn("sin mostrar", bib.interpretar({"juego_sin_ventana": True})["motivo"])
        self.assertIn("se cerró", bib.interpretar({"termino": True})["motivo"])

    def test_explica_el_error_de_retrobat(self):
        res = bib.interpretar({"termino": True, "registro": ["[Running] WARNING Unable to find game executable"]})
        self.assertIn("Corregir rutas", res["motivo"])


class CorregirRutaTest(BibliotecaTest):
    def test_corrige_ruta_de_otro_disco(self):
        self.perfil("RaidenIII", "Raiden III", usuario=r"Z:\otro\game.exe")
        carpeta = self.roms / "Raiden III.TeknoParrot"
        carpeta.mkdir()
        (carpeta / "game.exe").write_bytes(b"x")
        juego = next(j for j in bib.juegos_instalados(self.raiz) if j.perfil == "RaidenIII")
        self.assertTrue(juego.ruta_rota)
        bib.corregir_ruta(self.raiz, juego)
        juego = next(j for j in bib.juegos_instalados(self.raiz) if j.perfil == "RaidenIII")
        self.assertFalse(juego.ruta_rota)
        self.assertEqual(juego.como, "Guardado en el perfil del juego")
