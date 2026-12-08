"""Diagnóstico de los juegos arcade (MAME, FBNeo, CPS, Neo Geo, NAOMI…) desde el Gestor."""

from pathlib import Path
from queue import Empty, Queue
from threading import Event
from xml.etree import ElementTree
import csv
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from gestor_diagnostico_mame import NOMBRE_DESCONOCIDO, diagnosticar_sistema
from gestor_duplicados import dependencias_catalogo, marca_archivo, registrar_diagnostico
from gestor_sin_funcionar import (CARPETA_SIN_FUNCIONAR, JuegoNoArranca, apartar_no_arrancan, apartar_sin_funcionar,
                                  guardar_pruebas, leer_pruebas, prueba_guardada, renombrar_set,
                                  revisar_sin_funcionar)
import gestor_piezas
from gestor_ocultar_no_arrancan import mostrar_no_arrancan, ocultar_no_arrancan


ESTADOS = {
    "arranca": "Jugable",
    "falla": "No arranca",
    "pieza": "Necesario para un jugable",
    "verificado": "Archivos verificados",
    "sin_probar": "Sin comprobar",
}
MEDIOS = {"images", "videos", "manuals", "music", "downloaded_images", "screenshots", "media"}


NOMBRES_SISTEMA = {"mame": "MAME", "fbneo": "FinalBurn Neo", "cps1": "Capcom CPS-1", "cps2": "Capcom CPS-2",
                   "cps3": "Capcom CPS-3", "neogeo": "Neo Geo", "naomi": "Sega NAOMI",
                   "naomi2": "Sega NAOMI 2", "atomiswave": "Sammy Atomiswave"}


def sistemas_disponibles(raiz):
    return [s for s in gestor_piezas.SISTEMAS if (Path(raiz) / "roms" / s).is_dir()]


def archivos_mame(raiz, sistema="mame"):
    base = Path(raiz) / "roms" / sistema
    if not base.is_dir():
        raise ValueError(f"Esta instalación no tiene la carpeta roms/{sistema}.")
    juegos = []
    def fallo(error):
        raise error
    for carpeta, subcarpetas, nombres in os.walk(base, onerror=fallo):
        subcarpetas[:] = [c for c in subcarpetas if c.casefold() not in MEDIOS and not c.startswith(".")]
        juegos.extend(Path(carpeta) / nombre for nombre in nombres
                      if Path(nombre).suffix.casefold() in {".zip", ".7z"})
    return sorted(juegos, key=lambda ruta: (ruta.stem.casefold(), str(ruta).casefold()))


def nombres_mame(raiz, sistema="mame"):
    base = Path(raiz) / "roms" / sistema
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


def sistema_de(raiz, elegido):
    try:
        return Path(elegido).resolve().relative_to((Path(raiz) / "roms").resolve()).parts[0]
    except (ValueError, IndexError, TypeError, OSError):
        return "mame"


def abrir(gestor, raiz, elegido=None, sistema=None):
    raiz = raiz.resolve()
    disponibles = sistemas_disponibles(raiz)
    if not disponibles:
        messagebox.showinfo("Diagnóstico arcade", "Esta instalación no tiene carpetas de juegos arcade.")
        return
    sistema = sistema or sistema_de(raiz, elegido)
    if sistema not in disponibles:
        sistema = "mame" if "mame" in disponibles else disponibles[0]
    gestor.ejecutar(lambda: (archivos_mame(raiz, sistema), nombres_mame(raiz, sistema)),
                    lambda datos: PanelDiagnostico(gestor, raiz, *datos, elegido=elegido, sistema=sistema),
                    f"Leyendo juegos de {NOMBRES_SISTEMA[sistema]}…")


def motivo_piezas(piezas):
    malas = [p for p in piezas if p.estado not in ("Lista", "Presente (7z, sin verificar)")]
    if not malas:
        return ""
    return "Faltan piezas: " + ", ".join(f"{p.nombre}.zip ({p.tipo})" for p in malas)


def piezas_de_jugables(catalogo, juegos, resultados):
    """{índice: [archivos jugables]} de los que no arrancan solos pero cuyas piezas usa una versión jugable.

    Por ejemplo 1944.zip no abre, pero 1944d.zip (jugable) toma archivos de él: debe quedarse.
    """
    if not catalogo:
        return {}
    usados = {}
    for i, ruta in enumerate(juegos):
        if resultados.get(i, {}).get("estado") == "arranca":
            for nombre in dependencias_catalogo(catalogo, ruta.stem.casefold()):
                usados.setdefault(nombre, []).append(ruta.name)
    return {i: sorted(set(usados[ruta.stem.casefold()])) for i, ruta in enumerate(juegos)
            if resultados.get(i, {}).get("estado") == "falla" and ruta.stem.casefold() in usados}


def motivo_pieza(jugables):
    lista = ", ".join(jugables[:3]) + (f" y {len(jugables) - 3} más" if len(jugables) > 3 else "")
    return (f"No arranca solo, pero la versión jugable {lista} usa sus archivos. Se queda en su lugar: "
            "si lo mueves, esa versión deja de funcionar.")


class PanelDiagnostico(tk.Toplevel):
    def __init__(self, gestor, raiz, juegos, nombres, elegido=None, sistema="mame"):
        super().__init__(gestor)
        self.sistema = sistema
        self.title(f"Diagnóstico arcade · {NOMBRES_SISTEMA[sistema]}")
        self.geometry("980x620")
        self.gestor = gestor
        self.raiz = raiz
        self.catalogo = None
        self.cache = gestor.diagnosticos_mame
        self.juegos = juegos
        self.nombres = nombres
        self.resultados = {}
        guardadas = leer_pruebas(raiz)
        for i, ruta in enumerate(juegos):
            previo = self.cache.get(ruta)
            if previo:
                try:
                    if marca_archivo(ruta) == previo[0]:
                        self.resultados[i] = previo[1]
                except OSError:
                    pass
            if i not in self.resultados:
                # Pruebas hechas antes, incluso en otro PC: quedan guardadas dentro de este RetroBat.
                anterior = prueba_guardada(raiz, ruta, guardadas)
                if anterior:
                    self.resultados[i] = anterior
        self.probados = {}
        self.piezas = {}
        self.cancelar = Event()
        self.eventos = Queue()
        self.trabajando = False
        self.filtro = tk.StringVar()
        self.estado = tk.StringVar(value="Todos")
        self.avance = tk.StringVar(value=f"{len(juegos)} archivos en roms/{sistema}")
        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)
        filtros = ttk.Frame(marco)
        filtros.pack(fill="x")
        ttk.Label(filtros, text="Sistema").pack(side="left")
        self.eleccion = tk.StringVar(value=NOMBRES_SISTEMA[sistema])
        selector = ttk.Combobox(filtros, textvariable=self.eleccion, state="readonly", width=18,
                                values=[NOMBRES_SISTEMA[s] for s in sistemas_disponibles(raiz)])
        selector.pack(side="left", padx=(4, 10))
        selector.bind("<<ComboboxSelected>>", lambda _: self.cambiar_sistema())
        ttk.Label(filtros, text="Buscar").pack(side="left")
        ttk.Entry(filtros, textvariable=self.filtro).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(filtros, text="Guardar informe…", command=self.guardar).pack(side="right")
        vistas = ttk.Frame(marco)
        vistas.pack(fill="x", pady=(6, 0))
        ttk.Label(vistas, text="Ver").pack(side="left", padx=(0, 6))
        self.titulos = {}
        for valor in ("Todos", ESTADOS["arranca"], ESTADOS["falla"], ESTADOS["pieza"],
                      ESTADOS["sin_probar"], ESTADOS["verificado"]):
            self.titulos[valor] = tk.StringVar(value=valor)
            ttk.Radiobutton(vistas, textvariable=self.titulos[valor], value=valor,
                            variable=self.estado).pack(side="left", padx=(0, 10))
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
        acciones = [("Probar lista", lambda: self.iniciar(True, True)),
                    ("Probar selección", lambda: self.iniciar(True, False)),
                    ("Revisar solo archivos", lambda: self.iniciar(False, True)),
                    ("Detener", self.cancelar.set), ("Reparar piezas…", self.reparar),
                    ("Corregir nombre del archivo…", self.corregir_nombres),
                    ("Apartar los que no arrancan…", self.apartar_no_arrancan)]
        for texto, accion in acciones:
            ttk.Button(botones, text=texto, command=accion).pack(side="left", padx=(0, 4))
        menu = ttk.Frame(marco)
        menu.pack(fill="x", pady=(4, 0))
        ttk.Label(menu, text="Menú de RetroBat, todos los sistemas:").pack(side="left", padx=(0, 6))
        ttk.Button(menu, text="Ocultar los que no arrancan", command=self.ocultar_en_menu).pack(
            side="left", padx=(0, 4))
        ttk.Button(menu, text="Volver a mostrarlos", command=self.mostrar_en_menu).pack(side="left")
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
        self.after(300, self.buscar_piezas)

    def cerrar(self):
        self.cancelar.set()
        self.destroy()

    def cambiar_sistema(self):
        elegido = next(s for s, n in NOMBRES_SISTEMA.items() if n == self.eleccion.get())
        if elegido == self.sistema or self.gestor.ocupado:
            self.eleccion.set(NOMBRES_SISTEMA[self.sistema])
            return
        self.cerrar()
        abrir(self.gestor, self.raiz, sistema=elegido)

    def cargar_catalogo(self, informar):
        if self.catalogo is None:
            try:
                self.catalogo = gestor_piezas.catalogo_para(self.raiz, self.sistema, informar)
            except (OSError, ValueError, KeyError, StopIteration) as error:
                raise ValueError("No se pudo obtener el catálogo del emulador. Revisa la conexión a "
                                 f"internet y vuelve a intentar. ({error})") from error
        return self.catalogo

    def buscar_piezas(self):
        """Al abrir: si hay jugables y fallidos, revisa cuáles fallidos necesita una versión jugable."""
        if not self.winfo_exists() or self.gestor.ocupado or self.trabajando:
            return
        estados = {r.get("estado") for r in self.resultados.values()}
        if not {"arranca", "falla"} <= estados:
            return
        if self.catalogo is not None:
            self.actualizar_piezas()
            return
        self.gestor.ejecutar(lambda informar: self.cargar_catalogo(informar),
                             lambda _: self.winfo_exists() and self.actualizar_piezas(),
                             "Revisando qué versiones usan piezas de otras…", con_progreso=True,
                             padre_dialogos=self, al_fallar=lambda *_: None)

    def actualizar_piezas(self):
        self.piezas = piezas_de_jugables(self.catalogo, self.juegos, self.resultados)
        self.filtrar()

    def estado_de(self, i):
        if i in self.piezas:
            return ESTADOS["pieza"]
        return ESTADOS.get(self.resultados.get(i, {}).get("estado"), ESTADOS["sin_probar"])

    def fila(self, i):
        ruta = self.juegos[i]
        resultado = self.resultados.get(i, {})
        relativa = ruta.relative_to(self.raiz / "roms" / self.sistema).as_posix()
        nombre = self.nombres.get(ruta)
        motivo = motivo_pieza(self.piezas[i]) if i in self.piezas else resultado.get("motivo", "")
        return (f"{nombre} · {relativa}" if nombre else relativa, self.estado_de(i), motivo)

    def visible(self, fila):
        return (self.estado.get() in ("Todos", fila[1]) and
                self.filtro.get().casefold() in " ".join(fila).casefold())

    def contar(self):
        cuentas = {}
        for i in range(len(self.juegos)):
            estado = self.estado_de(i)
            cuentas[estado] = cuentas.get(estado, 0) + 1
        for valor, variable in self.titulos.items():
            variable.set(f"{valor} ({len(self.juegos) if valor == 'Todos' else cuentas.get(valor, 0)})")

    def filtrar(self):
        self.contar()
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
        i = int(seleccion[0]) if seleccion else None
        motivo = motivo_pieza(self.piezas[i]) if i in self.piezas else resultado.get("motivo")
        lineas = [resultado.get("motor"), motivo, resultado.get("evidencia")]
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
            try:
                catalogo = self.cargar_catalogo(informar)
            except ValueError as error:
                catalogo = None
                aviso = str(error)
            for numero, i in enumerate(ids, 1):
                if self.cancelar.is_set():
                    break
                ruta = self.juegos[i]
                informar(numero - 1, len(ids), "Probando juegos" if probar else "Revisando archivos")
                marca = None
                try:
                    marca = marca_archivo(ruta)
                    if probar or self.sistema == "mame":
                        resultado = diagnosticar_sistema(self.raiz, self.sistema, ruta, probar=probar)
                    else:
                        resultado = {"ruta": str(ruta), "estado": "verificado",
                                     "motivo": "Juego y piezas completos según el catálogo del emulador."}
                    piezas = (gestor_piezas.revisar_juego(self.raiz, self.sistema, ruta, catalogo)
                              if catalogo is not None else None)
                    if catalogo is None:
                        resultado.setdefault("evidencia", aviso)
                        if self.sistema != "mame" and not probar:
                            resultado.update(estado="sin_probar", motivo=aviso)
                    elif piezas is None and self.sistema != "mame" and not probar:
                        resultado.update(estado="sin_probar",
                                         motivo="El catálogo del emulador no reconoce este nombre de archivo.")
                    elif piezas and motivo_piezas(piezas):
                        faltan = motivo_piezas(piezas)
                        if resultado.get("estado") != "arranca":
                            resultado["estado"] = "falla"
                            resultado["motivo"] = (f"{faltan}. {resultado.get('motivo', '')}".strip()
                                                   if self.sistema == "mame" or probar
                                                   else f"{faltan}. Usa «Reparar piezas…».")
                    if resultado.get("motivo") == NOMBRE_DESCONOCIDO and catalogo is not None:
                        resultado.update(gestor_piezas.pista_nombre(catalogo, ruta))
                except (ValueError, OSError) as error:
                    resultado = {"ruta": str(ruta), "estado": "sin_probar", "motivo": str(error)}
                self.eventos.put((i, marca, resultado, numero, len(ids), probar))

        def terminar(*_):
            self.trabajando = False
            if self.winfo_exists():
                self.recibir()
                self.actualizar_piezas()
                if self.probados:
                    try:
                        guardar_pruebas(self.raiz, self.probados)
                    except OSError:
                        pass
                    self.probados = {}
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
                self.probados[ruta] = res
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
                                               initialfile=f"Diagnóstico {NOMBRES_SISTEMA[self.sistema]}.csv",
                                               filetypes=[("Informe CSV", "*.csv")])
        if destino:
            try:
                guardar_informe(destino, self.juegos, self.nombres, self.resultados)
            except OSError as error:
                messagebox.showerror(self.title(), str(error), parent=self)

    def corregir_nombres(self):
        """Renombra al nombre corto que pide el emulador los ZIP cuyo contenido es un juego conocido."""
        if self.gestor.ocupado or self.trabajando:
            return
        elegidos = [int(i) for i in self.tabla.selection()] or range(len(self.juegos))
        cambios = [(i, self.resultados[i]["sugerido"]) for i in elegidos
                   if self.resultados.get(i, {}).get("sugerido")]
        if not cambios:
            messagebox.showinfo(self.title(), "No hay archivos con un nombre que se pueda corregir. Primero usa "
                                "«Probar lista»: si el contenido de un ZIP es un juego conocido con otro nombre, "
                                "aquí se le pone el nombre correcto.", parent=self)
            return
        lista = "\n".join(f"• {self.juegos[i].name} → {codigo}{self.juegos[i].suffix}" for i, codigo in cambios[:10])
        if len(cambios) > 10:
            lista += f"\n… y {len(cambios) - 10} más."
        if not messagebox.askyesno("Corregir nombre del archivo",
                                   f"¿Cambiar el nombre de {len(cambios)} archivo(s)?\n\n{lista}\n\n"
                                   "El nombre que ves en RetroBat y su ficha se conservan.", parent=self):
            return

        def trabajar():
            hechos, errores = [], []
            for i, codigo in cambios:
                try:
                    hechos.append((i, renombrar_set(self.raiz, self.sistema, self.juegos[i], codigo)))
                except (OSError, ValueError) as error:
                    errores.append(f"{self.juegos[i].name}: {error}")
            return hechos, errores

        def terminar(resultado):
            hechos, errores = resultado
            if self.winfo_exists():
                for i, nueva in hechos:
                    anterior = self.juegos[i]
                    if anterior in self.nombres:
                        self.nombres[nueva] = self.nombres.pop(anterior)
                    self.juegos[i] = nueva
                    self.resultados.pop(i, None)
                self.actualizar_piezas()
                self.avance.set(f"{len(hechos)} archivo(s) renombrados. Vuelve a probarlos con «Probar selección».")
            texto = f"{len(hechos)} archivo(s) renombrados."
            if errores:
                texto += "\n\nNo se pudieron cambiar:\n" + "\n".join(errores[:8])
            messagebox.showinfo("Corregir nombre del archivo", texto,
                                parent=self if self.winfo_exists() else self.gestor)

        self.gestor.ejecutar(trabajar, terminar, "Corrigiendo nombres de archivo…", padre_dialogos=self)

    def ocultar_en_menu(self):
        """Esconde del menú de RetroBat, en todos los sistemas, los juegos cuya prueba dice que no arrancan."""
        if self.gestor.ocupado or self.trabajando:
            return
        if not messagebox.askyesno(
                "Ocultar los que no arrancan",
                "¿Ocultar del menú de RetroBat los juegos que no arrancan, en todos los sistemas?\n\n"
                "Se usan las pruebas de «Probar lista» de cada sistema. Los archivos no se mueven: así las "
                "versiones jugables que usan sus piezas siguen funcionando. Si después un juego pasa a ser "
                "jugable, vuelve a aparecer al usar este botón otra vez.\n\nRetroBat debe estar cerrado.",
                parent=self):
            return

        def terminar(resultado):
            cuentas, mostrados = resultado
            detalle = "\n".join(f"• {NOMBRES_SISTEMA.get(s, s)}: {n}" for s, n in sorted(cuentas.items()))
            texto = (f"Quedaron ocultos {sum(cuentas.values())} juego(s) que no arrancan:\n\n{detalle}"
                     if cuentas else "No hay juegos marcados como «No arranca» en las pruebas guardadas.")
            if mostrados:
                texto += f"\n\nVolvieron al menú {mostrados} que ahora son jugables."
            texto += "\n\nLos archivos siguen en su carpeta. Al abrir RetroBat ya no aparecerán."
            messagebox.showinfo("Ocultar los que no arrancan", texto,
                                parent=self if self.winfo_exists() else self.gestor)
            self.gestor.cargar_sistemas()

        self.gestor.ejecutar(lambda: ocultar_no_arrancan(self.raiz), terminar,
                             "Ocultando del menú los juegos que no arrancan…", padre_dialogos=self)

    def mostrar_en_menu(self):
        if self.gestor.ocupado or self.trabajando:
            return
        if not messagebox.askyesno("Volver a mostrarlos",
                                   "¿Volver a mostrar en RetroBat todos los juegos que se ocultaron por no "
                                   "arrancar? RetroBat debe estar cerrado.", parent=self):
            return

        def terminar(total):
            messagebox.showinfo("Volver a mostrarlos", f"Volvieron al menú {total} juego(s).",
                                parent=self if self.winfo_exists() else self.gestor)
            self.gestor.cargar_sistemas()

        self.gestor.ejecutar(lambda: mostrar_no_arrancan(self.raiz), terminar,
                             "Mostrando de nuevo los juegos ocultos…", padre_dialogos=self)

    def apartar_no_arrancan(self):
        if self.gestor.ocupado or self.trabajando:
            return
        elegidos = [int(i) for i in self.tabla.selection()] or range(len(self.juegos))
        ids = [i for i in elegidos if self.resultados.get(i, {}).get("estado") == "falla" and i not in self.piezas]
        if not ids:
            if any(i in self.piezas for i in elegidos):
                messagebox.showinfo(self.title(), "Los que quedan sin arrancar son «Necesario para un jugable»: "
                                    "tus versiones jugables usan sus archivos, por eso se quedan en su lugar.",
                                    parent=self)
                return
            messagebox.showinfo(self.title(), "No hay juegos marcados como «No arranca». Primero usa «Probar lista»."
                                "\n\nSi alguno se puede reparar, usa antes «Reparar piezas…» y vuelve a probarlo.",
                                parent=self)
            return
        casos = []
        for i in ids:
            ruta = self.juegos[i]
            try:
                marca = marca_archivo(ruta)
            except OSError:
                continue
            casos.append(JuegoNoArranca(ruta, self.nombres.get(ruta, ruta.stem),
                                        self.resultados[i].get("motivo", ""), marca))
        lista = "\n".join(f"• {c.nombre} ({c.ruta.name})" for c in casos[:10])
        if len(casos) > 10:
            lista += f"\n… y {len(casos) - 10} más."
        if not messagebox.askyesno(
                "Apartar los que no arrancan",
                f"¿Mover {len(casos)} juego(s) que no arrancan a roms/{CARPETA_SIN_FUNCIONAR}/{self.sistema}?\n\n{lista}\n\n"
                "Saldrán del menú de RetroBat. Se deja un informe en TXT con el nombre del juego y su archivo para "
                "buscarlo. Los que otros juegos necesitan como pieza se quedan en su lugar.", parent=self):
            return

        def trabajar(informar):
            try:
                catalogo = self.cargar_catalogo(informar)
            except ValueError:
                catalogo = None
            return apartar_no_arrancan(self.raiz, self.sistema, casos, catalogo,
                                       nombre_sistema=NOMBRES_SISTEMA[self.sistema])

        def terminar(resultado):
            movidos, informe = resultado
            if self.winfo_exists():
                retirados = set(movidos)
                anteriores = {ruta: self.resultados.get(i) for i, ruta in enumerate(self.juegos)}
                self.juegos = [ruta for ruta in self.juegos if ruta not in retirados]
                self.resultados = {i: anteriores[ruta] for i, ruta in enumerate(self.juegos) if anteriores.get(ruta)}
                self.actualizar_piezas()
                self.avance.set(f"{len(movidos)} juegos apartados · informe en {informe}")
            self.gestor.cargar_sistemas()
            padre = self if self.winfo_exists() else self.gestor
            if messagebox.askyesno("Juegos que no arrancan",
                                   f"{len(movidos)} de {len(casos)} juegos se apartaron.\n\nInforme: {informe}\n\n"
                                   "¿Abrir el informe?", parent=padre):
                try:
                    os.startfile(informe)
                except OSError:
                    pass

        self.gestor.ejecutar(trabajar, terminar, "Apartando juegos que no arrancan…", con_progreso=True,
                             padre_dialogos=self)

    def revisar_apartado(self, rutas, catalogo, informar):
        informar(0, None, "Verificando qué juegos siguen incompletos…")
        casos = revisar_sin_funcionar(self.raiz, self.sistema, rutas, catalogo)
        if self.sistema != "mame" or not casos:
            return casos, []
        try:
            fb = gestor_piezas.catalogo_fbneo(informar)
            alternativas = {c.ruta for c in casos if gestor_piezas.funciona_con_fbneo(self.raiz, c.ruta, fb)}
        except (OSError, ValueError, ElementTree.ParseError):
            alternativas = set()
        return [c for c in casos if c.ruta not in alternativas], sorted(alternativas)

    def apartar_seleccion(self):
        if self.gestor.ocupado or self.trabajando:
            return
        rutas = [self.juegos[int(i)] for i in self.tabla.selection()]
        if not rutas:
            messagebox.showinfo(self.title(), "Selecciona las filas de los juegos que quieres revisar para apartar.", parent=self)
            return

        def trabajar(informar):
            catalogo = self.cargar_catalogo(informar)
            casos, alternativas = self.revisar_apartado(rutas, catalogo, informar)
            return casos, alternativas, catalogo

        def terminar(resultado):
            if self.winfo_exists():
                casos, alternativas, catalogo = resultado
                self.confirmar_apartado(self, casos, catalogo, alternativas=alternativas)

        self.gestor.ejecutar(trabajar, terminar, "Revisando selección…", con_progreso=True, padre_dialogos=self,
                             mostrar_fase=lambda fase: self.avance.set(fase) if self.winfo_exists() else None)

    def confirmar_apartado(self, ventana, casos, catalogo, *, alternativas=()):
        if self.gestor.ocupado or self.trabajando or not self.winfo_exists():
            return
        aptos = [c for c in casos if not c.proteccion]
        protegidos = [c for c in casos if c.proteccion]
        detalle = "\n".join(f"• {c.nombre}: {c.proteccion}" for c in protegidos[:8])
        if len(protegidos) > 8:
            detalle += f"\n… y {len(protegidos) - 8} más."
        if alternativas:
            detalle += f"\n\n{len(alternativas)} juego(s) completos para FinalBurn Neo se quedan en su sitio."
        if not aptos:
            messagebox.showinfo("Apartar juegos sin funcionar",
                                "No se verificaron ZIP aptos para mover." + (f"\n\n{detalle}" if detalle else ""), parent=ventana)
            return
        nombres = "\n".join(f"• {c.nombre} ({c.ruta.name})" for c in aptos[:8])
        if len(aptos) > 8:
            nombres += f"\n… y {len(aptos) - 8} más."
        if not messagebox.askyesno("Apartar juegos sin funcionar",
                                  f"¿Mover {len(aptos)} juego(s) a roms/Sin funcionar/{self.sistema}?\n\n{nombres}\n\n"
                                  "Quedarán fuera del menú de RetroBat. Sus nombres y piezas faltantes quedarán en el informe."
                                  + (f"\n\nSe quedan en su sitio:\n{detalle}" if detalle else ""), parent=ventana):
            return

        def apartado(resultado):
            movidos, informe = resultado
            if ventana is not self and ventana.winfo_exists():
                ventana.destroy()
            if self.winfo_exists():
                retirados = set(movidos)
                self.juegos = [ruta for ruta in self.juegos if ruta not in retirados]
                self.resultados.clear()
                self.filtrar()
                self.avance.set(f"{len(movidos)} juegos apartados.")
            self.gestor.cargar_sistemas()
            padre = self if self.winfo_exists() else self.gestor
            messagebox.showinfo("Juegos sin funcionar", f"{len(movidos)} juegos apartados.\n\nInforme: {informe}", parent=padre)

        self.gestor.ejecutar(lambda: apartar_sin_funcionar(self.raiz, self.sistema, casos, catalogo), apartado,
                             "Apartando juegos sin funcionar…", padre_dialogos=ventana)

    def reparar(self):
        if self.gestor.ocupado or self.trabajando:
            return
        ids = self.tabla.selection() or self.tabla.get_children()
        if not ids:
            messagebox.showinfo(self.title(), "No hay juegos en la lista.", parent=self)
            return
        rutas = [self.juegos[int(i)] for i in ids]
        alcance = "el juego elegido" if len(rutas) == 1 else f"los {len(rutas)} juegos de la lista"
        if not messagebox.askyesno(
                self.title(), f"¿Buscar y armar las piezas (BIOS, dispositivos, juegos padre y chips del propio "
                f"juego) que necesita {alcance}?\n\nSe usan chips verificados de tus propios archivos. "
                "Si al archivo de un juego le faltan chips (un set de otra versión), se rehace con los "
                "correctos. Todo lo que se cambie queda respaldado.", parent=self):
            return
        extras = []
        if messagebox.askyesno(self.title(), "¿Quieres buscar también en otra carpeta, por ejemplo un disco "
                               "con tu colección de ROMs?", parent=self):
            carpeta = filedialog.askdirectory(parent=self, title="Carpeta con más ROMs")
            if carpeta:
                extras.append(Path(carpeta))

        sistema = self.sistema

        def trabajar(informar):
            catalogo = self.cargar_catalogo(informar)
            piezas = gestor_piezas.reparar_juegos(self.raiz, sistema, rutas, catalogo, informar,
                                                  extras=extras, cancelar=self.cancelar)
            casos, alternativos = [], []
            if not self.cancelar.is_set():
                casos, alternativos = self.revisar_apartado(rutas, catalogo, informar)
            return piezas, alternativos, casos, catalogo

        def terminar(datos):
            piezas, alternativos, casos, catalogo = datos
            self.cache.clear()
            self.resultados.clear()
            if not self.winfo_exists():
                return
            self.filtrar()
            texto = gestor_piezas.informe_texto(piezas)
            if alternativos:
                texto += (f"\n\n{len(alternativos)} juego(s) con piezas pendientes en MAME están completos "
                          "para FinalBurn Neo: " + ", ".join(r.stem for r in alternativos[:12])
                          + ("…" if len(alternativos) > 12 else ""))
            aptos = [caso for caso in casos if not caso.proteccion]
            protegidos = [caso for caso in casos if caso.proteccion]
            if protegidos:
                texto += "\n\nSe quedan en su carpeta:\n" + "\n".join(
                    f"• {c.nombre} ({c.ruta.name}): {c.proteccion}" for c in protegidos)

            apartar = lambda ventana: self.confirmar_apartado(ventana, casos, catalogo)
            InformePiezas(self, texto, apartar=apartar if aptos else None)
            if alternativos and messagebox.askyesno(
                    self.title(), f"¿Copiar esos {len(alternativos)} juegos al sistema FinalBurn Neo para jugarlos "
                    "desde ahí? El original se queda en MAME.", parent=self):
                fb = gestor_piezas.catalogo_fbneo(lambda *a: None)
                self.gestor.ejecutar(
                    lambda: sum(len(gestor_piezas.copiar_a_fbneo(self.raiz, r, fb)) for r in alternativos),
                    lambda n: messagebox.showinfo(self.title(), f"Se copiaron {n} archivo(s) a roms/fbneo. "
                                                  "Actualiza la lista de juegos en RetroBat.", parent=self),
                    "Copiando juegos a FinalBurn Neo…")

        self.cancelar.clear()
        self.gestor.ejecutar(trabajar, terminar, "Buscando piezas en tus archivos…", con_progreso=True)


class InformePiezas(tk.Toplevel):
    def __init__(self, padre, texto, *, apartar=None):
        super().__init__(padre)
        self.title("Resultado de la reparación")
        self.geometry("760x420")
        self.minsize(580, 200)
        marco = ttk.Frame(self, padding=10)
        marco.pack(fill="both", expand=True)
        caja = tk.Text(marco, wrap="word")
        caja.insert("1.0", texto)
        caja.configure(state="disabled")
        botones = ttk.Frame(marco)
        botones.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(botones, text="Guardar informe…", command=lambda: self.guardar(texto)).pack(side="left")
        if apartar:
            ttk.Button(botones, text="Apartar juegos sin funcionar…", command=lambda: apartar(self)).pack(side="left", padx=6)
        ttk.Button(botones, text="Cerrar", command=self.destroy).pack(side="right")
        caja.pack(fill="both", expand=True)

    def guardar(self, texto):
        destino = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                               initialfile="Piezas que faltan.txt",
                                               filetypes=[("Texto", "*.txt")])
        if destino:
            Path(destino).write_text(texto, encoding="utf-8")
