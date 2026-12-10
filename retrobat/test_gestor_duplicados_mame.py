from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gestor_core import Sistema
from gestor_duplicados import (Entrada, Grupo, diagnostico_entrada, marca_archivo, plan_duplicados,
                               registrar_diagnostico, retirar_entradas)


class PruebasRepetidosMame(unittest.TestCase):
    def setUp(self):
        self.temporal = TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.raiz = Path(self.temporal.name).resolve()
        self.cache = {}

    def entrada(self, sistema, nombre):
        carpeta = self.raiz / "roms" / sistema
        ruta = carpeta / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(b"contenido")
        return Entrada(Sistema(sistema, sistema, carpeta, frozenset({".zip"})), ruta, ruta, marca_archivo(ruta))

    def diagnosticar(self, entrada, estado, proteger=True):
        resultado = {"ruta": str(entrada.ruta), "estado": estado, "motivo": estado, "proteger": proteger}
        self.assertTrue(registrar_diagnostico(self.cache, entrada.ruta, entrada.marca, resultado))
        return resultado

    def test_aplicar_preferencia_oculta_la_otra_copia_y_se_puede_revertir(self):
        from unittest.mock import patch
        import xml.etree.ElementTree as ET
        from gestor_biblioteca import aplicar_visibilidad_duplicados

        mame = self.entrada("mame", "vertical/1941.zip")
        cps = self.entrada("cps1", "1941.zip")
        grupo = Grupo("1941", "Nombre", (mame, cps))
        ficha_mame = mame.sistema.carpeta / "gamelist.xml"
        ficha_mame.write_text("<gameList><game><path>./vertical/1941.zip</path>"
                              "<name>1941</name><desc>Ficha existente</desc></game></gameList>", encoding="utf-8")
        ficha_cps = cps.sistema.carpeta / "gamelist.xml"
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            aplicar_visibilidad_duplicados(self.raiz, grupo, {mame.ruta})
            self.assertEqual(ET.parse(ficha_cps).findtext("game/hidden"), "true")
            aplicar_visibilidad_duplicados(self.raiz, grupo, {cps.ruta})
            self.assertEqual(ET.parse(ficha_mame).findtext("game/hidden"), "true")
            self.assertEqual(ET.parse(ficha_cps).findtext("game/hidden"), "false")
            aplicar_visibilidad_duplicados(self.raiz, grupo, {mame.ruta, cps.ruta})
            self.assertEqual(ET.parse(ficha_mame).findtext("game/hidden"), "false")
        self.assertEqual(ET.parse(ficha_mame).findtext("game/desc"), "Ficha existente")
        self.assertTrue(mame.ruta.exists() and cps.ruta.exists())

    def test_recomienda_solo_copia_identica_y_protege_padre_del_clon_instalado(self):
        from gestor_duplicados import recomendar_duplicados_arcade
        from unittest.mock import patch

        elegida = self.entrada("mame", "principal/1941.zip")
        repetida = self.entrada("mame", "otra/1941.zip")
        compartida = self.entrada("mame", "clones/1941.zip")
        self.entrada("mame", "clones/1941j.zip")
        cps = self.entrada("cps1", "1941.zip")
        grupo = Grupo("1941", "Nombre", (elegida, repetida, compartida, cps))
        catalogo = {"1941": {}, "1941j": {"p": "1941"}}
        with patch("gestor_piezas.catalogo_para", return_value=catalogo):
            sin_prueba = recomendar_duplicados_arcade(self.raiz, grupo, {elegida.ruta}, lambda *_: None,
                                                      diagnosticos=self.cache)
            self.diagnosticar(elegida, "arranca")
            resultado = recomendar_duplicados_arcade(self.raiz, grupo, {elegida.ruta}, lambda *_: None,
                                                      diagnosticos=self.cache)
        self.assertEqual(sin_prueba[repetida.ruta][0], "Revisar")
        self.assertEqual(resultado[repetida.ruta][0], "Candidata a retirar")
        self.assertEqual(resultado[compartida.ruta][0], "No retirar")
        self.assertIn("1941j", resultado[compartida.ruta][1])
        self.assertEqual(resultado[cps.ruta][0], "Revisar")

    def test_copia_probada_se_distingue_de_fallida_sin_retirar_dependencias(self):
        buena = self.entrada("mame", "naves/juego.zip")
        mala = self.entrada("mame", "otra/juego.zip")
        self.diagnosticar(buena, "arranca")
        self.diagnosticar(mala, "falla")
        self.assertEqual(diagnostico_entrada(self.cache, buena)["estado"], "arranca")
        self.assertEqual(diagnostico_entrada(self.cache, mala)["estado"], "falla")
        grupo = Grupo("juego", "Nombre", (buena, mala))
        for marcadas in ({buena.ruta}, {mala.ruta}, set()):
            self.assertEqual(plan_duplicados([grupo], marcadas)[1], [])
        with self.assertRaises(ValueError):
            retirar_entradas(self.raiz, [mala], [buena])
        self.assertTrue(buena.ruta.exists())

    def test_no_reutiliza_el_resultado_de_otra_copia_o_de_un_archivo_que_cambio(self):
        a = self.entrada("mame", "a/juego.zip")
        b = self.entrada("mame", "b/juego.zip")
        resultado = self.diagnosticar(a, "arranca")
        self.assertIsNone(diagnostico_entrada(self.cache, b))
        self.assertFalse(registrar_diagnostico(self.cache, b.ruta, b.marca, resultado))
        a.ruta.write_bytes(b"contenido cambiado")
        self.assertFalse(registrar_diagnostico(self.cache, a.ruta, a.marca, resultado))
        self.assertIsNone(diagnostico_entrada(self.cache, a))

    def test_grupo_mixto_nunca_propone_retirar_otro_sistema_por_marcar_mame(self):
        arcade = self.entrada("mame", "juego.zip")
        consola = self.entrada("snes", "juego.zip")
        grupo = Grupo("juego", "Nombre", (arcade, consola))
        self.assertEqual(plan_duplicados([grupo], {arcade.ruta})[1], [])
        self.assertEqual(plan_duplicados([grupo], {consola.ruta})[1], [])

    def test_grupos_ajenos_a_mame_mantienen_la_seleccion_manual(self):
        a = self.entrada("snes", "uno/juego.zip")
        b = self.entrada("snes", "dos/juego.zip")
        self.assertEqual(plan_duplicados([Grupo("juego", "Nombre", (a, b))], {a.ruta}), ([a], [b]))

    def test_excluye_metadatos_appledouble_y_protege_imagen_con_descriptor(self):
        from dataclasses import replace
        from gestor_duplicados import buscar_duplicados

        cue = self.entrada("saturn", "Sonic.cue")
        iso = self.entrada("saturn", "Sonic.iso")
        auxiliar = self.entrada("saturn", "._Sonic.cue")
        auxiliar.ruta.write_bytes(bytes.fromhex("00051607") + b"metadatos")
        sistema = replace(cue.sistema, extensiones=frozenset({".cue", ".iso"}))
        grupo, = buscar_duplicados({"saturn": sistema}, lambda *_: None)
        self.assertEqual({e.ruta for e in grupo.entradas}, {cue.ruta, iso.ruta})
        self.assertEqual(plan_duplicados([grupo], {iso.ruta}), ([], []))
        with self.assertRaisesRegex(ValueError, "archivos asociados"):
            retirar_entradas(self.raiz, [cue], [iso])
        self.assertTrue(cue.ruta.exists() and iso.ruta.exists() and auxiliar.ruta.exists())

    def test_ventana_aplica_solo_el_grupo_seleccionado(self):
        import runpy
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import patch

        gestor = runpy.run_path(str(Path(__file__).with_name("gestor-retrobat.pyw")))["Gestor"]
        try:
            app = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        app.withdraw()
        self.addCleanup(app.destroy)
        app.ocupado = False
        app.diagnosticos_mame = {}
        app.preferencias = self.raiz / "preferencias.json"
        app.ejecutar = lambda tarea, fin, *_, **__: fin(tarea())
        grupos = [Grupo(nombre, "Nombre", (self.entrada("snes", f"{nombre}.zip"),
                                         self.entrada("nes", f"{nombre}.zip"))) for nombre in ("Otro", "CrossFire")]

        def controles(padre):
            for hijo in padre.winfo_children():
                yield hijo
                yield from controles(hijo)

        gestor.gestionar_duplicados(app, self.raiz, grupos)
        tabla = next(x for x in controles(app) if isinstance(x, ttk.Treeview))
        aplicar = next(x for x in controles(app) if isinstance(x, ttk.Button) and x["text"] == "Aplicar selección…")
        self.assertTrue(aplicar.instate(["disabled"]))
        vista_decididos = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "decididos")
        for nombre in ("Otro", "CrossFire"):
            padre = next(fila for fila in tabla.get_children() if tabla.item(fila, "text") == nombre)
            fila = tabla.get_children(padre)[0]
            tabla.focus(fila)
            tabla.selection_set(fila)
            tabla.focus_force()
            app.update()
            tabla.event_generate("<space>")
            app.update()
        self.assertFalse(tabla.get_children())
        vista_decididos.invoke()
        padre = next(fila for fila in tabla.get_children() if tabla.item(fila, "text") == "CrossFire")
        tabla.selection_set(padre)
        app.update()
        with patch("tkinter.messagebox.askyesno", return_value=True) as confirmar, patch("tkinter.messagebox.showinfo"):
            aplicar.invoke()
        self.assertIn("CrossFire", confirmar.call_args.args[1])
        self.assertNotIn("Otro", confirmar.call_args.args[1])
        self.assertFalse(grupos[1].entradas[1].ruta.exists())
        self.assertTrue(all(e.ruta.exists() for e in grupos[0].entradas))
        app.winfo_children()[0].destroy()
        gestor.gestionar_duplicados(app, self.raiz, grupos[:1])
        tabla = next(x for x in controles(app) if isinstance(x, ttk.Treeview))
        self.assertFalse(tabla.get_children())
        vista_decididos = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "decididos")
        vista_decididos.invoke()
        padre, = tabla.get_children()
        fila = tabla.get_children(padre)[0]
        self.assertEqual(tabla.set(fila, "conservar"), "☑")
        tabla.focus(fila)
        tabla.focus_force()
        app.update()
        tabla.event_generate("<space>")
        app.update()
        self.assertFalse(tabla.get_children())
        vista_pendientes = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "pendientes")
        vista_pendientes.invoke()
        padre, = tabla.get_children()
        self.assertEqual(tabla.item(padre, "text"), "Otro")

    def test_no_retira_una_carpeta_que_contiene_el_archivo_marcado(self):
        archivo = self.entrada("teknoparrot", "ChaosBreaker.teknoparrot/Chaos Breaker.zip")
        ruta = archivo.ruta.parent
        carpeta = Entrada(archivo.sistema, ruta, ruta, marca_archivo(ruta))
        grupo = Grupo("Chaos Breaker", "Nombre", (archivo, carpeta))
        self.assertEqual(plan_duplicados([grupo], {archivo.ruta}), ([], []))
        with self.assertRaisesRegex(ValueError, "carpeta de juego"):
            retirar_entradas(self.raiz, [archivo], [carpeta])
        self.assertTrue(archivo.ruta.exists())

    def test_colecciones_prefieren_la_copia_probada_con_el_mismo_nombre_en_otra_carpeta(self):
        from gestor_categorias import Juego, agrupar
        a = self.entrada("mame", "uno/juego.zip")
        b = self.entrada("mame", "dos/juego.zip")
        versiones = [Juego("mame", entrada.ruta, "Juego", frozenset(), False, True, False, "Juego",
                           entrada.ruta.relative_to(entrada.sistema.carpeta).as_posix(), estado)
                     for entrada, estado in [(a, "falla"), (b, "arranca")]]
        grupo = agrupar(versiones, {"juego": "mame/uno/juego.zip"})[0]
        self.assertEqual(grupo.elegido.ruta, b.ruta)
        self.assertNotEqual(versiones[0].clave, versiones[1].clave)
    def test_ventana_guarda_la_eleccion_manual_aunque_otra_copia_arranque(self):
        import runpy
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import patch

        gestor = runpy.run_path(str(Path(__file__).with_name("gestor-retrobat.pyw")))["Gestor"]
        try:
            app = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        app.withdraw()
        self.addCleanup(app.destroy)
        app.ocupado = False
        app.diagnosticos_mame = {}
        app.preferencias = self.raiz / "preferencias.json"
        app.ejecutar = lambda tarea, fin, *_, con_progreso=False, **__: fin(
            tarea(lambda *_: None) if con_progreso else tarea())
        buena = self.entrada("mame", "a/juego.zip")
        mala = self.entrada("mame", "b/juego.zip")
        cps = self.entrada("cps1", "juego.zip")
        grupo = Grupo("juego", "Coinciden por nombre", (buena, mala, cps))

        def resultado(raiz, rom, *, probar):
            self.assertTrue(probar)
            return {"ruta": str(rom), "estado": "arranca" if rom == buena.ruta else "falla",
                    "motivo": "Emulador listo" if rom == buena.ruta else "Falta BIOS", "proteger": True}

        def controles(padre):
            for hijo in padre.winfo_children():
                yield hijo
                yield from controles(hijo)

        with patch("gestor_diagnostico_mame.diagnosticar", side_effect=resultado) as simulado:
            gestor.gestionar_duplicados(app, self.raiz, [grupo])
            tabla = next(x for x in controles(app) if isinstance(x, ttk.Treeview))
            boton = next(x for x in controles(app) if isinstance(x, ttk.Button) and x["text"] == "Probar grupo MAME")
            padre, = tabla.get_children()
            tabla.focus(padre)
            tabla.selection_set(padre)
            app.update()
            boton.invoke()
            self.assertEqual(simulado.call_count, 2)
            bien, mal, otra = tabla.get_children(padre)
            self.assertEqual(tabla.set(bien, "arranque"), "Arranque comprobado")
            self.assertEqual(tabla.set(bien, "conservar"), "☐")
            self.assertEqual(tabla.set(mal, "motivo"), "Falta BIOS")
            self.assertEqual(tabla.set(mal, "decision"), "Protegida")
            tabla.focus(otra)
            tabla.focus_force()
            tabla.event_generate("<space>")
            app.update()
            self.assertFalse(tabla.get_children())
            vista_decididos = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "decididos")
            vista_decididos.invoke()
            padre, = tabla.get_children()
            bien, mal, otra = tabla.get_children(padre)
            self.assertEqual(tabla.set(otra, "conservar"), "☑")
            self.assertEqual(tabla.set(otra, "decision"), "Conservar")
            revisar = next(x for x in controles(app) if isinstance(x, ttk.Button) and x["text"] == "Revisar dependencias")
            tabla.selection_set(otra)
            app.update()
            catalogo = {"juego": {}, "juegoj": {"p": "juego"}}
            self.entrada("mame", "b/juegoj.zip")
            with patch("gestor_piezas.catalogo_para", return_value=catalogo):
                revisar.invoke()
            self.assertEqual(tabla.set(mal, "decision"), "No retirar")
            self.assertEqual(tabla.item(mal, "tags"), ("no retirar",))
            self.assertIn("juegoj", tabla.set(mal, "motivo"))
            aplicar = next(x for x in controles(app) if isinstance(x, ttk.Button) and x["text"] == "Aplicar selección…")
            self.assertFalse(aplicar.instate(["disabled"]))
            with patch("tkinter.messagebox.askyesno", return_value=True), patch(
                    "gestor_categorias.retrobat_abierto", return_value=False):
                aplicar.invoke()
            self.assertIn("<hidden>true</hidden>", (buena.sistema.carpeta / "gamelist.xml").read_text(encoding="utf-8"))
            self.assertFalse((cps.sistema.carpeta / "gamelist.xml").exists())
            self.assertTrue(all(e.ruta.exists() for e in grupo.entradas))
            app.winfo_children()[0].destroy()

            gestor.gestionar_duplicados(app, self.raiz, [grupo])
            tabla = next(x for x in controles(app) if isinstance(x, ttk.Treeview))
            self.assertFalse(tabla.get_children())
            vista_decididos = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "decididos")
            vista_decididos.invoke()
            padre, = tabla.get_children()
            bien, _, otra = tabla.get_children(padre)
            self.assertEqual(tabla.set(otra, "conservar"), "☑")
            self.assertEqual(tabla.set(bien, "conservar"), "☐")

        import json
        app.winfo_children()[0].destroy()
        app.preferencias.write_text(json.dumps({"duplicados_mame_conservar": {
            self.raiz.as_posix().casefold(): [buena.ruta.relative_to(self.raiz).as_posix()]
        }}), encoding="utf-8")
        gestor.gestionar_duplicados(app, self.raiz, [grupo])
        tabla = next(x for x in controles(app) if isinstance(x, ttk.Treeview))
        self.assertFalse(tabla.get_children())
        vista_decididos = next(x for x in controles(app) if isinstance(x, ttk.Radiobutton) and x["value"] == "decididos")
        vista_decididos.invoke()
        padre, = tabla.get_children()
        bien, _, otra = tabla.get_children(padre)
        # Lo guardado dentro de RetroBat manda sobre marcas antiguas que quedaron solo en un PC.
        self.assertEqual(tabla.set(bien, "conservar"), "☐")
        self.assertEqual(tabla.set(bien, "decision"), "Fuera del sistema")
        self.assertEqual(tabla.set(otra, "conservar"), "☑")

    def test_doble_clic_deja_una_copia_y_la_decision_viaja_con_retrobat(self):
        import json
        import runpy
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import patch
        import xml.etree.ElementTree as ET

        gestor = runpy.run_path(str(Path(__file__).with_name("gestor-retrobat.pyw")))["Gestor"]
        try:
            app = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        app.withdraw()
        self.addCleanup(app.destroy)
        app.ocupado = False
        app.diagnosticos_mame = {}
        app.preferencias = self.raiz / "pc-oficina.json"
        app.ejecutar = lambda tarea, fin, *_, con_progreso=False, **__: fin(
            tarea(lambda *_: None) if con_progreso else tarea())
        mame = self.entrada("mame", "1941.zip")
        cps = self.entrada("cps1", "1941.zip")
        otro = Grupo("19xx", "Nombre", (self.entrada("mame", "19xx.zip"), self.entrada("cps2", "19xx.zip")))
        grupos = [Grupo("1941", "Nombre", (mame, cps)), otro]

        def controles(padre):
            for hijo in padre.winfo_children():
                yield hijo
                yield from controles(hijo)

        def abrir():
            for hijo in app.winfo_children():
                hijo.destroy()
            gestor.gestionar_duplicados(app, self.raiz, grupos)
            todos = list(controles(app))
            tabla = next(x for x in todos if isinstance(x, ttk.Treeview))
            vistas = {x["value"]: x for x in todos if isinstance(x, ttk.Radiobutton)}
            return tabla, vistas, todos

        tabla, vistas, _ = abrir()
        app.deiconify()
        app.geometry("1300x700")
        app.update()
        padre = next(f for f in tabla.get_children() if tabla.item(f, "text") == "1941")
        fila_mame = next(f for f in tabla.get_children(padre) if tabla.set(f, "sistema") == "mame")
        tabla.see(fila_mame)
        app.update()
        x, y, _, alto = tabla.bbox(fila_mame, "#3")
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            for momento in (1000, 1100):  # Tk arma el doble clic con dos pulsaciones seguidas
                tabla.event_generate("<ButtonPress-1>", x=x + 5, y=y + alto // 2, time=momento)
                tabla.event_generate("<ButtonRelease-1>", x=x + 5, y=y + alto // 2, time=momento + 10)
            app.update()
        self.assertEqual(ET.parse(cps.sistema.carpeta / "gamelist.xml").findtext("game/hidden"), "true")
        self.assertTrue(mame.ruta.exists() and cps.ruta.exists())
        ajustes = (self.raiz / "emulationstation/.emulationstation/es_settings.cfg").read_text(encoding="utf-8")
        self.assertIn('name="ShowHiddenGames" value="false"', ajustes)
        self.assertEqual([tabla.item(f, "text") for f in tabla.get_children()], ["19xx"])
        registro = json.loads((self.raiz / "user/tecnotics-gestor/duplicados.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["conservar"], ["roms/mame/1941.zip"])
        self.assertEqual(registro["fuera"], ["roms/cps1/1941.zip"])

        # Otro PC: sin preferencias locales, la decisión se lee desde el propio RetroBat.
        app.preferencias = self.raiz / "pc-trabajo.json"
        tabla, vistas, todos = abrir()
        self.assertEqual([tabla.item(f, "text") for f in tabla.get_children()], ["19xx"])
        vistas["fuera"].invoke()
        padre, = tabla.get_children()
        fila, = tabla.get_children(padre)
        self.assertEqual(tabla.set(fila, "sistema"), "cps1")
        self.assertEqual(tabla.set(fila, "decision"), "Fuera del sistema")
        reingresar = next(x for x in todos if isinstance(x, ttk.Button) and x["text"] == "Volver a ingresar")
        tabla.focus(fila)
        tabla.selection_set(fila)
        app.update()
        self.assertFalse(reingresar.instate(["disabled"]))
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            reingresar.invoke()
        self.assertEqual(ET.parse(cps.sistema.carpeta / "gamelist.xml").findtext("game/hidden"), "false")
        self.assertFalse(tabla.get_children())
        registro = json.loads((self.raiz / "user/tecnotics-gestor/duplicados.json").read_text(encoding="utf-8"))
        self.assertEqual(registro["fuera"], [])
        self.assertEqual(sorted(registro["conservar"]), ["roms/cps1/1941.zip", "roms/mame/1941.zip"])
        self.assertEqual([paso["accion"] for paso in registro["historial"]],
                         ["fuera del sistema", "volver a ingresar"])

    def test_una_auditoria_somera_no_borra_un_arranque_del_mismo_motor(self):
        entrada = self.entrada("mame", "juego.zip")
        previo = dict(ruta=str(entrada.ruta), estado="arranca", motor="MAME actual", motivo="Inició")
        registrar_diagnostico(self.cache, entrada.ruta, entrada.marca, previo)
        auditoria = {**previo, "estado": "verificado", "motivo": "Datos correctos"}
        registrar_diagnostico(self.cache, entrada.ruta, entrada.marca, auditoria, solo_archivos=True)
        self.assertEqual(diagnostico_entrada(self.cache, entrada), previo)
        otro = {**auditoria, "motor": "FBNeo"}
        registrar_diagnostico(self.cache, entrada.ruta, entrada.marca, otro, solo_archivos=True)
        self.assertEqual(diagnostico_entrada(self.cache, entrada), otro)
