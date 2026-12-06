"""Ventanas: «Activar tema» en Temas y «Gráficas en el tema» en Categorías."""

from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from PIL import Image

from gestor_categorias_ui import PanelCategorias
from gestor_temas_ui import PanelTemas
import test_gestor_categorias as base


class AppFalsa:
    def __init__(self, raiz):
        self.raiz = tk.StringVar(value=str(raiz))
        self.estado = tk.StringVar()
        self.ocupado = False
        self.diagnosticos_mame = {}
        self.panel_categorias = None

    def ejecutar(self, tarea, al_terminar, _texto="", con_progreso=False, **_):
        al_terminar(tarea(lambda *_a, **_k: None) if con_progreso else tarea())

    def operar(self, accion):
        accion(Path(self.raiz.get()))

    def raiz_retrobat(self):
        return Path(self.raiz.get())


class VentanasTemasTest(unittest.TestCase):
    # Se reusa la instalación de prueba de las categorías sin repetir sus pruebas.
    escribir = base.CategoriasTest.escribir

    def setUp(self):
        base.CategoriasTest.setUp(self)
        try:
            self.ventana = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Sin pantalla: {error}")
        self.ventana.withdraw()
        self.addCleanup(self.ventana.destroy)
        temas = self.raiz / "emulationstation" / ".emulationstation" / "themes"
        self.escribir("emulationstation/.emulationstation/themes/es-theme-carbon/theme.xml", "<theme />")
        self.escribir("emulationstation/.emulationstation/themes/es-theme-carbon/art/logos/collections/"
                      "auto-fight.svg", "<svg />")
        fondo = temas / "es-theme-carbon" / "art" / "background" / "auto-fight.jpg"
        fondo.parent.mkdir(parents=True)
        Image.new("RGB", (20, 10)).save(fondo)
        self.escribir("emulationstation/.emulationstation/themes/Tecnotics Reload/theme.xml", "<theme />")
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<config><string name="ThemeSet" value="Tecnotics Reload" /></config>')
        self.carbon = temas / "es-theme-carbon"
        self.app = AppFalsa(self.raiz)

    def test_activar_tema_desde_la_lista(self):
        panel = PanelTemas(self.ventana, self.app)
        panel.actualizar()
        filas = {panel.temas[f].nombre: f for f in panel.tabla.get_children()}
        panel.tabla.selection_set(filas["Tecnotics Reload"])
        panel.seleccionar()
        self.assertIn("disabled", panel.boton_activar.state())  # ya está activo
        panel.tabla.selection_set(filas["es-theme-carbon"])
        panel.seleccionar()
        self.assertNotIn("disabled", panel.boton_activar.state())
        with patch("gestor_temas_ui.messagebox.askyesno", return_value=True):
            panel.activar()
        estados = {panel.tabla.set(f, "tema"): panel.tabla.set(f, "estado") for f in panel.tabla.get_children()}
        self.assertEqual(estados, {"es-theme-carbon": "Activo", "Tecnotics Reload": "Instalado"})
        self.assertIn("es-theme-carbon", self.app.estado.get())

    def test_columna_y_boton_de_graficas(self):
        self.escribir("emulationstation/.emulationstation/es_settings.cfg",
                      '<config><string name="ThemeSet" value="es-theme-carbon" /></config>')
        panel = PanelCategorias(ttk.Notebook(self.ventana), self.app)
        panel.revisar()
        fila = next(f for f, c in panel.filas.items() if c.nombre == "Fighting")
        self.assertEqual(panel.tabla.set(fila, "graficas"), "—")  # no está activa
        panel.alternar(fila)
        self.assertEqual(panel.tabla.set(fila, "graficas"), "Faltan")
        # Al guardar ofrece agregar las que faltan.
        with patch("gestor_categorias_ui.messagebox.askyesno", return_value=True):
            panel.guardar()
        self.assertEqual(panel.tabla.set(fila, "graficas"), "Sí")
        self.assertTrue((self.carbon / "art" / "logos" / "collections" / "Fighting.svg").is_file())
        self.assertTrue((self.carbon / "art" / "background" / "Fighting.jpg").is_file())

        # Botón «Agregar gráficas…» en una categoría sin gráficas en el tema: se generan con la marca.
        saga = next(f for f, c in panel.filas.items() if c.nombre == "Street Fighter")
        panel.tabla.selection_set(saga)
        panel.tabla.focus(saga)
        with patch.object(panel, "preguntar_origen", return_value="faltan"):
            panel.agregar_graficas()
        self.assertTrue((self.carbon / "art" / "logos" / "collections" / "Street Fighter.png").is_file())
        self.assertIn("Street Fighter", self.app.estado.get())


    def test_revisar_corrige_categorias_guardadas_con_rutas_completas(self):
        import gestor_categorias as cat
        cat.guardar(self.raiz, cat.analizar(self.raiz, {}, lambda *_: None), {"g14"}, {})
        archivo = self.raiz / "emulationstation" / ".emulationstation" / "collections" / "custom-Fighting.cfg"
        archivo.write_text((self.raiz / "roms" / "mame" / "sf2.zip").as_posix() + chr(10), encoding="utf-8")
        panel = PanelCategorias(ttk.Notebook(self.ventana), self.app)
        panel.revisar()
        self.assertEqual(sorted(archivo.read_text(encoding="utf-8").splitlines()),
                         ["./roms/mame/sf2.zip", "./roms/mame/sf2ce.zip"])
        self.assertIn("se corrigieron", self.app.estado.get())

if __name__ == "__main__":
    unittest.main()
