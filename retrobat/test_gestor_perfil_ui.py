import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree.ElementTree import Element

from gestor_mandos_ui import PanelMandos


class FlujoPerfil(unittest.TestCase):
    def test_cancelar_captura_no_escribe(self):
        panel = Mock()
        with patch("gestor_mandos_ui.retrobat_abierto", return_value=False), patch(
            "gestor_mandos_ui.configurar_mando", return_value=None
        ), patch("gestor_mandos_ui.guardar_perfil") as guardar:
            PanelMandos.configurar_perfil(panel, Path("RetroBat"))
        guardar.assert_not_called()
        panel.app.ejecutar.assert_not_called()

    def test_guarda_el_dispositivo_capturado(self):
        panel = Mock()
        raiz = Path("RetroBat")
        nodo = Element("inputConfig", deviceName="Mi mando")
        with patch("gestor_mandos_ui.retrobat_abierto", return_value=False), patch(
            "gestor_mandos_ui.configurar_mando", return_value=nodo
        ), patch("gestor_mandos_ui.guardar_perfil") as guardar:
            PanelMandos.configurar_perfil(panel, raiz)
            tarea, _, _ = panel.app.ejecutar.call_args.args
            tarea()
        guardar.assert_called_once_with(raiz, nodo)
