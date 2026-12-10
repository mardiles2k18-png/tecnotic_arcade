"""Los archivos que el Gestor prepara en carpetas temporales heredan los permisos de RetroBat."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import gestor_permisos


class PermisosTest(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.raiz = Path(temporal.name)

    @unittest.skipUnless(sys.platform == "win32", "Solo Windows tiene este problema de permisos")
    def test_carpeta_temporal_hereda_los_permisos_de_su_carpeta(self):
        gestor_permisos.heredar_permisos_en_temporales()
        with tempfile.TemporaryDirectory(dir=self.raiz) as carpeta:
            archivo = Path(carpeta) / "juego.lnk"
            archivo.write_text("x", encoding="utf-8")
            permisos = subprocess.run(["icacls", str(archivo)], capture_output=True, text=True,
                                      errors="replace").stdout
            carpeta_permisos = subprocess.run(["icacls", carpeta], capture_output=True, text=True,
                                              errors="replace").stdout
        # Sin la corrección, Python pone permisos propios (sin «(I)»): SYSTEM, Administradores y OWNER RIGHTS.
        for salida in (carpeta_permisos, permisos):
            entradas = [linea for linea in salida.splitlines() if ":(" in linea]
            self.assertTrue(entradas)
            self.assertTrue(all("(I)" in linea for linea in entradas), salida)

    def test_mkdtemp_sigue_creando_carpetas_distintas(self):
        gestor_permisos.heredar_permisos_en_temporales()
        una = tempfile.mkdtemp(prefix="a-", suffix=".tmp", dir=self.raiz)
        otra = tempfile.mkdtemp(prefix="a-", suffix=".tmp", dir=self.raiz)
        self.assertNotEqual(una, otra)
        self.assertTrue(Path(una).name.startswith("a-") and una.endswith(".tmp"))
        self.assertTrue(Path(otra).is_dir())

    def test_lee_los_archivos_que_icacls_no_pudo_reparar(self):
        salida = ("E:\\RetroBat\\roms\\windows\\Mortal Kombat XL.lnk: Acceso denegado.\n"
                  "Se procesaron correctamente 10 archivos; error al procesar 1 archivos\n"
                  "C:\\Otro\\x.txt: Acceso denegado.\n")
        self.assertEqual(list(gestor_permisos._fallidos(salida, Path("E:/RetroBat"))),
                         [Path("E:/RetroBat/roms/windows/Mortal Kombat XL.lnk")])

    def test_la_reparacion_se_hace_una_vez_por_instalacion(self):
        self.assertTrue(gestor_permisos.necesita_reparacion(self.raiz))
        gestor_permisos.marcar_reparado(self.raiz)
        self.assertFalse(gestor_permisos.necesita_reparacion(self.raiz))


if __name__ == "__main__":
    unittest.main()
