"""Diagnóstico de la biblioteca MAME desde el Gestor Arcade."""

from pathlib import Path
from queue import Empty, Queue
from threading import Event
from xml.etree import ElementTree
import csv
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gestor_diagnostico_mame import diagnosticar
from gestor_duplicados import marca_archivo, registrar_diagnostico
from gestor_reparacion_neogeo import reparar


ESTADOS = {
    "arranca": "Arranque comprobado",
    "falla": "Falla detectada",
    "verificado": "Archivos verificados",
    "sin_probar": "Sin comprobar",
}
MEDIOS = {"images", "videos", "manuals", "music", "downloaded_images", "screenshots", "media"}


def archivos_mame(raiz):
    base = Path(raiz) / "roms" / "mame"
    if not base.is_dir():
        raise ValueError("Esta instalación no tiene la carpeta roms/mame.")
    juegos = []
    def fallo(error):
        raise error
    for carpeta, subcarpetas, nombres in os.walk(base, onerror=fallo):
        subcarpetas[:] = [c for c in subcarpetas if c.casefold() not in MEDIOS and not c.startswith(".")]
        juegos.extend(Path(carpeta) / nombre for nombre in nombres
                      if Path(nombre).suffix.casefold() in {".zip", ".7z"})
    return sorted(juegos, key=lambda ruta: (ruta.stem.casefold(), str(ruta).casefold()))


def nombres_mame(raiz):
    base = Path(raiz) / "roms" / "mame"
    try:
        xml = ElementTree.parse(base / "gamelist.xml")
    except (OSError, ElementTree.ParseError):
        return {}
    return {base / juego.findtext("path"): juego.findtext("name")
            for juego in xml.iter("game") if juego.findtext("path") and juego.findtext("name")}


def guardar_informe(destino, juegos, nombres, resultados):
    with Path(destino).open("w", newline="", encoding="utf-8-sig") as archivo:
        salida = csv.writer(archivo, delimiter=";")
        salida.writerow(("Juego", "Ruta", "Estado", "Motor", "Motivo", "Evidencia"))
        for i, ruta in enumerate(juegos):
            res = resultados.get(i, {})
            campos = (nombres.get(ruta, ruta.stem), str(ruta),
                      ESTADOS.get(res.get("estado"), ESTADOS["sin_probar"]),
                      res.get("motor", ""), res.get("motivo", ""), res.get("evidencia", ""))
            salida.writerow("'" + str(v) if str(v).lstrip().startswith(("=", "+", "-", "@")) else v
                            for v in campos)


def abrir(gestor, raiz, elegido=None):
    raiz = raiz.resolve()
    gestor.ejecutar(lambda: (archivos_mame(raiz), nombres_mame(raiz)),
                    lambda datos: PanelDiagnostico(gestor, raiz, *datos, elegido=elegido),
                    "Leyendo juegos MAME…")


class PanelDiagnostico(tk.Toplevel):
    def __init__(self, gestor, raiz, juegos, nombres, elegido=None):
        super().__init__(gestor)
        self.title("Diagnóstico de juegos MAME")
        self.geometry("940x600")
        self.gestor = gestor
        self.raiz = raiz
        self.cache = gestor.diagnosticos_mame
        self.juegos = juegos
        self.nombres = nombres
        self.resultados = {}
        for i, ruta in enumerate(juegos):
            previo = self.cache.get(ruta)
            if previo:
                try:
                    if marca_archivo(ruta) == previo[0]:
                        self.resultados[i] = previo[1]
                except OSError:
                    pass
        self.cancelar = Event()
        self.eventos = Queue()
        self.trabajando = False
        self.filtro = tk.StringVar()
        self.estado = tk.StringVar(value="Todos")
        self.avance = tk.StringVar(value=f"{len(juegos)} archivos en roms/mame")
        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)
        filtros = ttk.Frame(marco)
        filtros.pack(fill="x")
        ttk.Label(filtros, text="Buscar").pack(side="left")
        ttk.Entry(filtros, textvariable=self.filtro).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(filtros, text="Guardar informe…", command=self.guardar).pack(side="right")
        ttk.Combobox(filtros, textvariable=self.estado, state="readonly",
                     values=["Todos", *ESTADOS.values()]).pack(side="left")
        self.tabla = ttk.Treeview(marco, columns=("ruta", "estado", "motivo"), show="headings",
                                  selectmode="extended", height=13)
        for col, titulo, ancho in (("ruta", "Juego y carpeta", 330), ("estado", "Estado", 150),
                                   ("motivo", "Motivo", 360)):
            self.tabla.heading(col, text=titulo)
            self.tabla.column(col, width=ancho)
        scroll = ttk.Scrollbar(marco, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True, pady=6)
        botones = ttk.Frame(marco)
        botones.pack(fill="x")
        for texto, accion in (("Revisar lista", lambda: self.iniciar(False, True)),
                              ("Probar selección", lambda: self.iniciar(True, False)),
                              ("Probar lista", lambda: self.iniciar(True, True)),
                              ("Detener", self.cancelar.set),
                              ("Buscar reparación local", self.reparar)):
            ttk.Button(botones, text=texto, command=accion).pack(side="left", padx=(0, 4))
        ttk.Label(marco, textvariable=self.avance).pack(anchor="w", pady=4)
        self.detalle = tk.Text(marco, height=5, wrap="word", state="disabled")
        self.detalle.pack(fill="x")
        self.tabla.bind("<<TreeviewSelect>>", lambda _: self.mostrar_detalle())
        self.filtro.trace_add("write", lambda *_: self.filtrar())
        self.estado.trace_add("write", lambda *_: self.filtrar())
        self.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.filtrar()
        if elegido in juegos:
            item = str(juegos.index(elegido))
            self.tabla.selection_set(item)
            self.tabla.see(item)

    def cerrar(self):
        self.cancelar.set()
        self.destroy()

    def fila(self, i):
        ruta = self.juegos[i]
        resultado = self.resultados.get(i, {})
        relativa = ruta.relative_to(self.raiz / "roms" / "mame").as_posix()
        nombre = self.nombres.get(ruta)
        return (f"{nombre} · {relativa}" if nombre else relativa,
                ESTADOS.get(resultado.get("estado"), ESTADOS["sin_probar"]), resultado.get("motivo", ""))

    def visible(self, fila):
        return (self.estado.get() in ("Todos", fila[1]) and
                self.filtro.get().casefold() in " ".join(fila).casefold())

    def filtrar(self):
        seleccion = self.tabla.selection()
        self.tabla.delete(*self.tabla.get_children())
        for i in range(len(self.juegos)):
            fila = self.fila(i)
            if self.visible(fila):
                self.tabla.insert("", "end", iid=str(i), values=fila)
        self.tabla.selection_set([s for s in seleccion if self.tabla.exists(s)])

    def mostrar_detalle(self):
        seleccion = self.tabla.selection()
        resultado = self.resultados.get(int(seleccion[0]), {}) if seleccion else {}
        lineas = [resultado.get("motor"), resultado.get("motivo"), resultado.get("evidencia")]
        self.detalle.configure(state="normal")
        self.detalle.delete("1.0", "end")
        self.detalle.insert("1.0", "\n".join(str(v) for v in lineas if v))
        self.detalle.configure(state="disabled")

    def iniciar(self, probar, lista):
        if self.gestor.ocupado:
            return
        ids = [int(i) for i in (self.tabla.get_children() if lista else self.tabla.selection())]
        if not ids:
            messagebox.showinfo(self.title(), "Selecciona al menos un juego.", parent=self)
            return
        if probar and len(ids) > 1 and not messagebox.askyesno(
                self.title(), f"¿Probar el arranque de {len(ids)} archivos uno por uno? Puedes detener la lista.",
                parent=self):
            return
        self.trabajando = True
        self.cancelar.clear()
        self.avance.set("Preparando diagnóstico…")

        def trabajar(informar):
            for numero, i in enumerate(ids, 1):
                if self.cancelar.is_set():
                    break
                ruta = self.juegos[i]
                informar(numero - 1, len(ids), "Probando juegos" if probar else "Revisando archivos")
                marca = None
                try:
                    marca = marca_archivo(ruta)
                    resultado = diagnosticar(self.raiz, ruta, probar=probar)
                except (ValueError, OSError) as error:
                    resultado = {"ruta": str(ruta), "estado": "sin_probar", "motivo": str(error)}
                self.eventos.put((i, marca, resultado, numero, len(ids), probar))

        def terminar(*_):
            self.trabajando = False
            if self.winfo_exists():
                self.recibir()
                prefijo = "Detenido" if self.cancelar.is_set() else "Listo"
                self.avance.set(f"{prefijo} · {self.avance.get()}")

        self.gestor.ejecutar(trabajar, terminar, con_progreso=True, al_fallar=terminar)
        self.after(120, self.recibir)

    def recibir(self):
        try:
            while True:
                i, marca, res, numero, total, probado = self.eventos.get_nowait()
                ruta = self.juegos[i]
                if marca is not None:
                    if registrar_diagnostico(self.cache, ruta, marca, res, solo_archivos=not probado):
                        res = self.cache[ruta][1]
                    else:
                        res = {"estado": "sin_probar", "motivo": "El archivo cambió durante la revisión."}
                self.resultados[i] = res
                fila = self.fila(i)
                if self.tabla.exists(str(i)):
                    if self.visible(fila):
                        self.tabla.item(str(i), values=fila)
                    else:
                        self.tabla.delete(str(i))
                elif self.visible(fila):
                    self.tabla.insert("", "end", iid=str(i), values=fila)
                self.avance.set(f"{numero} de {total} · {ruta.name}")
        except Empty:
            pass
        self.mostrar_detalle()
        if self.trabajando:
            self.after(120, self.recibir)

    def guardar(self):
        destino = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                               initialfile="Diagnóstico MAME.csv",
                                               filetypes=[("Informe CSV", "*.csv")])
        if destino:
            try:
                guardar_informe(destino, self.juegos, self.nombres, self.resultados)
            except OSError as error:
                messagebox.showerror(self.title(), str(error), parent=self)

    def reparar(self):
        ids = self.tabla.selection()
        if self.gestor.ocupado:
            return
        if len(ids) != 1 or self.juegos[int(ids[0])].stem.casefold() != "sonicwi3":
            messagebox.showinfo(self.title(), "Selecciona el archivo sonicwi3 de Aero Fighters 3.", parent=self)
            return
        ruta = self.juegos[int(ids[0])]
        if not messagebox.askyesno(self.title(), "¿Buscar las piezas de BIOS en tus archivos locales y preparar "
                                   "la BIOS de Neo Geo para este juego?", parent=self):
            return

        def terminar(mensaje):
            self.cache.clear()
            self.resultados.clear()
            if self.winfo_exists():
                self.filtrar()
                messagebox.showinfo(self.title(), mensaje, parent=self)
                self.estado.set("Todos")
                self.filtro.set("")
                if self.tabla.exists(ids[0]):
                    self.tabla.selection_set(ids[0])
                    self.iniciar(True, False)

        self.gestor.ejecutar(lambda: reparar(self.raiz, ruta), terminar, "Verificando la BIOS local…")
