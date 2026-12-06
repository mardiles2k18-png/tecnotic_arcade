"""Ventana de la Biblioteca: árbol Sistema → Categoría → Juego y eliminar sistema, categoría o juego."""

from pathlib import Path
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import gestor_biblioteca_ui as ui
from gestor_estilos import SIN_ESTILO
from test_gestor_biblioteca_estilos import BibliotecaEstilosTest


class EstadoFalso(ttk.Frame):
    def __init__(self, padre, app, **_):
        super().__init__(padre)
        self.objetivo = None

    def limpiar(self):
        self.objetivo = None

    def revisar_juego(self, juego):
        self.objetivo = juego

    def revisar_sistema(self, clave):
        self.objetivo = clave


class AppFalsa:
    def __init__(self, raiz, sistemas):
        self.raiz = tk.StringVar(value=str(raiz))
        self.sistemas = sistemas
        self.estado = tk.StringVar()
        self.ocupado = False
        self.informes = []

    def ejecutar(self, tarea, al_terminar, _texto, con_progreso=False):
        al_terminar(tarea((lambda *_a, **_k: None)) if con_progreso else tarea())

    def operar(self, accion):
        accion(Path(self.raiz.get()))

    def informe(self, titulo, lineas):
        self.informes.append((titulo, lineas))

    def cargar_categorias(self):
        pass

    ver_respaldos = ver_duplicados = cargar_categorias


class PanelBibliotecaTest(BibliotecaEstilosTest):
    def setUp(self):
        super().setUp()
        try:
            self.ventana = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Sin pantalla: {error}")
        self.ventana.withdraw()
        self.addCleanup(self.ventana.destroy)
        self.escribir("roms/snes/Plataformas/yoshi.sfc", "x")
        self.app = AppFalsa(self.raiz, {"mame": self.mame, "snes": self.snes})
        with patch.object(ui, "PanelEstado", EstadoFalso):
            self.panel = ui.PanelBiblioteca(self.ventana, self.app)
        si = patch.object(ui.messagebox, "askyesno", return_value=True)
        si.start()
        self.addCleanup(si.stop)

    def nodo(self, *textos):
        padre = ""
        for texto in textos:
            padre = next(n for n in self.panel.arbol.get_children(padre)
                         if self.panel.arbol.item(n, "text").split(" (")[0] == texto)
        return padre

    def hijos(self, *textos):
        return [self.panel.arbol.item(n, "text").split(" (")[0]
                for n in self.panel.arbol.get_children(self.nodo(*textos) if textos else "")]

    def elegir(self, *textos):
        nodo = self.nodo(*textos)
        self.panel.arbol.selection_set(nodo)
        self.panel.elegir()
        return nodo

    def test_abre_por_estilo_con_sistema_categoria_y_juego(self):
        self.assertEqual(self.panel.ver.get(), ui.ESTILOS)
        self.panel.actualizar()
        self.assertEqual(self.hijos(), ["MAME", "Super Nintendo"])
        self.assertEqual(self.hijos("MAME"), ["Casino", "Fighting"])
        self.assertEqual(self.hijos("MAME", "Casino"), ["Poker", "Slots"])
        self.elegir("MAME")
        self.assertEqual(str(self.panel.boton_sistema["state"]), "normal")
        self.assertEqual(str(self.panel.boton_categoria["state"]), "disabled")
        self.elegir("MAME", "Casino")
        self.assertEqual(str(self.panel.boton_sistema["state"]), "normal")
        self.assertEqual(str(self.panel.boton_categoria["state"]), "normal")
        self.assertEqual(self.panel.boton_categoria["text"], "Eliminar categoría…")
        self.assertEqual(str(self.panel.boton_borrar["state"]), "disabled")
        self.elegir("MAME", "Casino", "Slots")
        self.assertEqual(str(self.panel.boton_borrar["state"]), "normal")

    def test_eliminar_categoria_solo_de_ese_sistema(self):
        self.panel.actualizar()
        self.elegir("MAME", "Casino")
        self.panel.quitar_categoria()
        self.assertFalse((self.mame.carpeta / "slots.zip").exists())
        self.assertFalse((self.mame.carpeta / "poker.zip").exists())
        self.assertTrue((self.mame.carpeta / "sf2.zip").exists())
        self.assertTrue((self.snes.carpeta / "casino.sfc").exists())
        self.assertEqual(self.hijos("MAME"), ["Fighting"])

    def test_eliminar_categoria_por_carpeta_quita_la_carpeta_vacia(self):
        self.panel.ver.set(ui.CARPETAS)
        self.panel.actualizar()
        self.assertEqual(self.panel.boton_categoria["text"], "Eliminar carpeta…")
        self.assertEqual(self.panel.arbol.heading("#0", "text"), "Sistema / carpeta / juego")
        self.assertEqual(self.hijos("Super Nintendo"), ["Plataformas", "Sin carpeta"])
        self.elegir("Super Nintendo", "Plataformas")
        self.panel.quitar_categoria()
        self.assertFalse((self.snes.carpeta / "Plataformas").exists())
        self.assertTrue((self.snes.carpeta / "smw.sfc").exists())
        self.assertEqual(self.hijos("Super Nintendo"), ["Sin carpeta"])

    def test_eliminar_juego_y_sistema(self):
        self.panel.actualizar()
        self.elegir("MAME", "Fighting", "Street Fighter II")
        self.panel.quitar_juego()
        self.assertFalse((self.mame.carpeta / "sf2.zip").exists())
        self.panel.sistema.set(ui.TODOS)
        self.panel.mostrar_juegos()
        self.elegir("Super Nintendo")
        self.panel.quitar_sistema()
        self.assertFalse(self.snes.carpeta.exists())
        self.assertEqual(self.hijos(), ["MAME"])

    def test_sin_estilo_pide_segunda_confirmacion(self):
        self.panel.actualizar()
        self.assertIn(SIN_ESTILO, self.hijos("Super Nintendo"))
        with patch.object(ui.messagebox, "askyesno", side_effect=[True, False]) as pregunta:
            self.elegir("Super Nintendo", SIN_ESTILO)
            self.panel.quitar_categoria()
        self.assertEqual(pregunta.call_count, 2)
        self.assertTrue((self.snes.carpeta / "Plataformas" / "yoshi.sfc").exists())


# Las pruebas heredadas ya corren en test_gestor_biblioteca_estilos.
for _nombre in dir(BibliotecaEstilosTest):
    if _nombre.startswith("test_"):
        setattr(PanelBibliotecaTest, _nombre, None)


if __name__ == "__main__":
    unittest.main()
