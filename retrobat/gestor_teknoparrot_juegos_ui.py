"""Ventana «Juegos de TeknoParrot»: lista de juegos instalados, sus ajustes y la prueba de arranque."""
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from xml.etree.ElementTree import ParseError

import gestor_teknoparrot as tp
import gestor_teknoparrot_biblioteca as bib

ESTADOS = {"arranca": "Jugable", "falla": "No arranca", "sin_probar": "Sin confirmar"}
AYUDA = ("Estos son los juegos de TeknoParrot que RetroBat muestra en su menú. Selecciona uno para ver con qué "
         "ejecutable se abre y sus ajustes. «Probar» abre cada juego igual que el menú del arcade, espera su "
         "ventana y lo cierra solo.")


class VentanaJuegosTP(tk.Toplevel):
    def __init__(self, app, raiz):
        super().__init__(app)
        self.app = app
        self.raiz = Path(raiz).resolve()
        self.juegos = []
        self.resultados = {}
        self.general, self.por_juego = "", {}
        self.title("Juegos de TeknoParrot")
        self.geometry("1150x700")
        self.minsize(900, 560)
        self.transient(app)

        cuerpo = ttk.Frame(self, padding=12)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=AYUDA, wraplength=1100, foreground="#52606d").pack(anchor="w")
        self.resumen = tk.StringVar(value="Leyendo juegos…")
        ttk.Label(cuerpo, textvariable=self.resumen, wraplength=1100).pack(anchor="w", pady=(4, 6))

        lista = ttk.Frame(cuerpo)
        lista.pack(fill="both", expand=True)
        columnas = (("juego", "Juego", 250), ("perfil", "Juego de TeknoParrot", 210), ("exe", "Ejecutable en uso", 230),
                    ("pantalla", "Pantalla", 150), ("prueba", "Prueba", 260))
        self.tabla = ttk.Treeview(lista, show="headings", columns=[c[0] for c in columnas])
        for id_, titulo, ancho in columnas:
            self.tabla.heading(id_, text=titulo)
            self.tabla.column(id_, width=ancho, minwidth=80)
        self.tabla.tag_configure("arranca", foreground="#14704b")
        self.tabla.tag_configure("falla", foreground="#b42318")
        self.tabla.tag_configure("problema", foreground="#9a5b00")
        barra = ttk.Scrollbar(lista, command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabla.pack(fill="both", expand=True)
        self.tabla.bind("<<TreeviewSelect>>", self.mostrar_detalle)
        self.tabla.bind("<Double-1>", lambda _: self.cambiar_ajuste())

        detalle = ttk.LabelFrame(cuerpo, text="Juego seleccionado", padding=8)
        detalle.pack(fill="both", pady=(8, 0))
        self.texto = tk.Text(detalle, height=9, wrap="word", relief="flat", background=self.cget("background"))
        self.texto.pack(fill="both", expand=True)
        self.texto.configure(state="disabled")

        botones = ttk.Frame(cuerpo)
        botones.pack(fill="x", pady=(8, 0))
        self.acciones = []
        for texto, comando in (("Probar seleccionados", lambda: self.probar(False)),
                               ("Probar todos", lambda: self.probar(True)),
                               ("Pantalla completa", lambda: self.pantalla(True)),
                               ("En ventana", lambda: self.pantalla(False)),
                               ("Cambiar ejecutable…", self.cambiar_ejecutable),
                               ("Cambiar un ajuste…", self.cambiar_ajuste),
                               ("Abrir carpeta", self.abrir_carpeta)):
            boton = ttk.Button(botones, text=texto, command=comando)
            boton.pack(side="left", padx=(0, 6))
            self.acciones.append(boton)
        derecha = ttk.Frame(cuerpo)
        derecha.pack(fill="x", pady=(6, 0))
        for texto, comando in (("Actualizar", self.cargar), ("Corregir rutas", self.corregir_rutas),
                               ("Mandos por juego…", self.mandos),
                               ("Abrir TeknoParrot", self.abrir_teknoparrot),
                               ("Ocultar en el menú los que no arrancan", self.ocultar)):
            ttk.Button(derecha, text=texto, command=comando).pack(side="left", padx=(0, 6))
        self.fase = tk.StringVar()
        self.borrar = ttk.Button(derecha, text="Eliminar del sistema…", command=self.eliminar)
        self.borrar.pack(side="right", padx=(10, 0))
        self.borrar.state(["disabled"])
        ttk.Label(derecha, textvariable=self.fase, foreground="#52606d").pack(side="right")
        self.cargar()

    # --- datos ---------------------------------------------------------------------------------
    def cargar(self):
        def leer():
            juegos = bib.juegos_instalados(self.raiz)
            return juegos, bib.ajuste_pantalla(self.raiz), bib.resultados_guardados(self.raiz, juegos)

        def mostrar(datos):
            if not self.winfo_exists():
                return
            self.juegos, (self.general, self.por_juego), self.resultados = datos
            self.refrescar()

        self.app.ejecutar(leer, mostrar, "Leyendo juegos de TeknoParrot…", padre_dialogos=self,
                          mostrar_fase=self.fase.set)

    def refrescar(self):
        elegidos = set(self.tabla.selection())
        self.tabla.delete(*self.tabla.get_children())
        for i, juego in enumerate(self.juegos):
            res = self.resultados.get(juego.clave, {})
            estado = res.get("estado", "")
            prueba = (f"{ESTADOS.get(estado, estado)} · {res.get('motivo', '')}" if estado else "Sin probar")
            exe = juego.ejecutable.name if juego.ejecutable else (juego.error or juego.como)
            perfil = juego.titulo or juego.perfil or "Sin reconocer"
            if juego.perfil and not juego.seguro:
                perfil += " (probable)"
            if juego.ruta_rota and juego.ejecutable:
                exe += " · ruta por corregir"
            etiqueta = estado if estado in ("arranca", "falla") else (
                "problema" if juego.error or not juego.ejecutable or juego.ruta_rota else "")
            self.tabla.insert("", "end", iid=str(i), tags=(etiqueta,),
                              values=(juego.nombre, perfil, exe,
                                      bib.texto_pantalla(juego, self.general, self.por_juego), prueba))
        for iid in elegidos & set(self.tabla.get_children()):
            self.tabla.selection_add(iid)
        jugables = sum(1 for r in self.resultados.values() if r.get("estado") == "arranca")
        fallan = sum(1 for r in self.resultados.values() if r.get("estado") == "falla")
        general = {"1": "pantalla completa", "2": "pantalla completa", "0": "en ventana"}.get(
            self.general, "lo que diga cada juego")
        self.resumen.set(f"{len(self.juegos)} juegos · {jugables} jugables · {fallan} no arrancan · "
                         f"{len(self.juegos) - jugables - fallan} sin probar. Pantalla general de RetroBat: {general}.")
        self.mostrar_detalle()

    def seleccion(self):
        return [self.juegos[int(i)] for i in self.tabla.selection()]

    def mostrar_detalle(self, _=None):
        juegos = self.seleccion()
        self.borrar.state(["!disabled" if len(juegos) == 1 and not self.app.ocupado else "disabled"])
        lineas = []
        if len(juegos) == 1:
            juego = juegos[0]
            res = self.resultados.get(juego.clave, {})
            lineas = [f"Carpeta: {juego.entrada}",
                      f"Juego de TeknoParrot: {juego.titulo or '—'} [{juego.perfil or 'sin perfil'}]"
                      + ("" if juego.seguro else " · deducido por el nombre, revísalo"),
                      f"Ejecutable en uso: {juego.ejecutable or 'ninguno'} · {juego.como}"]
            if juego.guardado and (not juego.ejecutable or Path(juego.guardado) != juego.ejecutable):
                lineas.append(f"Ruta guardada en el perfil: {juego.guardado} · no existe en este disco (viene de otro "
                              "disco o PC) y RetroBat puede no encontrar el juego. Pulsa «Corregir rutas».")
            if juego.error:
                lineas.append(f"Problema: {juego.error}")
            lineas.append(f"Pantalla: {bib.texto_pantalla(juego, self.general, self.por_juego)}")
            if res:
                lineas.append(f"Última prueba: {ESTADOS.get(res.get('estado'), res.get('estado'))} · {res.get('motivo', '')}"
                              + (f" ({res['evidencia']})" if res.get("evidencia") else ""))
            categorias = {}
            for c in juego.campos:
                categorias.setdefault(c.categoria or "General", []).append(f"{c.nombre} = {c.valor or '—'}")
            for categoria, valores in categorias.items():
                lineas.append(f"Ajustes {categoria}: " + " · ".join(valores))
            if not juego.perfil_usuario and juego.perfil:
                lineas.append("Todavía no tiene perfil propio: RetroBat lo crea la primera vez que abre el juego.")
        elif juegos:
            lineas = [f"{len(juegos)} juegos seleccionados."]
        else:
            lineas = ["Selecciona un juego. Doble clic para cambiar uno de sus ajustes."]
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", "\n".join(lineas))
        self.texto.configure(state="disabled")
        estado = ["!disabled"] if juegos else ["disabled"]
        for boton in self.acciones[:1] + self.acciones[2:]:
            boton.state(estado)

    # --- acciones --------------------------------------------------------------------------------
    def probar(self, todos):
        if self.app.ocupado:
            return
        juegos = list(self.juegos) if todos else self.seleccion()
        juegos = [j for j in juegos if j.perfil]
        if not juegos:
            messagebox.showinfo("Probar juegos", "No hay juegos con perfil de TeknoParrot para probar.", parent=self)
            return
        from gestor_categorias import retrobat_abierto
        if retrobat_abierto():
            messagebox.showinfo("Probar juegos", "Cierra RetroBat antes de probar los juegos.", parent=self)
            return
        minutos = max(1, round(len(juegos) * bib.LIMITE_PRUEBA / 120))
        if not messagebox.askyesno(
                "Probar juegos",
                f"Se abrirán {len(juegos)} juegos, uno por uno, igual que desde el menú del arcade. Cada uno se "
                f"cierra solo cuando se confirma que abrió (puede tardar hasta {minutos} min en total).\n\n"
                "No uses el teclado ni el mouse mientras tanto. ¿Empezar?", parent=self):
            return

        def tarea(informar):
            hechos = []
            for indice, juego in enumerate(juegos):
                informar(indice, len(juegos), f"Probando {juego.nombre} ({indice + 1} de {len(juegos)})…")
                try:
                    res = bib.probar(self.raiz, juego)
                except (OSError, ValueError) as error:
                    res = dict(estado="sin_probar", motivo=str(error), evidencia="")
                hechos.append((juego, res))
            bib.guardar_resultados(self.raiz, [(j, r) for j, r in hechos if r.get("estado") != "sin_probar"])
            return hechos

        def terminar(hechos):
            if not self.winfo_exists():
                return
            for juego, res in hechos:
                self.resultados[juego.clave] = res
            self.refrescar()
            self.lift()

        self.borrar.state(["disabled"])
        self.app.ejecutar(tarea, terminar, "Probando juegos de TeknoParrot…", con_progreso=True,
                          al_fallar=self.actualizar_borrado,
                          padre_dialogos=self, mostrar_fase=self.fase.set)

    def actualizar_borrado(self):
        if self.winfo_exists():
            self.mostrar_detalle()

    def eliminar(self):
        juegos = self.seleccion()
        if self.app.ocupado or len(juegos) != 1:
            return
        juego = juegos[0]

        def preparar():
            for otro in bib.juegos_instalados(self.raiz):
                if otro.entrada == juego.entrada:
                    continue
                if otro.ejecutable and otro.ejecutable.resolve().is_relative_to(juego.entrada):
                    raise ValueError(f"«{otro.nombre}» también utiliza los archivos de esta carpeta.")
            return bib.preparar_eliminacion(self.raiz, juego.entrada)

        def confirmar(datos):
            if not self.winfo_exists():
                return
            self.actualizar_borrado()
            marca, tamano = datos
            if not messagebox.askokcancel(
                    f"¿Eliminar «{juego.nombre}» del sistema?",
                    "El borrado es definitivo y se retirará la entrada del menú.\n\n"
                    f"{juego.entrada}\nTamaño estimado: {tamano / 1_000_000:.1f} MB",
                    default=messagebox.CANCEL, icon=messagebox.WARNING, parent=self):
                self.fase.set("Eliminación cancelada. El juego sigue intacto.")
                self.borrar.focus_set()
                return

            def tarea():
                if preparar()[0] != marca:
                    raise ValueError("Los archivos cambiaron. Vuelve a seleccionar el juego.")
                bib.eliminar_instalado(self.raiz, juego.entrada, marca)

            def terminar(_):
                if self.winfo_exists():
                    self.tabla.selection_remove(*self.tabla.selection())
                    messagebox.showinfo("Juego eliminado",
                                        f"Se eliminó «{juego.nombre}» del sistema y se retiró del menú.", parent=self)
                    self.cargar()
                    self.tabla.focus_set()

            self.borrar.state(["disabled"])
            self.app.ejecutar(tarea, terminar, f"Eliminando «{juego.nombre}»…",
                              al_fallar=self.actualizar_borrado, padre_dialogos=self, mostrar_fase=self.fase.set)

        self.borrar.state(["disabled"])
        self.app.ejecutar(preparar, confirmar, "Verificando los archivos del juego…",
                          al_fallar=self.actualizar_borrado, padre_dialogos=self, mostrar_fase=self.fase.set)

    def pantalla(self, completa):
        juegos = self.seleccion()

        def tarea():
            for juego in juegos:
                bib.pantalla_juego(self.raiz, juego, completa)
            return bib.ajuste_pantalla(self.raiz)

        def terminar(ajuste):
            self.general, self.por_juego = ajuste
            self.refrescar()

        self.app.ejecutar(tarea, terminar, "Guardando la pantalla de los juegos…", padre_dialogos=self,
                          mostrar_fase=self.fase.set)

    def cambiar_ejecutable(self):
        juegos = self.seleccion()
        if len(juegos) != 1:
            messagebox.showinfo("Cambiar ejecutable", "Selecciona un solo juego.", parent=self)
            return
        juego = juegos[0]
        if not juego.entrada.is_dir():
            messagebox.showinfo("Cambiar ejecutable", "Este juego está comprimido: RetroBat elige el ejecutable "
                                "al descomprimirlo.", parent=self)
            return
        esperado = ", ".join(sorted(juego.esperados)) or "el .exe principal del juego"
        ruta = filedialog.askopenfilename(parent=self, initialdir=str(juego.entrada),
                                          title=f"Ejecutable de {juego.nombre} (TeknoParrot espera: {esperado})",
                                          filetypes=(("Programas", "*.exe *.elf *.bin"), ("Todos", "*.*")))
        if not ruta:
            return
        self.app.ejecutar(lambda: bib.elegir_ejecutable(self.raiz, juego, ruta), lambda _: self.cargar(),
                          "Guardando el ejecutable…", padre_dialogos=self, mostrar_fase=self.fase.set)

    def corregir_rutas(self):
        juegos = [j for j in (self.seleccion() or self.juegos) if j.ruta_rota and j.ejecutable]
        if not juegos:
            messagebox.showinfo("Corregir rutas", "No hay rutas por corregir: todos los juegos apuntan a un "
                                "ejecutable que existe.", parent=self)
            return

        def tarea():
            for juego in juegos:
                bib.corregir_ruta(self.raiz, juego)
            return len(juegos)

        def terminar(total):
            self.fase.set(f"Rutas corregidas: {total}.")
            self.cargar()

        self.app.ejecutar(tarea, terminar, "Corrigiendo rutas de los juegos…", padre_dialogos=self,
                          mostrar_fase=self.fase.set)

    def cambiar_ajuste(self):
        juegos = self.seleccion()
        if len(juegos) != 1 or not juegos[0].campos:
            return
        DialogoAjuste(self, juegos[0])

    def guardar_ajuste(self, juego, nombre, valor):
        self.app.ejecutar(lambda: bib.cambiar_campo(self.raiz, juego, nombre, valor), lambda _: self.cargar(),
                          "Guardando el ajuste…", padre_dialogos=self, mostrar_fase=self.fase.set)

    def abrir_carpeta(self):
        for juego in self.seleccion()[:1]:
            carpeta = juego.entrada if juego.entrada.is_dir() else juego.entrada.parent
            os.startfile(carpeta)

    def abrir_teknoparrot(self):
        exe = tp.carpeta_emulador(self.raiz) / "TeknoParrotUi.exe"
        if not exe.is_file():
            messagebox.showinfo("TeknoParrot", "TeknoParrot no está instalado.", parent=self)
            return
        from gestor_firmware import abrir_emulador
        abrir_emulador([str(exe)], cwd=exe.parent)

    def mandos(self):
        self.app.panel_teknoparrot.mandos_automaticos()

    def ocultar(self):
        from gestor_ocultar_no_arrancan import ocultar_no_arrancan

        def terminar(resultado):
            cuentas, mostrados = resultado
            total = sum(cuentas.values())
            messagebox.showinfo("Menú de RetroBat",
                                f"Quedaron ocultos {total} juegos que no arrancan (en todos los sistemas); "
                                f"{mostrados} volvieron a mostrarse.", parent=self)

        self.app.ejecutar(lambda: ocultar_no_arrancan(self.raiz), terminar, "Ocultando juegos que no arrancan…",
                          padre_dialogos=self, mostrar_fase=self.fase.set)


class DialogoAjuste(tk.Toplevel):
    def __init__(self, ventana, juego):
        super().__init__(ventana)
        self.ventana, self.juego = ventana, juego
        self.title(f"Ajuste de {juego.nombre}")
        self.transient(ventana)
        self.resizable(False, False)
        marco = ttk.Frame(self, padding=12)
        marco.pack(fill="both")
        ttk.Label(marco, text="Ajuste").grid(row=0, column=0, sticky="w")
        self.campos = {f"{c.categoria} · {c.nombre}" if c.categoria else c.nombre: c for c in juego.campos}
        self.nombre = ttk.Combobox(marco, state="readonly", values=list(self.campos), width=45)
        self.nombre.grid(row=0, column=1, padx=8, pady=4)
        ttk.Label(marco, text="Valor").grid(row=1, column=0, sticky="w")
        self.valor = ttk.Combobox(marco, width=45)
        self.valor.grid(row=1, column=1, padx=8, pady=4)
        self.ayuda = ttk.Label(marco, foreground="#52606d", wraplength=420)
        self.ayuda.grid(row=2, column=0, columnspan=2, sticky="w")
        botones = ttk.Frame(marco)
        botones.grid(row=3, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(botones, text="Guardar", command=self.guardar).pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="left")
        self.nombre.bind("<<ComboboxSelected>>", self.elegir)
        if self.campos:
            preferido = next((k for k, c in self.campos.items() if c.nombre == bib.CAMPO_PANTALLA), next(iter(self.campos)))
            self.nombre.set(preferido)
            self.elegir()

    def elegir(self, _=None):
        campo = self.campos[self.nombre.get()]
        if campo.tipo.casefold() == "bool":
            self.valor.configure(values=("1", "0"), state="readonly")
            self.ayuda.configure(text="1 = activado, 0 = desactivado.")
        elif campo.opciones:
            self.valor.configure(values=campo.opciones, state="readonly")
            self.ayuda.configure(text="Elige una de las opciones de TeknoParrot.")
        else:
            self.valor.configure(values=(), state="normal")
            self.ayuda.configure(text=f"Tipo: {campo.tipo or 'texto'}.")
        self.valor.set(campo.valor)

    def guardar(self):
        campo = self.campos.get(self.nombre.get())
        if campo is None:
            return
        if campo.valor != self.valor.get():
            self.ventana.guardar_ajuste(self.juego, campo.nombre, self.valor.get())
        self.destroy()


def abrir(app):
    try:
        raiz = app.raiz_retrobat().resolve()
        tp.sistema_teknoparrot(raiz)
    except (OSError, ValueError, ParseError) as error:
        messagebox.showinfo("Juegos de TeknoParrot", str(error), parent=app)
        return
    if not (tp.carpeta_emulador(raiz) / "TeknoParrotUi.exe").is_file():
        messagebox.showinfo("Juegos de TeknoParrot", "Primero instala TeknoParrot con «Instalar y configurar "
                            "TeknoParrot».", parent=app)
        return
    VentanaJuegosTP(app, raiz)
