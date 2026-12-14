import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import os
import shutil
import subprocess
import sys
import time

import gestor_actualizacion
from gestor_actualizacion import descargar, leer_aviso, escribir_aviso, seleccionar


class ActualizacionTest(unittest.TestCase):
    def test_version_numerica_y_artefactos(self):
        def release(n):
            nombre = f"Gestor-Arcade-Tecnoticis-{n}.exe"
            return {"tag_name": f"retrobat-manager-preview-{n}-abcdef0", "assets": [
                {"name": nombre, "id": n},
                {"name": nombre + ".sha256.txt", "id": n + 1000},
            ]}
        self.assertEqual(seleccionar([release(9), release(33), release(100)], 33), (100, 100, 1100))
        self.assertIsNone(seleccionar([release(33)], 33))
        self.assertIsNone(seleccionar([{"tag_name": "retrobat-manager-preview-34-abcdef0"}], 33))

    def test_descarga_integra_y_limpieza_si_no_coincide(self):
        binario = b"MZ ejecutable de prueba"
        suma = hashlib.sha256(binario).hexdigest()
        registro = f"{suma}  Gestor-Arcade-Tecnoticis-34.exe\n".encode("ascii")
        with tempfile.TemporaryDirectory() as directorio:
            with patch("gestor_actualizacion.abrir", side_effect=[io.BytesIO(registro), io.BytesIO(binario)]):
                archivo = descargar((34, 12, 13), directorio)
                self.assertEqual(archivo.read_bytes(), binario)
                self.assertEqual(archivo.name, "Gestor-Arcade-Tecnoticis-34.exe")
            # Si la versión nueva ya está bajada e íntegra, no se descarga otra vez.
            with patch("gestor_actualizacion.abrir", side_effect=[io.BytesIO(registro)]):
                self.assertEqual(descargar((34, 12, 13), directorio), archivo)
            archivo.unlink()
            with patch("gestor_actualizacion.abrir", side_effect=[io.BytesIO(registro), io.BytesIO(b"MZ incompleto")]):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    descargar((34, 12, 13), directorio)
            self.assertEqual(list(Path(directorio).iterdir()), [])


class AvisoTest(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        parche = patch.dict(os.environ, {"LOCALAPPDATA": temporal.name})
        parche.start()
        self.addCleanup(parche.stop)

    def test_la_version_nueva_avisa_una_sola_vez(self):
        escribir_aviso(48, 50)
        self.assertIsNone(leer_aviso(49))
        self.assertEqual(leer_aviso(50), 48)
        self.assertIsNone(leer_aviso(50))


CSC = Path(os.environ.get("SystemRoot", "C:/Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"


@unittest.skipUnless(sys.platform == "win32" and CSC.is_file(), "requiere Windows")
class ReemplazoWindowsTest(unittest.TestCase):
    """Prueba real: espera a que cierre la versión vieja, mueve el acceso y abre la nueva."""

    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.base = Path(temporal.name).resolve()
        self.escritorio = self.base / "Escritorio"
        self.escritorio.mkdir()
        self.marca = self.base / "abierto.txt"
        fuente = self.base / "prueba.cs"
        fuente.write_text('class P { static void Main() { System.IO.File.WriteAllText(@"%s", '
                          'System.Reflection.Assembly.GetEntryAssembly().Location); } }' % self.marca)
        self.exe = self.base / "dummy.exe"
        subprocess.run([str(CSC), "/nologo", f"/out:{self.exe}", str(fuente)], check=True, capture_output=True)

    def acceso(self, nombre, destino):
        ruta = self.escritorio / nombre
        script = (f"$a=(New-Object -ComObject WScript.Shell).CreateShortcut('{ruta}');"
                  f"$a.TargetPath='{destino}';$a.Save()")
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
        return ruta

    def destino(self, acceso):
        salida = subprocess.run(["powershell", "-NoProfile", "-Command",
                                 f"(New-Object -ComObject WScript.Shell).CreateShortcut('{acceso}').TargetPath"],
                                check=True, capture_output=True, text=True)
        return salida.stdout.strip()

    def esperar(self, condicion, segundos=40):
        limite = time.monotonic() + segundos
        while time.monotonic() < limite:
            if condicion():
                return True
            time.sleep(0.25)
        return False

    def test_aplicar_espera_mueve_el_acceso_y_abre_la_nueva(self):
        viejo = self.base / "Gestor-Arcade-Tecnoticis-48.exe"
        nuevo = self.base / "Gestor-Arcade-Tecnoticis-50.exe"
        shutil.copy(self.exe, viejo)
        shutil.copy(self.exe, nuevo)
        self.acceso("Gestor Arcade Tecnoticis 48.lnk", viejo)
        otro = self.acceso("Otro programa.lnk", self.exe)
        dormido = subprocess.Popen(["powershell", "-NoProfile", "-Command", "Start-Sleep -Seconds 3"])
        with patch.dict(os.environ, {"TECNOTICS_ESCRITORIOS": str(self.escritorio)}):
            gestor_actualizacion.aplicar(viejo, nuevo, 50, pid=dormido.pid)
        time.sleep(1.5)
        self.assertFalse(self.marca.exists(), "no debe abrir la nueva mientras la vieja sigue abierta")
        self.assertTrue(self.esperar(self.marca.exists))
        self.assertEqual(Path(self.marca.read_text()).name, nuevo.name)
        self.assertEqual(sorted(p.name for p in self.escritorio.iterdir()),
                         ["Gestor Arcade Tecnoticis 50.lnk", "Otro programa.lnk"])
        self.assertEqual(Path(self.destino(self.escritorio / "Gestor Arcade Tecnoticis 50.lnk")), nuevo)
        self.assertEqual(Path(self.destino(otro)), self.exe)
        self.assertTrue(viejo.is_file(), "la versión vieja se conserva para volver atrás")

    def test_reparar_nombre_de_una_actualizacion_antigua(self):
        viejo = self.base / "Gestor-Arcade-Tecnoticis-48.exe"
        shutil.copy(self.exe, viejo)
        self.acceso("Gestor Arcade Tecnoticis 48.lnk", viejo)
        with patch.dict(os.environ, {"TECNOTICS_ESCRITORIOS": str(self.escritorio)}):
            correcto = gestor_actualizacion.reparar_nombre(viejo, 50)
        self.assertEqual(correcto.name, "Gestor-Arcade-Tecnoticis-50.exe")
        self.assertFalse(viejo.exists())
        nuevo_acceso = self.escritorio / "Gestor Arcade Tecnoticis 50.lnk"
        self.assertTrue(self.esperar(nuevo_acceso.exists))
        self.assertEqual(Path(self.destino(nuevo_acceso)), correcto)
        self.assertIsNone(gestor_actualizacion.reparar_nombre(correcto, 50))


    def test_un_acceso_que_ya_tiene_el_nombre_nuevo_no_se_borra(self):
        nuevo = self.base / "Gestor-Arcade-Tecnoticis-50.exe"
        shutil.copy(self.exe, nuevo)
        acceso = self.acceso("Gestor Arcade Tecnoticis 50.lnk", nuevo)
        with patch.dict(os.environ, {"TECNOTICS_ESCRITORIOS": str(self.escritorio), "TECNOTICS_NO_ABRIR": "1"}):
            proceso = gestor_actualizacion.aplicar(nuevo, nuevo, 50, pid=os.getpid() + 999999)
        proceso.wait(60)
        self.assertTrue(acceso.exists())
        self.assertEqual(Path(self.destino(acceso)), nuevo)
