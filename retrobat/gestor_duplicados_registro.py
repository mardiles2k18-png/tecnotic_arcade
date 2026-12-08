"""Registro de duplicados guardado dentro de la propia instalación de RetroBat.

Las decisiones viajan con el disco: si se trabaja en un PC y luego en otro con el mismo
RetroBat, el Gestor sabe qué copias se conservaron y cuáles quedaron fuera del sistema.
Las rutas se guardan relativas a la carpeta de RetroBat, así no importa la letra del disco.

Archivo: user/tecnotics-gestor/duplicados.json
"""

from datetime import datetime
import json
import os
from pathlib import Path
import platform
import tempfile
import xml.etree.ElementTree as ET

from gestor_teknoparrot_pantalla import guardar_ajustes, leer_ajustes

VERSION_REGISTRO = 1
MAXIMO_HISTORIAL = 2000


def archivo_registro(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor" / "duplicados.json"


def clave_relativa(raiz, ruta):
    raiz, ruta = Path(raiz), Path(ruta)
    try:
        return ruta.relative_to(raiz).as_posix().casefold()
    except ValueError:
        return ruta.resolve().relative_to(raiz.resolve()).as_posix().casefold()


def _claves(valor):
    return {texto.casefold() for texto in valor if isinstance(texto, str) and texto} if isinstance(valor, list) else set()


def leer_registro(raiz):
    """Devuelve {"conservar": set, "fuera": set, "historial": list} con claves relativas en minúsculas."""
    try:
        datos = json.loads(archivo_registro(raiz).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    if not isinstance(datos, dict):
        datos = {}
    historial = datos.get("historial")
    return {
        "conservar": _claves(datos.get("conservar")),
        "fuera": _claves(datos.get("fuera")),
        "historial": [paso for paso in historial if isinstance(paso, dict)] if isinstance(historial, list) else [],
    }


def guardar_registro(raiz, conservar, fuera, accion=None, rutas=()):
    """Escribe el registro de forma atómica. Una ruta fuera del sistema nunca queda también como conservada."""
    archivo = archivo_registro(raiz)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    actual = leer_registro(raiz)
    historial = actual["historial"]
    if accion:
        historial.append({
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "equipo": platform.node() or os.environ.get("COMPUTERNAME", ""),
            "accion": accion,
            "rutas": sorted(rutas),
        })
    fuera = set(fuera)
    datos = {
        "version": VERSION_REGISTRO,
        "explicacion": "Decisiones del Gestor Arcade Tecnoticis sobre juegos repetidos. "
                       "«fuera» son copias ocultas del menú por selección; sus archivos siguen en el disco.",
        "conservar": sorted(set(conservar) - fuera),
        "fuera": sorted(fuera),
        "historial": historial[-MAXIMO_HISTORIAL:],
    }
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=archivo.parent, prefix="duplicados-",
                                     suffix=".tmp", delete=False) as temporal:
        json.dump(datos, temporal, ensure_ascii=False, indent=2)
    Path(temporal.name).replace(archivo)


def ocultas_en_catalogos(grupos):
    """Rutas de los grupos que el gamelist.xml de su sistema ya marca como ocultas."""
    from gestor_biblioteca import catalogo_juegos

    catalogos, ocultas = {}, set()
    for grupo in grupos:
        for entrada in grupo.entradas:
            carpeta = entrada.sistema.carpeta
            if carpeta not in catalogos:
                try:
                    catalogos[carpeta] = catalogo_juegos(entrada.sistema)[3]
                except (OSError, ValueError, ET.ParseError):
                    catalogos[carpeta] = {}
            nodos = catalogos[carpeta].get(entrada.ruta, [])
            if any((nodo.findtext("hidden") or "").strip().casefold() == "true" for nodo in nodos):
                ocultas.add(entrada.ruta)
    return ocultas


def ocultar_juegos_ocultos(raiz):
    """Asegura que RetroBat no muestre los juegos ocultos. Devuelve True si cambió el ajuste."""
    archivo, original, config = leer_ajustes(Path(raiz))
    nodos = config.findall("bool[@name='ShowHiddenGames']")
    if len(nodos) == 1 and nodos[0].get("value", "").casefold() == "false":
        return False
    for nodo in nodos:
        config.remove(nodo)
    ET.SubElement(config, "bool", name="ShowHiddenGames", value="false")
    guardar_ajustes(Path(raiz), archivo, original, config)
    return True


def sacar_del_sistema(raiz, grupo, conservar):
    """Deja visible solo `conservar` del grupo y oculta las demás copias sin mover sus archivos."""
    from gestor_biblioteca import aplicar_visibilidad_duplicados

    visibles = set(conservar)
    aplicar_visibilidad_duplicados(raiz, grupo, visibles)
    ocultar_juegos_ocultos(raiz)
    registro = leer_registro(raiz)
    claves_grupo = {clave_relativa(raiz, entrada.ruta) for entrada in grupo.entradas}
    claves_visibles = {clave_relativa(raiz, ruta) for ruta in visibles}
    claves_fuera = claves_grupo - claves_visibles
    conservadas = (registro["conservar"] - claves_grupo) | claves_visibles
    fuera = (registro["fuera"] - claves_grupo) | claves_fuera
    guardar_registro(raiz, conservadas, fuera, "fuera del sistema", claves_fuera)
    return claves_fuera


def reingresar(raiz, entradas):
    """Vuelve a mostrar en RetroBat copias que estaban fuera del sistema por selección."""
    from gestor_biblioteca import aplicar_visibilidad_duplicados
    from gestor_duplicados import Grupo

    entradas = tuple(entradas)
    if not entradas:
        return set()
    aplicar_visibilidad_duplicados(raiz, Grupo("reingreso", "", entradas), {e.ruta for e in entradas})
    registro = leer_registro(raiz)
    claves = {clave_relativa(raiz, entrada.ruta) for entrada in entradas}
    guardar_registro(raiz, registro["conservar"] | claves, registro["fuera"] - claves, "volver a ingresar", claves)
    return claves
