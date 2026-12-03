"""Pruebas de migración entre instalaciones temporales de RetroBat."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from xml.etree import ElementTree as ET
import zipfile
import zlib

import gestor_migracion
from gestor_migracion import PARCIAL, aplicar_migracion, comparar_instalaciones, preparar_migracion


SISTEMAS = """<systemList>
<system><name>snes</name><fullname>Super Nintendo</fullname>
<path>~/../roms/snes</path><extension>.sfc</extension></system>
<system><name>megadrive</name><fullname>Mega Drive</fullname>
<path>~/../roms/megadrive</path><extension>.md</extension></system>
</systemList>"""


class MigracionTest(TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name).resolve()
        self.origen = base / "Origen"
        self.destino = base / "Destino"
        for instalacion in (self.origen, self.destino):
            self.escribir(instalacion, "retrobat.exe", b"ejecutable simulado")
            self.escribir(instalacion, "emulationstation/.emulationstation/es_systems.cfg", SISTEMAS)
            self.escribir(instalacion, "system/modules/rb_gui/bios_local.json", json.dumps({
                "snes": {"biosFiles": [{"file": "bios/nueva.bin"}, {"file": "bios/existente.bin"}]},
            }))

    def escribir(self, instalacion, ruta, datos):
        salida = instalacion / ruta
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_bytes(datos.encode("utf-8") if isinstance(datos, str) else datos)
        return salida

    def comparar(self):
        return comparar_instalaciones(self.origen, self.destino)

    def sistema(self, comparacion, clave="snes"):
        return next(sistema for sistema in comparacion.sistemas if sistema.clave == clave)

    def test_categorias_de_mame_desde_catalogos_sin_fichas(self):
        origen = self.origen.parent / "MAME"
        destino = self.destino.parent / "Respaldo nuevo"
        for nombre in ("sf2.zip", "mk.zip", "outrun.zip", "desconocido.zip", "1942.zip"):
            self.escribir(origen, nombre, nombre)
        datos = self.origen.parent / "Catalogos"
        generos = self.escribir(datos, "genres.xml", """<genres>
            <genre><id>14</id><nom_en>Fighting</nom_en></genre>
            <genre><id>28</id><nom_en>Racing</nom_en></genre>
            <genre><id>79</id><nom_en>Shoot'em Up</nom_en></genre>
        </genres>""")
        arcade = self.escribir(datos, "arcaderoms.xml", """<arcade>
            <rom id="sf2" name="Street Fighter II"/>
            <rom id="1942" name="1942" vert="true"/>
        </arcade>""")
        catver = self.escribir(datos, "catver.ini",
                               "[Category]\nsf2=Fighter / Versus\nmk=Fighter / Versus\n"
                               "outrun=Driving / Race\n1942=Shooter / Flying Vertical\n")
        listas = {"genres.xml": generos, "arcaderoms.xml": arcade, "catver.ini": catver}
        with mock.patch("gestor_estilos.lista_al_dia", side_effect=lambda url, nombre, **kw: listas[nombre]):
            comparacion = comparar_instalaciones(origen, destino, clasificar=True)
        sistema = self.sistema(comparacion, "mame")
        juegos = {j.clave: j for j in sistema.juegos}
        categorias = {nombre: {j.clave for j in grupo} for nombre, grupo in sistema.categorias.items()}
        self.assertEqual(juegos["sf2.zip"].nombre, "Street Fighter II")
        self.assertEqual(categorias["Fighting"], {"sf2.zip", "mk.zip"})
        self.assertEqual(categorias["Racing"], {"outrun.zip"})
        self.assertEqual(categorias["Sin categoría"], {"desconocido.zip"})
        self.assertEqual(categorias["Vertical Arcade"], categorias["Shoot'em Up"])

        for seleccion, esperados in (
            (None, set(juegos)),
            (categorias["Fighting"], {"sf2.zip", "mk.zip"}),
            (categorias["Fighting"] - {"mk.zip"}, {"sf2.zip"}),
            (categorias["Vertical Arcade"] | categorias["Shoot'em Up"], {"1942.zip"}),
        ):
            with self.subTest(seleccion=seleccion):
                plan = preparar_migracion(comparacion, {"mame": seleccion})
                self.assertCountEqual((a.destino.name for a in plan.archivos), esperados)

    def test_sin_internet_conserva_categoria_y_nombre_de_ficha(self):
        origen = self.origen.parent / "MAME"
        destino = self.destino.parent / "Respaldo nuevo"
        self.escribir(origen, "sf2.zip", b"rom")
        self.escribir(origen, "gamelist.xml", """<gameList>
            <game><path>./sf2.zip</path><name>Mi Street Fighter</name><genre>Lucha</genre></game>
        </gameList>""")
        with mock.patch("gestor_estilos.lista_al_dia", return_value=None):
            comparacion = comparar_instalaciones(origen, destino, clasificar=True)
        sistema = self.sistema(comparacion, "mame")
        self.assertEqual(sistema.juegos[0].nombre, "Mi Street Fighter")
        self.assertEqual(sistema.categorias, {"Lucha": list(sistema.juegos)})

    def test_categoria_de_consola_reconoce_zip_renombrado_por_crc(self):
        origen = self.origen.parent / "SNES"
        destino = self.destino.parent / "Respaldo nuevo"
        archivo = self.escribir(origen, "Mi juego.zip", b"")
        contenido = b"ROM de prueba"
        with zipfile.ZipFile(archivo, "w") as comprimido:
            comprimido.writestr("juego.sfc", contenido)
        datos = self.origen.parent / "Catalogos"
        generos = self.escribir(datos, "genres.xml",
                               "<genres><genre><id>7</id><nom_en>Platform</nom_en></genre></genres>")
        dat = self.escribir(datos, "snes.dat", f'''game (
    name "Super Mario World (USA)"
    genre "Platform"
    rom ( name "Super Mario World (USA).sfc" size {len(contenido)} crc {zlib.crc32(contenido):08X} )
)
''')
        with mock.patch("gestor_estilos.lista_al_dia", side_effect=[generos, dat]):
            comparacion = comparar_instalaciones(origen, destino, clasificar=True)
        sistema = self.sistema(comparacion)
        self.assertEqual(sistema.categorias, {"Platform": list(sistema.juegos)})
        self.assertEqual(sistema.juegos[0].nombre, "Super Mario World (USA)")

    def test_ficha_invalida_de_sistema_incompatible_no_frena_la_migracion(self):
        solo_snes = SISTEMAS.split("<system><name>megadrive")[0] + "</systemList>"
        self.escribir(self.destino, "emulationstation/.emulationstation/es_systems.cfg", solo_snes)
        self.escribir(self.origen, "roms/megadrive/Juego.md", b"otro juego")
        self.escribir(self.origen, "roms/megadrive/gamelist.xml", "<gameList><game")
        self.escribir(self.origen, "roms/snes/Juego.sfc", b"juego nuevo")
        with mock.patch("gestor_estilos.lista_al_dia", return_value=None):
            comparacion = comparar_instalaciones(self.origen, self.destino, clasificar=True)
        self.assertEqual(self.sistema(comparacion, "megadrive").estado, "no_compatible")
        plan = preparar_migracion(comparacion, {"snes": None})
        self.assertEqual([a.destino.name for a in plan.archivos], ["Juego.sfc"])

    def test_conflicto_conserva_destino_y_reemplazo_explicito_crea_respaldo(self):
        ruta = "roms/snes/Mario.sfc"
        datos_origen = b"rom: version A"
        datos_destino = b"rom: version B"
        original = self.escribir(self.origen, ruta, datos_origen)
        existente = self.escribir(self.destino, ruta, datos_destino)
        nuevo = self.escribir(self.origen, "roms/snes/Nuevo.sfc", b"rom nueva")
        comparacion = self.comparar()
        sistema = self.sistema(comparacion)
        self.assertEqual(sistema.estado, "diferente")
        juego = next(juego for juego in sistema.juegos if juego.clave == "mario.sfc")
        self.assertEqual(juego.estado, "conflicto")

        plan = preparar_migracion(comparacion, {"snes": None})
        aplicar_migracion(plan)
        self.assertEqual(existente.read_bytes(), datos_destino)
        self.assertEqual((self.destino / "roms/snes/Nuevo.sfc").read_bytes(), nuevo.read_bytes())

        plan = preparar_migracion(self.comparar(), {"snes": {juego.clave}}, [("snes", juego.clave)])
        resultado = aplicar_migracion(plan)
        self.assertEqual(existente.read_bytes(), datos_origen)
        self.assertEqual(original.read_bytes(), datos_origen)
        self.assertIsNotNone(resultado.respaldo)
        self.assertIn(datos_destino, [archivo.read_bytes() for archivo in resultado.respaldo.rglob("*.sfc")])

    def test_copia_sistema_faltante_y_respeta_los_sistemas_seleccionados(self):
        ruta = "roms/megadrive/Aventura.md"
        original = self.escribir(self.origen, ruta, b"rom de megadrive")
        self.escribir(self.origen, "roms/snes/Otro.sfc", b"rom de snes")
        comparacion = self.comparar()
        sistema = self.sistema(comparacion, "megadrive")
        self.assertEqual(sistema.estado, "faltante")
        self.assertEqual([juego.estado for juego in sistema.juegos], ["faltante"])

        aplicar_migracion(preparar_migracion(comparacion, {"megadrive": None}))
        self.assertEqual((self.destino / ruta).read_bytes(), original.read_bytes())
        self.assertFalse((self.destino / "roms/snes/Otro.sfc").exists())

    def test_carpeta_externa_compara_rom_renombrada_y_copia_medios(self):
        origen = self.origen.parent / "Super Nintendo"
        self.escribir(origen, "Mario.sfc", b"contenido original")
        self.escribir(origen, "videos/Mario.mp4", b"video")
        self.escribir(origen, "gamelist.xml", """
            <gameList><game><path>./Mario.sfc</path><video>./videos/Mario.mp4</video></game></gameList>
        """)
        self.escribir(self.destino, "roms/snes/Mario europeo.sfc", b"contenido original")

        comparacion = comparar_instalaciones(origen, self.destino)
        plan = preparar_migracion(comparacion, {"snes": None})
        self.assertEqual([a.destino.name for a in plan.archivos], ["Mario.mp4"])
        aplicar_migracion(plan)
        self.assertFalse((self.destino / "roms/snes/Mario.sfc").exists())
        self.assertIn("./Mario europeo.sfc", (self.destino / "roms/snes/gamelist.xml").read_text())

    def test_consolida_respaldos_y_no_recopia_los_juegos(self):
        origen = self.origen.parent / "Disco antiguo"
        destino = self.destino.parent / "Respaldo nuevo"
        self.escribir(origen, "coleccion/Naomi/Juego.zip", b"rom Naomi")
        self.escribir(origen, "coleccion/Consola/Juego.sfc", b"rom SNES")
        self.escribir(destino, "Naomi/Ya guardado.zip", b"rom Naomi")

        comparacion = comparar_instalaciones(origen, destino)
        aplicar_migracion(preparar_migracion(comparacion, {"naomi": None, "snes": None}))
        self.assertFalse((destino / "Naomi/Juego.zip").exists())
        self.assertEqual((destino / "roms/snes/Juego.sfc").read_bytes(), b"rom SNES")
        repetida = comparar_instalaciones(origen, destino)
        self.assertFalse(preparar_migracion(repetida, {"naomi": None, "snes": None}).archivos)

    def test_rechaza_la_raiz_de_un_disco_como_destino(self):
        raiz = Path(self.origen.anchor)
        with self.assertRaisesRegex(ValueError, "no el disco completo"):
            comparar_instalaciones(self.origen, raiz)

    def test_ignora_uniones_de_windows_dentro_de_un_sistema(self):
        import _winapi
        origen = self.origen.parent / "Disco antiguo"
        destino = self.destino.parent / "Respaldo nuevo"
        self.escribir(origen, "Naomi/Juego.zip", b"rom Naomi")
        self.escribir(destino, "Naomi/Ya guardado.zip", b"rom Naomi")
        otra = self.escribir(self.destino.parent, "Otra/Cosa.zip", b"fuera").parent
        _winapi.CreateJunction(str(otra), str(destino / "Naomi" / "Programas"))

        comparacion = comparar_instalaciones(origen, destino)
        plan = preparar_migracion(comparacion, {"naomi": None})
        self.assertFalse(plan.archivos)

    def test_distingue_sistema_incompatible_de_sistema_solo_en_destino(self):
        sin_megadrive = SISTEMAS[:SISTEMAS.index('<system><name>megadrive')] + "</systemList>"
        self.escribir(self.destino, "emulationstation/.emulationstation/es_systems.cfg", sin_megadrive)
        self.escribir(self.origen, "roms/megadrive/Aventura.md", b"rom de megadrive")
        self.escribir(self.destino, "roms/snes/Local.sfc", b"solo en destino")

        comparacion = self.comparar()
        self.assertEqual(self.sistema(comparacion, "megadrive").estado, "no_compatible")
        self.assertEqual(self.sistema(comparacion).estado, "solo_destino")

    def test_copia_pista_bin_referenciada_aunque_el_sistema_solo_liste_cue(self):
        sistemas = SISTEMAS.replace(".sfc", ".cue")
        for instalacion in (self.origen, self.destino):
            self.escribir(instalacion, "emulationstation/.emulationstation/es_systems.cfg", sistemas)
        descriptor = "roms/snes/Juego.cue"
        pista = "roms/snes/Pistas/Pista 01.bin"
        self.escribir(self.origen, descriptor, 'FILE "Pistas/Pista 01.bin" BINARY\nTRACK 01 MODE1/2352\n')
        self.escribir(self.origen, pista, b"pista de prueba")

        comparacion = self.comparar()
        self.assertEqual([juego.clave for juego in self.sistema(comparacion).juegos], ["juego.cue"])
        aplicar_migracion(preparar_migracion(comparacion, {"snes": None}))
        self.assertEqual((self.destino / descriptor).read_bytes(), (self.origen / descriptor).read_bytes())
        self.assertEqual((self.destino / pista).read_bytes(), b"pista de prueba")

    def test_crea_respaldo_y_luego_completa_solo_los_faltantes(self):
        archivo = self.destino / "Respaldos" / "Arcade"
        self.destino = archivo
        self.escribir(self.origen, "roms/snes/Mario.sfc", b"mario")
        self.escribir(self.origen, "roms/megadrive/Local.md", b"megadrive")
        self.escribir(self.origen, "roms/snes/images/Mario.png", b"imagen")
        self.escribir(self.origen, "system/loadingscreens/snes.mp4", b"video")
        self.escribir(self.origen, "bios/otro/nueva.bin", b"bios compartida")

        comparacion = self.comparar()
        self.assertTrue(comparacion.carpeta_respaldo)
        self.assertEqual(comparacion.bios_compartidas_pendientes, 1)
        self.assertEqual(self.sistema(comparacion).conteo, (1, 0, 1))
        plan = preparar_migracion(comparacion, {"snes": None}, incluir_bios_compartidas=True)
        self.assertFalse(archivo.exists())
        aplicar_migracion(plan)
        self.assertFalse((archivo / "roms/megadrive").exists())
        for ruta in ("roms/snes/Mario.sfc", "roms/snes/images/Mario.png",
                     "system/loadingscreens/snes.mp4", "bios/otro/nueva.bin"):
            self.assertTrue((archivo / ruta).is_file(), ruta)

        self.escribir(self.origen, "roms/snes/Nuevo.sfc", b"nuevo")
        self.escribir(self.destino, "roms/snes/Exclusivo.sfc", b"solo en el respaldo")
        self.escribir(self.origen, "roms/snes/videos/Mario.mp4", b"video nuevo")
        comparacion = self.comparar()
        self.assertEqual(self.sistema(comparacion).conteo, (2, 2, 1))
        plan = preparar_migracion(comparacion, {"snes": None})
        self.assertEqual({a.destino.name for a in plan.archivos}, {"Nuevo.sfc", "Mario.mp4"})
        aplicar_migracion(plan)
        self.assertEqual(self.sistema(self.comparar()).conteo, (2, 3, 0))
        self.assertTrue((archivo / "roms/snes/Exclusivo.sfc").is_file())

    def test_cuenta_un_juego_multidisco_y_repara_el_respaldo_incompleto(self):
        sistemas = SISTEMAS.replace(".sfc", ".m3u .cue .bin")
        for instalacion in (self.origen, self.destino):
            self.escribir(instalacion, "emulationstation/.emulationstation/es_systems.cfg", sistemas)
            self.escribir(instalacion, "roms/snes/Juego.m3u", "Disco.cue\n")
            self.escribir(instalacion, "roms/snes/Disco.cue", 'FILE "Disco.bin" BINARY\n')
        self.escribir(self.origen, "roms/snes/Disco.bin", b"pista")
        comparacion = self.comparar()
        sistema = self.sistema(comparacion)
        self.assertEqual(sistema.conteo, (1, 1, 1))
        self.assertEqual([(j.clave, j.estado) for j in sistema.juegos], [("juego.m3u", "incompleto")])
        aplicar_migracion(preparar_migracion(comparacion, {"snes": None}))
        self.assertEqual(self.sistema(self.comparar()).conteo, (1, 1, 0))

    def test_rechaza_respaldo_dentro_del_origen(self):
        self.destino = self.origen / "otro" / "respaldo"
        with self.assertRaisesRegex(ValueError, "separadas"):
            self.comparar()
        self.assertFalse(self.destino.exists())

    def test_catalogo_editado_entre_comparar_y_preparar_se_conserva(self):
        self.escribir(self.origen, "roms/snes/Mario.sfc", b"rom de prueba")
        self.escribir(self.origen, "roms/snes/gamelist.xml", """<gameList><game>
            <path>./Mario.sfc</path><name>Super Mario</name>
        </game></gameList>""")
        catalogo = self.escribir(self.destino, "roms/snes/gamelist.xml", "<gameList />")
        comparacion = self.comparar()
        editado = b"<gameList><game><path>./Mario.sfc</path><name>Edicion local</name></game></gameList>"
        catalogo.write_bytes(editado)

        with self.assertRaises(ValueError):
            preparar_migracion(comparacion, {"snes": None})
        self.assertEqual(catalogo.read_bytes(), editado)
        self.assertFalse((self.destino / "roms/snes/Mario.sfc").exists())

    def test_rom_destino_cambiada_despues_de_preparar_se_conserva_y_se_informa(self):
        ruta = "roms/snes/Mario.sfc"
        self.escribir(self.origen, ruta, b"rom de origen")
        existente = self.escribir(self.destino, ruta, b"rom de destino")
        self.escribir(self.origen, "roms/snes/Nuevo.sfc", b"rom faltante")
        plan = preparar_migracion(self.comparar(), {"snes": None}, [("snes", "mario.sfc")])
        actual = b"rom modificada por el usuario luego de preparar el plan"
        existente.write_bytes(actual)

        resultado = aplicar_migracion(plan)
        self.assertEqual(existente.read_bytes(), actual)
        self.assertEqual([f.archivo for f in resultado.fallos], [existente])
        self.assertEqual((self.destino / "roms/snes/Nuevo.sfc").read_bytes(), b"rom faltante")
        self.assertFalse(list(self.destino.rglob("*" + PARCIAL)))

    def test_un_archivo_con_error_no_pierde_el_resto_y_queda_en_la_bitacora(self):
        for nombre in ("A.sfc", "B.sfc", "C.sfc"):
            self.escribir(self.origen, f"roms/snes/{nombre}", nombre.encode() * 10)
        plan = preparar_migracion(self.comparar(), {"snes": None})
        original = gestor_migracion.copiar_archivo

        def copiar(origen, destino, avanzar):
            if origen.name == "B.sfc":
                destino.write_bytes(b"mitad")
                raise OSError(23, "Error de datos (comprobación de redundancia cíclica)")
            return original(origen, destino, avanzar)

        with mock.patch.object(gestor_migracion, "copiar_archivo", copiar):
            resultado = aplicar_migracion(plan)
        snes = self.destino / "roms/snes"
        self.assertTrue((snes / "A.sfc").is_file())
        self.assertTrue((snes / "C.sfc").is_file())
        self.assertFalse((snes / "B.sfc").exists())
        self.assertFalse(list(self.destino.rglob("*" + PARCIAL)))
        self.assertEqual((resultado.archivos, len(resultado.fallos), resultado.pendientes), (2, 1, 0))
        texto = resultado.bitacora.read_text(encoding="utf-8")
        self.assertIn("ERROR", texto)
        self.assertIn("roms/snes/B.sfc", texto)

        plan = preparar_migracion(self.comparar(), {"snes": None})
        self.assertEqual([a.destino.name for a in plan.archivos], ["B.sfc"])

    def test_detener_conserva_lo_copiado_y_retoma_sin_releer_ni_sobrescribir(self):
        for numero in range(4):
            self.escribir(self.origen, f"roms/snes/Juego {numero}.sfc", bytes([numero]) * 50)
        self.escribir(self.origen, "roms/snes/gamelist.xml", """<gameList><game>
            <path>./Juego 0.sfc</path><name>Juego cero</name></game></gameList>""")
        plan = preparar_migracion(self.comparar(), {"snes": None})
        snes = self.destino / "roms/snes"
        resultado = aplicar_migracion(plan, detener=lambda: len(list(snes.glob("*.sfc"))) >= 2)
        self.assertEqual(resultado.detenida, "usuario")
        self.assertEqual((resultado.archivos, resultado.pendientes, resultado.catalogos), (2, 2, 0))
        self.assertFalse(list(self.destino.rglob("*" + PARCIAL)))
        hechos = {ruta.name: ruta.stat().st_mtime_ns for ruta in (self.destino / "roms/snes").glob("*.sfc")}
        self.assertEqual(len(hechos), 2)

        def no_releer(primero, segundo):
            raise AssertionError(f"Se releyó un archivo ya copiado: {segundo}")

        with mock.patch.object(gestor_migracion, "mismo_archivo", no_releer):
            plan = preparar_migracion(self.comparar(), {"snes": None})
        todos = {f"Juego {numero}.sfc" for numero in range(4)}
        self.assertEqual({a.destino.name for a in plan.archivos}, todos - set(hechos))
        resultado = aplicar_migracion(plan)
        self.assertEqual((resultado.archivos, resultado.detenida, resultado.catalogos), (2, None, 1))
        for nombre, marca in hechos.items():
            self.assertEqual((self.destino / "roms/snes" / nombre).stat().st_mtime_ns, marca)
        self.assertIn("Juego cero", (self.destino / "roms/snes/gamelist.xml").read_text(encoding="utf-8"))

    def test_diario_no_oculta_un_archivo_cambiado_despues_de_copiar(self):
        self.escribir(self.origen, "roms/snes/Mario.sfc", b"version uno")
        aplicar_migracion(preparar_migracion(self.comparar(), {"snes": None}))
        copia = self.destino / "roms/snes/Mario.sfc"
        copia.write_bytes(b"version dos")
        juego, = self.sistema(self.comparar()).juegos
        self.assertEqual(juego.estado, "conflicto")

    def test_copia_fichas_medios_y_bios_sin_recopiar_roms_iguales(self):
        ruta = "roms/snes/Mario.sfc"
        self.escribir(self.origen, ruta, b"rom igual")
        existente = self.escribir(self.destino, ruta, b"rom igual")
        estado_rom = existente.stat()
        self.escribir(self.destino, "roms/snes/Local.sfc", b"solo en destino")
        self.escribir(self.origen, "roms/snes/images/Mario.png", b"caratula simulada")
        self.escribir(self.origen, "roms/snes/gamelist.xml", """<gameList><game>
            <path>./Mario.sfc</path><name>Super Mario</name><image>./images/Mario.png</image>
        </game></gameList>""")
        catalogo = self.escribir(self.destino, "roms/snes/gamelist.xml", """<gameList><game>
            <path>./Local.sfc</path><name>Juego local</name>
        </game></gameList>""")
        self.escribir(self.origen, "bios/nueva.bin", b"bios faltante")
        self.escribir(self.origen, "bios/existente.bin", b"bios del origen")
        bios = self.escribir(self.destino, "bios/existente.bin", b"bios del destino")

        comparacion = self.comparar()
        estados = {juego.clave: juego.estado for juego in self.sistema(comparacion).juegos}
        self.assertEqual(estados, {"mario.sfc": "recursos", "local.sfc": "solo_destino"})
        aplicar_migracion(preparar_migracion(comparacion, {"snes": {"mario.sfc"}}))

        self.assertEqual(existente.read_bytes(), b"rom igual")
        self.assertEqual(existente.stat().st_mtime_ns, estado_rom.st_mtime_ns)
        self.assertEqual(existente.stat().st_ino, estado_rom.st_ino)
        self.assertEqual((self.destino / "roms/snes/Local.sfc").read_bytes(), b"solo en destino")
        self.assertEqual((self.destino / "roms/snes/images/Mario.png").read_bytes(), b"caratula simulada")
        self.assertEqual((self.destino / "bios/nueva.bin").read_bytes(), b"bios faltante")
        self.assertEqual(bios.read_bytes(), b"bios del destino")
        juegos = {juego.findtext("name"): juego for juego in ET.parse(catalogo).findall("game")}
        self.assertEqual(set(juegos), {"Super Mario", "Juego local"})
        self.assertEqual(juegos["Super Mario"].findtext("image"), "./images/Mario.png")
