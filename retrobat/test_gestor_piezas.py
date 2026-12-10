import io
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
import zlib

import gestor_piezas as gp


def chip(texto, tamano=64):
    return (texto.encode() * tamano)[:tamano]


def crc(datos):
    return f"{zlib.crc32(datos):08x}"


BIOS_A, BIOS_B = chip("bios-a"), chip("bios-b")
DEV, PADRE, HIJO = chip("qsound"), chip("padre"), chip("hijo")

XML = f"""<?xml version="1.0"?>
<mame build="0.289">
 <machine name="neo" isbios="yes"><description>Neo BIOS</description>
  <biosset name="euro" default="yes"/><biosset name="asia"/>
  <rom name="euro.bin" bios="euro" size="64" crc="{crc(BIOS_A)}"/>
  <rom name="asia.bin" bios="asia" size="64" crc="{crc(BIOS_B)}"/>
  <rom name="nodump.bin" size="64" status="nodump"/>
 </machine>
 <machine name="qsound" isdevice="yes"><description>Q-Sound</description>
  <rom name="dl-1425.bin" size="64" crc="{crc(DEV)}"/></machine>
 <machine name="padre" romof="neo"><description>Padre</description>
  <rom name="p.bin" size="64" crc="{crc(PADRE)}"/>
  <rom name="euro.bin" merge="euro.bin" bios="euro" size="64" crc="{crc(BIOS_A)}"/>
  <device_ref name="qsound"/></machine>
 <machine name="hijo" cloneof="padre" romof="padre"><description>Hijo</description>
  <biosset name="euro" default="yes"/><biosset name="asia"/>
  <rom name="h.bin" size="64" crc="{crc(HIJO)}"/>
  <rom name="p.bin" merge="p.bin" size="64" crc="{crc(PADRE)}"/>
  <rom name="euro.bin" merge="euro.bin" bios="euro" size="64" crc="{crc(BIOS_A)}"/>
  <rom name="asia.bin" merge="asia.bin" bios="asia" size="64" crc="{crc(BIOS_B)}"/>
  <device_ref name="qsound"/></machine>
</mame>"""


def zip_con(ruta, miembros):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(ruta, "w") as z:
        for nombre, datos in miembros.items():
            z.writestr(nombre, datos)
    return ruta


class Avance:
    def __call__(self, *args):
        pass


class PruebasPiezas(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.raiz = Path(self.dir.name) / "RetroBat"
        (self.raiz / "bios").mkdir(parents=True)
        self.raiz = self.raiz.resolve()
        self.cat = gp.leer_catalogo_xml(io.BytesIO(XML.encode()))

    def tearDown(self):
        self.dir.cleanup()

    def test_aparta_solo_juego_incompleto_y_emite_informe_por_sistema(self):
        from unittest.mock import patch
        from gestor_sin_funcionar import revisar_sin_funcionar, apartar_sin_funcionar

        base = self.raiz / "roms" / "mame"
        padre = zip_con(base / "padre.zip", {"otro.bin": b"incompleto"})
        hijo = zip_con(base / "Lucha" / "hijo.zip", {"otro.bin": b"incompleto"})
        desconocido = zip_con(base / "otro.zip", {"h.bin": HIJO})
        contenido = hijo.read_bytes()
        rutas = [padre, hijo, desconocido]
        casos = revisar_sin_funcionar(self.raiz, "mame", rutas, self.cat)
        self.assertTrue(casos[0].proteccion)
        self.assertEqual(casos[1].nombre, "Hijo")
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            movidos, informe = apartar_sin_funcionar(self.raiz, "mame", casos, self.cat)
        destino = self.raiz / "roms" / "Sin funcionar" / "mame" / "Lucha" / "hijo.zip"
        self.assertEqual(movidos, [hijo.resolve()])
        self.assertTrue(padre.exists() and desconocido.exists())
        self.assertFalse(hijo.exists())
        self.assertEqual(destino.read_bytes(), contenido)
        self.assertEqual(informe.parent, destino.parent.parent)
        texto = informe.read_text(encoding="utf-8-sig")
        self.assertIn("Hijo", texto)
        self.assertIn("h.bin", texto)
        self.assertIn("roms/Sin funcionar/mame/Lucha/hijo.zip", texto)

    def test_mover_no_sobrescribe_una_copia_ni_usa_un_diagnostico_obsoleto(self):
        from unittest.mock import patch
        from gestor_sin_funcionar import revisar_sin_funcionar, apartar_sin_funcionar

        base = self.raiz / "roms" / "mame"
        hijo = zip_con(base / "hijo.zip", {"otro.bin": b"incompleto"})
        casos = revisar_sin_funcionar(self.raiz, "mame", [hijo], self.cat)
        archivado = zip_con(self.raiz / "roms" / "Sin funcionar" / "mame" / "hijo.zip", {"anterior.bin": b"previo"})
        with patch("gestor_categorias.retrobat_abierto", return_value=False):
            movidos, informe = apartar_sin_funcionar(self.raiz, "mame", casos, self.cat)
            self.assertFalse(movidos)
            self.assertIn("ya existe", informe.read_text(encoding="utf-8-sig").casefold())
            zip_con(hijo, {"h.bin": HIJO, "p.bin": PADRE, "euro.bin": BIOS_A})
            movidos, informe = apartar_sin_funcionar(self.raiz, "mame", casos, self.cat)
            self.assertFalse(movidos)
            self.assertIn("cambió", informe.read_text(encoding="utf-8-sig"))
        self.assertTrue(hijo.exists())
        with ZipFile(archivado) as archivo:
            self.assertEqual(archivo.namelist(), ["anterior.bin"])

    def test_catalogo_excluye_merge_nodump_y_bios_no_predeterminada(self):
        self.assertEqual([r[0] for r in self.cat["neo"]["r"]], ["euro.bin"])
        self.assertEqual([r[0] for r in self.cat["hijo"]["r"]], ["h.bin"])
        self.assertEqual([r[0] for r in self.cat["hijo"]["m"]], ["p.bin", "euro.bin"])
        self.assertTrue(self.cat["qsound"]["x"])

    def test_piezas_incluyen_padre_bios_y_dispositivo(self):
        self.assertEqual(gp.piezas_de(self.cat, "HIJO"), ["padre", "neo", "qsound"])
        self.assertIsNone(gp.piezas_de(self.cat, "desconocido"))

    def test_arma_bios_y_dispositivo_con_chips_de_otros_zip(self):
        mame = self.raiz / "roms" / "mame"
        hijo = zip_con(mame / "hijo.zip", {"h.bin": HIJO})
        zip_con(mame / "padre.zip", {"p.bin": PADRE})
        # Los chips están dentro de juegos con otros nombres de archivo.
        zip_con(self.raiz / "roms" / "fbneo" / "otro.zip", {"x.rom": BIOS_A, "y.rom": DEV})
        piezas = gp.reparar_juegos(self.raiz, "mame", [hijo], self.cat, Avance())
        estados = {p.nombre: p.estado for p in piezas}
        self.assertEqual(estados, {"padre": "Lista", "neo": "Reparada", "qsound": "Reparada"})
        with ZipFile(self.raiz / "bios" / "neo.zip") as z:
            self.assertEqual(z.read("euro.bin"), BIOS_A)
        self.assertEqual(hijo.read_bytes(), zip_con(Path(self.dir.name) / "c.zip", {"h.bin": HIJO}).read_bytes())

    def test_informa_lo_que_no_se_puede_armar(self):
        mame = self.raiz / "roms" / "mame"
        hijo = zip_con(mame / "hijo.zip", {"h.bin": HIJO})
        zip_con(mame / "padre.zip", {"p.bin": PADRE})
        piezas = gp.reparar_juegos(self.raiz, "mame", [hijo], self.cat, Avance())
        self.assertFalse((self.raiz / "bios" / "neo.zip").exists())
        texto = gp.informe_texto(piezas)
        self.assertIn("neo.zip", texto)
        self.assertIn("qsound.zip", texto)
        self.assertIn("no hay descarga legal", texto)

    def test_completa_zip_incompleto_y_guarda_respaldo(self):
        zip_con(self.raiz / "bios" / "neo.zip", {"otro.bin": b"x"})
        zip_con(self.raiz / "roms" / "mame" / "fuente.zip", {"e.bin": BIOS_A})
        pieza = gp.Pieza("neo", "", "BIOS", [(*r, "") for r in self.cat["neo"]["r"]])
        indice = gp.indexar_chips([self.raiz / "roms"], Avance())
        respaldo = self.raiz / "user" / "respaldo"
        self.assertTrue(gp.armar_pieza(pieza, indice, self.raiz / "bios", respaldo))
        self.assertTrue((respaldo / "neo.zip").is_file())
        with ZipFile(self.raiz / "bios" / "neo.zip") as z:
            self.assertEqual(sorted(z.namelist()), ["euro.bin", "otro.bin"])  # no se pierde nada

    def test_chip_con_crc_falso_no_se_acepta(self):
        # Un ZIP puede declarar un CRC que no corresponde a sus bytes.
        pieza = gp.Pieza("neo", "", "BIOS", [("euro.bin", 64, crc(BIOS_A), "", "")])
        falso = zip_con(self.raiz / "roms" / "x.zip", {"m.bin": BIOS_B})
        indice = {(64, crc(BIOS_A)): [(falso, "m.bin")]}
        self.assertFalse(gp.armar_pieza(pieza, indice, self.raiz / "bios", self.raiz / "r"))
        self.assertFalse((self.raiz / "bios" / "neo.zip").exists())

    def test_naomi_va_a_bios_dc_y_fbneo_a_bios_fbneo(self):
        self.assertEqual(gp.destino_piezas(self.raiz, "naomi"), self.raiz / "bios" / "dc")
        self.assertEqual(gp.destino_piezas(self.raiz, "cps2"), self.raiz / "bios" / "fbneo")
        self.assertEqual(gp.destino_piezas(self.raiz, "mame"), self.raiz / "bios")

    def test_copia_a_fbneo_con_su_padre_sin_tocar_el_original(self):
        fb = gp.leer_catalogo_xml(io.BytesIO(f"""<datafile>
          <game name="padre"><rom name="p.bin" size="64" crc="{crc(PADRE)}"/></game>
          <game name="hijo" cloneof="padre" romof="padre"><rom name="h.bin" size="64" crc="{crc(HIJO)}"/>
          <rom name="p.bin" merge="p.bin" size="64" crc="{crc(PADRE)}"/></game></datafile>""".encode()))
        mame = self.raiz / "roms" / "mame"
        hijo = zip_con(mame / "hijo.zip", {"h.bin": HIJO})
        zip_con(mame / "padre.zip", {"p.bin": PADRE})
        self.assertTrue(gp.funciona_con_fbneo(self.raiz, hijo, fb))
        copiados = gp.copiar_a_fbneo(self.raiz, hijo, fb)
        self.assertEqual({c.name for c in copiados}, {"hijo.zip", "padre.zip"})
        self.assertTrue(hijo.is_file())

    def test_bios_fbneo_con_versiones_alternativas_basta_una(self):
        fb = gp.leer_catalogo_xml(io.BytesIO(f"""<datafile>
          <game name="neogeo" isbios="yes"><rom name="sp-s2.sp1" size="64" crc="{crc(BIOS_A)}"/>
          <rom name="uni.rom" size="64" crc="{crc(BIOS_B)}"/><rom name="sm1.sm1" size="64" crc="{crc(DEV)}"/></game>
          <game name="juego" romof="neogeo"><rom name="j.bin" size="64" crc="{crc(HIJO)}"/>
          <rom name="sp-s2.sp1" merge="sp-s2.sp1" size="64" crc="{crc(BIOS_A)}"/>
          <rom name="uni.rom" merge="uni.rom" size="64" crc="{crc(BIOS_B)}"/>
          <rom name="sm1.sm1" merge="sm1.sm1" size="64" crc="{crc(DEV)}"/></game></datafile>""".encode()))
        juego = zip_con(self.raiz / "roms" / "fbneo" / "juego.zip", {"j.bin": HIJO})
        zip_con(self.raiz / "bios" / "fbneo" / "neogeo.zip", {"uni.rom": BIOS_B, "sm1.sm1": DEV})
        self.assertEqual([p.estado for p in gp.revisar_juego(self.raiz, "fbneo", juego, fb)], ["Lista"])

    def test_padre_de_otra_version_se_completa_en_su_lugar(self):
        mame = self.raiz / "roms" / "mame"
        hijo = zip_con(mame / "hijo.zip", {"h.bin": HIJO})
        padre = zip_con(mame / "padre.zip", {"viejo.bin": b"v"})
        zip_con(self.raiz / "roms" / "otro" / "x.zip", {"q.bin": PADRE, "b.bin": BIOS_A, "d.bin": DEV})
        piezas = gp.reparar_juegos(self.raiz, "mame", [hijo], self.cat, Avance())
        self.assertTrue(all(p.estado == "Reparada" for p in piezas), [(p.nombre, p.estado) for p in piezas])
        with ZipFile(padre) as z:
            self.assertEqual(sorted(z.namelist()), ["p.bin", "viejo.bin"])
        self.assertEqual(len(list((self.raiz / "user").rglob("padre.zip"))), 1)

    # -------------------------------------------------- ZIP del propio juego de otra versión
    def catalogo_cps2(self):
        return gp.leer_catalogo_xml(io.BytesIO(f"""<datafile>
          <game name="mvsc"><description>Marvel Vs. Capcom</description>
          <rom name="mvce.03a" size="64" crc="{crc(PADRE)}"/>
          <rom name="mvce.04a" size="64" crc="{crc(HIJO)}"/>
          <rom name="mvsc.key" size="64" crc="{crc(DEV)}"/></game></datafile>""".encode()))

    def test_juego_de_otra_version_se_rehace_con_chips_de_otro_archivo(self):
        cat = self.catalogo_cps2()
        viejo = chip("version-vieja")
        juego = zip_con(self.raiz / "roms" / "cps2" / "mvsc.zip",
                        {"mvce.03a": PADRE, "mvce.04a": viejo, "mvsex.03a": b"extra"})
        # La versión MAME (merged) trae los chips correctos, uno dentro de una subcarpeta.
        zip_con(self.raiz / "roms" / "mame" / "Lucha" / "mvsc.zip",
                {"mvce.04a": HIJO, "mvsc.key": DEV, "mvsca/otro.bin": b"y"})
        piezas = gp.revisar_juego(self.raiz, "cps2", juego, cat)
        propio = next(p for p in piezas if p.tipo == gp.PROPIO)
        self.assertEqual(sorted(propio.faltan), ["mvce.04a", "mvsc.key"])
        piezas = gp.reparar_juegos(self.raiz, "cps2", [juego], cat, Avance())
        self.assertEqual([(p.nombre, p.estado) for p in piezas], [("mvsc", "Reparada")])
        with ZipFile(juego) as z:
            self.assertEqual(z.read("mvce.04a"), HIJO)
            self.assertEqual(z.read("mvsc.key"), DEV)
            self.assertEqual(z.read("mvce.03a"), PADRE)
            self.assertEqual(z.read("mvsex.03a"), b"extra")  # lo demás se conserva
        respaldos = list((self.raiz / "user").rglob("mvsc.zip"))
        self.assertEqual(len(respaldos), 1)
        with ZipFile(respaldos[0]) as z:
            self.assertEqual(z.read("mvce.04a"), viejo)
        self.assertIsNone(gp.revisar_propio(cat, juego))

    def test_juego_de_otra_version_sin_chips_disponibles_lo_explica(self):
        cat = self.catalogo_cps2()
        juego = zip_con(self.raiz / "roms" / "cps2" / "mvsc.zip", {"mvce.03a": PADRE, "mvce.04a": b"v"})
        original = juego.read_bytes()
        piezas = gp.reparar_juegos(self.raiz, "cps2", [juego], cat, Avance())
        self.assertEqual(juego.read_bytes(), original)
        texto = gp.informe_texto(piezas)
        self.assertIn("el propio juego", texto)
        self.assertIn("otra versión", texto)

    def test_juego_completo_no_genera_pieza_propia(self):
        cat = self.catalogo_cps2()
        juego = zip_con(self.raiz / "roms" / "cps2" / "mvsc.zip",
                        {"a": PADRE, "b": HIJO, "c": DEV})
        self.assertIsNone(gp.revisar_propio(cat, juego))


    def test_fbneo_rechaza_juego_incompleto(self):
        fb = gp.leer_catalogo_xml(io.BytesIO(f"""<datafile>
          <game name="hijo"><rom name="h.bin" size="64" crc="{crc(HIJO)}"/>
          <rom name="z.bin" size="64" crc="{crc(DEV)}"/></game></datafile>""".encode()))
        hijo = zip_con(self.raiz / "roms" / "mame" / "hijo.zip", {"h.bin": HIJO})
        self.assertFalse(gp.funciona_con_fbneo(self.raiz, hijo, fb))


if __name__ == "__main__":
    unittest.main()
