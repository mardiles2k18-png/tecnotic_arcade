"""Aparta ROMs incompletas del menú de RetroBat y conserva un informe para recuperarlas."""

import csv
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
from uuid import uuid4

from gestor_core import discos_mame
from gestor_duplicados import dependencias_catalogo, es_enlace_respaldo, marca_archivo
from gestor_piezas import MEDIOS, SISTEMAS, revisar_juego


CARPETA_SIN_FUNCIONAR = "Sin funcionar"
ESTADOS_INCOMPLETOS = {"Falta", "Incompleta", "Dañada"}


@dataclass(frozen=True)
class JuegoSinFuncionar:
    ruta: Path
    nombre: str
    faltantes: tuple[str, ...]
    marca: tuple
    proteccion: str = ""


def _carpeta_local(base, partes, *, crear=False):
    carpeta = base
    for parte in partes:
        carpeta = carpeta / parte
        if crear:
            carpeta.mkdir(exist_ok=True)
        if es_enlace_respaldo(carpeta.lstat()) or not carpeta.is_dir():
            raise ValueError(f"La carpeta no es local: {carpeta}")
    return carpeta


def _carpeta_sistema(raiz, sistema):
    if sistema not in SISTEMAS:
        raise ValueError("El sistema no admite la revisión de piezas arcade.")
    return _carpeta_local(raiz, ("roms", sistema))


def _dependientes(base, catalogo):
    por_padre = {}

    def error(razon):
        raise razon

    for carpeta, subcarpetas, nombres in os.walk(base, onerror=error):
        subcarpetas[:] = [n for n in subcarpetas if n.casefold() not in MEDIOS and not n.startswith(".")
                          and not es_enlace_respaldo((Path(carpeta) / n).lstat())]
        juegos = (Path(nombre).stem.casefold() for nombre in nombres if Path(nombre).suffix.casefold() in {".zip", ".7z"})
        for juego in juegos:
            for dependencia in dependencias_catalogo(catalogo, juego):
                por_padre.setdefault(dependencia, set()).add(juego)
    return por_padre


def revisar_sin_funcionar(raiz, sistema, rutas, catalogo):
    raiz = Path(raiz).resolve(strict=True)
    base = _carpeta_sistema(raiz, sistema)
    dependientes = _dependientes(base, catalogo)
    casos = []
    for ruta in map(Path, dict.fromkeys(rutas)):
        if (ruta.suffix.casefold() != ".zip" or not ruta.is_relative_to(base)
                or not ruta.is_file() or ruta.resolve() != ruta):
            continue
        nombre = ruta.stem.casefold()
        ficha = catalogo.get(nombre)
        if not ficha or ficha.get("b") or ficha.get("x"):
            continue
        piezas = [p for p in revisar_juego(raiz, sistema, ruta, catalogo) or () if p.estado in ESTADOS_INCOMPLETOS]
        if not piezas:
            continue
        faltan = tuple(f"{p.nombre}.zip: {', '.join(p.faltan)}" if p.faltan else f"{p.nombre}.zip" for p in piezas)
        otros = sorted(dependientes.get(nombre, ()))
        proteccion = ""
        if otros:
            proteccion = f"Puede aportar archivos a {', '.join(otros)}."
        elif discos_mame(ruta):
            proteccion = "Tiene imágenes de disco asociadas."
        casos.append(JuegoSinFuncionar(ruta, ficha["d"], faltan, marca_archivo(ruta), proteccion))
    return casos


def apartar_sin_funcionar(raiz, sistema, casos, catalogo):
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de mover los archivos que no funcionan.")
    raiz = Path(raiz).resolve(strict=True)
    base = _carpeta_sistema(raiz, sistema)
    destino_sistema = _carpeta_local(raiz / "roms", (CARPETA_SIN_FUNCIONAR, sistema), crear=True)
    actuales = {caso.ruta: caso for caso in revisar_sin_funcionar(raiz, sistema, [c.ruta for c in casos], catalogo)}
    informe = destino_sistema / f"Informe-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.csv"
    movidos = []
    filas = []
    try:
        for caso in casos:
            ruta = caso.ruta
            relativo = ruta.relative_to(base)
            destino = destino_sistema / relativo
            actual = actuales.get(ruta)
            if actual is None or actual.marca != caso.marca:
                estado = "No se movió: cambió desde la revisión o ya no está incompleto."
            elif actual.proteccion:
                estado = "Protegido: " + actual.proteccion
            else:
                try:
                    _carpeta_local(destino_sistema, relativo.parent.parts, crear=True)
                    if destino.exists() or destino.is_symlink():
                        raise FileExistsError("Ya existe una copia en el destino.")
                    if marca_archivo(ruta) != actual.marca:
                        raise ValueError("El archivo cambió durante la operación.")
                    ruta.rename(destino)
                    movidos.append((ruta, destino))
                    estado = "Apartado"
                except (OSError, ValueError) as error:
                    estado = f"No se movió: {error}"
            filas.append((caso.nombre, sistema, ruta.name, "; ".join(caso.faltantes), estado,
                          ruta.relative_to(raiz).as_posix(), destino.relative_to(raiz).as_posix() if estado == "Apartado" else ""))
        with informe.open("x", newline="", encoding="utf-8-sig") as archivo:
            salida = csv.writer(archivo, delimiter=";")
            salida.writerow(("Juego", "Sistema", "Archivo", "Faltantes", "Estado", "Ruta original", "Ruta de destino"))
            for fila in filas:
                salida.writerow("'" + campo if campo.lstrip().startswith(("=", "+", "-", "@")) else campo for campo in fila)
    except (OSError, ValueError):
        for ruta, destino in reversed(movidos):
            if not ruta.exists():
                destino.rename(ruta)
        raise
    return [ruta for ruta, _ in movidos], informe
