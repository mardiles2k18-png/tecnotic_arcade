import csv
import tempfile
import unittest
from pathlib import Path

from gestor_diagnostico_ui import archivos_mame, guardar_informe, nombres_mame


class BibliotecaDiagnostico(unittest.TestCase):
    def test_lista_con_dos_copias_y_nombre_visible(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            base = raiz / "roms/mame"
            for carpeta in ("aviones", "otros", "images"):
                (base / carpeta).mkdir(parents=True)
                (base / carpeta / "sonicwi3.7z").touch()
            (base / "gamelist.xml").write_text(
                "<gameList><game><path>./aviones/sonicwi3.7z</path><name>Aero Fighters 3</name></game></gameList>")
            juegos = archivos_mame(raiz)
            self.assertEqual(len(juegos), 2)
            nombres = nombres_mame(raiz)
            self.assertEqual(nombres[juegos[0]], "Aero Fighters 3")
            informe = raiz / "informe.csv"
            guardar_informe(informe, juegos, nombres, {0: {"estado": "arranca", "motor": "mame"}})
            with informe.open(encoding="utf-8-sig", newline="") as entrada:
                filas = list(csv.DictReader(entrada, delimiter=";"))
            self.assertEqual([f["Estado"] for f in filas], ["Arranque comprobado", "Sin comprobar"])
            self.assertNotEqual(filas[0]["Ruta"], filas[1]["Ruta"])


class SistemasArcade(unittest.TestCase):
    def test_lista_juegos_de_otros_sistemas_y_detecta_el_sistema(self):
        from gestor_diagnostico_ui import sistema_de, sistemas_disponibles
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            (raiz / "roms/cps2").mkdir(parents=True)
            (raiz / "roms/cps2/sfa.zip").touch()
            (raiz / "roms/psx").mkdir(parents=True)
            self.assertEqual(sistemas_disponibles(raiz), ["cps2"])
            self.assertEqual([j.name for j in archivos_mame(raiz, "cps2")], ["sfa.zip"])
            self.assertEqual(sistema_de(raiz, raiz / "roms/cps2/sfa.zip"), "cps2")
            self.assertEqual(sistema_de(raiz, None), "mame")


class VentanaApartado(unittest.TestCase):
    def setUp(self):
        import tkinter as tk

        try:
            self.app = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(self.app.destroy)
        self.app.withdraw()

    def test_resultado_reserva_espacio_para_los_botones(self):
        from tkinter import ttk
        from gestor_diagnostico_ui import InformePiezas

        informe = InformePiezas(self.app, "Faltan piezas", apartar=lambda _: None)
        informe.update()
        marco, = informe.winfo_children()
        boton = next(hijo for fila in marco.winfo_children() for hijo in fila.winfo_children()
                     if isinstance(hijo, ttk.Button) and hijo.cget("text").startswith("Apartar"))
        self.assertTrue(boton.winfo_ismapped())
        self.assertGreaterEqual(boton.winfo_height(), boton.winfo_reqheight())

    def test_diagnostico_aparta_solo_la_seleccion_sin_repetir_la_reparacion(self):
        from tkinter import ttk
        from unittest.mock import patch
        from gestor_diagnostico_ui import PanelDiagnostico
        from gestor_sin_funcionar import JuegoSinFuncionar

        self.app.diagnosticos_mame = {}
        self.app.ocupado = False
        self.app.ejecutar = lambda trabajo, fin, *_, **__: fin(trabajo(lambda *_: None))
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio).resolve()
            carpeta = raiz / "roms" / "cps1"
            carpeta.mkdir(parents=True)
            juegos = [carpeta / nombre for nombre in ("primero.zip", "segundo.zip")]
            panel = PanelDiagnostico(self.app, raiz, juegos, {}, sistema="cps1")
            panel.catalogo = {}
            ttk_frame = panel.winfo_children()[0]
            boton = next(hijo for fila in ttk_frame.winfo_children() for hijo in fila.winfo_children()
                         if isinstance(hijo, ttk.Button) and hijo.cget("text").startswith("Apartar"))
            panel.tabla.selection_set("1")
            caso = JuegoSinFuncionar(juegos[1], "Segundo", ("chip.bin",), ())
            with patch("gestor_diagnostico_ui.revisar_sin_funcionar", return_value=[caso]) as revisar, patch.object(
                    panel, "confirmar_apartado") as confirmar:
                boton.invoke()
            self.assertEqual(revisar.call_args.args[2], [juegos[1]])
            self.assertEqual(confirmar.call_args.args[1], [caso])
