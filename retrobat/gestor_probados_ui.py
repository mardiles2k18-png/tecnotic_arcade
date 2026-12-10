"""Pestaña «Juegos probados»: los juegos que funcionaban antes comparados con los de ahora."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import gestor_probados as gp

TODAS = "Todas"
POR_CATEGORIA = "Categoría"
POR_SISTEMA = "Sistema"
VISTAS = (("funcionaban", "Funcionaban antes"), ("falta", "Faltan"), ("por_probar", "Por probar"),
          ("empeoro", "Ahora no arrancan"), ("nuevo", "Jugables nuevos"), ("todos", "Todos"))


class PanelProbados(ttk.Frame):
    def __init__(self, padre, app):
        super().__init__(padre, padding=16)
        self.app = app
        self.raiz = None
        self.referencia = None
        self.filas = []
        self.visibles = []

        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x")
        self.texto_referencia = tk.StringVar(value="Selecciona la instalación de RetroBat en Inicio.")
        ttk.Label(cabecera, textvariable=self.texto_referencia, wraplength=760, justify="left").pack(
            side="left", fill="x", expand=True)
        ttk.Button(cabecera, text="Actualizar", command=self.actualizar).pack(side="right")
        ttk.Button(cabecera, text="Tomar referencia de otro RetroBat…", command=self.tomar_referencia).pack(
            side="right", padx=(0, 8))

        filtros = ttk.Frame(self)
        filtros.pack(fill="x", pady=(10, 0))
        ttk.Label(filtros, text="Ver por").pack(side="left")
        self.ver_por = tk.StringVar(value=POR_CATEGORIA)
        selector_ver = ttk.Combobox(filtros, textvariable=self.ver_por, state="readonly", width=11,
                                    values=(POR_CATEGORIA, POR_SISTEMA))
        selector_ver.pack(side="left", padx=(6, 10))
        selector_ver.bind("<<ComboboxSelected>>", lambda _: self.llenar_selector())
        self.eleccion = tk.StringVar(value=TODAS)
        self.selector = ttk.Combobox(filtros, textvariable=self.eleccion, state="readonly", width=28, values=(TODAS,))
        self.selector.pack(side="left", padx=(0, 10))
        self.selector.bind("<<ComboboxSelected>>", lambda _: self.mostrar())
        ttk.Label(filtros, text="Buscar").pack(side="left")
        self.buscar = tk.StringVar()
        self.buscar.trace_add("write", lambda *_: self.mostrar())
        ttk.Entry(filtros, textvariable=self.buscar).pack(side="left", fill="x", expand=True, padx=(6, 10))
        ttk.Button(filtros, text="Guardar informe…", command=self.guardar_informe).pack(side="right")

        self.resumen = tk.StringVar()
        ttk.Label(self, textvariable=self.resumen, wraplength=1040, justify="left",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 4))

        vistas = ttk.Frame(self)
        vistas.pack(fill="x")
        ttk.Label(vistas, text="Mostrar").pack(side="left", padx=(0, 6))
        self.vista = tk.StringVar(value="funcionaban")
        self.titulos = {}
        for clave, texto in VISTAS:
            self.titulos[clave] = variable = tk.StringVar(value=texto)
            ttk.Radiobutton(vistas, textvariable=variable, value=clave, variable=self.vista,
                            command=self.mostrar).pack(side="left", padx=(0, 12))

        cuerpo = ttk.Frame(self)
        cuerpo.pack(fill="both", expand=True, pady=(6, 0))
        columnas = (("juego", "Juego", 300), ("antes", "Antes", 95), ("ahora", "Ahora", 95),
                    ("sis_antes", "Sistema antes", 120), ("sis_ahora", "Sistema ahora", 120),
                    ("categorias", "Categorías", 300))
        self.tabla = ttk.Treeview(cuerpo, columns=[c[0] for c in columnas], show="headings", selectmode="extended")
        for clave, titulo, ancho in columnas:
            self.tabla.heading(clave, text=titulo, command=lambda c=clave: self.ordenar(c))
            self.tabla.column(clave, width=ancho, stretch=clave in ("juego", "categorias"))
        barra = ttk.Scrollbar(cuerpo, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        self.tabla.tag_configure("igual", foreground="#1b7a3a")
        self.tabla.tag_configure("falta", foreground="#b3261e")
        self.tabla.tag_configure("empeoro", foreground="#b3261e")
        self.tabla.tag_configure("por_probar", foreground="#9a6700")
        self.tabla.tag_configure("nuevo", foreground="#1f5fbf")
        ttk.Label(self, text="Verde: sigue jugable · Amarillo: está, falta probarlo (Biblioteca → Diagnóstico "
                             "arcade) · Rojo: falta o ya no arranca · Azul: jugable nuevo.",
                  foreground="#555").pack(anchor="w", pady=(6, 0))
        self.orden = ("juego", False)

    # --- Datos ------------------------------------------------------------------------------------

    def actualizar(self):
        if not self.app.raiz.get():
            return

        def revisar(raiz):
            raiz = raiz.resolve()

            def leer(informar):
                referencia = gp.leer_referencia(raiz)
                return referencia, gp.comparar(raiz, referencia, informar)

            def mostrar(resultado):
                if Path(self.app.raiz.get()).resolve() != raiz:
                    return
                self.raiz = raiz
                self.referencia, self.filas = resultado
                self.mostrar_referencia()
                self.llenar_selector()

            self.app.ejecutar(leer, mostrar, "Comparando los juegos probados…", con_progreso=True)

        self.app.operar(revisar)

    def tomar_referencia(self):
        if not self.app.raiz.get():
            messagebox.showinfo("Juegos probados", "Primero elige la instalación de RetroBat en Inicio.", parent=self)
            return
        origen = filedialog.askdirectory(parent=self, title="Elige la carpeta del RetroBat anterior "
                                                            "(donde funcionaban los juegos)")
        if not origen:
            return
        origen = Path(origen)
        actual = Path(self.app.raiz.get()).resolve()
        if origen.resolve() == actual and not messagebox.askyesno(
                "Juegos probados", "Elegiste la misma instalación que estás usando. ¿Guardar sus juegos "
                                   "probados de hoy como referencia?", parent=self):
            return
        if gp.leer_referencia(actual) and not messagebox.askyesno(
                "Juegos probados", "Ya hay una referencia guardada. ¿Reemplazarla por la de esta carpeta?",
                parent=self):
            return

        def revisar(raiz):
            raiz = raiz.resolve()

            def leer(informar):
                referencia = gp.crear_referencia(origen, informar)
                gp.guardar_referencia(raiz, referencia)
                return None

            self.app.ejecutar(leer, lambda _: self.actualizar(), "Leyendo los juegos del RetroBat anterior…",
                              con_progreso=True)

        self.app.operar(revisar)

    # --- Vista ------------------------------------------------------------------------------------

    def mostrar_referencia(self):
        ref = self.referencia
        if not ref:
            self.texto_referencia.set(
                "Todavía no hay referencia. Pulsa «Tomar referencia de otro RetroBat…» y elige la carpeta del "
                "RetroBat donde los juegos ya funcionaban (por ejemplo, la copia recuperada). Se guarda dentro "
                "de este RetroBat, así sigue disponible aunque borres la copia antigua.")
            return
        juegos = ref.get("juegos", {})
        jugables = sum(1 for d in juegos.values() if d.get("estado") == gp.JUGABLE)
        fecha = ref.get("fecha", "")[:16].replace("T", " ")
        self.texto_referencia.set(f"Referencia: {ref.get('origen', '')} · tomada el {fecha} · "
                                  f"{len(juegos)} juegos, {jugables} jugables.")

    def llenar_selector(self):
        if self.ver_por.get() == POR_CATEGORIA:
            opciones = sorted({c for f in self.filas for c in f.categorias}, key=str.casefold)
        else:
            opciones = sorted({s for f in self.filas for s in f.sistemas_antes | f.sistemas_ahora})
        self.selector.configure(values=(TODAS, *opciones))
        if self.eleccion.get() not in opciones:
            self.eleccion.set(TODAS)
        self.mostrar()

    def filas_seleccion(self):
        eleccion = self.eleccion.get()
        if eleccion == TODAS:
            return self.filas
        if self.ver_por.get() == POR_CATEGORIA:
            return [f for f in self.filas if eleccion in f.categorias]
        return [f for f in self.filas if eleccion in f.sistemas_antes | f.sistemas_ahora]

    def mostrar(self):
        seleccion = self.filas_seleccion()
        datos = gp.resumen(seleccion)
        self.resumen.set(gp.texto_resumen(datos) if self.filas else "")
        cuentas = {"funcionaban": datos["jugables_antes"], "falta": datos["falta"], "por_probar": datos["por_probar"],
                   "empeoro": datos["empeoro"], "nuevo": datos["nuevo"], "todos": len(seleccion)}
        for clave, texto in VISTAS:
            self.titulos[clave].set(f"{texto} ({cuentas[clave]})")
        vista = self.vista.get()
        texto = self.buscar.get().strip().casefold()
        filas = [f for f in seleccion
                 if (vista == "todos" or (vista == "funcionaban" and f.antes == gp.JUGABLE) or f.grupo == vista)
                 and (not texto or texto in f.nombre.casefold() or texto in f.clave)]
        columna, inverso = self.orden
        filas.sort(key=lambda f: self._valor(f, columna), reverse=inverso)
        self.visibles = filas
        self.tabla.delete(*self.tabla.get_children())
        for fila in filas:
            self.tabla.insert("", "end", values=(fila.nombre, fila.antes, fila.ahora,
                                                 ", ".join(sorted(fila.sistemas_antes)) or "—",
                                                 ", ".join(sorted(fila.sistemas_ahora)) or "—",
                                                 ", ".join(sorted(fila.categorias, key=str.casefold))),
                              tags=(fila.grupo,))

    @staticmethod
    def _valor(fila, columna):
        return {"juego": fila.nombre.casefold(), "antes": fila.antes, "ahora": fila.ahora,
                "sis_antes": ",".join(sorted(fila.sistemas_antes)), "sis_ahora": ",".join(sorted(fila.sistemas_ahora)),
                "categorias": ",".join(sorted(fila.categorias))}[columna]

    def ordenar(self, columna):
        actual, inverso = self.orden
        self.orden = (columna, not inverso if actual == columna else False)
        self.mostrar()

    def guardar_informe(self):
        if not self.visibles:
            messagebox.showinfo("Juegos probados", "No hay juegos en la lista para guardar.", parent=self)
            return
        destino = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                               filetypes=(("Planilla CSV", "*.csv"),),
                                               initialfile="juegos-probados.csv")
        if destino:
            gp.exportar_csv(destino, self.visibles)
            self.app.estado.set(f"Informe guardado en {destino}")
