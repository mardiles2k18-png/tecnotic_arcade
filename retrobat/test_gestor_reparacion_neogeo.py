import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import gestor_reparacion_neogeo as reparacion


class ReparacionNeoGeo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name)
        self.bios = self.raiz / "bios"
        self.bios.mkdir()
        self.mame = self.raiz / "roms/mame"
        self.mame.mkdir(parents=True)
        self.juego = self.mame / "sonicwi3.7z"
        self.juego.touch()
        self.datos = {"chip.a": b"A", "chip.b": b"ABC"}
        firmas = {n: (len(b), zlib.crc32(b), hashlib.sha1(b).hexdigest()) for n, b in self.datos.items()}
        reemplazo = patch.object(reparacion, "CHIPS", firmas)
        reemplazo.start()
        self.addCleanup(reemplazo.stop)

    def test_repara_desde_dos_juegos_y_es_idempotente(self):
        for nombre, datos in self.datos.items():
            with ZipFile(self.mame / (nombre + ".zip"), "w") as z:
                z.writestr("otro-nombre.bin", datos)
        reparacion.reparar(self.raiz, self.juego)
        destino = self.bios / "neogeo.zip"
        with ZipFile(destino) as z:
            self.assertEqual({n: z.read(n) for n in z.namelist()}, self.datos)
        antes = destino.read_bytes()
        self.assertIn("ya está", reparacion.reparar(self.raiz, self.juego))
        self.assertEqual(antes, destino.read_bytes())

    def test_incompleto_y_existente(self):
        with ZipFile(self.mame / "fuente.zip", "w") as z:
            z.writestr("chip.a", b"Z")
        with self.assertRaisesRegex(ValueError, "Falta firmware"):
            reparacion.reparar(self.raiz, self.juego)
        self.assertEqual(list(self.bios.iterdir()), [])
        destino = self.bios / "neogeo.zip"
        destino.write_bytes(b"datos del usuario")
        with self.assertRaisesRegex(ValueError, "Ya existe"):
            reparacion.reparar(self.raiz, self.juego)
        self.assertEqual(destino.read_bytes(), b"datos del usuario")

    def test_juego_fuera_de_la_biblioteca(self):
        otro = self.raiz / self.juego.name
        otro.touch()
        with self.assertRaisesRegex(ValueError, "Aero Fighters"):
            reparacion.reparar(self.raiz, otro)
