"""Pruebas de la Biblioteca por estilo de juego: agrupar y retirar todos los juegos de un estilo."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from gestor_biblioteca import agrupar_por_estilo, eliminar_juegos, estilos_juegos
from gestor_core import Sistema
from gestor_duplicados import Entrada, carpeta_respaldos, marca_archivo, restaurar_respaldo
from gestor_estilos import NO_ES_JUEGO, SIN_ESTILO
from gestor_preparar import JuegoRetroBat
from test_gestor_categorias import ARCADE, GENEROS, SISTEMAS, gamelist

GENEROS_CASINO = GENEROS.replace("</genres>", """
  <genre><id>320</id><nom_en>Casino</nom_en><nom_es>Casino</nom_es></genre>
</genres>""")


class BibliotecaEstilosTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        cerrado = patch("gestor_categorias.retrobat_abierto", return_value=False)
        cerrado.start()
        self.addCleanup(cerrado.stop)
        sin_descargas = patch("gestor_estilos.lista_al_dia", return_value=None)
        sin_descargas.start()
        self.addCleanup(sin_descargas.stop)
        self.raiz = Path(temporal.name).resolve() / "RetroBat"
        self.escribir("retrobat.exe", "")
        self.escribir("emulationstation/.emulationstation/es_systems.cfg", SISTEMAS)
        self.escribir("emulationstation/resources/genres.xml", GENEROS_CASINO)
        self.escribir("emulationstation/resources/arcaderoms.xml", ARCADE)
        for rom in ("mame/sf2.zip", "mame/slots.zip", "mame/poker.zip", "snes/casino.sfc", "snes/smw.sfc",
                    "snes/ruleta.cue", "snes/ruleta.bin"):
            self.escribir(f"roms/{rom}", "x")
        self.escribir("roms/mame/gamelist.xml", gamelist(
            ("./sf2.zip", "Street Fighter II", "Fight / 2D"),
            ("./slots.zip", "Slots", "Casino"),
            ("./poker.zip", "Poker", "Casino")))
        self.escribir("roms/snes/gamelist.xml", gamelist(
            ("./casino.sfc", "Casino Kid", "Casino"),
            ("./smw.sfc", "Super Mario World", "Platform"),
            ("./ruleta.cue", "Ruleta", "Casino")))
        self.mame = Sistema("mame", "MAME", self.raiz / "roms" / "mame", frozenset({".zip"}))
        self.snes = Sistema("snes", "Super Nintendo", self.raiz / "roms" / "snes", frozenset({".sfc", ".cue"}))

    def escribir(self, relativa, texto):
        ruta = self.raiz / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")

    def juego(self, sistema, archivo, titulo):
        return JuegoRetroBat(sistema.identificador, sistema, sistema.carpeta / archivo, titulo)

    def entrada(self, sistema, archivo):
        ruta = sistema.carpeta / archivo
        return Entrada(sistema, ruta, None, marca_archivo(ruta))

    def rutas_catalogo(self, sistema):
        lista = ET.parse(sistema.carpeta / "gamelist.xml").getroot()
        return [juego.findtext("path") for juego in lista.iter("game")]

    def test_estilos_salen_de_las_fichas(self):
        juegos = [self.juego(self.mame, "sf2.zip", "Street Fighter II"), self.juego(self.mame, "slots.zip", "Slots"),
                  self.juego(self.snes, "casino.sfc", "Casino Kid")]
        estilos = estilos_juegos(self.raiz, juegos)
        self.assertEqual(estilos[juegos[0].ruta], ("Fighting", "Lucha"))
        self.assertEqual(estilos[juegos[1].ruta][0], "Casino")
        self.assertEqual(estilos[juegos[2].ruta][0], "Casino")

    def test_estilos_reutiliza_los_ya_calculados(self):
        juego = self.juego(self.mame, "sf2.zip", "Street Fighter II")
        with patch("gestor_biblioteca.Clasificador") as clasificador:
            estilos = estilos_juegos(self.raiz, [juego], previos={juego.ruta: ("Fighting", "Lucha")})
        clasificador.assert_not_called()
        self.assertEqual(estilos, {juego.ruta: ("Fighting", "Lucha")})

    def test_sin_genres_xml_falla_para_seguir_por_carpetas(self):
        (self.raiz / "emulationstation/resources/genres.xml").unlink()
        with self.assertRaises((OSError, ValueError)):
            estilos_juegos(self.raiz, [self.juego(self.mame, "sf2.zip", "Street Fighter II")])

    def test_agrupar_por_estilo_ordena_y_deja_al_final_sin_estilo(self):
        juegos = [self.juego(self.mame, f"{n}.zip", n) for n in ("a", "b", "c", "d", "e", "f", "g")]
        estilos = {juegos[0].ruta: ("Fighting", "Lucha"), juegos[1].ruta: ("Casino", ""),
                   juegos[2].ruta: ("Casino", ""), juegos[3].ruta: (NO_ES_JUEGO, ""),
                   juegos[4].ruta: (NO_ES_JUEGO, ""), juegos[5].ruta: (NO_ES_JUEGO, "")}
        grupos = agrupar_por_estilo(juegos, estilos)
        self.assertEqual([nombre for nombre, _, _ in grupos], ["Casino", "Fighting", SIN_ESTILO, NO_ES_JUEGO])
        self.assertEqual(grupos[1][1], "Lucha")
        self.assertEqual([j.titulo for j in grupos[2][2]], ["g"])  # sin estilo calculado
        self.assertEqual(len(grupos[3][2]), 3)

    def test_eliminar_juegos_de_dos_sistemas_a_respaldos(self):
        entradas = [self.entrada(self.mame, "slots.zip"), self.entrada(self.mame, "poker.zip"),
                    self.entrada(self.snes, "casino.sfc")]
        avances = []
        eliminados, respaldos, errores = eliminar_juegos(self.raiz, entradas, lambda *a: avances.append(a))
        self.assertEqual((eliminados, errores), (3, []))
        self.assertEqual(len(respaldos), 2)  # uno por sistema
        for respaldo in respaldos:
            self.assertEqual(respaldo.parent, carpeta_respaldos(self.raiz))
        guardados = sorted(r["ruta"] for respaldo in respaldos
                           for r in json.loads((respaldo / "originales.json").read_text(encoding="utf-8")))
        self.assertEqual(guardados, ["mame/poker.zip", "mame/slots.zip", "snes/casino.sfc"])
        self.assertTrue((respaldos[0] / "archivos" / "mame" / "slots.zip").is_file())
        # Los demás juegos y sus fichas siguen en su lugar.
        self.assertFalse((self.mame.carpeta / "slots.zip").exists())
        self.assertTrue((self.mame.carpeta / "sf2.zip").is_file())
        self.assertTrue((self.snes.carpeta / "smw.sfc").is_file())
        self.assertEqual(self.rutas_catalogo(self.mame), ["./sf2.zip"])
        self.assertEqual(self.rutas_catalogo(self.snes), ["./smw.sfc", "./ruleta.cue"])
        self.assertEqual(avances[-1][:2], (3, 3))
        # Se puede recuperar todo.
        for respaldo in respaldos:
            restaurar_respaldo(self.raiz, respaldo)
        self.assertTrue((self.mame.carpeta / "slots.zip").is_file())

    def test_salta_y_explica_el_juego_que_no_se_puede_retirar_solo(self):
        entradas = [self.entrada(self.snes, "casino.sfc"), self.entrada(self.snes, "ruleta.cue")]
        eliminados, respaldos, errores = eliminar_juegos(self.raiz, entradas)
        self.assertEqual((eliminados, len(respaldos), len(errores)), (1, 1, 1))
        self.assertIn("ruleta.cue", errores[0])
        self.assertIn("manualmente", errores[0])
        self.assertTrue((self.snes.carpeta / "ruleta.cue").is_file())
        self.assertTrue((self.snes.carpeta / "ruleta.bin").is_file())
        self.assertEqual(self.rutas_catalogo(self.snes), ["./smw.sfc", "./ruleta.cue"])

    def test_juego_que_cambio_se_salta(self):
        entrada = self.entrada(self.mame, "slots.zip")
        (self.mame.carpeta / "slots.zip").write_text("otro contenido", encoding="utf-8")
        eliminados, respaldos, errores = eliminar_juegos(self.raiz, [entrada])
        self.assertEqual((eliminados, respaldos, len(errores)), (0, [], 1))
        self.assertTrue((self.mame.carpeta / "slots.zip").is_file())

    def test_si_falla_el_catalogo_devuelve_los_archivos(self):
        entradas = [self.entrada(self.mame, "slots.zip")]
        with patch("gestor_biblioteca.guardar_catalogo", side_effect=ValueError("RetroBat modificó el catálogo.")):
            eliminados, respaldos, errores = eliminar_juegos(self.raiz, entradas)
        self.assertEqual((eliminados, respaldos), (0, []))
        self.assertIn("gamelist.xml", errores[0])
        self.assertTrue((self.mame.carpeta / "slots.zip").is_file())
        self.assertIn("./slots.zip", self.rutas_catalogo(self.mame))


class BibliotecaSeguridadTest(unittest.TestCase):
    setUp = BibliotecaEstilosTest.setUp
    escribir = BibliotecaEstilosTest.escribir

    def entrada_de(self, relativa, sistema):
        ruta = self.raiz / "roms" / relativa
        return Entrada(sistema, ruta, None, marca_archivo(ruta))

    def test_no_se_lleva_juegos_que_comparten_carpeta(self):
        mame = Sistema("mame", "MAME", (self.raiz / "roms" / "mame").resolve(), frozenset({".zip"}))
        paquete = mame.carpeta / "paquete"
        (paquete / "uno.zip").parent.mkdir(parents=True)
        (paquete / "uno.zip").write_text("1")
        (paquete / "otro.zip").write_text("2")
        entrada = Entrada(mame, paquete / "uno.zip", None, marca_archivo(paquete / "uno.zip"))
        # Simula un plan que retira la carpeta entera (como los paquetes de Windows).
        with patch("gestor_biblioteca.plan_eliminar", return_value=((paquete, marca_archivo(paquete)),)):
            eliminados, respaldos, errores = eliminar_juegos(
                self.raiz, [entrada], instalados=[paquete / "uno.zip", paquete / "otro.zip"])
        self.assertEqual((eliminados, respaldos), (0, []))
        self.assertIn("comparte", errores[0])
        self.assertTrue((paquete / "otro.zip").exists())

    def test_con_retrobat_abierto_no_retira(self):
        mame = Sistema("mame", "MAME", (self.raiz / "roms" / "mame").resolve(), frozenset({".zip"}))
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            with self.assertRaises(ValueError):
                eliminar_juegos(self.raiz, [self.entrada_de("mame/slots.zip", mame)])
        self.assertTrue((self.raiz / "roms" / "mame" / "slots.zip").exists())


if __name__ == "__main__":
    unittest.main()
