"""Complementos que el Gestor instala por su cuenta (hoy: FFmpeg para convertir audio).

Con internet se descarga la versión oficial más nueva; sin internet se instala la
copia que viene dentro del ejecutable. Ambas se comprueban con su SHA-256.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlparse
from urllib.request import Request

# Copia incluida en el portable (compilar_portable.py la descarga y comprueba).
FFMPEG_INCLUIDO = "ffmpeg-9.1-essentials_build.7z"
FFMPEG_INCLUIDO_SHA256 = "835b9a733445ba7a56a37a26cf7bde84e2f3ce7da2a8ec984276bb2abb1b922c"
FFMPEG_INCLUIDO_URL = f"https://github.com/GyanD/codexffmpeg/releases/download/9.1/{FFMPEG_INCLUIDO}"
API_FFMPEG = "https://api.github.com/repos/GyanD/codexffmpeg/releases/latest"
LIMITE_DESCARGA = 300_000_000
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def carpeta_complementos():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Tecnotics" / "Gestor" / "complementos"


def ruta_ffmpeg(carpeta=None):
    """Ruta de ffmpeg.exe si el complemento está instalado; si no, None."""
    ejecutable = Path(carpeta or carpeta_complementos()) / "ffmpeg" / "ffmpeg.exe"
    return ejecutable if ejecutable.is_file() else None


def paquete_incluido():
    if getattr(sys, "frozen", False):
        paquete = Path(sys._MEIPASS) / "complementos" / FFMPEG_INCLUIDO
        return paquete if paquete.is_file() else None
    return None


def comprobar_ffmpeg(ejecutable):
    proceso = subprocess.run([str(ejecutable), "-hide_banner", "-version"], stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=30, creationflags=SIN_VENTANA)
    if proceso.returncode or b"ffmpeg version" not in proceso.stdout:
        raise ValueError("El complemento FFmpeg no responde.")


def _abrir_internet(url, timeout):
    from gestor_teknoparrot_instalacion import abrir_https
    from gestor_version import VERSION
    return abrir_https(Request(url, headers={"User-Agent": f"Gestor-Arcade-Tecnoticis/{VERSION}"}),
                       timeout=timeout)


def _sha256(archivo):
    resumen = hashlib.sha256()
    with open(archivo, "rb") as entrada:
        for bloque in iter(lambda: entrada.read(1024 * 1024), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def _buscar_descarga(abrir):
    with abrir(API_FFMPEG, 15) as respuesta:
        datos = json.loads(respuesta.read(2_000_000))
    for activo in datos.get("assets", ()):
        nombre = activo.get("name", "")
        if not re.fullmatch(r"ffmpeg-[\w.]+-essentials_build\.7z", nombre):
            continue
        url = activo.get("browser_download_url", "")
        partes = urlparse(url)
        digest = activo.get("digest") or ""
        if (partes.scheme != "https" or partes.hostname != "github.com"
                or not partes.path.startswith("/GyanD/codexffmpeg/releases/download/")):
            raise ValueError("La descarga de FFmpeg no viene del sitio oficial.")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise ValueError("La publicación de FFmpeg no trae su suma de verificación.")
        if not 0 < int(activo.get("size", 0)) <= LIMITE_DESCARGA:
            raise ValueError("El tamaño de FFmpeg es inesperado.")
        return url, digest.split(":", 1)[1]
    raise ValueError("No se encontró el paquete de FFmpeg para Windows.")


def _descargar(abrir, url, sha, destino, informar):
    resumen, hecho = hashlib.sha256(), 0
    with abrir(url, 60) as respuesta, open(destino, "wb") as salida:
        while bloque := respuesta.read(1024 * 1024):
            hecho += len(bloque)
            if hecho > LIMITE_DESCARGA:
                raise ValueError("La descarga de FFmpeg es más grande de lo esperado.")
            resumen.update(bloque)
            salida.write(bloque)
            informar(hecho)
    if resumen.hexdigest() != sha:
        raise ValueError("La descarga de FFmpeg no coincide con su suma de verificación.")


def _extraer(paquete, carpeta, comprobar):
    from gestor_teknoparrot_archivos import ejecutar_7zip
    carpeta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=carpeta) as temporal:
        nuevo = Path(temporal) / "ffmpeg"
        ejecutar_7zip("e", "-y", "-bd", "-r", f"-o{nuevo}", "--", str(paquete), "ffmpeg.exe", "LICENSE")
        if not (nuevo / "ffmpeg.exe").is_file():
            raise ValueError("El paquete de FFmpeg no contiene ffmpeg.exe.")
        comprobar(nuevo / "ffmpeg.exe")
        destino = carpeta / "ffmpeg"
        if destino.exists():
            anterior = Path(temporal) / "anterior"
            destino.rename(anterior)
        nuevo.rename(destino)


def instalar_ffmpeg(carpeta=None, *, abrir=None, incluido="auto", sha_incluido=FFMPEG_INCLUIDO_SHA256,
                    comprobar=comprobar_ffmpeg, informar=lambda *_: None):
    """Deja FFmpeg listo. Devuelve «instalado», «internet» o «incluido».

    Primero intenta descargar la versión oficial; si no hay internet o algo no
    cuadra, usa la copia que trae el ejecutable.
    """
    carpeta = Path(carpeta or carpeta_complementos())
    actual = ruta_ffmpeg(carpeta)
    if actual is not None:
        try:
            comprobar(actual)
            return "instalado"
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    abrir = abrir or _abrir_internet
    incluido = paquete_incluido() if incluido == "auto" else incluido
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        informar("Buscando FFmpeg en internet…")
        url, sha = _buscar_descarga(abrir)
        with tempfile.TemporaryDirectory(dir=carpeta) as temporal:
            paquete = Path(temporal) / "ffmpeg.7z"
            _descargar(abrir, url, sha, paquete,
                       lambda hecho: informar(f"Descargando FFmpeg… {hecho / 1e6:.0f} MB"))
            informar("Instalando FFmpeg…")
            _extraer(paquete, carpeta, comprobar)
        return "internet"
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        motivo = error
    if incluido is None:
        raise ValueError(f"No se pudo descargar FFmpeg y este Gestor no trae una copia: {motivo}")
    informar("Instalando FFmpeg desde el Gestor…")
    if _sha256(incluido) != sha_incluido:
        raise ValueError("La copia de FFmpeg incluida en el Gestor está dañada.")
    _extraer(incluido, carpeta, comprobar)
    return "incluido"

