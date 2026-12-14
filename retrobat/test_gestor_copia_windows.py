"""Juegos de Windows: la carpeta completa del juego se copia dentro de RetroBat."""

from pathlib import Path
import sys
import tempfile
import unittest

from gestor_core import (copiar_y_reemplazar_acceso, destinos_accesos_windows, fuera_de_retrobat,
                         juego_por_copiar, shortcut)


@unittest.skipUnless(sys.platform == "win32", "Los accesos .lnk solo existen en Windows")
class CopiaWindowsTest(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name)
        self.raiz = base / "RetroBat"
        self.roms = self.raiz / "roms" / "windows"
        self.roms.mkdir(parents=True)
        (self.raiz / "retrobat.exe").write_bytes(b"")
        self.origen = base / "D" / "roms" / "windows" / "Lucha"
        juego = self.origen / "Mortal Kombat XL"
        (juego / "Binaries" / "Retail").mkdir(parents=True)
        (juego / "Asset").mkdir()
        self.exe = juego / "Binaries" / "Retail" / "MK10.exe"
        self.exe.write_bytes(b"MZ juego")
        (juego / "Asset" / "datos.pak").write_bytes(b"datos" * 1000)
        self.acceso = self.roms / "Mortal Kombat XL.lnk"
        shortcut(self.exe, self.acceso)

    def test_detecta_juego_con_acceso_pero_sin_copiar(self):
        self.assertTrue(fuera_de_retrobat(self.origen, self.raiz))
        self.assertFalse(fuera_de_retrobat(self.roms, self.raiz))
        accesos = destinos_accesos_windows(self.roms)
        self.assertEqual(juego_por_copiar([self.exe], self.acceso, accesos, self.raiz), (self.exe, self.acceso))

    def test_un_juego_ya_dentro_de_retrobat_no_se_vuelve_a_copiar(self):
        dentro = self.raiz / "library" / "windows" / "Juego" / "juego.exe"
        dentro.parent.mkdir(parents=True)
        dentro.write_bytes(b"MZ")
        acceso = self.roms / "Juego.lnk"
        shortcut(dentro, acceso)
        accesos = destinos_accesos_windows(self.roms)
        self.assertIsNone(juego_por_copiar([dentro], acceso, accesos, self.raiz))

    def test_copia_la_carpeta_completa_y_el_acceso_apunta_a_la_copia(self):
        biblioteca = self.raiz / "library" / "windows"
        copia = copiar_y_reemplazar_acceso(self.origen, self.exe, biblioteca, self.acceso)
        carpeta = biblioteca / "Mortal Kombat XL"
        self.assertEqual(copia, carpeta / "Binaries" / "Retail" / "MK10.exe")
        self.assertEqual((carpeta / "Asset" / "datos.pak").read_bytes(), b"datos" * 1000)
        self.assertEqual(destinos_accesos_windows(self.roms), {self.acceso: copia.resolve()})
        self.assertEqual(sorted(p.name for p in self.roms.iterdir()), ["Mortal Kombat XL.lnk"])


if __name__ == "__main__":
    unittest.main()
