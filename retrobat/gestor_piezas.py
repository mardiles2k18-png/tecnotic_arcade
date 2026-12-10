"""Piezas compartidas de los juegos arcade: BIOS, dispositivos y juegos padre.

Sirve para todos los sistemas que usan romsets al estilo MAME (mame, fbneo, cps1-3,
neogeo, naomi, naomi2, atomiswave). El catálogo de cada emulador dice qué piezas
necesita un juego y con qué CRC; el Gestor las busca en los ZIP de la propia
biblioteca (y en una carpeta extra que elija el usuario), las verifica byte a byte
y arma el ZIP que falta en la carpeta bios. Si al ZIP del propio juego le faltan
chips (por ejemplo un set de otra versión, sin la llave .key de CPS2), lo rehace con
los chips correctos encontrados en otros archivos y guarda antes un respaldo.

Internet se usa solo para fuentes legales: el catálogo XML oficial de MAME y el
DAT oficial de FinalBurn Neo. Las BIOS comerciales (qsound, naomi, stvbios…) no
tienen fuente legal de descarga: el informe dice exactamente qué archivo falta y
dónde va.
"""
from dataclasses import dataclass, field
from datetime import datetime
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
import zlib

import gestor_complementos

URL_FBNEO = ("https://raw.githubusercontent.com/libretro/FBNeo/master/dats/"
             "FinalBurn%20Neo%20(ClrMame%20Pro%20XML%2C%20Arcade%20only).dat")
LIMITE_FBNEO = 64 * 1024 * 1024
MEDIOS = {"images", "videos", "manuals", "music", "downloaded_images", "screenshots", "media"}

# Sistema de RetroBat → (catálogo, subcarpeta de bios donde se dejan las piezas).
# Flycast busca las BIOS de NAOMI y Atomiswave en bios/dc; FBNeo en bios/fbneo.
SISTEMAS = {
    "mame": ("mame", ""),
    "fbneo": ("fbneo", "fbneo"),
    "cps1": ("fbneo", "fbneo"),
    "cps2": ("fbneo", "fbneo"),
    "cps3": ("fbneo", "fbneo"),
    "neogeo": ("fbneo", "fbneo"),
    "naomi": ("mame", "dc"),
    "naomi2": ("mame", "dc"),
    "atomiswave": ("mame", "dc"),
}
# Flycast usa el catálogo de MAME solo para la BIOS: no emula los dispositivos
# auxiliares que MAME exige (jvs13551, segadimm, mie…).
SOLO_BIOS = {"naomi", "naomi2", "atomiswave"}


PROPIO = "el propio juego"


@dataclass
class Pieza:
    """Un ZIP compartido que un juego necesita (BIOS, dispositivo o padre)."""
    nombre: str
    descripcion: str
    tipo: str  # «BIOS», «dispositivo» o «juego padre»
    roms: list  # [(nombre, tamaño, crc, sha1)]
    juegos: list = field(default_factory=list)
    estado: str = "Falta"
    faltan: list = field(default_factory=list)
    detalle: str = ""


# ---------------------------------------------------------------- catálogos

def _crc(valor):
    return int(valor, 16) if valor else None


def leer_catalogo_xml(flujo):
    """Lee un XML de MAME (-listxml) o un DAT ClrMamePro de FBNeo a un índice compacto.

    «r» son las ROM que viven en el ZIP propio; «m», las que el juego hereda (atributo
    «merge») del padre o de la BIOS. Las «nodump» no existen y las opcionales no
    impiden el arranque. En una BIOS con varias versiones se exige la predeterminada.
    """
    maquinas = {}
    for _, nodo in ET.iterparse(flujo, events=("end",)):
        if nodo.tag not in ("machine", "game"):
            continue
        nombre = nodo.get("name")
        if not nombre:
            nodo.clear()
            continue
        opciones = nodo.findall("biosset")
        activa = next((o.get("name") for o in opciones if o.get("default") == "yes"),
                      opciones[0].get("name") if opciones else None)
        roms, heredadas = [], []
        for rom in nodo.findall("rom"):
            if (rom.get("status") == "nodump" or rom.get("optional") == "yes"
                    or not rom.get("crc") or rom.get("bios") not in (None, activa)):
                continue
            (heredadas if rom.get("merge") else roms).append(
                [rom.get("name"), int(rom.get("size", 0)), rom.get("crc").lower(), (rom.get("sha1") or "").lower()])
        maquinas[nombre.casefold()] = {
            "n": nombre,
            "d": nodo.findtext("description") or nombre,
            "p": (nodo.get("romof") or "").casefold(),
            "c": (nodo.get("cloneof") or "").casefold(),
            "v": sorted({r.get("name").casefold() for r in nodo.findall("device_ref") if r.get("name")}),
            "b": nodo.get("isbios") == "yes",
            "x": nodo.get("isdevice") == "yes",
            "r": roms,
            "m": heredadas,
            "o": bool(opciones),
        }
        nodo.clear()
    return maquinas


def _carpeta_catalogos():
    return gestor_complementos.carpeta_complementos() / "piezas"


def _guardar_indice(destino, maquinas):
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destino.parent, suffix=".tmp", delete=False) as salida:
        temporal = Path(salida.name)
    try:
        with gzip.open(temporal, "wt", encoding="utf-8") as escritura:
            json.dump(maquinas, escritura, separators=(",", ":"))
        os.replace(temporal, destino)
    finally:
        temporal.unlink(missing_ok=True)


def _leer_indice(archivo):
    with gzip.open(archivo, "rt", encoding="utf-8") as entrada:
        return json.load(entrada)


def catalogo_mame(version, informar, *, carpeta=None, descargar_catalogo=None):
    """Índice de la versión de MAME instalada. Se descarga una vez y queda guardado."""
    if not version:
        raise ValueError("No se identificó la versión del núcleo MAME instalado.")
    destino = Path(carpeta or _carpeta_catalogos()) / f"mame-{version}.json.gz"
    if destino.is_file():
        return _leer_indice(destino)
    if descargar_catalogo is None:
        from gestor_bios import descargar_catalogo
    with tempfile.TemporaryDirectory(prefix="tecnotics-catalogo-") as temporal:
        archivo = Path(temporal) / "mame.zip"
        descargar_catalogo(version, archivo, informar)
        informar(0, None, f"Leyendo el catálogo de MAME {version}…")
        with ZipFile(archivo) as comprimido:
            xml = next(i for i in comprimido.infolist() if i.filename.lower().endswith(".xml"))
            with comprimido.open(xml) as flujo:
                maquinas = leer_catalogo_xml(flujo)
    _guardar_indice(destino, maquinas)
    return maquinas


def catalogo_fbneo(informar, *, carpeta=None, abrir=None):
    """Índice del DAT oficial de FinalBurn Neo; se renueva cada 30 días."""
    destino = Path(carpeta or _carpeta_catalogos()) / "fbneo.json.gz"
    import time
    vigente = destino.is_file() and time.time() - destino.stat().st_mtime < 30 * 86400
    if vigente:
        return _leer_indice(destino)
    abrir = abrir or gestor_complementos._abrir_internet
    try:
        informar(0, None, "Descargando el catálogo oficial de FinalBurn Neo…")
        with tempfile.TemporaryDirectory(prefix="tecnotics-catalogo-") as temporal:
            archivo = Path(temporal) / "fbneo.dat"
            total = 0
            with abrir(URL_FBNEO, 30) as respuesta, archivo.open("wb") as salida:
                while bloque := respuesta.read(1024 * 1024):
                    total += len(bloque)
                    if total > LIMITE_FBNEO:
                        raise ValueError("El catálogo de FBNeo es más grande de lo esperado.")
                    salida.write(bloque)
            with archivo.open("rb") as flujo:
                maquinas = leer_catalogo_xml(flujo)
        if len(maquinas) < 1000:
            raise ValueError("El catálogo de FBNeo descargado está incompleto.")
        _guardar_indice(destino, maquinas)
        return maquinas
    except (OSError, ValueError, ET.ParseError):
        if destino.is_file():  # Sin internet: se usa la copia guardada aunque sea vieja.
            return _leer_indice(destino)
        raise


# ---------------------------------------------------------------- dependencias

# FBNeo no marca las versiones alternativas de algunas BIOS: basta una de ellas
# además de estos chips fijos (en MAME lo resuelve el «biosset» predeterminado).
OPCIONES_BIOS = {
    "neogeo": {"sm1.sm1", "sfix.sfix", "000-lo.lo"},
    "pgm": {"pgm_t01s.rom", "pgm_m01s.rom"},
}


def _cadena(catalogo, juego):
    cadena, actual = [], catalogo[juego]["p"]
    while actual and actual != juego and actual not in cadena and actual in catalogo:
        cadena.append(actual)
        actual = catalogo[actual]["p"]
    return cadena


def requisitos(catalogo, juego, *, dispositivos=True):
    """[(set, roms)] que el juego necesita fuera de su ZIP. None si no está en el catálogo.

    De los padres y la BIOS se exigen solo las ROM que el juego hereda («m»); de
    los dispositivos, todas. Cada ROM es (nombre, tamaño, crc, sha1, grupo): las de
    un mismo grupo son versiones alternativas y basta una.
    """
    juego = juego.casefold()
    if juego not in catalogo:
        return None
    cadena = _cadena(catalogo, juego)
    propias = {nombre: {(r[1], r[2]) for r in catalogo[nombre]["r"]} for nombre in cadena}
    por_set = {nombre: [] for nombre in cadena}
    vistas = set()
    for nombre, tamano, crc, sha1 in catalogo[juego].get("m", ()):
        if (tamano, crc) in vistas or not cadena:
            continue
        vistas.add((tamano, crc))
        dueno = next((c for c in cadena if (tamano, crc) in propias[c]), cadena[-1])
        fijos = OPCIONES_BIOS.get(dueno)
        grupo = dueno if fijos and not catalogo[dueno].get("o") and nombre.casefold() not in fijos else ""
        por_set[dueno].append((nombre, tamano, crc, sha1, grupo))
    resultado = [(nombre, por_set[nombre]) for nombre in cadena if por_set[nombre]]
    if not dispositivos:
        return resultado
    vistos = {juego, *cadena}
    pendientes = [d for nombre in (juego, *cadena) for d in catalogo[nombre]["v"]]
    while pendientes:
        nombre = pendientes.pop(0)
        if nombre in vistos or nombre not in catalogo:
            continue
        vistos.add(nombre)
        if catalogo[nombre]["r"]:
            resultado.append((nombre, [(*r, "") for r in catalogo[nombre]["r"]]))
        pendientes.extend(catalogo[nombre]["v"])
    return resultado


def piezas_de(catalogo, juego):
    """Nombres de los sets compartidos que necesita un juego."""
    lista = requisitos(catalogo, juego)
    return None if lista is None else [nombre for nombre, _ in lista]


def tipo_pieza(catalogo, juego, nombre):
    datos = catalogo[nombre]
    if datos["b"]:
        return "BIOS"
    if datos["x"]:
        return "dispositivo"
    return "juego padre"


def _crcs_zip(archivo):
    try:
        with ZipFile(archivo) as z:
            return {(i.file_size, f"{i.CRC:08x}") for i in z.infolist() if not i.is_dir()}
    except (BadZipFile, OSError, EOFError, ValueError):
        return None


def identificar_set(catalogo, rom):
    """Nombre corto del juego del catálogo que mejor coincide con el contenido del ZIP.

    Devuelve (nombre, descripción) si el ZIP contiene casi todos los chips propios de ese juego.
    Sirve para corregir ZIP con nombres largos ("JoJo's Venture (US).zip") que el emulador no reconoce.
    """
    contenido = _crcs_zip(rom) if Path(rom).suffix.lower() == ".zip" else None
    if not contenido:
        return None
    mejor, puntaje = None, 0.0
    for nombre, datos in catalogo.items():
        if datos.get("b") or datos.get("x") or not datos.get("r"):
            continue
        propias = {(r[1], r[2]) for r in datos["r"]}
        comunes = len(propias & contenido)
        if not comunes:
            continue
        # Se premia cubrir el juego completo y que el ZIP no traiga chips ajenos.
        valor = comunes / len(propias) + comunes / len(contenido) / 100
        if valor > puntaje:
            mejor, puntaje = nombre, valor
    if mejor is None or puntaje < 0.9:
        return None
    return mejor, catalogo[mejor].get("d", mejor)


EXTENSIONES_DISCO = {".img", ".iso", ".cue", ".ccd", ".bin", ".chd", ".mdf", ".mds", ".cdi", ".gdi"}


def pista_nombre(catalogo, rom):
    """Explica por qué el emulador no reconoce un archivo y qué nombre o versión buscar."""
    encontrado = identificar_set(catalogo, rom)
    if encontrado:
        codigo, descripcion = encontrado
        return {"sugerido": codigo,
                "motivo": f"El contenido es {descripcion}, pero el archivo debe llamarse {codigo}.zip. "
                          "Usa «Corregir nombre del archivo…»."}
    try:
        with ZipFile(rom) as z:
            discos = any(Path(n).suffix.lower() in EXTENSIONES_DISCO for n in z.namelist())
    except (BadZipFile, OSError, EOFError, ValueError):
        discos = False
    titulo = re.split(r"[\(\[]", Path(rom).stem)[0].strip().casefold()
    regiones = {"us": "usa", "usa": "usa", "eu": "europe", "europe": "europe", "jp": "japan", "japan": "japan",
                "asia": "asia", "world": "world"}
    region = next((v for k, v in regiones.items()
                   if re.search(rf"[\(\[,]\s*{k}\s*[\)\],]", Path(rom).stem, re.I)), None)
    candidatos = sorted((n for n, d in catalogo.items()
                         if len(titulo) >= 3 and not d.get("b") and not d.get("x")
                         and d.get("d", "").casefold().startswith(titulo)),
                        key=lambda n: (not (region and region in catalogo[n].get("d", "").casefold()),
                                       bool(catalogo[n].get("p")), n))[:3]
    if discos:
        texto = ("Este ZIP no es un juego arcade: trae una imagen de disco (CD) en lugar de los chips "
                 "que pide el emulador. No se puede reparar.")
    else:
        texto = ("El emulador no reconoce el nombre del archivo y su contenido no coincide con ningún "
                 "juego de su lista.")
    if candidatos:
        texto += (" Busca la versión arcade llamada " + " o ".join(f"{c}.zip" for c in candidatos)
                  + f" ({catalogo[candidatos[0]].get('d', candidatos[0])}).")
        padre = catalogo[candidatos[0]].get("p")
        if padre:
            texto += f" Esa versión necesita también {padre}.zip en la misma carpeta."
    return {"motivo": texto}


def buscar_set(nombre, carpetas):
    """Primer ZIP o 7z con ese nombre en las carpetas donde busca el emulador."""
    for carpeta in carpetas:
        for extension in (".zip", ".7z"):
            ruta = Path(carpeta) / f"{nombre}{extension}"
            if ruta.is_file():
                return ruta
    return None


def faltantes(roms, contenido):
    """Nombres de las ROM que no están; de cada grupo alternativo basta una."""
    faltan, grupos = [], {}
    for nombre, tamano, crc, _, grupo in roms:
        presente = (tamano, crc) in contenido
        if grupo:
            grupos.setdefault(grupo, [nombre, False])
            grupos[grupo][1] |= presente
        elif not presente:
            faltan.append(nombre)
    faltan.extend(f"{primero} (u otra versión)" for primero, hay in grupos.values() if not hay)
    return faltan


def revisar_pieza(pieza, carpetas, propio=frozenset()):
    """Completa estado y faltantes de una pieza. «propio» son las ROM del ZIP del juego,
    que en los sets «merged» ya trae dentro las del padre."""
    ruta = buscar_set(pieza.nombre, carpetas)
    if ruta is not None and ruta.suffix.lower() == ".7z":
        pieza.estado, pieza.detalle = "Presente (7z, sin verificar)", str(ruta)
        return pieza
    contenido = set(propio)
    if ruta is not None:
        leido = _crcs_zip(ruta)
        if leido is None:
            pieza.estado, pieza.faltan, pieza.detalle = "Dañada", [r[0] for r in pieza.roms], str(ruta)
            return pieza
        contenido |= leido
        pieza.detalle = str(ruta)
    pieza.faltan = faltantes(pieza.roms, contenido)
    if not pieza.faltan:
        pieza.estado = "Lista"
    else:
        pieza.estado = "Incompleta" if ruta is not None else "Falta"
    return pieza


def carpetas_busqueda(raiz, sistema, carpeta_juego):
    """Dónde busca cada emulador: la carpeta del juego y su carpeta de BIOS."""
    _, sub = SISTEMAS.get(sistema, ("mame", ""))
    bios = Path(raiz) / "bios"
    carpetas = [Path(carpeta_juego), bios / sub if sub else bios]
    if sub == "fbneo":
        carpetas.append(bios)
    return list(dict.fromkeys(carpetas))


def destino_piezas(raiz, sistema):
    _, sub = SISTEMAS.get(sistema, ("mame", ""))
    return Path(raiz) / "bios" / sub if sub else Path(raiz) / "bios"


def revisar_propio(catalogo, rom):
    """Pieza con los chips que deben ir dentro del ZIP del juego, si le falta alguno. None si está bien.

    Pasa con sets de otra versión del emulador: FBNeo dice «one of your romsets is missing files for
    THIS VERSION» (por ejemplo mvsc.zip sin mvsc.key o con un mvce.04a distinto).
    """
    rom = Path(rom)
    datos = catalogo.get(rom.stem.casefold())
    if datos is None or rom.suffix.lower() != ".zip" or not datos["r"]:
        return None
    contenido = _crcs_zip(rom)
    roms = [(*r, "") for r in datos["r"]]
    pieza = Pieza(rom.stem, datos["d"], PROPIO, roms, [rom.stem], detalle=str(rom))
    if contenido is None:
        pieza.estado, pieza.faltan = "Dañada", [r[0] for r in roms]
        return pieza
    pieza.faltan = faltantes(roms, contenido)
    if not pieza.faltan:
        return None
    pieza.estado = "Incompleta"
    return pieza


def revisar_juego(raiz, sistema, rom, catalogo):
    """Piezas del juego con su estado (el propio ZIP si le faltan chips, y las compartidas).
    None si el catálogo no lo conoce."""
    rom = Path(rom)
    lista = requisitos(catalogo, rom.stem, dispositivos=sistema not in SOLO_BIOS)
    if lista is None:
        return None
    carpetas = carpetas_busqueda(raiz, sistema, rom.parent)
    propio = (_crcs_zip(rom) or set()) if rom.suffix.lower() == ".zip" else set()
    piezas = [pieza for pieza in [revisar_propio(catalogo, rom)] if pieza is not None]
    for nombre, roms in lista:
        datos = catalogo[nombre]
        pieza = Pieza(datos["n"], datos["d"], tipo_pieza(catalogo, rom.stem, nombre), roms, [rom.stem])
        piezas.append(revisar_pieza(pieza, carpetas, propio))
    return piezas


def completo_en(catalogo, rom, carpetas):
    """True si el juego y todas sus piezas están completos según ese catálogo."""
    rom = Path(rom)
    lista = requisitos(catalogo, rom.stem)
    if lista is None or rom.suffix.lower() != ".zip":
        return False
    propio = _crcs_zip(rom)
    if propio is None or any((r[1], r[2]) not in propio for r in catalogo[rom.stem.casefold()]["r"]):
        return False
    return all(revisar_pieza(Pieza(nombre, "", "", roms), carpetas, propio).estado == "Lista"
               for nombre, roms in lista)


# ---------------------------------------------------------------- índice local

def indexar_chips(carpetas, informar, cancelar=None):
    """(tamaño, crc) → [(zip, miembro)] de todos los ZIP de las carpetas indicadas."""
    indice = {}
    archivos = []
    for base in carpetas:
        base = Path(base)
        if not base.is_dir():
            continue
        for carpeta, subcarpetas, nombres in os.walk(base):
            subcarpetas[:] = [s for s in subcarpetas if s.casefold() not in MEDIOS and not s.startswith(".")]
            archivos.extend(Path(carpeta) / n for n in nombres if n.casefold().endswith(".zip"))
    for numero, archivo in enumerate(archivos, 1):
        if cancelar is not None and cancelar.is_set():
            break
        if numero % 50 == 0:
            informar(numero, len(archivos), "Buscando piezas en tus archivos…")
        try:
            with ZipFile(archivo) as z:
                for info in z.infolist():
                    if not info.is_dir():
                        indice.setdefault((info.file_size, f"{info.CRC:08x}"), []).append((archivo, info.filename))
        except (BadZipFile, OSError, EOFError, ValueError):
            continue
    return indice


LIMITE_CHIP = 256 * 1024 * 1024


def _leer_verificado(origen, miembro, tamano, crc, sha1):
    """Bytes del chip si coinciden tamaño, CRC (y SHA-1 si el catálogo lo da); si no, None."""
    import hashlib
    if tamano > LIMITE_CHIP:
        return None
    try:
        with ZipFile(origen) as z, z.open(miembro) as entrada:
            datos = entrada.read(tamano + 1)
    except (BadZipFile, OSError, EOFError, RuntimeError, ValueError, zlib.error):
        return None
    if len(datos) != tamano or f"{zlib.crc32(datos):08x}" != crc:
        return None
    if sha1 and hashlib.sha1(datos).hexdigest() != sha1:
        return None
    return datos


def armar_pieza(pieza, indice, destino, respaldo):
    """Arma o completa el ZIP de una pieza con chips verificados. True si quedó completa.

    Si el ZIP ya existe (por ejemplo un juego padre de otra versión), conserva todo
    lo que tenía, añade solo los chips que faltan y antes guarda una copia en
    «respaldo». Nunca deja un ZIP a medias.
    """
    destino = Path(destino)
    actual = Path(pieza.detalle) if pieza.detalle and Path(pieza.detalle).suffix.lower() == ".zip" else None
    if actual is None or not actual.is_file():
        actual = destino / f"{pieza.nombre}.zip"
    existente = actual if actual.is_file() else None
    presentes = (_crcs_zip(existente) or set()) if existente else set()
    if existente and not presentes and _crcs_zip(existente) is None:
        return False
    nuevos, grupos = {}, {}
    for nombre, tamano, crc, sha1, grupo in pieza.roms:
        if (tamano, crc) in presentes:
            if grupo:
                grupos[grupo] = True
            continue
        if grupo and grupos.get(grupo):
            continue
        datos = next((d for origen, miembro in indice.get((tamano, crc), []) if origen != existente
                      for d in [_leer_verificado(origen, miembro, tamano, crc, sha1)] if d is not None), None)
        if datos is None:
            if grupo:
                grupos.setdefault(grupo, False)
                continue
            return False
        nuevos[nombre] = datos
        if grupo:
            grupos[grupo] = True
    if not all(grupos.values()):
        return False
    if not nuevos:
        return True
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=actual.parent if existente else destino, suffix=".tmp",
                                     delete=False) as salida:
        temporal = Path(salida.name)
    try:
        with ZipFile(temporal, "w", compression=ZIP_DEFLATED) as nuevo:
            usados = set()
            if existente:
                with ZipFile(existente) as viejo:
                    for info in viejo.infolist():
                        if not info.is_dir():
                            nuevo.writestr(info.filename, viejo.read(info))
                            usados.add(info.filename.casefold())
            for nombre, datos in nuevos.items():
                nombre_final = nombre if nombre.casefold() not in usados else f"tecnotics_{nombre}"
                nuevo.writestr(nombre_final, datos)
        contenido = _crcs_zip(temporal)
        if contenido is None or faltantes(pieza.roms, contenido):
            raise ValueError("No se pudo verificar el ZIP armado.")
        if existente:
            Path(respaldo).mkdir(parents=True, exist_ok=True)
            shutil.copy2(existente, Path(respaldo) / existente.name)
        os.replace(temporal, actual)
    except (OSError, ValueError, BadZipFile, zlib.error):
        return False
    finally:
        temporal.unlink(missing_ok=True)
    pieza.detalle = str(actual)
    return True


def armar_propio(pieza, indice, respaldo):
    """Rehace el ZIP del juego con los chips que pide el catálogo. True si quedó completo.

    Los chips correctos que ya tiene se conservan; los que faltan o tienen otro CRC se toman,
    verificados, de otros archivos (por ejemplo la versión MAME del mismo juego). Lo demás que
    traía el ZIP se mantiene. El original queda en «respaldo».
    """
    actual = Path(pieza.detalle)
    try:
        with ZipFile(actual) as viejo:
            miembros = [i for i in viejo.infolist() if not i.is_dir()]
            por_crc = {(i.file_size, f"{i.CRC:08x}"): i for i in miembros}
            nuevos = {}
            for nombre, tamano, crc, sha1, _ in pieza.roms:
                if (tamano, crc) in por_crc:
                    nuevos[nombre] = viejo.read(por_crc[(tamano, crc)])
                    continue
                datos = next((d for origen, miembro in indice.get((tamano, crc), [])
                              if Path(origen).resolve() != actual.resolve()
                              for d in [_leer_verificado(origen, miembro, tamano, crc, sha1)] if d is not None),
                             None)
                if datos is None:
                    return False
                nuevos[nombre] = datos
            requeridos = {nombre.casefold() for nombre in nuevos}
            resto = [(i.filename, viejo.read(i)) for i in miembros if i.filename.casefold() not in requeridos]
    except (BadZipFile, OSError, EOFError, ValueError, zlib.error):
        return False
    with tempfile.NamedTemporaryFile(dir=actual.parent, suffix=".tmp", delete=False) as salida:
        temporal = Path(salida.name)
    try:
        with ZipFile(temporal, "w", compression=ZIP_DEFLATED) as nuevo:
            for nombre, datos in nuevos.items():
                nuevo.writestr(nombre, datos)
            for nombre, datos in resto:
                nuevo.writestr(nombre, datos)
        contenido = _crcs_zip(temporal)
        if contenido is None or faltantes(pieza.roms, contenido):
            raise ValueError("No se pudo verificar el ZIP armado.")
        Path(respaldo).mkdir(parents=True, exist_ok=True)
        shutil.copy2(actual, Path(respaldo) / actual.name)
        os.replace(temporal, actual)
    except (OSError, ValueError, BadZipFile, zlib.error):
        return False
    finally:
        temporal.unlink(missing_ok=True)
    return True


# ---------------------------------------------------------------- reparación

def reparar_juegos(raiz, sistema, roms, catalogo, informar, *, extras=(), cancelar=None):
    """Arma las piezas que faltan para los juegos indicados. Devuelve las piezas revisadas."""
    raiz = Path(raiz)
    piezas = {}
    for rom in roms:
        for pieza in revisar_juego(raiz, sistema, rom, catalogo) or ():
            previa = piezas.setdefault(pieza.nombre.casefold(), pieza)
            if previa is pieza:
                continue
            # Cada clon hereda chips distintos del mismo padre: se suman los requisitos.
            previa.juegos.append(Path(rom).stem)
            if pieza.tipo == PROPIO:  # el ZIP del juego es a la vez padre de un clon: se rehace entero
                previa.tipo, previa.detalle, previa.descripcion = PROPIO, pieza.detalle, pieza.descripcion
            conocidas = {(r[1], r[2]) for r in previa.roms}
            previa.roms.extend(r for r in pieza.roms if (r[1], r[2]) not in conocidas)
            if pieza.estado != "Lista":
                previa.estado = pieza.estado if previa.estado == "Lista" else previa.estado
                previa.faltan = list(dict.fromkeys(previa.faltan + pieza.faltan))
    pendientes = [p for p in piezas.values() if p.estado in ("Falta", "Incompleta", "Dañada")]
    if not pendientes:
        return list(piezas.values())
    carpetas = [raiz / "roms", raiz / "bios", *map(Path, extras)]
    indice = indexar_chips(carpetas, informar, cancelar)
    destino = destino_piezas(raiz, sistema)
    respaldo = raiz / "user" / "tecnotics-gestor" / "respaldos-piezas" / datetime.now().strftime("%Y%m%d-%H%M%S")
    for numero, pieza in enumerate(pendientes, 1):
        if cancelar is not None and cancelar.is_set():
            break
        informar(numero, len(pendientes), f"Armando {pieza.nombre}.zip…")
        if pieza.estado == "Dañada":
            pieza.detalle = "El ZIP existente está dañado. Revísalo o reemplázalo a mano."
            continue
        armada = (armar_propio(pieza, indice, respaldo) if pieza.tipo == PROPIO
                  else armar_pieza(pieza, indice, destino, respaldo))
        if armada:
            pieza.estado, pieza.faltan = "Reparada", []
        elif pieza.tipo == PROPIO:
            pieza.faltan = [r[0] for r in pieza.roms if not indice.get((r[1], r[2]))] or pieza.faltan
            pieza.detalle = (f"{pieza.nombre}.zip es de otra versión del emulador y en tus archivos no están "
                             "los chips que faltan. Consigue el set completo de esta versión (FBNeo/MAME "
                             "actual) y reemplaza el archivo.")
        else:
            faltan = [r[0] for r in pieza.roms if not r[4] and not indice.get((r[1], r[2]))]
            pieza.faltan = faltan or pieza.faltan
            if pieza.estado == "Incompleta":
                pieza.detalle = (f"{pieza.detalle} es de otra versión. Reemplázalo por uno completo "
                                 "desde tu colección.")
            else:
                pieza.detalle = (f"Copia {pieza.nombre}.zip a {destino} desde tu colección. "
                                 "No hay una fuente legal para descargarlo.")
    return list(piezas.values())


def informe_texto(piezas):
    lineas = []
    for estado, titulo in (("Reparada", "Armadas con chips de tus archivos"),
                           ("Lista", "Ya estaban completas"),
                           ("Presente (7z, sin verificar)", "Presentes en 7z (no se pueden verificar)")):
        grupo = [p for p in piezas if p.estado == estado]
        if grupo:
            lineas.append(f"{titulo}: " + ", ".join(sorted(p.nombre for p in grupo)))
    faltan = [p for p in piezas if p.estado in ("Falta", "Incompleta", "Dañada")]
    if faltan:
        lineas.append("")
        lineas.append("Faltan (cópialas desde tu colección; no hay descarga legal):")
        for p in sorted(faltan, key=lambda p: (-len(p.juegos), p.nombre)):
            chips = ", ".join(p.faltan[:6]) + ("…" if len(p.faltan) > 6 else "")
            lineas.append(f"• {p.nombre}.zip ({p.tipo}: {p.descripcion}) — {len(p.juegos)} juego(s). "
                          f"Chips: {chips}")
            if p.tipo == PROPIO and p.detalle and not p.detalle.endswith(".zip"):
                lineas.append(f"  {p.detalle}")
    return "\n".join(lineas) or "Los juegos revisados no necesitan piezas compartidas."


# ---------------------------------------------------------------- otro núcleo

def catalogo_para(raiz, sistema, informar):
    """Catálogo que corresponde al emulador del sistema (MAME instalado o FBNeo)."""
    tipo, _ = SISTEMAS.get(sistema, ("mame", ""))
    if tipo == "fbneo":
        return catalogo_fbneo(informar)
    from gestor_bios import version_mame
    _, version = version_mame(Path(raiz))
    return catalogo_mame(version, informar)


def funciona_con_fbneo(raiz, rom, catalogo_fb):
    """True si el ZIP y sus piezas están completos para FinalBurn Neo.

    Muchos juegos que MAME rechaza por una pieza compartida (por ejemplo qsound
    en CPS2) arrancan en FBNeo, que no la exige.
    """
    rom = Path(rom)
    return completo_en(catalogo_fb, rom, carpetas_busqueda(raiz, "fbneo", rom.parent))


def copiar_a_fbneo(raiz, rom, catalogo_fb):
    """Copia el juego (y sus juegos padre de la misma carpeta) a roms/fbneo.

    No mueve ni borra nada: el original sigue en su sistema. Devuelve las rutas
    copiadas; si ya había un archivo con ese nombre en fbneo, no lo reemplaza.
    """
    raiz, rom = Path(raiz), Path(rom)
    destino = raiz / "roms" / "fbneo"
    destino.mkdir(parents=True, exist_ok=True)
    nombres = [rom.stem.casefold()] + [n for n in piezas_de(catalogo_fb, rom.stem) or ()
                                       if tipo_pieza(catalogo_fb, rom.stem, n) == "juego padre"]
    copiados = []
    for nombre in nombres:
        origen = rom if nombre == rom.stem.casefold() else buscar_set(catalogo_fb[nombre]["n"], [rom.parent])
        if origen is None:
            continue
        final = destino / origen.name
        if final.exists():
            continue
        with tempfile.NamedTemporaryFile(dir=destino, suffix=".tmp", delete=False) as salida:
            temporal = Path(salida.name)
        try:
            shutil.copyfile(origen, temporal)
            os.replace(temporal, final)
        finally:
            temporal.unlink(missing_ok=True)
        copiados.append(final)
    return copiados
