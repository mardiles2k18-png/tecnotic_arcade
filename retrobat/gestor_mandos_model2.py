"""Mandos de Sega Model 2 (m2emulator) en RetroBat.

Problema real (Gestor 89): con un mando XInput que Windows también muestra como DirectInput
(por ejemplo 8BitDo Ultimate 2C), la configuración automática de RetroBat
(emulatorLauncher/Generators/Model2.Controllers.cs) toma el número del mando de la lista
DirectInput (2) y m2emulator, con XInput activo, numera primero los mandos XInput (1).
Resultado: el juego abre, pero el mando no responde.

Solución: la opción de RetroBat «m2_joystick_autoconfig = template», que copia en cada juego
la plantilla lista de templatescfg/xinput (mando del jugador 1 = 1, jugador 2 = 2).
Opcionalmente, en los juegos de pelea que se mueven con la cruceta, se cambia la cruceta por la
palanca izquierda. En el archivo .input cada control ocupa 4 bytes (código, número de mando…);
para XInput la cruceta es 02/03/00/01 (arriba/abajo/izquierda/derecha) y la palanca izquierda
06/07/04/05.
"""

import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from gestor_teknoparrot_pantalla import guardar_ajustes, leer_ajustes

CLAVE_PLANTILLA = "model2.m2_joystick_autoconfig"
CRUCETA = (0x02, 0x03, 0x00, 0x01)
PALANCA = (0x06, 0x07, 0x04, 0x05)
# Arriba, abajo, izquierda y derecha del jugador 1 y del jugador 2.
DIRECCIONES = ((0, 4, 8, 12), (40, 44, 48, 52))


def _plantillas(raiz):
    return Path(raiz) / "emulators" / "m2emulator" / "templatescfg" / "xinput"


def _originales(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor" / "model2-plantillas-originales"


def _registro(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor" / "model2-mandos.json"


def _valor(config, nombre):
    nodos = config.findall(f"*[@name='{nombre}']")
    return nodos[-1].get("value", "") if nodos else ""


def _usa_cruceta(datos, offsets):
    return len(datos) > offsets[-1] and tuple(datos[o] for o in offsets) == CRUCETA


def juegos_con_cruceta(datos):
    """True si el jugador 1 y el 2 se mueven con la cruceta (juegos de pelea)."""
    return all(_usa_cruceta(datos, offsets) for offsets in DIRECCIONES)


def a_palanca(datos):
    """Copia de la plantilla con la palanca izquierda en vez de la cruceta (si es un juego de cruceta)."""
    datos = bytearray(datos)
    if juegos_con_cruceta(datos):
        for offsets in DIRECCIONES:
            for offset, codigo in zip(offsets, PALANCA):
                datos[offset] = codigo
    return bytes(datos)


def leer_estado(raiz):
    """{"activo": usa las plantillas, "palanca": mueve con la palanca izquierda, "disponible": hay Model 2}."""
    raiz = Path(raiz)
    _, _, config = leer_ajustes(raiz)
    palanca = False
    try:
        palanca = bool(json.loads(_registro(raiz).read_text(encoding="utf-8")).get("palanca"))
    except (OSError, ValueError):
        pass
    return {"activo": _valor(config, CLAVE_PLANTILLA) == "template",
            "palanca": palanca,
            "disponible": _plantillas(raiz).is_dir() or _originales(raiz).is_dir()}


def aplicar(raiz, *, palanca):
    """Activa las plantillas de RetroBat para Model 2 y elige palanca o cruceta.

    Devuelve (juegos cambiados a palanca, respaldo de es_settings.cfg)."""
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar los mandos de Model 2: al salir reescribe sus ajustes.")
    raiz = Path(raiz)
    plantillas = _plantillas(raiz)
    originales = _originales(raiz)
    if not plantillas.is_dir() and not originales.is_dir():
        raise ValueError("Esta instalación no tiene el emulador de Sega Model 2 (emulators/m2emulator).")

    # Las plantillas de RetroBat se guardan una sola vez: así se puede volver a la cruceta.
    if not originales.is_dir():
        originales.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(plantillas, originales)
    plantillas.mkdir(parents=True, exist_ok=True)

    cambiados = []
    for original in sorted(originales.glob("*.input")):
        datos = original.read_bytes()
        nuevo = a_palanca(datos) if palanca else datos
        if nuevo != datos:
            cambiados.append(original.stem)
        destino = plantillas / original.name
        if not destino.is_file() or destino.read_bytes() != nuevo:
            destino.write_bytes(nuevo)

    archivo, original_cfg, config = leer_ajustes(raiz)
    for nodo in config.findall(f"*[@name='{CLAVE_PLANTILLA}']"):
        config.remove(nodo)
    ET.SubElement(config, "string", name=CLAVE_PLANTILLA, value="template")
    respaldo = guardar_ajustes(raiz, archivo, original_cfg, config)

    _registro(raiz).parent.mkdir(parents=True, exist_ok=True)
    _registro(raiz).write_text(json.dumps({"palanca": palanca}, ensure_ascii=False), encoding="utf-8")
    return tuple(cambiados), respaldo
