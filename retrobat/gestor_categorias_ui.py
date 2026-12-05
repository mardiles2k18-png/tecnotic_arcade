"""Sub-pestaña Categorías: elegir qué categorías ve el arcade, sin versiones repetidas."""

import tkinter as tk
from tkinter import messagebox, ttk

from gestor_categorias import analizar, asegurar_menu_principal, en_menu_principal, estado_guardado, guardar

MARCADA, VACIA = "☑", "☐"


class PanelCategorias(ttk.Frame):
    def __init__(self, cuaderno, app):
        super().__init__(cuaderno, padding=8)
        self.app = app
        self.raiz = None
        self.analisis = None
        self.activas = set()
        self.elecciones = {}
        self.filas = {}
        self.detalle = tk.StringVar()
        cuaderno.add(self, text="Categorías")

        ttk.Label(self, wraplength=900, text=(
            "Marca las categorías que quieres ver en el arcade, por ejemplo Fighting o Vertical Arcade. Aparecen en "
            "el menú principal junto a los sistemas, con su nombre de arcade en inglés. Cada "
            "juego aparece una sola vez. «Revisar juegos» tiene en cuenta las pruebas de arranque de esta sesión. "
            "Se prefiere una copia que arrancó y, en caso de empate, la versión de arcade de Mundo o USA.")).pack(fill="x")
        abajo = ttk.Frame(self)
        abajo.pack(side="bottom", fill="x")
        ttk.Label(abajo, textvariable=self.detalle, wraplength=900).pack(fill="x", pady=6)
        botones = ttk.Frame(abajo)
        botones.pack(fill="x")
        self.boton_revisar = ttk.Button(botones, text="Revisar juegos", command=self.revisar)
        self.boton_revisar.pack(side="left", padx=(0, 6))
        self.boton_versiones = ttk.Button(botones, text="Ver versiones…", command=self.ver_versiones)
        self.boton_versiones.pack(side="left", padx=(0, 6))
        self.boton_guardar = ttk.Button(botones, text="Guardar en RetroBat", command=self.guardar)
        self.boton_guardar.pack(side="right")

        tabla = ttk.Frame(self)
        tabla.pack(fill="both", expand=True, pady=(6, 0))
        self.tabla = ttk.Treeview(tabla, columns=("activa", "categoria", "juegos", "descartadas"),
                                  show="headings", selectmode="browse")
        for columna, titulo, ancho, ancla in (("activa", "Activa", 70, "center"), ("categoria", "Categoría", 360, "w"),
                                              ("juegos", "Juegos", 110, "center"),
                                              ("descartadas", "Versiones repetidas que no se muestran", 260, "center")):
            self.tabla.heading(columna, text=titulo)
            self.tabla.column(columna, width=ancho, anchor=ancla, stretch=columna == "categoria")
        barra = ttk.Scrollbar(tabla, orient="vertical", command=self.tabla.yview)
        barra.pack(side="right", fill="y")
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<Button-1>", self.clic)
        self.tabla.bind("<space>", lambda _: self.alternar(self.tabla.focus()))
        self.tabla.bind("<<TreeviewSelect>>", lambda _: self.botones())
        self.limpiar()

    def limpiar(self):
        self.raiz = None
        self.analisis = None
        self.filas.clear()
        self.tabla.delete(*self.tabla.get_children())
        self.detalle.set("Elige la instalación en Inicio y pulsa «Revisar juegos».")
        self.botones()

    def botones(self):
        listo = self.analisis is not None
        self.boton_versiones.state(["!disabled"] if listo and self.tabla.selection() else ["disabled"])
        self.boton_guardar.state(["!disabled"] if listo else ["disabled"])

    def revisar(self):
        def empezar(raiz):
            estado = estado_guardado(raiz)
            self.activas = set(estado["activas"])
            self.elecciones = estado["elecciones"]

            diagnosticos = dict(self.app.diagnosticos_mame)

            def tarea(informar):
                analisis = analizar(raiz, self.elecciones, informar, diagnosticos=diagnosticos)
                try:
                    # Las categorías guardadas con el Gestor 52 quedaban dentro de «Colecciones».
                    corregido = asegurar_menu_principal(raiz)
                    menu = en_menu_principal(raiz)
                except Exception:  # paso opcional: un es_settings.cfg dañado no debe frenar la revisión
                    corregido, menu = False, None
                return analisis, corregido, menu

            def mostrar(resultado):
                analisis, corregido, menu = resultado
                self.raiz, self.analisis = raiz, analisis
                self.pintar()
                if corregido:
                    self.app.estado.set("Listo: las categorías ahora salen en el menú principal, junto a los "
                                        "sistemas. Abre RetroBat para verlas.")
                elif menu is False and self.activas:
                    self.app.estado.set("RetroBat está abierto: ciérralo y pulsa «Revisar juegos» para que las "
                                        "categorías salgan en el menú principal.")

            self.app.ejecutar(tarea, mostrar, "Leyendo las fichas y las listas de estilos…", con_progreso=True)
        self.app.operar(empezar)

    def pintar(self):
        seleccion = self.filas.get(self.tabla.focus())
        self.filas.clear()
        self.tabla.delete(*self.tabla.get_children())
        for categoria in self.analisis.categorias:
            if not categoria.grupos and categoria.clave not in self.activas:
                continue
            fila = self.tabla.insert("", "end", values=(
                MARCADA if categoria.clave in self.activas else VACIA,
                f"{categoria.nombre} ({categoria.ayuda})" if categoria.ayuda and categoria.ayuda != categoria.nombre
                else categoria.nombre,
                len(categoria.grupos), categoria.descartadas or "—"))
            self.filas[fila] = categoria
            if seleccion is not None and seleccion.clave == categoria.clave:
                self.tabla.selection_set(fila)
                self.tabla.focus(fila)
        vacias = sum(1 for c in self.analisis.categorias if not c.grupos)
        texto = f"{self.analisis.total} juegos revisados."
        if vacias:
            texto += f" No se muestran {vacias} categoría(s) sin juegos."
        if self.analisis.sin_genero:
            texto += (f" Ojo: {self.analisis.sin_genero} juegos no tienen estilo en sus fichas y no entran en "
                      "ninguna categoría (salvo Vertical Arcade). Descarga sus fichas en RetroBat con el Scraper "
                      "y vuelve a revisar.")
        self.detalle.set(texto)
        self.botones()

    def clic(self, evento):
        if self.tabla.identify_region(evento.x, evento.y) == "cell" and self.tabla.identify_column(evento.x) == "#1":
            self.alternar(self.tabla.identify_row(evento.y))

    def alternar(self, fila):
        categoria = self.filas.get(fila)
        if categoria is None:
            return
        self.activas ^= {categoria.clave}
        self.tabla.set(fila, "activa", MARCADA if categoria.clave in self.activas else VACIA)

    def guardar(self):
        if self.analisis is None or self.app.ocupado:
            return
        nombres = [c.nombre for c in self.analisis.categorias if c.clave in self.activas]
        if not messagebox.askyesno("Categorías", (
                "¿Guardar estas categorías en RetroBat?\n\n" + ("\n".join(f"• {n}" for n in nombres) or "(ninguna)")
                + "\n\nRetroBat debe estar cerrado. Las categorías automáticas de RetroBat equivalentes se "
                  "apagan para que no se vean juegos repetidos."), parent=self):
            return
        raiz, analisis, activas, elecciones = self.raiz, self.analisis, set(self.activas), dict(self.elecciones)
        try:
            cambio = self.app.raiz_retrobat() != raiz
        except ValueError:
            cambio = True
        if cambio:
            messagebox.showerror("Categorías", "La instalación seleccionada cambió. Vuelve a revisar los juegos.",
                                 parent=self)
            return

        def tarea():
            return guardar(raiz, analisis, activas, elecciones)

        def terminar(resultado):
            escritas, retiradas = resultado
            mensaje = f"Categorías guardadas: {', '.join(escritas) or 'ninguna'}."
            if retiradas:
                mensaje += f" Retiradas (con respaldo): {', '.join(retiradas)}."
            self.app.estado.set(mensaje + " Abre RetroBat para verlas.")

        self.app.ejecutar(tarea, terminar, "Guardando las categorías…")

    def ver_versiones(self):
        categoria = self.filas.get(self.tabla.focus())
        if categoria is None:
            return
        ventana = tk.Toplevel(self)
        ventana.title(f"Versiones · {categoria.nombre}")
        ventana.transient(self.winfo_toplevel())
        ventana.geometry("900x520")
        cuerpo = ttk.Frame(ventana, padding=12)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, wraplength=860, text=(
            "Cada juego muestra sus versiones; la marcada con ✔ es la que se verá en la categoría. Haz doble "
            "clic en otra versión para usarla. Tu elección se recuerda al guardar.")).pack(fill="x")
        solo_repetidos = tk.BooleanVar(value=True)
        arbol = ttk.Treeview(cuerpo, columns=("version", "sistema", "arranque"), show="tree headings")
        arbol.heading("#0", text="Juego")
        arbol.heading("version", text="Versión")
        arbol.heading("sistema", text="Sistema")
        arbol.heading("arranque", text="Última prueba")
        arbol.column("#0", width=225)
        arbol.column("arranque", width=150)
        arbol.column("version", width=380)
        arbol.column("sistema", width=120, anchor="center")
        filas = {}

        def llenar():
            filas.clear()
            arbol.delete(*arbol.get_children())
            for grupo in categoria.grupos:
                if solo_repetidos.get() and len(grupo.versiones) < 2:
                    continue
                padre = arbol.insert("", "end", text=grupo.titulo,
                                     values=(f"{len(grupo.versiones)} versiones", ""))
                for version in grupo.versiones:
                    marca = "✔ " if version is grupo.elegido else "    "
                    hijo = arbol.insert(padre, "end", text="",
                                        values=(marca + version.nombre, version.sistema, {
                                            "arranca": "Arranque comprobado", "falla": "Falla al iniciar",
                                            "verificado": "Archivos verificados",
                                        }.get(version.arranque, "Sin probar")))
                    filas[hijo] = (grupo, version)

        def elegir(_):
            par = filas.get(arbol.focus())
            if par is None:
                return
            grupo, version = par
            if version.prioridad_arranque > min(v.prioridad_arranque for v in grupo.versiones):
                messagebox.showinfo("Versiones", "Hay otra copia con mejor resultado de arranque. "
                                    "Repite las pruebas y vuelve a revisar los juegos para actualizar la selección.",
                                    parent=ventana)
                return
            grupo.elegido = version
            self.elecciones[grupo.clave] = version.clave
            for otra in self.analisis.categorias:  # el mismo juego puede estar en varias categorías
                for g in otra.grupos:
                    if g.clave == grupo.clave:
                        g.elegido = next((v for v in g.versiones if v.clave == version.clave), g.elegido)
            llenar()
            for fila in arbol.get_children():
                if arbol.item(fila, "text") == grupo.titulo:
                    arbol.item(fila, open=True)
            self.app.estado.set(f"{grupo.titulo}: se usará la versión de {version.sistema}. Pulsa «Guardar en RetroBat».")

        ttk.Checkbutton(cuerpo, text="Mostrar solo juegos con varias versiones", variable=solo_repetidos,
                        command=llenar).pack(anchor="w", pady=6)
        arbol.pack(fill="both", expand=True)
        arbol.bind("<Double-1>", elegir)
        ttk.Button(cuerpo, text="Cerrar", command=ventana.destroy).pack(anchor="e", pady=(8, 0))
        llenar()
