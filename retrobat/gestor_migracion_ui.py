"""Interfaz para comparar y migrar bibliotecas de RetroBat."""

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gestor_migracion import SIN_CATEGORIA, aplicar_migracion, carpeta_migraciones, comparar_instalaciones, preparar_migracion


ESTADOS_SISTEMA = {
    "faltante": "Falta en destino",
    "diferente": "Con diferencias",
    "igual": "Igual",
    "solo_destino": "Solo en destino",
    "no_compatible": "No disponible en destino",
}
ESTADOS_JUEGO = {
    "faltante": "Falta en destino",
    "incompleto": "Faltan discos o pistas",
    "conflicto": "Archivos distintos",
    "recursos": "Faltan ficha o medios",
    "no_compatible": "Requiere revisión",
    "no_disponible": "Sistema no disponible",
    "igual": "Igual",
    "solo_destino": "Solo en destino",
}
MIGRABLES = {"faltante", "incompleto", "recursos"}


def _tamano(bytes_totales):
    valor = float(bytes_totales)
    for unidad in ("B", "KiB", "MiB", "GiB"):
        if valor < 1024 or unidad == "GiB":
            return f"{valor:,.1f} {unidad}"
        valor /= 1024


def _tabla(padre, columnas, *, arbol=None):
    marco = ttk.Frame(padre)
    marco.pack(fill="both", expand=True)
    tabla = ttk.Treeview(marco, columns=tuple(columna[0] for columna in columnas),
                         show="tree headings" if arbol else "headings", height=8)
    if arbol:
        tabla.heading("#0", text=arbol)
        tabla.column("#0", width=215, minwidth=155, stretch=True)
    for clave, titulo, ancho, expandir in columnas:
        tabla.heading(clave, text=titulo)
        tabla.column(clave, width=ancho, minwidth=ancho, stretch=expandir,
                     anchor="w" if expandir else "center")
    barra = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
    barra.pack(side="right", fill="y")
    tabla.configure(yscrollcommand=barra.set, selectmode="browse")
    tabla.pack(side="left", fill="both", expand=True)
    return tabla


class PanelMigracion(ttk.Frame):
    def __init__(self, padre, app):
        super().__init__(padre, padding=16)
        self.app = app
        self.origen = tk.StringVar(master=self)
        self.destino = tk.StringVar(master=self)
        self.incluir_bios = tk.BooleanVar(master=self)
        self.texto_bios = tk.StringVar(master=self)
        self.detalle = tk.StringVar(master=self)
        self.detalle_juegos = tk.StringVar(master=self)
        self.comparacion = None
        self.sistemas = {}
        self.juegos = {}
        self.categorias = {}
        self.migrables = set()
        self.sistema_mostrado = None
        self.marcados = {}
        self.reemplazos = set()
        self.generacion = 0
        self.destino_manual = False
        self.detener = threading.Event()

        ubicaciones = ttk.Frame(self)
        ubicaciones.pack(fill="x")
        ubicaciones.columnconfigure(1, weight=1)
        for fila, etiqueta, variable in ((0, "RetroBat o carpeta de juegos de origen", self.origen), (1, "RetroBat o carpeta de respaldo de destino", self.destino)):
            ttk.Label(ubicaciones, text=etiqueta).grid(row=fila, column=0, sticky="w", pady=3)
            ttk.Entry(ubicaciones, textvariable=variable, state="readonly").grid(
                row=fila, column=1, sticky="ew", padx=10, pady=3,
            )
            ttk.Button(ubicaciones, text="Elegir carpeta…", command=lambda v=variable: self.elegir(v)).grid(
                row=fila, column=2, sticky="ew", pady=3,
            )

        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=(8, 10))
        ttk.Button(acciones, text="Verificar migración", command=self.comparar).pack(side="left")
        self.boton_faltantes = ttk.Button(acciones, text="Marcar sistemas con faltantes", command=self.marcar_faltantes)
        self.boton_faltantes.pack(side="left", padx=8)
        self.boton_limpiar = ttk.Button(acciones, text="Quitar marcas", command=self.quitar_marcas)
        self.boton_limpiar.pack(side="left")

        self.boton_bios = ttk.Checkbutton(self, textvariable=self.texto_bios, variable=self.incluir_bios,
                                         command=self.actualizar_controles)
        self.boton_bios.pack(anchor="w", pady=(0, 8))

        paneles = ttk.Panedwindow(self, orient="horizontal")
        paneles.pack(fill="both", expand=True)
        panel_sistemas = ttk.Labelframe(paneles, text="Sistemas", padding=8)
        panel_juegos = ttk.Labelframe(paneles, text="Categorías y juegos del sistema", padding=8)
        paneles.add(panel_sistemas, weight=2)
        paneles.add(panel_juegos, weight=3)
        self.tabla_sistemas = _tabla(panel_sistemas, (
            ("migrar", "Migrar", 48, False),
            ("nombre", "Sistema", 114, True),
            ("estado", "Estado", 110, False),
            ("origen", "Origen", 53, False),
            ("destino", "Destino", 53, False),
            ("faltan", "Faltan", 49, False),
        ))
        self.boton_todos = ttk.Button(panel_juegos, text="Seleccionar todos los juegos", command=self.alternar_todos)
        self.boton_todos.pack(anchor="w", pady=(0, 4))
        self.tabla_juegos = _tabla(panel_juegos, (
            ("migrar", "Migrar", 48, False),
            ("estado", "Estado", 145, False),
        ), arbol="Categoría / Juego")
        self.tabla_sistemas.bind("<<TreeviewSelect>>", self.mostrar_juegos)
        self.tabla_juegos.bind("<<TreeviewSelect>>", self.actualizar_controles)
        for tabla, accion in ((self.tabla_sistemas, self.alternar_sistema),
                              (self.tabla_juegos, self.alternar_fila_juegos)):
            tabla.bind("<ButtonRelease-1>", lambda evento, a=accion: self.marcar_con_clic(evento, a))
            tabla.bind("<space>", lambda evento, a=accion: self.marcar_con_tecla(evento, a))

        ttk.Label(panel_juegos, textvariable=self.detalle_juegos, wraplength=450).pack(
            fill="x", pady=(8, 4),
        )
        self.boton_reemplazar = ttk.Button(
            panel_juegos, text="Reemplazar juego con respaldo…", command=self.reemplazar_juego,
        )
        self.boton_reemplazar.pack(anchor="w")

        pie = ttk.Frame(self)
        pie.pack(fill="x", pady=(10, 0))
        self.boton_preparar = ttk.Button(pie, text="Revisar migración…", command=self.preparar)
        self.boton_preparar.pack(side="right", padx=(10, 0))
        self.boton_detener = ttk.Button(pie, text="Detener copia", command=self.pedir_detencion, state="disabled")
        self.boton_detener.pack(side="right", padx=(10, 0))
        self.boton_bitacoras = ttk.Button(pie, text="Ver bitácoras", command=self.abrir_bitacoras)
        self.boton_bitacoras.pack(side="right", padx=(10, 0))
        ttk.Label(pie, textvariable=self.detalle, wraplength=650).pack(side="left", fill="x", expand=True)
        self.limpiar()

    def limpiar(self):
        if not self.destino_manual:
            self.destino.set(self.app.raiz.get())
        self.invalidar()

    def invalidar(self):
        self.generacion += 1
        self.comparacion = None
        self.sistema_mostrado = None
        self.sistemas.clear()
        self.juegos.clear()
        self.categorias.clear()
        self.migrables.clear()
        self.marcados.clear()
        self.reemplazos.clear()
        self.incluir_bios.set(False)
        self.texto_bios.set("Incluir todas las BIOS faltantes")
        self.tabla_sistemas.delete(*self.tabla_sistemas.get_children())
        self.tabla_juegos.delete(*self.tabla_juegos.get_children())
        self.detalle_juegos.set("")
        self.detalle.set("Elige carpetas de origen y destino. Pueden ser instalaciones de RetroBat, juegos o respaldos.")
        self.actualizar_controles()

    def elegir(self, variable):
        if self.app.ocupado:
            return
        titulo = ("RetroBat, carpeta de juegos o respaldo de origen" if variable is self.origen
                  else "RetroBat de destino o carpeta de respaldo")
        ruta = filedialog.askdirectory(title=titulo, initialdir=variable.get() or None,
                                       mustexist=variable is self.origen, parent=self)
        if ruta:
            variable.set(ruta)
            if variable is self.destino:
                self.destino_manual = True
            self.invalidar()

    def comparar(self):
        if self.app.ocupado:
            return
        if not self.origen.get() or not self.destino.get():
            messagebox.showinfo("Migrar RetroBat", "Elige las carpetas de origen y destino.", parent=self)
            return
        origen, destino = Path(self.origen.get()), Path(self.destino.get())
        referencia = Path(self.app.raiz.get()) if self.app.raiz.get() else None
        self.invalidar()
        generacion = self.generacion

        def mostrar(comparacion):
            if generacion != self.generacion:
                return
            self.comparacion = comparacion
            self.texto_bios.set(f"Incluir todas las BIOS faltantes ({comparacion.bios_compartidas_pendientes})")
            for indice, sistema in enumerate(comparacion.sistemas):
                fila = str(indice)
                self.sistemas[fila] = sistema
                self.tabla_sistemas.insert("", "end", iid=fila, values=(
                    "☐" if self.puede_migrar(sistema) else "",
                    sistema.nombre,
                    ESTADOS_SISTEMA[sistema.estado],
                    *sistema.conteo,
                ))
            if self.sistemas:
                primera = next(iter(self.sistemas))
                self.tabla_sistemas.selection_set(primera)
                self.tabla_sistemas.focus(primera)
                self.mostrar_juegos()
            self.actualizar_marcas()
            if comparacion.avisos:
                self.app.informe("Avisos de la comparación", comparacion.avisos)

        self.app.ejecutar(
            lambda informar: comparar_instalaciones(origen, destino, informar, referencia=referencia, clasificar=True),
            mostrar, "Verificando la migración…", con_progreso=True,
        )

    @staticmethod
    def puede_migrar(sistema):
        return sistema.estado in {"faltante", "diferente"}

    @staticmethod
    def seleccion(tabla):
        filas = tabla.selection()
        return filas[0] if filas else None

    def sistema_actual(self):
        return self.sistemas.get(self.seleccion(self.tabla_sistemas))

    def mostrar_juegos(self, _=None):
        sistema = self.sistema_actual()
        if sistema is self.sistema_mostrado:
            seleccion = self.seleccion_juegos(sistema) if sistema else set()
            for fila, claves in self.categorias.items():
                disponibles = claves & self.migrables
                elegidos = claves & seleccion
                marca = ("◩" if disponibles - elegidos else "☑") if elegidos else ("☐" if disponibles else "")
                self.tabla_juegos.set(fila, "migrar", marca)
            for fila, juego in self.juegos.items():
                self.tabla_juegos.set(fila, "migrar", self.marca_juego(sistema, juego))
                self.tabla_juegos.set(fila, "estado", self.estado_juego(sistema, juego))
            self.actualizar_controles()
            return
        self.sistema_mostrado = sistema
        self.juegos.clear()
        self.categorias.clear()
        self.migrables = {j.clave for j in sistema.juegos if j.estado in MIGRABLES} if sistema else set()
        self.tabla_juegos.delete(*self.tabla_juegos.get_children())
        if sistema is not None:
            for nombre, juegos in sorted(sistema.categorias.items(), key=lambda grupo: (grupo[0] == SIN_CATEGORIA,
                                                                                       grupo[0].casefold())):
                categoria = self.tabla_juegos.insert("", "end", text=f"{nombre} ({len(juegos)})")
                self.categorias[categoria] = {juego.clave for juego in juegos}
                for juego in juegos:
                    fila = self.tabla_juegos.insert(categoria, "end", text=juego.nombre)
                    self.juegos[fila] = juego
            detalle = (f"Abre una categoría para elegir juegos. BIOS pendientes: {sistema.bios_pendientes}. "
                       "Se incluyen imágenes y vídeos asociados.")
            if not self.comparacion.origen_retrobat and sistema.carpeta_origen and sistema._destino:
                destino = sistema._destino.carpeta.relative_to(self.comparacion.destino)
                detalle = f"{sistema.carpeta_origen.name} → {sistema.nombre} ({destino})\n{detalle}"
            self.detalle_juegos.set(detalle)
        else:
            self.detalle_juegos.set("")
        self.mostrar_juegos()

    def estado_juego(self, sistema, juego):
        if (sistema.clave, juego.clave) in self.reemplazos:
            return "Reemplazar con respaldo"
        return ESTADOS_JUEGO[juego.estado]

    def marca_juego(self, sistema, juego):
        if not self.puede_migrar(sistema) or juego.estado not in MIGRABLES | {"conflicto"}:
            return ""
        seleccion = self.marcados.get(sistema.clave, set())
        marcado = (sistema.clave, juego.clave) in self.reemplazos if juego.estado == "conflicto" else (
            seleccion is None or juego.clave in seleccion
        )
        return "☑" if marcado else "☐"

    def marcar_con_clic(self, evento, accion):
        tabla = evento.widget
        if tabla.identify_region(evento.x, evento.y) == "cell" and tabla.identify_column(evento.x) == "#1":
            fila = tabla.identify_row(evento.y)
            if fila:
                accion(fila)

    def marcar_con_tecla(self, evento, accion):
        fila = self.seleccion(evento.widget)
        if fila is not None:
            accion(fila)
        return "break"

    def alternar_sistema(self, fila):
        sistema = self.sistemas[fila]
        if self.app.ocupado or not self.puede_migrar(sistema):
            return
        if sistema.clave in self.marcados:
            del self.marcados[sistema.clave]
            self.reemplazos = {par for par in self.reemplazos if par[0] != sistema.clave}
        else:
            self.marcados[sistema.clave] = None
        self.actualizar_marcas()

    def marcar_faltantes(self):
        if not self.app.ocupado:
            self.marcados.update({sistema.clave: None for sistema in self.sistemas.values()
                                  if sistema.tiene_faltantes})
            self.actualizar_marcas()

    def quitar_marcas(self):
        if not self.app.ocupado:
            self.marcados.clear()
            self.reemplazos.clear()
            self.actualizar_marcas()

    def alternar_todos(self):
        sistema = self.sistema_actual()
        if self.app.ocupado or sistema is None or not self.puede_migrar(sistema):
            return
        disponibles = {j.clave for j in sistema.juegos if j.estado in MIGRABLES}
        seleccion = self.seleccion_juegos(sistema)
        if disponibles <= seleccion:
            self.reemplazos = {par for par in self.reemplazos if par[0] != sistema.clave}
            seleccion.clear()
        else:
            seleccion.update(disponibles)
        self.guardar_seleccion(sistema, seleccion)

    def alternar_fila_juegos(self, fila):
        if fila not in self.categorias:
            self.alternar_juego(fila)
            return
        sistema = self.sistema_actual()
        if self.app.ocupado or sistema is None or not self.puede_migrar(sistema):
            return
        claves = self.categorias[fila]
        disponibles = claves & self.migrables
        seleccion = self.seleccion_juegos(sistema)
        if disponibles - seleccion:
            seleccion.update(disponibles)
        elif claves & seleccion:
            self.reemplazos.difference_update((sistema.clave, clave) for clave in claves)
            seleccion.difference_update(claves)
        else:
            return
        self.guardar_seleccion(sistema, seleccion)

    def alternar_juego(self, fila):
        if self.app.ocupado:
            return
        sistema = self.sistema_actual()
        juego = self.juegos.get(fila)
        if sistema is None or juego is None or not self.puede_migrar(sistema):
            return
        if juego.estado == "conflicto":
            self.reemplazar_juego(juego)
        elif juego.estado in MIGRABLES:
            seleccion = self.seleccion_juegos(sistema)
            if juego.clave in seleccion:
                seleccion.remove(juego.clave)
            else:
                seleccion.add(juego.clave)
            self.guardar_seleccion(sistema, seleccion)

    def seleccion_juegos(self, sistema):
        seleccion = self.marcados.get(sistema.clave, set())
        if seleccion is None:
            return {juego.clave for juego in sistema.juegos if juego.estado in MIGRABLES} | {
                clave for sistema_clave, clave in self.reemplazos if sistema_clave == sistema.clave
            }
        return seleccion.copy()

    def guardar_seleccion(self, sistema, seleccion):
        if seleccion:
            self.marcados[sistema.clave] = seleccion
        else:
            self.marcados.pop(sistema.clave, None)
        self.actualizar_marcas()

    def reemplazar_juego(self, juego=None):
        if self.app.ocupado:
            return
        sistema = self.sistema_actual()
        juego = juego or self.juegos.get(self.seleccion(self.tabla_juegos))
        if sistema is None or juego is None or juego.estado != "conflicto" or not self.puede_migrar(sistema):
            return
        par = (sistema.clave, juego.clave)
        seleccion = self.seleccion_juegos(sistema)
        if par in self.reemplazos:
            self.reemplazos.remove(par)
            seleccion.discard(juego.clave)
        else:
            if not messagebox.askyesno(
                "Reemplazar juego", f"¿Copiar «{juego.nombre}» del origen y guardar un respaldo "
                "de la copia del destino?", parent=self,
            ):
                return
            self.reemplazos.add(par)
            seleccion.add(juego.clave)
        if sistema.clave in self.marcados and self.marcados[sistema.clave] is None:
            self.actualizar_marcas()
        else:
            self.guardar_seleccion(sistema, seleccion)

    def actualizar_marcas(self):
        for fila, sistema in self.sistemas.items():
            marca = ""
            if self.puede_migrar(sistema):
                marca = "☐"
                if sistema.clave in self.marcados:
                    marca = "☑" if self.marcados[sistema.clave] is None else "◩"
            self.tabla_sistemas.set(fila, "migrar", marca)
        self.mostrar_juegos()
        if self.comparacion is not None:
            if not self.sistemas:
                mensaje = "No se encontraron sistemas con juegos."
            else:
                mensaje = (f"{len(self.sistemas)} sistemas comparados · {len(self.marcados)} marcados. "
                           "Los juegos se comparan por ruta relativa y contenido.")
            if self.comparacion.avisos:
                mensaje += f" · {len(self.comparacion.avisos)} avisos."
            origen = "RetroBat" if self.comparacion.origen_retrobat else "Juegos o respaldo"
            destino = "Respaldo" if self.comparacion.carpeta_respaldo else "RetroBat"
            mensaje += f" · {origen} → {destino}."
            self.detalle.set(mensaje)

    def actualizar_controles(self, _=None):
        sistema = self.sistema_actual()
        juego = self.juegos.get(self.seleccion(self.tabla_juegos))
        conflicto = sistema is not None and self.puede_migrar(sistema) and juego and juego.estado == "conflicto"
        if conflicto and (sistema.clave, juego.clave) in self.reemplazos:
            self.boton_reemplazar.configure(text="Conservar juego del destino")
        else:
            self.boton_reemplazar.configure(text="Reemplazar juego con respaldo…")
        disponibles = {j.clave for j in sistema.juegos if j.estado in MIGRABLES} if sistema else set()
        todos = disponibles and disponibles <= self.seleccion_juegos(sistema)
        self.boton_todos.configure(text="Desmarcar todos los juegos" if todos else "Seleccionar todos los juegos")
        hay_bios = self.comparacion is not None and self.comparacion.bios_compartidas_pendientes
        for boton, habilitado in (
            (self.boton_todos, disponibles and self.puede_migrar(sistema)),
            (self.boton_preparar, self.marcados or (hay_bios and self.incluir_bios.get())),
            (self.boton_limpiar, self.marcados),
            (self.boton_faltantes, any(s.tiene_faltantes for s in self.sistemas.values())),
            (self.boton_bios, hay_bios),
            (self.boton_reemplazar, conflicto),
        ):
            boton.state(["!disabled"] if habilitado else ["disabled"])

    def preparar(self):
        if self.app.ocupado or self.comparacion is None or (not self.marcados and not self.incluir_bios.get()):
            return
        comparacion = self.comparacion
        seleccion = {clave: None if juegos is None else juegos.copy() for clave, juegos in self.marcados.items()}
        reemplazos = frozenset(self.reemplazos)
        incluir_bios = self.incluir_bios.get()
        generacion = self.generacion

        def revisar(plan):
            if self.generacion == generacion:
                self.revisar(plan, comparacion, seleccion, reemplazos)

        self.app.ejecutar(
            lambda: preparar_migracion(comparacion, seleccion, reemplazos, incluir_bios_compartidas=incluir_bios),
            revisar, "Preparando la migración…",
        )

    def revisar(self, plan, comparacion, seleccion, reemplazos):
        if not plan.archivos and not plan.catalogos:
            mensaje = ["No hay archivos pendientes en esta selección.", *plan.avisos]
            self.app.informe("Revisar migración", mensaje)
            return
        ventana = tk.Toplevel(self)
        ventana.title("Revisar migración")
        ventana.transient(self.winfo_toplevel())
        ventana.grab_set()
        marco = ttk.Frame(ventana, padding=12)
        marco.pack(fill="both", expand=True)
        texto = tk.Text(marco, width=90, height=16, wrap="word")
        barra = ttk.Scrollbar(marco, orient="vertical", command=texto.yview)
        texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        texto.pack(fill="both", expand=True)
        lineas = [
            f"Origen: {comparacion.origen}",
            f"{'Carpeta de respaldo' if comparacion.carpeta_respaldo else 'RetroBat de destino'}: {comparacion.destino}",
            "",
            f"Copiar {_tamano(plan.bytes_totales)} · Espacio disponible: {_tamano(plan.espacio_disponible)}",
            f"{len(plan.archivos)} archivos y {len(plan.catalogos)} catálogos de fichas.",
        ]
        for sistema in self.sistemas.values():
            if sistema.clave in seleccion:
                juegos = seleccion[sistema.clave]
                detalle = "todos los juegos pendientes" if juegos is None else f"{len(juegos)} juegos"
                lineas.append(f"• {sistema.nombre} · {detalle}")
        if reemplazos:
            lineas.append(f"\nJuegos que autorizaste reemplazar con respaldo: {len(reemplazos)}.")
        if plan.avisos:
            lineas.extend(("", "Avisos:", *plan.avisos))
        lineas.extend(("", "Cierra RetroBat antes de iniciar la copia."))
        if plan.bytes_totales > plan.espacio_disponible:
            lineas.append("Falta espacio en el destino para esta selección.")
        texto.insert("1.0", "\n".join(lineas))
        texto.configure(state="disabled")
        acciones = ttk.Frame(ventana, padding=(12, 0, 12, 12))
        acciones.pack(fill="x")
        ttk.Button(acciones, text="Volver", command=ventana.destroy).pack(side="left")
        copiar = ttk.Button(acciones, text="Copiar solo los faltantes" if not reemplazos else "Confirmar migración",
                            command=lambda: self.aplicar(ventana, plan))
        copiar.pack(side="right")
        if plan.bytes_totales > plan.espacio_disponible:
            copiar.state(["disabled"])
        ventana.bind("<Escape>", lambda _: ventana.destroy())

    def pedir_detencion(self):
        if not self.detener.is_set() and messagebox.askyesno(
            "Detener copia", "¿Detener la copia? Lo que ya se copió se conserva y podrás retomar "
            "más tarde con «Verificar migración».", parent=self,
        ):
            self.detener.set()
            self.boton_detener.state(["disabled"])
            self.detalle.set("Deteniendo la copia…")

    def abrir_bitacoras(self):
        destino = self.destino.get()
        try:
            carpeta = carpeta_migraciones(Path(destino).resolve()) if destino else None
        except ValueError:
            carpeta = None
        if carpeta is None or not carpeta.is_dir():
            messagebox.showinfo("Bitácoras de migración", "Todavía no hay bitácoras en este destino.", parent=self)
            return
        self.app.abrir_ruta(carpeta)

    def aplicar(self, ventana, plan):
        if self.app.ocupado:
            return
        ventana.destroy()
        self.invalidar()
        self.detener.clear()
        self.boton_detener.state(["!disabled"])

        def fin_de_copia():
            self.boton_detener.state(["disabled"])

        def terminado(resultado):
            fin_de_copia()
            self.app.actualizar_despues_de_migrar(plan.destino)
            self.informar_resultado(plan, resultado)

        self.app.ejecutar(
            lambda informar: aplicar_migracion(plan, informar, detener=self.detener.is_set),
            terminado, "Migrando sistemas de RetroBat…", con_progreso=True, al_fallar=fin_de_copia,
        )

    def informar_resultado(self, plan, resultado):
        total = len(plan.archivos)
        if resultado.detenida == "usuario":
            titulo = "Migración detenida"
        elif resultado.detenida == "errores":
            titulo = "Migración interrumpida"
        elif resultado.fallos:
            titulo = "Migración terminada con errores"
        else:
            titulo = "Migración completada"
        resumen = (f"{titulo} · {resultado.archivos} de {total} archivos copiados · "
                   f"{len(resultado.fallos)} con error · {resultado.pendientes} pendientes.")
        self.app.estado.set(resumen)
        self.detalle.set(resumen + " Pulsa «Verificar migración» para ver el estado actualizado.")
        if not resultado.fallos and resultado.detenida is None and not resultado.respaldo:
            return
        lineas = [resumen, ""]
        if resultado.detenida == "errores":
            lineas.append("La copia se detuvo sola porque el disco se llenó, se desconectó o fallaron "
                          "muchos archivos seguidos. Revisa el disco antes de retomar.")
        if resultado.detenida or resultado.fallos:
            lineas += [
                "Cómo retomar:",
                "1. Pulsa «Verificar migración».",
                "2. Marca los mismos sistemas y pulsa «Revisar migración…».",
                "Solo se copiará lo que falta. Lo que ya se copió no se vuelve a copiar ni se sobrescribe.",
                "",
            ]
        if resultado.bitacora:
            lineas += [f"Bitácora con cada archivo copiado y cada error: {resultado.bitacora}", ""]
        if resultado.respaldo:
            lineas += [f"Respaldo de los archivos reemplazados: {resultado.respaldo}", ""]
        if resultado.fallos:
            lineas.append("Archivos con error:")
            for fallo in resultado.fallos[:300]:
                try:
                    nombre = fallo.archivo.relative_to(plan.destino).as_posix()
                except ValueError:
                    nombre = str(fallo.archivo)
                lineas.append(f"• {nombre}\n    {fallo.motivo}")
            if len(resultado.fallos) > 300:
                lineas.append(f"… y {len(resultado.fallos) - 300} más en la bitácora.")
        enlaces = [("Abrir bitácora", str(resultado.bitacora))] if resultado.bitacora else []
        self.app.informe(titulo, lineas, enlaces)
