import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gestor_probados as gp
from gestor_sin_funcionar import guardar_pruebas

SISTEMAS = """<?xml version="1.0"?><systemList>
<system><name>mame</name><fullname>MAME</fullname><path>~/../roms/mame</path><extension>.zip .7z</extension></system>
<system><name>fbneo</name><fullname>FBNeo</fullname><path>~/../roms/fbneo</path><extension>.zip</extension></system>
<system><name>teknoparrot</name><fullname>TeknoParrot</fullname><path>~/../roms/teknoparrot</path>
<extension>.teknoparrot</extension></system>
<system><name>snes</name><fullname>SNES</fullname><path>~/../roms/snes</path><extension>.zip</extension></system>
</systemList>"""


def instalacion(base, nombre):
    raiz = Path(base) / nombre
    es = raiz / "emulationstation" / ".emulationstation"
    es.mkdir(parents=True)
    (es / "es_systems.cfg").write_text(SISTEMAS, encoding="utf-8")
    (es / "collections").mkdir()
    for sistema in ("mame", "fbneo", "teknoparrot", "snes"):
        (raiz / "roms" / sistema).mkdir(parents=True)
    return raiz


def archivo(ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"PK")
    return ruta


class JuegosProbados(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        base = self.temporal.name
        # Categorías: sin clasificador (no hay listas de estilos en la prueba), solo colecciones.
        self.sin_clasificar = patch("gestor_probados.categorias_clasificadas", return_value={})
        self.sin_clasificar.start()

        self.antes = instalacion(base, "antes")
        mame = self.antes / "roms" / "mame"
        kof = archivo(mame / "Lucha" / "kof98.zip")  # en subcarpeta: RetroBat también lo muestra
        sf2 = archivo(mame / "sf2.zip")
        malo = archivo(mame / "malo.zip")
        archivo(mame / "sinprobar.zip")
        copia = archivo(mame / "Otra" / "sf2ce.zip")
        visible = archivo(mame / "sf2ce.zip")
        tp = self.antes / "roms" / "teknoparrot" / "Juego.teknoparrot"
        archivo(tp / "game.exe")
        archivo(self.antes / "roms" / "snes" / "Aladdin (Spain).zip")
        (mame / "gamelist.xml").write_text(
            '<?xml version="1.0"?><gameList><game><path>./Lucha/kof98.zip</path><name>KOF 98</name></game>'
            '<game><path>./Otra/sf2ce.zip</path><name>SF2 CE</name><hidden>true</hidden></game></gameList>',
            encoding="utf-8")
        guardar_pruebas(self.antes, {kof: {"estado": "arranca"}, sf2: {"estado": "arranca"},
                                     malo: {"estado": "falla"}, copia: {"estado": "arranca"},
                                     tp: {"estado": "arranca"}})
        (self.antes / "emulationstation/.emulationstation/collections/custom-Fighting.cfg").write_text(
            "./roms/mame/Lucha/kof98.zip\nE:/RetroBat/roms/mame/sf2.zip\n", encoding="utf-8")
        self.visible = visible

        self.ahora = instalacion(base, "ahora")

    def tearDown(self):
        self.sin_clasificar.stop()
        self.temporal.cleanup()

    def referencia(self):
        ref = gp.crear_referencia(self.antes)
        gp.guardar_referencia(self.ahora, ref)
        return gp.leer_referencia(self.ahora)

    def test_la_referencia_guarda_jugables_categorias_y_copias_ocultas(self):
        ref = self.referencia()
        juegos = ref["juegos"]
        self.assertEqual(juegos["arcade:kof98"]["estado"], gp.JUGABLE)
        self.assertEqual(juegos["arcade:kof98"]["categorias"], ["Fighting"])
        self.assertEqual(juegos["arcade:sf2"]["categorias"], ["Fighting"])  # ruta de otra letra de disco
        self.assertEqual(juegos["arcade:malo"]["estado"], gp.NO_ARRANCA)
        self.assertEqual(juegos["arcade:sinprobar"]["estado"], gp.SIN_PROBAR)
        # La copia oculta de sf2ce arrancó: el juego visible cuenta como jugable.
        self.assertEqual(juegos["arcade:sf2ce"]["estado"], gp.JUGABLE)
        self.assertEqual(juegos["arcade:juego"]["estado"], gp.JUGABLE)
        self.assertIn("snes:aladdin", juegos)
        self.assertTrue((self.ahora / "user/tecnotics-gestor/referencia-juegos.json").is_file())

    def test_compara_con_la_instalacion_nueva(self):
        ref = self.referencia()
        # En la nueva: kof98 está en FBNeo y ya se probó; sf2 está sin probar; hay un jugable nuevo.
        kof = archivo(self.ahora / "roms" / "fbneo" / "kof98.zip")
        archivo(self.ahora / "roms" / "mame" / "sf2.zip")
        nuevo = archivo(self.ahora / "roms" / "mame" / "garou.zip")
        malo_antes = archivo(self.ahora / "roms" / "mame" / "malo.zip")
        guardar_pruebas(self.ahora, {kof: {"estado": "arranca"}, nuevo: {"estado": "arranca"},
                                     malo_antes: {"estado": "arranca"}})
        (self.ahora / "emulationstation/.emulationstation/collections/custom-Fighting.cfg").write_text(
            "./roms/mame/garou.zip\n", encoding="utf-8")
        filas = {f.clave: f for f in gp.comparar(self.ahora, ref)}
        self.assertEqual(filas["arcade:kof98"].grupo, "igual")
        self.assertEqual(filas["arcade:kof98"].sistemas_ahora, {"fbneo"})
        self.assertEqual(filas["arcade:sf2"].grupo, "por_probar")
        self.assertEqual(filas["arcade:sf2ce"].grupo, "falta")
        self.assertEqual(filas["arcade:garou"].grupo, "nuevo")
        self.assertEqual(filas["arcade:malo"].grupo, "nuevo")  # antes no arrancaba, ahora sí

        fighting = [f for f in filas.values() if "Fighting" in f.categorias]
        datos = gp.resumen(fighting)
        self.assertEqual((datos["jugables_antes"], datos["igual"], datos["por_probar"], datos["nuevo"]), (2, 1, 1, 1))
        self.assertIn("Antes: 2 jugables", gp.texto_resumen(datos))

    def test_sin_referencia_muestra_solo_lo_de_ahora(self):
        nuevo = archivo(self.ahora / "roms" / "mame" / "garou.zip")
        guardar_pruebas(self.ahora, {nuevo: {"estado": "arranca"}})
        filas = gp.comparar(self.ahora, gp.leer_referencia(self.ahora))
        self.assertEqual([(f.clave, f.grupo) for f in filas], [("arcade:garou", "nuevo")])

    def test_rechaza_una_carpeta_que_no_es_retrobat(self):
        with self.assertRaises(ValueError):
            gp.crear_referencia(Path(self.temporal.name) / "nada")

    def test_informe_csv(self):
        ref = self.referencia()
        destino = Path(self.temporal.name) / "informe.csv"
        gp.exportar_csv(destino, gp.comparar(self.ahora, ref))
        texto = destino.read_text(encoding="utf-8-sig")
        self.assertIn("Juego;Antes;Ahora", texto)
        self.assertIn("KOF 98;Jugable;No está", texto)


if __name__ == "__main__":
    unittest.main()
