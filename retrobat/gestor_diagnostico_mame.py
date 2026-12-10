"""Diagnóstico local de juegos MAME. La instalación y la biblioteca se usan en lectura."""
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
import time
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

from gestor_core import archivo_sistemas_retrobat
from gestor_emuladores import familia_emuladores, rutas_incluidas
from gestor_preparar import Seleccion, ajustes_retrobat, seleccion_sistema


LIMITE_SONDEO = 35
NOMBRE_DESCONOCIDO = "El emulador no reconoce el nombre del archivo (Romset is unknown)."
NOMBRE_SET = re.compile(r"[a-zA-Z0-9_+-]+")
FALTA = re.compile(r"^.*?\b([\w.+-]+)\s+NOT FOUND(?:\s+\(tried in ([^)]+)\))?", re.I)
FATAL = re.compile(r"(?:fatal error|required files are missing|romset .* is bad|unknown system|unknown option)", re.I)
ERROR_JUEGO = re.compile(r"required files are missing|romset .* is bad|unknown system|"
                         r"required (?:rom|disk) images? .*missing", re.I)


def _resultado(rom, estado, motivo, motor="", evidencia="", dependencias=()):
    # Un archivo MAME puede aportar piezas a otro aunque su propio arranque falle.
    return dict(ruta=str(rom), estado=estado, motivo=motivo, motor=motor,
                evidencia=evidencia, dependencias=list(dependencias), proteger=True)


def _comprobar_archivo(rom):
    if rom.suffix.lower() == ".zip":
        with ZipFile(rom) as archivo:
            if not archivo.infolist():
                return "El ZIP está vacío."
        return ""
    with rom.open("rb") as archivo:
        header = archivo.read(32)
        if len(header) != 32 or header[:6] != b"7z\xbc\xaf\x27\x1c":
            return "La cabecera del archivo 7z está incompleta o dañada."
        crc, offset, length, _ = struct.unpack_from("<IQQI", header, 8)
        if crc != zlib.crc32(header[12:]) or 32 + offset + length > rom.stat().st_size:
            return "El archivo 7z está truncado o tiene la cabecera dañada."
    return ""


def interpretar_libretro(codigo, registro, juego):
    """Estado, motivo, evidencia y otros sets que el núcleo indica haber buscado."""
    faltantes = []
    dependencias = set()
    for linea in registro.splitlines():
        encontrado = FALTA.match(linea)
        if encontrado and "OPTIONAL" not in linea.upper():
            faltantes.append((encontrado[1], linea.strip()))
            dependencias.update((encontrado[2] or "").lower().split())
    dependencias.discard(juego.casefold())
    if faltantes and (codigo not in (0, None) or FATAL.search(registro)):
        return ("falla", "MAME no encontró: " + ", ".join(dict.fromkeys(f[0] for f in faltantes)),
                "\n".join(dict.fromkeys(f[1] for f in faltantes))[:2400], sorted(dependencias))
    criticas = [linea.strip() for linea in registro.splitlines() if FATAL.search(linea)]
    if criticas and codigo not in (None, 0) and ERROR_JUEGO.search(registro):
        return "falla", "El núcleo probado rechazó el conjunto de archivos.", "\n".join(criticas[-5:]), []
    identidad = re.search(r"Game name:\s*" + re.escape(juego) + r"\s*$", registro, re.I | re.M)
    tiempo = re.search(r"Content ran for a total of:\s*(\d+) hours?,\s*(\d+) minutes?,\s*(\d+) seconds?", registro, re.I)
    if codigo == 0 and not criticas and identidad and tiempo and any(int(v) for v in tiempo.groups()):
        return "arranca", "El núcleo probado ejecutó el juego durante la prueba breve.", identidad[0].strip() + "\n" + tiempo[0], []
    if codigo is None:
        return "sin_probar", "La prueba agotó su tiempo sin confirmar el arranque.", "", []
    detalle = [l for l in registro.splitlines() if re.search(r"\[error\]|failed|error:", l, re.I)]
    return "sin_probar", "El emulador terminó sin confirmar el arranque.", "\n".join(detalle[-4:]), []


def _leer_final(ruta, limite=256 * 1024):
    if not ruta.is_file():
        return ""
    with ruta.open("rb") as flujo:
        flujo.seek(max(0, ruta.stat().st_size - limite))
        return flujo.read(limite).decode("utf-8", errors="replace")


def _ejecutar(comando, temporal, *, registro=None, entorno=None):
    salida = temporal / "salida.txt"
    with salida.open("wb") as archivo:
        with subprocess.Popen(comando, cwd=temporal, env=entorno, stdin=subprocess.DEVNULL,
                              stdout=archivo, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            try:
                fin = time.monotonic() + LIMITE_SONDEO
                while True:
                    try:
                        codigo = proc.wait(timeout=0.4)
                        break
                    except subprocess.TimeoutExpired:
                        if time.monotonic() >= fin:
                            codigo = None
                            break
                        if registro and FATAL.search(_leer_final(registro, 8192) + _leer_final(salida, 8192)):
                            # Algunos núcleos esperan un clic en el cuadro de error fatal.
                            codigo = 1
                            break
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
    texto = _leer_final(salida)
    if registro:
        texto += "\n" + _leer_final(registro)
    return codigo, texto


def interpretar_nucleo(codigo, registro, juego):
    """Lee el registro de RetroArch con núcleos como FinalBurn Neo o Flycast, que reciben la ruta del archivo."""
    faltan = re.findall(r"name (\S+) and CRC \S+ is required", registro)
    faltan += [m for m in re.findall(r"(?:ROM|file)\s+(\S+)\s+(?:is )?(?:missing|not found)", registro, re.I)]
    errores = [l.strip() for l in registro.splitlines() if re.search(r"\[libretro ERROR\]|Failed to load|failed to load", l)]
    tiempo = re.search(r"Content ran for a total of:\s*(\d+) hours?,\s*(\d+) minutes?,\s*(\d+) seconds?", registro, re.I)
    corrio = bool(tiempo and any(int(v) for v in tiempo.groups()))
    if faltan:
        return ("falla", "Faltan archivos del juego: " + ", ".join(dict.fromkeys(faltan)),
                "\n".join(errores[-12:])[:2400], [])
    if "[FBNeo]" in registro and not re.search(r"Romset name:", registro):
        # FBNeo identifica el juego por el nombre del archivo. Si no lo conoce muestra «Romset is unknown»
        # en una pantalla blanca y RetroArch sigue corriendo, así que el tiempo de ejecución no prueba nada.
        return "falla", NOMBRE_DESCONOCIDO, "\n".join(errores[-6:]), []
    if "[FBNeo]" in registro and not re.search(r"Driver successfully started", registro):
        return "falla", "FinalBurn Neo no pudo iniciar el juego.", "\n".join(errores[-6:])[:2400], []
    if re.search(r"Romset is unknown|unknown romset|not supported by this core", registro, re.I):
        return "falla", "El emulador no reconoce este juego (nombre o versión distinta).", "\n".join(errores[-6:]), []
    if codigo == 0 and corrio and not errores:
        return "arranca", "El emulador abrió y ejecutó el juego durante la prueba breve.", tiempo[0], []
    if codigo == 0 and corrio and re.search(r"Driver successfully started", registro):
        return "arranca", "El emulador abrió y ejecutó el juego durante la prueba breve.", tiempo[0], []
    if codigo is None:
        return "sin_probar", "La prueba agotó su tiempo sin confirmar el arranque.", "", []
    if errores or codigo not in (0, None):
        return "falla", "El emulador no pudo abrir el juego.", "\n".join(errores[-6:])[:2400], []
    return "sin_probar", "El emulador terminó sin confirmar el arranque.", "", []


def _probar_libretro(raiz, rom, ejecutable, nucleo, temporal, *, ruta_completa=False):
    # RetroArch puede escribir junto al ejecutable y sus DLL aun con --config.
    # La copia temporal arranca con sus propios directorios; las dependencias
    # de Windows del frontend se resuelven desde la instalación por PATH.
    frontend = temporal / ejecutable.name
    shutil.copyfile(ejecutable, frontend)
    env = dict(os.environ)
    env["PATH"] = str(ejecutable.parent) + os.pathsep + env.get("PATH", "")
    cfg = temporal / "prueba.cfg"
    registro = temporal / "retroarch.log"
    opciones = {
        "config_save_on_exit": "false", "config_save_core_options": "false",
        "config_read_on_content_load": "false", "auto_overrides_enable": "false",
        "auto_remaps_enable": "false", "history_list_enable": "false",
        "content_runtime_log": "false", "content_runtime_log_aggregate": "false",
        "save_file_compression": "false", "video_fullscreen": "false",
        "video_driver": "gdi", "audio_driver": "null", "audio_enable": "false",
        "video_windowed_fullscreen": "false", "menu_driver": "rgui",
        "video_window_opacity": "0", "pause_nonactive": "false",
        "system_directory": raiz / "bios" if ruta_completa else temporal, "savefile_directory": temporal,
        "savestate_directory": temporal, "rgui_config_directory": temporal,
        "input_remapping_directory": temporal, "libretro_info_path": ejecutable.parent / "info",
        "playlist_directory": temporal, "core_options_path": temporal / "opciones.cfg",
    }
    cfg.write_text("\n".join(f'{k} = "{v}"' for k, v in opciones.items()), encoding="utf-8")
    # El MAME actual de RetroBat recibe este argumento como una cadena, no como un shell.
    contenido = str(rom) if ruta_completa else f'{rom.stem} -rp "{raiz / "bios"};{rom.parent}"'
    comando = [str(frontend), "-c", str(cfg), "--log-file", str(registro), "-v",
               "--max-frames", "180", "-L", str(nucleo), contenido]
    codigo, texto = _ejecutar(comando, temporal, registro=registro, entorno=env)
    return (interpretar_nucleo if ruta_completa else interpretar_libretro)(codigo, texto, rom.stem)


def _diagnosticar_standalone(raiz, rom, ejecutable, probar, temporal):
    base = [str(ejecutable), "-noreadconfig", "-rompath", f"{rom.parent};{raiz / 'bios'}"]
    codigo, texto = _ejecutar(base + ["-verifyroms", rom.stem], temporal)
    if codigo != 0:
        estado, motivo, evidencia, deps = interpretar_libretro(codigo, texto, rom.stem)
        if estado == "sin_probar" and re.search(r"romset .+ is bad|romset .+ not found|incorrect checksum", texto, re.I):
            return "falla", "MAME rechazó el conjunto de archivos.", texto[-1800:], deps
        return estado, motivo, evidencia, deps
    correcto = re.search(r"\bromset\s+" + re.escape(rom.stem) + r"\b[^\n]*\bis (?:good|best available)", texto, re.I)
    if not correcto:
        return "sin_probar", "MAME no identificó el conjunto solicitado.", texto[-1000:], []
    if not probar:
        return "verificado", "La auditoría de MAME aprobó los archivos requeridos.", correcto[0], []
    codigo, texto = _ejecutar(base + [rom.stem, "-video", "none", "-sound", "none", "-skip_gameinfo",
                                     "-nothrottle", "-seconds_to_run", "4", "-window"], temporal)
    if codigo == 0 and re.search(r"Average speed:", texto, re.I):
        return "arranca", "MAME ejecutó cuatro segundos emulados.", texto[-500:], []
    return interpretar_libretro(codigo, texto, rom.stem)


def _firma(archivo):
    try:
        info = archivo.stat()
        return info.st_mtime_ns, info.st_size
    except FileNotFoundError:
        return None


@lru_cache(maxsize=3)
def _configuracion(raiz, firma_sistemas, firma_ajustes, firma_lista):
    ajustes = ajustes_retrobat(raiz)
    predeterminado = seleccion_sistema(raiz, "mame", ajustes)
    juegos = {}
    lista = raiz / "roms/mame/gamelist.xml"
    if firma_lista:
        for _, nodo in ET.iterparse(lista, events=("end",)):
            if nodo.tag == "game":
                emulador = (nodo.findtext("emulator") or "").strip()
                nucleo = (nodo.findtext("core") or "").strip()
                if emulador or nucleo:
                    juegos[Path(nodo.findtext("path", "").replace("\\", "/")).as_posix().casefold()] = emulador, nucleo
                nodo.clear()
    return ajustes, predeterminado, juegos


def _seleccion(raiz, rom):
    biblioteca = raiz / "roms/mame"
    ajustes, seleccion, juegos = _configuracion(
        raiz, _firma(archivo_sistemas_retrobat(raiz)),
        _firma(raiz / "emulationstation/.emulationstation/es_settings.cfg"),
        _firma(biblioteca / "gamelist.xml"))
    prefijo = f'mame["{rom.name}"]'
    if ajustes.get(prefijo + ".emulator") or ajustes.get(prefijo + ".core"):
        seleccion = seleccion_sistema(raiz, "mame", ajustes, rom.name)
    nucleo = (ajustes.get(prefijo + ".core") or ajustes.get("mame.core") or "").strip()
    em_juego, core_juego = juegos.get(rom.relative_to(biblioteca).as_posix().casefold(), ("", ""))
    if em_juego.casefold() == "auto":
        em_juego = ""
    if core_juego.casefold() == "auto":
        core_juego = ""
    if em_juego or core_juego:
        em = em_juego or (seleccion.emulador if seleccion else "libretro")
        nc = core_juego or (seleccion.nucleo if seleccion and seleccion.emulador == em else "")
        seleccion = Seleccion(em, nc, "ficha de este juego")
    elif seleccion and nucleo and nucleo.casefold() != "auto" and seleccion.emulador == "libretro":
        seleccion = Seleccion(seleccion.emulador, nucleo, seleccion.origen)
    auto_zip = (rom.suffix.lower() == ".zip" and seleccion and seleccion.emulador == "libretro"
                and not core_juego and nucleo.casefold() in ("", "auto"))
    return seleccion, auto_zip


def _carpeta_motor(raiz, nombre, rutas):
    return Path(rutas.get(nombre, raiz / "emulators" / nombre)).resolve()


def _otra_copia(rom, bios):
    for carpeta in (rom.parent, bios):
        for extension in (".zip", ".7z", ""):
            ruta = carpeta / (rom.stem + extension)
            if ruta == rom or not ruta.exists():
                continue
            if ruta.is_file() or any(p.is_file() and p.suffix.lower() != ".chd" for p in ruta.iterdir()):
                return True
    return False


def diagnosticar(raiz: Path, rom: Path, *, probar: bool = False) -> dict:
    """Diagnóstico de una copia concreta; nunca elimina, mueve o repara contenido."""
    raiz = Path(raiz).resolve()
    rom = Path(rom).resolve()
    biblioteca = raiz / "roms/mame"
    if not rom.is_relative_to(biblioteca) or rom.suffix.lower() not in (".zip", ".7z"):
        return _resultado(rom, "sin_probar", "Selecciona una ROM .zip o .7z de la carpeta MAME.")
    motor = ""
    try:
        if not rom.is_file():
            return _resultado(rom, "falla", "El archivo seleccionado ya no existe.")
        error = _comprobar_archivo(rom)
        if error:
            return _resultado(rom, "falla", error)
        sel, auto_zip = _seleccion(raiz, rom)
        if not sel:
            return _resultado(rom, "sin_probar", "RetroBat no declara el emulador de este juego.")
        motor = sel.descripcion
        if auto_zip:
            motor += " (prueba directa; RetroBat puede elegir otro núcleo para este ZIP)"
        rutas = familia_emuladores(raiz)
        if not NOMBRE_SET.fullmatch(rom.stem) or ";" in str(rom.parent) or ";" in str(raiz):
            return _resultado(rom, "sin_probar", "La ruta o el nombre no permiten identificar un conjunto MAME único.", motor)
        if sel.emulador.casefold() == "libretro" and sel.nucleo == "mame":
            exe = _carpeta_motor(raiz, "retroarch", rutas) / "retroarch.exe"
            core = exe.parent / "cores/mame_libretro.dll"
            if not exe.is_file() or not core.is_file():
                return _resultado(rom, "falla", "Falta el ejecutable de RetroArch o el núcleo MAME configurado.", motor)
            if not probar:
                return _resultado(rom, "sin_probar", "Contenedor legible. El núcleo necesita la prueba de arranque para verificar las piezas.", motor)
        elif sel.emulador.casefold() in ("mame", "mame64", "groovymame"):
            destino = "mame64" if sel.emulador.casefold() == "mame" else sel.emulador.casefold()
            carpetas, nombres = rutas_incluidas()[destino]
            candidatos = (_carpeta_motor(raiz, c, rutas) / n for c in carpetas for n in nombres)
            exe = next((p for p in candidatos if p.is_file()), None)
            if exe is None:
                return _resultado(rom, "falla", "Falta el ejecutable MAME configurado.", motor)
            core = None
        else:
            return _resultado(rom, "sin_probar", "El diagnóstico de arranque aún no cubre este núcleo.", motor)
        # MAME abre un set por nombre: si hay dos candidatos en la ruta de
        # búsqueda, no se puede atribuir la prueba al archivo seleccionado.
        if _otra_copia(rom, raiz / "bios"):
            return _resultado(rom, "sin_probar", "Hay otra copia o un set descomprimido con el mismo nombre en la ruta de MAME.", motor)
        with TemporaryDirectory(prefix="tecnotics-mame-") as ubicacion:
            temporal = Path(ubicacion)
            if core is None:
                estado, motivo, evidencia, deps = _diagnosticar_standalone(raiz, rom, exe, probar, temporal)
            else:
                estado, motivo, evidencia, deps = _probar_libretro(raiz, rom, exe, core, temporal)
        if auto_zip and estado == "falla":
            motivo = "Falló en el núcleo probado. RetroBat podría elegir otro para este ZIP. " + motivo
            estado = "sin_probar"
        return _resultado(rom, estado, motivo, motor, evidencia, deps)
    except BadZipFile:
        return _resultado(rom, "falla", "El ZIP está truncado o su índice es ilegible.", motor)
    except (OSError, ValueError, ET.ParseError) as error:
        return _resultado(rom, "sin_probar", "No se pudo completar la prueba.", motor, str(error))


def diagnosticar_sistema(raiz: Path, sistema: str, rom: Path, *, probar: bool = True) -> dict:
    """Prueba el arranque de un juego arcade con el emulador que RetroBat usa para su sistema."""
    if sistema == "mame":
        return diagnosticar(raiz, rom, probar=probar)
    raiz = Path(raiz).resolve()
    rom = Path(rom).resolve()
    if not rom.is_relative_to(raiz / "roms" / sistema) or rom.suffix.lower() not in (".zip", ".7z"):
        return _resultado(rom, "sin_probar", "Selecciona un archivo .zip o .7z del sistema.")
    motor = ""
    try:
        if not rom.is_file():
            return _resultado(rom, "falla", "El archivo seleccionado ya no existe.")
        error = _comprobar_archivo(rom)
        if error:
            return _resultado(rom, "falla", error)
        sel = seleccion_sistema(raiz, sistema, ajustes_retrobat(raiz), rom.name)
        if not sel:
            return _resultado(rom, "sin_probar", "RetroBat no declara el emulador de este sistema.")
        motor = sel.descripcion
        if sel.emulador.casefold() != "libretro" or not sel.nucleo:
            return _resultado(rom, "sin_probar", f"La prueba de arranque aún no cubre {sel.emulador}.", motor)
        exe = _carpeta_motor(raiz, "retroarch", familia_emuladores(raiz)) / "retroarch.exe"
        core = exe.parent / "cores" / f"{sel.nucleo}_libretro.dll"
        if not exe.is_file() or not core.is_file():
            return _resultado(rom, "falla", f"Falta RetroArch o el núcleo {sel.nucleo} configurado.", motor)
        mame = sel.nucleo == "mame"
        if mame and (not NOMBRE_SET.fullmatch(rom.stem) or ";" in str(rom.parent) or ";" in str(raiz)):
            return _resultado(rom, "sin_probar", "La ruta o el nombre no permiten identificar un conjunto MAME único.", motor)
        with TemporaryDirectory(prefix="tecnotics-arcade-") as ubicacion:
            estado, motivo, evidencia, deps = _probar_libretro(raiz, rom, exe, core, Path(ubicacion),
                                                               ruta_completa=not mame)
        return _resultado(rom, estado, motivo, motor, evidencia, deps)
    except BadZipFile:
        return _resultado(rom, "falla", "El ZIP está truncado o su índice es ilegible.", motor)
    except (OSError, ValueError, ET.ParseError) as error:
        return _resultado(rom, "sin_probar", "No se pudo completar la prueba.", motor, str(error))
