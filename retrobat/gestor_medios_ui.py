"""Intros y música de RetroBat: ver lo instalado, importar carpetas, activar y retirar."""

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gestor_medios import (MUSICA, VIDEO, carpeta, importar, intro_al_azar, leer_intro, listar,
                           planear_importacion, retirar, sin_intro, usar_intro)

FORMATOS = {VIDEO: [("Video MP4", "*.mp4")],
            MUSICA: [("Música", "*.ogg *.mp3 *.wav *.flac *.aif *.aiff *.m4a *.aac *.wma *.opus *.webm")]}
ESTADOS = {"nuevo": "Se copiará", "renombrado": "Se copiará con otro nombre", "igual": "Ya está, se salta",
           "sin_complemento": "Falta el complemento FFmpeg"}
CONVERSION = {"nuevo": "Se convertirá a OGG", "renombrado": "Se convertirá a OGG con otro nombre"}


def que_pasara(elemento):
    if elemento.convertir and elemento.estado in CONVERSION:
        return CONVERSION[elemento.estado]
    return ESTADOS[elemento.estado]


def segundos(milisegundos):
    return "—" if milisegundos is None else f"{milisegundos / 1000:.1f} s"


def tamano(bytes_):
    return f"{bytes_ / 1024**2:.1f} MB" if bytes_ >= 1024**2 else f"{max(1, bytes_ // 1024)} KB"


class ListaMedios(ttk.Frame):
    """Una lista (intros o música) con sus botones, al estilo de la lista de temas."""

    def __init__(self, padre, panel, tipo):
        super().__init__(padre, padding=8)
        self.panel = panel
        self.app = panel.app
        self.tipo = tipo
        self.medios = {}
        self.detalle = tk.StringVar()
        es_video = tipo == VIDEO

        columnas = ("nombre", "duracion", "tamano", "estado") if es_video else ("nombre", "tamano")
        tabla = ttk.Frame(self)
        tabla.pack(fill="both", expand=True)
        self.tabla = ttk.Treeview(tabla, columns=columnas, show="headings",
                                  selectmode="browse" if es_video else "extended", height=8)
        for columna, titulo, ancho in (("nombre", "Archivo", 360), ("duracion", "Duración", 90),
                                       ("tamano", "Tamaño", 90), ("estado", "Estado", 110)):
            if columna in columnas:
                self.tabla.heading(columna, text=titulo)
                self.tabla.column(columna, width=ancho, stretch=columna == "nombre")
        barra = ttk.Scrollbar(tabla, orient="vertical", command=self.tabla.yview)
        barra.pack(side="right", fill="y")
        self.tabla.configure(yscrollcommand=barra.set)
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", self.seleccionar)
        self.tabla.bind("<Double-1>", lambda _: self.abrir())

        abajo = ttk.Frame(self)
        abajo.pack(side="bottom", fill="x", before=tabla)
        ttk.Label(abajo, textvariable=self.detalle, wraplength=680).pack(fill="x", pady=6)
        fila = ttk.Frame(abajo)
        fila.pack(fill="x")
        self.botones_seleccion = []
        ttk.Button(fila, text="Importar carpeta…", command=self.importar_carpeta).pack(side="left", padx=(0, 6))
        ttk.Button(fila, text="Importar archivos…", command=self.importar_archivos).pack(side="left", padx=(0, 6))
        boton = ttk.Button(fila, text="Ver" if es_video else "Escuchar", command=self.abrir)
        boton.pack(side="left", padx=(0, 6))
        self.botones_seleccion.append(boton)
        boton = ttk.Button(fila, text="Quitar…", command=self.quitar)
        boton.pack(side="left", padx=(0, 6))
        self.botones_seleccion.append(boton)
        ttk.Button(fila, text="Abrir carpeta", command=self.abrir_carpeta).pack(side="right")

        if es_video:
            intro = ttk.Frame(abajo)
            intro.pack(fill="x", pady=(8, 0))
            ttk.Label(intro, text="Al encender RetroBat:").pack(side="left", padx=(0, 8))
            self.boton_usar = ttk.Button(intro, text="Usar esta intro", command=self.usar)
            self.boton_usar.pack(side="left", padx=(0, 6))
            self.botones_seleccion.append(self.boton_usar)
            ttk.Button(intro, text="Intro al azar", command=self.al_azar).pack(side="left", padx=(0, 6))
            ttk.Button(intro, text="Sin intro", command=self.apagar).pack(side="left", padx=(0, 6))
            ttk.Button(intro, text="Intro Tecnotics", command=self.intro_marca).pack(side="right")

    # Lista

    def limpiar(self, mensaje="Selecciona una instalación de RetroBat en Inicio."):
        self.tabla.delete(*self.tabla.get_children())
        self.medios.clear()
        self.detalle.set(mensaje)
        self.seleccionar()

    def mostrar(self, raiz):
        anteriores = {medio.nombre for medio in self.seleccionados()}
        self.limpiar()
        medios = listar(raiz, self.tipo)
        for medio in medios:
            valores = (medio.nombre, tamano(medio.tamano))
            if self.tipo == VIDEO:
                valores = (medio.nombre, segundos(medio.duracion), tamano(medio.tamano),
                           "● Activa" if medio.activo else "")
            fila = self.tabla.insert("", "end", values=valores)
            self.medios[fila] = medio
            if medio.nombre in anteriores:
                self.tabla.selection_add(fila)
        self.detalle.set(self.resumen(raiz, medios))
        self.seleccionar()

    def resumen(self, raiz, medios):
        if self.tipo == MUSICA:
            if not medios:
                return ("Sin música propia. Importa una carpeta: los mp3, wav, flac y m4a se convierten a OGG "
                        "solos.")
            return (f"{len(medios)} canciones. Al importar, los mp3, wav, flac y m4a se convierten a OGG. "
                    "RetroBat las toca al azar en el menú "
                    "(revisa que la música esté activada en las opciones de sonido de RetroBat).")
        intro = leer_intro(raiz)
        if not intro.carpeta_propia:
            estado = f"RetroBat toma las intros de otra carpeta: {intro.carpeta}. Usa una de esta lista para cambiarlo."
        elif not intro.activa:
            estado = "La intro está apagada."
        elif intro.aleatoria:
            estado = f"Intro al azar entre {len(medios)} videos · dura hasta {segundos(intro.duracion)}."
        else:
            estado = f"Intro: {intro.archivo} · dura {segundos(intro.duracion)}."
        return estado + " Recomendado: MP4 en 1920×1080, de 5 a 15 segundos."

    def seleccionados(self):
        return [self.medios[fila] for fila in self.tabla.selection() if fila in self.medios]

    def seleccionar(self, _=None):
        estado = ["!disabled"] if self.seleccionados() else ["disabled"]
        for boton in self.botones_seleccion:
            boton.state(estado)

    # Acciones

    def en_instalacion(self, tarea, terminar, mensaje, *, con_progreso=False):
        def ejecutar(raiz):
            if raiz != self.panel.raiz:
                self.panel.actualizar()
                raise ValueError("La instalación seleccionada cambió. Vuelve a intentarlo.")
            self.app.ejecutar((lambda informar: tarea(raiz, informar)) if con_progreso else (lambda: tarea(raiz)),
                              terminar, mensaje, con_progreso=con_progreso)
        self.app.operar(ejecutar)

    def abrir(self):
        seleccion = self.seleccionados()
        if seleccion and self.panel.raiz:
            self.app.abrir_ruta(carpeta(self.panel.raiz, self.tipo) / seleccion[0].nombre)

    def abrir_carpeta(self):
        def abrir(raiz):
            ruta = carpeta(raiz, self.tipo)
            ruta.mkdir(parents=True, exist_ok=True)
            self.app.abrir_ruta(ruta)
        self.app.operar(abrir)

    def importar_carpeta(self):
        titulo = "Carpeta con tus intros (MP4)" if self.tipo == VIDEO else "Carpeta con tu música"
        elegida = filedialog.askdirectory(title=titulo, parent=self)
        if elegida:
            self.preparar([Path(elegida)])

    def importar_archivos(self):
        titulo = "Elige videos de intro" if self.tipo == VIDEO else "Elige canciones"
        elegidos = filedialog.askopenfilenames(title=titulo, filetypes=FORMATOS[self.tipo], parent=self)
        if elegidos:
            self.preparar([Path(ruta) for ruta in elegidos])

    def preparar(self, origenes, al_copiar=None):
        if self.app.ocupado:
            return
        self.en_instalacion(lambda raiz: (raiz, planear_importacion(raiz, self.tipo, origenes)),
                            lambda resultado: self.vista_previa(*resultado, al_copiar=al_copiar),
                            "Revisando los archivos…")

    def vista_previa(self, raiz, plan, al_copiar=None):
        nombre_tipo = "videos" if self.tipo == VIDEO else "canciones"
        if not plan:
            messagebox.showinfo("Importar", f"No se encontraron {nombre_tipo} en un formato que RetroBat use.",
                                parent=self)
            return
        nuevos = [elemento for elemento in plan if elemento.estado in {"nuevo", "renombrado"}]
        faltan = [elemento for elemento in plan if elemento.estado == "sin_complemento"]
        if al_copiar and not nuevos:  # La intro de la marca ya estaba: solo se activa.
            al_copiar(plan)
            return
        ventana = tk.Toplevel(self)
        ventana.title(f"Importar {nombre_tipo}")
        ventana.transient(self.winfo_toplevel())
        ventana.geometry("820x440")
        cuerpo = ttk.Frame(ventana, padding=12)
        cuerpo.pack(fill="both", expand=True)
        convertir = sum(elemento.convertir for elemento in nuevos)
        resumen = f"{len(nuevos)} para pasar"
        if convertir:
            resumen += f" ({convertir} se convierten a OGG)"
        resumen += f" · {sum(e.estado == 'igual' for e in plan)} ya están en RetroBat. No se reemplaza ningún archivo."
        ttk.Label(cuerpo, text=resumen, wraplength=780).pack(anchor="w")
        if faltan:
            ttk.Label(cuerpo, wraplength=780, text=(
                f"{len(faltan)} archivo(s) m4a, aac, wma u opus necesitan el complemento FFmpeg, que el Gestor "
                "instala al abrirse. Espera el aviso de «FFmpeg listo» y vuelve a importar.")).pack(anchor="w")
        tabla = ttk.Treeview(cuerpo, columns=("nombre", "estado", "duracion", "origen"), show="headings")
        for columna, titulo, ancho in (("nombre", "Nombre en RetroBat", 220), ("estado", "Qué pasará", 180),
                                       ("duracion", "Duración", 80), ("origen", "Origen", 320)):
            if columna == "duracion" and self.tipo != VIDEO:
                continue
            tabla.heading(columna, text=titulo)
            tabla.column(columna, width=ancho, stretch=columna == "origen")
        if self.tipo != VIDEO:
            tabla.configure(displaycolumns=("nombre", "estado", "origen"))
        for elemento in plan:
            tabla.insert("", "end", values=(elemento.nombre, que_pasara(elemento),
                                            segundos(elemento.duracion), str(elemento.origen)))
        tabla.pack(fill="both", expand=True, pady=8)
        largos = [e for e in nuevos if e.duracion and e.duracion > 30000]
        if largos:
            ttk.Label(cuerpo, text=f"Ojo: {len(largos)} video(s) duran más de 30 s; RetroBat esperará todo "
                                   "ese tiempo antes de abrir el menú.", wraplength=780).pack(anchor="w")
        progreso = ttk.Label(cuerpo, wraplength=780)
        progreso.pack(anchor="w")
        acciones = ttk.Frame(cuerpo)
        acciones.pack(fill="x", pady=(8, 0))
        detener = threading.Event()
        cerrar = ttk.Button(acciones, text="Cancelar", command=ventana.destroy)
        cerrar.pack(side="right")
        boton_detener = ttk.Button(acciones, text="Detener copia", command=detener.set, state="disabled")
        boton_detener.pack(side="right", padx=6)

        def copiar():
            if self.app.ocupado:
                return
            boton.state(["disabled"])
            boton_detener.state(["!disabled"])
            progreso.configure(textvariable=self.app.detalle_progreso)

            def terminar(resultado):
                copiados, iguales, errores = resultado
                mensaje = f"{copiados} copiados · {iguales} ya estaban · {len(errores)} con error."
                if detener.is_set():
                    mensaje += " Copia detenida: lo copiado se conserva."
                self.app.estado.set(f"{nombre_tipo.capitalize()}: {mensaje}")
                if ventana.winfo_exists():
                    progreso.configure(textvariable="", text=mensaje)
                    boton_detener.state(["disabled"])
                    cerrar.configure(text="Cerrar")
                self.panel.actualizar()
                if errores:
                    self.app.informe(f"{nombre_tipo.capitalize()} que no se copiaron", errores)
                elif al_copiar and not detener.is_set():
                    al_copiar(plan)

            def fallo():
                if ventana.winfo_exists():
                    boton_detener.state(["disabled"])

            def tarea(informar):
                if raiz != self.panel.raiz:
                    raise ValueError("La instalación seleccionada cambió. Vuelve a abrir la importación.")
                return importar(raiz, self.tipo, plan, informar, detener.is_set)

            self.app.ejecutar(tarea, terminar, "Preparando la copia…", con_progreso=True, al_fallar=fallo)

        boton = ttk.Button(acciones, text=f"Pasar {len(nuevos)} a RetroBat", command=copiar)
        boton.pack(side="right", padx=6)
        if not nuevos:
            boton.state(["disabled"])

    def quitar(self):
        seleccion = self.seleccionados()
        if not seleccion or self.app.ocupado:
            return
        nombres = "\n".join(f"• {medio.nombre}" for medio in seleccion[:8])
        if len(seleccion) > 8:
            nombres += f"\n… y {len(seleccion) - 8} más"
        aviso = "\n\nSi es la intro en uso, la intro se apagará." if self.tipo == VIDEO else ""
        if not messagebox.askyesno("Quitar", f"¿Quitar de RetroBat?\n\n{nombres}\n\n"
                                   f"Se guardará una copia de respaldo.{aviso}", parent=self):
            return

        def tarea(raiz):
            return [retirar(raiz, self.tipo, medio.nombre) for medio in seleccion]

        def terminar(respaldos):
            self.panel.actualizar()
            self.app.estado.set(f"Quitados {len(respaldos)}. Respaldo en {respaldos[0].parent.parent}")

        self.en_instalacion(tarea, terminar, "Quitando…")

    def usar(self):
        seleccion = self.seleccionados()
        if seleccion:
            self.activar(lambda raiz: usar_intro(raiz, seleccion[0].nombre),
                         f"Intro activa: {seleccion[0].nombre}")

    def al_azar(self):
        self.activar(intro_al_azar, "RetroBat elegirá una intro al azar en cada arranque.")

    def apagar(self):
        self.activar(lambda raiz: sin_intro(raiz), "La intro quedó apagada.")

    def activar(self, cambio, mensaje):
        if self.app.ocupado:
            return

        def terminar(_):
            self.panel.actualizar()
            self.app.estado.set(mensaje)

        self.en_instalacion(cambio, terminar, "Guardando en retrobat.ini…")

    def intro_marca(self):
        video = self.panel.intro_marca
        if not video or not video.is_file():
            messagebox.showerror("Intro Tecnotics", "No se encontró la intro de la marca en el Gestor.", parent=self)
            return

        def activar_marca(plan):
            nombre = plan[0].nombre
            self.activar(lambda raiz: usar_intro(raiz, nombre), f"Intro Tecnotics activa: {nombre}")

        self.preparar([video], al_copiar=activar_marca)


class PanelMedios:
    """Agrega las sub-pestañas «Intros» y «Música» al cuaderno de Configurar RetroBat."""

    def __init__(self, cuaderno, app, intro_marca=None):
        self.app = app
        self.raiz = None
        self.intro_marca = intro_marca
        self.cuaderno = cuaderno
        self.intros = ListaMedios(cuaderno, self, VIDEO)
        self.musica = ListaMedios(cuaderno, self, MUSICA)
        cuaderno.add(self.intros, text="Intros")
        cuaderno.add(self.musica, text="Música")

    def limpiar(self):
        self.raiz = None
        self.intros.limpiar()
        self.musica.limpiar()

    def actualizar(self):
        if not self.app.raiz.get():
            self.limpiar()
            return

        def mostrar(raiz):
            self.raiz = raiz
            for lista in (self.intros, self.musica):
                try:
                    lista.mostrar(raiz)
                except (OSError, ValueError) as error:
                    lista.limpiar(f"No se pudo leer la carpeta: {error}")

        self.app.operar(mostrar)
