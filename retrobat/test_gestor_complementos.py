"""Pruebas de la instalación del complemento FFmpeg (descarga o copia incluida)."""

import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.error import URLError

import gestor_complementos as complementos

SIETE = shutil.which("7z") or (r"C:\Program Files\7-Zip\7z.exe" if Path(r"C:\Program Files\7-Zip\7z.exe").is_file() else None)


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def comprobar_falso(ejecutable):
    if Path(ejecutable).read_bytes() != b"ffmpeg falso":
        raise ValueError("FFmpeg no responde.")


@unittest.skipUnless(SIETE, "requiere 7-Zip")
class ComplementosTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.base = Path(temporal.name).resolve()
        self.carpeta = self.base / "complementos"
        origen = self.base / "origen" / "ffmpeg-9.1-essentials_build"
        (origen / "bin").mkdir(parents=True)
        (origen / "bin" / "ffmpeg.exe").write_bytes(b"ffmpeg falso")
        (origen / "bin" / "ffplay.exe").write_bytes(b"no se extrae")
        (origen / "LICENSE").write_text("GPL")
        self.paquete = self.base / "ffmpeg.7z"
        subprocess.run([SIETE, "a", "-bd", str(self.paquete), str(origen)], check=True, capture_output=True)
        self.datos = self.paquete.read_bytes()
        self.sha = hashlib.sha256(self.datos).hexdigest()
        self.pedidas = []

    def api(self, digest=None, nombre="ffmpeg-9.1-essentials_build.7z"):
        return json.dumps({"tag_name": "9.1", "assets": [
            {"name": "ffmpeg-9.1-full_build.7z", "size": 10, "digest": "sha256:" + "0" * 64,
             "browser_download_url": "https://github.com/GyanD/codexffmpeg/releases/download/9.1/full.7z"},
            {"name": nombre, "size": len(self.datos), "digest": "sha256:" + (digest or self.sha),
             "browser_download_url": f"https://github.com/GyanD/codexffmpeg/releases/download/9.1/{nombre}"},
        ]}).encode()

    def abrir(self, respuestas):
        def abrir(url, timeout):
            self.pedidas.append(url)
            respuesta = respuestas.pop(0)
            if isinstance(respuesta, Exception):
                raise respuesta
            return Respuesta(respuesta)
        return abrir

    def instalar(self, abrir, incluido=None):
        return complementos.instalar_ffmpeg(self.carpeta, abrir=abrir, incluido=incluido,
                                            sha_incluido=self.sha, comprobar=comprobar_falso)

    def test_con_internet_descarga_la_version_oficial(self):
        origen = self.instalar(self.abrir([self.api(), self.datos]), incluido=self.paquete)
        self.assertEqual(origen, "internet")
        self.assertEqual(complementos.ruta_ffmpeg(self.carpeta).read_bytes(), b"ffmpeg falso")
        self.assertFalse((self.carpeta / "ffmpeg" / "ffplay.exe").exists())
        self.assertTrue((self.carpeta / "ffmpeg" / "LICENSE").is_file())
        self.assertIn("essentials_build.7z", self.pedidas[1])

    def test_sin_internet_instala_la_copia_incluida(self):
        origen = self.instalar(self.abrir([URLError("sin red")]), incluido=self.paquete)
        self.assertEqual(origen, "incluido")
        self.assertIsNotNone(complementos.ruta_ffmpeg(self.carpeta))

    def test_descarga_alterada_usa_la_copia_incluida(self):
        datos = bytearray(self.datos)
        datos[-1] ^= 1
        origen = self.instalar(self.abrir([self.api(), bytes(datos)]), incluido=self.paquete)
        self.assertEqual(origen, "incluido")

    def test_no_descarga_desde_otro_sitio(self):
        api = json.loads(self.api())
        api["assets"][1]["browser_download_url"] = "https://ejemplo.com/ffmpeg.7z"
        origen = self.instalar(self.abrir([json.dumps(api).encode()]), incluido=self.paquete)
        self.assertEqual(origen, "incluido")
        self.assertEqual(len(self.pedidas), 1)

    def test_copia_incluida_alterada_no_se_instala(self):
        self.paquete.write_bytes(self.datos[:-1] + bytes([self.datos[-1] ^ 1]))
        with self.assertRaises(ValueError):
            self.instalar(self.abrir([URLError("sin red")]), incluido=self.paquete)
        self.assertIsNone(complementos.ruta_ffmpeg(self.carpeta))

    def test_sin_internet_ni_copia_incluida_avisa(self):
        with self.assertRaises(ValueError):
            self.instalar(self.abrir([URLError("sin red")]), incluido=None)

    def test_si_ya_esta_instalado_no_hace_nada(self):
        self.instalar(self.abrir([URLError("sin red")]), incluido=self.paquete)
        self.assertEqual(self.instalar(self.abrir([]), incluido=self.paquete), "instalado")

    def test_reemplaza_una_instalacion_rota(self):
        (self.carpeta / "ffmpeg").mkdir(parents=True)
        (self.carpeta / "ffmpeg" / "ffmpeg.exe").write_bytes(b"roto")
        self.assertEqual(self.instalar(self.abrir([URLError("sin red")]), incluido=self.paquete), "incluido")
        self.assertEqual(complementos.ruta_ffmpeg(self.carpeta).read_bytes(), b"ffmpeg falso")


if __name__ == "__main__":
    unittest.main()
