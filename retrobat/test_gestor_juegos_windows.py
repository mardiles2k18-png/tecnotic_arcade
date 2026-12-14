import base64
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import gestor_juegos_windows as juegos


class ComplementosWindowsTests(unittest.TestCase):
    def test_solicita_permiso_una_vez_y_envia_script_sin_rutas_de_usuario(self):
        with patch.object(juegos, "windows_compatible", return_value=True), \
                patch.object(juegos, "_powershell", return_value=Path("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")), \
                patch.object(juegos.subprocess, "run", return_value=subprocess.CompletedProcess([], 10)) as run:
            self.assertEqual(juegos.instalar(), 10)
        run.assert_called_once()
        comando = run.call_args.args[0]
        lanzador = comando[-1]
        self.assertEqual(lanzador.count("-Verb RunAs"), 1)
        contenido = lanzador.split("-EncodedCommand ", 1)[1].split("'")[0]
        script = base64.b64decode(contenido).decode("utf-16-le")
        self.assertIn("Get-AuthenticodeSignature", script)
        self.assertIn("NetFx3", script)
        self.assertIn("DirectPlay", script)
        self.assertIn("vc_redist.x86.exe", script)
        self.assertIn("vc_redist.x64.exe", script)
        self.assertLess(len(lanzador), 30000)

    def test_rechaza_equipos_fuera_del_alcance(self):
        with patch.object(juegos, "windows_compatible", return_value=False), \
                patch.object(juegos.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "Windows 10 u 11"):
                juegos.instalar()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
