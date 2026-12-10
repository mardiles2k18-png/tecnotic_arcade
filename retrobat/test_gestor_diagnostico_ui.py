import csv
import tempfile
import unittest
from pathlib import Path

from gestor_diagnostico_ui import archivos_mame, guardar_informe, nombres_mame


class BibliotecaDiagnostico(unittest.TestCase):
    def test_lista_con_dos_copias_y_nombre_visible(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            base = raiz / "roms/mame"
            for carpeta in ("aviones", "otros", "images"):
                (base / carpeta).mkdir(parents=True)
                (base / carpeta / "sonicwi3.7z").touch()
            (base / "gamelist.xml").write_text(
                "<gameList><game><path>./aviones/sonicwi3.7z</path><name>Aero Fighters 3</name></game></gameList>")
            juegos = archivos_mame(raiz)
            self.assertEqual(len(juegos), 2)
            nombres = nombres_mame(raiz)
            self.assertEqual(nombres[juegos[0]], "Aero Fighters 3")
            informe = raiz / "informe.csv"
            guardar_informe(informe, juegos, nombres, {0: {"estado": "arranca", "motor": "mame"}})
            with informe.open(encoding="utf-8-sig", newline="") as entrada:
                filas = list(csv.DictReader(entrada, delimiter=";"))
            self.assertEqual([f["Estado"] for f in filas], ["Jugable", "Sin comprobar"])
            self.assertNotEqual(filas[0]["Ruta"], filas[1]["Ruta"])


class SistemasArcade(unittest.TestCase):
    def test_lista_juegos_de_otros_sistemas_y_detecta_el_sistema(self):
        from gestor_diagnostico_ui import sistema_de, sistemas_disponibles
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            (raiz / "roms/cps2").mkdir(parents=True)
            (raiz / "roms/cps2/sfa.zip").touch()
            (raiz / "roms/psx").mkdir(parents=True)
            self.assertEqual(sistemas_disponibles(raiz), ["cps2"])
            self.assertEqual([j.name for j in archivos_mame(raiz, "cps2")], ["sfa.zip"])
            self.assertEqual(sistema_de(raiz, raiz / "roms/cps2/sfa.zip"), "cps2")
            self.assertEqual(sistema_de(raiz, None), "mame")


class VentanaApartado(unittest.TestCase):
    def setUp(self):
        import tkinter as tk

        try:
            self.app = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(self.app.destroy)
        self.app.withdraw()

    def test_resultado_reserva_espacio_para_los_botones(self):
        from tkinter import ttk
        from gestor_diagnostico_ui import InformePiezas

        informe = InformePiezas(self.app, "Faltan piezas", apartar=lambda _: None)
        informe.update()
        marco, = informe.winfo_children()
        boton = next(hijo for fila in marco.winfo_children() for hijo in fila.winfo_children()
                     if isinstance(hijo, ttk.Button) and hijo.cget("text").startswith("Apartar"))
        self.assertTrue(boton.winfo_ismapped())
        self.assertGreaterEqual(boton.winfo_height(), boton.winfo_reqheight())

    def test_diagnostico_aparta_solo_la_seleccion_sin_repetir_la_reparacion(self):
        from unittest.mock import patch
        from gestor_diagnostico_ui import PanelDiagnostico
        from gestor_sin_funcionar import JuegoSinFuncionar

        self.app.diagnosticos_mame = {}
        self.app.ocupado = False
        self.app.ejecutar = lambda trabajo, fin, *_, **__: fin(trabajo(lambda *_: None))
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio).resolve()
            carpeta = raiz / "roms" / "cps1"
            carpeta.mkdir(parents=True)
            juegos = [carpeta / nombre for nombre in ("primero.zip", "segundo.zip")]
            panel = PanelDiagnostico(self.app, raiz, juegos, {}, sistema="cps1")
            panel.catalogo = {}
            panel.tabla.selection_set("1")
            caso = JuegoSinFuncionar(juegos[1], "Segundo", ("chip.bin",), ())
            with patch("gestor_diagnostico_ui.revisar_sin_funcionar", return_value=[caso]) as revisar, patch.object(
                    panel, "confirmar_apartado") as confirmar:
                panel.apartar_seleccion()
            self.assertEqual(revisar.call_args.args[2], [juegos[1]])
            self.assertEqual(confirmar.call_args.args[1], [caso])

    def test_prueba_real_separa_jugables_y_aparta_los_que_no_arrancan(self):
        import json
        from tkinter import ttk
        from unittest.mock import patch
        from gestor_diagnostico_ui import PanelDiagnostico

        self.app.diagnosticos_mame = {}
        self.app.ocupado = False
        self.app.cargar_sistemas = lambda: None
        self.app.ejecutar = lambda trabajo, fin, *_, con_progreso=False, **__: fin(
            trabajo(lambda *_: None) if con_progreso else trabajo())
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio).resolve()
            carpeta = raiz / "roms" / "cps1"
            carpeta.mkdir(parents=True)
            juegos = []
            for nombre in ("bueno.zip", "malo.zip"):
                juegos.append(carpeta / nombre)
                juegos[-1].write_bytes(b"PK")

            def probar(_raiz, sistema, ruta, *, probar):
                self.assertTrue(probar)
                self.assertEqual(sistema, "cps1")
                bueno = ruta.name == "bueno.zip"
                return {"ruta": str(ruta), "estado": "arranca" if bueno else "falla",
                        "motivo": "Abrió" if bueno else "Faltan archivos del juego: a.bin"}

            panel = PanelDiagnostico(self.app, raiz, juegos, {juegos[1]: "Juego Malo"}, sistema="cps1")
            panel.catalogo = {}
            textos = {}
            def recorrer(control):
                for hijo in control.winfo_children():
                    if isinstance(hijo, (ttk.Button, ttk.Radiobutton)):
                        textos[str(hijo.cget("text") or hijo.cget("value"))] = hijo
                    recorrer(hijo)
            recorrer(panel)
            with patch("gestor_diagnostico_ui.diagnosticar_sistema", side_effect=probar), patch(
                    "tkinter.messagebox.askyesno", return_value=True):
                textos["Probar lista"].invoke()
                panel.update()
            self.assertEqual(panel.titulos["No arranca"].get(), "No arranca (1)")
            self.assertEqual(panel.titulos["Jugable"].get(), "Jugable (1)")
            panel.estado.set("No arranca")
            self.assertEqual([panel.tabla.set(i, "estado") for i in panel.tabla.get_children()], ["No arranca"])
            guardado = json.loads((raiz / "user/tecnotics-gestor/diagnostico-arcade.json").read_text(encoding="utf-8"))
            self.assertEqual(guardado["roms/cps1/malo.zip"]["estado"], "falla")

            # Otra ventana (u otro PC) recupera las pruebas guardadas en RetroBat.
            otra = PanelDiagnostico(self.app, raiz, list(juegos), {}, sistema="cps1")
            self.assertEqual(otra.titulos["No arranca"].get(), "No arranca (1)")
            otra.destroy()

            with patch("gestor_categorias.retrobat_abierto", return_value=False), patch(
                    "tkinter.messagebox.askyesno", side_effect=[True, False]):
                panel.apartar_no_arrancan()
            apartado = raiz / "roms/Sin funcionar/cps1/malo.zip"
            self.assertTrue(apartado.is_file())
            self.assertFalse(juegos[1].exists())
            self.assertTrue(juegos[0].exists())
            informe = (raiz / "roms/Sin funcionar/cps1/Juegos que no arrancan.txt").read_text(encoding="utf-8-sig")
            self.assertIn("Juego:   Juego Malo", informe)
            self.assertIn("Archivo: malo.zip", informe)
            self.assertIn("Faltan archivos del juego: a.bin", informe)
            registro = json.loads((raiz / "user/tecnotics-gestor/sin-funcionar.json").read_text(encoding="utf-8"))
            self.assertEqual(registro[0]["destino"], "roms/Sin funcionar/cps1/malo.zip")
            self.assertEqual(panel.juegos, [juegos[0]])



class PiezasDeJugables(unittest.TestCase):
    CATALOGO = {"1944": {}, "1944d": {"c": "1944", "p": "1944"}, "armwar": {}, "otro": {}}

    def test_el_principal_que_usa_una_version_jugable_no_cuenta_como_no_arranca(self):
        from gestor_diagnostico_ui import piezas_de_jugables
        carpeta = Path("E:/RetroBat/roms/cps2")
        juegos = [carpeta / n for n in ("1944.zip", "1944d.zip", "armwar.zip")]
        resultados = {0: {"estado": "falla"}, 1: {"estado": "arranca"}, 2: {"estado": "falla"}}
        self.assertEqual(piezas_de_jugables(self.CATALOGO, juegos, resultados), {0: ["1944d.zip"]})
        self.assertEqual(piezas_de_jugables(None, juegos, resultados), {})

    def test_apartar_saca_juntos_el_principal_y_su_version_si_ninguno_arranca(self):
        from unittest.mock import patch
        from gestor_duplicados import marca_archivo
        from gestor_sin_funcionar import JuegoNoArranca, apartar_no_arrancan
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio).resolve()
            carpeta = raiz / "roms" / "cps2"
            carpeta.mkdir(parents=True)
            rutas = []
            for nombre in ("1944.zip", "1944d.zip", "otro.zip"):
                rutas.append(carpeta / nombre)
                rutas[-1].write_bytes(b"PK")
            casos = [JuegoNoArranca(r, r.stem, "No abre", marca_archivo(r)) for r in rutas[:2]]
            with patch("gestor_categorias.retrobat_abierto", return_value=False):
                movidos, _ = apartar_no_arrancan(raiz, "cps2", casos, self.CATALOGO)
            self.assertEqual(sorted(r.name for r in movidos), ["1944.zip", "1944d.zip"])
            self.assertTrue(rutas[2].exists())


class LecturaNucleo(unittest.TestCase):
    def test_fbneo_distingue_jugable_y_piezas_faltantes(self):
        from gestor_diagnostico_mame import interpretar_nucleo

        bueno = ("[libretro INFO] [FBNeo] Romset name: 1941\n[libretro INFO] [FBNeo] Driver successfully started\n"
                 "[INFO] [Runtime] Content ran for a total of: 00 hours, 00 minutes, 03 seconds.")
        self.assertEqual(interpretar_nucleo(0, bueno, "1941")[0], "arranca")
        malo = ("[libretro ERROR] [FBNeo] ROM at index 0 with name 41em_30.11f and CRC 0x4249ec61 is required\n"
                "[INFO] [Runtime] Content ran for a total of: 00 hours, 00 minutes, 02 seconds.")
        estado, motivo, *_ = interpretar_nucleo(0, malo, "1941")
        self.assertEqual(estado, "falla")
        self.assertIn("41em_30.11f", motivo)
        self.assertEqual(interpretar_nucleo(None, "", "1941")[0], "sin_probar")

    def test_fbneo_con_nombre_desconocido_no_es_jugable(self):
        from gestor_diagnostico_mame import NOMBRE_DESCONOCIDO, interpretar_nucleo

        # Así queda el registro cuando FBNeo muestra «Romset is unknown» en pantalla blanca.
        registro = ("[libretro INFO] [FBNeo] Running v1.0.0.03\n[libretro INFO] [FBNeo] Timing set to 60.000000 Hz\n"
                    "[INFO] [Runtime] Content ran for a total of: 00 hours, 00 minutes, 02 seconds.")
        self.assertEqual(interpretar_nucleo(0, registro, "JoJo's Venture (US)")[:2], ("falla", NOMBRE_DESCONOCIDO))


class NombreDelSet(unittest.TestCase):
    catalogo = {
        "jojo": {"d": "JoJo's Venture (Europe 990128)", "r": [["a.u2", 4, "00000001", ""], ["s1", 8, "00000002", ""]]},
        "jojou": {"d": "JoJo's Venture (USA 990128)", "p": "jojo", "r": [["b.u2", 4, "00000003", ""]]},
        "cps3": {"d": "BIOS", "b": True, "r": [["bios", 4, "00000009", ""]]},
    }

    def zip_con(self, carpeta, nombre, archivos):
        import zipfile
        ruta = Path(carpeta) / nombre
        with zipfile.ZipFile(ruta, "w") as z:
            for interno, datos in archivos.items():
                z.writestr(interno, datos)
        return ruta

    def test_reconoce_el_juego_por_su_contenido_y_explica_un_cd(self):
        import zlib
        import gestor_piezas

        datos_a, datos_s1 = b"abcd", b"12345678"
        catalogo = {k: dict(v) for k, v in self.catalogo.items()}
        catalogo["jojo"]["r"] = [["a.u2", 4, f"{zlib.crc32(datos_a):08x}", ""],
                                 ["s1", 8, f"{zlib.crc32(datos_s1):08x}", ""]]
        with tempfile.TemporaryDirectory() as carpeta:
            largo = self.zip_con(carpeta, "JoJo's Venture (Europe).zip", {"x/a.u2": datos_a, "s1": datos_s1})
            self.assertEqual(gestor_piezas.identificar_set(catalogo, largo)[0], "jojo")
            self.assertEqual(gestor_piezas.pista_nombre(catalogo, largo)["sugerido"], "jojo")
            cd = self.zip_con(carpeta, "JoJo's Venture (US) [CP3000U0G].zip",
                              {"Media/disco.img": b"0" * 10, "Art/tapa.tif": b"1"})
            pista = gestor_piezas.pista_nombre(catalogo, cd)
            self.assertNotIn("sugerido", pista)
            self.assertIn("imagen de disco", pista["motivo"])
            self.assertIn("jojou.zip", pista["motivo"])
            self.assertIn("jojo.zip", pista["motivo"])

    def test_renombrar_conserva_la_ficha_y_lo_registra(self):
        import json
        import xml.etree.ElementTree as ET
        from unittest.mock import patch
        from gestor_sin_funcionar import renombrar_set

        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio).resolve()
            carpeta = raiz / "roms" / "cps3"
            carpeta.mkdir(parents=True)
            largo = self.zip_con(carpeta, "JoJo Largo.zip", {"a": b"1"})
            (carpeta / "gamelist.xml").write_text(
                "<gameList><game><path>./JoJo Largo.zip</path><name>JoJo's Venture</name></game></gameList>",
                encoding="utf-8")
            with patch("gestor_categorias.retrobat_abierto", return_value=False):
                nueva = renombrar_set(raiz, "cps3", largo, "jojo")
            self.assertEqual(nueva, carpeta / "jojo.zip")
            self.assertTrue(nueva.is_file() and not largo.exists())
            ficha = ET.parse(carpeta / "gamelist.xml")
            self.assertEqual(ficha.findtext("game/path"), "./jojo.zip")
            self.assertEqual(ficha.findtext("game/name"), "JoJo's Venture")
            registro = json.loads((raiz / "user/tecnotics-gestor/sin-funcionar.json").read_text(encoding="utf-8"))
            self.assertEqual(registro[-1]["estado"], "Renombrado")
