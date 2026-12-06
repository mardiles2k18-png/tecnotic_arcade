from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gestor_duplicados import guardar_respaldo, listar_respaldos, restaurar_respaldos


class PruebasRestaurarRespaldos(unittest.TestCase):
    def setUp(self):
        self.temporal = TemporaryDirectory()
        self.raiz = Path(self.temporal.name).resolve()
        self.sistema = self.raiz / "roms" / "teknoparrot"
        (self.sistema / "juego").mkdir(parents=True)
        (self.sistema / "juego" / "juego.exe").write_bytes(b"exe")
        (self.sistema / "gamelist.xml").write_text("<gameList/>", encoding="utf-8")

    def tearDown(self):
        self.temporal.cleanup()

    def test_restaura_un_sistema_retirado_y_quita_el_respaldo_vacio(self):
        guardar_respaldo(self.raiz, [self.sistema], mover=True)
        self.assertFalse(self.sistema.exists())
        respaldos = listar_respaldos(self.raiz)
        restaurados, errores = restaurar_respaldos(self.raiz, respaldos)
        self.assertEqual((restaurados, errores), (1, []))
        self.assertEqual((self.sistema / "juego" / "juego.exe").read_bytes(), b"exe")
        self.assertTrue((self.sistema / "gamelist.xml").is_file())
        self.assertEqual(listar_respaldos(self.raiz), [])

    def test_acepta_que_la_carpeta_del_sistema_se_haya_vuelto_a_crear_vacia(self):
        guardar_respaldo(self.raiz, [self.sistema], mover=True)
        self.sistema.mkdir()
        restaurados, errores = restaurar_respaldos(self.raiz, listar_respaldos(self.raiz))
        self.assertEqual((restaurados, errores), (1, []))
        self.assertTrue((self.sistema / "juego" / "juego.exe").is_file())

    def test_no_pisa_archivos_nuevos_y_conserva_el_respaldo(self):
        guardar_respaldo(self.raiz, [self.sistema], mover=True)
        self.sistema.mkdir()
        (self.sistema / "nuevo.exe").write_bytes(b"nuevo")
        restaurados, errores = restaurar_respaldos(self.raiz, listar_respaldos(self.raiz))
        self.assertEqual(restaurados, 0)
        self.assertEqual(len(errores), 1)
        self.assertEqual((self.sistema / "nuevo.exe").read_bytes(), b"nuevo")
        self.assertEqual(len(listar_respaldos(self.raiz)), 1)

    def test_rechaza_un_respaldo_que_cambio_desde_la_consulta(self):
        guardar_respaldo(self.raiz, [self.sistema], mover=True)
        respaldo = listar_respaldos(self.raiz)[0]
        respaldo.carpeta.rename(respaldo.carpeta.with_name(respaldo.carpeta.name[:-1] + "0"))
        restaurados, errores = restaurar_respaldos(self.raiz, [respaldo])
        self.assertEqual(restaurados, 0)
        self.assertEqual(len(errores), 1)


if __name__ == "__main__":
    unittest.main()
