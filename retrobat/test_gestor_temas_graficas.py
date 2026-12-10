"""Pruebas de las gráficas de categorías dentro de los temas de RetroBat."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

import gestor_temas_graficas as graf


class GraficasTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.base = Path(temporal.name).resolve()
        self.raiz = self.base / "RetroBat"
        self.config = self.raiz / "emulationstation" / ".emulationstation"
        (self.config / "themes").mkdir(parents=True)
        (self.raiz / "retrobat.exe").touch()

    def archivo(self, relativa, contenido=b"x"):
        ruta = self.config / "themes" / relativa
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)
        return ruta

    def imagen(self, ruta, tamano=(40, 20)):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", tamano, (200, 10, 10)).save(ruta)
        return ruta

    def carbon(self):
        self.archivo("es-theme-carbon/theme.xml", b"<theme />")
        self.archivo("es-theme-carbon/art/logos/collections/auto-fight.svg", b"<svg>fight</svg>")
        self.imagen(self.config / "themes/es-theme-carbon/art/background/auto-fight.jpg")
        self.imagen(self.config / "themes/es-theme-carbon/art/background/collections/Beatem Up.png")
        return self.config / "themes" / "es-theme-carbon"

    def reload(self):
        tema = self.config / "themes" / "Tecnotics Reload"
        self.archivo("Tecnotics Reload/theme.xml", b"<theme />")
        self.archivo("Tecnotics Reload/art/logos/King of Fighters.svg", b"<svg>kof</svg>")
        self.imagen(tema / "art/background classic/default.png")
        (tema / "art/background videogames").mkdir(parents=True)
        self.imagen(tema / "art/background fanart/auto-fight.jpg")
        return tema

    def activar(self, nombre):
        (self.config / "es_settings.cfg").write_text(
            f'<config><string name="ThemeSet" value="{nombre}" /></config>', encoding="utf-8")

    def test_reconoce_carbon_y_reload(self):
        self.assertEqual(graf.disposicion(self.carbon()).tipo, "carbon")
        forma = graf.disposicion(self.reload())
        self.assertEqual(forma.tipo, "reload")
        fondo = next(r for r in forma.ranuras if r.nombre == "fondo")
        self.assertEqual(fondo.destinos, ("art/background classic", "art/background videogames",
                                          "art/background fanart"))
        self.assertIsNone(graf.disposicion(self.base))

    def test_carbon_copia_las_del_tema_con_el_nombre_de_la_categoria(self):
        tema = self.carbon()
        self.activar("es-theme-carbon")
        self.assertEqual(graf.estado_categorias(self.raiz, ["Fighting"]), {"Fighting": "Faltan"})
        _, origen, imagenes = graf.preparar(self.raiz, "Fighting", trabajo=self.base / "t")
        self.assertEqual(origen, ["tema"])
        graf.agregar(self.raiz, "es-theme-carbon", "Fighting", imagenes)
        self.assertEqual((tema / "art/logos/collections/Fighting.svg").read_bytes(), b"<svg>fight</svg>")
        self.assertTrue((tema / "art/background/Fighting.jpg").is_file())
        self.assertEqual(graf.estado_categorias(self.raiz, ["Fighting"]), {"Fighting": "Sí"})

    def test_apostrofo_y_conversion_a_jpg_en_carbon(self):
        tema = self.carbon()
        self.activar("es-theme-carbon")
        resultado = graf.completar(self.raiz, ["Beat'em Up"])
        fondo = tema / "art/background/Beat'em Up.jpg"
        self.assertIn(fondo, resultado["Beat'em Up"])
        with Image.open(fondo) as imagen:
            self.assertEqual(imagen.format, "JPEG")
        # El tema no trae logo de beat'em up: se genera uno con la marca.
        self.assertTrue((tema / "art/logos/collections/Beat'em Up.png").is_file())

    def test_reload_copia_el_fondo_en_las_tres_variantes(self):
        tema = self.reload()
        self.activar("Tecnotics Reload")
        graf.completar(self.raiz, ["The King of Fighters", "Fighting"])
        self.assertEqual((tema / "art/logos/The King of Fighters.svg").read_bytes(), b"<svg>kof</svg>")
        for carpeta in ("background classic", "background videogames", "background fanart"):
            self.assertTrue((tema / "art" / carpeta / "Fighting.jpg").is_file(), carpeta)
            self.assertTrue((tema / "art" / carpeta / "The King of Fighters.jpg").is_file(), carpeta)

    def test_no_pisa_lo_existente_y_al_reemplazar_deja_respaldo(self):
        tema = self.reload()
        self.activar("Tecnotics Reload")
        propio = self.archivo("Tecnotics Reload/art/logos/Metal Slug.png", b"propio")
        graf.completar(self.raiz, ["Metal Slug"])
        self.assertEqual(propio.read_bytes(), b"propio")
        nuevo = self.imagen(self.base / "mio.png")
        graf.agregar(self.raiz, "Tecnotics Reload", "Metal Slug", {"logo": nuevo}, reemplazar=True)
        self.assertNotEqual(propio.read_bytes(), b"propio")
        respaldos = list((self.raiz / "user" / "tecnotics-gestor" / "respaldos-temas").rglob("Metal Slug.png"))
        self.assertEqual([r.read_bytes() for r in respaldos], [b"propio"])
        self.assertTrue((tema / "art/background classic/Metal Slug.jpg").is_file())

    def test_paquete_tecnotics_gana_al_generado(self):
        self.reload()
        self.activar("Tecnotics Reload")
        paquete = self.base / "paquete"
        (paquete / "Mortal Kombat").mkdir(parents=True)
        (paquete / "Mortal Kombat" / "logo.svg").write_bytes(b"<svg>mk</svg>")
        _, origen, imagenes = graf.preparar(self.raiz, "Mortal Kombat", paquete, self.base / "t")
        self.assertEqual(imagenes["logo"].read_bytes(), b"<svg>mk</svg>")
        self.assertEqual(origen, ["generado", "paquete"])

    def test_paquete_tecnotics_gana_al_del_tema(self):
        tema = self.carbon()
        self.activar("es-theme-carbon")
        paquete = self.base / "paquete"
        self.imagen(paquete / "Fighting" / "fondo.jpg", (1920, 1080))
        self.imagen(paquete / "Fighting" / "logo.png", (1000, 300))
        _, origen, imagenes = graf.preparar(self.raiz, "Fighting", paquete, self.base / "t")
        self.assertEqual(origen, ["paquete"])
        graf.agregar(self.raiz, "es-theme-carbon", "Fighting", imagenes)
        with Image.open(tema / "art/background/Fighting.jpg") as fondo:
            self.assertEqual(fondo.size, (1920, 1080))
        self.assertTrue((tema / "art/logos/collections/Fighting.png").is_file())

    def test_el_paquete_incluido_trae_las_nueve_categorias(self):
        paquete = Path(__file__).resolve().parents[1] / "logo" / "graficas-categorias"
        for nombre in ("Fighting", "Beat'em Up", "Shoot'em Up", "Vertical Arcade", "Run and Gun", "Street Fighter",
                       "Mortal Kombat", "The King of Fighters", "Metal Slug"):
            imagenes = graf.desde_paquete(paquete, nombre)
            self.assertEqual(sorted(imagenes), ["fondo", "logo"], nombre)
            with Image.open(imagenes["logo"]) as logo, Image.open(imagenes["fondo"]) as fondo:
                self.assertEqual((logo.size, logo.mode, fondo.size), ((1000, 300), "RGBA", (1920, 1080)), nombre)

    def test_generado_tiene_los_tamanos_del_tema(self):
        imagenes = graf.generar("Street Fighter", self.base / "g")
        with Image.open(imagenes["logo"]) as logo, Image.open(imagenes["fondo"]) as fondo:
            self.assertEqual((logo.size, logo.mode), ((1000, 300), "RGBA"))
            self.assertEqual(fondo.size, (1920, 1080))

    def test_sin_tema_reconocible(self):
        self.archivo("Raro/theme.xml", b"<theme />")
        self.activar("Raro")
        self.assertEqual(graf.estado_categorias(self.raiz, ["Fighting"]), {"Fighting": "Tema no compatible"})
        with self.assertRaises(ValueError):
            graf.agregar(self.raiz, "Raro", "Fighting", {})
        with self.assertRaises(ValueError):
            graf.agregar(self.raiz, "Raro", "../x", {})


if __name__ == "__main__":
    unittest.main()
