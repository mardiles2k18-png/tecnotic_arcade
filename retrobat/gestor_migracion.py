"""Comparación y copia de bibliotecas de RetroBat a otra instalación o a un respaldo."""
from copy import deepcopy
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time
import traceback
import unicodedata
import xml.etree.ElementTree as ET

from gestor_biblioteca import catalogo_juegos
from gestor_categorias import ESPECIALES, NOMBRES_ARCADE
from gestor_core import (ALIAS_SISTEMAS, CARPETAS_MULTIMEDIA, Sistema, catalogo_bios, copiar_archivo, nombre_seguro,
                         publicar, sistemas_instalados, archivo_sistemas_retrobat)
from gestor_duplicados import es_enlace_respaldo, marca_archivo, mismo_archivo, sha256
from gestor_estilos import Clasificador, NO_ES_JUEGO


CAMPOS_MEDIOS = frozenset({
    "image", "thumbnail", "marquee", "video", "manual", "fanart", "titleshot", "screenshot",
    "boxart", "boxback", "box3d", "cartridge", "wheel", "logo", "map", "bezel", "mix",
    "music", "audio", "sounds", "image2", "image3", "physicalmedia",
})
DESCRIPTORES = frozenset({".cue", ".gdi", ".m3u", ".m3u8", ".ccd", ".mds"})
SIN_CATEGORIA = "Sin categoría"
FORMATOS_RESPALDO = {
    "naomi": ".zip .7z .lst .dat",
    "naomi2": ".zip .7z .lst .dat",
    "atomiswave": ".zip .7z .lst .dat",
    "mame": ".zip .7z",
    "fbneo": ".zip .7z",
    "nes": ".nes .fds .zip .7z",
    "snes": ".sfc .smc .zip .7z",
    "n64": ".n64 .z64 .v64 .zip .7z",
    "gb": ".gb .zip .7z",
    "gbc": ".gbc .zip .7z",
    "gba": ".gba .zip .7z",
    "nds": ".nds .zip .7z",
    "megadrive": ".md .gen .smd .bin .zip .7z",
    "dreamcast": ".gdi .cdi .chd .cue .m3u",
    "saturn": ".cue .chd .m3u .ccd .mds",
    "psx": ".cue .chd .m3u .pbp .ccd .mds",
    "ps2": ".iso .chd .cso .gz",
    "psp": ".iso .cso .chd .pbp",
    "gamecube": ".iso .gcm .rvz .gcz",
    "wii": ".iso .wbfs .rvz .gcz",
    "wiiu": ".wua .wud .wux .rpx",
    "xbox": ".iso .xbe .cci",
    "xbox360": ".iso .xex",
}


@dataclass(frozen=True)
class JuegoMigracion:
    clave: str
    nombre: str
    estado: str
    _archivos: tuple = field(default=(), repr=False)
    _catalogo: object = field(default=None, repr=False)
    en_destino: bool = False
    categorias: tuple[str, ...] = (SIN_CATEGORIA,)


@dataclass(frozen=True)
class SistemaMigracion:
    clave: str
    nombre: str
    estado: str
    juegos: tuple
    bios_pendientes: int
    _bios: tuple = field(default=(), repr=False)
    _extra: tuple = field(default=(), repr=False)
    _destino: object = field(default=None, repr=False)
    _catalogo_destino: bytes | None = field(default=None, repr=False)
    _carpetas: tuple = field(default=(), repr=False)
    carpeta_origen: Path | None = None

    @property
    def categorias(self):
        grupos = defaultdict(list)
        for juego in self.juegos:
            for categoria in juego.categorias:
                grupos[categoria].append(juego)
        return dict(grupos)

    @property
    def conteo(self):
        return (
            sum(j.estado != "solo_destino" for j in self.juegos),
            sum(j.en_destino for j in self.juegos),
            sum(not j.en_destino or j.estado == "incompleto" for j in self.juegos),
        )

    @property
    def tiene_faltantes(self):
        return bool(self.bios_pendientes or self._extra or self._carpetas
                    or any(j.estado in {"faltante", "incompleto", "recursos"} for j in self.juegos))


@dataclass(frozen=True)
class Comparacion:
    origen: Path
    destino: Path
    sistemas: tuple
    avisos: tuple
    carpeta_respaldo: bool
    _bios_compartidas: tuple = field(default=(), repr=False)
    origen_retrobat: bool = True

    @property
    def bios_compartidas_pendientes(self):
        return len(self._bios_compartidas)


@dataclass(frozen=True)
class ArchivoMigracion:
    origen: Path
    destino: Path
    marca_origen: tuple
    marca_destino: tuple | None

    @property
    def bytes(self):
        return self.marca_origen[-1]


@dataclass(frozen=True)
class CatalogoMigracion:
    destino: Path
    original: bytes | None
    contenido: bytes


@dataclass(frozen=True)
class PlanMigracion:
    origen: Path
    destino: Path
    archivos: tuple
    catalogos: tuple
    avisos: tuple
    bytes_totales: int
    espacio_disponible: int
    carpeta_respaldo: bool


@dataclass(frozen=True)
class FalloMigracion:
    archivo: Path
    motivo: str


@dataclass(frozen=True)
class ResultadoMigracion:
    archivos: int
    catalogos: int
    respaldo: Path | None
    fallos: tuple = ()
    pendientes: int = 0
    detenida: str | None = None  # "usuario" o "errores" cuando la copia no llegó al final.
    bitacora: Path | None = None


class CopiaDetenida(Exception):
    """El usuario pidió detener la copia; lo ya copiado se conserva."""


PARCIAL = ".tecnotics-parcial"
DIARIO = "copiados.jsonl"
ERRORES_SEGUIDOS = 10


def _local(base, ruta):
    """Comprueba cada componente sin seguir enlaces ni uniones de Windows."""
    try:
        partes = ruta.relative_to(base).parts
    except ValueError:
        raise ValueError(f"La ruta está fuera de la instalación: {ruta}") from None
    actual = base
    for parte in partes:
        nombre_seguro(parte)
        actual /= parte
        try:
            info = actual.lstat()
        except FileNotFoundError:
            continue
        if es_enlace_respaldo(info) or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
            raise ValueError(f"La migración no puede usar un enlace o archivo especial: {actual}")
    return ruta


def _clave(ruta):
    return ruta.as_posix().casefold()


def _rutas_instalaciones(origen, destino):
    origen = Path(origen).resolve(strict=True)
    destino = Path(os.path.abspath(destino))
    if destino == Path(destino.anchor) and not (destino / "retrobat.exe").is_file():
        # La raíz de un disco contiene Windows, programas y enlaces del sistema: no es una carpeta de respaldo.
        raise ValueError(
            f"Elige una carpeta dentro del disco como destino, no el disco completo {destino.anchor} "
            f"(por ejemplo {destino.anchor}Sistemas Retrobat).")
    _local(Path(destino.anchor), destino)
    destino = destino.resolve()
    if origen.is_relative_to(destino) or destino.is_relative_to(origen):
        raise ValueError("El origen y el destino deben ser carpetas distintas y separadas.")
    if destino.exists() and not destino.is_dir():
        raise ValueError("El destino debe ser una carpeta.")
    origen_retrobat = _local(origen, origen / "retrobat.exe").is_file()
    carpeta_respaldo = not _local(destino, destino / "retrobat.exe").is_file()
    for base in (origen, destino):
        _local(base, base / "roms")
        _local(base, base / "bios")
    if origen_retrobat:
        _local(origen, archivo_sistemas_retrobat(origen))
        _local(origen, origen / "system" / "modules" / "rb_gui" / "bios_local.json")
    if not carpeta_respaldo:
        _local(destino, archivo_sistemas_retrobat(destino))
    return origen, destino, carpeta_respaldo, origen_retrobat


def _espacio_disponible(destino):
    for carpeta in (destino, *destino.parents):
        if carpeta.is_dir():
            return shutil.disk_usage(carpeta).free
    raise ValueError(f"No se puede acceder a la unidad de destino: {destino.anchor}")


def carpeta_migraciones(destino):
    """Carpeta del destino donde quedan las bitácoras y el diario de archivos copiados."""
    return _local(destino, destino / "user" / "tecnotics-gestor" / "migraciones")


def _huella_rapida(ruta):
    info = ruta.stat()
    return [info.st_size, info.st_mtime_ns]


def _leer_diario(destino):
    """Archivos que una migración anterior copió completos, aunque luego se haya detenido."""
    try:
        lineas = (carpeta_migraciones(destino) / DIARIO).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return {}
    diario = {}
    for linea in lineas:
        try:
            dato = json.loads(linea)
            diario[dato["destino"].casefold()] = (dato["origen"], dato["copia"])
        except (ValueError, KeyError, TypeError, AttributeError):
            continue  # Una línea cortada por un apagón no invalida las anteriores.
    return diario


def _comparador(raiz_destino, diario):
    """Evita releer los archivos que el diario registra como copiados y sin cambios desde entonces."""
    def iguales(origen, destino):
        try:
            registro = diario.get(_clave(destino.relative_to(raiz_destino)))
            if registro and destino.is_file() and registro == (_huella_rapida(origen), _huella_rapida(destino)):
                return True
        except (OSError, ValueError):
            pass
        return mismo_archivo(origen, destino)
    return iguales


def _entrada(carpeta, referencia):
    texto = referencia.strip().replace("\\", "/")
    if not texto or "://" in texto or texto.startswith("~/"):
        return None
    candidata = carpeta / texto
    # absolute() no resuelve enlaces. La comprobación de seguridad usa el camino léxico.
    candidata = Path(os.path.abspath(candidata))
    if not candidata.is_relative_to(carpeta) or candidata == carpeta:
        return None
    return _local(carpeta, candidata)


def _leer_catalogo(sistema):
    _local(sistema.carpeta, sistema.carpeta / "gamelist.xml")
    archivo, original, lista, nodos = catalogo_juegos(sistema)
    indice = {}
    for entradas in nodos.values():
        for etiqueta in entradas:
            relativa = _entrada(sistema.carpeta, etiqueta.findtext("path", ""))
            if relativa is not None:
                indice.setdefault(_clave(relativa.relative_to(sistema.carpeta)), []).append(etiqueta)
    return archivo, original, lista, indice


def _fichas_opcionales(sistema, avisos):
    try:
        return _leer_catalogo(sistema)[3]
    except (OSError, ValueError, ET.ParseError):
        avisos.append(f"{sistema.nombre}: no se pudieron leer las fichas para mostrar sus categorías.")
        return {}


def _inventario(sistema):
    juegos = {}
    if sistema is None or not sistema.carpeta.is_dir():
        return juegos
    for carpeta, dirs, archivos in os.walk(sistema.carpeta):
        carpeta = Path(carpeta)
        explorar = []
        elegibles = []
        for nombre in dirs:
            if nombre.startswith(".") or nombre.casefold() in CARPETAS_MULTIMEDIA:
                continue
            try:
                if es_enlace_respaldo((carpeta / nombre).lstat()):
                    continue  # Una unión o enlace de Windows no se recorre ni se copia.
            except OSError:
                continue
            ruta = _local(sistema.carpeta, carpeta / nombre)
            if ruta.suffix.casefold() in sistema.extensiones:
                elegibles.append(nombre)
            else:
                explorar.append(nombre)
        dirs[:] = explorar
        for nombre in elegibles + archivos:
            ruta = carpeta / nombre
            if ruta.suffix.casefold() not in sistema.extensiones or nombre.casefold() == "gamelist.xml":
                continue
            _local(sistema.carpeta, ruta)
            clave = _clave(ruta.relative_to(sistema.carpeta))
            if clave in juegos:
                raise ValueError(f"Hay dos juegos con la misma ruta en Windows: {ruta}")
            juegos[clave] = ruta

    componentes = set()
    for ruta in juegos.values():
        if ruta.suffix.casefold() not in DESCRIPTORES:
            continue
        try:
            for archivo in _dependencias(ruta, sistema):
                if not archivo.is_relative_to(ruta):
                    componentes.add(_clave(archivo.relative_to(sistema.carpeta)))
        except (OSError, ValueError):
            # La comparación del juego informará si la copia de origen tiene dependencias incompletas.
            continue
    for clave in componentes:
        juegos.pop(clave, None)
    return juegos


def _archivos(carpeta, base):
    if carpeta.is_file():
        yield _local(base, carpeta)
        return
    for actual, dirs, archivos in os.walk(carpeta):
        actual = Path(actual)
        for nombre in dirs:
            _local(base, actual / nombre)
        for nombre in archivos:
            yield _local(base, actual / nombre)


def _dependencias(ruta, sistema):
    carpeta = sistema.carpeta
    pendientes = [ruta]
    vistos = set()
    while pendientes:
        actual = pendientes.pop()
        if actual in vistos:
            continue
        vistos.add(actual)
        yield from _archivos(actual, carpeta)
        sufijo = actual.suffix.casefold()
        if not actual.is_file():
            continue
        if sistema.es_mame and sufijo in {".zip", ".7z"}:
            discos = _local(carpeta, actual.with_suffix(""))
            if discos.is_dir():
                pendientes.extend(p for p in _archivos(discos, carpeta) if p.suffix.lower() in {".chd", ".img"})
        if sufijo not in DESCRIPTORES:
            continue
        if sufijo in {".ccd", ".mds"}:
            extensiones = (".img", ".sub") if sufijo == ".ccd" else (".mdf",)
            referencias = [actual.with_suffix(ext).name for ext in extensiones if actual.with_suffix(ext).exists()]
        else:
            lineas = actual.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            if sufijo == ".cue":
                referencias = [m[0] or m[1] for m in re.findall(r'^\s*FILE\s+(?:"([^"]+)"|(\S+))', "\n".join(lineas), re.I | re.M)]
            elif sufijo == ".gdi":
                referencias = [m[0] or m[1] for m in re.findall(r'^\s*\d+\s+\d+\s+\d+\s+\d+\s+(?:"([^"]+)"|(\S+))', "\n".join(lineas), re.M)]
            else:
                referencias = [linea.strip().strip('"') for linea in lineas if linea.strip() and not linea.lstrip().startswith("#")]
        for referencia in referencias:
            ruta_ref = Path(referencia.replace("\\", "/"))
            if ruta_ref.is_absolute() or ruta_ref.drive:
                raise ValueError(f"La referencia absoluta de {actual.name} requiere ajuste manual: {referencia}")
            candidato = _entrada(carpeta, str(actual.parent / ruta_ref))
            if not candidato or not candidato.is_file():
                raise ValueError(f"Falta un archivo requerido por {actual.name}: {referencia}")
            pendientes.append(candidato)


def _candidato(origen, destino):
    marca_destino = marca_archivo(destino) if destino.is_file() else None
    if destino.exists() and marca_destino is None:
        raise ValueError(f"El destino está ocupado por una carpeta: {destino}")
    return ArchivoMigracion(origen, destino, marca_archivo(origen), marca_destino)


def _bios(origen, destino, sistema, datos, avisos, iguales=mismo_archivo):
    archivos = []
    for entrada in datos.get(sistema.identificador, {}).get("biosFiles", ()):
        ruta = str(entrada.get("file", "")).replace("\\", "/")
        local = _entrada(origen, ruta)
        if local is None or not local.is_relative_to(origen / "bios"):
            avisos.append(f"{sistema.nombre}: entrada de BIOS fuera de la carpeta bios: {ruta}")
            continue
        relativa = local.relative_to(origen)
        hacia = _local(destino, destino / relativa)
        if local.is_file():
            if not hacia.exists():
                archivos.append(_candidato(local, hacia))
            elif hacia.is_file() and not iguales(local, hacia):
                avisos.append(f"BIOS conservada en el destino: {relativa.as_posix()}")
    return tuple(archivos)


def _medio_origen(sistema, destino, nodo, campo, archivos, avisos):
    texto = campo.text or ""
    try:
        ruta = _entrada(sistema.carpeta, texto)
    except ValueError:
        ruta = None
    if not ruta or not ruta.is_file() or ruta.name.casefold() == "gamelist.xml":
        avisos.append(f"{nodo.findtext('name') or nodo.findtext('path')}: recurso no disponible: {texto}")
        return False
    relativa = ruta.relative_to(sistema.carpeta)
    nueva = _local(destino.carpeta, destino.carpeta / relativa)
    if nueva.is_dir():
        avisos.append(f"{nodo.findtext('name') or nodo.findtext('path')}: ruta de recurso ocupada: {relativa}")
        return False
    if not nueva.exists():
        archivos.append(_candidato(ruta, nueva))
    campo.text = "./" + relativa.as_posix()
    return True


def _ficha(sistema, destino, ruta, nodos, existentes, archivos, avisos, ruta_destino=None):
    if not nodos:
        return None
    origen = nodos[0]
    anterior = existentes[0] if existentes else None
    nuevo = deepcopy(anterior) if anterior is not None else deepcopy(origen)
    if anterior is None:
        relativa = ruta_destino.relative_to(destino.carpeta) if ruta_destino else ruta.relative_to(sistema.carpeta)
        nuevo.find("path").text = "./" + relativa.as_posix()
        for campo in list(nuevo):
            if campo.tag in CAMPOS_MEDIOS and not _medio_origen(sistema, destino, origen, campo, archivos, avisos):
                nuevo.remove(campo)
        return nuevo
    for campo in origen:
        if campo.tag == "path" or not (campo.text or "").strip():
            continue
        tiene = nuevo.find(campo.tag)
        copia = deepcopy(campo)
        if campo.tag in CAMPOS_MEDIOS:
            texto = (tiene.text or "").strip() if tiene is not None else ""
            referencia = _entrada(destino.carpeta, texto)
            if (referencia is not None and referencia.is_file()) or (texto and referencia is None):
                continue
            if not _medio_origen(sistema, destino, origen, copia, archivos, avisos):
                continue
        elif tiene is not None and (tiene.text or "").strip():
            continue
        if tiene is not None:
            nuevo.remove(tiene)
        nuevo.append(copia)
    return nuevo if ET.tostring(nuevo) != ET.tostring(anterior) else None


def _juego(origen, destino, clave, ruta, otra, fichas, fichas_destino, avisos, iguales=mismo_archivo):
    nodos = fichas.get(clave, ())
    titulo = (nodos[0].findtext("name") or ruta.stem) if nodos else ruta.stem
    if ruta.suffix.casefold() in {".lnk", ".url"}:
        avisos.append(f"{origen.nombre} · {titulo}: es un acceso directo, no el juego. Cópialo con «Cargar sistemas» eligiendo la carpeta donde está el juego: el Gestor copiará la carpeta completa.")
        return JuegoMigracion(clave, titulo, "no_compatible", en_destino=otra is not None)
    if origen.identificador == "teknoparrot":
        avisos.append(f"TeknoParrot · {titulo}: los ejecutables y perfiles deben revisarse en el destino.")
    try:
        paquete = tuple(dict.fromkeys(_dependencias(ruta, origen)))
    except (OSError, ValueError) as error:
        avisos.append(str(error))
        return JuegoMigracion(clave, titulo, "no_compatible", en_destino=otra is not None)
    archivos = []
    conflicto = False
    incompleto = False
    for archivo in paquete:
        hacia = destino.carpeta / archivo.relative_to(origen.carpeta)
        if otra is not None and archivo == ruta:
            hacia = otra
        elif otra is not None and ruta.is_dir() and archivo.is_relative_to(ruta):
            hacia = otra / archivo.relative_to(ruta)
        _local(destino.carpeta, hacia)
        if not hacia.is_file() or not iguales(archivo, hacia):
            registro = _candidato(archivo, hacia)
            conflicto |= registro.marca_destino is not None
            incompleto |= registro.marca_destino is None
            archivos.append(registro)
    medios = []
    clave_destino = _clave(otra.relative_to(destino.carpeta)) if otra else clave
    ficha = _ficha(origen, destino, ruta, nodos, fichas_destino.get(clave_destino, ()), medios, avisos, otra)
    estado = "conflicto" if conflicto else "faltante" if otra is None else "incompleto" if incompleto else (
        "recursos" if ficha is not None or medios or archivos else "igual")
    return JuegoMigracion(clave_destino, titulo, estado, tuple(archivos + medios), ficha, en_destino=otra is not None)


def _comparar_juegos(origen, destino, archivos_o, archivos_d, fichas_o, fichas_d, avisos, iguales=mismo_archivo,
                     *, clasificar=None):
    por_tamano = defaultdict(list)
    huellas = {}
    for clave, ruta in archivos_d.items():
        if ruta.suffix.casefold() not in DESCRIPTORES and ruta.is_file():
            por_tamano[ruta.stat().st_size].append((clave, ruta))

    def huella(ruta):
        if ruta not in huellas:
            huellas[ruta] = sha256(ruta)
        return huellas[ruta]

    usados = set(archivos_o) & set(archivos_d)
    juegos = []
    for clave, ruta in archivos_o.items():
        otra = archivos_d.get(clave)
        if otra is None and ruta.suffix.casefold() not in DESCRIPTORES and ruta.is_file():
            for clave_d, candidata in por_tamano[ruta.stat().st_size]:
                if clave_d not in usados and huella(ruta) == huella(candidata):
                    otra = candidata
                    usados.add(clave_d)
                    break
        juego = _juego(origen, destino, clave, ruta, otra, fichas_o, fichas_d, avisos, iguales)
        if clasificar:
            ficha_o = next(iter(fichas_o.get(clave, ())), None)
            ficha_d = next(iter(fichas_d.get(juego.clave, ())), None) if otra is not None else None
            juego = clasificar(origen, ruta, juego, ficha_o, ficha_d)
        juegos.append(juego)
    for clave, ruta in archivos_d.items():
        if clave in usados:
            continue
        juego = JuegoMigracion(clave, ruta.stem, "solo_destino", en_destino=True)
        ficha = next(iter(fichas_d.get(clave, ())), None)
        juegos.append(clasificar(destino, ruta, juego, ficha) if clasificar else juego)
    return juegos


def _clasificar_juegos(clasificador, avisos):
    especiales = {clave: nombre for clave, nombre, _ in ESPECIALES}
    fallos = set()

    def clasificar(sistema, ruta, juego, ficha, ficha_destino=None):
        fichas = [nodo for nodo in (ficha, ficha_destino) if nodo is not None]
        genero = next((texto for nodo in fichas if (texto := nodo.findtext("genre", "").strip())), "")
        nombre = next((texto for nodo in fichas if (texto := nodo.findtext("name", "").strip())), "")
        try:
            datos = clasificador.datos_arcade(sistema, ruta)
            estilo = clasificador.estilo(sistema, ruta, genero)
        except (OSError, ValueError, ET.ParseError):
            if sistema.identificador not in fallos:
                fallos.add(sistema.identificador)
                avisos.append(f"{sistema.nombre}: no se pudo leer la información de categoría de algunos juegos.")
            return replace(juego, nombre=nombre or juego.nombre, categorias=(genero or SIN_CATEGORIA,))
        nombre = nombre or estilo.titulo or (datos[0] if datos else juego.nombre)
        categorias = [NOMBRES_ARCADE.get(i) or clasificador.generos[i].nombre_en or clasificador.generos[i].nombre_es
                      for i in clasificador.principales(estilo)]
        categorias.extend(especiales[clave] for clave in clasificador.categorias(estilo) if clave in especiales)
        if estilo.no_juego:
            categorias = [NO_ES_JUEGO]
        elif not clasificador.principales(estilo) and (estilo.etiqueta or genero):
            categorias.insert(0, estilo.etiqueta or genero)
        return replace(juego, nombre=nombre, categorias=tuple(dict.fromkeys(categorias)) or (SIN_CATEGORIA,))

    return clasificar


def _medios_sistema(origen, destino):
    for carpeta in origen.carpeta.iterdir():
        if carpeta.name.casefold() not in CARPETAS_MULTIMEDIA:
            continue
        _local(origen.carpeta, carpeta)
        for medio in _archivos(carpeta, origen.carpeta):
            hacia = _local(destino.carpeta, destino.carpeta / medio.relative_to(origen.carpeta))
            if not hacia.exists():
                yield _candidato(medio, hacia)


def _carpeta_faltante(origen, destino, relativa):
    for archivo in _archivos(_local(origen, origen / relativa), origen):
        hacia = _local(destino, destino / archivo.relative_to(origen))
        if not hacia.exists():
            yield _candidato(archivo, hacia)


def _correspondencias(sistemas_o, sistemas_d):
    # es_systems.cfg también declara sistemas cuya carpeta aún no existe.
    por_carpetas = {(s.identificador, s.carpeta.name.casefold()): k for k, s in sistemas_d.items()}
    for clave, sistema in sistemas_o.items():
        destino = por_carpetas.get((sistema.identificador, sistema.carpeta.name.casefold()))
        if destino is None and clave in sistemas_d and sistemas_d[clave].identificador == sistema.identificador:
            destino = clave
        yield clave, destino


def _nombre_sistema(nombre):
    texto = unicodedata.normalize("NFKD", nombre.casefold())
    texto = re.sub(r"^(?:roms|games|juegos)\W+(?:de\W+)?", "", texto)
    return re.sub(r"[^a-z0-9]", "", texto)


def _biblioteca_externa(raiz, modelos, avisos, *, inferir=True):
    nombres = defaultdict(set)
    formatos = defaultdict(set)
    for clave, sistema in modelos.items():
        aliases = ALIAS_SISTEMAS.get(sistema.identificador, ())
        for nombre in (clave, sistema.nombre, sistema.carpeta.name, *aliases):
            nombres[_nombre_sistema(nombre)].add(clave)
        for extension in sistema.extensiones:
            formatos[extension].add(clave)

    def error_recorrido(error):
        avisos.append(str(error))

    sistemas = {}
    for directorio, subdirectorios, archivos in os.walk(raiz, onerror=error_recorrido):
        carpeta = Path(directorio)
        subdirectorios[:] = sorted(
            nombre for nombre in subdirectorios
            if not nombre.startswith(".")
            and nombre.casefold() not in CARPETAS_MULTIMEDIA | {"bios", "system", "respaldo_migracion"}
            and not es_enlace_respaldo((carpeta / nombre).lstat())
        )
        coincidencias = nombres.get(_nombre_sistema(carpeta.name), set())
        if not coincidencias and inferir:
            extensiones = {Path(nombre).suffix.casefold() for nombre in archivos}
            # Una extensión compartida por varios sistemas requiere un nombre de carpeta.
            candidatos = [formatos[e] for e in extensiones if e in formatos]
            if any(len(candidatos_extension) == 1 for candidatos_extension in candidatos):
                coincidencias = set.intersection(*candidatos)
        if len(coincidencias) != 1:
            if any(Path(nombre).suffix.casefold() in formatos for nombre in archivos):
                avisos.append(f"Identifica el sistema de «{carpeta}» con el nombre de su carpeta.")
            continue
        clave = next(iter(coincidencias))
        sistema = replace(modelos[clave], carpeta=carpeta)
        if not _inventario(sistema):
            continue
        if clave in sistemas:
            avisos.append(f"Para incorporar también «{carpeta}», selecciónala como origen por separado.")
        else:
            sistemas[clave] = sistema
        subdirectorios.clear()
    return sistemas


def comparar_instalaciones(origen, destino, informar=None, *, referencia=None, clasificar=False):
    origen, destino, carpeta_respaldo, origen_retrobat = _rutas_instalaciones(origen, destino)
    avisos = []
    sistemas_d = {} if carpeta_respaldo else sistemas_instalados(destino)
    if origen_retrobat:
        sistemas_o = sistemas_instalados(origen)
    else:
        modelos = sistemas_d
        if carpeta_respaldo:
            modelos = {clave: Sistema(clave, clave, Path(clave), frozenset(formatos.split()))
                       for clave, formatos in FORMATOS_RESPALDO.items()}
            if referencia and (referencia / "retrobat.exe").is_file():
                modelos.update(sistemas_instalados(referencia))
        sistemas_o = _biblioteca_externa(origen, modelos, avisos)
    if carpeta_respaldo:
        existentes = _biblioteca_externa(destino, sistemas_o, avisos, inferir=False) if destino.is_dir() else {}
        sistemas_d = {
            clave: existentes.get(clave) or replace(sistema, carpeta=destino / (
                sistema.carpeta.relative_to(origen) if origen_retrobat else Path("roms") / modelos[clave].carpeta.name))
            for clave, sistema in sistemas_o.items()
        }
    datos_bios = catalogo_bios(origen) if origen_retrobat else {}
    iguales = _comparador(destino, _leer_diario(destino))
    resultados = []
    vistos = set()
    clasificador = clasificar_juego = None
    if clasificar and (sistemas_o or sistemas_d):
        if informar:
            informar(0, len(sistemas_o), "Cargando los catálogos de categorías…")
        raices = tuple(dict.fromkeys(raiz for raiz in (origen if origen_retrobat else None,
                                                      destino if not carpeta_respaldo else None, referencia) if raiz))
        clasificador = Clasificador(raices[0] if raices else origen, raices_alternas=raices[1:],
                                    recursos_en_linea=True)
        clasificar_juego = _clasificar_juegos(clasificador, avisos)
    for i, (clave, clave_d) in enumerate(_correspondencias(sistemas_o, sistemas_d)):
        if informar:
            informar(i + 1, len(sistemas_o), "Comparando sistemas y juegos…")
        s = sistemas_o[clave]
        _local(origen, s.carpeta)
        archivos_o = _inventario(s)
        if not archivos_o:
            continue
        d = sistemas_d.get(clave_d)
        if d is None:
            avisos.append(f"{s.nombre}: el sistema no está definido en el RetroBat de destino.")
            juegos = tuple(JuegoMigracion(k, ruta.stem, "no_disponible") for k, ruta in sorted(archivos_o.items()))
            if clasificar_juego:
                fichas_o = _fichas_opcionales(s, avisos)
                juegos = tuple(clasificar_juego(s, archivos_o[j.clave], j,
                                                next(iter(fichas_o.get(j.clave, ())), None)) for j in juegos)
            resultados.append(SistemaMigracion(clave, s.nombre, "no_compatible", juegos, 0))
            continue
        _local(destino, d.carpeta)
        vistos.add(clave_d)
        archivos_d = _inventario(d)
        _, _, _, fichas_o = _leer_catalogo(s)
        _, catalogo_d, _, fichas_d = _leer_catalogo(d)
        bios = _bios(origen, destino, s, datos_bios, avisos, iguales) if origen_retrobat else ()
        juegos = _comparar_juegos(s, d, archivos_o, archivos_d, fichas_o, fichas_d, avisos, iguales,
                                 clasificar=clasificar_juego)
        extras = list(_medios_sistema(s, d))
        cargas = Path("system") / "loadingscreens"
        extras.extend(_carpeta_faltante(origen, destino, cargas / s.identificador))
        extras.extend(_carpeta_faltante(origen, destino, cargas / (s.identificador + ".mp4")))
        carpetas = []
        for clave_ficha, nodos in fichas_o.items():
            if nodos[0].tag != "folder":
                continue
            ruta = _entrada(s.carpeta, nodos[0].findtext("path", ""))
            if ruta is not None and any(k.startswith(clave_ficha + "/") for k in archivos_o):
                ficha = _ficha(s, d, ruta, nodos, fichas_d.get(clave_ficha, ()), extras, avisos)
                if ficha is not None:
                    carpetas.append((clave_ficha, ficha))
        estado = "faltante" if not archivos_d else (
            "diferente" if bios or extras or carpetas or any(j.estado != "igual" for j in juegos) else "igual")
        resultados.append(SistemaMigracion(clave, s.nombre, estado,
                                           tuple(sorted(juegos, key=lambda j: j.nombre.casefold())),
                                           len(bios), bios, tuple(extras), d, catalogo_d, tuple(carpetas), s.carpeta))
    for clave, d in sistemas_d.items():
        if clave not in vistos:
            _local(destino, d.carpeta)
            archivos = _inventario(d)
            if archivos:
                juegos = tuple(JuegoMigracion(k, r.stem, "solo_destino", en_destino=True) for k, r in sorted(archivos.items()))
                if clasificar_juego:
                    fichas = _fichas_opcionales(d, avisos)
                    juegos = tuple(clasificar_juego(d, archivos[j.clave], j,
                                                    next(iter(fichas.get(j.clave, ())), None)) for j in juegos)
                resultados.append(SistemaMigracion(clave, d.nombre, "solo_destino", juegos, 0))
    if clasificador and clasificador.faltan:
        avisos.append("Algunos títulos o categorías pueden faltar. No se pudieron cargar estas listas: "
                      + ", ".join(sorted(clasificador.faltan)) + ".")
    bios_compartidas = tuple(_carpeta_faltante(origen, destino, Path("bios")))
    return Comparacion(origen, destino, tuple(sorted(resultados, key=lambda s: s.nombre.casefold())),
                       tuple(dict.fromkeys(avisos)), carpeta_respaldo, bios_compartidas, origen_retrobat)


def _mezclar_catalogo(sistema, fichas):
    destino, original, lista, existentes = _leer_catalogo(sistema._destino)
    if original != sistema._catalogo_destino:
        raise ValueError(f"RetroBat modificó {destino}. Vuelve a comparar antes de migrar.")
    for clave, nueva in fichas:
        candidatas = existentes.get(clave, ())
        if candidatas:
            anterior = candidatas[0]
            indice = list(lista).index(anterior)
            lista.remove(anterior)
            lista.insert(indice, nueva)
        else:
            lista.append(nueva)
    return CatalogoMigracion(destino, original, ET.tostring(lista, encoding="utf-8", xml_declaration=True))


def preparar_migracion(comparacion, seleccion, reemplazos=(), *, incluir_bios_compartidas=False):
    archivos = {}
    catalogos = []
    avisos = list(comparacion.avisos)
    reemplazos = set(reemplazos)

    def agregar(registro):
        clave = _clave(registro.destino)
        anterior = archivos.setdefault(clave, registro)
        if registro != anterior and not mismo_archivo(anterior.origen, registro.origen):
            raise ValueError(f"Dos archivos seleccionados compiten por {registro.destino}.")

    for sistema in comparacion.sistemas:
        if sistema.clave not in seleccion or sistema.estado in {"no_compatible", "solo_destino"}:
            continue
        elegidos = seleccion[sistema.clave]
        fichas = []
        for juego in sistema.juegos:
            if elegidos is not None and juego.clave not in elegidos:
                continue
            if juego.estado == "conflicto" and (sistema.clave, juego.clave) not in reemplazos:
                avisos.append(f"{sistema.nombre} · {juego.nombre}: se conserva el archivo del destino.")
                continue
            if juego.estado not in {"faltante", "incompleto", "conflicto", "recursos"}:
                continue
            for archivo in juego._archivos:
                agregar(archivo)
            if juego._catalogo is not None:
                fichas.append((juego.clave, juego._catalogo))
        for bios in sistema._bios:
            agregar(bios)
        if elegidos is None:
            for medio in sistema._extra:
                agregar(medio)
            fichas.extend(sistema._carpetas)
        if fichas:
            catalogos.append(_mezclar_catalogo(sistema, fichas))
    if incluir_bios_compartidas:
        for bios in comparacion._bios_compartidas:
            agregar(bios)
    archivos = tuple(archivos.values())
    bytes_totales = sum(a.bytes + (a.marca_destino[-1] if a.marca_destino else 0) for a in archivos)
    bytes_totales += sum(len(c.contenido) + len(c.original or b"") for c in catalogos)
    return PlanMigracion(comparacion.origen, comparacion.destino, archivos, tuple(catalogos),
                         tuple(dict.fromkeys(avisos)), bytes_totales, _espacio_disponible(comparacion.destino),
                         comparacion.carpeta_respaldo)




def _describir(error):
    if isinstance(error, PermissionError):
        return f"Acceso denegado (otro programa o el antivirus puede estar usando el archivo): {error}"
    if isinstance(error, FileNotFoundError):
        return f"El archivo ya no está disponible: {error}"
    if _sin_espacio(error):
        return f"El destino se quedó sin espacio: {error}"
    if isinstance(error, OSError) and getattr(error, "winerror", None) in {23, 483, 1117}:
        return f"Error de lectura o escritura en el disco: {error}"
    return str(error) or type(error).__name__


def _sin_espacio(error):
    return isinstance(error, OSError) and (error.errno == 28 or getattr(error, "winerror", None) in {39, 112})


def _reintentar(accion, intentos=5):
    for intento in range(intentos):
        try:
            return accion()
        except PermissionError:
            # El antivirus suele revisar el archivo recién escrito y lo bloquea unos instantes.
            if intento == intentos - 1:
                raise
            time.sleep(0.5 * (intento + 1))


def _borrar(ruta):
    try:
        ruta.unlink(missing_ok=True)
    except OSError:
        pass


class _Bitacora:
    """Registro legible de la copia y diario de archivos terminados, escritos a medida que avanza."""

    def __init__(self, carpeta):
        self.ruta = carpeta / f"migracion-{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
        self._texto = self._abrir(self.ruta)
        self._diario = self._abrir(carpeta / DIARIO)
        if self._texto is None:
            self.ruta = None

    @staticmethod
    def _abrir(ruta):
        try:
            return open(ruta, "a", encoding="utf-8")
        except OSError:
            return None

    @staticmethod
    def _guardar(archivo, texto):
        if archivo is not None:
            try:
                archivo.write(texto + "\n")
                archivo.flush()
            except OSError:
                pass

    def anotar(self, texto):
        self._guardar(self._texto, f"{datetime.now():%Y-%m-%d %H:%M:%S}  {texto}")

    def copiado(self, relativa, origen, destino):
        try:
            dato = {"destino": relativa, "origen": _huella_rapida(origen), "copia": _huella_rapida(destino)}
        except OSError:
            return
        self._guardar(self._diario, json.dumps(dato, ensure_ascii=False))

    def cerrar(self):
        for archivo in (self._texto, self._diario):
            if archivo is not None:
                try:
                    archivo.close()
                except OSError:
                    pass


def aplicar_migracion(plan, informar=None, *, detener=None):
    """Copia archivo por archivo: lo terminado se conserva aunque la copia falle o se detenga.

    Un error en un archivo se anota en la bitácora y la copia sigue con el siguiente. Al volver
    a comparar, el diario evita releer lo ya copiado y solo quedan pendientes los que faltan.
    """
    origen, destino, carpeta_respaldo, _ = _rutas_instalaciones(plan.origen, plan.destino)
    if carpeta_respaldo != plan.carpeta_respaldo:
        raise ValueError("Cambió el tipo de destino. Vuelve a comparar antes de copiar.")
    if _espacio_disponible(destino) < plan.bytes_totales:
        raise OSError("El destino no tiene espacio suficiente para la migración y sus respaldos.")
    if not plan.archivos and not plan.catalogos:
        return ResultadoMigracion(0, 0, None)

    def comprobar(archivo):
        actual = _local(destino, archivo.destino)
        if ((marca_archivo(actual) if actual.exists() else None) != archivo.marca_destino
                or marca_archivo(_local(origen, archivo.origen)) != archivo.marca_origen):
            raise ValueError(f"El archivo cambió después de comparar; se dejó sin tocar: {archivo.destino}")

    def comprobar_catalogo(catalogo):
        ruta = _local(destino, catalogo.destino)
        actual = ruta.read_bytes() if ruta.exists() else None
        if actual != catalogo.original:
            raise ValueError(f"El catálogo cambió después de preparar la copia; se dejó sin tocar: {ruta}")

    hechos = 0

    def mostrar():
        if informar:
            informar(hechos, plan.bytes_totales, "Copiando archivos de RetroBat…")

    def avanzar(n):
        nonlocal hechos
        if detener is not None and detener():
            raise CopiaDetenida
        hechos += n
        mostrar()

    respaldo = None

    def instalar(nuevo, actual, reemplazar, validar, dato):
        nonlocal respaldo
        validar(dato)
        if reemplazar:
            if respaldo is None:
                base = _local(destino, destino / "user" / "tecnotics-gestor" / "respaldos-migracion")
                base.mkdir(parents=True, exist_ok=True)
                respaldo = Path(tempfile.mkdtemp(prefix="migracion-", dir=base))
            copia = respaldo / actual.relative_to(destino)
            copia.parent.mkdir(parents=True, exist_ok=True)
            copiar_archivo(actual, copia, avanzar)
            validar(dato)
            _reintentar(lambda: nuevo.replace(actual))
        else:
            _reintentar(lambda: publicar(nuevo, actual))

    destino.mkdir(parents=True, exist_ok=True)
    carpeta = carpeta_migraciones(destino)
    carpeta.mkdir(parents=True, exist_ok=True)
    bitacora = _Bitacora(carpeta)
    total = len(plan.archivos)
    copiados = catalogos = con_error = 0
    fallos = []
    detenida = None
    seguidos = 0
    bitacora.anotar(f"Inicio: de {origen} a {destino} · {total} archivos y {len(plan.catalogos)} catálogos "
                    f"· {plan.bytes_totales / 2 ** 30:,.1f} GiB.")

    def fallar(etiqueta, ruta, error, inicio, tamano):
        nonlocal hechos
        motivo = _describir(error)
        fallos.append(FalloMigracion(ruta, motivo))
        bitacora.anotar(f"ERROR {etiqueta} {ruta.relative_to(destino).as_posix()}: {motivo}")
        if not isinstance(error, (OSError, ValueError)):
            bitacora.anotar(traceback.format_exc().rstrip())
        hechos = inicio + tamano
        mostrar()

    try:
        for numero, archivo in enumerate(plan.archivos, 1):
            relativa = archivo.destino.relative_to(destino).as_posix()
            parcial = archivo.destino.with_name(archivo.destino.name + PARCIAL)
            inicio = hechos
            try:
                if detener is not None and detener():
                    raise CopiaDetenida
                comprobar(archivo)
                _local(destino, parcial)
                archivo.destino.parent.mkdir(parents=True, exist_ok=True)
                copiar_archivo(archivo.origen, parcial, avanzar)
                comprobar(archivo)
                instalar(parcial, archivo.destino, archivo.marca_destino is not None, comprobar, archivo)
            except CopiaDetenida:
                _borrar(parcial)
                detenida = "usuario"
                bitacora.anotar(f"Detenida por el usuario en {numero}/{total}: {relativa} quedó pendiente.")
                break
            except Exception as error:  # Un archivo con problemas no debe perder el resto de la copia.
                _borrar(parcial)
                con_error += 1
                fallar(f"{numero}/{total}", archivo.destino, error, inicio,
                       archivo.bytes + (archivo.marca_destino[-1] if archivo.marca_destino else 0))
                seguidos += 1
                if _sin_espacio(error) or seguidos >= ERRORES_SEGUIDOS or not origen.is_dir() or not destino.is_dir():
                    detenida = "errores"
                    bitacora.anotar("Copia detenida: el disco se llenó, se desconectó o fallaron "
                                    f"{seguidos} archivos seguidos.")
                    break
                continue
            seguidos = 0
            copiados += 1
            bitacora.copiado(relativa, archivo.origen, archivo.destino)
            bitacora.anotar(f"Copiado {numero}/{total} {relativa}")

        if detenida is None:
            for catalogo in plan.catalogos:
                parcial = catalogo.destino.with_name(catalogo.destino.name + PARCIAL)
                inicio = hechos
                try:
                    comprobar_catalogo(catalogo)
                    catalogo.destino.parent.mkdir(parents=True, exist_ok=True)
                    _local(destino, parcial).write_bytes(catalogo.contenido)
                    avanzar(len(catalogo.contenido))
                    instalar(parcial, catalogo.destino, catalogo.original is not None, comprobar_catalogo, catalogo)
                except CopiaDetenida:
                    _borrar(parcial)
                    detenida = "usuario"
                    break
                except Exception as error:
                    _borrar(parcial)
                    fallar("ficha", catalogo.destino, error, inicio,
                           len(catalogo.contenido) + len(catalogo.original or b""))
                    continue
                catalogos += 1
                bitacora.anotar(f"Fichas actualizadas: {catalogo.destino.relative_to(destino).as_posix()}")
        if detenida is not None:
            bitacora.anotar("Las fichas (gamelist.xml) se completarán al retomar la migración.")
    finally:
        pendientes = total - copiados - con_error
        bitacora.anotar(f"Fin: {copiados} copiados · {len(fallos)} con error · {pendientes} pendientes "
                        f"· {catalogos} catálogos.")
        bitacora.cerrar()
    return ResultadoMigracion(copiados, catalogos, respaldo, tuple(fallos), pendientes, detenida, bitacora.ruta)
