"""Pruebas de categorías elegidas a mano, nombres corregidos para el scraper y el informe sin información."""

import csv
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import gestor_categorias as cat
import gestor_fichas as fichas
from gestor_core import Sistema
from gestor_preparar import JuegoRetroBat
import test_gestor_categorias as base


class FichasTest(unittest.TestCase):
    # Misma instalación de prueba que las pruebas de categorías, sin repetir sus pruebas.
    escribir = base.CategoriasTest.escribir
    analisis = base.CategoriasTest.analisis
    categoria = base.CategoriasTest.categoria
    elegidos = base.CategoriasTest.elegidos

    def setUp(self):
        base.CategoriasTest.setUp(self)
        self.snes = Sistema("snes", "Super Nintendo", self.raiz / "roms" / "snes", frozenset({".sfc", ".zip"}))
        self.mame = Sistema("mame", "MAME", self.raiz / "roms" / "mame", frozenset({".zip"}))
        sin_accesos = patch("gestor_fichas.destinos_accesos_windows", return_value={})  # sin PowerShell en las pruebas
        sin_accesos.start()
        self.addCleanup(sin_accesos.stop)

    def juego(self, sistema, archivo, titulo):
        return JuegoRetroBat(sistema.identificador, sistema, sistema.carpeta / archivo, titulo)

    def generos(self):
        return cat.cargar_generos(self.raiz)[0]

    def ficha(self, sistema, archivo):
        lista = ET.parse(sistema.carpeta / "gamelist.xml").getroot()
        return next(j for j in lista.iter("game") if j.findtext("path") == f"./{archivo}")

    # ------------------------------------------------------------------ categorías a mano
    def test_categoria_a_mano_manda_y_escribe_el_genero(self):
        sinficha = self.juego(self.snes, "sinficha.sfc", "Sin ficha")
        fichas.asignar_categorias(self.raiz, [sinficha], ["g14", "saga_ms"], self.generos())
        self.assertEqual(self.ficha(self.snes, "sinficha.sfc").findtext("genre"), "Lucha")
        analisis = self.analisis()
        self.assertIn("snes/sinficha.sfc", self.elegidos(analisis, "g14"))
        self.assertIn("snes/sinficha.sfc", self.elegidos(analisis, "saga_ms"))

    def test_a_mano_tambien_saca_de_una_categoria(self):
        smw = self.juego(self.snes, "smw.sfc", "Super Mario World")
        fichas.asignar_categorias(self.raiz, [smw], ["saga_sf"], self.generos())
        analisis = self.analisis()
        self.assertNotIn("snes/smw.sfc", self.elegidos(analisis, "g7"))
        self.assertIn("snes/smw.sfc", self.elegidos(analisis, "saga_sf"))
        fichas.asignar_categorias(self.raiz, [smw], [], self.generos())  # volver a automático
        self.assertIn("snes/smw.sfc", self.elegidos(self.analisis(), "g7"))

    def test_no_asigna_con_retrobat_abierto(self):
        with patch("gestor_categorias.retrobat_abierto", return_value=True), self.assertRaises(ValueError):
            fichas.asignar_categorias(self.raiz, [self.juego(self.snes, "smw.sfc", "SMW")], ["g14"], self.generos())

    def test_sincronizar_agrega_juegos_nuevos_a_las_activas(self):
        cat.guardar(self.raiz, self.analisis(), {"saga_ms"}, {})
        coleccion = self.raiz / "emulationstation/.emulationstation/collections/custom-Metal Slug.cfg"
        self.assertNotIn("metal slug xx", coleccion.read_text(encoding="utf-8").casefold())
        self.escribir("roms/snes/Metal Slug XX.sfc", "x")
        rutas = list((self.raiz / "roms").rglob("*.sfc"))
        texto = cat.sincronizar_categorias(self.raiz, rutas=rutas)
        self.assertIn("Metal Slug (+1)", texto)
        self.assertIn("./roms/snes/Metal Slug XX.sfc", coleccion.read_text(encoding="utf-8"))
        # Sin cambios no vuelve a escribir.
        self.assertEqual(cat.sincronizar_categorias(self.raiz, rutas=rutas), "")

    def test_sincronizar_sin_activas_no_hace_nada(self):
        self.assertEqual(cat.sincronizar_categorias(self.raiz, rutas=[]), "")

    def test_sincronizar_puede_activar_una_categoria(self):
        cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        cat.sincronizar_categorias(self.raiz, activar=["saga_ms"], forzar=True)
        self.assertIn("saga_ms", cat.estado_guardado(self.raiz)["activas"])

    def test_sincronizar_con_retrobat_abierto_avisa(self):
        cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            self.assertIn("RetroBat está abierto", cat.sincronizar_categorias(self.raiz, rutas=[], forzar=True))

    # ------------------------------------------------------------------ corregir nombre
    def test_nombre_sugerido(self):
        casos = {
            "Saint Seiya Soldiers' Soul_ElEnemigos": "Saint Seiya Soldiers' Soul",
            "Cuphead - 1.3.4": "Cuphead",
            "Blade Strangers Build": "Blade Strangers",
            "vendetta super recargado Ver. 4.0(Double Dragon) - remake": "vendetta super recargado",
            "Street Fighter X Tekken Complete Pack": "Street Fighter X Tekken",
            "Mortal Kombat Trilogy PC": "Mortal Kombat Trilogy",
            "METAL SLUG XX": "METAL SLUG XX",
            "Juego (USA) [!]": "Juego",
        }
        for original, esperado in casos.items():
            self.assertEqual(fichas.nombre_sugerido(original), esperado, original)

    def test_nombres_genericos(self):
        self.assertTrue(fichas.es_generico("DiscContentPC"))
        self.assertTrue(fichas.es_generico("Launcher"))
        self.assertFalse(fichas.es_generico("Cuphead"))

    def test_corregir_nombre_renombra_archivo_ficha_y_categorias(self):
        cat.guardar(self.raiz, self.analisis(), {"g7"}, {})
        smw = self.juego(self.snes, "smw.sfc", "Super Mario World")
        fichas.asignar_categorias(self.raiz, [smw], ["g7"], self.generos())
        nueva = fichas.corregir_nombre(self.raiz, smw, "Super Mario World: Super Mario Bros. 4")
        self.assertEqual(nueva.name, "Super Mario World Super Mario Bros. 4.sfc")
        self.assertTrue(nueva.is_file())
        self.assertFalse((self.snes.carpeta / "smw.sfc").exists())
        nodo = self.ficha(self.snes, nueva.name)
        self.assertEqual(nodo.findtext("name"), "Super Mario World: Super Mario Bros. 4")
        coleccion = (self.raiz / "emulationstation/.emulationstation/collections/custom-Platform.cfg").read_text(
            encoding="utf-8")
        self.assertIn(f"./roms/snes/{nueva.name}", coleccion)
        self.assertNotIn("./roms/snes/smw.sfc", coleccion)
        self.assertIn(f"snes/{nueva.name}".casefold(), fichas.cargar_manuales(self.raiz))

    def test_corregir_solo_mayusculas(self):
        smw = self.juego(self.snes, "smw.sfc", "SMW")
        nueva = fichas.corregir_nombre(self.raiz, smw, "SMW")
        self.assertEqual(nueva.name, "SMW.sfc")
        self.assertTrue(nueva.is_file())

    def test_en_arcade_solo_cambia_el_nombre_visible(self):
        sf2 = self.juego(self.mame, "sf2.zip", "SF2")
        self.assertFalse(fichas.puede_renombrar_archivo(sf2))
        with self.assertRaises(ValueError):
            fichas.corregir_nombre(self.raiz, sf2, "Street Fighter II")
        nueva = fichas.corregir_nombre(self.raiz, sf2, "Street Fighter II", renombrar_archivo=False)
        self.assertEqual(nueva.name, "sf2.zip")
        self.assertEqual(self.ficha(self.mame, "sf2.zip").findtext("name"), "Street Fighter II")

    def test_no_pisa_otro_juego(self):
        with self.assertRaises(ValueError):
            fichas.corregir_nombre(self.raiz, self.juego(self.snes, "sf2.sfc", "SF2"), "smw")
        self.assertTrue((self.snes.carpeta / "sf2.sfc").is_file())

    # ------------------------------------------------------------------ informe
    def test_informe_lista_los_juegos_sin_informacion(self):
        (self.snes.carpeta / "images").mkdir()
        (self.snes.carpeta / "images" / "smw.png").write_bytes(b"x")
        lista = ET.parse(self.snes.carpeta / "gamelist.xml").getroot()
        smw = next(j for j in lista.iter("game") if j.findtext("path") == "./smw.sfc")
        ET.SubElement(smw, "desc").text = "Plataformas"
        ET.SubElement(smw, "image").text = "./images/smw.png"
        ET.ElementTree(lista).write(self.snes.carpeta / "gamelist.xml", encoding="utf-8")
        self.escribir("roms/snes/DiscContentPC.sfc", "x")
        self.escribir("roms/snes/Cuphead - 1.3.4.sfc", "x")
        juegos = [self.juego(self.snes, nombre, Path(nombre).stem)
                  for nombre in ("smw.sfc", "sinficha.sfc", "DiscContentPC.sfc", "Cuphead - 1.3.4.sfc")]
        filas = {fila["Archivo"]: fila for fila in fichas.filas_informe(juegos)}
        self.assertNotIn("smw.sfc", filas)
        self.assertEqual(filas["DiscContentPC.sfc"]["Razón probable"], "Nombre genérico")
        self.assertEqual(filas["Cuphead - 1.3.4.sfc"]["Razón probable"], "Texto de más en el nombre")
        self.assertEqual(filas["Cuphead - 1.3.4.sfc"]["Nombre sugerido"], "Cuphead")
        self.assertEqual(filas["Cuphead - 1.3.4.sfc"]["Estado"], "Sin información")
        self.assertIn("imagen", filas["sinficha.sfc"]["Qué falta"])
        tabla, documento = fichas.guardar_informe(self.raiz, list(filas.values()), "Super Nintendo")
        with tabla.open(encoding="utf-8-sig") as entrada:
            self.assertEqual(len(list(csv.DictReader(entrada, delimiter=";"))), 3)
        self.assertIn("Creative Studio", documento.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
