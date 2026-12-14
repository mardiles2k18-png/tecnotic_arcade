import unittest

import gestor_barra_juegos as barra


class RegistroFalso:
    """Imita winreg con un diccionario (ruta, nombre) → valor."""
    HKEY_CLASSES_ROOT, HKEY_CURRENT_USER, KEY_SET_VALUE, REG_DWORD = "HKCR", "HKCU", 2, 4

    def __init__(self, protocolo=False, valores=None):
        self.protocolo = protocolo
        self.valores = dict(valores or {})

    class Clave:
        def __init__(self, ruta):
            self.ruta = ruta

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def OpenKey(self, raiz, ruta):
        if raiz == "HKCR" and not self.protocolo:
            raise FileNotFoundError(ruta)
        if raiz == "HKCU" and not any(r == ruta for r, _ in self.valores):
            raise FileNotFoundError(ruta)
        return self.Clave(ruta)

    def CloseKey(self, _):
        pass

    def CreateKeyEx(self, raiz, ruta, reservado, acceso):
        return self.Clave(ruta)

    def QueryValueEx(self, clave, nombre):
        if (clave.ruta, nombre) not in self.valores:
            raise FileNotFoundError(nombre)
        return self.valores[(clave.ruta, nombre)], 4

    def SetValueEx(self, clave, nombre, reservado, tipo, valor):
        self.valores[(clave.ruta, nombre)] = valor


class BarraDeJuegos(unittest.TestCase):
    def test_sin_barra_apaga_los_tres_ajustes(self):
        registro = RegistroFalso(valores={(barra.AJUSTES[0][0], "AppCaptureEnabled"): 1})
        self.assertEqual(barra.evitar_aviso(registro), 3)
        self.assertTrue(all(registro.valores[clave] == 0 for clave in barra.AJUSTES))
        self.assertEqual(barra.evitar_aviso(registro), 0)  # La segunda vez no cambia nada.

    def test_con_barra_instalada_no_toca_nada(self):
        registro = RegistroFalso(protocolo=True)
        self.assertEqual(barra.evitar_aviso(registro), 0)
        self.assertEqual(registro.valores, {})


if __name__ == "__main__":
    unittest.main()
