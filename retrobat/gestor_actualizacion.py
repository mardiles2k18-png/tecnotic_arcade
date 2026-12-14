"""Actualizaciones del portable desde las publicaciones oficiales."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.request import Request, urlopen

from gestor_teknoparrot_instalacion import contexto_tls
from gestor_version import NOMBRE, VERSION

API = "https://api.github.com/repos/mardiles2k18-png/tecnotic_arcade"
TAG = re.compile(r"retrobat-manager-preview-([0-9]{1,9})-[0-9a-f]{7}")
MAX_EXE = 512 * 1024 * 1024


def seleccionar(publicaciones, instalada):
    candidatas = []
    for release in publicaciones:
        tag = TAG.fullmatch(release.get("tag_name", ""))
        if release.get("draft") or not tag or int(tag[1]) <= instalada:
            continue
        version = int(tag[1])
        nombre = f"{NOMBRE.replace(' ', '-')}-{version}.exe"
        assets = {a["name"]: a["id"] for a in release.get("assets", ())
                  if isinstance(a.get("id"), int) and a["id"] > 0}
        if nombre in assets and nombre + ".sha256.txt" in assets:
            candidatas.append((version, assets[nombre], assets[nombre + ".sha256.txt"]))
    return max(candidatas, default=None)


def abrir(ruta, aceptar):
    cabeceras = {"Accept": aceptar, "User-Agent": f"Gestor-Arcade-Tecnoticis/{VERSION}"}
    peticion = Request(API + ruta, headers=cabeceras)
    return urlopen(peticion, timeout=15, context=contexto_tls())


def consultar():
    with abrir("/releases?per_page=100", "application/vnd.github+json") as respuesta:
        return seleccionar(json.loads(respuesta.read(8 * 1024 * 1024)), VERSION)


def nombre_portable(version):
    return f"{NOMBRE.replace(' ', '-')}-{version}.exe"


def _sha256(archivo):
    digest = hashlib.sha256()
    with open(archivo, "rb") as entrada:
        for bloque in iter(lambda: entrada.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def descargar(candidata, directorio):
    """Deja la versión nueva junto a la actual, con su propio nombre (…-50.exe).

    Si ese archivo ya existe y coincide con la suma publicada, no se descarga otra vez.
    """
    version, exe, suma = candidata
    nombre = nombre_portable(version)
    with abrir(f"/releases/assets/{suma}", "application/octet-stream") as respuesta:
        registro = respuesta.read(1024).decode("ascii").strip()
    partes = registro.split()
    if len(partes) != 2 or partes[1] != nombre or not re.fullmatch(r"[0-9a-fA-F]{64}", partes[0]):
        raise ValueError("La publicación no contiene una suma SHA-256 válida.")
    esperado = partes[0].lower()
    final = Path(directorio) / nombre
    if final.is_file() and _sha256(final) == esperado:
        return final
    with tempfile.NamedTemporaryFile(dir=directorio, prefix=".gestor-", suffix=".exe", delete=False) as salida:
        temporal = Path(salida.name)
        try:
            digest = hashlib.sha256()
            total = 0
            with abrir(f"/releases/assets/{exe}", "application/octet-stream") as respuesta:
                while bloque := respuesta.read(1024 * 1024):
                    total += len(bloque)
                    if total > MAX_EXE:
                        raise ValueError("El portable supera el tamaño máximo permitido.")
                    digest.update(bloque)
                    salida.write(bloque)
            if digest.hexdigest() != esperado:
                raise ValueError("La descarga no coincide con el SHA-256 de la publicación.")
        except BaseException:
            salida.close()
            temporal.unlink(missing_ok=True)
            raise
    os.replace(temporal, final)
    return final


# Aviso que la versión nueva muestra al abrirse («se actualizó de la 48 a la 50»).

def _archivo_aviso():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Tecnotics" / "Gestor" / "actualizacion.json"


def escribir_aviso(desde, hasta):
    archivo = _archivo_aviso()
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(json.dumps({"desde": desde, "hasta": hasta}), encoding="utf-8")


def leer_aviso(version=VERSION):
    """Devuelve la versión anterior si esta versión acaba de instalarse sola; si no, None."""
    archivo = _archivo_aviso()
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or datos.get("hasta") != version:
        return None
    archivo.unlink(missing_ok=True)
    desde = datos.get("desde")
    return desde if isinstance(desde, int) else None


# Los accesos directos del Escritorio que abrían la versión vieja pasan a la nueva.
_ACCESOS = r"""
function Mover-Accesos($actual, $nuevo, $version) {
    $escritorios = @()
    if ($env:TECNOTICS_ESCRITORIOS) { $escritorios = $env:TECNOTICS_ESCRITORIOS -split ';' }
    else { $escritorios = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('CommonDesktopDirectory')) }
    $shell = New-Object -ComObject WScript.Shell
    foreach ($carpeta in $escritorios) {
        if (-not $carpeta -or -not (Test-Path -LiteralPath $carpeta)) { continue }
        foreach ($lnk in Get-ChildItem -LiteralPath $carpeta -Filter '*.lnk' -File) {
            try {
                $destino = $shell.CreateShortcut($lnk.FullName).TargetPath
                if (-not $destino -or ([IO.Path]::GetFullPath($destino) -ne [IO.Path]::GetFullPath($actual))) { continue }
                $nombre = "Gestor Arcade Tecnoticis $version.lnk"
                $ruta = Join-Path $carpeta $nombre
                $acceso = $shell.CreateShortcut($ruta)
                $acceso.TargetPath = $nuevo
                $acceso.WorkingDirectory = Split-Path -LiteralPath $nuevo
                $acceso.IconLocation = "$nuevo,0"
                $acceso.Save()
                if ($lnk.Name -ne $nombre) { Remove-Item -LiteralPath $lnk.FullName -Force }
            } catch { }
        }
    }
}
"""

_REEMPLAZO = _ACCESOS + r"""
$ErrorActionPreference = 'Stop'
try {
    $proceso = $env:TECNOTICS_PID
    if ($proceso) { Wait-Process -Id ([int]$proceso) -Timeout 60 -ErrorAction SilentlyContinue }
    Mover-Accesos $env:TECNOTICS_ACTUAL $env:TECNOTICS_NUEVO $env:TECNOTICS_VERSION
    $nuevo = $env:TECNOTICS_NUEVO
    Remove-Item Env:TECNOTICS_ACTUAL,Env:TECNOTICS_NUEVO,Env:TECNOTICS_PID,Env:TECNOTICS_VERSION
    $env:PYINSTALLER_RESET_ENVIRONMENT = '1'
    if ($env:TECNOTICS_NO_ABRIR -ne '1') {
        Start-Process -FilePath $nuevo -WorkingDirectory (Split-Path -LiteralPath $nuevo)
    }
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show(
        $_.Exception.Message, 'No se pudo actualizar Gestor Arcade Tecnoticis')
}
"""


def _powershell(script, env):
    comando = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return subprocess.Popen([str(powershell), "-NoProfile", "-NonInteractive", "-EncodedCommand", comando],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW)


def aplicar(actual, nuevo, version_nueva, pid=None):
    """Cuando el Gestor actual se cierre, mueve los accesos del Escritorio y abre la versión nueva.

    El archivo viejo se conserva para poder volver atrás.
    """
    # Rutas largas: los accesos guardan «C:\Users\Nombre» y no «C:\Users\NOMBRE~1».
    env = dict(os.environ, TECNOTICS_ACTUAL=str(Path(actual).resolve()), TECNOTICS_NUEVO=str(Path(nuevo).resolve()),
               TECNOTICS_VERSION=str(version_nueva), TECNOTICS_PID=str(pid or os.getpid()))
    return _powershell(_REEMPLAZO, env)


def reparar_nombre(actual, version=VERSION):
    """Las versiones 48 y anteriores se actualizaban dentro del mismo archivo (…-48.exe con la 50 adentro).

    Si el nombre no coincide con la versión, el archivo se renombra (Windows lo permite aunque
    esté abierto) y los accesos del Escritorio se mueven al nombre nuevo.
    """
    actual = Path(actual).resolve()
    coincide = re.fullmatch(re.escape(NOMBRE.replace(" ", "-")) + r"-([0-9]+)\.exe", actual.name)
    if not coincide or int(coincide[1]) == version:
        return None
    correcto = actual.with_name(nombre_portable(version))
    if correcto.exists():
        return None
    actual.rename(correcto)
    env = dict(os.environ, TECNOTICS_ACTUAL=str(actual), TECNOTICS_NUEVO=str(correcto),
               TECNOTICS_VERSION=str(version))
    _powershell(_ACCESOS + "\nMover-Accesos $env:TECNOTICS_ACTUAL $env:TECNOTICS_NUEVO $env:TECNOTICS_VERSION\n", env)
    return correcto
