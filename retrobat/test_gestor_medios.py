"""Pruebas de intros y música con una instalación temporal de RetroBat."""

import os
import shutil
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

import gestor_medios
from gestor_medios import (MUSICA, VIDEO, duracion_mp4, importar, intro_al_azar, leer_intro, listar,
                           planear_importacion, retirar, sin_intro, usar_intro)


def caja(tipo, contenido):
    return struct.pack(">I", 8 + len(contenido)) + tipo + contenido


def mp4(milisegundos, version=0, extra=b""):
    if version == 0:
        mvhd = struct.pack(">B3xIIII", 0, 0, 0, 1000, milisegundos) + bytes(80)
    else:
        mvhd = struct.pack(">B3xQQIQ", 1, 0, 0, 1000, milisegundos) + bytes(80)
    return caja(b"ftyp", b"isom\0\0\0\0") + caja(b"moov", caja(b"mvhd", mvhd)) + extra


EN_WINDOWS = os.name == "nt"


class MediosTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name).resolve()
        self.raiz = base / "RetroBat"
        self.raiz.mkdir()
        (self.raiz / "retrobat.exe").touch()
        self.config = self.raiz / "emulationstation" / ".emulationstation"
        self.videos = self.config / "video"
        self.musica = self.config / "music"
        self.origen = base / "origen"
        self.origen.mkdir()

    def escribir_ini(self, texto, codificacion="utf-16"):
        (self.raiz / "retrobat.ini").write_text(texto, encoding=codificacion)

    def avance(self, *_):
        pass

    # Duración de los videos

    def test_lee_la_duracion_de_un_mp4(self):
        archivo = self.origen / "intro.mp4"
        archivo.write_bytes(mp4(12500))
        self.assertEqual(duracion_mp4(archivo), 12500)

    def test_lee_la_duracion_de_un_mp4_version_1(self):
        archivo = self.origen / "intro.mp4"
        archivo.write_bytes(mp4(9000, version=1))
        self.assertEqual(duracion_mp4(archivo), 9000)

    def test_mp4_sin_duracion_devuelve_none(self):
        archivo = self.origen / "roto.mp4"
        archivo.write_bytes(b"no es un video")
        self.assertIsNone(duracion_mp4(archivo))

    # Lectura del estado de la intro

    def test_lee_la_intro_activa_desde_un_ini_utf16(self):
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFilePath=default\nFileName=logo.mp4\n"
                          "RandomVideo=0\nVideoDuration=8000\n")
        intro = leer_intro(self.raiz)
        self.assertTrue(intro.activa)
        self.assertFalse(intro.aleatoria)
        self.assertEqual(intro.archivo, "logo.mp4")
        self.assertEqual(intro.duracion, 8000)
        self.assertTrue(intro.carpeta_propia)

    def test_sin_ini_la_intro_queda_apagada(self):
        intro = leer_intro(self.raiz)
        self.assertFalse(intro.activa)
        self.assertEqual(intro.duracion, 6500)

    def test_lista_intros_y_marca_la_activa(self):
        self.videos.mkdir(parents=True)
        (self.videos / "a.mp4").write_bytes(mp4(5000))
        (self.videos / "b.mp4").write_bytes(mp4(7000))
        (self.videos / "nota.txt").write_text("x")
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFilePath=default\nFileName=b.mp4\nRandomVideo=0\n")
        intros = listar(self.raiz, VIDEO)
        self.assertEqual([m.nombre for m in intros], ["a.mp4", "b.mp4"])
        self.assertEqual([m.activo for m in intros], [False, True])
        self.assertEqual(intros[1].duracion, 7000)

    def test_con_intro_al_azar_todas_quedan_activas(self):
        self.videos.mkdir(parents=True)
        (self.videos / "a.mp4").write_bytes(mp4(5000))
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFilePath=default\nRandomVideo=1\n")
        self.assertTrue(all(m.activo for m in listar(self.raiz, VIDEO)))

    def test_lista_musica_sin_carpeta(self):
        self.assertEqual(listar(self.raiz, MUSICA), ())

    # Plan de importación

    def test_planea_una_carpeta_con_subcarpetas_y_solo_formatos_admitidos(self):
        (self.origen / "rock").mkdir()
        (self.origen / "uno.ogg").write_bytes(b"1")
        (self.origen / "rock" / "dos.OGG").write_bytes(b"2")
        (self.origen / "portada.jpg").write_bytes(b"x")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        self.assertEqual(sorted(p.nombre for p in plan), ["dos.OGG", "uno.ogg"])
        self.assertTrue(all(p.estado == "nuevo" and not p.convertir for p in plan))

    def test_un_archivo_igual_ya_instalado_se_salta(self):
        self.musica.mkdir(parents=True)
        (self.musica / "tema.ogg").write_bytes(b"igual")
        (self.origen / "otro-nombre.ogg").write_bytes(b"igual")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        self.assertEqual([(p.nombre, p.estado) for p in plan], [("tema.ogg", "igual")])

    def test_un_nombre_repetido_con_otro_contenido_se_renombra(self):
        self.musica.mkdir(parents=True)
        (self.musica / "tema.ogg").write_bytes(b"viejo")
        (self.origen / "tema.ogg").write_bytes(b"nuevo")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        self.assertEqual([(p.nombre, p.estado) for p in plan], [("tema (2).ogg", "renombrado")])

    def test_dos_archivos_del_origen_con_el_mismo_nombre_no_chocan(self):
        (self.origen / "a").mkdir()
        (self.origen / "b").mkdir()
        (self.origen / "a" / "tema.ogg").write_bytes(b"1")
        (self.origen / "b" / "tema.ogg").write_bytes(b"2")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        self.assertEqual(sorted(p.nombre for p in plan), ["tema (2).ogg", "tema.ogg"])

    def test_dos_archivos_iguales_del_origen_se_copian_una_vez(self):
        (self.origen / "a.ogg").write_bytes(b"1")
        (self.origen / "b.ogg").write_bytes(b"1")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        self.assertEqual([p.estado for p in plan].count("nuevo"), 1)

    def test_acepta_archivos_sueltos(self):
        archivo = self.origen / "intro.mp4"
        archivo.write_bytes(mp4(3000))
        plan = planear_importacion(self.raiz, VIDEO, [archivo])
        self.assertEqual([(p.nombre, p.duracion) for p in plan], [("intro.mp4", 3000)])

    @unittest.skipUnless(EN_WINDOWS, "las uniones son de Windows")
    def test_no_recorre_uniones_de_windows(self):
        import subprocess
        real = self.origen.parent / "real"
        real.mkdir()
        (real / "oculta.ogg").write_bytes(b"1")
        subprocess.run(["cmd", "/c", "mklink", "/J", str(self.origen / "union"), str(real)],
                       check=True, capture_output=True)
        self.assertEqual(planear_importacion(self.raiz, MUSICA, [self.origen]), [])

    # Copia

    def test_importa_y_no_pisa_nada(self):
        self.musica.mkdir(parents=True)
        (self.musica / "tema.ogg").write_bytes(b"viejo")
        (self.origen / "tema.ogg").write_bytes(b"nuevo")
        (self.origen / "otra.ogg").write_bytes(b"otra")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        copiados, iguales, errores = importar(self.raiz, MUSICA, plan, self.avance)
        self.assertEqual((copiados, iguales, errores), (2, 0, []))
        self.assertEqual((self.musica / "tema.ogg").read_bytes(), b"viejo")
        self.assertEqual((self.musica / "tema (2).ogg").read_bytes(), b"nuevo")
        self.assertEqual((self.musica / "otra.ogg").read_bytes(), b"otra")

    def test_importar_se_puede_detener(self):
        for numero in range(3):
            (self.origen / f"{numero}.ogg").write_bytes(b"x" * (numero + 1))
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        copiados, _, _ = importar(self.raiz, MUSICA, plan, self.avance, detener=lambda: True)
        self.assertEqual(copiados, 0)

    def test_un_error_se_anota_y_la_copia_sigue(self):
        (self.origen / "a.ogg").write_bytes(b"a")
        (self.origen / "b.ogg").write_bytes(b"b")
        plan = planear_importacion(self.raiz, MUSICA, [self.origen])
        (self.origen / "a.ogg").unlink()
        copiados, _, errores = importar(self.raiz, MUSICA, plan, self.avance)
        self.assertEqual(copiados, 1)
        self.assertEqual(len(errores), 1)

    # Cambios en retrobat.ini (usa la API de Windows)

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_usar_intro_ajusta_la_duracion(self):
        self.videos.mkdir(parents=True)
        (self.videos / "larga.mp4").write_bytes(mp4(14200))
        self.escribir_ini("[SplashScreen]\nEnableIntro=0\nVideoDuration=6500\n[Otro]\nClave=1\n")
        usar_intro(self.raiz, "larga.mp4")
        intro = leer_intro(self.raiz)
        self.assertEqual((intro.activa, intro.aleatoria, intro.archivo, intro.duracion),
                         (True, False, "larga.mp4", 14200))
        self.assertIn("Clave=1", (self.raiz / "retrobat.ini").read_text(encoding="utf-16"))

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_usar_intro_sin_duracion_legible_deja_la_predeterminada(self):
        self.videos.mkdir(parents=True)
        (self.videos / "rara.mp4").write_bytes(b"sin cabecera")
        usar_intro(self.raiz, "rara.mp4")
        self.assertEqual(leer_intro(self.raiz).duracion, 6500)

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_intro_al_azar_usa_la_duracion_mas_larga(self):
        self.videos.mkdir(parents=True)
        (self.videos / "a.mp4").write_bytes(mp4(4000))
        (self.videos / "b.mp4").write_bytes(mp4(11000))
        intro_al_azar(self.raiz)
        intro = leer_intro(self.raiz)
        self.assertEqual((intro.activa, intro.aleatoria, intro.duracion), (True, True, 11000))

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_sin_intro_apaga_la_intro(self):
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFileName=a.mp4\n")
        sin_intro(self.raiz)
        self.assertFalse(leer_intro(self.raiz).activa)

    def test_usar_una_intro_que_no_esta_instalada_falla(self):
        with self.assertRaises(ValueError):
            usar_intro(self.raiz, "no-existe.mp4")

    def test_no_acepta_nombres_con_rutas(self):
        self.videos.mkdir(parents=True)
        with self.assertRaises(ValueError):
            usar_intro(self.raiz, "..\\retrobat.exe")

    # Retiro con respaldo

    def test_retirar_mueve_a_respaldo(self):
        self.musica.mkdir(parents=True)
        (self.musica / "tema.ogg").write_bytes(b"1")
        respaldo = retirar(self.raiz, MUSICA, "tema.ogg")
        self.assertFalse((self.musica / "tema.ogg").exists())
        self.assertEqual(respaldo.read_bytes(), b"1")
        self.assertIn("tecnotics-gestor", respaldo.parts)

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_retirar_la_intro_activa_apaga_la_intro(self):
        self.videos.mkdir(parents=True)
        (self.videos / "a.mp4").write_bytes(mp4(4000))
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFilePath=default\nFileName=a.mp4\nRandomVideo=0\n")
        retirar(self.raiz, VIDEO, "a.mp4")
        self.assertFalse(leer_intro(self.raiz).activa)

    @unittest.skipUnless(EN_WINDOWS, "retrobat.ini se edita con la API de Windows")
    def test_retirar_el_ultimo_video_al_azar_apaga_la_intro(self):
        self.videos.mkdir(parents=True)
        (self.videos / "a.mp4").write_bytes(mp4(4000))
        self.escribir_ini("[SplashScreen]\nEnableIntro=1\nFilePath=default\nRandomVideo=1\n")
        retirar(self.raiz, VIDEO, "a.mp4")
        self.assertFalse(leer_intro(self.raiz).activa)

    @unittest.skipUnless(EN_WINDOWS, "las uniones son de Windows")
    def test_rechaza_una_carpeta_de_musica_que_es_union(self):
        import subprocess
        real = self.origen.parent / "fuera"
        real.mkdir()
        self.config.mkdir(parents=True)
        subprocess.run(["cmd", "/c", "mklink", "/J", str(self.musica), str(real)],
                       check=True, capture_output=True)
        with self.assertRaises(ValueError):
            listar(self.raiz, MUSICA)


class ConversionTest(unittest.TestCase):
    """La música que no es OGG se convierte a OGG al pasarla a RetroBat."""

    def setUp(self):
        import soundfile
        self.sf = soundfile
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name).resolve()
        self.raiz = base / "RetroBat"
        self.raiz.mkdir()
        (self.raiz / "retrobat.exe").touch()
        self.musica = self.raiz / "emulationstation" / ".emulationstation" / "music"
        self.origen = base / "origen"
        self.origen.mkdir()

    def audio(self, nombre, segundos=1.0, frecuencia=440, **formato):
        import numpy
        muestras = numpy.arange(int(44100 * segundos)) / 44100
        onda = 0.3 * numpy.sin(2 * numpy.pi * frecuencia * muestras)
        ruta = self.origen / nombre
        self.sf.write(ruta, numpy.column_stack([onda, onda]), 44100, **formato)
        return ruta

    def importar_todo(self, ffmpeg=None):
        plan = planear_importacion(self.raiz, MUSICA, [self.origen], ffmpeg=ffmpeg)
        return plan, importar(self.raiz, MUSICA, plan, lambda *_: None, ffmpeg=ffmpeg)

    def test_mp3_wav_y_flac_quedan_en_ogg(self):
        self.audio("menu.mp3", format="MP3")
        self.audio("pelea.wav")
        self.audio("carrera.flac")
        plan, (copiados, _, errores) = self.importar_todo()
        self.assertEqual(sorted(p.nombre for p in plan), ["carrera.ogg", "menu.ogg", "pelea.ogg"])
        self.assertTrue(all(p.convertir for p in plan))
        self.assertEqual((copiados, errores), (3, []))
        for nombre in ("carrera.ogg", "menu.ogg", "pelea.ogg"):
            info = self.sf.info(self.musica / nombre)
            self.assertEqual((info.format, info.subtype, info.channels), ("OGG", "VORBIS", 2))
            self.assertAlmostEqual(info.duration, 1.0, delta=0.1)
        self.assertEqual(sorted(p.name for p in self.musica.iterdir()), ["carrera.ogg", "menu.ogg", "pelea.ogg"])

    def test_no_convierte_dos_veces_la_misma_cancion(self):
        self.audio("menu.mp3", format="MP3")
        self.importar_todo()
        plan, (copiados, iguales, _) = self.importar_todo()
        self.assertEqual([(p.nombre, p.estado) for p in plan], [("menu.ogg", "igual")])
        self.assertEqual((copiados, iguales), (0, 1))

    def test_si_se_quito_la_cancion_convertida_se_vuelve_a_convertir(self):
        self.audio("menu.mp3", format="MP3")
        self.importar_todo()
        (self.musica / "menu.ogg").unlink()
        plan, _ = self.importar_todo()
        self.assertEqual(plan[0].estado, "nuevo")

    def test_nombre_ogg_ocupado_se_renombra(self):
        self.musica.mkdir(parents=True)
        (self.musica / "menu.ogg").write_bytes(b"otra cancion")
        self.audio("menu.wav")
        plan, _ = self.importar_todo()
        self.assertEqual([(p.nombre, p.estado) for p in plan], [("menu (2).ogg", "renombrado")])
        self.assertEqual((self.musica / "menu.ogg").read_bytes(), b"otra cancion")

    def test_m4a_sin_ffmpeg_queda_pendiente(self):
        (self.origen / "tema.m4a").write_bytes(b"aac")
        plan, (copiados, _, errores) = self.importar_todo(ffmpeg=None)
        self.assertEqual(plan[0].estado, "sin_complemento")
        self.assertEqual((copiados, errores), (0, []))

    def test_archivo_danado_se_anota_y_no_deja_restos(self):
        (self.origen / "roto.mp3").write_bytes(b"esto no es audio")
        self.audio("bien.wav")
        _, (copiados, _, errores) = self.importar_todo()
        self.assertEqual(copiados, 1)
        self.assertEqual(len(errores), 1)
        self.assertEqual(sorted(p.name for p in self.musica.iterdir()), ["bien.ogg"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "requiere FFmpeg en este PC")
    def test_m4a_con_ffmpeg_queda_en_ogg(self):
        import subprocess
        wav = self.audio("base.wav")
        subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-i", str(wav), str(self.origen / "tema.m4a")],
                       check=True)
        wav.unlink()
        _, (copiados, _, errores) = self.importar_todo(ffmpeg=Path(shutil.which("ffmpeg")))
        self.assertEqual((copiados, errores), (1, []))
        self.assertEqual(self.sf.info(self.musica / "tema.ogg").subtype, "VORBIS")


if __name__ == "__main__":
    unittest.main()
