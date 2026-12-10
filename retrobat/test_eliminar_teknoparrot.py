import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import gestor_teknoparrot_biblioteca as bib


class EliminarJuegoTest(unittest.TestCase):
    def test_elimina_solo_la_carpeta_seleccionada_y_su_entrada(self):
        with tempfile.TemporaryDirectory() as temporal:
            raiz = Path(temporal).resolve()
            carpeta = raiz / "roms" / "teknoparrot"
            juego = carpeta / "Uno.teknoparrot"
            juego.mkdir(parents=True)
            (juego / "game.exe").write_bytes(b"juego")
            otro = carpeta / "Dos.teknoparrot"
            otro.mkdir()
            catalogo = carpeta / "gamelist.xml"
            catalogo.write_text(
                "<gameList><folder><path>./Uno.teknoparrot</path></folder>"
                "<game><path>./Dos.teknoparrot</path></game></gameList>",
                encoding="utf-8",
            )
            with patch.object(bib.tp, "sistema_teknoparrot", return_value=SimpleNamespace(carpeta=carpeta)), patch(
                "gestor_categorias.retrobat_abierto", return_value=False
            ):
                with self.assertRaises(ValueError):
                    bib.preparar_eliminacion(raiz, raiz)
                marca, tamano = bib.preparar_eliminacion(raiz, juego)
                self.assertEqual(tamano, 5)
                bib.eliminar_instalado(raiz, juego, marca)
            self.assertFalse(juego.exists())
            self.assertTrue(otro.is_dir())
            self.assertNotIn("Uno.teknoparrot", catalogo.read_text(encoding="utf-8"))
            self.assertIn("Dos.teknoparrot", catalogo.read_text(encoding="utf-8"))
