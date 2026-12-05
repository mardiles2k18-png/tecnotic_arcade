"""Pruebas del estilo de cada juego: fichas, catver.ini (arcade) y listas de libretro (consolas)."""

import io
import os
from pathlib import Path
import time
from tempfile import TemporaryDirectory
import unittest
from urllib.error import URLError
import zipfile
import zlib

from gestor_core import Sistema
import gestor_estilos as est
from test_gestor_categorias import ARCADE, GENEROS, SISTEMAS

GENEROS_EXTRA = GENEROS.replace("</genres>", """
  <genre><id>1</id><nom_en>Beat'em Up</nom_en><nom_es>Beat'em Up</nom_es></genre>
  <genre><id>320</id><nom_en>Casino</nom_en><nom_es>Casino</nom_es></genre>
  <genre><id>10</id><nom_en>Action</nom_en><nom_es>Acción</nom_es></genre>
  <genre><id>2917</id><nom_en>Breakout games</nom_en><nom_es>Rompe ladrillos</nom_es><parent>10</parent></genre>
  <genre><id>2870</id><nom_en>Horizontal</nom_en><nom_es>Horizontal</nom_es><parent>79</parent></genre>
  <genre><id>685</id><nom_en>Sports</nom_en><nom_es>Deportes</nom_es></genre>
  <genre><id>3034</id><nom_en>Fighting</nom_en><nom_es>Lucha deportiva</nom_es><altname>Fighting</altname><parent>685</parent></genre>
</genres>""")

CATVER = """;; catver.ini 0.289 / 21-Aug-26 / MAME 0.289 ;;
[FOLDER_SETTINGS]
RootFolderIcon mame
[Category]
sf2=Fighter / Versus
ddragon=Fighter / 2.5D
1942=Shooter / Flying Vertical
mslug=Platform / Shooter Scrolling
100lions=Slot Machine / Video Slot
pokerx=Gambling / Poker * Mature *
neogeo=System / BIOS
arkanoid=Ball & Paddle / Breakout
pong=TTL * Ball & Paddle
[VerAdded]
sf2=0.30
"""

DAT = '''clrmamepro (
\tname "Nintendo - Super Nintendo Entertainment System"
)

game (
\tcomment "Street Fighter II - The World Warrior (USA)"
\tgenre "Fighting"
\trom ( crc 11111111 )
)

game (
\tcomment "Super Mario World (USA)"
\tgenre "Platform"
\trom ( crc %s )
)
'''


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class EstilosTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name).resolve()
        self.raiz = base / "RetroBat"
        self.cache = base / "cache"
        self.cache.mkdir()
        for relativa, texto in (("retrobat.exe", ""), ("emulationstation/.emulationstation/es_systems.cfg", SISTEMAS),
                                ("emulationstation/resources/genres.xml", GENEROS_EXTRA),
                                ("emulationstation/resources/arcaderoms.xml", ARCADE)):
            ruta = self.raiz / relativa
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding="utf-8")
        (self.cache / "catver.ini").write_text(CATVER, encoding="utf-8")
        self.smw = base / "origen" / "Super Mario Bros Hack.sfc"
        self.smw.parent.mkdir()
        self.smw.write_bytes(b"cartucho")
        crc = f"{zlib.crc32(b'cartucho') & 0xFFFFFFFF:08X}"
        (self.cache / est.DATS_LIBRETRO["snes"]).write_text(DAT % crc, encoding="utf-8")
        self.mame = Sistema("mame", "MAME", self.raiz / "roms" / "mame", frozenset({".zip"}))
        self.snes = Sistema("snes", "Super Nintendo", self.raiz / "roms" / "snes", frozenset({".sfc"}))
        self.clasificador = est.Clasificador(self.raiz, descargar=False, carpeta=self.cache)

    def nombre(self, sistema, archivo, genero=""):
        return self.clasificador.nombre(self.clasificador.estilo(sistema, Path(archivo), genero))

    def test_arcade_sin_ficha_usa_catver(self):
        self.assertEqual(self.nombre(self.mame, "sf2.zip"), "Fighting")
        self.assertEqual(self.nombre(self.mame, "ddragon.zip"), "Beat'em Up")
        self.assertEqual(self.nombre(self.mame, "1942.zip"), "Shoot'em Up")
        self.assertEqual(self.nombre(self.mame, "100lions.zip"), "Casino")
        self.assertEqual(self.nombre(self.mame, "arkanoid.zip"), "Action")

    def test_clon_usa_el_estilo_del_original(self):
        self.assertEqual(self.nombre(self.mame, "sf2ua.zip"), "Fighting")

    def test_metal_slug_entra_en_run_and_gun(self):
        estilo = self.clasificador.estilo(self.mame, Path("mslug.zip"))
        self.assertIn("runandgun", self.clasificador.categorias(estilo))
        self.assertEqual(self.clasificador.nombre(estilo), "Shooter")

    def test_vertical_y_adulto_y_no_juegos(self):
        self.assertIn("vertical", self.clasificador.categorias(self.clasificador.estilo(self.mame, Path("1942.zip"))))
        self.assertTrue(self.clasificador.estilo(self.mame, Path("pokerx.zip")).adulto)
        self.assertEqual(self.nombre(self.mame, "neogeo.zip"), est.NO_ES_JUEGO)
        self.assertEqual(self.nombre(self.mame, "pong.zip"), est.NO_ES_JUEGO)

    def test_la_ficha_manda_sobre_catver(self):
        self.assertEqual(self.nombre(self.mame, "sf2.zip", "Shoot'em Up / Vertical"), "Shoot'em Up")

    def test_desconocido_queda_sin_estilo(self):
        self.assertEqual(self.nombre(self.mame, "noexiste.zip"), est.SIN_ESTILO)

    def test_consola_por_nombre_no_intro(self):
        self.assertEqual(self.nombre(self.snes, "Street Fighter II - The World Warrior (USA).sfc"), "Fighting")
        # «Fighting» de libretro es Lucha (14), no el subgénero deportivo de genres.xml.
        estilo = self.clasificador.estilo(self.snes, Path("Street Fighter II - The World Warrior (Europe).sfc"))
        self.assertIn(14, estilo.ids)
        self.assertEqual(estilo.fuente, "libretro")

    def test_consola_por_crc_aunque_el_nombre_no_coincida(self):
        self.assertEqual(self.nombre(self.snes, self.smw), "Platform")

    def test_crc_dentro_de_un_zip(self):
        archivo = self.smw.with_suffix(".zip")
        with zipfile.ZipFile(archivo, "w") as comprimido:
            comprimido.writestr("juego.sfc", b"cartucho")
        self.assertEqual(self.nombre(self.snes, archivo), "Platform")

    def test_ficha_del_destino_para_juegos_por_cargar(self):
        (self.raiz / "roms" / "mame").mkdir(parents=True)
        (self.raiz / "roms" / "mame" / "gamelist.xml").write_text(
            "<gameList><game><path>./raro.zip</path><genre>Casino</genre></game></gameList>", encoding="utf-8")
        estilo = self.clasificador.estilo(self.mame, Path("C:/origen/raro.zip"), buscar_destino=True)
        self.assertEqual(self.clasificador.nombre(estilo), "Casino")

    def test_nombre_en_espanol_para_el_gestor(self):
        self.assertEqual(self.clasificador.nombre_es("Fighting"), "Lucha")


class DescargaTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)

    def test_descarga_y_guarda(self):
        pedidas = []

        def abrir(url, timeout):
            pedidas.append(url)
            return Respuesta(CATVER.encode())
        ruta = est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=abrir, carpeta=self.carpeta)
        self.assertEqual(est.leer_catver(ruta)["sf2"], "Fighter / Versus")
        self.assertEqual(pedidas, [est.CATVER_URL])
        # Recién descargada: no se vuelve a pedir.
        est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=abrir, carpeta=self.carpeta)
        self.assertEqual(len(pedidas), 1)

    def test_sin_internet_usa_la_copia_vieja(self):
        ruta = self.carpeta / "catver.ini"
        ruta.write_text(CATVER, encoding="utf-8")
        viejo = time.time() - est.VIGENCIA - 10
        os.utime(ruta, (viejo, viejo))

        def sin_red(url, timeout):
            raise URLError("sin internet")
        self.assertEqual(est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=sin_red, carpeta=self.carpeta), ruta)

    def test_sin_internet_ni_copia_no_falla(self):
        def sin_red(url, timeout):
            raise URLError("sin internet")
        self.assertIsNone(est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=sin_red, carpeta=self.carpeta))

    def test_descarga_cortada_no_rompe_y_espera_antes_de_reintentar(self):
        import http.client
        pedidas = []

        def cortada(url, timeout):
            pedidas.append(url)
            raise http.client.IncompleteRead(b"parcial")
        self.assertIsNone(est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=cortada, carpeta=self.carpeta))
        self.assertIsNone(est.lista_al_dia(est.CATVER_URL, "catver.ini", abrir=cortada, carpeta=self.carpeta))
        self.assertEqual(len(pedidas), 1)  # el segundo intento espera unas horas
        self.assertEqual(list(self.carpeta.glob("*.tmp")), [])

    def test_clasificador_avisa_las_listas_que_faltan(self):
        from unittest.mock import patch
        with patch("gestor_estilos.lista_al_dia", return_value=None):
            raiz = self.carpeta / "RetroBat"
            for relativa, texto in (("emulationstation/resources/genres.xml", GENEROS_EXTRA),
                                    ("emulationstation/resources/arcaderoms.xml", ARCADE)):
                (raiz / relativa).parent.mkdir(parents=True, exist_ok=True)
                (raiz / relativa).write_text(texto, encoding="utf-8")
            clasificador = est.Clasificador(raiz)
            mame = Sistema("mame", "MAME", raiz / "roms" / "mame", frozenset({".zip"}))
            self.assertEqual(clasificador.nombre(clasificador.estilo(mame, Path("sf2.zip"))), est.SIN_ESTILO)
            self.assertTrue(clasificador.faltan)

    def test_solo_descarga_desde_github(self):
        def abrir(url, timeout):
            raise AssertionError("no debía descargar")
        self.assertIsNone(est.lista_al_dia("https://ejemplo.com/catver.ini", "x.ini", abrir=abrir,
                                           carpeta=self.carpeta))


if __name__ == "__main__":
    unittest.main()
