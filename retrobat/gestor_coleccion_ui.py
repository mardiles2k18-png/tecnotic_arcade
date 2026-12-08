"""Ventana «Colección arcade»: juegos oficiales jugables de cada sistema, los que tienes y los que faltan."""

import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import gestor_coleccion_arcade as col_arcade

ORDEN = ("cps1", "cps2", "cps3", "neogeo", "naomi", "naomi2", "atomiswave", "fbneo", "mame")
TODAS = "Todas las categorías"


def sistemas_disponibles(raiz):
    return [s for s in ORDEN if (Path(raiz) / "roms" / s).is_dir()]


def abrir(app, raiz, sistema=None):
    disponibles = sistemas_disponibles(raiz)
    if not disponibles:
        messagebox.showinfo("Colección arcade", "Esta instalación no tiene carpetas de juegos arcade.", parent=app)
        return
    VentanaColeccion(app, Path(raiz).resolve(), disponibles, sistema if sistema in disponibles else disponibles[0])


def categoria_principal(texto):
    return texto.split("/")[0].replace("* Mature *", "").strip() or "Sin categoría"


class VentanaColeccion(tk.Toplevel):
    def __init__(self, app, raiz, disponibles, sistema):
        super().__init__(app)
        self.app = app
        self.raiz = raiz
        self.disponibles = disponibles
        self.coleccion = None
        self.title("Colección arcade · juegos que tienes y que faltan")
        self.geometry("1100x640")
        self.minsize(760, 420)
        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)

        fila = ttk.Frame(marco)
        fila.pack(fill="x")
        ttk.Label(fila, text="Sistema").pack(side="left")
        self.sistema = tk.StringVar(value=col_arcade.NOMBRES[sistema])
        selector = ttk.Combobox(fila, textvariable=self.sistema, state="readonly", width=20,
                                values=[col_arcade.NOMBRES[s] for s in disponibles])
        selector.pack(side="left", padx=(4, 10))
        selector.bind("<<ComboboxSelected>>", lambda _: self.cargar())
        ttk.Label(fila, text="Categoría").pack(side="left")
        self.categoria = tk.StringVar(value=TODAS)
        self.selector_categoria = ttk.Combobox(fila, textvariable=self.categoria, state="readonly", width=22,
                                               values=(TODAS,))
        self.selector_categoria.pack(side="left", padx=(4, 10))
        ttk.Label(fila, text="Buscar").pack(side="left")
        self.buscar = tk.StringVar()
        ttk.Entry(fila, textvariable=self.buscar).pack(side="left", fill="x", expand=True, padx=(4, 10))
        ttk.Button(fila, text="Guardar informe…", command=self.guardar).pack(side="right")

        self.resumen = tk.StringVar(value="")
        ttk.Label(marco, textvariable=self.resumen, wraplength=1050, justify="left").pack(anchor="w", pady=(8, 4))

        vistas = ttk.Frame(marco)
        vistas.pack(fill="x")
        ttk.Label(vistas, text="Ver").pack(side="left", padx=(0, 6))
        self.vista = tk.StringVar(value="faltan")
        self.titulos = {clave: tk.StringVar(value=texto) for clave, texto in
                        (("todos", "Todos"), ("tienes", "Los que tienes"), ("faltan", "Los que faltan"),
                         ("otros", "Archivos fuera de la lista"))}
        for clave, variable in self.titulos.items():
            ttk.Radiobutton(vistas, textvariable=variable, value=clave, variable=self.vista).pack(
                side="left", padx=(0, 12))

        cuerpo = ttk.Frame(marco)
        cuerpo.pack(fill="both", expand=True, pady=(6, 0))
        columnas = (("titulo", "Juego", 300), ("categoria", "Categoría", 170), ("anio", "Año", 55),
                    ("fabricante", "Fabricante", 150), ("estado", "Estado", 150),
                    ("archivo", "Archivo a buscar", 110), ("tuyos", "Tus archivos / versiones", 260))
        self.tabla = ttk.Treeview(cuerpo, columns=[c[0] for c in columnas], show="headings", selectmode="extended")
        for clave, titulo, ancho in columnas:
            self.tabla.heading(clave, text=titulo, command=lambda c=clave: self.ordenar(c))
            self.tabla.column(clave, width=ancho, minwidth=50, stretch=clave in ("titulo", "tuyos"))
        barra = ttk.Scrollbar(cuerpo, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.tabla.tag_configure("falta", foreground="#854021")
        self.tabla.tag_configure("jugable", foreground="#17643D")
        self.orden = ("titulo", False)

        for variable in (self.vista, self.categoria, self.buscar):
            variable.trace_add("write", lambda *_: self.mostrar())
        self.cargar()

    def clave_sistema(self):
        return next(s for s in self.disponibles if col_arcade.NOMBRES[s] == self.sistema.get())

    def cargar(self):
        if self.app.ocupado:
            return
        sistema = self.clave_sistema()
        self.resumen.set(f"Comparando {col_arcade.NOMBRES[sistema]} con la lista oficial… La primera vez se "
                         "descarga la lista oficial y puede tardar unos minutos.")

        def terminar(coleccion):
            if not self.winfo_exists():
                return
            self.coleccion = coleccion
            categorias = sorted({categoria_principal(j.categoria) for j in coleccion.juegos}, key=str.casefold)
            self.selector_categoria.configure(values=(TODAS, *categorias))
            if self.categoria.get() not in (TODAS, *categorias):
                self.categoria.set(TODAS)
            self.mostrar()

        def fallo():
            if self.winfo_exists():
                self.resumen.set("No se pudo obtener la lista oficial. Revisa la conexión a internet y vuelve a elegir "
                                 "el sistema.")

        self.app.ejecutar(lambda informar: col_arcade.coleccion(self.raiz, sistema, informar), terminar,
                          "Comparando con la lista oficial…", con_progreso=True, padre_dialogos=self,
                          al_fallar=fallo)

    def filas(self):
        col = self.coleccion
        categoria = self.categoria.get()
        texto = self.buscar.get().casefold()
        if self.vista.get() == "otros":
            for ruta, otro in col.no_reconocidos:
                fila = (ruta.stem, "", "", "", "Fuera de la lista", ruta.name, col_arcade.explicar_no_reconocido(otro))
                if texto in " ".join(fila).casefold():
                    yield fila, "falta"
            return
        for juego in col.juegos:
            if self.vista.get() == "tienes" and not juego.tienes:
                continue
            if self.vista.get() == "faltan" and juego.tienes:
                continue
            if categoria != TODAS and categoria_principal(juego.categoria) != categoria:
                continue
            tuyos = (", ".join(r.name for r in juego.tienes) if juego.tienes
                     else "Versiones: " + ", ".join(f"{v}.zip" for v in juego.versiones[:6]))
            fila = (juego.titulo, juego.categoria, juego.anio, juego.fabricante, juego.estado,
                    f"{juego.clave}.zip", tuyos)
            if texto and texto not in " ".join(fila).casefold():
                continue
            yield fila, "jugable" if juego.jugables else ("falta" if not juego.tienes else "")

    def mostrar(self):
        if self.coleccion is None:
            return
        col = self.coleccion
        jugables = sum(1 for j in col.juegos if j.jugables)
        nombre = col_arcade.NOMBRES[col.sistema]
        self.resumen.set(
            f"{nombre}: la lista oficial ({col.fuente}) tiene {len(col.juegos)} juegos oficiales jugables "
            f"(en {sum(len(j.versiones) for j in col.juegos)} versiones). Tienes {len(col.tienes)} "
            f"({jugables} con una versión jugable confirmada) y faltan {len(col.faltan)}. "
            "«Jugable» sale de las pruebas de Diagnóstico arcade.")
        self.titulos["todos"].set(f"Todos ({len(col.juegos)})")
        self.titulos["tienes"].set(f"Los que tienes ({len(col.tienes)})")
        self.titulos["faltan"].set(f"Los que faltan ({len(col.faltan)})")
        self.titulos["otros"].set(f"Archivos fuera de la lista ({len(col.no_reconocidos)})")
        columnas = self.tabla["columns"]
        indice = columnas.index(self.orden[0])
        filas = sorted(self.filas(), key=lambda f: str(f[0][indice]).casefold(), reverse=self.orden[1])
        self.tabla.delete(*self.tabla.get_children())
        for valores, etiqueta in filas:
            self.tabla.insert("", "end", values=valores, tags=(etiqueta,) if etiqueta else ())

    def ordenar(self, columna):
        self.orden = (columna, not self.orden[1] if self.orden[0] == columna else False)
        self.mostrar()

    def guardar(self):
        if self.coleccion is None:
            return
        try:
            informe = col_arcade.guardar_informe(self.raiz, self.coleccion)
        except OSError as error:
            messagebox.showerror(self.title(), str(error), parent=self)
            return
        if messagebox.askyesno("Colección arcade", f"Informe guardado en RetroBat:\n{informe}\n\n"
                               "También quedó una planilla CSV junto a él. ¿Abrir el informe?", parent=self):
            try:
                os.startfile(informe)
            except OSError:
                pass
