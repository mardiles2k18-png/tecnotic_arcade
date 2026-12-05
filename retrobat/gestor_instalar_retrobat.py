"""Descarga e inicia el instalador oficial de RetroBat para Windows."""
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import Request

from gestor_firmware import abrir_emulador
from gestor_teknoparrot_instalacion import abrir_https

API = "https://api.github.com/repos/RetroBat-Official/retrobat/releases/latest"
PUBLICACIONES = "https://github.com/RetroBat-Official/retrobat/releases/download/"
MAXIMO = 4 * 1024**3
PREDETERMINADA = Path("C:/RetroBat")
CLAVE_RETROBAT = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{043F867E-BDFC-4305-AB2D-AFE933BE6AFA}_is1"


def rutas_registradas():
    if sys.platform != "win32":
        return
    import winreg

    for registro in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for vista in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(registro, CLAVE_RETROBAT, 0, winreg.KEY_READ | vista) as clave:
                    ruta, _ = winreg.QueryValueEx(clave, "InstallLocation")
            except OSError:
                continue
            if isinstance(ruta, str) and Path(ruta).is_absolute():
                yield Path(ruta)


def detectar(preferida=None):
    rutas = (Path(preferida), PREDETERMINADA) if preferida else (PREDETERMINADA,)
    for ruta in (*rutas, *rutas_registradas()):
        if (ruta / "retrobat.exe").is_file():
            return ruta
    return None


def elegir_instalador(publicacion):
    if not isinstance(publicacion, dict) or publicacion.get("draft") or publicacion.get("prerelease"):
        raise ValueError("No se encontró una publicación estable de RetroBat.")
    for activo in publicacion.get("assets", ()):
        nombre = activo.get("name", "")
        if not re.fullmatch(r"RetroBat-v\d+(?:\.\d+)+-stable-win64-setup\.exe", nombre, re.IGNORECASE):
            continue
        url = activo.get("browser_download_url")
        tamano = activo.get("size")
        digest = activo.get("digest") or ""
        etiqueta = publicacion.get("tag_name", "")
        if (not re.fullmatch(r"v?\d+(?:\.\d+)+", etiqueta, re.IGNORECASE)
                or url != PUBLICACIONES + quote(etiqueta, safe="") + "/" + nombre
                or type(tamano) is not int or not 0 < tamano <= MAXIMO
                or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest)):
            raise ValueError("No se pudo verificar el instalador oficial de RetroBat.")
        return url, digest[7:], tamano
    raise ValueError("La publicación estable de RetroBat no incluye un instalador de Windows x64.")


def consultar():
    solicitud = Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "Tecnotics-Arcade"})
    with abrir_https(solicitud, timeout=30) as respuesta:
        return elegir_instalador(json.loads(respuesta.read(2_000_000)))


def ejecutar_instalador(archivo):
    with abrir_emulador([str(archivo)], cwd=archivo.parent) as proceso:
        return proceso.wait()


def descargar_e_instalar(paquete, carpeta_temporal=None, *, informar=lambda *_: None):
    url, esperado, tamano = paquete
    with TemporaryDirectory(prefix="tecnotics-retrobat-", dir=carpeta_temporal) as carpeta:
        archivo = Path(carpeta) / "RetroBat-setup.exe"
        resumen = hashlib.sha256()
        cantidad = 0
        informar(0, tamano, "Descargando RetroBat…")
        with abrir_https(url, timeout=90) as respuesta, archivo.open("xb") as salida:
            while bloque := respuesta.read(1024 * 1024):
                cantidad += len(bloque)
                if cantidad > tamano:
                    raise ValueError("La descarga de RetroBat supera el tamaño publicado.")
                resumen.update(bloque)
                salida.write(bloque)
                informar(cantidad, tamano, "Descargando RetroBat…")
        if cantidad != tamano or resumen.hexdigest() != esperado:
            raise ValueError("El instalador de RetroBat no coincide con el SHA-256 publicado.")
        informar(0, None, "Termina la instalación en la ventana oficial de RetroBat…")
        codigo = ejecutar_instalador(archivo)
        if codigo == 2:
            return None
        if codigo:
            raise ValueError(f"El instalador de RetroBat terminó con el código {codigo}.")
    raiz = detectar()
    if not raiz:
        raise ValueError("No se localizó RetroBat después de instalarlo. Si lo instalaste en otra carpeta, selecciónala en Inicio.")
    return raiz
