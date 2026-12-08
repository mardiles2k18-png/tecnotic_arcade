"""Esconde del menú de RetroBat los juegos que no arrancan, en todos los sistemas, sin mover sus archivos.

Sirve sobre todo para los ZIP principales que no abren solos pero que una versión jugable necesita
(por ejemplo 1944.zip para 1944d.zip): no se pueden apartar, pero tampoco deben verse en el menú.
Usa los resultados de Diagnóstico arcade guardados en el propio RetroBat y deja registro de lo que
ocultó, para poder volver a mostrarlo sin tocar lo que se ocultó por otros motivos (duplicados).

Archivo: user/tecnotics-gestor/ocultos-no-arrancan.json
"""

from datetime import datetime
import json
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from gestor_sin_funcionar import leer_pruebas, prueba_guardada


def archivo_registro(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor" / "ocultos-no-arrancan.json"


def leer_ocultos(raiz):
    try:
        datos = json.loads(archivo_registro(raiz).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    lista = datos.get("ocultos") if isinstance(datos, dict) else None
    return {c for c in lista if isinstance(c, str)} if isinstance(lista, list) else set()


def _guardar_ocultos(raiz, claves):
    archivo = archivo_registro(raiz)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    datos = {"explicacion": "Juegos que el Gestor ocultó del menú de RetroBat porque no arrancan. "
                            "Sus archivos siguen en su carpeta (muchos los usan versiones jugables).",
             "actualizado": datetime.now().isoformat(timespec="seconds"), "ocultos": sorted(claves)}
    temporal = archivo.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    temporal.replace(archivo)


def _cambiar_visibilidad(raiz, por_sistema):
    """por_sistema: {sistema: {ruta: oculto(bool)}}. Escribe cada gamelist.xml; deshace todo si uno falla."""
    from gestor_biblioteca import catalogo_juegos, guardar_catalogo, guardar_contenido_catalogo

    completados = []
    try:
        for sistema, cambios in sorted(por_sistema.items()):
            carpeta = Path(raiz) / "roms" / sistema
            if not carpeta.is_dir() or not cambios:
                continue
            archivo, original, lista, juegos = catalogo_juegos(SimpleNamespace(carpeta=carpeta))
            nodos_por_clave = {}
            for ruta, nodos in juegos.items():
                nodos_por_clave.setdefault(str(ruta).replace("\\", "/").casefold(), []).extend(nodos)
            cambio = False
            for ruta, oculto in cambios.items():
                nodos = nodos_por_clave.get(str(ruta).replace("\\", "/").casefold())
                if not nodos:
                    if not oculto:
                        continue
                    nodo = ET.SubElement(lista, "game")
                    ET.SubElement(nodo, "path").text = "./" + ruta.relative_to(carpeta).as_posix()
                    ET.SubElement(nodo, "name").text = ruta.stem
                    nodos = [nodo]
                for nodo in nodos:
                    marca = nodo.find("hidden")
                    valor = "true" if oculto else "false"
                    if marca is None:
                        if not oculto:
                            continue
                        marca = ET.SubElement(nodo, "hidden")
                    if marca.text != valor:
                        marca.text = valor
                        cambio = True
            if cambio:
                completados.append((archivo, guardar_catalogo(archivo, original, lista), original))
    except (OSError, ValueError, ET.ParseError):
        for archivo, escrito, original in reversed(completados):
            guardar_contenido_catalogo(archivo, escrito, original)
        raise


def _exigir_retrobat_cerrado():
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar qué juegos se ven en el menú.")


def ocultar_no_arrancan(raiz):
    """Oculta en todos los sistemas los juegos cuya última prueba dice «No arranca».

    Si un juego que se había ocultado ahora es jugable (por ejemplo, después de repararlo), vuelve a mostrarse.
    Devuelve {sistema: cantidad de ocultos} y la cantidad de juegos que volvieron al menú.
    """
    from gestor_duplicados_registro import clave_relativa, leer_registro, ocultar_juegos_ocultos

    _exigir_retrobat_cerrado()
    raiz = Path(raiz)
    fuera_por_duplicado = leer_registro(raiz)["fuera"]
    pruebas = leer_pruebas(raiz)
    anteriores = leer_ocultos(raiz)
    ocultos, por_sistema, cuentas, mostrados = set(), {}, {}, 0
    for clave in sorted(set(pruebas) | anteriores):
        partes = Path(clave).parts
        if len(partes) < 3 or partes[0] != "roms":
            continue
        ruta = raiz / clave
        resultado = prueba_guardada(raiz, ruta, pruebas) if ruta.is_file() else None
        sistema = partes[1]
        if resultado and resultado.get("estado") == "falla":
            ocultos.add(clave)
            por_sistema.setdefault(sistema, {})[ruta] = True
            cuentas[sistema] = cuentas.get(sistema, 0) + 1
        elif (clave in anteriores and resultado and resultado.get("estado") == "arranca"
              and clave_relativa(raiz, ruta) not in fuera_por_duplicado):
            por_sistema.setdefault(sistema, {})[ruta] = False
            mostrados += 1
        elif clave in anteriores and ruta.is_file():
            ocultos.add(clave)  # sin prueba nueva: sigue oculto hasta que se pruebe de nuevo
    _cambiar_visibilidad(raiz, por_sistema)
    if ocultos:
        ocultar_juegos_ocultos(raiz)
    _guardar_ocultos(raiz, ocultos)
    return cuentas, mostrados


def mostrar_no_arrancan(raiz):
    """Vuelve a mostrar en el menú todo lo que ocultó ocultar_no_arrancan. Devuelve cuántos."""
    from gestor_duplicados_registro import clave_relativa, leer_registro

    _exigir_retrobat_cerrado()
    raiz = Path(raiz)
    fuera_por_duplicado = leer_registro(raiz)["fuera"]
    por_sistema, total = {}, 0
    for clave in leer_ocultos(raiz):
        partes = Path(clave).parts
        ruta = raiz / clave
        if len(partes) < 3 or not ruta.is_file() or clave_relativa(raiz, ruta) in fuera_por_duplicado:
            continue
        por_sistema.setdefault(partes[1], {})[ruta] = False
        total += 1
    _cambiar_visibilidad(raiz, por_sistema)
    _guardar_ocultos(raiz, set())
    return total
