"""Gestor de escritorio Tecnotics para RetroBat."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import queue
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
import gestor_permisos

# Antes que nada: los archivos que el Gestor deja en RetroBat heredan sus permisos.
gestor_permisos.heredar_permisos_en_temporales()
import webbrowser
from xml.etree.ElementTree import ParseError

PORTABLE = getattr(sys, "frozen", False)
RECURSOS = Path(sys._MEIPASS) if PORTABLE else Path(__file__).resolve().parents[1]
if PORTABLE:
    # Resolve Tcl/Tk from the extracted bundle before loading the Tcl library.
    os.chdir(RECURSOS)
    os.environ["TCL_LIBRARY"] = "_tcl_data"
    os.environ["TK_LIBRARY"] = "_tk_data"

from PIL import Image, ImageOps, ImageTk

import tkinter as tk
from gestor_version import TITULO, VERSION
import gestor_actualizacion
from tkinter import filedialog, messagebox, simpledialog, ttk

from gestor_mandos_windows import mandos_directinput, mandos_xinput
from gestor_teknoparrot_archivos import ejecutar_7zip
from gestor_teknoparrot_instalacion import contexto_tls
from gestor_teknoparrot_ui import PanelTeknoParrot, SeccionTeknoParrot
from gestor_firmware_ui import PanelFirmware
from gestor_emuladores_ui import PanelEmuladores
from gestor_biblioteca_ui import PanelBiblioteca
from gestor_probados_ui import PanelProbados
from gestor_mandos_ui import PanelMandos
from gestor_migracion_ui import PanelMigracion
from gestor_temas_ui import PanelTemas
from gestor_medios_ui import PanelMedios
from gestor_categorias_ui import PanelCategorias
import gestor_complementos
import gestor_instalar_retrobat
import gestor_juegos_windows
import gestor_cargar_estilos
import threading
from gestor_preparar_ui import PanelEstado
from gestor_biblioteca import editar_nombre, eliminar_juego, plan_eliminar
from gestor_bios import (NO_REQUIERE_BIOS, RELEASES_RETROBAT, biblioteca_instalada, buscar_bios_publicas,
                         comprobar_actualizacion, enlace_busqueda, importar_bios_locales, revisar_bios_mame)
from gestor_duplicados import diagnostico_entrada, recomendar_duplicados_arcade, registrar_diagnostico
from gestor_duplicados import (Entrada, Grupo, buscar_duplicados, candidato_windows, carpeta_respaldos, clave_titulo,
                               comparar_juego, eliminar_respaldos, guardar_respaldo, leer_entradas, listar_respaldos,
                               marca_archivo, mismo_archivo, motivo_retiro_duplicados, plan_duplicados, reemplazar_entrada, restaurar_respaldo,
                               restaurar_respaldos, retirar_entradas, se_puede_reemplazar)
from gestor_core import (CARPETAS_MULTIMEDIA, IMPORTACION_MANUAL, NUEVO_LISTO, NUEVO_PENDIENTE,
                         REPETIDO_ORIGEN, SIN_EJECUTABLE, YA_INSTALADO, sin_ejecutable_windows,
                         accesos_windows, buscar_juegos, clave_juego, copiar, copiar_juego_windows, copiar_rom,
                         destinos_accesos_windows, detectar_sistema_externo, discos_mame,
                         editar_ini, indexar_accesos, inspeccionar_tema,
                         estado_windows, nombre_seguro, nombres_instalados, revisar_bios,
                         requiere_importacion_manual, shortcut, sistemas_instalados, tamanio_copia,
                         ubicacion_juego_windows, COPIAR_A_RETROBAT, copiar_y_reemplazar_acceso,
                         fuera_de_retrobat, juego_por_copiar)

def duracion(segundos):
    segundos = max(0, round(segundos))
    horas, resto = divmod(segundos, 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas} h {minutos:02d} min" if horas else f"{minutos:02d}:{segundos:02d}"


def copiar_con_progreso(origen, destino, informar, fase):
    total = tamanio_copia(origen) + 1
    hecho = 0

    def avanzar(cantidad):
        nonlocal hecho
        hecho += cantidad
        informar(min(hecho, total - 1), total, fase)

    informar(0, total, fase)
    copiar(origen, destino, avanzar)


def tamano_visible(tamano):
    if tamano is None:
        return "—"
    if tamano < 1024**2:
        return f"{tamano:,} bytes"
    return f"{tamano / 1024**3:.2f} GiB" if tamano >= 1024**3 else f"{tamano / 1024**2:.2f} MiB"


class Gestor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(TITULO)
        self.geometry("1120x760")
        self.minsize(850, 580)
        self.raiz = tk.StringVar()
        self.raiz.trace_add("write", lambda *_: self.after(1500, self.revisar_permisos))
        self._instalacion_retrobat_ofrecida = False
        self.origen = tk.StringVar()
        self.categoria = tk.StringVar()
        self.sistema = tk.StringVar()
        self.estado = tk.StringVar(value="Selecciona tu instalación de RetroBat.")
        self.detalle_progreso = tk.StringVar()
        self.version_disponible = tk.StringVar(value="Elige la instalación para comprobar su versión.")
        self.candidato = tk.StringVar()
        self.sistemas = {}
        self.filas = {}
        self.coincidencias = {}
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.executor_version = ThreadPoolExecutor(max_workers=1)
        self.consulta_version = None
        self.revision_version = None
        self.diagnosticos_mame = {}
        self.raiz_diagnosticos = None
        self.estados_bios = {}
        self.ocupado = False
        self.revision_pendiente = None
        self.consulta_pendiente = None
        self.origen_detectado = None
        self.oferta_importar = False
        self.preferencias = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / (
            "TecnoticsArcade"
        ) / "gestor-retrobat.json"

        logos = RECURSOS / "logo"
        logo_horizontal = tk.PhotoImage(file=logos / "tecnotics-horizontal.png")
        self.logo = logo_horizontal.subsample(7)
        logo_vertical = tk.PhotoImage(file=logos / "tecnotics-vertical.png")
        self.icono = logo_vertical.subsample(5)
        self.iconphoto(True, self.icono)

        cabecera = ttk.Frame(self, padding=(16, 8, 16, 0))
        cabecera.pack(fill="x")
        ttk.Label(cabecera, image=self.logo).pack(side="left")
        ttk.Label(cabecera, text=TITULO, font=("Segoe UI", 18, "bold")).pack(
            side="left", padx=(16, 0)
        )
        self.pestañas = pestañas = ttk.Notebook(self)
        pestañas.pack(fill="both", expand=True, padx=16, pady=(8, 0))
        inicio, panel, bios, ajustes = (ttk.Frame(pestañas, padding=16) for _ in range(4))
        self.panel_biblioteca = PanelBiblioteca(pestañas, self)
        self.panel_probados = PanelProbados(pestañas, self)
        self.panel_firmware = PanelFirmware(pestañas, self)
        self.panel_emuladores = PanelEmuladores(pestañas, self)
        self.seccion_teknoparrot = SeccionTeknoParrot(self.panel_emuladores, self)
        self.seccion_teknoparrot.pack(fill="x", pady=(0, 10), before=self.panel_emuladores.winfo_children()[0])
        self.panel_mandos = PanelMandos(pestañas, self)
        self.panel_cargar = panel
        self.panel_migracion = PanelMigracion(pestañas, self)
        modo_arcade = ttk.Frame(pestañas, padding=16)
        self.iniciar_modo_arcade(modo_arcade)
        # Orden decidido por Mauricio el 24-11-2026 (docs/gestor-retrobat-reorganizacion.md).
        for pagina, titulo in ((inicio, "Inicio"), (self.panel_biblioteca, "Biblioteca"),
                               (self.panel_probados, "Juegos probados"),
                               (panel, "Cargar sistemas"), (self.panel_migracion, "Migrar RetroBat"), (bios, "BIOS"),
                               (self.panel_emuladores, "Emuladores"), (self.panel_firmware, "Firmware"),
                               (self.panel_mandos, "Mandos"), (ajustes, "Configurar RetroBat"),
                               (modo_arcade, "Modo arcade")):
            pestañas.add(pagina, text=titulo)

        inicio.columnconfigure(1, weight=1)
        self.carpeta(inicio, 0, "Instalación", self.raiz, lambda: self.cargar_sistemas(guardar=True))
        self.estado_instalacion = tk.StringVar()
        self.estado_ruta = tk.StringVar()
        for fila, titulo, valor in ((1, "Estado de RetroBat", self.estado_instalacion),
                                    (2, "Ruta predeterminada", self.estado_ruta),
                                    (3, "Versión", self.version_disponible)):
            ttk.Label(inicio, text=titulo).grid(row=fila, column=0, sticky="nw", pady=8)
            ttk.Label(inicio, textvariable=valor, wraplength=600).grid(
                row=fila, column=1, columnspan=2, sticky="w", padx=8, pady=8)
        ttk.Button(inicio, text="Volver a comprobar", command=self.comprobar_sistema).grid(
            row=4, column=0, sticky="w", pady=8)
        ttk.Button(inicio, text="Versiones de RetroBat", command=lambda: webbrowser.open(RELEASES_RETROBAT)).grid(
            row=4, column=1, sticky="w", padx=8)
        self.boton_instalar_retrobat = ttk.Button(inicio, text="Instalar RetroBat…", command=self.instalar_retrobat)
        self.boton_instalar_retrobat.grid(row=4, column=2, sticky="w", padx=8)
        ttk.Button(inicio, text="Preparar un juego…", command=self.preparar_juego).grid(
            row=5, column=0, sticky="w", pady=8)
        ttk.Label(inicio, text="Abre la Biblioteca: elige un sistema y un juego para ver sus pasos (emulador, "
                               "BIOS y firmware) y probarlo como desde RetroBat.", wraplength=600).grid(
            row=5, column=1, columnspan=2, sticky="w", padx=8)

        self.panel_bios = bios
        self.iniciar_panel_biblioteca(bios, solo_bios=True)
        pestañas.bind("<<NotebookTabChanged>>", self.cambio_pestana)

        self.panel_ajustes = ajustes
        grupo = ttk.LabelFrame(ajustes, text="Ajustes", padding=10)
        grupo.pack(fill="x", side="bottom", pady=(8, 0))
        ttk.Button(grupo, text="Editar retrobat.ini…", command=self.configurar).pack(side="left", padx=(0, 8))
        ttk.Button(grupo, text="Reparar permisos de archivos",
                   command=lambda: self.revisar_permisos(forzar=True)).pack(side="left", padx=(0, 8))
        # Temas, intros y música en sub-pestañas para que cada lista tenga espacio.
        secciones = ttk.Notebook(ajustes)
        secciones.pack(fill="both", expand=True)
        grupo_temas = ttk.Frame(secciones, padding=10)
        secciones.add(grupo_temas, text="Temas")
        self.panel_temas = PanelTemas(grupo_temas, self)
        self.panel_temas.pack(fill="both", expand=True)
        acciones_tema = ttk.Frame(grupo_temas)
        acciones_tema.pack(fill="x", pady=(8, 0))
        for etiqueta, accion in (("Importar carpeta…", self.importar_tema), ("Crear tema…", self.tema),
                                 ("Editar tema…", self.editar_tema)):
            ttk.Button(acciones_tema, text=etiqueta, command=accion).pack(side="left", padx=(0, 8))
        self.panel_medios = PanelMedios(secciones, self,
                                        intro_marca=RECURSOS / "arranque" / "splash" / "tecnotics-arcade.mp4")
        self.panel_categorias = PanelCategorias(secciones, self,
                                                paquete=RECURSOS / "logo" / "graficas-categorias")
        self.iniciar_pantalla_juegos(secciones)
        self.iniciar_complementos_windows(secciones)

        # Cargar sistemas: 1) sistema, 2) preparación (emulador, firmware, BIOS), 3) origen de los juegos.
        self.estado_carga = None
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)
        fila_sistema = ttk.Frame(panel)
        fila_sistema.grid(row=0, column=0, sticky="ew")
        ttk.Label(fila_sistema, text="Sistema de RetroBat").pack(side="left")
        self.selector = ttk.Combobox(fila_sistema, textvariable=self.sistema, state="readonly", width=28)
        self.selector.pack(side="left", padx=8)
        self.nombre_sistema = tk.StringVar()
        ttk.Label(fila_sistema, textvariable=self.nombre_sistema).pack(side="left")
        self.preparacion = PanelEstado(panel, self, titulo="Preparación del sistema", compacto=True,
                                       al_revisar=self.aplicar_preparacion)
        self.preparacion.grid(row=1, column=0, sticky="ew", pady=8)
        contenedor = ttk.Frame(panel)
        contenedor.grid(row=2, column=0, sticky="nsew")
        contenedor.columnconfigure(0, weight=1)
        contenedor.rowconfigure(0, weight=1)
        normal = self.carga_normal = ttk.Frame(contenedor)
        normal.grid(row=0, column=0, sticky="nsew")
        self.panel_teknoparrot = PanelTeknoParrot(contenedor, self)
        self.panel_teknoparrot.grid(row=0, column=0, sticky="nsew")
        self.panel_teknoparrot.grid_remove()

        normal.columnconfigure(1, weight=1)
        normal.rowconfigure(2, weight=1)
        self.carpeta(normal, 0, "Origen de los juegos a importar", self.origen, self.detectar_origen)
        ttk.Label(normal, text="Carpeta dentro del sistema (opcional)").grid(row=1, column=0, sticky="w")
        categorias = ttk.Frame(normal)
        categorias.grid(row=1, column=1, sticky="ew", padx=8, pady=4)
        self.selector_categoria = ttk.Combobox(categorias, textvariable=self.categoria)
        self.selector_categoria.pack(side="left", fill="x", expand=True)
        ttk.Button(categorias, text="Nueva carpeta…", command=self.crear_categoria).pack(side="right", padx=(6, 0))
        self.boton_verificar = ttk.Button(normal, text="Verificar juegos", command=self.previsualizar)
        self.boton_verificar.grid(row=1, column=2)

        tabla = ttk.Frame(normal)
        tabla.grid(row=2, column=0, columnspan=3, sticky="nsew", pady=8)
        # «Traspasar»: el usuario marca qué juegos listos se copian (clic en la casilla o barra espaciadora).
        self.lista = ttk.Treeview(tabla, columns=("traspasar", "juego", "estilo", "archivo", "estado"),
                                  show="headings")
        for columna, titulo, ancho in (("traspasar", "Traspasar", 80), ("juego", "Juego", 240),
                                       ("estilo", "Estilo", 150), ("archivo", "Archivo de origen", 380),
                                       ("estado", "Estado", 250)):
            self.lista.heading(columna, text=titulo)
            self.lista.column(columna, width=ancho, anchor="center" if columna == "traspasar" else "w",
                              stretch=columna != "traspasar")
        scroll = ttk.Scrollbar(tabla, command=self.lista.yview)
        self.lista.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<<TreeviewSelect>>", self.mostrar_candidatos)
        self.lista.bind("<Button-1>", self.clic_traspasar)
        self.lista.bind("<space>", self.alternar_seleccion)
        self.marcados = set()
        self.notas = {}
        # Estilo de cada fila (Fighting, Casino…) y estilos que el usuario no quiere traer.
        self.estilos_fila = {}
        self.estilos_es = {}
        self.estilos_excluidos = gestor_cargar_estilos.leer_excluidos(self.preferencias)
        self.lista.tag_configure(YA_INSTALADO, foreground="#14704b")
        self.lista.tag_configure(NUEVO_LISTO, foreground="#0d5795")
        self.lista.tag_configure(NUEVO_PENDIENTE, foreground="#805400")
        self.lista.tag_configure(REPETIDO_ORIGEN, foreground="#805400")
        self.lista.tag_configure(SIN_EJECUTABLE, foreground="#9a3412")

        ttk.Label(normal, text="Ejecutable de la fila").grid(row=3, column=0, sticky="w")
        self.ejecutables = ttk.Combobox(normal, textvariable=self.candidato, state="readonly")
        self.ejecutables.grid(row=3, column=1, sticky="ew", padx=8)
        self.ejecutables.bind("<<ComboboxSelected>>", self.elegir_ejecutable)
        acciones_juegos = ttk.Frame(normal)
        acciones_juegos.grid(row=3, column=2, sticky="e")
        self.boton_comparar = ttk.Button(acciones_juegos, text="Comparar copias…", state="disabled",
                                        command=self.comparar_seleccion)
        self.boton_comparar.pack(side="left", padx=(0, 5))
        ttk.Button(acciones_juegos, text="Marcar listos", command=self.marcar_listos).pack(side="left", padx=(0, 5))
        self.boton_estilos = ttk.Button(acciones_juegos, text="Estilos…", command=self.elegir_estilos)
        self.boton_estilos.pack(side="left", padx=(0, 5))
        ttk.Button(acciones_juegos, text="Desmarcar", command=self.desmarcar).pack(side="left", padx=(0, 5))
        self.boton_importar = ttk.Button(acciones_juegos, text="Importar marcados", state="disabled",
                                         command=self.importar)
        self.boton_importar.pack(side="left")

        pie = ttk.Frame(self, padding=(16, 8, 16, 10))
        # Se reserva antes que las pestañas para que la barra de progreso nunca quede fuera de la ventana.
        pie.pack(fill="x", side="bottom", before=self.pestañas)
        ttk.Label(pie, textvariable=self.estado).pack(anchor="w")
        self.barra = ttk.Progressbar(pie, maximum=100)
        self.barra.pack(fill="x", pady=(6, 2))
        ttk.Label(pie, textvariable=self.detalle_progreso).pack(anchor="w")
        for variable in (self.raiz, self.origen, self.sistema, self.categoria):
            variable.trace_add("write", self.cambio_revision)
        self.sistema.trace_add("write", self.cambio_sistema)
        self.restaurar_instalacion()

    def destroy(self):
        for pendiente in (self.revision_pendiente, self.consulta_pendiente, self.consulta_version):
            if pendiente is not None:
                self.after_cancel(pendiente)
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.executor_version.shutdown(wait=False, cancel_futures=True)
        super().destroy()

    def restaurar_instalacion(self):
        try:
            datos = json.loads(self.preferencias.read_text(encoding="utf-8"))
            raiz = Path(datos["retrobat"])
            if (raiz / "retrobat.exe").is_file():
                self.raiz.set(raiz.as_posix())
        except (OSError, ValueError, KeyError, TypeError):
            pass
        self.comprobar_sistema()

    def comprobar_sistema(self):
        if self.ocupado:
            return
        predeterminada = Path("C:/RetroBat")
        en_c = (predeterminada / "retrobat.exe").is_file()
        detectada = gestor_instalar_retrobat.detectar(self.raiz.get())
        if detectada:
            self.raiz.set(detectada.as_posix())
        disponible = not detectada and gestor_juegos_windows.windows_compatible()
        self.boton_instalar_retrobat.state(["!disabled" if disponible else "disabled"])
        self.estado_ruta.set(rf"C:\RetroBat · {'Instalación detectada' if en_c else 'Sin instalación detectada'}")
        if detectada:
            self.cargar_sistemas()
        else:
            self.estado_instalacion.set("RetroBat no se detectó. Puedes instalarlo o elegir la carpeta donde ya lo tienes.")
            self.version_disponible.set("Pendiente de detectar la instalación.")
            self.sistemas = {}
            self.selector["values"] = ()
            self.sistema.set("")
            self.limpiar_paneles_biblioteca()

    def ofrecer_instalacion_retrobat(self):
        if (not self._instalacion_retrobat_ofrecida and not self.ocupado
                and self.boton_instalar_retrobat.instate(["!disabled"])):
            self.instalar_retrobat()

    def instalar_retrobat(self):
        if self.ocupado or not gestor_juegos_windows.windows_compatible():
            return
        if gestor_instalar_retrobat.detectar(self.raiz.get()):
            self.comprobar_sistema()
            return

        self._instalacion_retrobat_ofrecida = True

        def confirmar(paquete):
            tamano = tamano_visible(paquete[2])
            if not messagebox.askyesno(
                "Instalar RetroBat",
                f"No se detectó RetroBat en este PC. ¿Descargar el instalador oficial ({tamano}) y abrirlo?\n\n"
                "Si ya tienes RetroBat en otra carpeta, pulsa No y elige esa carpeta en Inicio.",
                parent=self,
            ):
                self.estado.set("Puedes instalar RetroBat desde Inicio.")
                return

            def terminar(raiz):
                if raiz is None:
                    self.estado.set("Instalación de RetroBat cancelada.")
                    return
                self.raiz.set(raiz.as_posix())
                self.cargar_sistemas(guardar=True)

            self.ejecutar(
                lambda informar: gestor_instalar_retrobat.descargar_e_instalar(paquete, informar=informar),
                terminar, "Descargando RetroBat…", con_progreso=True,
            )

        self.ejecutar(gestor_instalar_retrobat.consultar, confirmar, "Buscando el instalador oficial de RetroBat…")

    def guardar_instalacion(self, raiz):
        # Conserva las demás preferencias (por ejemplo, los estilos excluidos).
        gestor_cargar_estilos.actualizar_preferencias(self.preferencias, {"retrobat": raiz.resolve().as_posix()})

    def verificar_version(self, raiz):
        if self.consulta_version is not None:
            self.after_cancel(self.consulta_version)
        if self.revision_version is not None:
            self.revision_version.cancel()
        self.version_disponible.set("Comprobando actualizaciones estables de RetroBat…")
        consulta = self.executor_version.submit(comprobar_actualizacion, raiz)
        self.revision_version = consulta

        def mostrar():
            self.consulta_version = None
            if not consulta.done():
                self.consulta_version = self.after(180, mostrar)
            elif Path(self.raiz.get()) == raiz:
                try:
                    texto, _ = consulta.result()
                except Exception:
                    texto = "No se pudo comprobar la actualización de RetroBat."
                self.version_disponible.set(texto)

        self.consulta_version = self.after(180, mostrar)

    def cambio_sistema(self, *_):
        self.categoria.set("")
        self.cargar_categorias()
        self.revisar_preparacion()

    # ------------------------------------------------------------------ Cargar sistemas: verificación previa
    def revisar_preparacion(self):
        """Comprueba emulador, firmware y BIOS del sistema elegido y muestra la carga adecuada."""
        clave = self.sistema.get()
        sistema = self.sistemas.get(clave)
        self.nombre_sistema.set(sistema.nombre if sistema else "")
        self.estado_carga = None
        if sistema is not None and sistema.identificador == "teknoparrot":
            self.carga_normal.grid_remove()
            self.panel_teknoparrot.grid()
        else:
            self.panel_teknoparrot.grid_remove()
            self.carga_normal.grid()
        self.aplicar_bloqueo()
        if sistema is None:
            self.preparacion.limpiar("Elige el sistema de RetroBat al que quieres cargar juegos.")
        else:
            self.preparacion.revisar_sistema(clave)

    def aplicar_preparacion(self, estado):
        if not hasattr(estado, "bloqueado") or estado.clave != self.sistema.get():
            return
        self.estado_carga = estado
        self.aplicar_bloqueo()
        if estado.sistema.identificador == "teknoparrot":
            self.panel_teknoparrot.actualizar()
        elif not estado.bloqueado and self.origen.get() and not self.filas and self.revision_pendiente is None:
            self.revision_pendiente = self.after(350, self.revision_automatica)

    def carga_bloqueada(self):
        """Mensaje que impide cargar juegos, o "" si el sistema está listo."""
        estado = self.estado_carga
        if not self.sistema.get():
            return "Elige primero el sistema de RetroBat."
        if estado is None or estado.clave != self.sistema.get():
            return "Espera a que termine la revisión del sistema."
        return estado.mensaje if estado.bloqueado else ""

    def aplicar_bloqueo(self):
        bloqueo = self.carga_bloqueada()
        self.boton_verificar.state(["disabled" if bloqueo else "!disabled"])
        if bloqueo:
            self.boton_importar.state(["disabled"])

    def ir_a_cargar(self, clave=None):
        self.pestañas.select(self.panel_cargar)
        if clave in self.sistemas and self.sistema.get() != clave:
            self.sistema.set(clave)

    def cargar_categorias(self):
        sistema = self.sistemas.get(self.sistema.get())
        nombres = []
        if sistema and sistema.carpeta.is_dir():
            nombres = sorted(
                (carpeta.name for carpeta in sistema.carpeta.iterdir()
                 if carpeta.is_dir() and not carpeta.name.startswith(".")
                 and carpeta.name.casefold() not in CARPETAS_MULTIMEDIA
                 and carpeta.suffix.lower() not in sistema.extensiones
                 and not (sistema.es_mame and any(
                     carpeta.with_name(carpeta.name + ext).is_file() for ext in (".zip", ".7z")))),
                key=str.casefold,
            )
        self.selector_categoria.configure(values=nombres)

    def crear_categoria(self):
        sistema = self.sistemas.get(self.sistema.get())
        if self.ocupado:
            return
        if not sistema:
            messagebox.showinfo("Nueva carpeta", "Selecciona primero el sistema de RetroBat.", parent=self)
            return
        nombre = simpledialog.askstring("Nueva carpeta", f"Nombre de la carpeta de juegos de {sistema.nombre}",
                                        initialvalue=self.categoria.get(), parent=self)
        if not nombre:
            return
        try:
            nombre = nombre_seguro(nombre.strip())
            if (nombre.startswith(".") or nombre.casefold() in CARPETAS_MULTIMEDIA
                    or Path(nombre).suffix.lower() in sistema.extensiones):
                raise ValueError("Elige un nombre que RetroBat pueda mostrar como carpeta de juegos.")
        except ValueError as error:
            messagebox.showerror("Nueva carpeta", str(error), parent=self)
            return

        def terminar(_):
            if self.sistemas.get(self.sistema.get()) == sistema:
                self.cargar_categorias()
                self.categoria.set(nombre)
            messagebox.showinfo("Carpeta lista",
                                "Importa juegos a esta carpeta y actualiza la lista de juegos en RetroBat.",
                                parent=self)

        destino = sistema.carpeta / nombre
        self.ejecutar(lambda: destino.mkdir(parents=True, exist_ok=True), terminar, "Creando carpeta…")

    def carpeta(self, panel, fila, titulo, variable, despues=None):
        def elegir():
            carpeta = filedialog.askdirectory(initialdir=variable.get() or None)
            if carpeta:
                variable.set(carpeta)
                if despues:
                    despues()
        ttk.Label(panel, text=titulo).grid(row=fila, column=0, sticky="w")
        ttk.Entry(panel, textvariable=variable, state="readonly").grid(
            row=fila, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(panel, text="Elegir carpeta", command=elegir).grid(row=fila, column=2, sticky="ew")

    def limpiar(self):
        self.lista.delete(*self.lista.get_children())
        self.filas.clear()
        self.coincidencias.clear()
        self.marcados.clear()
        self.notas.clear()
        self.estilos_fila.clear()
        self.estilos_es.clear()
        self.mostrar_candidatos()
        self.boton_importar.state(["disabled"])

    def parametros_revision(self):
        return self.raiz.get(), self.origen.get(), self.sistema.get(), self.categoria.get().strip()

    def detectar_origen(self):
        self.origen_detectado = None
        self.oferta_importar = False
        if not self.sistemas or not self.origen.get():
            return
        try:
            sistema = detectar_sistema_externo(Path(self.origen.get()), self.raiz_retrobat(), self.sistemas)
        except (OSError, ValueError) as error:
            self.estado.set(str(error))
            return
        if sistema:
            if self.sistema.get() != sistema:
                self.sistema.set(sistema)
            self.origen_detectado = self.parametros_revision()[:3]
            self.oferta_importar = True

    def cambio_revision(self, *_):
        self.limpiar()
        sistema = self.sistemas.get(self.sistema.get())
        self.boton_importar.configure(text="Importar marcados")
        if self.revision_pendiente is not None:
            self.after_cancel(self.revision_pendiente)
        self.revision_pendiente = self.after(350, self.revision_automatica)

    def revision_automatica(self):
        self.revision_pendiente = None
        raiz, origen, sistema, _ = self.parametros_revision()
        if raiz and origen and sistema in self.sistemas:
            if self.ocupado:
                self.revision_pendiente = self.after(350, self.revision_automatica)
            else:
                self.previsualizar(automatica=True)
        elif not self.ocupado and raiz:
            self.estado.set("Elige la carpeta donde guardas los juegos que quieres cargar a este RetroBat.")

    def actualizar_resumen(self):
        estados = [fila[3] for fila in self.filas.values()]
        listos = estados.count(NUEVO_LISTO)
        instalados = estados.count(YA_INSTALADO)
        pendientes = len(estados) - listos - instalados
        marcados = [item for item in self.marcados if item in self.filas and self.se_puede_marcar(item)]
        habilitar = bool(marcados) and not self.carga_bloqueada()
        self.boton_importar.state(["!disabled" if habilitar else "disabled"])
        self.boton_importar.configure(text=f"Importar marcados ({len(marcados)})" if marcados else "Importar marcados")
        sin_exe = sum(estado.startswith(SIN_EJECUTABLE) for estado in estados)
        pendientes -= sin_exe
        resumen = (f"{instalados} ya en RetroBat · {listos} nuevos listos · {len(marcados)} marcados para traspasar"
                   f" · {pendientes} por revisar")
        if sin_exe:
            resumen += f" · {sin_exe} sin ejecutable"
        if fuera := gestor_cargar_estilos.fuera_por_estilo(self.filas, self.estilos_fila, self.estilos_excluidos,
                                                           self.marcados):
            resumen += f" · {fuera} fuera por su estilo"
        if REPETIDO_ORIGEN in estados:
            resumen += " · Para repetidos, marca una sola copia por juego."
        return resumen

    def raiz_retrobat(self):
        raiz = Path(self.raiz.get())
        if not self.raiz.get() or not (raiz / "retrobat.exe").is_file():
            raise ValueError("Selecciona la carpeta que contiene retrobat.exe.")
        if self.raiz_diagnosticos != raiz.resolve():
            self.diagnosticos_mame = {}
            self.raiz_diagnosticos = raiz.resolve()
        return raiz

    def revisar_permisos(self, forzar=False):
        """Repara una vez los archivos que versiones anteriores dejaron solo para administradores."""
        texto = self.raiz.get()
        if not texto or not (Path(texto) / "retrobat.exe").is_file():
            return
        raiz = Path(texto)
        if not forzar and not gestor_permisos.necesita_reparacion(raiz):
            return
        if self.ocupado:
            if not forzar:
                self.after(5000, self.revisar_permisos)
            return

        def tarea(informar):
            fallidos = gestor_permisos.reparar(raiz, informar)
            gestor_permisos.marcar_reparado(raiz)
            return fallidos

        def terminado(fallidos):
            if fallidos:
                self.estado.set(f"Permisos reparados, salvo {len(fallidos)} archivos: {fallidos[0]}")
            else:
                self.estado.set("Permisos de RetroBat reparados: RetroBat ya puede leer todos sus archivos.")

        self.ejecutar(tarea, terminado, "Reparando permisos de RetroBat…", con_progreso=True)

    def iniciar_modo_arcade(self, panel):
        ttk.Label(panel, text="Arranque de Windows", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(panel, wraplength=650, text=(
            "Configura el inicio automático, el PIN de mantenimiento y la pantalla de bienvenida. "
            "Desde aquí también puedes probar la bienvenida o restaurar el arranque de Windows."
        )).pack(anchor="w", pady=(8, 12))
        ttk.Button(panel, text="Abrir controles de Modo arcade…",
                   command=self.abrir_modo_arcade).pack(anchor="w")

    def abrir_modo_arcade(self):
        auxiliar = Path(__file__).resolve().parent / "modo_arcade/ModoArcade.exe"
        if not auxiliar.is_file():
            messagebox.showerror(TITULO, "Usa el portable compilado para configurar el Modo arcade.", parent=self)
            return
        raiz = self.raiz_retrobat()
        argumentos = [str(auxiliar)]
        if raiz:
            argumentos.append(str(raiz / "retrobat.exe"))
        try:
            subprocess.Popen(argumentos, cwd=auxiliar.parent)
        except OSError as error:
            messagebox.showerror(TITULO, str(error), parent=self)

    def buscar_actualizacion_gestor(self):
        """Si hay una versión publicada más nueva, se descarga y se instala sola, sin preguntar."""
        actual = Path(sys.executable).resolve()
        try:
            renombrado = gestor_actualizacion.reparar_nombre(actual)
        except OSError:
            renombrado = None
        if renombrado is not None:
            actual = renombrado
        anterior = gestor_actualizacion.leer_aviso()
        if anterior is not None:
            self.estado.set(f"El Gestor se actualizó solo: de la versión {anterior} a la {VERSION}.")
            messagebox.showinfo(TITULO, f"El Gestor se actualizó solo de la versión {anterior} a la {VERSION}.",
                                parent=self)
        futuro = self.executor.submit(gestor_actualizacion.consultar)

        def revisar():
            if not futuro.done() or self.ocupado:
                self.after(300, revisar)
                return
            try:
                disponible = futuro.result()
            except (OSError, ValueError):
                disponible = None
            if not disponible:
                self.ofrecer_instalacion_retrobat()
                return
            version = disponible[0]

            def instalar(nuevo):
                gestor_actualizacion.escribir_aviso(VERSION, version)
                gestor_actualizacion.aplicar(actual, nuevo, version)
                self.estado.set(f"Versión {version} lista. El Gestor se cerrará y se abrirá la versión nueva…")
                self.after(2500, self.destroy)

            self.ejecutar(lambda: gestor_actualizacion.descargar(disponible, actual.parent), instalar,
                          f"Hay una versión nueva ({version}). Actualizando automáticamente…")

        revisar()

    def ejecutar(self, tarea, al_terminar, mensaje="Procesando…", *, con_progreso=False, al_fallar=None,
                 padre_dialogos=None, mostrar_fase=None):
        if self.ocupado:
            return
        self.ocupado = True
        self.estado.set("")
        avance = (0, None, mensaje)
        fase_actual = None
        inicio = inicio_fase = monotonic()

        def informar(hecho, total, fase=mensaje):
            nonlocal avance
            avance = (hecho, total, fase)

        def mostrar_avance():
            nonlocal fase_actual, inicio_fase
            hecho, total, fase = avance
            ahora = monotonic()
            if (fase, total) != fase_actual:
                if mostrar_fase is not None:
                    mostrar_fase(fase)
                fase_actual = (fase, total)
                inicio_fase = ahora
                self.barra.stop()
                self.barra.configure(mode="determinate" if total else "indeterminate", value=0)
                if not total:
                    self.barra.start(60)
            if total:
                porcentaje = min(100, 100 * hecho // total)
                self.barra.configure(value=porcentaje)
                transcurrido = ahora - inicio_fase
                restante = (total - hecho) * transcurrido / hecho if hecho and transcurrido >= 0.5 else None
                if porcentaje == 100:
                    tiempo = ""
                else:
                    tiempo = (f" · restan aprox. {duracion(max(1, restante))}" if restante is not None
                              else " · calculando tiempo…")
                self.detalle_progreso.set(f"{fase} {porcentaje}%{tiempo}")
            else:
                self.detalle_progreso.set(f"{fase} · {duracion(ahora - inicio_fase)} transcurridos")

        mostrar_avance()
        futuro = self.executor.submit(tarea, informar) if con_progreso else self.executor.submit(tarea)

        def consultar():
            self.consulta_pendiente = None
            if not futuro.done():
                mostrar_avance()
                self.consulta_pendiente = self.after(75, consultar)
                return
            self.ocupado = False
            self.barra.stop()
            try:
                resultado = futuro.result()
                self.barra.configure(mode="determinate", value=100)
                self.detalle_progreso.set(f"100% · terminado en {duracion(monotonic() - inicio)}")
                self.estado.set("Listo")
                al_terminar(resultado)
            except Exception as error:
                self.barra.configure(mode="determinate", value=0)
                self.detalle_progreso.set("")
                detalle = (f"Acceso denegado: {error.filename or error}"
                           if isinstance(error, PermissionError) else str(error) or type(error).__name__)
                self.estado.set(f"La operación falló: {detalle}")
                if al_fallar is not None:
                    al_fallar()
                padre = padre_dialogos if padre_dialogos is not None and padre_dialogos.winfo_exists() else self
                messagebox.showerror("RetroBat", detalle, parent=padre)
        self.consulta_pendiente = self.after(75, consultar)

    def cargar_sistemas(self, *, guardar=False):
        self.sistema.set("")
        self.selector["values"] = ()
        self.sistemas = {}
        self.limpiar_paneles_biblioteca()
        self.panel_firmware.limpiar()
        self.panel_emuladores.limpiar()
        self.panel_biblioteca.limpiar()
        self.panel_mandos.limpiar()
        self.panel_temas.limpiar()
        self.panel_medios.limpiar()
        self.panel_categorias.limpiar()
        self.panel_migracion.limpiar()
        self.panel_teknoparrot.limpiar()
        try:
            raiz = self.raiz_retrobat()
            self.boton_instalar_retrobat.state(["disabled"])
            self.estado_instalacion.set(f"Instalado · {raiz}")
            en_c = (Path("C:/RetroBat") / "retrobat.exe").is_file()
            self.estado_ruta.set(rf"C:\RetroBat · {'Instalación detectada' if en_c else 'Sin instalación detectada'}")
            self.verificar_version(raiz)
            self.sistemas = sistemas_instalados(raiz)
        except (OSError, ValueError, ParseError) as error:
            instalado = self.raiz.get() and (Path(self.raiz.get()) / "retrobat.exe").is_file()
            self.estado_instalacion.set(f"Instalado · {self.raiz.get()}\n{error}" if instalado else str(error))
            if not instalado:
                self.version_disponible.set("Pendiente de detectar la instalación.")
                if gestor_juegos_windows.windows_compatible() and not gestor_instalar_retrobat.detectar():
                    self.boton_instalar_retrobat.state(["!disabled"])
            return
        self.selector["values"] = sorted(self.sistemas)
        self.estado.set(f"{len(self.sistemas)} sistemas de RetroBat. Elige la carpeta de juegos para verificar.")
        if guardar:
            try:
                self.guardar_instalacion(raiz)
            except OSError as error:
                messagebox.showwarning("Preferencias", f"No se pudo guardar la carpeta para la próxima sesión: {error}",
                                       parent=self)
        self.detectar_origen()

    def previsualizar(self, *, automatica=False):
        if self.ocupado:
            return
        if self.revision_pendiente is not None:
            self.after_cancel(self.revision_pendiente)
            self.revision_pendiente = None
        if bloqueo := self.carga_bloqueada():
            self.estado.set(bloqueo)
            if not automatica:
                messagebox.showwarning("Cargar sistemas", bloqueo, parent=self)
            return
        parametros = self.parametros_revision()
        _, carpeta_origen, clave_sistema, categoria = parametros
        try:
            raiz = self.raiz_retrobat()
            if not carpeta_origen or clave_sistema not in self.sistemas:
                raise ValueError("Elige la carpeta de juegos y el sistema.")
            origen = Path(carpeta_origen)
            sistema = self.sistemas[clave_sistema]
            es_windows = sistema.identificador == "windows"
            # Un juego de Windows que está fuera de RetroBat se copia completo a library\windows.
            copiar_windows = es_windows and fuera_de_retrobat(origen, raiz)
            carpeta_sistema = sistema.carpeta
            biblioteca_windows = raiz / "library" / "windows"
            destino = carpeta_sistema / nombre_seguro(categoria) if categoria else carpeta_sistema
        except ValueError as error:
            self.estado.set(str(error))
            if not automatica:
                messagebox.showerror("Verificar juegos", str(error), parent=self)
            return

        excluidos = set(self.estilos_excluidos)  # se lee aquí: el trabajo corre en segundo plano
        def buscar(informar):
            juegos = buscar_juegos(origen, sistema)
            if es_windows:
                accesos = destinos_accesos_windows(carpeta_sistema)
                objetivos, nombres = indexar_accesos(accesos)
            else:
                accesos = None
            por_titulo, por_archivo, por_ejecutable = {}, {}, {}
            for entrada in leer_entradas(sistema, accesos):
                por_titulo.setdefault(clave_titulo(entrada.ruta.stem), []).append(entrada)
                if entrada.archivo:
                    por_archivo.setdefault(entrada.archivo, []).append(entrada)
                    if es_windows:
                        por_ejecutable.setdefault(entrada.archivo.name.casefold(), []).append(entrada)
            filas = []
            for indice, (nombre, candidatos) in enumerate(juegos):
                informar(indice, len(juegos), "Comparando juegos con RetroBat…")
                elegido = candidatos[0] if len(candidatos) == 1 else None
                if es_windows:
                    sufijo = ".lnk"
                    subcarpeta = Path()
                else:
                    archivo = candidatos[0]
                    sufijo = ".ps3" if archivo.is_dir() and sistema.identificador == "ps3" else archivo.suffix
                    subcarpeta = archivo.relative_to(origen).parent
                salida = destino / subcarpeta / (nombre + sufijo)
                estado = NUEVO_LISTO if elegido else NUEVO_PENDIENTE
                coincidencias = []
                try:
                    nombre_seguro(nombre + sufijo)
                except ValueError:
                    estado = "Nombre inválido"
                else:
                    if es_windows:
                        elegido, estado = estado_windows(
                            candidatos, salida, objetivos, nombres, origen, biblioteca_windows
                        )
                    coincidencias = list(por_titulo.get(clave_titulo(nombre), ()))
                    if elegido in por_archivo:
                        coincidencias.extend(entrada for entrada in por_archivo[elegido] if entrada not in coincidencias)
                    if es_windows and not any(entrada.archivo for entrada in coincidencias):
                        for candidato in candidatos:
                            for entrada in por_ejecutable.get(candidato.name.casefold(), ()):
                                titulo = clave_titulo(nombre)
                                nombre_acceso = clave_titulo(entrada.ruta.stem)
                                if len(titulo) < 6 or not (titulo.startswith(nombre_acceso) or nombre_acceso.startswith(titulo)):
                                    continue
                                try:
                                    if mismo_archivo(candidato, entrada.archivo) and entrada not in coincidencias:
                                        coincidencias.append(entrada)
                                except OSError:
                                    continue
                    if coincidencias:
                        coincidencias.sort(key=lambda entrada: (entrada.archivo is None, entrada.ruta != salida))
                        instalada = coincidencias[0]
                        sugerido = candidato_windows(candidatos, instalada) if es_windows else candidatos[0]
                        if sugerido:
                            elegido = sugerido
                            try:
                                resultado = comparar_juego(sugerido, instalada, origen)
                                estado = YA_INSTALADO if resultado.estado == "Misma ruta" else resultado.estado
                            except OSError:
                                estado = "Nombre en uso · revisar"
                        else:
                            estado = "Nombre en uso · elegir archivo"
                    elif not es_windows:
                        if salida.exists():
                            estado = "Destino en uso"
                        elif requiere_importacion_manual(elegido):
                            estado = IMPORTACION_MANUAL
                    if copiar_windows and estado not in (NUEVO_LISTO, NUEVO_PENDIENTE):
                        por_copiar = juego_por_copiar(candidatos, salida, accesos, raiz)
                        if por_copiar:
                            elegido, estado = por_copiar[0], COPIAR_A_RETROBAT
                filas.append((nombre, candidatos, elegido, salida, estado, coincidencias))
            if not es_windows:
                copias = Counter(clave_juego(sistema, salida) for _, _, _, salida, estado, _ in filas
                                 if estado == NUEVO_LISTO)
                filas = [(nombre, candidatos, elegido, salida,
                          REPETIDO_ORIGEN if estado == NUEVO_LISTO and copias[clave_juego(sistema, salida)] > 1 else estado,
                          coincidencias)
                         for nombre, candidatos, elegido, salida, estado, coincidencias in filas]
            if es_windows:
                # Muestra también lo que no se puede importar todavía (ISO, comprimidos, carpetas sin .exe).
                for nombre, ruta, corto, largo in sin_ejecutable_windows(origen, juegos):
                    filas.append((nombre, [ruta], None, destino / (nombre + ".lnk"),
                                  f"{SIN_EJECUTABLE} · {corto}", largo))
            # Estilo de cada juego (Fighting, Casino…). Windows no tiene listas de estilos: se muestra «—».
            aviso = ""
            if es_windows or not filas:
                estilos, espanol = [gestor_cargar_estilos.SIN_DATO] * len(filas), {}
            else:
                informar(0, None, "Preparando las listas de estilos…")
                clasificador = gestor_cargar_estilos.crear_clasificador(raiz)
                archivos = [elegido or (candidatos[0] if candidatos else None)
                            for _, candidatos, elegido, _, _, _ in filas]
                estilos, espanol = gestor_cargar_estilos.estilos_de_filas(clasificador, sistema, origen, archivos,
                                                                          informar)
                aviso = gestor_cargar_estilos.aviso_estilos(clasificador, excluidos)
            return filas, estilos, espanol, aviso

        def mostrar(resultado):
            if self.parametros_revision() != parametros:
                return
            filas, estilos, espanol, aviso = resultado
            self.limpiar()
            self.estilos_es.update(espanol)
            for (nombre, candidatos, elegido, salida, estado, coincidencias), estilo in zip(filas, estilos):
                if estado.startswith(SIN_EJECUTABLE):
                    item = self.lista.insert("", "end", values=("", nombre, estilo, str(candidatos[0]), estado),
                                             tags=(SIN_EJECUTABLE,))
                    self.filas[item] = (candidatos, None, salida, estado)
                    self.notas[item] = coincidencias
                    self.estilos_fila[item] = estilo
                    continue
                item = self.lista.insert("", "end", values=("", nombre, estilo, elegido or "", estado),
                                         tags=(estado,))
                self.filas[item] = (candidatos, elegido, salida, estado)
                self.estilos_fila[item] = estilo
                if coincidencias:
                    self.coincidencias[item] = coincidencias
                self.pintar_marca(item)
            resumen = self.actualizar_resumen()
            self.estado.set((f"{resumen} {aviso}" if aviso else resumen) if filas
                            else "No se encontraron juegos compatibles en la carpeta elegida.")
            if self.oferta_importar and self.origen_detectado == parametros[:3]:
                self.oferta_importar = False
                if aviso and self.estilos_excluidos:
                    # No se importa solo: sin estilos, lo que el usuario excluyó (Casino…) se colaría.
                    messagebox.showinfo("Cargar sistemas", f"{aviso}" + chr(10) * 2 + "Marca los juegos a mano y pulsa "
                                        "«Importar marcados».", parent=self)
                    return
                listos = gestor_cargar_estilos.a_marcar(self.filas, self.estilos_fila, self.estilos_excluidos)
                if listos:
                    self.marcar_listos()
                    self.importar()
                elif filas:
                    self.ofrecer_bios(raiz, clave_sistema)

        self.limpiar()
        self.ejecutar(buscar, mostrar, "Verificando la carpeta y los juegos de RetroBat…", con_progreso=True)

    def mostrar_candidatos(self, _=None):
        seleccion = self.lista.selection()
        fila = self.filas.get(seleccion[0]) if len(seleccion) == 1 else None
        puede_elegir = fila is not None and fila[3] in (NUEVO_LISTO, NUEVO_PENDIENTE) and len(fila[0]) > 1
        self.ejecutables.configure(values=tuple(map(str, fila[0])) if puede_elegir else (),
                                  state="readonly" if puede_elegir else "disabled")
        self.candidato.set(str(fila[1]) if fila and fila[1] else "")
        puede_comparar = len(seleccion) == 1 and seleccion[0] in self.coincidencias
        self.boton_comparar.configure(state="normal" if puede_comparar else "disabled")
        resumen = self.actualizar_resumen()
        if len(seleccion) == 1 and seleccion[0] in self.notas:
            self.estado.set(f"{self.lista.set(seleccion[0], 'juego')}: {self.notas[seleccion[0]]}")
        elif seleccion and self.filas:
            self.estado.set(resumen)

    # ------------------------------------------------------------------ casillas «Traspasar»
    def se_puede_marcar(self, item):
        fila = self.filas.get(item)
        return fila is not None and fila[3] in (NUEVO_LISTO, REPETIDO_ORIGEN, COPIAR_A_RETROBAT)

    def pintar_marca(self, item):
        if item in self.filas:
            marca = ("☑" if item in self.marcados else "☐") if self.se_puede_marcar(item) else ""
            self.lista.set(item, "traspasar", marca)

    def alternar(self, items):
        if self.ocupado:
            return
        for item in items:
            if not self.se_puede_marcar(item):
                continue
            if item in self.marcados:
                self.marcados.discard(item)
            else:
                self.marcados.add(item)
            self.pintar_marca(item)
        self.estado.set(self.actualizar_resumen())

    def clic_traspasar(self, evento):
        item = self.lista.identify_row(evento.y)
        if item and self.lista.identify_column(evento.x) == "#1":
            self.lista.focus(item)
            self.lista.selection_set(item)
            self.alternar([item])
            return "break"

    def alternar_seleccion(self, _=None):
        self.alternar(self.lista.selection())
        return "break"

    def marcar_listos(self):
        # Salta los estilos que el usuario dejó fuera (botón «Estilos…»); a mano sí se pueden marcar.
        for item in gestor_cargar_estilos.a_marcar(self.filas, self.estilos_fila, self.estilos_excluidos):
            self.marcados.add(item)
            self.pintar_marca(item)
        self.estado.set(self.actualizar_resumen())

    def elegir_estilos(self):
        """Ventana para elegir qué estilos de juego se traen a RetroBat."""
        if self.ocupado:
            return
        conteo = gestor_cargar_estilos.contar_estilos(self.estilos_fila.values())
        if not conteo:
            messagebox.showinfo("Estilos", "Primero verifica una carpeta de juegos para ver sus estilos.", parent=self)
            return
        ventana = tk.Toplevel(self)
        ventana.title("Estilos de juego")
        ventana.transient(self)
        ventana.geometry("460x480")
        contenido = ttk.Frame(ventana, padding=12)
        contenido.pack(fill="both", expand=True)
        ttk.Label(contenido, wraplength=420, justify="left", text=(
            "Desmarca los estilos que no quieres traer a RetroBat. «Marcar listos» los saltará; "
            "igual puedes marcar a mano un juego suelto.")).pack(anchor="w", pady=(0, 8))
        marco = ttk.Frame(contenido)
        marco.pack(fill="both", expand=True)
        lienzo = tk.Canvas(marco, highlightthickness=0)
        barra = ttk.Scrollbar(marco, command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        lienzo.pack(side="left", fill="both", expand=True)
        lista = ttk.Frame(lienzo)
        lienzo.create_window((0, 0), window=lista, anchor="nw")
        lista.bind("<Configure>", lambda _: lienzo.configure(scrollregion=lienzo.bbox("all")))
        variables = {}
        for nombre, cantidad, marcado in gestor_cargar_estilos.opciones(conteo, self.estilos_excluidos):
            variable = tk.BooleanVar(ventana, value=marcado)
            variables[nombre] = variable
            texto = gestor_cargar_estilos.texto_opcion(nombre, cantidad, self.estilos_es.get(nombre, ""))
            ttk.Checkbutton(lista, text=texto, variable=variable).pack(anchor="w", pady=1)
            if nombre == gestor_cargar_estilos.NO_ES_JUEGO:
                ttk.Label(lista, text=gestor_cargar_estilos.NOTA_NO_ES_JUEGO, wraplength=380, justify="left",
                          foreground="#805400").pack(anchor="w", padx=(22, 0), pady=(0, 4))
        botones = ttk.Frame(contenido)
        botones.pack(fill="x", pady=(10, 0))

        def todos(valor):
            for variable in variables.values():
                variable.set(valor)

        def aceptar():
            desmarcados = {nombre for nombre, variable in variables.items() if not variable.get()}
            ventana.destroy()
            self.aplicar_estilos_excluidos(desmarcados)

        ttk.Button(botones, text="Marcar todos", command=lambda: todos(True)).pack(side="left")
        ttk.Button(botones, text="Desmarcar todos", command=lambda: todos(False)).pack(side="left", padx=6)
        ttk.Button(botones, text="Cancelar", command=ventana.destroy).pack(side="right")
        ttk.Button(botones, text="Aceptar", command=aceptar).pack(side="right", padx=6)
        ventana.variables = variables
        ventana.aceptar = aceptar
        self.ventana_estilos = ventana

    def aplicar_estilos_excluidos(self, desmarcados):
        """Guarda los estilos que no se traen y quita su marca en la lista."""
        presentes = {estilo for estilo in self.estilos_fila.values() if estilo != gestor_cargar_estilos.SIN_DATO}
        self.estilos_excluidos = gestor_cargar_estilos.combinar_excluidos(self.estilos_excluidos, presentes,
                                                                          desmarcados)
        try:
            gestor_cargar_estilos.guardar_excluidos(self.preferencias, self.estilos_excluidos)
        except OSError as error:
            messagebox.showwarning("Estilos", f"No se pudo guardar la elección para la próxima vez: {error}",
                                   parent=self)
        for item in list(self.marcados):
            if self.estilos_fila.get(item) in self.estilos_excluidos:
                self.marcados.discard(item)
                self.pintar_marca(item)
        self.estado.set(self.actualizar_resumen())

    def desmarcar(self):
        self.marcados.clear()
        for item in self.filas:
            self.pintar_marca(item)
        self.estado.set(self.actualizar_resumen())

    def elegir_ejecutable(self, _):
        seleccion = self.lista.selection()
        if len(seleccion) != 1:
            return
        item = seleccion[0]
        candidatos, _, salida, estado = self.filas[item]
        elegido = Path(self.candidato.get())
        if elegido not in candidatos or estado not in (NUEVO_LISTO, NUEVO_PENDIENTE):
            return
        self.filas[item] = (candidatos, elegido, salida, NUEVO_LISTO)
        self.lista.set(item, "archivo", str(elegido))
        self.lista.set(item, "estado", NUEVO_LISTO)
        self.lista.item(item, tags=(NUEVO_LISTO,))
        self.marcados.add(item)  # al elegir el ejecutable, el juego queda marcado para traspasar
        self.pintar_marca(item)
        self.estado.set(self.actualizar_resumen())

    def comparar_seleccion(self):
        seleccion = self.lista.selection()
        if self.ocupado or len(seleccion) != 1 or seleccion[0] not in self.coincidencias:
            return
        item = seleccion[0]
        candidatos, elegido, _, _ = self.filas[item]
        coincidencias = self.coincidencias[item]
        raiz = self.raiz_retrobat()
        origen = Path(self.origen.get())
        ventana = tk.Toplevel(self)
        ventana.title(f"Comparar copias · {self.lista.set(item, 'juego')}")
        ventana.geometry("1020x325")
        contenido = ttk.Frame(ventana, padding=12)
        contenido.pack(fill="both", expand=True)
        contenido.columnconfigure(1, weight=1)
        archivo_instalado = tk.StringVar(ventana, value=str(coincidencias[0].ruta))
        archivo_origen = tk.StringVar(ventana, value=str(elegido) if elegido in candidatos else "")
        detalle = tk.StringVar(ventana, value="Selecciona los archivos que deseas comparar.")
        por_ruta = {str(entrada.ruta): entrada for entrada in coincidencias}
        for fila, (titulo, variable, valores) in enumerate((
            ("En RetroBat", archivo_instalado, tuple(por_ruta)),
            ("Archivo de origen", archivo_origen, tuple(map(str, candidatos))),
        )):
            ttk.Label(contenido, text=titulo).grid(row=fila, column=0, sticky="w")
            selector = ttk.Combobox(contenido, textvariable=variable, values=valores, state="readonly")
            selector.grid(row=fila, column=1, sticky="ew", padx=(8, 0), pady=5)
        ttk.Label(contenido, textvariable=detalle, wraplength=960, justify="left").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=12
        )
        botones = ttk.Frame(contenido)
        botones.grid(row=3, column=0, columnspan=2, sticky="w")
        resultado = None

        def invalidar(*_):
            nonlocal resultado
            resultado = None
            reemplazar.configure(state="disabled")
            detalle.set("Vuelve a verificar el contenido de la selección.")

        def verificar():
            if self.ocupado or not archivo_origen.get():
                return
            actual = por_ruta[archivo_instalado.get()]
            candidato = Path(archivo_origen.get())
            invalidar()
            detalle.set("Verificando archivos y midiendo sus tamaños…")

            def mostrar(comparacion):
                nonlocal resultado
                if not ventana.winfo_exists() or (str(actual.ruta), str(candidato)) != (
                        archivo_instalado.get(), archivo_origen.get()):
                    return
                resultado = comparacion
                nuevo, instalado = comparacion.bytes_origen, comparacion.bytes_instalados
                cambio = ""
                if nuevo is not None and instalado is not None:
                    if nuevo != instalado:
                        signo = "+" if nuevo > instalado else "−"
                        cambio = f" · diferencia: {signo}{tamano_visible(abs(nuevo - instalado))}"
                    else:
                        cambio = " · mismo tamaño"
                puede = se_puede_reemplazar(comparacion)
                nota = "" if puede or comparacion.estado == "Misma ruta" else "\nEste formato requiere reemplazo manual."
                detalle.set(
                    f"{comparacion.estado}\n{comparacion.evidencia}\n"
                    f"Destino actual: {actual.archivo or 'No disponible'}\n"
                    f"{comparacion.unidades}: en RetroBat {tamano_visible(instalado)} · "
                    f"origen {tamano_visible(nuevo)}{cambio}{nota}"
                )
                reemplazar.configure(state="normal" if puede else "disabled")

            self.ejecutar(lambda: comparar_juego(candidato, actual, origen, medir_paquetes=True),
                          mostrar, "Verificando las dos copias…")

        def aplicar():
            comparacion = resultado
            if comparacion is None or self.ocupado:
                return
            destino = comparacion.instalada.ruta
            if comparacion.instalada.sistema.identificador == "windows":
                accion = "Se copiará el juego nuevo y se cambiará el acceso. Los archivos anteriores del juego se conservan."
            else:
                accion = "La ROM anterior quedará en un respaldo."
            if not messagebox.askyesno("Reemplazar copia", f"¿Reemplazar {destino}?\n\n{accion}", parent=ventana):
                return

            def terminar(respaldo):
                if ventana.winfo_exists():
                    ventana.destroy()
                messagebox.showinfo("Reemplazo terminado", f"Respaldo de la entrada anterior:\n{respaldo}", parent=self)
                if Path(self.raiz.get()) == raiz:
                    self.previsualizar()

            self.ejecutar(lambda informar: reemplazar_entrada(raiz, origen, comparacion, informar), terminar,
                          "Preparando el respaldo y la copia nueva…", con_progreso=True)

        ttk.Button(botones, text="Verificar contenido", command=verificar).pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Conservar la instalada", command=ventana.destroy).pack(side="left", padx=(0, 6))
        reemplazar = ttk.Button(botones, text="Reemplazar con esta copia…", state="disabled", command=aplicar)
        reemplazar.pack(side="left")
        archivo_instalado.trace_add("write", invalidar)
        archivo_origen.trace_add("write", invalidar)
        if elegido in candidatos:
            verificar()

    def importar(self):
        if self.ocupado:
            return
        if bloqueo := self.carga_bloqueada():
            messagebox.showwarning("Cargar sistemas", bloqueo, parent=self)
            return
        parametros = self.parametros_revision()
        carpeta_externa = self.origen_detectado == parametros[:3]
        clave_sistema = parametros[2]
        sistema = self.sistemas.get(clave_sistema)
        if sistema is None:
            return
        es_windows = sistema.identificador == "windows"
        filas = [(item, self.filas[item]) for item in self.lista.get_children()
                 if item in self.marcados and self.se_puede_marcar(item)]
        if not filas:
            messagebox.showinfo("Importar", "Marca en la columna «Traspasar» los juegos que quieres copiar "
                                "(o pulsa Marcar listos).", parent=self)
            return
        try:
            raiz = self.raiz_retrobat()
        except ValueError as error:
            messagebox.showerror("Importar", str(error), parent=self)
            return
        biblioteca_windows = raiz / "library" / "windows"
        origen = Path(parametros[1])
        carpeta_sistema = sistema.carpeta
        titulo_sistema = sistema.nombre
        # Los juegos de Windows de fuera de RetroBat se copian completos; solo se enlazan si ya están dentro.
        copiar_windows = es_windows and fuera_de_retrobat(origen, raiz)
        destino = carpeta_sistema / parametros[3] if parametros[3] else carpeta_sistema
        if not es_windows and len({clave_juego(sistema, fila[2]) for _, fila in filas}) != len(filas):
            messagebox.showinfo("Juegos repetidos", "Marca una sola copia de cada juego repetido.", parent=self)
            return
        titulo = f"Carpeta externa de {titulo_sistema}" if carpeta_externa else f"Importar a {titulo_sistema}"
        nombres_marcados = [self.lista.set(item, "juego") for item, _ in filas]
        lista_juegos = "\n".join(f"• {nombre}" for nombre in nombres_marcados[:12])
        if len(nombres_marcados) > 12:
            lista_juegos += f"\n… y {len(nombres_marcados) - 12} más."
        if copiar_windows:
            pregunta = (
                f"¿Copiar {len(filas)} juegos nuevos a {biblioteca_windows} "
                f"y crear sus accesos directos en {destino}?"
            )
        elif es_windows:
            pregunta = f"¿Crear accesos directos para {len(filas)} juegos nuevos en {destino}?"
        else:
            pregunta = f"¿Copiar {len(filas)} juegos nuevos a {destino}?"
        if not messagebox.askyesno(titulo, f"{pregunta}\n\n{lista_juegos}", parent=self):
            if carpeta_externa:
                self.ofrecer_bios(raiz, clave_sistema)
            return

        def importar_filas(informar):
            resultados = []
            if es_windows:
                objetivos, nombres = accesos_windows(carpeta_sistema)
            else:
                existentes = nombres_instalados(sistema)
            fase = "Creando accesos directos…" if es_windows and not copiar_windows else "Copiando juegos…"
            tamanos = []
            for _, (_, elegido, destino, _) in filas:
                tamano = 0
                try:
                    if copiar_windows:
                        paquete, _, _ = ubicacion_juego_windows(origen, elegido, biblioteca_windows, destino.stem)
                        tamano = tamanio_copia(paquete)
                    elif not es_windows:
                        tamano = tamanio_copia(elegido)
                        if sistema.es_mame:
                            tamano += sum(disco.stat().st_size for disco in discos_mame(elegido))
                except OSError:
                    # La importación de esta fila comunicará el error específico.
                    pass
                tamanos.append(tamano + 1)
            total = sum(tamanos)
            procesado = 0
            informar(0, total, fase)
            for (item, (candidatos, elegido, destino, estado_fila)), tamano in zip(filas, tamanos):
                copiado = 0

                def avanzar(bytes_copiados):
                    nonlocal copiado
                    copiado += bytes_copiados
                    informar(procesado + min(copiado, tamano - 1), total, fase)

                try:
                    if es_windows and estado_fila == COPIAR_A_RETROBAT:
                        por_copiar = juego_por_copiar(candidatos, destino, destinos_accesos_windows(carpeta_sistema),
                                                      raiz)
                        if por_copiar is None:
                            raise ValueError("El acceso del juego cambió. Pulsa «Verificar» otra vez.")
                        elegido = copiar_y_reemplazar_acceso(origen, por_copiar[0], biblioteca_windows,
                                                             por_copiar[1], avanzar)
                        resultados.append((item, elegido, "Importado", None))
                        continue
                    if es_windows:
                        registrado, estado = estado_windows(
                            candidatos, destino, objetivos, nombres, origen, biblioteca_windows
                        )
                        if estado not in (NUEVO_LISTO, NUEVO_PENDIENTE):
                            resultados.append((item, registrado, estado, None))
                            continue
                        if not elegido.is_file():
                            raise FileNotFoundError(f"El ejecutable ya no existe: {elegido}")
                        if copiar_windows:
                            elegido = copiar_juego_windows(origen, elegido, biblioteca_windows, destino, avanzar)
                        else:
                            shortcut(elegido, destino)
                        objetivos.add(elegido.resolve())
                        nombres[destino.name.casefold()] = True
                    else:
                        nombre = clave_juego(sistema, destino)
                        if nombre in existentes:
                            resultados.append((item, elegido, YA_INSTALADO, None))
                            continue
                        copiar_rom(sistema, elegido, destino, avanzar)
                        existentes.add(nombre)
                    resultados.append((item, elegido, "Importado", None))
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    resultados.append((item, elegido, "Error", f"{destino.name}: {error}"))
                finally:
                    procesado += tamano
                    informar(procesado, total, fase)
            return resultados

        def terminar(resultados):
            errores = []
            for item, archivo, estado, detalle in resultados:
                if item in self.filas:
                    candidatos, _, destino, _ = self.filas[item]
                    estado_visible = YA_INSTALADO if estado == "Importado" else estado
                    self.filas[item] = candidatos, archivo, destino, estado_visible
                    self.lista.item(item, tags=(estado_visible,))
                    self.lista.set(item, "archivo", str(archivo) if archivo else "")
                    self.lista.set(item, "estado", estado_visible)
                    if estado == "Importado":
                        self.marcados.discard(item)
                    self.pintar_marca(item)
                if detalle:
                    errores.append(detalle)
            importados = sum(estado == "Importado" for _, _, estado, _ in resultados)
            if importados:
                self.panel_biblioteca.raiz = None  # se vuelve a leer al abrir la Biblioteca
            if self.filas:
                self.estado.set(f"{importados} importados · {self.actualizar_resumen()}")
                self.mostrar_candidatos()
            else:
                self.estado.set(f"{importados} importados · {len(errores)} errores")
            if errores:
                self.informe("Errores de importación", errores)
            if self.sistemas.get(self.sistema.get()) == sistema:
                self.cargar_categorias()
            if carpeta_externa and self.parametros_revision() == parametros:
                self.ofrecer_bios(raiz, clave_sistema)

        self.ejecutar(importar_filas, terminar, "Preparando la importación…", con_progreso=True)

    def revisar_complementos(self):
        """Instala FFmpeg en segundo plano si falta: lo descarga o, sin internet, usa la copia incluida."""
        if gestor_complementos.ruta_ffmpeg() is not None and getattr(self, "_ffmpeg_revisado", False):
            return
        self._ffmpeg_revisado = True
        faltaba = gestor_complementos.ruta_ffmpeg() is None
        avance = {"texto": "", "fin": None}

        def trabajar():
            try:
                avance["fin"] = ("ok", gestor_complementos.instalar_ffmpeg(
                    informar=lambda texto: avance.__setitem__("texto", texto)))
            except Exception as error:  # se informa en la barra de estado, sin cerrar el Gestor
                avance["fin"] = ("error", str(error) or type(error).__name__)

        def consultar():
            if avance["fin"] is None:
                if faltaba and avance["texto"] and not self.ocupado:
                    self.estado.set(f"Complemento FFmpeg: {avance['texto']}")
                self.after(500, consultar)
                return
            resultado, detalle = avance["fin"]
            if resultado == "error":
                self.estado.set(f"No se pudo instalar el complemento FFmpeg: {detalle}")
            elif detalle != "instalado" and not self.ocupado:
                origen = "descargado de internet" if detalle == "internet" else "instalado desde el Gestor (sin internet)"
                self.estado.set(f"Complemento FFmpeg listo: {origen}.")

        threading.Thread(target=trabajar, name="complemento-ffmpeg", daemon=True).start()
        self.after(500, consultar)
        if faltaba and self.boton_instalar_retrobat.instate(["disabled"]):
            messagebox.showinfo(TITULO, (
                "El Gestor necesita el complemento FFmpeg para convertir música m4a, aac, wma y opus a OGG." + chr(10) * 2 +
                "Se está instalando en segundo plano: si hay internet se descarga y, si no, se instala la copia "
                "que trae el Gestor. Puedes seguir usándolo mientras tanto."), parent=self)

    def abrir_ruta(self, ruta):
        """Abre un archivo o una carpeta local con el programa que Windows tenga asociado."""
        try:
            os.startfile(ruta)
        except OSError as error:
            messagebox.showerror(TITULO, f"No se pudo abrir {ruta}: {error}", parent=self)

    def informe(self, titulo, lineas, enlaces=()):
        ventana = tk.Toplevel(self)
        ventana.title(titulo)
        ventana.geometry("780x380")
        if enlaces:
            botones = ttk.Frame(ventana, padding=8)
            botones.pack(side="bottom", fill="x")
            for nombre, url in enlaces:
                abrir = webbrowser.open if "://" in url else self.abrir_ruta
                ttk.Button(botones, text=nombre, command=lambda destino=url, a=abrir: a(destino)).pack(
                    side="left", padx=(0, 6)
                )
        texto = tk.Text(ventana, wrap="word", padx=12, pady=12)
        scroll = ttk.Scrollbar(ventana, command=texto.yview)
        texto.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        texto.pack(fill="both", expand=True)
        texto.insert("1.0", "\n".join(lineas) or "Sin resultados.")
        texto.configure(state="disabled")

    def operar(self, accion):
        if self.ocupado:
            return
        try:
            accion(self.raiz_retrobat())
        except (OSError, ValueError, ParseError) as error:
            messagebox.showerror("RetroBat", str(error), parent=self)

    def ver_duplicados(self):
        def revisar(raiz):
            sistemas = sistemas_instalados(raiz)
            self.ejecutar(lambda informar: buscar_duplicados(sistemas, informar),
                          lambda grupos: self.gestionar_duplicados(raiz, grupos),
                          "Buscando copias en la biblioteca…", con_progreso=True)
        self.operar(revisar)

    def gestionar_duplicados(self, raiz, grupos):
        from gestor_diagnostico_mame import diagnosticar
        import gestor_duplicados_registro as registro_dup

        raiz = raiz.resolve()
        ventana = tk.Toplevel(self)
        if self.winfo_viewable():
            ventana.transient(self)
        ventana.title("Gestionar duplicados de RetroBat")
        ventana.geometry("1220x660")
        ventana.minsize(780, 420)
        ttk.Label(
            ventana, padding=8, wraplength=1050,
            text="Doble clic sobre la copia que quieres dejar: queda en RetroBat y las demás del grupo pasan a "
                 "«Fuera del sistema» (se ocultan del menú, sus archivos siguen en el disco). Desde esa lista puedes "
                 "volver a ingresarlas. Las decisiones se guardan dentro de este RetroBat, así siguen en cualquier PC.",
        ).pack(fill="x")
        opciones_vista = ttk.Frame(ventana, padding=(8, 0, 8, 6))
        opciones_vista.pack(fill="x")
        vista = tk.StringVar(ventana, value="pendientes")
        titulos_vista = {clave: tk.StringVar(ventana) for clave in ("pendientes", "decididos", "fuera")}
        for clave, titulo in titulos_vista.items():
            ttk.Radiobutton(opciones_vista, textvariable=titulo, value=clave, variable=vista).pack(side="left", padx=(0, 14))
        filtros = ttk.Frame(ventana, padding=(8, 0, 8, 6))
        filtros.pack(fill="x")
        filtro = tk.StringVar(ventana)
        ttk.Label(filtros, text="Buscar título o sistema").pack(side="left", padx=(0, 8))
        ttk.Entry(filtros, textvariable=filtro, width=45).pack(side="left")
        resumen = tk.StringVar(ventana)
        ttk.Label(filtros, textvariable=resumen).pack(side="right")
        fase_duplicados = tk.StringVar(ventana)
        ttk.Label(ventana, textvariable=fase_duplicados, padding=(8, 2)).pack(side="bottom", fill="x")
        acciones = ttk.Frame(ventana, padding=8)
        acciones.pack(side="bottom", fill="x")
        cuerpo = ttk.Frame(ventana, padding=(8, 0, 8, 0))
        cuerpo.pack(fill="both", expand=True)
        cuerpo.rowconfigure(0, weight=1)
        cuerpo.columnconfigure(0, weight=1)
        tabla = ttk.Treeview(cuerpo, show="tree headings", selectmode="browse",
                             columns=("conservar", "arranque", "sistema", "tamano", "decision", "motivo", "ruta", "destino"))
        for campo, titulo, ancho in (("#0", "Juego / versión", 295), ("conservar", "Conservar", 86),
                                     ("arranque", "Última prueba", 154), ("sistema", "Sistema", 115), ("tamano", "Tamaño", 94),
                                     ("decision", "Decisión", 150), ("motivo", "Motivo", 345), ("ruta", "Entrada de RetroBat", 430),
                                     ("destino", "Archivo o destino", 430)):
            tabla.heading(campo, text=titulo)
            tabla.column(campo, width=ancho, minwidth=70, stretch=False,
                         anchor="center" if campo == "conservar" else "w")
        vertical = ttk.Scrollbar(cuerpo, command=tabla.yview)
        horizontal = ttk.Scrollbar(cuerpo, orient="horizontal", command=tabla.xview)
        tabla.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tabla.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        tabla.tag_configure("grupo", background="#EDF2F8")
        tabla.tag_configure("conservar", foreground="#17643D")
        tabla.tag_configure("retirar", foreground="#854021")
        por_fila, por_grupo = {}, {}
        recomendaciones = {}
        tabla.tag_configure("no retirar", foreground="#a31424")
        tabla.tag_configure("fuera del sistema", foreground="#6B6B6B")
        rutas_protegidas = {
            entrada.ruta for grupo in grupos if any(e.sistema.es_mame for e in grupo.entradas)
            for entrada in grupo.entradas
        }
        clave_preferencia = "duplicados_conservar"
        instalacion = raiz.as_posix().casefold()

        def clave_entrada(ruta):
            return ruta.relative_to(raiz).as_posix().casefold()

        def preferencias_duplicados():
            datos = gestor_cargar_estilos.leer_preferencias(self.preferencias)
            actuales = datos.get(clave_preferencia)
            actuales = dict(actuales) if isinstance(actuales, dict) else {}
            anteriores = datos.get("duplicados_mame_conservar")
            anteriores = anteriores if isinstance(anteriores, dict) else {}
            guardadas = actuales.get(instalacion, anteriores.get(instalacion))
            claves = {ruta for ruta in guardadas if isinstance(ruta, str)} if isinstance(guardadas, list) else set()
            return actuales, claves

        _, claves_locales = preferencias_duplicados()
        registro = registro_dup.leer_registro(raiz)
        if claves_locales - registro["conservar"] - registro["fuera"]:
            # Marcas de versiones anteriores, guardadas solo en este PC: pasan al registro del disco.
            try:
                registro_dup.guardar_registro(raiz, registro["conservar"] | (claves_locales - registro["fuera"]),
                                              registro["fuera"], "marcas traídas de este PC",
                                              claves_locales - registro["conservar"] - registro["fuera"])
                registro = registro_dup.leer_registro(raiz)
            except OSError:
                registro["conservar"] |= claves_locales - registro["fuera"]
        marcadas = {e.ruta for grupo in grupos for e in grupo.entradas if clave_entrada(e.ruta) in registro["conservar"]}
        fuera = {e.ruta for grupo in grupos for e in grupo.entradas if clave_entrada(e.ruta) in registro["fuera"]}
        # Lo que ya se ocultó con una versión anterior del Gestor también cuenta como fuera del sistema.
        fuera |= registro_dup.ocultas_en_catalogos(grupos) - marcadas

        def seleccion_grupo(grupo):
            return frozenset(e.ruta for e in grupo.entradas if e.ruta in marcadas)

        def decidido(grupo):
            return bool(seleccion_grupo(grupo)) or any(e.ruta in fuera for e in grupo.entradas)

        def guardar_marcas(grupo, nuevas):
            seleccion_anterior = seleccion_grupo(grupo)
            decidido_antes = decidido(grupo)
            actual = registro_dup.leer_registro(raiz)
            claves = actual["conservar"]
            claves.difference_update(clave_entrada(ruta) for ruta in seleccion_anterior - nuevas)
            claves.update(clave_entrada(ruta) for ruta in nuevas - seleccion_anterior)
            try:
                registro_dup.guardar_registro(raiz, claves, actual["fuera"])
                preferencias, locales = preferencias_duplicados()
                if instalacion in preferencias:
                    # El registro del disco reemplaza a las marcas que antes quedaban solo en este PC.
                    del preferencias[instalacion]
                    gestor_cargar_estilos.actualizar_preferencias(self.preferencias, {clave_preferencia: preferencias})
            except OSError as error:
                messagebox.showerror("Guardar versiones", f"No se pudo guardar la elección.\n\n{error}", parent=ventana)
                return
            marcadas.difference_update(seleccion_anterior)
            marcadas.update(nuevas)
            if decidido_antes == decidido(grupo):
                actualizar_decisiones()
            else:
                fase_duplicados.set("Elección guardada en Decididos." if nuevas else "Grupo devuelto a Pendientes.")
                cargar_lista()

        def actualizar_decisiones(*_):
            grupo_activo = grupo_seleccionado()
            _, retirar = plan_duplicados([grupo_activo], marcadas) if grupo_activo else ([], [])
            motivo_proteccion = motivo_retiro_duplicados(grupo_activo.entradas) if grupo_activo else None
            pendientes = {entrada.ruta for entrada in retirar}
            for item, entrada in por_fila.items():
                marcada = entrada.ruta in marcadas
                decision = "Conservar" if marcada else "Retirar" if entrada.ruta in pendientes else "Por decidir"
                motivo = ""
                grupo = por_grupo[tabla.parent(item)]
                if entrada.ruta in rutas_protegidas:
                    prueba = diagnostico_entrada(self.diagnosticos_mame, entrada)
                    estado = prueba["estado"] if prueba else "sin_probar"
                    decision = "Conservar" if marcada else "Protegida"
                    tabla.set(item, "arranque", {
                        "arranca": "Arranque comprobado", "falla": "Falla al iniciar",
                        "verificado": "Auditoría correcta", "sin_probar": "Sin probar",
                    }.get(estado, "Sin probar"))
                    motivo = prueba["motivo"] if prueba else ""
                    if grupo in recomendaciones:
                        elegidas, resultado = recomendaciones[grupo]
                        decision_revision, motivo_revision = resultado[entrada.ruta]
                        if decision_revision == "No retirar" or seleccion_grupo(grupo) == elegidas:
                            decision = decision_revision
                            motivo = " · ".join(filter(None, (motivo_revision, motivo)))
                elif grupo == grupo_activo and motivo_proteccion:
                    decision = "No retirar"
                    motivo = motivo_proteccion
                if entrada.ruta in fuera:
                    decision = "Fuera del sistema"
                    motivo = "Oculta por selección. Usa «Volver a ingresar» para recuperarla."
                tabla.set(item, "motivo", motivo)
                tabla.set(item, "conservar", "☑" if marcada else "☐")
                tabla.set(item, "decision", decision)
                tabla.item(item, tags=(decision.casefold(),))
            habilitar_prueba()

        def cargar_lista(*_):
            consulta = clave_titulo(filtro.get())
            actual = grupo_seleccionado()
            padres_anteriores = list(por_grupo.values())
            indice_anterior = padres_anteriores.index(actual) if actual in padres_anteriores else 0
            modo = vista.get()
            decididos = {grupo for grupo in grupos if decidido(grupo)}
            con_fuera = [grupo for grupo in grupos if any(e.ruta in fuera for e in grupo.entradas)]
            titulos_vista["pendientes"].set(f"Pendientes ({len(grupos) - len(decididos)})")
            titulos_vista["decididos"].set(f"Decididos ({len(decididos)})")
            titulos_vista["fuera"].set(f"Fuera del sistema por selección ({sum(1 for g in grupos for e in g.entradas if e.ruta in fuera)})")
            tabla.delete(*tabla.get_children())
            por_fila.clear()
            por_grupo.clear()
            for grupo in grupos:
                if modo == "fuera":
                    if grupo not in con_fuera:
                        continue
                elif (grupo in decididos) != (modo == "decididos"):
                    continue
                coincidencias = (grupo.nombre, *(entrada.ruta.stem for entrada in grupo.entradas),
                                 *(entrada.sistema.nombre for entrada in grupo.entradas))
                if consulta and not any(consulta in clave_titulo(nombre) for nombre in coincidencias):
                    continue
                padre = tabla.insert("", "end", text=grupo.nombre, open=True, tags=("grupo",),
                                     values=("", "", "", "", "", grupo.evidencia, f"{len(grupo.entradas)} copias", ""))
                por_grupo[padre] = grupo
                for entrada in grupo.entradas:
                    if modo == "fuera" and entrada.ruta not in fuera:
                        continue
                    item = tabla.insert(padre, "end", text=entrada.ruta.name, values=(
                        "", "", entrada.sistema.nombre, tamano_visible(entrada.bytes), "", "", str(entrada.ruta),
                        str(entrada.archivo) if entrada.archivo else "Destino no encontrado",
                    ))
                    por_fila[item] = entrada
            if por_grupo and actual is not None:
                padres = list(por_grupo)
                fila = next((id_fila for id_fila in padres if por_grupo[id_fila] == actual),
                            padres[min(indice_anterior, len(padres) - 1)])
                tabla.selection_set(fila)
                tabla.focus(fila)
                tabla.see(fila)
            actualizar_decisiones()

        def alternar(item):
            if self.ocupado or item not in por_fila:
                return
            ruta = por_fila[item].ruta
            grupo = por_grupo[tabla.parent(item)]
            guardar_marcas(grupo, seleccion_grupo(grupo) ^ {ruta})

        def marcar_casilla(evento):
            item = tabla.identify_row(evento.y)
            if tabla.identify_column(evento.x) == "#1" and item in por_fila:
                tabla.focus(item)
                tabla.selection_set(item)
                tabla.focus_set()
                alternar(item)
                return "break"

        def marcar_con_teclado(_):
            alternar(tabla.focus())
            return "break"

        def dejar_solo_esta(evento):
            item = tabla.identify_row(evento.y)
            if self.ocupado or item not in por_fila or tabla.identify_column(evento.x) == "#1":
                return
            entrada = por_fila[item]
            if vista.get() == "fuera":
                volver_a_ingresar([entrada])
                return "break"
            grupo = por_grupo[tabla.parent(item)]
            if entrada.ruta not in fuera and seleccion_grupo(grupo) == {entrada.ruta} and all(
                    e.ruta in fuera for e in grupo.entradas if e.ruta != entrada.ruta):
                return "break"

            def terminar(_):
                rutas_grupo = {e.ruta for e in grupo.entradas}
                marcadas.difference_update(rutas_grupo)
                marcadas.add(entrada.ruta)
                fuera.difference_update(rutas_grupo)
                fuera.update(rutas_grupo - {entrada.ruta})
                if ventana.winfo_exists():
                    cargar_lista()
                    fase_duplicados.set(
                        f"«{grupo.nombre}»: queda {entrada.sistema.nombre} ({entrada.ruta.name}). "
                        f"{len(rutas_grupo) - 1} copia(s) pasaron a «Fuera del sistema». Abre RetroBat de nuevo para verlo.")

            ejecutar_en_ventana(lambda: registro_dup.sacar_del_sistema(raiz, grupo, {entrada.ruta}), terminar,
                                f"Dejando {entrada.ruta.name} de {entrada.sistema.nombre} en RetroBat…")
            return "break"

        def volver_a_ingresar(entradas=None):
            if self.ocupado:
                return
            if entradas is None:
                item = tabla.focus()
                if item in por_fila:
                    entradas = [por_fila[item]] if por_fila[item].ruta in fuera else []
                else:
                    grupo = por_grupo.get(item)
                    entradas = [e for e in grupo.entradas if e.ruta in fuera] if grupo else []
            entradas = [e for e in entradas if e.ruta in fuera]
            if not entradas:
                return

            def terminar(_):
                fuera.difference_update(e.ruta for e in entradas)
                marcadas.update(e.ruta for e in entradas)
                if ventana.winfo_exists():
                    cargar_lista()
                    fase_duplicados.set(f"{len(entradas)} copia(s) volvieron a RetroBat. Abre RetroBat de nuevo para verlas.")

            ejecutar_en_ventana(lambda: registro_dup.reingresar(raiz, entradas), terminar,
                                "Volviendo a ingresar copias en RetroBat…")

        def marcar_sistema():
            item = tabla.focus()
            if not self.ocupado and item in por_fila:
                sistema = por_fila[item].sistema
                grupo = por_grupo[tabla.parent(item)]
                rutas = {entrada.ruta for entrada in grupo.entradas if entrada.sistema == sistema}
                guardar_marcas(grupo, seleccion_grupo(grupo) | rutas)

        def grupo_seleccionado():
            item = next(iter(tabla.selection()), "")
            return por_grupo.get(tabla.parent(item) if item in por_fila else item)

        def habilitar_prueba(*_):
            grupo = grupo_seleccionado()
            disponible = grupo and any(e.sistema.es_mame for e in grupo.entradas)
            arcade_activo = disponible and not self.ocupado
            item = tabla.focus()
            hay_fuera = (por_fila[item].ruta in fuera if item in por_fila
                         else bool(grupo) and any(e.ruta in fuera for e in grupo.entradas))
            reingresar_boton.configure(state="normal" if hay_fuera and not self.ocupado else "disabled")
            probar.configure(state="normal" if arcade_activo else "disabled")
            revisar.configure(state="normal" if arcade_activo else "disabled")
            pendiente = seleccion_grupo(grupo) if disponible else plan_duplicados([grupo], marcadas)[1] if grupo else []
            aplicar.configure(state="normal" if pendiente and not self.ocupado else "disabled")
            cantidad = f"{len(por_grupo)} de {len(grupos)} grupos" if len(por_grupo) != len(grupos) else f"{len(grupos)} grupos"
            estado = f"{len(pendiente)} marcadas en {grupo.nombre}" if disponible else f"{len(pendiente)} por retirar"
            resumen.set(f"{cantidad} · {estado}")

        def ejecutar_en_ventana(tarea, terminar, mensaje, *, con_progreso=False):
            def mostrar(fase):
                if ventana.winfo_exists():
                    fase_duplicados.set(fase)
                    habilitar_prueba()

            def listo(resultado):
                if ventana.winfo_exists():
                    mostrar("Listo")
                    terminar(resultado)

            self.ejecutar(tarea, listo, mensaje, con_progreso=con_progreso, padre_dialogos=ventana,
                          mostrar_fase=mostrar, al_fallar=lambda: mostrar("La operación falló."))

        def revisar_grupo():
            grupo = grupo_seleccionado()
            if self.ocupado or not grupo:
                return
            elegidas = seleccion_grupo(grupo)

            def terminar(resultado):
                if ventana.winfo_exists():
                    recomendaciones[grupo] = (elegidas, resultado)
                    actualizar_decisiones()

            diagnosticos = dict(self.diagnosticos_mame)
            ejecutar_en_ventana(lambda informar: recomendar_duplicados_arcade(
                raiz, grupo, elegidas, informar, diagnosticos=diagnosticos),
                          terminar, "Revisando dependencias del grupo…", con_progreso=True)

        def probar_grupo():
            grupo = grupo_seleccionado()
            if self.ocupado or not grupo:
                return
            copias = [e for e in grupo.entradas if e.sistema.es_mame]

            def tarea(informar):
                resultados = []
                for indice, entrada in enumerate(copias):
                    informar(indice, len(copias), f"Probando {entrada.ruta.name} ({indice + 1} de {len(copias)})…")
                    try:
                        marca = marca_archivo(entrada.ruta)
                        if marca != entrada.marca:
                            raise ValueError("La copia cambió. Actualiza la búsqueda de duplicados.")
                        resultado = diagnosticar(raiz, entrada.ruta, probar=True)
                    except (OSError, ValueError) as error:
                        marca = entrada.marca
                        resultado = {"ruta": str(entrada.ruta), "estado": "sin_probar", "motivo": str(error)}
                    resultados.append((entrada.ruta, marca, resultado))
                return resultados

            def terminar(resultados):
                for ruta, marca, resultado in resultados:
                    registrar_diagnostico(self.diagnosticos_mame, ruta, marca, resultado)
                if ventana.winfo_exists():
                    actualizar_decisiones()

            ejecutar_en_ventana(tarea, terminar, "Probando el arranque del grupo…", con_progreso=True)

        def aplicar_grupo():
            if self.ocupado:
                return
            grupo = grupo_seleccionado()
            if grupo is None:
                return
            if any(e.sistema.es_mame for e in grupo.entradas):
                visibles = seleccion_grupo(grupo)
                if not visibles:
                    return
                nombres = "\n".join(f"• {e.sistema.nombre}: {e.ruta.name}" for e in grupo.entradas if e.ruta in visibles)
                if messagebox.askyesno("Aplicar selección en RetroBat",
                                      f"Quedarán visibles en el menú:\n{nombres}\n\n"
                                      "Las demás copias del grupo se ocultarán. Sus archivos quedarán en el disco.",
                                      parent=ventana):
                    def terminar_visibles(_):
                        rutas_grupo = {e.ruta for e in grupo.entradas}
                        fuera.difference_update(rutas_grupo)
                        fuera.update(rutas_grupo - visibles)
                        if ventana.winfo_exists():
                            cargar_lista()
                            fase_duplicados.set("Selección aplicada. Vuelve a abrir RetroBat para verla.")

                    ejecutar_en_ventana(lambda: registro_dup.sacar_del_sistema(raiz, grupo, visibles),
                                        terminar_visibles, "Guardando las versiones visibles…")
                return
            conservar, retirar = plan_duplicados([grupo], marcadas)
            if not retirar:
                return
            rutas = {entrada.ruta for entrada in retirar}
            retirar_texto = "\n".join(f"• {x.sistema.nombre}: {x.ruta}" for x in retirar[:8])
            if len(retirar) > 8:
                retirar_texto += f"\n… y {len(retirar) - 8} más."
            if not messagebox.askyesno(
                "Retirar copias con respaldo",
                f"Se aplicará la selección de «{grupo.nombre}» y se conservarán {len(conservar)} copias.\n\n"
                f"Se retirarán {len(retirar)} entradas:\n{retirar_texto}\n\n"
                "Las entradas se guardarán en un respaldo. En Windows solo se retira el acceso directo.",
                parent=ventana,
            ):
                return

            def terminar(respaldo):
                nonlocal grupos
                if ventana.winfo_exists():
                    grupos = [
                        Grupo(grupo.nombre, grupo.evidencia, restantes)
                        for grupo in grupos
                        if len(restantes := tuple(entrada for entrada in grupo.entradas if entrada.ruta not in rutas)) > 1
                    ]
                    marcadas.intersection_update(entrada.ruta for grupo in grupos for entrada in grupo.entradas)
                    cargar_lista()
                messagebox.showinfo("Respaldo creado",
                                    f"{len(retirar)} copias retiradas de RetroBat.\n\nRespaldo: {respaldo}",
                                    parent=ventana)

            ejecutar_en_ventana(lambda: retirar_entradas(raiz, conservar, retirar), terminar,
                                "Retirando copias con respaldo…")

        def restaurar():
            if self.ocupado:
                return
            base = carpeta_respaldos(raiz)
            if not base.is_dir():
                messagebox.showinfo("Respaldos", "Todavía no hay respaldos del gestor.", parent=ventana)
                return
            carpeta = filedialog.askdirectory(title="Selecciona el respaldo a restaurar", initialdir=base, parent=ventana)
            if not carpeta or not messagebox.askyesno("Restaurar", "¿Volver a colocar los archivos en RetroBat?",
                                                     parent=ventana):
                return

            def terminar(cantidad):
                if ventana.winfo_exists():
                    ventana.destroy()
                messagebox.showinfo("Restaurar", f"{cantidad} archivos restaurados. Actualiza la lista de juegos.",
                                    parent=self)

            self.ejecutar(lambda: restaurar_respaldo(raiz, Path(carpeta)), terminar, "Restaurando archivos…")

        aplicar = ttk.Button(acciones, text="Aplicar selección…", command=aplicar_grupo)
        aplicar.pack(side="left", padx=(0, 6))
        probar = ttk.Button(acciones, text="Probar grupo MAME", command=probar_grupo, state="disabled")
        probar.pack(side="left", padx=(0, 6))
        revisar = ttk.Button(acciones, text="Revisar dependencias", command=revisar_grupo, state="disabled")
        revisar.pack(side="left", padx=(0, 6))
        tabla.bind("<<TreeviewSelect>>", actualizar_decisiones)
        ttk.Button(acciones, text="Marcar este sistema en el grupo", command=marcar_sistema).pack(side="left")
        reingresar_boton = ttk.Button(acciones, text="Volver a ingresar", command=volver_a_ingresar, state="disabled")
        reingresar_boton.pack(side="left", padx=(6, 0))
        ttk.Button(acciones, text="Restaurar respaldo…", command=restaurar).pack(side="right")
        tabla.bind("<Button-1>", marcar_casilla)
        tabla.bind("<space>", marcar_con_teclado)
        tabla.bind("<Double-1>", dejar_solo_esta)
        filtro.trace_add("write", cargar_lista)
        vista.trace_add("write", cargar_lista)
        cargar_lista()

    def iniciar_panel_biblioteca(self, panel, *, solo_bios=False):
        barra = ttk.Frame(panel)
        barra.pack(fill="x", pady=(0, 10))
        ttk.Button(barra, text="Actualizar sistemas",
                   command=lambda: self.ver_biblioteca(panel, solo_bios=solo_bios)).pack(side="left")
        if solo_bios:
            ttk.Button(barra, text="Verificar manifiesto MD5…", command=self.verificar_manifiesto).pack(
                side="left", padx=8)
        else:
            ttk.Button(barra, text="Verificar y gestionar duplicados…", command=self.ver_duplicados).pack(
                side="left", padx=8)
            ttk.Button(barra, text="Respaldos…", command=self.ver_respaldos).pack(side="left")
        panel.contenido = ttk.Frame(panel)
        panel.contenido.pack(fill="both", expand=True)

    def ver_respaldos(self):
        self.operar(self.mostrar_respaldos)

    def mostrar_respaldos(self, raiz):
        ventana = tk.Toplevel(self)
        ventana.title("Respaldos de la biblioteca")
        ventana.transient(self)
        ventana.geometry("860x490")
        ventana.minsize(660, 360)
        ventana.grab_set()
        panel = ttk.Frame(ventana, padding=12)
        panel.pack(fill="both", expand=True)
        resumen = tk.StringVar(ventana)
        mensaje = tk.StringVar(ventana)
        ttk.Label(panel, textvariable=resumen).pack(anchor="w", pady=(0, 8))

        listado = ttk.Frame(panel)
        listado.pack(fill="both", expand=True)
        tabla = ttk.Treeview(listado, columns=("contenido", "fecha", "tamano"), show="headings",
                             selectmode="extended")
        for campo, titulo, ancho in (("contenido", "Contenido del respaldo", 525), ("fecha", "Fecha", 145),
                                    ("tamano", "Tamaño", 110)):
            tabla.heading(campo, text=titulo)
            tabla.column(campo, width=ancho, stretch=campo == "contenido",
                         anchor="e" if campo == "tamano" else "w")
        scroll = ttk.Scrollbar(listado, command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tabla.pack(fill="both", expand=True)

        detalle_panel = ttk.Frame(panel)
        detalle_panel.pack(fill="x", pady=8)
        detalle = tk.Text(detalle_panel, height=4, wrap="word", state="disabled", font="TkDefaultFont")
        scroll_detalle = ttk.Scrollbar(detalle_panel, command=detalle.yview)
        detalle.configure(yscrollcommand=scroll_detalle.set)
        scroll_detalle.pack(side="right", fill="y")
        detalle.pack(fill="x", expand=True)
        ttk.Label(panel, textvariable=mensaje).pack(anchor="w", pady=(0, 8))
        acciones = ttk.Frame(panel)
        acciones.pack(fill="x")
        por_fila = {}

        def tamano(respaldos):
            total = tamano_visible(sum(respaldo.bytes or 0 for respaldo in respaldos))
            if any(respaldo.bytes is None for respaldo in respaldos):
                return f"{total} medidos · hay tamaños desconocidos"
            return total

        def seleccionar(_=None):
            elegidos = [por_fila[item] for item in tabla.selection() if item in por_fila]
            boton_restaurar.state(["!disabled" if elegidos and not self.ocupado else "disabled"])
            boton_borrar.state(["!disabled" if elegidos and not self.ocupado else "disabled"])
            boton_vaciar.state(["!disabled" if por_fila and not self.ocupado else "disabled"])
            boton_actualizar.state(["disabled" if self.ocupado else "!disabled"])
            if len(elegidos) == 1:
                respaldo = elegidos[0]
                texto = "\n".join(respaldo.rutas) if respaldo.rutas else "Sin lista de rutas originales."
            elif elegidos:
                texto = f"{len(elegidos)} respaldos seleccionados · {tamano(elegidos)}"
            else:
                texto = ("Elige un respaldo y pulsa «Restaurar seleccionados…» para devolverlo a la biblioteca. "
                         "Usa Ctrl o Mayús para seleccionar varios.") if por_fila else ""
            detalle.configure(state="normal")
            detalle.delete("1.0", "end")
            detalle.insert("1.0", texto)
            detalle.configure(state="disabled")

        def cargar(resultado=""):
            def revisar():
                try:
                    return listar_respaldos(raiz), None
                except (OSError, ValueError) as error:
                    return [], str(error)

            def mostrar(datos):
                if not ventana.winfo_exists():
                    return
                respaldos, error = datos
                tabla.delete(*tabla.get_children())
                por_fila.clear()
                for respaldo in respaldos:
                    contenido = respaldo.rutas[0] if respaldo.rutas else respaldo.carpeta.name
                    if len(respaldo.rutas) > 1:
                        contenido += f" (+{len(respaldo.rutas) - 1})"
                    fila = tabla.insert("", "end", values=(contenido, respaldo.fecha.strftime("%d-%m-%Y %H:%M:%S"),
                                                             tamano_visible(respaldo.bytes)))
                    por_fila[fila] = respaldo
                resumen.set(f"{len(respaldos)} respaldos · {tamano(respaldos)}" if respaldos else "No hay respaldos.")
                mensaje.set(resultado)
                seleccionar()
                if error:
                    resumen.set("No se pudo leer la carpeta de respaldos.")
                    messagebox.showerror("Respaldos", error, parent=ventana)

            if not self.ocupado:
                mensaje.set("Calculando el tamaño de los respaldos…")
                self.ejecutar(revisar, mostrar, mensaje.get())
                seleccionar()

        def borrar(*, todos=False):
            if self.ocupado:
                return
            elegidos = list(por_fila.values()) if todos else [por_fila[fila] for fila in tabla.selection()]
            if not elegidos:
                return
            titulo = "Vaciar respaldos" if todos else "Eliminar respaldos seleccionados"
            if not messagebox.askyesno(
                titulo, f"¿Eliminar definitivamente {len(elegidos)} respaldos?\n\n"
                f"Tamaño de los respaldos seleccionados: {tamano(elegidos)}.\n"
                "Los respaldos eliminados no se podrán restaurar.", parent=ventana, default=messagebox.NO,
            ) or self.ocupado:
                return

            def terminado(resultado):
                eliminados, errores = resultado
                informe = f"{eliminados} de {len(elegidos)} respaldos eliminados."
                self.estado.set(informe)
                if ventana.winfo_exists():
                    if errores:
                        detalles = "\n".join(errores[:4])
                        if len(errores) > 4:
                            detalles += f"\nY {len(errores) - 4} errores más."
                        messagebox.showwarning(titulo, f"{informe}\n\n{detalles}", parent=ventana)
                    cargar(informe)

            mensaje.set("Eliminando respaldos…")
            self.ejecutar(lambda: eliminar_respaldos(raiz, elegidos), terminado, mensaje.get())
            seleccionar()

        def restaurar():
            if self.ocupado:
                return
            elegidos = [por_fila[fila] for fila in tabla.selection() if fila in por_fila]
            if not elegidos:
                return
            contenido = "\n".join(f"• {', '.join(respaldo.rutas) or respaldo.carpeta.name}" for respaldo in elegidos[:6])
            if len(elegidos) > 6:
                contenido += f"\n• y {len(elegidos) - 6} más"
            if not messagebox.askyesno(
                "Restaurar respaldos", f"¿Devolver a la biblioteca {len(elegidos)} respaldos?\n\n{contenido}\n\n"
                "Los archivos vuelven a su carpeta original. No se reemplaza nada que ya exista.",
                parent=ventana,
            ) or self.ocupado:
                return

            def terminado(resultado):
                restaurados, errores = resultado
                informe = f"{restaurados} de {len(elegidos)} respaldos restaurados en la biblioteca."
                self.estado.set(informe)
                if restaurados:
                    self.cargar_categorias()
                    self.panel_biblioteca.limpiar()
                    self.limpiar_paneles_biblioteca()
                    if self.pestañas.select() == str(self.panel_biblioteca):
                        self.panel_biblioteca.actualizar()
                if ventana.winfo_exists():
                    if errores:
                        detalles = "\n".join(errores[:4])
                        if len(errores) > 4:
                            detalles += f"\nY {len(errores) - 4} errores más."
                        messagebox.showwarning("Restaurar respaldos", f"{informe}\n\n{detalles}", parent=ventana)
                    cargar(informe)

            mensaje.set("Restaurando respaldos…")
            self.ejecutar(lambda: restaurar_respaldos(raiz, elegidos), terminado, mensaje.get())
            seleccionar()

        boton_actualizar = ttk.Button(acciones, text="Actualizar", command=cargar)
        boton_actualizar.pack(side="left")
        boton_restaurar = ttk.Button(acciones, text="Restaurar seleccionados…", command=restaurar)
        boton_restaurar.pack(side="left", padx=(8, 0))
        boton_borrar = ttk.Button(acciones, text="Eliminar seleccionados…", command=borrar)
        boton_borrar.pack(side="left", padx=8)
        boton_vaciar = ttk.Button(acciones, text="Vaciar respaldos…", command=lambda: borrar(todos=True))
        boton_vaciar.pack(side="left")
        ttk.Button(acciones, text="Cerrar", command=ventana.destroy).pack(side="right")
        tabla.bind("<<TreeviewSelect>>", seleccionar)
        cargar()

    def limpiar_paneles_biblioteca(self):
        for widget in self.panel_bios.contenido.winfo_children():
            widget.destroy()

    def actualizar_despues_de_migrar(self, destino):
        if not self.raiz.get() or Path(self.raiz.get()).resolve() != destino:
            return
        self.panel_biblioteca.limpiar()
        self.limpiar_paneles_biblioteca()
        seleccion = self.pestañas.select()
        if seleccion == str(self.panel_biblioteca):
            self.panel_biblioteca.actualizar()
        elif seleccion == str(self.panel_bios):
            self.ver_biblioteca(self.panel_bios, solo_bios=True)

    def preparar_juego(self):
        self.pestañas.select(self.panel_biblioteca)

    def app_raiz_cambio(self, raiz_panel):
        """True si el panel todavía no leyó la instalación elegida en Inicio."""
        try:
            return bool(self.raiz.get()) and raiz_panel != Path(self.raiz.get()).resolve()
        except OSError:
            return False

    def cambio_pestana(self, evento):
        pestañas = evento.widget
        seleccion = pestañas.select()
        if seleccion != str(self.panel_mandos):
            self.panel_mandos.detener_lectura()
        if seleccion == str(self.panel_biblioteca):
            if self.panel_biblioteca.raiz is None and self.sistemas:
                self.panel_biblioteca.actualizar()
        elif seleccion == str(self.panel_probados):
            if self.app_raiz_cambio(self.panel_probados.raiz):
                self.panel_probados.actualizar()
        elif seleccion == str(self.panel_cargar):
            # Vuelve a comprobar: el emulador o el firmware pudieron instalarse en otra pestaña.
            if self.sistema.get():
                self.revisar_preparacion()
        elif seleccion == str(self.panel_mandos):
            if self.panel_mandos.raiz is None and self.sistemas:
                self.panel_mandos.actualizar()
        elif seleccion == str(self.panel_firmware) and self.panel_firmware.raiz is None:
            self.panel_firmware.actualizar()
        elif seleccion == str(self.panel_emuladores):
            self.seccion_teknoparrot.actualizar()
            if self.panel_emuladores.raiz is None:
                self.panel_emuladores.actualizar()
        elif seleccion == str(self.panel_ajustes):
            self.panel_temas.actualizar()
            self.panel_medios.actualizar()
        elif self.sistemas and seleccion == str(self.panel_bios):
            self.ver_biblioteca(self.panel_bios, solo_bios=True)

    def ver_biblioteca(self, panel, *, solo_bios=False):
        def revisar(raiz):
            sistemas = self.sistemas.copy()

            def mostrar(filas):
                if Path(self.raiz.get()) != raiz or self.sistemas != sistemas:
                    return
                for widget in panel.contenido.winfo_children():
                    widget.destroy()
                self.mostrar_biblioteca(raiz, sistemas, filas, panel.contenido, solo_bios=solo_bios)

            self.ejecutar(
                lambda informar: biblioteca_instalada(raiz, sistemas, informar),
                mostrar, "Revisando la biblioteca de este PC…", con_progreso=True,
            )
        self.operar(revisar)

    def mostrar_biblioteca(self, raiz, sistemas, filas, ventana, *, solo_bios=False):
        resumen = ttk.Label(ventana, text=f"{raiz} · {len(filas)} sistemas con juegos")
        resumen.pack(anchor="w", pady=(0, 8))
        botones = ttk.Frame(ventana, padding=8)
        botones.pack(side="bottom", fill="x")
        tabla = ttk.Treeview(ventana, columns=("juegos", "bios"), show="tree headings", selectmode="browse")
        tabla.heading("#0", text="Sistema" if solo_bios else "Sistema / carpeta / juego")
        tabla.heading("juegos", text="Juegos")
        tabla.heading("bios", text="Estado de BIOS")
        tabla.column("#0", width=330)
        tabla.column("juegos", width=75, anchor="center")
        tabla.column("bios", width=350)
        scroll = ttk.Scrollbar(ventana, command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tabla.pack(fill="both", expand=True)
        claves = {}
        rutas = {}
        sistemas_fila = set()
        for clave, nombre, bios, categorias in filas:
            estado = self.estados_bios.get((raiz.resolve(), clave), bios)
            item = tabla.insert("", "end", text=nombre, values=(sum(map(len, categorias.values())), estado))
            claves[item] = clave
            sistemas_fila.add(item)
            if solo_bios:
                continue
            for categoria, juegos in sorted(categorias.items(), key=lambda par: par[0].casefold()):
                hijo = tabla.insert(item, "end", text=categoria, values=(len(juegos), ""))
                claves[hijo] = clave
                for ruta, titulo in juegos:
                    fila = tabla.insert(hijo, "end", text=titulo)
                    claves[fila] = clave
                    rutas[fila] = ruta

        def seleccion_valida():
            seleccion = tabla.selection()
            if not seleccion or self.ocupado:
                return None
            item = seleccion[0]
            clave = claves[item]
            if Path(self.raiz.get()) != raiz or self.sistemas.get(clave) != sistemas[clave]:
                messagebox.showinfo("Biblioteca", "La instalación cambió. Abre nuevamente su biblioteca.", parent=ventana)
                return None
            return item

        def accion(agregar=False):
            item = seleccion_valida()
            if item:
                self.preparar_bios(raiz, claves[item], agregar=agregar)

        def editar():
            item = seleccion_valida()
            if item not in rutas:
                return
            ruta = rutas[item]
            nombre = simpledialog.askstring("Editar nombre", "Nombre que se mostrará en RetroBat",
                                           initialvalue=tabla.item(item, "text"), parent=ventana)
            if nombre is None:
                return
            try:
                entrada = Entrada(sistemas[claves[item]], ruta, None, marca_archivo(ruta))
                titulo = editar_nombre(raiz, entrada, nombre)
            except (OSError, ValueError, ParseError) as error:
                messagebox.showerror("Editar nombre", str(error), parent=ventana)
                return
            tabla.item(item, text=titulo)
            self.estado.set(f"Nombre guardado: {titulo}. Recarga la lista de juegos en RetroBat.")

        def quitar():
            item = seleccion_valida()
            if item not in rutas:
                return
            ruta = rutas[item]
            try:
                entrada = Entrada(sistemas[claves[item]], ruta, None, marca_archivo(ruta))
            except OSError as error:
                messagebox.showerror("Eliminar juego", str(error), parent=ventana)
                return

            def confirmar(plan):
                if not ventana.winfo_exists():
                    return
                if Path(self.raiz.get()) != raiz:
                    messagebox.showinfo("Biblioteca", "La instalación cambió.", parent=ventana)
                    return
                archivos = "\n".join(str(archivo) for archivo, _ in plan)
                aviso = ("\nSolo se retirará el acceso directo."
                         if ruta.suffix.lower() == ".lnk" and len(plan) == 1 and plan[0][0] == ruta else "")
                if not messagebox.askyesno(
                    "Eliminar juego", f"¿Eliminar {tabla.item(item, 'text')} de RetroBat?\n\n"
                    f"{archivos}{aviso}\n\nLos archivos se moverán a un respaldo recuperable.",
                    parent=ventana,
                ):
                    return

                def terminar(respaldo):
                    self.estado.set(f"Juego eliminado de la biblioteca. Respaldo: {respaldo}")
                    if ventana.winfo_exists():
                        retirados = [fila for fila, archivo in rutas.items()
                                     if any(archivo.is_relative_to(destino) for destino, _ in plan)]
                        for fila in retirados:
                            categoria = tabla.parent(fila)
                            sistema = tabla.parent(categoria)
                            tabla.delete(fila)
                            for padre in (categoria, sistema):
                                cantidad = int(tabla.set(padre, "juegos")) - 1
                                tabla.set(padre, "juegos", cantidad)
                            rutas.pop(fila)
                            claves.pop(fila)
                        seleccionar(None)

                self.ejecutar(lambda: eliminar_juego(raiz, entrada, plan), terminar, "Retirando el juego…")

            self.ejecutar(lambda: plan_eliminar(raiz, entrada), confirmar, "Revisando los archivos del juego…")

        def quitar_sistema():
            item = seleccion_valida()
            if item not in sistemas_fila:
                return
            sistema = sistemas[claves[item]]
            carpeta = sistema.carpeta
            if not messagebox.askyesno(
                "Eliminar sistema", f"¿Retirar todos los juegos de {sistema.nombre}?\n\n{carpeta}"
                "\n\nLa carpeta se moverá a un respaldo. Se conservarán los emuladores, "
                "las partidas guardadas y las instalaciones de Windows fuera de esta carpeta.", parent=ventana,
            ):
                return

            def retirar():
                base = (raiz / "roms").resolve()
                if carpeta.resolve() != carpeta or carpeta == base or not carpeta.is_relative_to(base):
                    raise ValueError("La carpeta ya no está dentro de la biblioteca de RetroBat.")
                return guardar_respaldo(raiz, [carpeta], mover=True)

            def terminado(respaldo):
                self.cargar_categorias()
                self.estado.set(f"Sistema retirado. Respaldo: {respaldo}")
                if ventana.winfo_exists():
                    for fila in tabla.get_children():
                        if sistemas[claves[fila]].carpeta.is_relative_to(carpeta):
                            tabla.delete(fila)
                    resumen.configure(text=f"{raiz} · {len(tabla.get_children())} sistemas con juegos")
                    seleccionar(None)

            self.ejecutar(retirar, terminado, "Retirando el sistema…")

        if solo_bios:
            buscar = ttk.Button(botones, text="Verificar / buscar BIOS…", command=accion, state="disabled")
            buscar.pack(side="left", padx=(0, 6))
            agregar = ttk.Button(botones, text="Agregar BIOS desde carpeta…", command=lambda: accion(True),
                                 state="disabled")
            agregar.pack(side="left")
        else:
            borrar = ttk.Button(botones, text="Eliminar juego…", command=quitar, state="disabled")
            borrar.pack(side="right")
            renombrar = ttk.Button(botones, text="Editar nombre…", command=editar, state="disabled")
            renombrar.pack(side="right", padx=6)
            retirar = ttk.Button(botones, text="Eliminar sistema…", command=quitar_sistema, state="disabled")
            retirar.pack(side="left")

        def seleccionar(_):
            seleccion = tabla.selection()
            item = seleccion[0] if seleccion else None
            if solo_bios:
                disponible = item in sistemas_fila and sistemas[claves[item]].identificador not in NO_REQUIERE_BIOS
                buscar.configure(state="normal" if disponible else "disabled")
                agregar.configure(state="normal" if disponible else "disabled")
            else:
                estado = "normal" if item in rutas else "disabled"
                renombrar.configure(state=estado)
                borrar.configure(state=estado)
                retirar.configure(state="normal" if item in sistemas_fila else "disabled")

        tabla.bind("<<TreeviewSelect>>", seleccionar)
        def refrescar_bios(_):
            for item in tabla.get_children():
                estado = self.estados_bios.get((raiz.resolve(), claves[item]))
                if estado:
                    tabla.set(item, "bios", estado)

        tabla.bind("<FocusIn>", refrescar_bios)

    def verificar_manifiesto(self):
        def revisar(raiz):
            archivo = filedialog.askopenfilename(title="Manifiesto de BIOS (MD5 y ruta relativa)", parent=self)
            if archivo:
                self.ejecutar(lambda: revisar_bios(raiz, Path(archivo)),
                             lambda lineas: self.informe("Verificación de BIOS", lineas))
        self.operar(revisar)

    def ofrecer_bios(self, raiz, sistema):
        configuracion = self.sistemas[sistema]
        if configuracion.identificador in ("windows", "psp"):
            return
        if configuracion.identificador == "ps3" or messagebox.askyesno(
            "BIOS", f"¿Revisar las BIOS de {configuracion.nombre} y consultar las fuentes oficiales?",
            parent=self
        ):
            self.preparar_bios(raiz, sistema)

    def preparar_bios(self, raiz, sistema, *, agregar=False):
        configuracion = self.sistemas[sistema]
        consultar = revisar_bios_mame if configuracion.identificador == "mame" else buscar_bios_publicas
        self.ejecutar(
            lambda informar: consultar(raiz, configuracion, informar),
            lambda resultado: self.mostrar_bios(raiz, sistema, configuracion, resultado, agregar),
            "Verificando las BIOS del sistema…",
            con_progreso=True,
        )

    def mostrar_bios(self, raiz, clave, sistema, informe, agregar=False):
        titulo = f"BIOS de {sistema.nombre}"
        if not informe.archivos:
            self.informe(titulo, informe.lineas, informe.enlaces)
            return
        ventana = tk.Toplevel(self)
        ventana.title(titulo)
        ventana.geometry("1050x530")
        ttk.Label(ventana, padding=10, text="\n".join(informe.lineas), wraplength=990).pack(fill="x")
        acciones = ttk.Frame(ventana, padding=8)
        acciones.pack(side="bottom", fill="x")
        fuentes = ttk.Frame(ventana, padding=(8, 4))
        fuentes.pack(side="bottom", fill="x")
        for nombre, url in informe.enlaces:
            ttk.Button(fuentes, text=nombre, command=lambda enlace=url: webbrowser.open(enlace)).pack(side="left", padx=3)
        tabla = ttk.Treeview(ventana, columns=("archivo", "estado", "juegos", "destino", "fuente"),
                             show="headings", selectmode="browse")
        for columna, encabezado, ancho in (("archivo", "Archivo para buscar", 180), ("estado", "Estado", 235),
                                           ("juegos", "Juegos", 65), ("destino", "Destino en RetroBat", 275),
                                           ("fuente", "Fuente", 235)):
            tabla.heading(columna, text=encabezado)
            tabla.column(columna, width=ancho)
        scroll = ttk.Scrollbar(ventana, command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tabla.pack(fill="both", expand=True)
        por_item = {}
        for archivo in sorted(informe.archivos, key=lambda bios: (
                bios.estado == "Verificada", -bios.juegos, bios.destino.name.casefold())):
            ubicacion = raiz.resolve()
            destino = (archivo.destino.relative_to(ubicacion)
                       if archivo.destino.is_relative_to(ubicacion) else archivo.destino)
            item = tabla.insert("", "end", values=(
                archivo.destino.name, archivo.estado, archivo.juegos or "—", str(destino),
                "Enlace de la fuente" if archivo.url else "Buscar por nombre y versión",
            ))
            por_item[item] = archivo

        def guardar_estado():
            estados = [tabla.set(item, "estado") for item in por_item]
            verificadas = estados.count("Verificada")
            pendientes = estados.count("Por buscar")
            self.estados_bios[(raiz.resolve(), clave)] = (
                f"{verificadas}/{len(estados)} verificadas · {pendientes} por buscar"
            )

        def seleccionado():
            items = tabla.selection()
            return por_item[items[0]] if items else None

        def buscar():
            archivo = seleccionado()
            if archivo:
                webbrowser.open(enlace_busqueda(archivo, informe.contexto))

        def fuente():
            archivo = seleccionado()
            if archivo and archivo.url:
                webbrowser.open(archivo.url)

        def importar_local():
            if self.ocupado:
                return
            requisitos = [archivo for item, archivo in por_item.items()
                          if archivo.verificable and tabla.set(item, "estado") != "Verificada"
                          and not archivo.destino.exists()]
            if not requisitos:
                messagebox.showinfo(titulo, "No quedan archivos pendientes que se puedan verificar y agregar.",
                                    parent=ventana)
                return
            origen = filedialog.askdirectory(title="Carpeta donde tienes guardadas las BIOS", parent=ventana)
            if not origen or not messagebox.askyesno(
                titulo, f"¿Copiar los archivos compatibles de esta carpeta a {raiz / 'bios'}?",
                parent=ventana,
            ):
                return

            def terminar(resultados):
                if ventana.winfo_exists():
                    copiadas = {bios.destino for bios, resultado in resultados if resultado == "Copiada y verificada"}
                    for item, archivo in por_item.items():
                        if archivo.destino in copiadas:
                            tabla.set(item, "estado", "Verificada")
                    guardar_estado()
                self.informe("Resultado al agregar BIOS",
                             [f"{bios.destino.name}: {resultado}" for bios, resultado in resultados])

            self.ejecutar(
                lambda informar: importar_bios_locales(raiz, Path(origen), requisitos, informar),
                terminar, "Buscando y verificando BIOS locales…", con_progreso=True,
            )

        def firmware_ps3():
            ventana.destroy()
            self.pestañas.select(self.panel_firmware)
            self.panel_firmware.actualizar("PlayStation 3")

        ttk.Button(acciones, text="Buscar en Internet", command=buscar).pack(side="left", padx=3)
        boton_fuente = ttk.Button(acciones, text="Abrir fuente", command=fuente, state="disabled")
        boton_fuente.pack(side="left", padx=3)
        ttk.Button(acciones, text="Agregar BIOS desde carpeta…", command=importar_local).pack(side="left", padx=3)
        if sistema.identificador == "ps3":
            ttk.Button(acciones, text="Instalar firmware…", command=firmware_ps3).pack(side="left", padx=3)

        def seleccionar(_):
            archivo = seleccionado()
            boton_fuente.configure(state="normal" if archivo and archivo.url else "disabled")

        tabla.bind("<<TreeviewSelect>>", seleccionar)
        tabla.selection_set(next(iter(por_item)))
        guardar_estado()
        if agregar:
            ventana.after_idle(importar_local)

    def importar_tema(self):
        def elegir(raiz):
            carpeta = filedialog.askdirectory(
                title="Selecciona la carpeta que contiene theme.xml", parent=self)
            if not carpeta:
                return
            origen = Path(carpeta).resolve()
            destino, imagenes = inspeccionar_tema(raiz, origen)
            ventana = tk.Toplevel(self)
            ventana.title("Vista previa del tema")
            ventana.transient(self)
            panel = ttk.Frame(ventana, padding=16)
            panel.pack(fill="both", expand=True)
            ttk.Label(panel, text=origen.name, font=("Segoe UI", 14, "bold")).pack(anchor="w")

            vista = ttk.Label(panel, text="El tema no incluye una imagen de vista previa.",
                             anchor="center")
            vista.pack(fill="both", expand=True, pady=8)
            for imagen in imagenes:
                try:
                    with Image.open(imagen) as original:
                        miniatura = ImageOps.contain(original.convert("RGBA"), (640, 360))
                    vista.foto = ImageTk.PhotoImage(miniatura, master=ventana)
                except (OSError, ValueError, Image.DecompressionBombError):
                    continue
                vista.configure(image=vista.foto)
                ttk.Label(panel, text=f"Imagen del tema · {imagen.name}").pack(anchor="w")
                break

            ttk.Label(panel, text=f"Destino: {destino}", wraplength=640).pack(anchor="w")
            progreso = ttk.Label(panel, wraplength=640)
            progreso.pack(anchor="w", pady=(8, 0))
            acciones = ttk.Frame(panel)
            acciones.pack(fill="x", pady=(12, 0))
            ttk.Button(acciones, text="Cerrar", command=ventana.destroy).pack(side="right")

            def instalar():
                if self.ocupado:
                    return
                if raiz != Path(self.raiz.get()) or not (raiz / "retrobat.exe").is_file():
                    messagebox.showerror("Importar tema", "La instalación seleccionada cambió. "
                                         "Vuelve a abrir la vista previa.", parent=ventana)
                    return
                progreso.configure(textvariable=self.detalle_progreso)

                def terminar(_):
                    mensaje = f"Tema instalado: {origen.name}. Selecciónalo en RetroBat."
                    self.panel_temas.actualizar()
                    self.estado.set(mensaje)
                    if ventana.winfo_exists():
                        progreso.configure(textvariable="", text=mensaje)
                        boton.configure(state="disabled")

                self.ejecutar(
                    lambda informar: copiar_con_progreso(origen, destino, informar, "Copiando el tema…"),
                    terminar, "Preparando la copia del tema…", con_progreso=True,
                )

            boton = ttk.Button(acciones, text="Instalar en RetroBat", command=instalar)
            boton.pack(side="right", padx=8)
        self.operar(elegir)

    def tema(self):
        def crear(raiz):
            plantilla = filedialog.askdirectory(title="Tema base", initialdir=RECURSOS / "themes")
            if not plantilla:
                return
            plantilla = Path(plantilla)
            if not (plantilla / "theme.xml").is_file():
                raise ValueError("La carpeta del tema base debe contener theme.xml.")
            nombre = simpledialog.askstring("Crear tema", "Nombre de carpeta del nuevo tema", parent=self)
            if nombre:
                destino = raiz / "emulationstation" / ".emulationstation" / "themes" / nombre_seguro(nombre)
                def terminar(_):
                    self.panel_temas.actualizar()
                    self.estado.set(f"Tema creado: {nombre}. Selecciónalo en RetroBat.")

                self.ejecutar(
                    lambda informar: copiar_con_progreso(plantilla, destino, informar, "Copiando el tema…"),
                    terminar,
                    con_progreso=True,
                )
        self.operar(crear)

    def editar_tema(self):
        def editar(raiz):
            archivo = filedialog.askopenfilename(
                title="Selecciona el XML del tema", filetypes=[("Tema XML", "*.xml")],
                initialdir=raiz / "emulationstation" / ".emulationstation" / "themes")
            if archivo:
                subprocess.Popen(["notepad.exe", archivo])
        self.operar(editar)

    def iniciar_pantalla_juegos(self, secciones):
        import gestor_pantalla_juegos

        import gestor_arcade_bloqueo

        panel = ttk.Frame(secciones, padding=16)
        secciones.add(panel, text="Pantalla de juegos")
        ttk.Label(panel, text="Cómo se ven y se comportan los juegos (vale para todos los sistemas). "
                              "Cierra RetroBat antes de guardar.", wraplength=640, justify="left").pack(anchor="w")
        marco = tk.BooleanVar(value=True)
        estirar = tk.BooleanVar(value=False)
        teknoparrot = tk.BooleanVar(value=False)
        windows = tk.BooleanVar(value=False)
        adelante = tk.BooleanVar(value=False)
        restringido = tk.BooleanVar(value=False)

        # Dos columnas: en pantallas de 720 de alto todo queda a la vista, con el botón Guardar.
        columnas = ttk.Frame(panel)
        columnas.pack(fill="x")
        columnas.columnconfigure((0, 1), weight=1, uniform="pantalla")
        izquierda, derecha = ttk.Frame(columnas), ttk.Frame(columnas)
        izquierda.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        derecha.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        def grupo(titulo, columna=izquierda):
            caja = ttk.LabelFrame(columna, text=titulo, padding=(10, 4))
            caja.pack(fill="x", pady=(8, 0))
            return caja

        def opcion(caja, texto, variable, ayuda):
            ttk.Checkbutton(caja, text=texto, variable=variable).pack(anchor="w", pady=(3, 0))
            ttk.Label(caja, text=ayuda, wraplength=420, justify="left",
                      foreground="#555555").pack(anchor="w", padx=(22, 0))

        caja = grupo("Imagen")
        opcion(caja, "Mostrar el marco decorativo", marco,
               "El dibujo que rodea al juego (la máquina, el panel de controles).")
        opcion(caja, "Estirar la imagen a toda la pantalla", estirar,
               "Quita las franjas negras; los juegos antiguos se verán más anchos.")
        caja = grupo("Pantalla completa")
        opcion(caja, "Juegos de TeknoParrot a pantalla completa", teknoparrot,
               "Casi todos vienen de fábrica en ventana.")
        opcion(caja, "Juegos de Windows a pantalla completa", windows,
               "Si un juego de PC abre en ventana, se le quita el borde y se estira a toda la pantalla.")
        caja = grupo("Máquina arcade", derecha)
        opcion(caja, "Mantener el juego siempre adelante", adelante,
               "El juego nunca se pausa ni queda tapado: si otra ventana, aviso o la barra de Windows "
               "se pone delante, el juego vuelve al frente solo.")
        opcion(caja, "Menú restringido: solo elegir y jugar", restringido,
               "El menú de RetroBat deja solo lo básico para lanzar juegos (sin ajustes). Durante el juego, "
               "las combinaciones de botones ya no abren el menú del emulador ni el centro de control. "
               "Para salir del juego sigue funcionando Hotkey + Start. Para volver al menú completo, quita "
               "esta casilla aquí.")
        botones = ttk.Frame(panel)
        botones.pack(anchor="w", pady=(10, 0))
        estado = tk.StringVar()
        ttk.Label(panel, textvariable=estado, wraplength=900, justify="left").pack(anchor="w", pady=(8, 0))

        def leer(*_):
            try:
                raiz = self.raiz_retrobat().resolve()
                actual = gestor_pantalla_juegos.leer_estado(raiz)
                arcade = gestor_arcade_bloqueo.leer_estado(raiz)
            except (OSError, ValueError, ParseError) as error:
                estado.set(str(error))
                return
            marco.set(actual["marco"])
            estirar.set(actual["estirar"])
            teknoparrot.set(actual["teknoparrot_completa"])
            windows.set(arcade["windows_completa"])
            adelante.set(arcade["al_frente"])
            restringido.set(arcade["menu_restringido"])
            partes = ["con marco" if actual["marco"] else "sin marco",
                      "imagen estirada" if actual["estirar"] else "imagen con su forma original",
                      "juego siempre adelante" if arcade["al_frente"] else "el juego puede quedar tapado",
                      "menú restringido" if arcade["menu_restringido"] else "menú completo"]
            texto = "Ahora: " + " · ".join(partes) + "."
            if arcade["mame_independiente"]:
                texto += (" Atención: MAME está configurado con el emulador MAME independiente. En ese caso "
                          "Hotkey + Botón 1 sigue abriendo el menú de MAME, porque RetroBat no permite quitarlo. "
                          "Con MAME de RetroArch (lo normal) sí queda bloqueado.")
            estado.set(texto)

        def guardar():
            def aplicar(raiz):
                def trabajo():
                    raiz_real = raiz.resolve()
                    gestor_pantalla_juegos.aplicar(raiz_real, marco=marco.get(), estirar=estirar.get(),
                                                   teknoparrot_completa=teknoparrot.get())
                    gestor_arcade_bloqueo.aplicar(raiz_real, al_frente=adelante.get(),
                                                  windows_completa=windows.get(),
                                                  menu_restringido=restringido.get())
                self.ejecutar(trabajo,
                              lambda _: (leer(), estado.set(estado.get() + " Guardado. Se nota al abrir RetroBat.")),
                              "Guardando la pantalla de los juegos…")
            self.operar(aplicar)

        ttk.Button(botones, text="Guardar", command=guardar).pack(side="left")
        ttk.Button(botones, text="Volver a leer", command=leer).pack(side="left", padx=8)
        panel.bind("<Map>", leer)

    def iniciar_complementos_windows(self, secciones):
        panel = ttk.Frame(secciones, padding=16)
        secciones.add(panel, text="Complementos de Windows")
        ttk.Label(panel, text="Preparar Windows para juegos").pack(anchor="w")
        ttk.Label(
            panel, wraplength=600, justify="left",
            text="Instala Visual C++ de 32 y 64 bits, DirectX clásico, .NET Framework 3.5 y 4.8, XNA, OpenAL y DirectPlay. "
                 "Se requiere internet y permiso de administrador. Algunos juegos tienen requisitos propios.",
        ).pack(anchor="w", pady=(8, 12))
        estado = tk.StringVar()
        boton = ttk.Button(panel, text="Instalar complementos…")
        boton.pack(anchor="w")
        ttk.Label(panel, textvariable=estado, wraplength=600).pack(anchor="w", pady=(12, 0))

        def instalar():
            if not messagebox.askyesno(
                "Complementos de Windows",
                "¿Instalar los complementos en este equipo? Windows pedirá permiso de administrador.",
                parent=self,
            ):
                return
            boton.state(["disabled"])
            estado.set("Instalación en curso. El progreso aparecerá en una ventana de Windows.")
            resultado = queue.SimpleQueue()

            def trabajar():
                try:
                    resultado.put(gestor_juegos_windows.instalar())
                except (OSError, ValueError) as error:
                    resultado.put(str(error))

            def revisar():
                try:
                    codigo = resultado.get_nowait()
                except queue.Empty:
                    self.after(200, revisar)
                    return
                boton.state(["!disabled"])
                avisos = {
                    0: "Complementos listos.",
                    gestor_juegos_windows.REINICIAR: "Complementos listos. Reinicia Windows para aplicar los cambios.",
                    gestor_juegos_windows.CON_ERRORES: "Quedaron complementos pendientes. Puedes volver a intentar.",
                    gestor_juegos_windows.CANCELADO: "Se canceló el permiso de administrador.",
                    21: "Ya hay una instalación de complementos en curso.",
                }
                estado.set(avisos.get(codigo, f"No se pudo completar la instalación ({codigo})."))

            threading.Thread(target=trabajar, daemon=True).start()
            self.after(200, revisar)

        boton.configure(command=instalar)
        if not gestor_juegos_windows.windows_compatible():
            boton.state(["disabled"])
            estado.set("Disponible en Windows 10 y 11 de 64 bits (x64).")


    def configurar(self):
        def abrir(raiz):
            archivo = raiz / "retrobat.ini"
            original = archivo.read_bytes()
            if original.startswith((b"\xff\xfe", b"\xfe\xff")):
                codificacion = "utf-16-le" if original.startswith(b"\xff\xfe") else "utf-16-be"
            else:
                try:
                    original.decode("utf-8")
                    codificacion = "utf-8"
                except UnicodeDecodeError:
                    codificacion = "cp1252"
            contenido = original.decode(codificacion)
            salto = "\r\n" if "\r\n" in contenido else "\n"
            bom = "\ufeff" if contenido.startswith("\ufeff") else ""
            contenido = contenido.removeprefix("\ufeff").replace("\r\n", "\n")

            ventana = tk.Toplevel(self)
            ventana.title("Configuración de RetroBat")
            ventana.geometry("800x550")
            ventana.transient(self)
            ventana.grab_set()
            ttk.Label(ventana, text=str(archivo), padding=10).pack(fill="x")
            cuerpo = ttk.Frame(ventana, padding=(10, 0, 10, 0))
            cuerpo.pack(fill="both", expand=True)
            texto = tk.Text(cuerpo, wrap="none", undo=True)
            scroll = ttk.Scrollbar(cuerpo, command=texto.yview)
            texto.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            texto.pack(fill="both", expand=True)
            texto.insert("1.0", contenido)

            def guardar():
                actualizado = texto.get("1.0", "end-1c")
                if actualizado == contenido:
                    ventana.destroy()
                    return
                if not messagebox.askyesno(
                    "Guardar configuración", "¿Guardar los cambios y crear un respaldo?", parent=ventana
                ):
                    return
                try:
                    datos = (bom + actualizado.replace("\n", salto)).encode(codificacion)
                    if archivo.read_bytes() != original:
                        raise ValueError("Otro programa modificó retrobat.ini. Cierra el editor y vuelve a abrirlo.")
                    with tempfile.NamedTemporaryFile(
                        prefix="retrobat-", suffix=".ini.bak", dir=raiz, delete=False
                    ) as respaldo:
                        respaldo.write(original)
                    with tempfile.TemporaryDirectory(dir=raiz) as temporal:
                        preparado = Path(temporal) / archivo.name
                        preparado.write_bytes(datos)
                        preparado.replace(archivo)
                except (OSError, ValueError) as error:
                    messagebox.showerror("Configuración", str(error), parent=ventana)
                    return
                self.estado.set(f"Respaldo guardado: {Path(respaldo.name).name}")
                ventana.destroy()

            botones = ttk.Frame(ventana, padding=10)
            botones.pack(fill="x")
            ttk.Button(botones, text="Cerrar", command=ventana.destroy).pack(side="right")
            ttk.Button(botones, text="Guardar cambios", command=guardar).pack(side="right", padx=8)

        self.operar(abrir)


def evitar_aviso_barra_juegos(app):
    """Sin la Barra de juegos de Xbox, Windows interrumpe los juegos con un aviso de ms-gamingoverlay."""
    import gestor_barra_juegos
    try:
        if gestor_barra_juegos.evitar_aviso():
            app.estado.set("Se desactivó el aviso de la Barra de juegos de Xbox en este equipo.")
    except OSError:
        pass


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("El gestor se ejecuta en Windows.")
    if len(sys.argv) in (3, 4) and sys.argv[1] == "--verificar":
        informe = Path(sys.argv[2])
        try:
            from controller_studio import TEMA, VistaMando
            from gestor_mandos_windows import Mando
            from gestor_teknoparrot_editor import opciones_fisicas

            formatos_compresion = ejecutar_7zip("i", "-sccUTF-8")
            if not all(formato in formatos_compresion for formato in ("7z", "Rar", "zip")):
                raise RuntimeError("El portable no incluye los formatos de 7-Zip esperados.")
            contexto = contexto_tls()
            if not contexto.check_hostname:
                raise RuntimeError("La validación TLS debe comprobar el nombre del servidor.")
            mandos_xinput()
            mandos_directinput()
            app = Gestor()
            app.update()
            titulos = tuple(app.pestañas.tab(pagina, "text") for pagina in app.pestañas.tabs())
            if titulos != ("Inicio", "Biblioteca", "Juegos probados", "Cargar sistemas", "Migrar RetroBat", "BIOS", "Emuladores", "Firmware",
                           "Mandos",
                           "Configurar RetroBat", "Modo arcade"):
                raise RuntimeError(f"Pestañas inesperadas: {titulos}")
            if not (Path(__file__).resolve().parent / "modo_arcade/ModoArcade.exe").is_file():
                raise RuntimeError("El portable no incluye Modo arcade.")
            from gestor_firmware import catalogo_incluido
            if "psvita" not in catalogo_incluido():
                raise RuntimeError("El portable no incluye el catálogo de firmware.")
            from gestor_emuladores import rutas_incluidas
            if "pcsx2" not in rutas_incluidas():
                raise RuntimeError("El portable no incluye las rutas de los emuladores.")
            # Música a OGG: libsndfile incluido y FFmpeg instalado desde la copia del portable (sin red).
            import numpy
            import soundfile
            from urllib.error import URLError
            from gestor_medios import convertir_a_ogg

            def sin_internet(*_):
                raise URLError("prueba sin internet")

            with tempfile.TemporaryDirectory() as prueba_audio:
                prueba_audio = Path(prueba_audio)
                if gestor_complementos.instalar_ffmpeg(prueba_audio, abrir=sin_internet) != "incluido":
                    raise RuntimeError("No se instaló la copia de FFmpeg incluida.")
                ffmpeg = gestor_complementos.ruta_ffmpeg(prueba_audio)
                onda = numpy.sin(numpy.arange(44100) * 0.06).repeat(2).reshape(-1, 2) * 0.2
                soundfile.write(prueba_audio / "tono.mp3", onda, 44100, format="MP3")
                soundfile.write(prueba_audio / "tono.wav", onda, 44100)
                subprocess.run([str(ffmpeg), "-loglevel", "error", "-i", str(prueba_audio / "tono.wav"),
                                str(prueba_audio / "tono.m4a")], check=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for origen in ("tono.mp3", "tono.m4a"):
                    salida = prueba_audio / f"{origen}.ogg"
                    convertir_a_ogg(prueba_audio / origen, salida, lambda *_: None,
                                    (prueba_audio / origen).stat().st_size, ffmpeg)
                    if soundfile.info(salida).subtype != "VORBIS":
                        raise RuntimeError(f"No se convirtió {origen} a OGG.")
            for panel in (app.panel_biblioteca, app.panel_cargar, app.panel_migracion,
                          app.panel_mandos, app.panel_ajustes):
                app.pestañas.select(panel)
                app.update_idletasks()
            app.pestañas.select(app.panel_firmware)
            app.update_idletasks()
            app.pestañas.select(app.panel_emuladores)
            app.update_idletasks()
            ventana = tk.Toplevel(app)
            pulsaciones = []
            vista = VistaMando(ventana, pulsaciones.append)
            vista.pack(fill="both", expand=True)
            app.update()
            for mando, entrada in ((Mando("Xbox", "XInput", 0), "south"),
                                   (Mando("Encoder", "DirectInput", 0, botones=1), "b0")):
                nombres = opciones_fisicas(mando)
                vista.dibujar(mando, nombres)
                if set(vista.botones) != set(nombres):
                    raise RuntimeError(f"Controller Studio no dibujó todas las entradas de {mando.api}.")
                vista.iluminar({entrada}, entrada)
                boton = vista.botones[entrada]
                if vista.itemcget(boton, "fill") != TEMA["active"]:
                    raise RuntimeError(f"Controller Studio no resaltó {entrada}.")
                x1, y1, x2, y2 = vista.coords(boton)
                vista.event_generate("<Button-1>", x=round((x1 + x2) / 2), y=round((y1 + y2) / 2))
            if pulsaciones != ["south", "b0"]:
                raise RuntimeError(f"Clics inesperados en Controller Studio: {pulsaciones}")
            ventana.destroy()
            app.destroy()
            if len(sys.argv) == 4:
                from gestor_firmware import GUARDADO, LISTO, Revision, aplicar_firmware, requisitos_firmware

                prueba = Path(sys.argv[3]).resolve()
                ps3 = next(r for r in requisitos_firmware(prueba, {}) if r.sistema == "PlayStation 3")
                resultado, = aplicar_firmware(prueba, [Revision(ps3, GUARDADO, "Instalar")], None,
                                               lambda *_: None)
                if not resultado.endswith(f"— {LISTO}") or not ps3.instalado[0].is_file():
                    raise RuntimeError(f"Firmware desde el portable: {resultado}")
                # La extracción incluida sigue disponible después de lanzar el emulador.
                ejecutar_7zip("i", "-sccUTF-8")
            informe.write_text("OK\n", encoding="utf-8")
        except Exception:
            import traceback
            informe.write_text(traceback.format_exc(), encoding="utf-8")
            raise SystemExit(1) from None
    else:
        app = Gestor()
        app.after(1000, lambda: evitar_aviso_barra_juegos(app))
        app.after(1200, app.revisar_complementos)
        if getattr(sys, "frozen", False):
            app.after(750, app.buscar_actualizacion_gestor)
        app.mainloop()
