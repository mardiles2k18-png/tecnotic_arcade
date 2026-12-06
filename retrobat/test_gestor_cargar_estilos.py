"""Pruebas de los estilos en «Cargar sistemas»: estilo por fila, conteo, exclusiones y preferencias."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gestor_core import NUEVO_LISTO, NUEVO_PENDIENTE, REPETIDO_ORIGEN, Sistema, YA_INSTALADO
import gestor_cargar_estilos as ce
import gestor_estilos as est
from test_gestor_categorias import ARCADE, SISTEMAS
from test_gestor_estilos import CATVER, GENEROS_EXTRA


class EstilosDeFilasTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name).resolve()
        self.raiz = base / "RetroBat"
        cache = base / "cache"
        cache.mkdir()
        for relativa, texto in (("retrobat.exe", ""), ("emulationstation/.emulationstation/es_systems.cfg", SISTEMAS),
                                ("emulationstation/resources/genres.xml", GENEROS_EXTRA),
                                ("emulationstation/resources/arcaderoms.xml", ARCADE)):
            ruta = self.raiz / relativa
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding="utf-8")
        (cache / "catver.ini").write_text(CATVER, encoding="utf-8")
        self.origen = base / "origen"
        self.origen.mkdir()
        for nombre in ("sf2.zip", "100lions.zip", "neogeo.zip", "1942.zip", "raro.zip"):
            (self.origen / nombre).write_bytes(b"x")
        self.mame = Sistema("mame", "MAME", self.raiz / "roms" / "mame", frozenset({".zip"}))
        self.clasificador = est.Clasificador(self.raiz, descargar=False, carpeta=cache)

    def test_estilo_por_catver_y_por_ficha_de_origen(self):
        (self.origen / "gamelist.xml").write_text(
            "<gameList><game><path>./raro.zip</path><genre>Casino</genre></game></gameList>", encoding="utf-8")
        archivos = [self.origen / n for n in ("sf2.zip", "100lions.zip", "neogeo.zip", "raro.zip")] + [None]
        avances = []
        nombres, espanol = ce.estilos_de_filas(self.clasificador, self.mame, self.origen, archivos,
                                               lambda hecho, total, fase: avances.append((hecho, total)))
        self.assertEqual(nombres, ["Fighting", "Casino", est.NO_ES_JUEGO, "Casino", ce.SIN_DATO])
        self.assertEqual(espanol["Fighting"], "Lucha")
        self.assertEqual(avances[-1], (4, 5))

    def test_sin_clasificador_todo_queda_sin_dato(self):
        self.assertEqual(ce.estilos_de_filas(None, self.mame, self.origen, ["a", "b"]),
                         ([ce.SIN_DATO, ce.SIN_DATO], {}))

    def test_clasificador_que_falla_no_rompe_la_carga(self):
        def falla(_):
            raise OSError("sin permisos")
        self.assertIsNone(ce.crear_clasificador(self.raiz, falla))


class ExclusionesTest(unittest.TestCase):
    def setUp(self):
        self.filas = {"a": ([], None, None, NUEVO_LISTO), "b": ([], None, None, NUEVO_LISTO),
                      "c": ([], None, None, NUEVO_LISTO), "d": ([], None, None, YA_INSTALADO),
                      "e": ([], None, None, REPETIDO_ORIGEN), "f": ([], None, None, NUEVO_PENDIENTE),
                      "g": ([], None, None, NUEVO_LISTO)}
        self.estilos = {"a": "Fighting", "b": "Casino", "c": est.NO_ES_JUEGO, "d": "Casino",
                        "e": "Casino", "f": "Casino", "g": ce.SIN_DATO}

    def test_contar_estilos_del_mas_comun_y_sin_el_guion(self):
        self.assertEqual(ce.contar_estilos(self.estilos.values()),
                         [("Casino", 4), ("Fighting", 1), (est.NO_ES_JUEGO, 1)])

    def test_texto_de_cada_opcion(self):
        self.assertEqual(ce.texto_opcion("Fighting", 120, "Lucha"), "Fighting (Lucha) — 120")
        self.assertEqual(ce.texto_opcion("Casino", 812, "Casino"), "Casino — 812")

    def test_opciones_marcadas_salvo_las_excluidas(self):
        self.assertEqual(ce.opciones([("Casino", 4), (est.NO_ES_JUEGO, 1)], {"Casino"}),
                         [("Casino", 4, False), (est.NO_ES_JUEGO, 1, True)])

    def test_marcar_listos_salta_los_estilos_excluidos(self):
        self.assertEqual(ce.a_marcar(self.filas, self.estilos, set()), ["a", "b", "c", "g"])
        self.assertEqual(ce.a_marcar(self.filas, self.estilos, {"Casino"}), ["a", "c", "g"])

    def test_cuenta_los_nuevos_fuera_por_estilo(self):
        self.assertEqual(ce.fuera_por_estilo(self.filas, self.estilos, {"Casino"}), 3)  # no cuenta el instalado
        self.assertEqual(ce.fuera_por_estilo(self.filas, self.estilos, set()), 0)
        self.assertEqual(ce.fuera_por_estilo(self.filas, self.estilos, {"Casino"}, {"b"}), 2)  # marcado a mano

    def test_combinar_recuerda_los_de_otras_listas(self):
        self.assertEqual(ce.combinar_excluidos({"Casino", "Quiz"}, {"Casino", "Fighting"}, {"Fighting"}),
                         {"Quiz", "Fighting"})


class PreferenciasTest(unittest.TestCase):
    def test_guardar_sin_borrar_lo_demas(self):
        with TemporaryDirectory() as temporal:
            archivo = Path(temporal) / "sub" / "gestor-retrobat.json"
            self.assertEqual(ce.leer_excluidos(archivo), set())
            ce.actualizar_preferencias(archivo, {"retrobat": "C:/RetroBat"})
            ce.guardar_excluidos(archivo, {"Casino", "Adult"})
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            self.assertEqual(datos, {"retrobat": "C:/RetroBat", "estilos_excluidos": ["Adult", "Casino"]})
            self.assertEqual(ce.leer_excluidos(archivo), {"Casino", "Adult"})
            ce.actualizar_preferencias(archivo, {"retrobat": "D:/RetroBat"})
            self.assertEqual(ce.leer_excluidos(archivo), {"Casino", "Adult"})

    def test_archivo_danado_no_falla(self):
        with TemporaryDirectory() as temporal:
            archivo = Path(temporal) / "p.json"
            archivo.write_text("{roto", encoding="utf-8")
            self.assertEqual(ce.leer_excluidos(archivo), set())
            archivo.write_text('{"estilos_excluidos": "Casino"}', encoding="utf-8")
            self.assertEqual(ce.leer_excluidos(archivo), set())


if __name__ == "__main__":
    unittest.main()
