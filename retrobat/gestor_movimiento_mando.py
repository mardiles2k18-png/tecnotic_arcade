"""Activa la palanca izquierda como cruceta en RetroArch y MAME independiente."""

import xml.etree.ElementTree as ET

from gestor_mandos import CLAVE_AUTO, valores
from gestor_teknoparrot_controles import Cambio, actualizar_opcion, guardar_cambios
from gestor_teknoparrot_pantalla import leer_ajustes


# emulatorLauncher/Generators/Libretro.Controllers.cs, GetAnalogMode:
# analogToDpad se copia a input_playerN_analog_dpad_mode. El modo 1
# añade la palanca izquierda sin forzar la conversión en juegos analógicos.
SISTEMAS_DIGITALES = (
    "fbneo", "neogeo", "cps1", "cps2", "cps3", "mame",
    "nes", "snes", "gb", "gbc", "gba", "mastersystem", "megadrive",
    "gamegear", "pcengine",
)


def aplicar_palanca_izquierda(raiz, sistemas):
    """Completa los ajustes ausentes. Devuelve sistemas cambiados y carpeta de respaldo."""
    raiz = raiz.resolve()
    archivo, original, config = leer_ajustes(raiz)
    datos = {clave.casefold(): valor for clave, valor in valores(config).items()}
    cambiados = []
    for sistema in dict.fromkeys(sistemas):
        if sistema not in SISTEMAS_DIGITALES:
            continue
        manual = datos.get(f"{sistema}.{CLAVE_AUTO}", datos.get(f"global.{CLAVE_AUTO}"))
        if manual in ("1", "true"):
            continue
        opciones = {"analogToDpad": "1"}
        if sistema == "mame":
            # Mame64.Controllers.cs interpreta true como «solo cruceta».
            opciones["mame_dpadandstick"] = "0"
        cambio = False
        for opcion, valor in opciones.items():
            clave = f"{sistema}.{opcion}"
            if datos.get(clave.casefold()) in (None, "", "auto"):
                cambio |= actualizar_opcion(config, clave, valor)
        if cambio:
            cambiados.append(sistema)

    if not cambiados:
        return (), None
    nuevo = ET.tostring(config, encoding="utf-8", xml_declaration=True)
    respaldo = guardar_cambios(raiz, [Cambio(archivo, original, nuevo)], prefijo="movimiento-")
    return tuple(cambiados), respaldo
