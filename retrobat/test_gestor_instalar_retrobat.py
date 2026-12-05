import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import gestor_instalar_retrobat as instalar


class InstalarRetroBatTest(unittest.TestCase):
    def setUp(self):
        self.datos = b"Contenido del instalador"
        self.nombre = "RetroBat-v8.4.0-stable-win64-setup.exe"
        self.url = f"https://github.com/RetroBat-Official/retrobat/releases/download/8.4.0/{self.nombre}"
        self.activo = dict(name=self.nombre, browser_download_url=self.url, size=len(self.datos),
                           digest="sha256:" + hashlib.sha256(self.datos).hexdigest())

    def test_elige_instalador_estable_completo(self):
        datos = {"tag_name": "8.4.0", "assets": [dict(self.activo, name=self.nombre.replace(".exe", "_7z.exe")), self.activo]}
        self.assertEqual(instalar.elegir_instalador(datos), (self.url, self.activo["digest"][7:], len(self.datos)))

    def test_rechaza_origen_o_huella_invalidos(self):
        for activo in (dict(self.activo, browser_download_url=self.url.replace("github.com", "ejemplo.invalid")),
                       dict(self.activo, digest=""), dict(self.activo, size=-1)):
            with self.subTest(activo=activo), self.assertRaises(ValueError):
                instalar.elegir_instalador({"tag_name": "8.4.0", "assets": [activo]})

    def test_no_ejecuta_una_descarga_corrupta(self):
        paquete = instalar.elegir_instalador({"tag_name": "8.4.0", "assets": [self.activo]})
        with TemporaryDirectory() as carpeta, patch.object(instalar, "abrir_https", return_value=io.BytesIO(b"x" * len(self.datos))), patch.object(instalar, "ejecutar_instalador") as ejecutar:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                instalar.descargar_e_instalar(paquete, Path(carpeta))
            ejecutar.assert_not_called()
            self.assertEqual(list(Path(carpeta).iterdir()), [])

    def test_instala_y_entrega_la_ruta_detectada(self):
        paquete = instalar.elegir_instalador({"tag_name": "8.4.0", "assets": [self.activo]})
        with TemporaryDirectory() as carpeta:
            raiz = Path(carpeta) / "RetroBat"
            def simular(archivo):
                self.assertEqual(archivo.read_bytes(), self.datos)
                raiz.mkdir()
                (raiz / "retrobat.exe").touch()
                return 0
            with patch.object(instalar, "abrir_https", return_value=io.BytesIO(self.datos)), patch.object(instalar, "ejecutar_instalador", side_effect=simular), patch.object(instalar, "detectar", return_value=raiz):
                self.assertEqual(instalar.descargar_e_instalar(paquete, Path(carpeta)), raiz)


if __name__ == "__main__":
    unittest.main()
