import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import gestor_diagnostico_mame as dm


class PruebasDiagnostico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.rom = self.raiz / "roms/mame/categoria/sonicwi3.zip"
        self.rom.parent.mkdir(parents=True)
        with ZipFile(self.rom, "w") as z:
            z.writestr("programa.bin", b"rom")
        es = self.raiz / "emulationstation/.emulationstation"
        es.mkdir(parents=True)
        (es / "es_systems.cfg").write_text('<systemList><system><name>mame</name><emulators><emulator name="libretro"><cores><core>mame</core></cores></emulator></emulators></system></systemList>')
        self.ra = self.raiz / "emulators/retroarch/retroarch.exe"
        self.core = self.ra.parent / "cores/mame_libretro.dll"
        self.core.parent.mkdir(parents=True)
        self.core.touch()
        self.ra.touch()

    def test_zip_legible_no_equivale_a_arranque(self):
        r = dm.diagnosticar(self.raiz, self.rom)
        self.assertEqual(r["estado"], "sin_probar")
        self.assertTrue(r["proteger"])

    def test_zip_truncado(self):
        self.rom.write_bytes(b"PK\x03\x04")
        self.assertEqual(dm.diagnosticar(self.raiz, self.rom)["estado"], "falla")

    def test_7z_sin_cabecera_final(self):
        seven = self.rom.with_suffix(".7z")
        header = struct.pack("<QQI", 0, 32, 0)
        seven.write_bytes(b"7z\xbc\xaf\x27\x1c\x00\x04" + struct.pack("<I", zlib.crc32(header)) + header)
        self.assertEqual(dm.diagnosticar(self.raiz, seven)["estado"], "falla")

    def test_fallo_rom_no_encontrada(self):
        report = dm.interpretar_libretro(299, "sfix.sfix NOT FOUND (tried in sonicwi3 neogeo)\nFatal error: Required files are missing", "sonicwi3")
        self.assertEqual(report[0], "falla")
        self.assertIn("sfix.sfix", report[1])
        self.assertIn("neogeo", report[3])

    def test_salida_limpia_sin_arranque_no_confirma(self):
        self.assertEqual(dm.interpretar_libretro(0, "Game name: sonicwi3", "sonicwi3")[0], "sin_probar")
        self.assertEqual(dm.interpretar_libretro(0, "Game name: otro\n[Runtime] Content ran for a total of: 00 hours, 00 minutes, 03 seconds.", "sonicwi3")[0], "sin_probar")

    def test_error_de_prueba_no_condena_rom(self):
        self.assertEqual(dm.interpretar_libretro(1, "Fatal error: unknown option -window", "sonicwi3")[0], "sin_probar")

    def test_zip_automatico_identifica_motor_sondeado(self):
        self.assertIn("otro núcleo", dm.diagnosticar(self.raiz, self.rom)["motor"])

    def test_fallo_en_zip_con_selector_automatico_queda_sin_confirmar(self):
        with patch.object(dm, "_probar_libretro", return_value=("falla", "Falta pieza", "registro", ["parent"])):
            r = dm.diagnosticar(self.raiz, self.rom, probar=True)
        self.assertEqual(r["estado"], "sin_probar")
        self.assertIn("Falta pieza",r["motivo"])

    def test_cambio_ajuste_de_juego_invalida_cache(self):
        self.assertIn("mame", dm.diagnosticar(self.raiz, self.rom)["motor"])
        (self.raiz / "roms/mame/gamelist.xml").write_text('<gameList><game><path>./categoria/sonicwi3.zip</path><emulator>libretro</emulator><core>mame2016</core></game></gameList>')
        self.assertIn("mame2016", dm.diagnosticar(self.raiz, self.rom)["motor"])

    def test_mame64_usa_el_nombre_real_del_ejecutable(self):
        (self.raiz / "emulationstation/.emulationstation/es_systems.cfg").write_text('<systemList><system><name>mame</name><emulators><emulator name="mame64"/></emulators></system></systemList>')
        exe = self.raiz / "emulators/mame64/mame64.exe"
        exe.parent.mkdir()
        exe.touch()
        with patch.object(dm, "_ejecutar", return_value=(0, "romset sonicwi3 is good")) as proceso:
            self.assertEqual(dm.diagnosticar(self.raiz, self.rom)["estado"], "verificado")
            self.assertEqual(proceso.call_args.args[0][0], str(exe.resolve()))

    def test_rom_fuera_de_biblioteca_no_lanza(self):
        with patch.object(dm, "_probar_libretro") as probe:
            self.assertEqual(dm.diagnosticar(self.raiz, self.raiz / "mal.zip", probar=True)["estado"], "sin_probar")
            probe.assert_not_called()

    def test_duplicado_con_mismo_nombre_colision_no_certifica(self):
        other = self.rom.with_suffix(".7z")
        other.touch()
        with patch.object(dm, "_probar_libretro") as probe:
            self.assertEqual(dm.diagnosticar(self.raiz, self.rom, probar=True)["estado"], "sin_probar")
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
