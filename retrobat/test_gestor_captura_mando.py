import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

import gestor_captura_mando as captura


class CapturaPruebas(unittest.TestCase):
    def test_interpreta_ejes_gatillo_botones_y_cruceta(self):
        reposo = ((130, -32768), (0, 0), (0,))
        self.assertEqual(captura.entradas(reposo, ((-26000, 32000), (0, 1), (8,))),
                         [("axis", 0, -1), ("axis", 1, 1), ("button", 1, 1), ("hat", 0, 8)])
        self.assertEqual(captura.entradas(reposo, ((5000, -32000), (0, 0), (3,))), [])

    def test_perfil_digital_con_select_como_atajo(self):
        datos = {k: ("button", n, 1) for n, k in enumerate(("up", "down", "left", "right", "a", "b", "start", "select"))}
        nodo = captura.perfil("Arcade", "ab" * 16, datos)
        self.assertEqual(nodo.get("deviceGUID"), "ab" * 16)
        self.assertEqual(nodo.find("input[@name='hotkey']").get("id"), "7")
        self.assertIsNone(nodo.find("input[@name='joystick1up']"))

    def test_medio_stick_no_se_guarda(self):
        datos = {k: ("button", n, 1) for n, k in enumerate(sorted(captura.NECESARIAS))}
        datos["joystick1up"] = ("axis", 1, -1)
        with self.assertRaisesRegex(ValueError, "eje vertical"):
            captura.perfil("USB", "ab" * 16, datos)

    def test_cancela_sin_perfil_y_cierra_lector(self):
        sdl = Mock()
        sdl.mandos.return_value = [(0, "Arcade", 5)]
        sdl.abrir.return_value = (1234, "Arcade", "ab" * 16)
        with patch.object(captura, "LectorSDL", return_value=sdl), patch.object(
                captura.messagebox, "askokcancel", return_value=False):
            self.assertIsNone(captura.configurar_mando(None, Path(".")))
        sdl.cerrar.assert_called_once()

    def test_captura_completa_con_cruceta_y_palanca(self):
        sdl = Mock()
        sdl.mandos.return_value = [(2, "USB Arcade", 19)]
        sdl.abrir.return_value = (1234, "USB Arcade", "12" * 16)
        reposo = ((0, 0), (0,) * 4, (0,))
        direcciones = [(reposo[0], reposo[1], (d,)) for d in (1, 4, 8, 2)]
        botones = [(reposo[0], tuple(int(i == j) for i in range(4)), (0,)) for j in range(4)]
        sdl.muestra.side_effect = [reposo, *direcciones, *botones,
                                   ((0, -28000), reposo[1], (0,)), ((-30000, 0), reposo[1], (0,))]
        with patch.object(captura, "LectorSDL", return_value=sdl), patch.object(
                captura.messagebox, "askokcancel", return_value=True), patch.object(
                captura.messagebox, "askyesnocancel", side_effect=[True] + [False] * 9):
            nodo = captura.configurar_mando(None, Path("."))
        sdl.abrir.assert_called_once_with(2, 19)
        self.assertEqual(nodo.get("deviceName"), "USB Arcade")
        for clave, indice in (("joystick1up", "1"), ("joystick1left", "0")):
            entrada = nodo.find(f"input[@name='{clave}']")
            self.assertEqual((entrada.get("type"), entrada.get("id"), entrada.get("value")), ("axis", indice, "-1"))
        self.assertEqual(nodo.find("input[@name='left']").get("type"), "hat")
        sdl.cerrar.assert_called_once()

    def test_inicia_con_lectura_en_segundo_plano(self):
        dll = Mock()
        dll.SDL_InitSubSystem.return_value = 0
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "emulationstation" / "SDL2.dll"
            ruta.parent.mkdir()
            ruta.touch()
            with patch.object(captura.ct, "CDLL", return_value=dll) as cargar:
                lector = captura.LectorSDL(carpeta)
            self.assertEqual(Path(cargar.call_args.args[0]), ruta.resolve())
        llamadas = [llamada[0] for llamada in dll.mock_calls]
        self.assertLess(llamadas.index("SDL_SetHint"), llamadas.index("SDL_InitSubSystem"))
        dll.SDL_SetHint.assert_called_once_with(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1")
        lector.cerrar()
