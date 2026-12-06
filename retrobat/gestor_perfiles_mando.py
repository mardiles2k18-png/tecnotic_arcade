"""Guarda perfiles SDL del asistente en la configuración que RetroBat carga al conectar el mando."""
from copy import deepcopy
import re
import xml.etree.ElementTree as ET

from gestor_teknoparrot_controles import Cambio, ES_INPUT, guardar_cambios


def guardar_perfil(raiz, nodo):
    """Guarda un inputConfig completo y devuelve el respaldo, o None si ya era idéntico."""
    guid = nodo.get("deviceGUID", "").casefold()
    nombre = nodo.get("deviceName", "").strip()
    if (nodo.tag != "inputConfig" or nodo.get("type") != "joystick"
            or not nombre or not re.fullmatch(r"[0-9a-f]{32}", guid) or not nodo.findall("input")):
        raise ValueError("El perfil del mando está incompleto.")
    archivo = raiz / ES_INPUT
    original = archivo.read_bytes() if archivo.exists() else None
    if original is None:
        lista = ET.Element("inputList")
    else:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
        try:
            lista = ET.fromstring(original, parser=parser)
        except ET.ParseError as error:
            raise ValueError("No se pudo leer es_input.cfg. Se conservó el archivo original.") from error
        if lista.tag != "inputList":
            raise ValueError("El archivo es_input.cfg tiene un formato desconocido.")

    anteriores = [perfil for perfil in lista.findall("inputConfig")
                  if perfil.get("type") == "joystick" and perfil.get("deviceGUID", "").casefold() == guid
                  and perfil.get("deviceName", "").strip() == nombre]
    nuevo = deepcopy(nodo)
    if anteriores:
        primero = anteriores[0]
        indice = list(lista).index(primero)
        nuevo.tail = primero.tail
        if len(anteriores) == 1 and ET.tostring(primero) == ET.tostring(nuevo):
            return None
        for perfil in anteriores:
            lista.remove(perfil)
        lista.insert(indice, nuevo)
    else:
        lista.append(nuevo)
    contenido = ET.tostring(lista, encoding="utf-8", xml_declaration=True)
    return guardar_cambios(raiz, [Cambio(archivo, original, contenido)], prefijo="perfil-mando-")
