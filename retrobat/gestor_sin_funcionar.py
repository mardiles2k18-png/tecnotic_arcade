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


# --- Juegos que no arrancan en la prueba real -------------------------------------------------

ARCHIVO_TXT = "Juegos que no arrancan.txt"
VERSION_PRUEBAS = 2


@dataclass(frozen=True)
class JuegoNoArranca:
    ruta: Path
    nombre: str
    motivo: str
    marca: tuple


def registro_gestor(raiz, nombre):
    return Path(raiz) / "user" / "tecnotics-gestor" / nombre


def _equipo():
    import platform
    return platform.node() or os.environ.get("COMPUTERNAME", "")


def _escribir_json(destino, datos):
    import json
    import tempfile
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent, prefix=destino.stem + "-",
                                     suffix=".tmp", delete=False) as temporal:
        json.dump(datos, temporal, ensure_ascii=False, indent=2)
    Path(temporal.name).replace(destino)


def _leer_json(origen, vacio):
    import json
    try:
        datos = json.loads(Path(origen).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vacio
    return datos if isinstance(datos, type(vacio)) else vacio


def leer_pruebas(raiz):
    """Resultados de arranque guardados dentro de RetroBat: {ruta relativa: datos}."""
    return _leer_json(registro_gestor(raiz, "diagnostico-arcade.json"), {})


def guardar_pruebas(raiz, resultados):
    """Agrega o actualiza resultados {Path: dict}. Guarda tamaño y fecha para saber si el archivo cambió."""
    raiz = Path(raiz)
    datos = leer_pruebas(raiz)
    ahora = datetime.now().isoformat(timespec="seconds")
    for ruta, resultado in resultados.items():
        try:
            info = Path(ruta).stat()
            clave = Path(ruta).relative_to(raiz).as_posix()
        except (OSError, ValueError):
            continue
        datos[clave] = {"estado": resultado.get("estado", ""), "motivo": resultado.get("motivo", ""),
                        "motor": resultado.get("motor", ""), "evidencia": str(resultado.get("evidencia", ""))[:600], "sugerido": resultado.get("sugerido", ""),
                        "tamano": info.st_size, "modificado": info.st_mtime_ns, "fecha": ahora, "equipo": _equipo(),
                        "version": VERSION_PRUEBAS}
    _escribir_json(registro_gestor(raiz, "diagnostico-arcade.json"), datos)


def prueba_guardada(raiz, ruta, datos=None):
    """Devuelve el resultado guardado si el archivo no cambió desde la prueba."""
    datos = leer_pruebas(raiz) if datos is None else datos
    try:
        previo = datos.get(Path(ruta).relative_to(raiz).as_posix())
        info = Path(ruta).stat()
    except (OSError, ValueError):
        return None
    # Las pruebas del Gestor 82 podían dar por jugable un juego que FBNeo no reconoce: se repiten.
    if (isinstance(previo, dict) and previo.get("version", 0) >= VERSION_PRUEBAS
            and previo.get("tamano") == info.st_size and previo.get("modificado") == info.st_mtime_ns):
        datos = {k: previo.get(k, "") for k in ("estado", "motivo", "motor", "evidencia")}
        if previo.get("sugerido"):
            datos["sugerido"] = previo["sugerido"]
        return datos
    return None


def apartar_no_arrancan(raiz, sistema, casos, catalogo=None, *, nombre_sistema=None):
    """Mueve a roms/Sin funcionar/<sistema> los juegos que no arrancaron y deja un informe TXT y un registro.

    No mueve archivos que otros juegos usan como piezas (juego padre, BIOS) ni los que tienen discos asociados.
    """
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de mover los juegos que no arrancan.")
    raiz = Path(raiz).resolve(strict=True)
    base = _carpeta_sistema(raiz, sistema)
    dependientes = _dependientes(base, catalogo) if catalogo else {}
    # Un juego principal solo se queda si lo usa algo que también se queda: si sus versiones
    # dependientes se mueven en esta misma pasada, ya no hace falta.
    salen = {Path(c.ruta).stem.casefold() for c in casos}
    quedan = set()
    while True:
        nuevos = {n for n in salen - quedan
                  if set(dependientes.get(n, ())) - {n} - (salen - quedan)}
        if not nuevos:
            break
        quedan |= nuevos
    dependientes = {n: set(v) - (salen - quedan) for n, v in dependientes.items()}
    destino_sistema = _carpeta_local(raiz / "roms", (CARPETA_SIN_FUNCIONAR, sistema), crear=True)
    fecha = datetime.now()
    filas, movidos = [], []
    for caso in casos:
        ruta = Path(caso.ruta)
        destino = None
        try:
            relativo = ruta.relative_to(base)
            otros = sorted(set(dependientes.get(ruta.stem.casefold(), ())) - {ruta.stem.casefold()})
            if otros:
                estado = f"Se quedó en su lugar: otros juegos usan sus piezas ({', '.join(otros[:6])})."
            elif discos_mame(ruta):
                estado = "Se quedó en su lugar: tiene imágenes de disco asociadas."
            elif not ruta.is_file() or marca_archivo(ruta) != caso.marca:
                estado = "No se movió: el archivo cambió o ya no está desde la prueba."
            else:
                destino = destino_sistema / relativo
                _carpeta_local(destino_sistema, relativo.parent.parts, crear=True)
                if destino.exists() or destino.is_symlink():
                    raise FileExistsError("ya existe una copia en «Sin funcionar».")
                ruta.rename(destino)
                movidos.append(ruta)
                estado = "Apartado"
        except (OSError, ValueError) as error:
            estado, destino = f"No se movió: {error}", None
        filas.append({"juego": caso.nombre, "archivo": ruta.name, "motivo": caso.motivo, "estado": estado,
                      "origen": ruta.relative_to(raiz).as_posix() if ruta.is_relative_to(raiz) else str(ruta),
                      "destino": destino.relative_to(raiz).as_posix() if estado == "Apartado" else ""})

    titulo = nombre_sistema or sistema
    texto = [f"=== {fecha:%d-%m-%Y %H:%M} · {titulo} · equipo {_equipo()} ===",
             f"Apartados: {len(movidos)} de {len(filas)}. Busca cada juego por su nombre o por el archivo.", ""]
    for fila in filas:
        texto += [f"Juego:   {fila['juego']}", f"Archivo: {fila['archivo']}", f"Motivo:  {fila['motivo']}",
                  f"Estado:  {fila['estado']}"]
        if fila["destino"]:
            texto.append(f"Ahora en: {fila['destino']}")
        texto.append("")
    informe = destino_sistema / ARCHIVO_TXT
    nuevo = not informe.exists()
    with informe.open("a", encoding="utf-8-sig" if nuevo else "utf-8") as archivo:
        if nuevo:
            archivo.write(f"Juegos de {titulo} que no arrancaron en la prueba del Gestor Arcade Tecnoticis.\n"
                          "Para volver a usarlos, consigue una versión correcta y cópiala en roms/"
                          f"{sistema}.\n\n")
        archivo.write("\n".join(texto) + "\n")

    registro = registro_gestor(raiz, "sin-funcionar.json")
    historial = _leer_json(registro, [])
    historial += [{"fecha": fecha.isoformat(timespec="seconds"), "equipo": _equipo(), "sistema": sistema, **fila}
                  for fila in filas]
    _escribir_json(registro, historial)
    return movidos, informe


def renombrar_set(raiz, sistema, ruta, codigo):
    """Da al ZIP el nombre corto del juego (el que busca el emulador) y actualiza su ficha y colecciones."""
    from types import SimpleNamespace
    import re
    import xml.etree.ElementTree as ET

    from gestor_biblioteca import catalogo_juegos, guardar_catalogo
    from gestor_categorias import retrobat_abierto
    from gestor_fichas import _reemplazar_en_colecciones

    if not re.fullmatch(r"[a-z0-9_+-]+", codigo or ""):
        raise ValueError("El nombre sugerido no es válido.")
    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar el nombre: al salir reescribe las fichas.")
    raiz = Path(raiz).resolve(strict=True)
    base = _carpeta_sistema(raiz, sistema)
    ruta = Path(ruta)
    if not ruta.is_file() or not ruta.is_relative_to(base):
        raise ValueError("El archivo ya no está en su carpeta.")
    nueva = ruta.with_name(codigo + ruta.suffix.lower())
    if nueva == ruta:
        return ruta
    if nueva.exists() and nueva.resolve() != ruta.resolve():
        raise ValueError(f"Ya existe {nueva.name} en esa carpeta.")
    ficha, original, lista, nodos = catalogo_juegos(SimpleNamespace(carpeta=base))
    encontrados = nodos.get(ruta) or []
    if not encontrados:
        nodo = ET.SubElement(lista, "game")
        ET.SubElement(nodo, "path")
        encontrados = [nodo]
    for nodo in encontrados:
        nodo.find("path").text = "./" + nueva.relative_to(base).as_posix()
        if nodo.find("name") is None:
            ET.SubElement(nodo, "name").text = ruta.stem
    if nueva.name.casefold() == ruta.name.casefold():
        intermedia = ruta.with_name(ruta.name + ".tecnotics-renombrando")
        ruta.rename(intermedia)
        intermedia.rename(nueva)
    else:
        ruta.rename(nueva)
    try:
        guardar_catalogo(ficha, original, lista)
    except (OSError, ValueError):
        nueva.rename(ruta)
        raise
    _reemplazar_en_colecciones(raiz, base, ruta.name, nueva.name)
    historial = _leer_json(registro_gestor(raiz, "sin-funcionar.json"), [])
    historial.append({"fecha": datetime.now().isoformat(timespec="seconds"), "equipo": _equipo(), "sistema": sistema,
                      "juego": ruta.stem, "archivo": ruta.name, "motivo": "Nombre corregido para el emulador",
                      "estado": "Renombrado", "origen": ruta.relative_to(raiz).as_posix(),
                      "destino": nueva.relative_to(raiz).as_posix()})
    _escribir_json(registro_gestor(raiz, "sin-funcionar.json"), historial)
    return nueva
