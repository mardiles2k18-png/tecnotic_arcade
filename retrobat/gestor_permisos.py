"""Permisos de los archivos que el Gestor deja dentro de RetroBat.

En Windows, Python crea las carpetas temporales (tempfile.mkdtemp y
TemporaryDirectory) con permisos privados: solo SYSTEM, Administradores y el
dueño. El Gestor prepara los archivos en una carpeta temporal y después los
mueve a su lugar, y al moverlos conservan esos permisos. Como el Gestor se abre
como administrador, el dueño pasa a ser «Administradores» y RetroBat, que se
abre sin elevar, no puede leer accesos de juegos, listas ni ajustes.

Este módulo hace que las carpetas temporales hereden los permisos de la carpeta
donde se crean y repara los archivos que ya quedaron con permisos privados.
"""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

_original_mkdtemp = tempfile.mkdtemp


def _mkdtemp_heredado(suffix=None, prefix=None, dir=None):
    prefix, suffix, dir, tipo = tempfile._sanitize_params(prefix, suffix, dir)
    nombres = tempfile._get_candidate_names()
    if tipo is bytes:
        nombres = map(os.fsencode, nombres)
    for _ in range(tempfile.TMP_MAX):
        ruta = os.path.join(dir, prefix + next(nombres) + suffix)
        try:
            # Sin el modo 0o700: la carpeta hereda los permisos de su carpeta madre.
            os.mkdir(ruta)
        except FileExistsError:
            continue
        except PermissionError:
            if os.path.isdir(dir) and os.access(dir, os.W_OK):
                continue
            raise
        return os.path.abspath(ruta)
    raise FileExistsError("No hay nombres libres para una carpeta temporal.")


def heredar_permisos_en_temporales():
    """Las carpetas temporales del Gestor heredan permisos (solo en Windows)."""
    if sys.platform == "win32":
        tempfile.mkdtemp = _mkdtemp_heredado


_SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _icacls(*argumentos):
    return subprocess.run(["icacls", *map(str, argumentos)], capture_output=True, text=True,
                          errors="replace", creationflags=_SIN_VENTANA)


def _fallidos(salida, raiz):
    """Rutas que icacls no pudo procesar («ruta: Acceso denegado.»)."""
    prefijo = str(raiz).casefold()
    for linea in salida.splitlines():
        ruta, separador, _motivo = linea.rpartition(": ")
        if separador and ruta.casefold().startswith(prefijo):
            yield Path(ruta)


def reparar(raiz, informar=None):
    """Devuelve los permisos heredados a todo RetroBat. Requiere administrador.

    Devuelve la lista de archivos que no se pudieron reparar.
    """
    raiz = Path(raiz)
    if sys.platform != "win32":
        return []
    if informar:
        informar(0, 2, "Reparando permisos de RetroBat… (puede tardar unos minutos)")
    resultado = _icacls(raiz, "/reset", "/T", "/C", "/Q")
    pendientes = list(_fallidos(resultado.stdout + resultado.stderr, raiz))
    fallidos = []
    for indice, ruta in enumerate(pendientes):
        if informar:
            informar(indice, len(pendientes), "Tomando control de archivos bloqueados…")
        # Archivos de otro PC sin permiso para Administradores: primero se toma la propiedad.
        subprocess.run(["takeown", "/F", str(ruta), "/A"], capture_output=True,
                       creationflags=_SIN_VENTANA)
        if _icacls(ruta, "/reset", "/C", "/Q").returncode != 0:
            fallidos.append(ruta)
    if informar:
        informar(2, 2, "Permisos de RetroBat reparados.")
    return fallidos


MARCA = Path("user") / "tecnotics-gestor" / "permisos-reparados.txt"
VERSION_REPARACION = "1"


def necesita_reparacion(raiz):
    """True si esta instalación todavía no pasó por la reparación de permisos."""
    try:
        return (Path(raiz) / MARCA).read_text(encoding="utf-8").strip() != VERSION_REPARACION
    except OSError:
        return True


def marcar_reparado(raiz):
    marca = Path(raiz) / MARCA
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(VERSION_REPARACION, encoding="utf-8")
