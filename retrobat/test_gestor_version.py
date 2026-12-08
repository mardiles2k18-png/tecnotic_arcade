import unittest

from gestor_version import NOMBRE, NOMBRE_PORTABLE, TITULO, VERSION


class VersionGestorTest(unittest.TestCase):
    def test_identidad_version_87(self):
        self.assertEqual((NOMBRE, VERSION), ("Gestor Arcade Tecnoticis", 87))
        self.assertEqual(TITULO, "Gestor Arcade Tecnoticis 87")
        self.assertEqual(NOMBRE_PORTABLE, "Gestor-Arcade-Tecnoticis-87")
