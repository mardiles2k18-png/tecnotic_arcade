"""Pestaña Biblioteca: juegos por sistema y estado de cada juego (antes «Biblioteca» y «Preparar juego»)."""

from collections import Counter, defaultdict
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from xml.etree.ElementTree import ParseError

from gestor_biblioteca import (agrupar_por_estilo, editar_nombre, eliminar_juego, eliminar_juegos, estilos_juegos,
                               plan_eliminar)
import gestor_diagnostico_ui
from gestor_duplicados import Entrada, guardar_respaldo, marca_archivo
from gestor_estilos import NO_ES_JUEGO, SIN_ESTILO
import gestor_fichas
from gestor_preparar import SIN_CARPETA, categoria_juego, juegos_instalados
from gestor_preparar_ui import PanelEstado

TODOS = "Todos los sistemas"
CARPETAS = "Carpeta"
ESTILOS = "Categoría (estilo)"


class PanelBiblioteca(ttk.Frame):
    def __init__(self, padre, app):
        super().__init__(padre, padding=16)
        self.app = app
        self.raiz = None
        self.sistemas = {}
        self.juegos = []
        self.por_sistema = {}
        self.opciones = {}
        self.filas_juego = {}
        self.filas_sistema = {}
        self.filas_categoria = {}  # nodo → (nombre, juegos, es_estilo)
        self.estilos = None  # ruta → (estilo, explicación); None mientras no se haya calculado
        self.nota_estilos = ""
        self.ver = tk.StringVar(value=ESTILOS)
        self.sistema = tk.StringVar(value=TODOS)
        self.buscar = tk.StringVar()
        self.resumen = tk.StringVar(value="Selecciona la instalación de RetroBat en Inicio.")

        barra = ttk.Frame(self)
        barra.pack(fill="x")
        ttk.Label(barra, text="Sistema").pack(side="left")
        self.selector = ttk.Combobox(barra, textvariable=self.sistema, state="readonly", width=34, values=(TODOS,))
        self.selector.pack(side="left", padx=(6, 10))
        self.selector.bind("<<ComboboxSelected>>", lambda _: self.mostrar_juegos())
        ttk.Label(barra, text="Ver por").pack(side="left")
        self.selector_ver = ttk.Combobox(barra, textvariable=self.ver, state="readonly", width=19,
                                         values=(CARPETAS, ESTILOS))
        self.selector_ver.pack(side="left", padx=(6, 10))
        self.selector_ver.bind("<<ComboboxSelected>>", lambda _: self.cambiar_vista())
        ttk.Label(barra, text="Buscar").pack(side="left")
        ttk.Entry(barra, textvariable=self.buscar).pack(side="left", fill="x", expand=True, padx=(6, 10))
        self.buscar.trace_add("write", lambda *_: self.mostrar_juegos())
        ttk.Button(barra, text="Respaldos…", command=app.ver_respaldos).pack(side="right")
        ttk.Button(barra, text="Verificar y gestionar duplicados…", command=app.ver_duplicados).pack(
            side="right", padx=6)
        ttk.Button(barra, text="Actualizar", command=self.actualizar).pack(side="right")
        resumen = ttk.Frame(self)
        resumen.pack(fill="x", pady=(6, 4))
        ttk.Button(resumen, text="Diagnóstico arcade…", command=self.diagnostico_mame).pack(side="right")
        ttk.Button(resumen, text="Colección arcade…", command=self.coleccion_arcade).pack(side="right", padx=(0, 6))
        ttk.Button(resumen, text="Informe de juegos sin información…", command=self.informe_sin_informacion).pack(
            side="right", padx=6)
        ttk.Label(resumen, textvariable=self.resumen).pack(side="left")

        division = ttk.PanedWindow(self, orient="horizontal")
        division.pack(fill="both", expand=True)

        izquierda = ttk.Frame(division)
        tabla = ttk.Frame(izquierda)
        tabla.pack(fill="both", expand=True)
        self.arbol = ttk.Treeview(tabla, columns=("juegos",), show="tree headings", selectmode="extended")
        self.arbol.heading("#0", text="Sistema / categoría / juego")
        self.arbol.heading("juegos", text="Juegos")
        self.arbol.column("#0", width=300, minwidth=160)
        self.arbol.column("juegos", width=60, minwidth=50, anchor="center", stretch=False)
        barra_arbol = ttk.Scrollbar(tabla, command=self.arbol.yview)
        self.arbol.configure(yscrollcommand=barra_arbol.set)
        barra_arbol.pack(side="right", fill="y")
        self.arbol.pack(fill="both", expand=True)
        self.arbol.bind("<<TreeviewSelect>>", self.elegir)
        botones = ttk.Frame(izquierda)
        botones.pack(fill="x", pady=(6, 0))
        self.boton_sistema = ttk.Button(botones, text="Eliminar sistema…", command=self.quitar_sistema)
        self.boton_sistema.pack(side="left")
        self.boton_categoria = ttk.Button(botones, text="Eliminar categoría…", command=self.quitar_categoria)
        self.boton_categoria.pack(side="left", padx=6)
        self.boton_borrar = ttk.Button(botones, text="Eliminar juego…", command=self.quitar_juego)
        self.boton_borrar.pack(side="right")
        self.boton_nombre = ttk.Button(botones, text="Corregir nombre…", command=self.editar)
        self.boton_nombre.pack(side="right", padx=6)
        self.boton_asignar = ttk.Button(botones, text="Asignar categoría…", command=self.asignar_categoria)
        self.boton_asignar.pack(side="right")
        division.add(izquierda, weight=2)

        self.estado = PanelEstado(division, app)
        division.add(self.estado, weight=3)
        self.refrescar_botones()

    # ------------------------------------------------------------------ datos
    def coleccion_arcade(self):
        import gestor_coleccion_ui
        juego = self.filas_juego.get(self.seleccion())
        sistema = getattr(getattr(juego, "sistema", None), "identificador", None)
        self.app.operar(lambda raiz: gestor_coleccion_ui.abrir(self.app, raiz, sistema))

    def diagnostico_mame(self):
        juego = self.filas_juego.get(self.seleccion())
        self.app.operar(lambda raiz: gestor_diagnostico_ui.abrir(self.app, raiz, getattr(juego, "ruta", None)))

    def limpiar(self):
        self.raiz = None
        self.sistemas = {}
        self.juegos = []
        self.por_sistema = {}
        self.estilos = None
        self.nota_estilos = ""
        self.selector.configure(values=(TODOS,))
        self.sistema.set(TODOS)
        self.estado.limpiar()
        self.mostrar_juegos()

    def actualizar(self, elegir=None, aviso=None):
        if not self.app.raiz.get():
            return

        def revisar(raiz):
            raiz = raiz.resolve()
            sistemas = self.app.sistemas.copy()
            con_estilos = self.ver.get() == ESTILOS
            previos = self.estilos if self.raiz == raiz and self.sistemas == sistemas else None

            def leer(informar):
                juegos = juegos_instalados(raiz, sistemas, informar)
                categorias = sincronizar(raiz, juegos, informar)
                if not con_estilos:
                    return juegos, None, "", categorias
                return (juegos, *calcular_estilos(raiz, juegos, informar, previos), categorias)

            def mostrar(resultado):
                juegos, estilos, nota, categorias = resultado
                if Path(self.app.raiz.get()).resolve() != raiz:
                    return
                anterior = self.clave_elegida()
                self.raiz, self.sistemas, self.juegos = raiz, sistemas, juegos
                self.estilos, self.nota_estilos = estilos, nota
                if con_estilos and estilos is None:
                    self.ver.set(CARPETAS)
                self.por_sistema = defaultdict(list)
                for juego in juegos:
                    self.por_sistema[juego.clave].append(juego)
                self.opciones = {TODOS: None}
                for clave in sorted(self.por_sistema, key=lambda c: sistemas[c].nombre.casefold()):
                    self.opciones[f"{sistemas[clave].nombre} ({len(self.por_sistema[clave])})"] = clave
                self.selector.configure(values=tuple(self.opciones))
                destino = elegir if elegir in self.por_sistema else anterior
                self.sistema.set(next((k for k, v in self.opciones.items() if v == destino), TODOS))
                self.mostrar_juegos()
                if aviso or categorias:
                    self.app.estado.set(" ".join(texto for texto in (aviso, categorias) if texto))

            self.app.ejecutar(leer, mostrar, "Leyendo la biblioteca de RetroBat…", con_progreso=True)

        self.app.operar(revisar)

    def cambiar_vista(self):
        """Al pasar a «Estilo de juego» se calcula el estilo de cada juego (solo la primera vez)."""
        if self.ver.get() != ESTILOS or self.raiz is None or self.estilos is not None:
            self.mostrar_juegos()
            return
        if self.app.ocupado:
            self.ver.set(CARPETAS)
            return
        raiz, sistemas, juegos = self.raiz, self.sistemas, self.juegos

        def mostrar(resultado):
            estilos, nota = resultado
            if self.raiz != raiz or self.sistemas != sistemas or self.juegos is not juegos:
                return
            self.estilos, self.nota_estilos = estilos, nota
            if estilos is None:
                self.ver.set(CARPETAS)
            self.mostrar_juegos()

        self.app.ejecutar(lambda informar: calcular_estilos(raiz, juegos, informar), mostrar,
                          "Revisando el estilo de cada juego…", con_progreso=True)

    def clave_elegida(self):
        return self.opciones.get(self.sistema.get())

    def por_estilo(self):
        return self.ver.get() == ESTILOS and self.estilos is not None

    def mostrar_juegos(self):
        """Árbol Sistema → Categoría (estilo de juego) → Juego, o Sistema → Carpeta → Juego, según «Ver por».
        Con un sistema elegido arriba, el árbol empieza en la categoría o carpeta."""
        consulta = self.buscar.get().strip().casefold()
        clave_sistema = self.clave_elegida()
        seleccionado = self.estado.objetivo
        self.arbol.delete(*self.arbol.get_children())
        self.filas_juego.clear()
        self.filas_sistema.clear()
        self.filas_categoria.clear()
        claves = [clave_sistema] if clave_sistema else sorted(
            self.por_sistema, key=lambda c: self.sistemas[c].nombre.casefold())
        visibles = 0
        por_estilo = self.por_estilo()
        vista_estilo = self.ver.get() == ESTILOS
        self.arbol.heading("#0", text="Sistema / categoría / juego" if vista_estilo else "Sistema / carpeta / juego")
        self.boton_categoria.configure(text="Eliminar categoría…" if vista_estilo else "Eliminar carpeta…")
        for clave in claves:
            juegos = [j for j in self.por_sistema.get(clave, ())
                      if not consulta or consulta in j.titulo.casefold() or consulta in j.ruta.name.casefold()]
            if not juegos:
                continue
            padre = ""
            if not clave_sistema:
                padre = self.arbol.insert("", "end", text=self.sistemas[clave].nombre, values=(len(juegos),),
                                          open=bool(consulta))
                self.filas_sistema[padre] = clave
            grupos = self.categorias(juegos) if not por_estilo else [
                (f"{nombre} ({explicacion})" if explicacion else nombre, nombre, grupo)
                for nombre, explicacion, grupo in agrupar_por_estilo(juegos, self.estilos)]
            unica = len(grupos) == 1
            for texto, nombre, grupo in grupos:
                nodo = self.arbol.insert(padre, "end", text=texto, values=(len(grupo),),
                                         open=bool(consulta) or (unica and bool(clave_sistema)))
                self.filas_sistema[nodo] = clave
                self.filas_categoria[nodo] = (nombre, grupo, por_estilo)
                for juego in sorted(grupo, key=lambda j: j.titulo.casefold()) if por_estilo else grupo:
                    fila = self.arbol.insert(nodo, "end", text=juego.titulo)
                    self.filas_juego[fila] = juego
                    visibles += 1
                    if seleccionado is not None and getattr(seleccionado, "ruta", None) == juego.ruta:
                        self.arbol.see(fila)
                        self.arbol.selection_set(fila)
        if not self.app.raiz.get():
            self.resumen.set("Selecciona la instalación de RetroBat en Inicio.")
        elif self.raiz is None:
            self.resumen.set("Pulsa Actualizar para leer tu biblioteca.")
        elif not self.juegos:
            self.resumen.set("Tu biblioteca está vacía. Carga juegos desde la pestaña Cargar sistemas.")
        else:
            total = len(self.juegos) if not clave_sistema else len(self.por_sistema[clave_sistema])
            filtro = f" · {visibles} coinciden con la búsqueda" if consulta else ""
            grupo = "una categoría" if vista_estilo else "una carpeta"
            ayuda = f"Elige un sistema, {grupo} o un juego para ver su estado o eliminarlo."
            nota = f" {self.nota_estilos}" if self.nota_estilos else ""
            self.resumen.set(f"{total} juegos{filtro}. {ayuda}{nota}")
        self.refrescar_botones()

    @staticmethod
    def categorias(juegos):
        """[(texto, nombre, juegos)] por subcarpeta dentro del sistema."""
        grupos = defaultdict(list)
        for juego in juegos:
            grupos[categoria_juego(juego)].append(juego)
        return [(nombre, nombre, grupos[nombre]) for nombre in sorted(grupos, key=str.casefold)]

    # ------------------------------------------------------------------ selección
    def seleccion(self):
        filas = self.arbol.selection()
        return filas[0] if filas else None

    def elegir(self, _=None):
        fila = self.seleccion()
        if fila in self.filas_juego:
            juego = self.filas_juego[fila]
            if getattr(self.estado.objetivo, "ruta", None) != juego.ruta:
                self.estado.revisar_juego(juego)
        elif fila in self.filas_sistema:
            clave = self.filas_sistema[fila]
            if self.estado.objetivo != clave:
                self.estado.revisar_sistema(clave)
        self.refrescar_botones()

    def juegos_elegidos(self):
        return [self.filas_juego[fila] for fila in self.arbol.selection() if fila in self.filas_juego]

    def refrescar_botones(self):
        fila = self.seleccion()
        juego = "normal" if fila in self.filas_juego else "disabled"
        self.boton_asignar.configure(state="normal" if self.juegos_elegidos() else "disabled")
        self.boton_nombre.configure(state=juego)
        self.boton_borrar.configure(state=juego)
        self.boton_sistema.configure(state="normal" if fila in self.filas_sistema or fila in self.filas_juego
                                     else "disabled")
        self.boton_categoria.configure(state="normal" if fila in self.filas_categoria else "disabled")

    def valido(self):
        """La instalación no cambió desde la última lectura."""
        if self.app.ocupado or self.raiz is None:
            return False
        if Path(self.app.raiz.get()).resolve() != self.raiz or self.app.sistemas != self.sistemas:
            messagebox.showinfo("Biblioteca", "La instalación cambió. Pulsa Actualizar.", parent=self)
            return False
        return True

    # ------------------------------------------------------------------ acciones (mismas reglas que la V28)
    def editar(self):
        """Corrige el nombre visible y, si se puede, el del archivo (el que busca el scraper)."""
        fila = self.seleccion()
        if fila not in self.filas_juego or not self.valido():
            return
        juego = self.filas_juego[fila]
        datos = DialogoNombre(self, juego).resultado
        if datos is None:
            return
        nombre, renombrar = datos
        raiz = self.raiz

        def terminar(ruta):
            cambio = f" Archivo: {ruta.name}." if ruta != juego.ruta else ""
            self.app.estado.set(f"Nombre corregido: {nombre}.{cambio} Ahora puedes volver a scrapearlo en RetroBat.")
            self.estado.limpiar()
            self.actualizar(juego.clave)

        self.app.ejecutar(lambda: gestor_fichas.corregir_nombre(raiz, juego, nombre, renombrar_archivo=renombrar),
                          terminar, "Corrigiendo el nombre…")

    def asignar_categoria(self):
        """El usuario elige de una lista las categorías de uno o varios juegos."""
        juegos = self.juegos_elegidos()
        if not juegos or not self.valido():
            return
        raiz = self.raiz
        try:
            from gestor_categorias import cargar_generos, estado_guardado, lista_categorias
            generos, _ = cargar_generos(raiz)
            categorias = lista_categorias(generos)
            activas = set(estado_guardado(raiz)["activas"])
        except (OSError, ValueError, ParseError) as error:
            messagebox.showerror("Asignar categoría", str(error), parent=self)
            return
        estilo = (self.estilos or {}).get(juegos[0].ruta, ("", ""))[0]
        marcadas = gestor_fichas.categorias_actuales(raiz, juegos[0], estilo, categorias)
        datos = DialogoCategorias(self, juegos, categorias, activas, marcadas).resultado
        if datos is None:
            return
        claves = datos
        apagadas = [c for c in categorias if c.clave in claves and c.clave not in activas]
        activar = []
        if apagadas and messagebox.askyesno(
                "Asignar categoría",
                "Estas categorías no están activadas en RetroBat:\n\n"
                + "\n".join(f"• {c.nombre}" for c in apagadas)
                + "\n\n¿Activarlas ahora para que el juego se vea en ellas?", parent=self):
            activar = [c.clave for c in apagadas]
        todos = list(self.juegos)

        def tarea(informar):
            gestor_fichas.asignar_categorias(raiz, juegos, claves, generos)
            return sincronizar(raiz, todos, informar, activar=activar, forzar=True)

        def terminar(texto):
            nombres = ", ".join(j.titulo for j in juegos[:3]) + ("…" if len(juegos) > 3 else "")
            elegido = "automática" if not claves else ", ".join(
                c.nombre for c in categorias if c.clave in claves)
            self.estilos = None
            self.actualizar(aviso=f"{nombres}: categoría {elegido}. {texto}".strip())

        self.app.ejecutar(tarea, terminar, "Guardando las categorías…", con_progreso=True)

    def informe_sin_informacion(self):
        if not self.valido():
            return
        clave = self.clave_elegida()
        juegos = list(self.por_sistema.get(clave, ())) if clave else list(self.juegos)
        if not juegos:
            return
        raiz = self.raiz
        alcance = self.sistemas[clave].nombre if clave else "todos los sistemas"

        def tarea(informar):
            filas = gestor_fichas.filas_informe(juegos, informar)
            return filas, (gestor_fichas.guardar_informe(raiz, filas, alcance) if filas else None)

        def terminar(resultado):
            filas, archivos = resultado
            if not filas:
                messagebox.showinfo("Informe", f"Todos los juegos de {alcance} tienen descripción e imagen.",
                                    parent=self)
                return
            tabla, documento = archivos
            sin = sum(f["Estado"] == "Sin información" for f in filas)
            razones = Counter(f["Razón probable"] for f in filas)
            lineas = [f"{len(filas)} juegos de {alcance} con ficha incompleta ({sin} sin ninguna información).", "",
                      "Razones probables:", *(f"• {razon}: {n}" for razon, n in razones.most_common()), "",
                      "El scraper de RetroBat no dice por qué no encuentra un juego: estas razones las deduce el "
                      "Gestor a partir del nombre y de lo que falta en la ficha.", "",
                      "Juegos con texto de más o nombre genérico: usa «Corregir nombre…» y vuelve a scrapear.",
                      "El documento sirve para pedir a Creative Studio el arte que falta.", "",
                      f"Hoja de cálculo: {tabla}", f"Documento: {documento}"]
            self.app.informe("Informe de juegos sin información", lineas,
                             (("Abrir hoja de cálculo", str(tabla)), ("Abrir documento", str(documento)),
                              ("Abrir carpeta", str(tabla.parent))))

        self.app.ejecutar(tarea, terminar, "Preparando el informe…", con_progreso=True)

    def quitar_juego(self):
        fila = self.seleccion()
        if fila not in self.filas_juego or not self.valido():
            return
        juego = self.filas_juego[fila]
        raiz = self.raiz
        try:
            entrada = Entrada(juego.sistema, juego.ruta, None, marca_archivo(juego.ruta))
        except OSError as error:
            messagebox.showerror("Eliminar juego", str(error), parent=self)
            return

        def confirmar(plan):
            if Path(self.app.raiz.get()).resolve() != raiz:
                messagebox.showinfo("Biblioteca", "La instalación cambió.", parent=self)
                return
            archivos = "\n".join(str(archivo) for archivo, _ in plan)
            aviso = ("\nSolo se retirará el acceso directo."
                     if juego.ruta.suffix.lower() == ".lnk" and len(plan) == 1 and plan[0][0] == juego.ruta else "")
            if not messagebox.askyesno(
                "Eliminar juego", f"¿Eliminar {juego.titulo} de RetroBat?\n\n{archivos}{aviso}\n\n"
                "Los archivos se moverán a un respaldo recuperable.", parent=self,
            ):
                return

            def terminar(respaldo):
                self.app.estado.set(f"Juego eliminado de la biblioteca. Respaldo: {respaldo}")
                self.estado.limpiar()
                self.actualizar(juego.clave)

            self.app.ejecutar(lambda: eliminar_juego(raiz, entrada, plan), terminar, "Retirando el juego…")

        self.app.ejecutar(lambda: plan_eliminar(raiz, entrada), confirmar, "Revisando los archivos del juego…")

    def quitar_sistema(self):
        fila = self.seleccion()
        clave = self.filas_sistema.get(fila) or getattr(self.filas_juego.get(fila), "clave", None)
        if clave is None or not self.valido():
            return
        raiz = self.raiz
        sistema = self.sistemas[clave]
        carpeta = sistema.carpeta
        if not messagebox.askyesno(
            "Eliminar sistema", f"¿Retirar todos los juegos de {sistema.nombre}?\n\n{carpeta}"
            "\n\nLa carpeta se moverá a un respaldo. Se conservarán los emuladores, "
            "las partidas guardadas y las instalaciones de Windows fuera de esta carpeta.", parent=self,
        ):
            return

        def retirar():
            base = (raiz / "roms").resolve()
            if carpeta.resolve() != carpeta or carpeta == base or not carpeta.is_relative_to(base):
                raise ValueError("La carpeta ya no está dentro de la biblioteca de RetroBat.")
            return guardar_respaldo(raiz, [carpeta], mover=True)

        def terminado(respaldo):
            self.app.cargar_categorias()
            self.app.estado.set(f"Sistema retirado. Respaldo: {respaldo}")
            self.estado.limpiar()
            self.sistema.set(TODOS)
            self.actualizar()

        self.app.ejecutar(retirar, terminado, "Retirando el sistema…")

    def quitar_categoria(self):
        fila = self.seleccion()
        if fila not in self.filas_categoria or not self.valido():
            return
        nombre, juegos, es_estilo = self.filas_categoria[fila]
        juegos = list(juegos)
        raiz = self.raiz
        sistema = self.sistemas[self.filas_sistema[fila]]
        tipo = "categoría" if es_estilo else "carpeta"
        titulo = f"Eliminar {tipo}"
        filtro = "\nSolo se cuentan los juegos que se ven ahora (búsqueda)." if self.buscar.get().strip() else ""
        aviso = ("\n\nAtención: este grupo tiene BIOS y archivos de sistema, no juegos. Otros juegos pueden "
                 "necesitarlos para funcionar." if es_estilo and nombre == NO_ES_JUEGO else "")
        if not messagebox.askyesno(
            titulo,
            f"¿Eliminar los {len(juegos)} juegos de la {tipo} «{nombre}» de {sistema.nombre}?{filtro}{aviso}\n\n"
            "Los archivos se moverán a un respaldo recuperable (botón Respaldos…).", parent=self,
        ):
            return
        if es_estilo and nombre == SIN_ESTILO and not messagebox.askyesno(
            titulo,
            "«Sin estilo» no es un estilo: son juegos de los que no se sabe el tipo (por ejemplo, sin ficha o "
            "sin la lista de estilos de internet). Puede incluir juegos que sí quieres.\n\n¿Seguro que quieres seguir?",
            icon="warning", default="no", parent=self,
        ):
            return
        if es_estilo and nombre == NO_ES_JUEGO and not messagebox.askyesno(
            titulo,
            "Si quitas estas BIOS, algunos juegos pueden dejar de funcionar.\n\n¿Seguro que quieres seguir?",
            icon="warning", default="no", parent=self,
        ):
            return
        carpeta = None if es_estilo or nombre == SIN_CARPETA else sistema.carpeta / nombre

        instalados = [juego.ruta for juego in self.juegos]

        def retirar(informar):
            entradas, errores = [], []
            for juego in juegos:
                try:
                    entradas.append(Entrada(juego.sistema, juego.ruta, None, marca_archivo(juego.ruta)))
                except OSError as error:
                    errores.append(f"{juego.sistema.nombre} · {juego.ruta.name}: {error}")
            eliminados, respaldos, fallos = eliminar_juegos(raiz, entradas, informar, instalados)
            if carpeta is not None:
                quitar_carpeta_vacia(carpeta)
            return eliminados, respaldos, errores + fallos

        def terminar(resultado):
            eliminados, respaldos, errores = resultado
            if eliminados:
                donde = f" Respaldo: {respaldos[0]}" if len(respaldos) == 1 else (
                    f" Se guardaron {len(respaldos)} respaldos (uno por sistema)." if respaldos else "")
                aviso = f"{eliminados} juegos de «{nombre}» retirados de la biblioteca.{donde}"
            else:
                aviso = f"No se retiró ningún juego de «{nombre}»."
            self.app.estado.set(aviso)
            if errores:
                self.app.informe(titulo, [
                    f"Se retiraron {eliminados} de {len(juegos)} juegos. Estos quedaron en su lugar:", "",
                    *errores, "", "Puedes retirarlos uno a uno o a mano desde su carpeta."])
            self.estado.limpiar()
            self.actualizar(aviso=aviso)

        self.app.ejecutar(retirar, terminar, "Retirando los juegos…", con_progreso=True)


def calcular_estilos(raiz, juegos, informar, previos=None):
    """(estilos, nota). Si no se pueden calcular, la Biblioteca sigue funcionando por carpetas."""
    try:
        faltan = set()
        estilos = estilos_juegos(raiz, juegos, informar, previos, faltan=faltan)
        nota = ""
        if faltan:
            nota = ("No se pudieron bajar algunas listas de estilos (sin internet): "
                    f"{', '.join(sorted(faltan))}. Esos juegos salen como «Sin estilo» hasta la próxima revisión "
                    "con internet.")
        return estilos, nota
    except Exception as error:  # el estilo es opcional: la Biblioteca sigue por carpetas
        return None, f"No se pudo ver por estilo de juego: {error or type(error).__name__}"


def quitar_carpeta_vacia(carpeta):
    """Quita una carpeta de juegos si quedó vacía (subcarpetas vacías incluidas). Nunca borra archivos."""
    try:
        for sub in sorted((c for c in carpeta.rglob("*") if c.is_dir()), key=lambda c: len(c.parts), reverse=True):
            sub.rmdir()
        carpeta.rmdir()
    except OSError:
        pass  # quedan archivos (p. ej. un juego que no se pudo retirar): la carpeta se queda


def sincronizar(raiz, juegos, informar, *, activar=(), forzar=False):
    """Pone al día las categorías activas de RetroBat. Nunca impide leer la Biblioteca."""
    from gestor_categorias import sincronizar_categorias
    try:
        return sincronizar_categorias(raiz, informar, rutas=[j.ruta for j in juegos], activar=activar,
                                      forzar=forzar)
    except Exception as error:  # las categorías son un extra: la Biblioteca sigue funcionando
        return f"No se pudieron actualizar las categorías: {error or type(error).__name__}"


class DialogoNombre(simpledialog.Dialog):
    """Nombre correcto del juego, con la sugerencia del Gestor y la opción de renombrar el archivo."""

    def __init__(self, padre, juego):
        self.juego = juego
        self.resultado = None
        super().__init__(padre, "Corregir nombre")

    def body(self, marco):
        juego = self.juego
        sugerido = "" if gestor_fichas.es_generico(juego.ruta.stem) else gestor_fichas.nombre_sugerido(juego.titulo)
        ttk.Label(marco, text=f"Archivo actual: {juego.ruta.name}").grid(row=0, column=0, sticky="w")
        ttk.Label(marco, text="Nombre correcto del juego (el oficial, sin versiones ni etiquetas):").grid(
            row=1, column=0, sticky="w", pady=(8, 2))
        self.nombre = tk.StringVar(value=sugerido or juego.titulo)
        entrada = ttk.Entry(marco, textvariable=self.nombre, width=60)
        entrada.grid(row=2, column=0, sticky="we")
        puede = gestor_fichas.puede_renombrar_archivo(juego)
        self.renombrar = tk.BooleanVar(value=puede)
        casilla = ttk.Checkbutton(marco, variable=self.renombrar,
                                  text="Cambiar también el nombre del archivo (el scraper busca por ese nombre)")
        casilla.grid(row=3, column=0, sticky="w", pady=(8, 0))
        if not puede:
            casilla.state(["disabled"])
            ayuda = "En arcade el archivo es el código de la ROM: solo se cambia el nombre que se ve."
        elif gestor_fichas.es_generico(juego.ruta.stem):
            ayuda = "El archivo tiene un nombre genérico: escribe el nombre real del juego."
        else:
            ayuda = "Se actualizan la ficha y las categorías. Cierra RetroBat antes de guardar."
        ttk.Label(marco, text=ayuda, foreground="#555").grid(row=4, column=0, sticky="w", pady=(4, 0))
        return entrada

    def validate(self):
        if not self.nombre.get().strip():
            messagebox.showinfo("Corregir nombre", "Escribe el nombre del juego.", parent=self)
            return False
        return True

    def apply(self):
        self.resultado = (self.nombre.get().strip(), bool(self.renombrar.get()))


class DialogoCategorias(simpledialog.Dialog):
    """Lista de categorías para marcar las que corresponden al juego."""

    def __init__(self, padre, juegos, categorias, activas, marcadas):
        self.juegos, self.categorias, self.activas, self.marcadas = juegos, categorias, activas, set(marcadas)
        self.resultado = None
        super().__init__(padre, "Asignar categoría")

    def body(self, marco):
        nombres = ", ".join(j.titulo for j in self.juegos[:3]) + (
            f" y {len(self.juegos) - 3} más" if len(self.juegos) > 3 else "")
        ttk.Label(marco, text=f"Juego: {nombres}", wraplength=460).pack(anchor="w")
        ttk.Label(marco, text="Marca las categorías donde debe aparecer (puedes marcar varias).\n"
                              "La primera de estilo (Fighting, Beat'em Up…) será su categoría principal.",
                  foreground="#555").pack(anchor="w", pady=(4, 6))
        caja = ttk.Frame(marco)
        caja.pack(fill="both", expand=True)
        self.lista = tk.Listbox(caja, selectmode="multiple", height=18, width=58, exportselection=False)
        barra = ttk.Scrollbar(caja, command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.lista.pack(side="left", fill="both", expand=True)
        # Primero las activas, después el resto.
        self.orden = sorted(self.categorias, key=lambda c: (c.clave not in self.activas, c.nombre.casefold()))
        for indice, categoria in enumerate(self.orden):
            ayuda = f" — {categoria.ayuda}" if categoria.ayuda and categoria.ayuda != categoria.nombre else ""
            activa = "  ✓ activa" if categoria.clave in self.activas else ""
            self.lista.insert("end", f"{categoria.nombre}{ayuda}{activa}")
            if categoria.clave in self.marcadas:
                self.lista.selection_set(indice)
        return self.lista

    def buttonbox(self):
        caja = ttk.Frame(self)
        ttk.Button(caja, text="Guardar", command=self.ok, default="active").pack(side="left", padx=5, pady=5)
        ttk.Button(caja, text="Volver a automático", command=self.automatico).pack(side="left", padx=5, pady=5)
        ttk.Button(caja, text="Cancelar", command=self.cancel).pack(side="left", padx=5, pady=5)
        self.bind("<Escape>", self.cancel)
        caja.pack()

    def automatico(self):
        self.lista.selection_clear(0, "end")
        self.resultado = []
        self.withdraw()
        self.update_idletasks()
        self.cancel()

    def validate(self):
        if not self.lista.curselection():
            messagebox.showinfo("Asignar categoría", "Marca al menos una categoría, o usa «Volver a automático».",
                                parent=self)
            return False
        return True

    def apply(self):
        elegidas = [self.orden[i] for i in self.lista.curselection()]
        # El estilo principal va primero: así se escribe como género en la ficha.
        elegidas.sort(key=lambda c: not c.clave.startswith("g"))
        self.resultado = [c.clave for c in elegidas]
