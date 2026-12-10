"""Pruebas de las categorías por estilo de juego, sin versiones repetidas y con prioridad arcade."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import gestor_categorias as cat

SISTEMAS = """<systemList>
  <system><name>mame</name><fullname>MAME</fullname><path>~/../roms/mame</path><extension>.zip .7z</extension></system>
  <system><name>fbneo</name><fullname>FinalBurn Neo</fullname><path>~/../roms/fbneo</path><extension>.zip</extension></system>
  <system><name>snes</name><fullname>Super Nintendo</fullname><path>~/../roms/snes</path><extension>.sfc .zip</extension></system>
  <system><name>megadrive</name><fullname>Mega Drive</fullname><path>~/../roms/megadrive</path><extension>.md .zip</extension></system>
</systemList>"""

GENEROS = """<?xml version="1.0"?>
<genres>
  <genre><id>14</id><nom_fr>Combat</nom_fr><nom_en>Fight</nom_en><nom_es>Lucha</nom_es></genre>
  <genre><id>2914</id><nom_en>2D</nom_en><nom_es>2D</nom_es><parent>14</parent></genre>
  <genre><id>2885</id><nom_en>Versus</nom_en><nom_es>Versus</nom_es><parent>14</parent></genre>
  <genre><id>79</id><nom_en>Shoot'em Up</nom_en><nom_es>Shoot'em Up</nom_es></genre>
  <genre><id>2851</id><nom_en>Vertical</nom_en><nom_es>Vertical</nom_es><parent>79</parent></genre>
  <genre><id>2646</id><nom_en>Shooter</nom_en><nom_es>Shooter</nom_es></genre>
  <genre><id>3026</id><nom_en>Run and Gun</nom_en><nom_es>Run and Gun</nom_es><parent>2646</parent></genre>
  <genre><id>28</id><nom_en>Race, Driving</nom_en><nom_es>Carreras, Conducción</nom_es></genre>
  <genre><id>7</id><nom_en>Platform</nom_en><nom_es>Plataforma</nom_es></genre>
  <genre><id>32</id><nom_en>Lightgun Shooter</nom_en><nom_es>Lightgun Shooter</nom_es></genre>
</genres>"""

ARCADE = """<roms>
  <rom id="sf2" name="Street Fighter II: The World Warrior (World 910522)" />
  <rom id="sf2ua" name="Street Fighter II: The World Warrior (USA 910206)" cloneof="sf2" />
  <rom id="sf2j" name="Street Fighter II: The World Warrior (Japan 911210)" cloneof="sf2" />
  <rom id="sf2ce" name="Street Fighter II': Champion Edition (World 920513)" />
  <rom id="1942" vert="true" name="1942 (set 1)" />
  <rom id="1942a" vert="true" name="1942 (Revision A)" cloneof="1942" />
  <rom id="mslug" name="Metal Slug - Super Vehicle-001" />
  <rom id="neogeo" bios="true" name="Neo-Geo" />
</roms>"""


def gamelist(*juegos):
    raiz = ET.Element("gameList")
    for ruta, nombre, genero, *resto in juegos:
        juego = ET.SubElement(raiz, "game")
        ET.SubElement(juego, "path").text = ruta
        ET.SubElement(juego, "name").text = nombre
        if genero:
            ET.SubElement(juego, "genre").text = genero
        if resto and resto[0]:
            ET.SubElement(juego, "hidden").text = "true"
    return ET.tostring(raiz, encoding="unicode")


class CategoriasTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name).resolve() / "RetroBat"
        self.escribir("retrobat.exe", "")
        self.escribir("emulationstation/.emulationstation/es_systems.cfg", SISTEMAS)
        self.escribir("emulationstation/resources/genres.xml", GENEROS)
        self.escribir("emulationstation/resources/arcaderoms.xml", ARCADE)
        for rom in ("mame/sf2.zip", "mame/sf2ua.zip", "mame/sf2j.zip", "mame/sf2ce.zip", "mame/1942.zip",
                    "mame/1942a.zip", "fbneo/mslug.zip", "snes/sf2.sfc", "snes/smw.sfc",
                    "megadrive/sf2bootleg.md", "snes/oculto.sfc", "snes/sinficha.sfc"):
            self.escribir(f"roms/{rom}", "x")
        self.escribir("roms/mame/gamelist.xml", gamelist(
            ("./sf2.zip", "Street Fighter II: The World Warrior (World 910522)", "Fight / 2D"),
            ("./sf2ua.zip", "Street Fighter II: The World Warrior (USA 910206)", "Fight / 2D"),
            ("./sf2j.zip", "Street Fighter II: The World Warrior (Japan 911210)", "Lucha"),
            ("./sf2ce.zip", "Street Fighter II': Champion Edition (World 920513)", "Fight, Versus"),
            ("./1942.zip", "1942 (set 1)", "Shoot'em Up / Vertical"),
            ("./1942a.zip", "1942 (Revision A)", "Shoot'em Up / Vertical"),
        ))
        self.escribir("roms/fbneo/gamelist.xml", gamelist(
            ("./mslug.zip", "Metal Slug - Super Vehicle-001", "Shooter / Run and Gun")))
        self.escribir("roms/snes/gamelist.xml", gamelist(
            ("./sf2.sfc", "Street Fighter II - The World Warrior (USA)", "Fight"),
            ("./smw.sfc", "Super Mario World (USA)", "Platform"),
            ("./oculto.sfc", "Juego oculto", "Fight", True),
            ("./sinficha.sfc", "Sin ficha", ""),
        ))
        self.escribir("roms/megadrive/gamelist.xml", gamelist(
            ("./sf2bootleg.md", "Street Fighter II - The World Warrior (Bootleg)", "Fight")))
        # Las pruebas no descargan catver.ini ni listas de libretro.
        sin_descargas = patch("gestor_estilos.lista_al_dia", return_value=None)
        sin_descargas.start()
        self.addCleanup(sin_descargas.stop)
        self.parche = patch("gestor_categorias.retrobat_abierto", return_value=False)
        self.parche.start()
        self.addCleanup(self.parche.stop)

    def escribir(self, relativa, texto):
        ruta = self.raiz / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")

    def analisis(self, elecciones=None):
        return cat.analizar(self.raiz, elecciones or {}, lambda *_: None)

    def categoria(self, analisis, clave):
        return next(c for c in analisis.categorias if c.clave == clave)

    def elegidos(self, analisis, clave):
        return sorted(f"{g.elegido.sistema}/{g.elegido.ruta.name}" for g in self.categoria(analisis, clave).grupos)

    def test_categorias_salen_de_los_generos_de_retrobat_y_especiales(self):
        claves = {c.clave: c.nombre for c in self.analisis().categorias}
        self.assertEqual(claves["g14"], "Fighting")
        self.assertEqual(claves["vertical"], "Vertical Arcade")
        self.assertEqual(claves["runandgun"], "Run and Gun")
        self.assertNotIn("g32", claves)  # pistola: tiene su propia colección en RetroBat

    def test_pelea_queda_sin_repetidos_y_con_la_version_arcade(self):
        analisis = self.analisis()
        self.assertEqual(self.elegidos(analisis, "g14"), ["mame/sf2.zip", "mame/sf2ce.zip"])
        grupo = next(g for g in self.categoria(analisis, "g14").grupos if g.elegido.ruta.name == "sf2.zip")
        # World arcade gana a USA y Japón arcade, a SNES y al bootleg de Mega Drive.
        self.assertEqual([f"{v.sistema}/{v.ruta.name}" for v in grupo.versiones],
                         ["mame/sf2.zip", "mame/sf2ua.zip", "mame/sf2j.zip", "snes/sf2.sfc",
                          "megadrive/sf2bootleg.md"])

    def test_los_ocultos_y_los_que_no_existen_no_entran(self):
        rutas = [v.ruta.name for g in self.categoria(self.analisis(), "g14").grupos for v in g.versiones]
        self.assertNotIn("oculto.sfc", rutas)

    def test_vertical_usa_la_lista_de_mame_y_agrupa_clones(self):
        self.assertEqual(self.elegidos(self.analisis(), "vertical"), ["mame/1942.zip"])

    def test_run_and_gun_y_subgeneros(self):
        analisis = self.analisis()
        self.assertEqual(self.elegidos(analisis, "runandgun"), ["fbneo/mslug.zip"])
        self.assertEqual(self.elegidos(analisis, "g2646"), ["fbneo/mslug.zip"])
        self.assertEqual(self.elegidos(analisis, "g79"), ["mame/1942.zip"])

    def test_sagas_por_nombre_en_todos_los_sistemas(self):
        analisis = self.analisis()
        self.assertEqual(self.categoria(analisis, "saga_sf").nombre, "Street Fighter")
        self.assertEqual(self.categoria(analisis, "saga_kof").nombre, "The King of Fighters")
        # Una sola versión por juego, la de arcade.
        self.assertEqual(self.elegidos(analisis, "saga_sf"), ["mame/sf2.zip", "mame/sf2ce.zip"])
        self.assertEqual(self.elegidos(analisis, "saga_ms"), ["fbneo/mslug.zip"])
        self.assertEqual(self.elegidos(analisis, "saga_mk"), [])

    def test_nombres_de_cada_saga(self):
        dentro = {
            "saga_sf": ["Street Fighter Alpha 3 (USA)", "Super Street Fighter II Turbo", "Street Fighter Zero 3",
                        "X-Men vs. Street Fighter"],
            "saga_mk": ["Ultimate Mortal Kombat 3 (rev 1.2)", "Mortal Kombat II", "MORTAL KOMBAT"],
            "saga_kof": ["The King of Fighters '98 - The Slugfest", "KOF 2002 Magic Plus", "King of Fighters, The"],
            "saga_ms": ["Metal Slug X - Super Vehicle-001", "Metal Slug 3", "Metal-Slug 2"],
        }
        fuera = {
            "saga_sf": ["Marvel vs. Capcom", "Fighter's History", "Streetfighter Kid"],
            "saga_mk": ["Mortal Combat Fan", "Killer Instinct"],
            "saga_kof": ["Kings of the Ring", "Art of Fighting"],
            "saga_ms": ["Metal Black", "Slug Wars"],
        }
        for clave, nombres in dentro.items():
            for nombre in nombres:
                self.assertTrue(cat.es_de_saga(clave, nombre), (clave, nombre))
        for clave, nombres in fuera.items():
            for nombre in nombres:
                self.assertFalse(cat.es_de_saga(clave, nombre), (clave, nombre))

    def test_cuenta_los_juegos_sin_estilo(self):
        self.assertEqual(self.analisis().sin_genero, 1)

    def test_conserva_la_version_que_arranco_al_guardar_y_volver_a_revisar(self):
        from gestor_duplicados import marca_archivo
        mundo = self.raiz / "roms/mame/sf2.zip"
        japon = self.raiz / "roms/mame/sf2j.zip"
        cache = {ruta: (marca_archivo(ruta), {"estado": estado}) for ruta, estado in
                 [(mundo, "falla"), (japon, "arranca")]}
        clave = cat.clave_grupo("Street Fighter II: The World Warrior")
        preferidas = {clave: "mame/sf2.zip"}
        analisis = cat.analizar(self.raiz, preferidas, diagnosticos=cache)
        self.assertIn("mame/sf2j.zip", self.elegidos(analisis, "g14"))
        cat.guardar(self.raiz, analisis, {"g14"}, preferidas)
        guardadas = cat.estado_guardado(self.raiz)["elecciones"]
        self.assertEqual(guardadas[clave], "mame/sf2j.zip")
        self.assertIn("mame/sf2j.zip", self.elegidos(self.analisis(guardadas), "g14"))
        self.assertTrue(mundo.exists())
        self.assertTrue(japon.exists())

    def test_la_eleccion_del_usuario_manda(self):
        analisis = self.analisis({cat.clave_grupo("Street Fighter II: The World Warrior"): "snes/sf2.sfc"})
        self.assertIn("snes/sf2.sfc", self.elegidos(analisis, "g14"))
        self.assertNotIn("mame/sf2.zip", self.elegidos(analisis, "g14"))

    def test_guardar_escribe_colecciones_y_ajustes(self):
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<?xml version="1.0"?><config><string name="CollectionSystemsAuto" value="all,_fight,vertical" />'
                      '<string name="CollectionSystemsCustom" value="Mis favoritos" />'
                      '<string name="ThemeSet" value="es-theme-carbon" /></config>')
        analisis = self.analisis()
        cat.guardar(self.raiz, analisis, {"g14", "vertical"}, {})
        coleccion = self.raiz / "emulationstation/.emulationstation/collections/custom-Fighting.cfg"
        lineas = coleccion.read_text(encoding="utf-8").splitlines()
        self.assertEqual(sorted(lineas), ["./roms/mame/sf2.zip", "./roms/mame/sf2ce.zip"])
        ajustes = ET.parse(self.raiz / "emulationstation/.emulationstation/es_settings.cfg").getroot()
        valor = {n.get("name"): n.get("value") for n in ajustes}
        self.assertEqual(valor["CollectionSystemsAuto"], "all")  # las automáticas repetidas se apagan
        self.assertEqual(valor["CollectionSystemsCustom"].split(","), ["Mis favoritos", "Fighting", "Vertical Arcade"])
        self.assertEqual(valor["ThemeSet"], "es-theme-carbon")
        self.assertEqual(valor["UseCustomCollectionsSystemEx"], "false")  # sueltas en el menú principal
        self.assertEqual(cat.estado_guardado(self.raiz)["activas"], ["g14", "vertical"])

    def test_sin_ajuste_de_automaticas_no_lo_inventa(self):
        cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        ajustes = ET.parse(self.raiz / "emulationstation/.emulationstation/es_settings.cfg").getroot()
        nombres = [n.get("name") for n in ajustes]
        self.assertNotIn("CollectionSystemsAuto", nombres)
        self.assertIn("CollectionSystemsCustom", nombres)

    def test_categorias_de_la_version_52_pasan_al_menu_principal(self):
        # Gestor 52: guardó las categorías pero no el ajuste, así que RetroBat las agrupaba.
        estado = self.raiz / "user/tecnotics-gestor/categorias.json"
        estado.parent.mkdir(parents=True)
        estado.write_text('{"activas": ["g14"], "elecciones": {}, "propias": {"g14": "Lucha"}}', encoding="utf-8")
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<config><string name="CollectionSystemsCustom" value="Lucha" />'
                      '<bool name="UseCustomCollectionsSystem" value="true" /></config>')
        self.assertFalse(cat.en_menu_principal(self.raiz))
        self.assertTrue(cat.asegurar_menu_principal(self.raiz))
        self.assertTrue(cat.en_menu_principal(self.raiz))
        ajustes = (self.raiz / "emulationstation/.emulationstation/es_settings.cfg").read_text(encoding="utf-8")
        self.assertNotIn("UseCustomCollectionsSystem\"", ajustes)
        self.assertFalse(cat.asegurar_menu_principal(self.raiz))  # ya está bien: no reescribe

    def test_el_menu_se_corrige_una_sola_vez(self):
        estado = self.raiz / "user/tecnotics-gestor/categorias.json"
        estado.parent.mkdir(parents=True)
        estado.write_text('{"activas": ["g14"], "elecciones": {}, "propias": {"g14": "Fighting"}}', encoding="utf-8")
        self.escribir("emulationstation/.emulationstation/es_settings.cfg", "<config />")
        self.assertTrue(cat.asegurar_menu_principal(self.raiz))
        # Después el usuario vuelve a agrupar en RetroBat: el Gestor lo respeta.
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<config><string name="UseCustomCollectionsSystemEx" value="true" /></config>')
        self.assertFalse(cat.asegurar_menu_principal(self.raiz))
        self.assertFalse(cat.en_menu_principal(self.raiz))

    def test_sin_categorias_activas_no_toca_el_menu(self):
        self.escribir("emulationstation/.emulationstation/es_settings.cfg", "<config />")
        self.assertFalse(cat.asegurar_menu_principal(self.raiz))

    def test_con_retrobat_abierto_no_corrige(self):
        estado = self.raiz / "user/tecnotics-gestor/categorias.json"
        estado.parent.mkdir(parents=True)
        estado.write_text('{"activas": ["g14"], "elecciones": {}, "propias": {"g14": "Fighting"}}', encoding="utf-8")
        self.escribir("emulationstation/.emulationstation/es_settings.cfg", "<config />")
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            self.assertFalse(cat.asegurar_menu_principal(self.raiz))
        self.assertFalse(cat.en_menu_principal(self.raiz))

    def test_colecciones_con_rutas_como_las_escribe_retrobat(self):
        analisis = self.analisis()
        cat.guardar(self.raiz, analisis, {"g14", "saga_ms"}, {})
        carpeta = self.raiz / "emulationstation" / ".emulationstation" / "collections"
        self.assertEqual(sorted((carpeta / "custom-Fighting.cfg").read_text(encoding="utf-8").splitlines()),
                         ["./roms/mame/sf2.zip", "./roms/mame/sf2ce.zip"])
        self.assertEqual((carpeta / "custom-Metal Slug.cfg").read_text(encoding="utf-8").splitlines(),
                         ["./roms/fbneo/mslug.zip"])
        self.assertFalse(cat.rutas_antiguas(self.raiz))

    def test_base_de_retrobat(self):
        self.assertEqual(cat._base_retrobat("~/../roms/mame"), "./roms/mame")
        self.assertEqual(cat._base_retrobat("~\\..\\roms\\naomi2\\"),"./roms/naomi2")
        self.assertEqual(cat._base_retrobat("D:/Juegos/mame"), "D:/Juegos/mame")
        self.assertIsNone(cat._base_retrobat("~/../../afuera"))

    def test_detecta_categorias_guardadas_con_rutas_completas(self):
        cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        archivo = self.raiz / "emulationstation" / ".emulationstation" / "collections" / "custom-Fighting.cfg"
        archivo.write_text(f"{(self.raiz / 'roms' / 'mame' / 'sf2.zip').as_posix()}\n", encoding="utf-8")
        self.assertTrue(cat.rutas_antiguas(self.raiz))

    def test_desactivar_retira_la_coleccion_con_respaldo(self):
        analisis = self.analisis()
        cat.guardar(self.raiz, analisis, {"g14", "vertical"}, {})
        cat.guardar(self.raiz, analisis, {"vertical"}, {})
        carpeta = self.raiz / "emulationstation/.emulationstation/collections"
        self.assertFalse((carpeta / "custom-Fighting.cfg").exists())
        self.assertTrue((carpeta / "custom-Vertical Arcade.cfg").exists())
        respaldos = list((self.raiz / "user/tecnotics-gestor/categorias-retiradas").rglob("custom-Fighting.cfg"))
        self.assertEqual(len(respaldos), 1)
        ajustes = ET.parse(self.raiz / "emulationstation/.emulationstation/es_settings.cfg").getroot()
        valor = {n.get("name"): n.get("value") for n in ajustes}
        self.assertEqual(valor["CollectionSystemsCustom"], "Vertical Arcade")

    def test_cambio_de_nombre_retira_la_coleccion_vieja(self):
        analisis = self.analisis()
        carpeta = self.raiz / "emulationstation/.emulationstation/collections"
        carpeta.mkdir(parents=True)
        (carpeta / "custom-Lucha.cfg").write_text("vieja\n", encoding="utf-8")
        estado = self.raiz / "user/tecnotics-gestor/categorias.json"
        estado.parent.mkdir(parents=True)
        estado.write_text('{"activas": ["g14"], "elecciones": {}, "propias": {"g14": "Lucha"}}', encoding="utf-8")
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<config><string name="CollectionSystemsCustom" value="Lucha" /></config>')
        cat.guardar(self.raiz, analisis, {"g14"}, {})
        self.assertFalse((carpeta / "custom-Lucha.cfg").exists())
        self.assertTrue((carpeta / "custom-Fighting.cfg").exists())
        valor = {n.get("name"): n.get("value")
                 for n in ET.parse(self.raiz / "emulationstation/.emulationstation/es_settings.cfg").getroot()}
        self.assertEqual(valor["CollectionSystemsCustom"], "Fighting")

    def test_nombre_con_coma_se_ajusta(self):
        analisis = self.analisis()
        self.assertEqual(self.categoria(analisis, "g28").archivo, "Racing")

    def test_no_pisa_una_coleccion_del_usuario_con_el_mismo_nombre(self):
        self.escribir("emulationstation/.emulationstation/collections/custom-Fighting.cfg", "mia\n")
        with self.assertRaises(ValueError):
            cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        self.assertEqual((self.raiz / "emulationstation/.emulationstation/collections/custom-Fighting.cfg")
                         .read_text(encoding="utf-8"), "mia\n")

    def test_no_guarda_con_retrobat_abierto(self):
        self.parche.stop()
        with patch("gestor_categorias.retrobat_abierto", return_value=True):
            with self.assertRaises(ValueError):
                cat.guardar(self.raiz, self.analisis(), {"g14"}, {})
        self.parche.start()

    def test_sin_lista_de_generos_avisa(self):
        (self.raiz / "emulationstation/resources/genres.xml").unlink()
        with self.assertRaises(ValueError):
            self.analisis()


if __name__ == "__main__":
    unittest.main()
