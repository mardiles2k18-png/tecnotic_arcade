import io
from pathlib import Path
import tempfile
import unittest

import gestor_coleccion_arcade as col

XML = b"""<?xml version="1.0"?>
<mame>
  <machine name="armwar" sourcefile="capcom/cps2.cpp"><description>Armored Warriors (Europe 941024)</description>
    <year>1994</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="armwaru" sourcefile="capcom/cps2.cpp" cloneof="armwar" romof="armwar">
    <description>Armored Warriors (USA 941024)</description><year>1994</year><manufacturer>Capcom</manufacturer>
    <driver status="good"/></machine>
  <machine name="armwar1d" sourcefile="capcom/cps2.cpp" cloneof="armwar" romof="armwar">
    <description>Armored Warriors (Europe 941011 Phoenix Edition) (bootleg)</description><year>1994</year>
    <manufacturer>bootleg</manufacturer><driver status="good"/></machine>
  <machine name="sfa" sourcefile="capcom/cps2.cpp"><description>Street Fighter Alpha (Europe)</description>
    <year>1995</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="qndream" sourcefile="capcom/cps2.cpp"><description>Quiz Nanairo Dreams</description>
    <year>1996</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="mahjong" sourcefile="capcom/cps2.cpp"><description>Some Mahjong</description>
    <year>1996</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="cps2proto" sourcefile="capcom/cps2.cpp"><description>Juego (prototype)</description>
    <year>1996</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="qsound" isdevice="yes" sourcefile="capcom/cps2.cpp"><description>Q-Sound</description></machine>
  <machine name="sf2" sourcefile="capcom/cps1.cpp"><description>Street Fighter II</description>
    <year>1991</year><manufacturer>Capcom</manufacturer><driver status="good"/></machine>
  <machine name="naomi" isbios="yes" sourcefile="sega/naomi.cpp"><description>Naomi BIOS</description></machine>
  <machine name="mvsc2" romof="naomi" sourcefile="sega/naomi.cpp"><description>Marvel Vs. Capcom 2</description>
    <year>2000</year><manufacturer>Capcom</manufacturer><driver status="preliminary"/></machine>
  <machine name="awbios" isbios="yes" sourcefile="sega/dc_atomiswave.cpp"><description>AW BIOS</description></machine>
  <machine name="ggx15" romof="awbios" sourcefile="sega/dc_atomiswave.cpp"><description>Guilty Gear X 1.5</description>
    <year>2003</year><manufacturer>Sammy</manufacturer><driver status="preliminary"/></machine>
</mame>"""

CATVER = {"armwar": "Fighter / 2.5D", "sfa": "Fighter / Versus", "qndream": "Quiz / Japanese",
          "mahjong": "Tabletop / Mahjong", "mvsc2": "Fighter / Versus", "ggx15": "Fighter / Versus"}


class ColeccionArcade(unittest.TestCase):
    def setUp(self):
        self.maquinas = col.leer_lista_xml(io.BytesIO(XML))

    def test_cuenta_juegos_oficiales_y_agrupa_versiones(self):
        carpeta = Path("E:/RetroBat/roms/cps2")
        archivos = [carpeta / "armwar.zip", carpeta / "armwar1d.zip", carpeta / "sf2.zip", carpeta / "raro.zip"]
        resultado = col.calcular("cps2", self.maquinas, CATVER, archivos, {carpeta / "armwar1d.zip": "arranca"})
        self.assertEqual([j.clave for j in resultado.juegos], ["armwar", "qndream", "sfa"])
        armwar = resultado.juegos[0]
        self.assertEqual(armwar.titulo, "Armored Warriors")
        self.assertEqual(armwar.versiones, ["armwar", "armwaru"])  # la Phoenix (bootleg) no cuenta
        self.assertEqual([r.name for r in armwar.tienes], ["armwar.zip", "armwar1d.zip"])
        self.assertEqual(armwar.estado, "Tienes · jugable")
        self.assertEqual([j.clave for j in resultado.faltan], ["qndream", "sfa"])
        otros = {ruta.name: otro for ruta, otro in resultado.no_reconocidos}
        self.assertEqual(otros, {"sf2.zip": "cps1", "raro.zip": None})

    def test_naomi_y_atomiswave_cuentan_aunque_mame_no_los_termine(self):
        naomi = col.calcular("naomi", self.maquinas, CATVER, [], {})
        self.assertEqual([j.clave for j in naomi.juegos], ["mvsc2"])
        atomiswave = col.calcular("atomiswave", self.maquinas, CATVER, [], {})
        self.assertEqual([j.clave for j in atomiswave.juegos], ["ggx15"])
        mame = col.calcular("mame", self.maquinas, CATVER, [], {})
        self.assertNotIn("mvsc2", [j.clave for j in mame.juegos])  # en MAME la emulación no está terminada

    def test_informe_queda_dentro_de_retrobat(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            carpeta = raiz / "roms" / "cps2"
            resultado = col.calcular("cps2", self.maquinas, CATVER, [carpeta / "armwar.zip"],
                                     {carpeta / "armwar.zip": "falla"})
            self.assertEqual(resultado.juegos[0].estado, "Tienes · no arranca")
            informe = col.guardar_informe(raiz, resultado)
            self.assertEqual(informe.parent, raiz / "user" / "tecnotics-gestor" / "informes")
            texto = informe.read_text(encoding="utf-8-sig")
            self.assertIn("Juegos oficiales: 3", texto)
            self.assertIn("Faltan: 2", texto)
            self.assertIn("Archivo: sfa.zip", texto)
            self.assertTrue(informe.with_suffix(".csv").is_file())


if __name__ == "__main__":
    unittest.main()
