"""Intros (videos de arranque) y música del menú de RetroBat."""
import configparser
from dataclasses import dataclass
import filecmp
import hashlib
import json
import subprocess
from pathlib import Path
import stat
import struct
import tempfile

import gestor_complementos
from gestor_core import copiar_archivo, editar_ini, nombre_seguro, publicar
from gestor_temas import _carpeta_local, _enlace

VIDEO = "video"
MUSICA = "music"
EXTENSIONES = {VIDEO: frozenset({".mp4"}), MUSICA: frozenset({".mp3", ".ogg", ".wav", ".flac"})}
# Al importar música, todo lo que no es OGG se convierte a OGG Vorbis.
CONVIERTE_SOUNDFILE = frozenset({".mp3", ".wav", ".flac", ".aif", ".aiff"})
CONVIERTE_FFMPEG = frozenset({".m4a", ".aac", ".wma", ".opus", ".webm"})
IMPORTABLES = {VIDEO: EXTENSIONES[VIDEO],
               MUSICA: frozenset({".ogg"}) | CONVIERTE_SOUNDFILE | CONVIERTE_FFMPEG}
CALIDAD_OGG = 0.3  # compression_level de libsndfile: 0 = máxima calidad, 1 = mínima
DURACION_PREDETERMINADA = 6500  # milisegundos, valor de RetroBat
SECCION = "SplashScreen"


@dataclass(frozen=True)
class Medio:
    nombre: str
    tamano: int
    duracion: int | None
    activo: bool


@dataclass(frozen=True)
class Intro:
    activa: bool
    aleatoria: bool
    archivo: str
    duracion: int
    carpeta: str

    @property
    def carpeta_propia(self):
        """True si RetroBat toma los videos de su carpeta habitual."""
        return self.carpeta.strip().casefold() in {"", "default"}


@dataclass(frozen=True)
class Elemento:
    origen: Path
    nombre: str
    estado: str  # «nuevo», «renombrado», «igual» (ya instalado) o «sin_complemento» (falta FFmpeg)
    tamano: int
    duracion: int | None
    convertir: bool = False
    huella: str | None = None


def _tipo(tipo):
    if tipo not in EXTENSIONES:
        raise ValueError(f"Tipo de medio desconocido: {tipo}")
    return tipo


def carpeta(raiz, tipo):
    return _carpeta_local(raiz, "emulationstation", ".emulationstation", _tipo(tipo))


# Duración de un MP4 sin programas externos: se lee la caja «mvhd» dentro de «moov».

def _cajas(archivo, inicio, fin):
    posicion = inicio
    while posicion + 8 <= fin:
        archivo.seek(posicion)
        cabecera = archivo.read(8)
        if len(cabecera) < 8:
            return
        tamano, tipo = struct.unpack(">I4s", cabecera)
        contenido = posicion + 8
        if tamano == 1:
            extendido = archivo.read(8)
            if len(extendido) < 8:
                return
            tamano = struct.unpack(">Q", extendido)[0]
            contenido += 8
        elif tamano == 0:
            tamano = fin - posicion
        if tamano < contenido - posicion or posicion + tamano > fin:
            return
        yield tipo, contenido, posicion + tamano
        posicion += tamano


def duracion_mp4(ruta):
    """Duración en milisegundos, o None si el archivo no la declara."""
    try:
        with open(ruta, "rb") as archivo:
            fin = archivo.seek(0, 2)
            for tipo, inicio, final in _cajas(archivo, 0, fin):
                if tipo != b"moov":
                    continue
                for interno, contenido, _ in _cajas(archivo, inicio, final):
                    if interno != b"mvhd":
                        continue
                    archivo.seek(contenido)
                    version = archivo.read(1)
                    if version == b"\x00":
                        datos = archivo.read(19)
                        if len(datos) < 19:
                            return None
                        escala, duracion = struct.unpack(">3x8xII", datos)
                    elif version == b"\x01":
                        datos = archivo.read(31)
                        if len(datos) < 31:
                            return None
                        escala, duracion = struct.unpack(">3x16xIQ", datos)
                    else:
                        return None
                    if not escala or duracion in {0, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF}:
                        return None
                    return round(duracion * 1000 / escala)
    except OSError:
        return None
    return None


# Lectura de retrobat.ini (puede venir en UTF-16 o UTF-8).

def _leer_ini(raiz, seccion_buscada=SECCION):
    ini = Path(raiz) / "retrobat.ini"
    try:
        datos = ini.read_bytes()
    except FileNotFoundError:
        return {}
    if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        texto = datos.decode("utf-16")
    else:
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", errors="replace")
    lector = configparser.ConfigParser(interpolation=None, strict=False, comment_prefixes=(";", "#"),
                                       inline_comment_prefixes=None)
    lector.optionxform = str
    try:
        lector.read_string(texto)
    except configparser.Error:
        return {}
    for seccion in lector.sections():
        if seccion.casefold() == seccion_buscada.casefold():
            return {clave.casefold(): valor.strip() for clave, valor in lector[seccion].items()}
    return {}


def leer_intro(raiz):
    valores = _leer_ini(raiz)
    try:
        duracion = int(valores.get("videoduration", DURACION_PREDETERMINADA))
    except ValueError:
        duracion = DURACION_PREDETERMINADA
    return Intro(
        activa=valores.get("enableintro", "0") == "1",
        aleatoria=valores.get("randomvideo", "0") == "1",
        archivo=valores.get("filename", ""),
        duracion=duracion,
        carpeta=valores.get("filepath", "default"),
    )


def _archivos(carpeta_medios, tipo):
    if not carpeta_medios.is_dir():
        return []
    salida = []
    for ruta in carpeta_medios.iterdir():
        estado = ruta.lstat()
        if (stat.S_ISREG(estado.st_mode) and not _enlace(estado)
                and ruta.suffix.casefold() in EXTENSIONES[tipo] and not ruta.name.startswith(".")):
            salida.append((ruta, estado.st_size))
    return sorted(salida, key=lambda par: par[0].name.casefold())


def listar(raiz, tipo):
    carpeta_medios = carpeta(raiz, tipo)
    intro = leer_intro(raiz) if tipo == VIDEO else None
    medios = []
    for ruta, tamano in _archivos(carpeta_medios, tipo):
        activo = False
        if intro is not None and intro.activa and intro.carpeta_propia:
            activo = intro.aleatoria or ruta.name.casefold() == intro.archivo.casefold()
        medios.append(Medio(ruta.name, tamano, duracion_mp4(ruta) if tipo == VIDEO else None, activo))
    return tuple(medios)


# Importación desde carpetas o archivos sueltos.

def _recorrer(ruta, tipo):
    estado = ruta.lstat()
    if _enlace(estado):
        return
    if stat.S_ISDIR(estado.st_mode):
        for hijo in sorted(ruta.iterdir(), key=lambda r: r.name.casefold()):
            if not hijo.name.startswith("."):
                yield from _recorrer(hijo, tipo)
    elif stat.S_ISREG(estado.st_mode) and ruta.suffix.casefold() in IMPORTABLES[tipo]:
        yield ruta, estado.st_size


def _nombre_libre(nombre, ocupados):
    base, extension = Path(nombre).stem, Path(nombre).suffix
    candidato, numero = nombre, 1
    while candidato.casefold() in ocupados:
        numero += 1
        candidato = f"{base} ({numero}){extension}"
    return candidato


def _huella(ruta):
    resumen = hashlib.sha256()
    with open(ruta, "rb") as entrada:
        for bloque in iter(lambda: entrada.read(1024 * 1024), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def _registro(raiz):
    """Canciones ya convertidas: huella del original -> nombre del OGG en RetroBat."""
    return _carpeta_local(raiz, "user", "tecnotics-gestor") / "musica-convertida.json"


def _leer_registro(raiz):
    try:
        datos = json.loads(_registro(raiz).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict):
        return {}
    return {clave: valor for clave, valor in datos.items() if isinstance(valor, str)}


def _guardar_registro(raiz, registro):
    archivo = _registro(raiz)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    temporal = archivo.with_suffix(".tmp")
    temporal.write_text(json.dumps(registro, indent=1, sort_keys=True), encoding="utf-8")
    temporal.replace(archivo)


def _ffmpeg(ffmpeg):
    return gestor_complementos.ruta_ffmpeg() if ffmpeg == "auto" else ffmpeg


def planear_importacion(raiz, tipo, origenes, ffmpeg="auto"):
    """Qué se copiaría (o convertiría a OGG) desde las carpetas o archivos elegidos, sin tocar nada."""
    ffmpeg = _ffmpeg(ffmpeg)
    instalados = [(ruta, tamano) for ruta, tamano in _archivos(carpeta(raiz, tipo), tipo)]
    ocupados = {ruta.name.casefold() for ruta, _ in instalados}
    por_tamano = {}
    for ruta, tamano in instalados:
        por_tamano.setdefault(tamano, []).append((ruta, ruta.name))
    registro = _leer_registro(raiz) if tipo == MUSICA else {}
    convertidas = {}  # huella -> nombre, para no convertir dos veces lo mismo en esta importación
    plan = []
    vistos = set()
    for origen in map(Path, origenes):
        for ruta, tamano in _recorrer(origen, tipo):
            clave = str(ruta.resolve()).casefold()
            if clave in vistos:
                continue
            vistos.add(clave)
            nombre_seguro(ruta.name)
            extension = ruta.suffix.casefold()
            if tipo == MUSICA and extension != ".ogg":
                huella = _huella(ruta)
                previo = convertidas.get(huella) or registro.get(huella)
                if previo and previo.casefold() in ocupados:
                    plan.append(Elemento(ruta, previo, "igual", tamano, None, True, huella))
                    continue
                if extension in CONVIERTE_FFMPEG and ffmpeg is None:
                    plan.append(Elemento(ruta, ruta.stem + ".ogg", "sin_complemento", tamano, None, True, huella))
                    continue
                deseado = ruta.stem + ".ogg"
                nombre = _nombre_libre(deseado, ocupados)
                ocupados.add(nombre.casefold())
                convertidas[huella] = nombre
                estado = "nuevo" if nombre == deseado else "renombrado"
                plan.append(Elemento(ruta, nombre, estado, tamano, None, True, huella))
                continue
            duracion = duracion_mp4(ruta) if tipo == VIDEO else None
            igual = next((nombre for otra, nombre in por_tamano.get(tamano, ())
                          if filecmp.cmp(ruta, otra, shallow=False)), None)
            if igual is not None:
                plan.append(Elemento(ruta, igual, "igual", tamano, duracion))
                continue
            nombre = _nombre_libre(ruta.name, ocupados)
            ocupados.add(nombre.casefold())
            por_tamano.setdefault(tamano, []).append((ruta, nombre))
            estado = "nuevo" if nombre == ruta.name else "renombrado"
            plan.append(Elemento(ruta, nombre, estado, tamano, duracion))
    return plan


def _con_soundfile(origen, destino, avanzar, tamano):
    import soundfile
    with soundfile.SoundFile(origen) as entrada:
        cuadros = max(entrada.frames, 1)
        avisado = 0
        with soundfile.SoundFile(destino, "w", samplerate=entrada.samplerate, channels=entrada.channels,
                                 format="OGG", subtype="VORBIS", compression_level=CALIDAD_OGG) as salida:
            for bloque in entrada.blocks(65536):
                salida.write(bloque)
                leidos = min(tamano, round(entrada.tell() * tamano / cuadros))
                avanzar(leidos - avisado)
                avisado = leidos
        avanzar(tamano - avisado)


def _con_ffmpeg(ffmpeg, origen, destino, avanzar, tamano):
    proceso = subprocess.run(
        [str(ffmpeg), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(origen),
         "-vn", "-map", "0:a:0", "-c:a", "libvorbis", "-q:a", "6", "-f", "ogg", str(destino)],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=1800,
        creationflags=gestor_complementos.SIN_VENTANA)
    if proceso.returncode:
        detalle = proceso.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ValueError("FFmpeg no pudo convertirlo" + (f": {detalle[-1]}" if detalle else "."))
    avanzar(tamano)


def convertir_a_ogg(origen, destino, avanzar, tamano, ffmpeg=None):
    """Convierte un audio a OGG Vorbis. Usa libsndfile (incluido) y, si hace falta, FFmpeg."""
    origen = Path(origen)
    if origen.suffix.casefold() in CONVIERTE_SOUNDFILE:
        try:
            _con_soundfile(origen, destino, avanzar, tamano)
            return
        except (RuntimeError, OSError, ValueError) as error:  # LibsndfileError hereda de RuntimeError
            Path(destino).unlink(missing_ok=True)
            if ffmpeg is None:
                raise ValueError(f"no se pudo leer el audio ({error})") from error
    if ffmpeg is None:
        raise ValueError("necesita el complemento FFmpeg")
    _con_ffmpeg(ffmpeg, origen, destino, avanzar, tamano)


def importar(raiz, tipo, plan, informar, detener=None, ffmpeg="auto"):
    """Copia (o convierte a OGG) lo nuevo del plan. Nunca reemplaza un archivo; un error no detiene el resto."""
    ffmpeg = _ffmpeg(ffmpeg)
    destino = carpeta(raiz, tipo)
    destino.mkdir(parents=True, exist_ok=True)
    pendientes = [elemento for elemento in plan if elemento.estado in {"nuevo", "renombrado"}]
    iguales = sum(elemento.estado == "igual" for elemento in plan)
    registro = _leer_registro(raiz) if any(elemento.convertir for elemento in pendientes) else None
    total = sum(elemento.tamano for elemento in pendientes) + 1
    hecho, copiados, errores = 0, 0, []
    for elemento in pendientes:
        if detener is not None and detener():
            break
        fase = f"{'Convirtiendo' if elemento.convertir else 'Copiando'} {elemento.nombre}…"
        informar(hecho, total, fase)

        def avanzar(cantidad, fase=fase):
            nonlocal hecho
            hecho += cantidad
            informar(min(hecho, total - 1), total, fase)

        salida = destino / elemento.nombre
        try:
            if salida.exists() or salida.is_symlink():
                raise FileExistsError(f"ya existe {salida.name}")
            with tempfile.TemporaryDirectory(dir=destino) as temporal:
                nuevo = Path(temporal) / elemento.nombre
                if elemento.convertir:
                    convertir_a_ogg(elemento.origen, nuevo, avanzar, elemento.tamano, ffmpeg)
                else:
                    copiar_archivo(elemento.origen, nuevo, avanzar)
                publicar(nuevo, salida)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            errores.append(f"{elemento.origen}: {error}")
        else:
            copiados += 1
            if registro is not None and elemento.huella:
                registro[elemento.huella] = elemento.nombre
    if registro is not None:
        _guardar_registro(raiz, registro)
    informar(total, total, "Copia terminada")
    return copiados, iguales, errores


# Cambios de la intro en retrobat.ini.

def _instalado(raiz, tipo, nombre):
    if Path(nombre).name != nombre:
        raise ValueError(f"Nombre no válido: {nombre}")
    nombre_seguro(nombre)
    ruta = carpeta(raiz, tipo) / nombre
    try:
        estado = ruta.lstat()
    except FileNotFoundError:
        estado = None
    if estado is None or _enlace(estado) or not stat.S_ISREG(estado.st_mode):
        raise ValueError(f"No está instalado: {nombre}")
    return ruta


def usar_intro(raiz, nombre):
    ruta = _instalado(raiz, VIDEO, nombre)
    duracion = duracion_mp4(ruta) or DURACION_PREDETERMINADA
    editar_ini(Path(raiz), SECCION, {"EnableIntro": "1", "RandomVideo": "0", "FilePath": "default",
                                     "FileName": ruta.name, "VideoDuration": str(duracion)})
    return duracion


def intro_al_azar(raiz):
    videos = listar(raiz, VIDEO)
    if not videos:
        raise ValueError("Primero importa al menos un video de intro.")
    duracion = max((video.duracion or DURACION_PREDETERMINADA for video in videos),
                   default=DURACION_PREDETERMINADA)
    editar_ini(Path(raiz), SECCION, {"EnableIntro": "1", "RandomVideo": "1", "FilePath": "default",
                                     "VideoDuration": str(duracion)})
    return duracion


def sin_intro(raiz):
    editar_ini(Path(raiz), SECCION, {"EnableIntro": "0"})


def retirar(raiz, tipo, nombre):
    """Mueve el archivo a un respaldo dentro de la instalación; nunca lo borra."""
    ruta = _instalado(raiz, tipo, nombre)
    respaldos = _carpeta_local(raiz, "user", "tecnotics-gestor", "medios-retirados", _tipo(tipo))
    respaldos.mkdir(parents=True, exist_ok=True)
    carpeta_respaldo = Path(tempfile.mkdtemp(dir=respaldos))
    destino = carpeta_respaldo / ruta.name
    try:
        ruta.rename(destino)
    except OSError:
        carpeta_respaldo.rmdir()
        raise
    if tipo == VIDEO:
        intro = leer_intro(raiz)
        if intro.activa and intro.carpeta_propia:
            sin_videos = not listar(raiz, VIDEO)
            if (intro.aleatoria and sin_videos) or (
                    not intro.aleatoria and intro.archivo.casefold() == ruta.name.casefold()):
                sin_intro(raiz)
    return destino
