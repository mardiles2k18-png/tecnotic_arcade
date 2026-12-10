"""Estilo de cada juego (Fighting, Casino, Shoot'em Up…), común a Categorías, Biblioteca y Cargar sistemas.

De dónde sale el estilo, en este orden:
1. La ficha del juego (`<genre>` de gamelist.xml) en RetroBat o en la carpeta de origen.
2. Arcade (MAME, FBNeo…): catver.ini de Progetto-SNAPS (AntoPISA), por nombre de ROM; los clones
   usan el estilo de su juego original (arcaderoms.xml de RetroBat).
3. Consolas: las listas de estilos de libretro-database (metadat/genre), por nombre No-Intro o CRC.

Las listas 2 y 3 se descargan cuando hacen falta y se guardan en
%LOCALAPPDATA%\\Tecnotics\\Gestor\\complementos\\estilos para usarlas sin internet. Se renuevan cada 30 días.
"""
from dataclasses import dataclass
import http.client
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import quote, urlparse
import xml.etree.ElementTree as ET
import zipfile
import zlib

import gestor_complementos
from gestor_categorias import (GENEROS_EXCLUIDOS, NOMBRES_ARCADE, RUN_AND_GUN, _es_arcade, _recurso, cargar_arcade,
                               cargar_generos, clave_titulo, ids_de_genero, titulo_base)

CATVER_URL = "https://raw.githubusercontent.com/AntoPISA/MAME_SupportFiles/main/catver.ini/catver.ini"
LIBRETRO_URL = "https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/genre/"
GENEROS_URL = "https://raw.githubusercontent.com/RetroBat-Official/EmulationStation/master/resources/genres.xml"
ARCADE_URL = ("https://raw.githubusercontent.com/RetroBat-Official/retrobat/main/"
              "system/templates/emulationstation/arcaderoms.xml")
VIGENCIA = 30 * 24 * 3600
REINTENTO = 6 * 3600  # tras una descarga fallida no se vuelve a intentar en 6 horas
LIMITE = 20_000_000
SIN_ESTILO = "Sin estilo"
NO_ES_JUEGO = "No es un juego"

# Sistema de RetroBat → lista de estilos de libretro-database.
DATS_LIBRETRO = {
    "nes": "Nintendo - Nintendo Entertainment System.dat",
    "famicom": "Nintendo - Nintendo Entertainment System.dat",
    "fds": "Nintendo - Family Computer Disk System.dat",
    "snes": "Nintendo - Super Nintendo Entertainment System.dat",
    "sfc": "Nintendo - Super Nintendo Entertainment System.dat",
    "satellaview": "Nintendo - Satellaview.dat",
    "sufami": "Nintendo - Sufami Turbo.dat",
    "n64": "Nintendo - Nintendo 64.dat",
    "n64dd": "Nintendo - Nintendo 64DD.dat",
    "gb": "Nintendo - Game Boy.dat",
    "gbc": "Nintendo - Game Boy Color.dat",
    "gba": "Nintendo - Game Boy Advance.dat",
    "nds": "Nintendo - Nintendo DS.dat",
    "3ds": "Nintendo - Nintendo 3DS.dat",
    "virtualboy": "Nintendo - Virtual Boy.dat",
    "megadrive": "Sega - Mega Drive - Genesis.dat",
    "genesis": "Sega - Mega Drive - Genesis.dat",
    "mastersystem": "Sega - Master System - Mark III.dat",
    "gamegear": "Sega - Game Gear.dat",
    "sega32x": "Sega - 32X.dat",
    "sg1000": "Sega - SG-1000.dat",
    "pcengine": "NEC - PC Engine - TurboGrafx 16.dat",
    "tg16": "NEC - PC Engine - TurboGrafx 16.dat",
    "supergrafx": "NEC - PC Engine SuperGrafx.dat",
    "atari2600": "Atari - 2600.dat",
    "atari5200": "Atari - 5200.dat",
    "atari7800": "Atari - 7800.dat",
    "jaguar": "Atari - Jaguar.dat",
    "lynx": "Atari - Lynx.dat",
    "atarilynx": "Atari - Lynx.dat",
    "colecovision": "Coleco - ColecoVision.dat",
    "intellivision": "Mattel - Intellivision.dat",
    "vectrex": "GCE - Vectrex.dat",
    "odyssey2": "Magnavox - Odyssey2.dat",
    "msx": "Microsoft - MSX.dat",
    "msx1": "Microsoft - MSX.dat",
    "msx2": "Microsoft - MSX2.dat",
    "ngp": "SNK - Neo Geo Pocket.dat",
    "ngpc": "SNK - Neo Geo Pocket Color.dat",
    "wswan": "Bandai - WonderSwan.dat",
    "wswanc": "Bandai - WonderSwan Color.dat",
    "psp": "Sony - PlayStation Portable.dat",
    "channelf": "Fairchild - Channel F.dat",
    "supervision": "Watara - Supervision.dat",
}

# Estilos de libretro → id de genres.xml (sus nombres no siempre coinciden: «Fighting» es Lucha, no deporte).
LIBRETRO_A_GENERO = {
    "fighting": 14, "beat'em up": 1, "shoot'em up": 79, "shooter": 2646, "platform": 7, "racing": 28,
    "sports": 685, "puzzle": 26, "role-playing (rpg)": 8, "gambling": 320, "casino": 320, "board": 33,
    "quiz": 2649, "adult": 413, "action": 10, "adventure": 13, "strategy": 27, "simulation": 40,
    "pinball": 31, "music": 425, "educational": 30, "compilation": 34, "card": 42,
    "music / dancing": 425, "sports with animals": 2650, "hunting and fishing": 2648, "various": 39,
    "casual game": 171, "lightgun shooter": 32,
}

# catver.ini: «Arriba / Abajo» → ids de genres.xml. Primero se busca la pareja y luego solo «Arriba».
CATVER_SUB = {
    ("fighter", "2.5d"): (1,), ("fighter", "scrolling"): (1,), ("platform", "fighter scrolling"): (1,),
    ("platform", "shooter scrolling"): (2646, 3026),  # Metal Slug y similares: Run and Gun
    ("shooter", "flying vertical"): (79, 2851), ("shooter", "flying horizontal"): (79, 2870),
    ("shooter", "flying diagonal"): (79, 2955), ("shooter", "flying"): (79,),
    ("shooter", "walking"): (2646, 3026), ("shooter", "run and gun"): (2646, 3026),
    ("tabletop", "mahjong"): (33,), ("tabletop", "hanafuda"): (42,),
    ("electromechanical", "pinball"): (31,),
    ("ball & paddle", ""): (10, 2917), ("climbing", ""): (10, 2909), ("maze", ""): (10, 2937),
}
CATVER_TOP = {
    "slot machine": (320,), "gambling": (320,), "casino": (320,), "electromechanical": (320,),
    "medal game": (320,), "fighter": (14,), "shooter": (2646,), "platform": (7,), "driving": (28,),
    "racing": (28,), "sports": (685,), "puzzle": (26,), "quiz": (2649,), "tabletop": (33,),
    "board game": (33,), "music game": (425,), "rhythm": (425,), "multigame": (34,), "multiplay": (34,),
    "misc.": (39,), "whac-a-mole": (39,), "redemption game": (39,), "action": (10,),
    "card games": (42,), "simulation": (40,), "luna park": (39,),
    "handheld": (10,), "electronic game": (10,),  # juegos LCD (Game & Watch y similares)
}
CATVER_NO_JUEGO = {"system", "computer", "game console", "musical instrument", "utilities",
                   "calculator", "telephone", "printer", "device", "watch", "touchscreen",
                   "musical instrument accessory", "music player", "player", "tablet", "medical equipment",
                   "digital camera", "robot", "road indicator", "radio", "tv bundle", "digital simulator",
                   "computer graphic workstation"}
PRIORIDAD = (14, 1, 79, 2646, 7, 28, 685, 26, 320, 10, 13, 8, 27, 40, 31, 425, 2649, 33, 42, 34, 30, 171,
             2648, 2650, 3511, 39)


@dataclass(frozen=True)
class Estilo:
    ids: frozenset = frozenset()
    vertical: bool = False
    adulto: bool = False
    no_juego: bool = False
    fuente: str = ""  # «ficha», «catver», «libretro» o «» (sin datos)
    etiqueta: str = ""  # categoría del catálogo si no existe en la lista de géneros de RetroBat
    titulo: str = ""


def carpeta_estilos():
    return gestor_complementos.carpeta_complementos() / "estilos"


def _descargar(url, destino, abrir):
    partes = urlparse(url)
    if partes.scheme != "https" or partes.hostname != "raw.githubusercontent.com":
        raise ValueError("Solo se descargan listas de estilos desde GitHub.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False, suffix=".tmp") as salida:
        temporal = Path(salida.name)
        try:
            total = 0
            with abrir(url, 15) as respuesta:
                while bloque := respuesta.read(1024 * 1024):
                    total += len(bloque)
                    if total > LIMITE:
                        raise ValueError("La lista de estilos es más grande de lo esperado.")
                    salida.write(bloque)
        except BaseException:
            salida.close()
            temporal.unlink(missing_ok=True)
            raise
    os.replace(temporal, destino)


def lista_al_dia(url, nombre, *, descargar=True, abrir=None, carpeta=None):
    """Ruta de la lista guardada. La descarga si falta o es vieja; sin internet usa la que haya."""
    destino = Path(carpeta or carpeta_estilos()) / nombre
    fallo = destino.with_name(destino.name + ".fallo")
    vieja = not destino.is_file() or time.time() - destino.stat().st_mtime > VIGENCIA
    reciente = fallo.is_file() and time.time() - fallo.stat().st_mtime < REINTENTO
    if vieja and descargar and not reciente:
        try:
            _descargar(url, destino, abrir or gestor_complementos._abrir_internet)
            fallo.unlink(missing_ok=True)
        except (OSError, ValueError, http.client.HTTPException):
            # Sin internet o descarga cortada: se sigue con la copia guardada, si la hay.
            try:
                fallo.parent.mkdir(parents=True, exist_ok=True)
                fallo.touch()
            except OSError:
                pass
    return destino if destino.is_file() else None


def leer_catver(archivo):
    """rom → texto de categoría («Fighter / Versus»), con «* Mature *» si es para adultos."""
    categorias, dentro = {}, False
    with open(archivo, encoding="utf-8", errors="replace") as entrada:
        for linea in entrada:
            linea = linea.strip()
            if linea.startswith("["):
                dentro = linea.casefold() == "[category]"
                continue
            if dentro and "=" in linea and not linea.startswith(";"):
                rom, texto = linea.split("=", 1)
                categorias[rom.strip().casefold()] = texto.strip()
    return categorias


def estilo_catver(texto, generos):
    """Ids de genres.xml para una categoría de catver.ini, más «adulto» y «no es juego»."""
    adulto = "* mature *" in texto.casefold()
    texto = re.sub(r"\s*\*\s*mature\s*\*", "", texto, flags=re.IGNORECASE).strip()
    if texto.upper().startswith("TTL"):
        return frozenset(), adulto, True
    partes = [parte.strip().casefold() for parte in texto.split("/")]
    arriba, abajo = partes[0], (partes[1] if len(partes) > 1 else "")
    if arriba in CATVER_NO_JUEGO:
        return frozenset(), adulto, True
    ids = CATVER_SUB.get((arriba, abajo)) or CATVER_SUB.get((arriba, "")) or CATVER_TOP.get(arriba) or ()
    if not ids and abajo.startswith("flying") and arriba == "shooter":
        ids = (79,)
    return _con_padres(ids, generos), adulto, False


def _con_padres(ids, generos):
    salida = set()
    for identificador in ids:
        if identificador not in generos:
            continue
        salida.add(identificador)
        padre = generos[identificador].padre
        while padre and padre in generos and padre not in salida:
            salida.add(padre)
            padre = generos[padre].padre
    return frozenset(salida)


def leer_dat_libretro(archivo):
    """Índices por nombre normalizado y CRC con el título y el género de libretro."""
    por_nombre, por_crc = {}, {}
    texto = Path(archivo).read_text(encoding="utf-8", errors="replace")
    for bloque in re.finditer(r"game\s*\((.*?)\n\)", texto, re.DOTALL):
        cuerpo = bloque.group(1)
        genero = re.search(r'\bgenre\s+"([^"]+)"', cuerpo)
        if not genero:
            continue
        genero = genero.group(1).strip()
        coincidencia = re.search(r'\bcomment\s+"([^"]+)"', cuerpo) or re.search(r'\bname\s+"([^"]+)"', cuerpo)
        nombre = coincidencia.group(1) if coincidencia else ""
        if nombre:
            por_nombre.setdefault(clave_titulo(nombre), (nombre, genero))
            por_nombre.setdefault("~" + clave_titulo(titulo_base(nombre)), ("", genero))
        for crc in re.findall(r"\bcrc\s+([0-9A-Fa-f]{8})", cuerpo):
            por_crc.setdefault(crc.upper(), (nombre, genero))
    return por_nombre, por_crc


def leer_fichas(carpeta):
    """Fichas de una carpeta de juegos: ruta → (nombre, género, oculto). Vacío si no hay gamelist.xml."""
    carpeta = Path(carpeta)
    archivo = carpeta / "gamelist.xml"
    fichas = {}
    if not archivo.is_file():
        return fichas
    try:
        raiz = ET.parse(archivo).getroot()
    except (ET.ParseError, OSError):
        return fichas
    base = carpeta.resolve()
    for juego in raiz.iter("game"):
        ruta = (juego.findtext("path") or "").strip()
        if not ruta:
            continue
        completa = (base / ruta.replace("\\", "/").removeprefix("./")).resolve()
        fichas[completa] = ((juego.findtext("name") or "").strip(), (juego.findtext("genre") or "").strip(),
                            (juego.findtext("hidden") or "").strip().casefold() == "true")
    return fichas


def _crc(ruta):
    """CRC32 para buscar en la lista de libretro: del zip se lee sin descomprimir; otros comprimidos no sirven."""
    sufijo = ruta.suffix.casefold()
    try:
        if sufijo in {".7z", ".rar", ".gz", ".chd", ".iso", ".cue", ".bin"}:
            return None
        if sufijo == ".zip":
            with zipfile.ZipFile(ruta) as comprimido:
                archivos = [i for i in comprimido.infolist() if not i.is_dir()]
                return f"{archivos[0].CRC:08X}" if len(archivos) == 1 else None
        if ruta.is_file() and ruta.stat().st_size <= 4 * 1024 * 1024:
            return f"{zlib.crc32(ruta.read_bytes()) & 0xFFFFFFFF:08X}"
    except (OSError, zipfile.BadZipFile, IndexError):
        return None
    return None


class Clasificador:
    """Decide el estilo de cada juego con las fichas, catver.ini y las listas de libretro."""

    def __init__(self, raiz, *, descargar=True, abrir=None, carpeta=None, raices_alternas=(), recursos_en_linea=False):
        self.raiz = Path(raiz)
        self.descargar, self.abrir, self.carpeta = descargar, abrir, carpeta
        self._raices = (self.raiz, *raices_alternas)
        self._recursos_en_linea = recursos_en_linea
        self._catver = None
        self._dats = {}
        self._destino = {}
        self._roms = None
        self.faltan = set()  # listas que no se pudieron bajar ni había guardadas
        if recursos_en_linea:
            self.generos, self.nombres = self._cargar_recurso("genres.xml", GENEROS_URL, cargar_generos, ({}, {}))
        else:
            self.generos, self.nombres = cargar_generos(self.raiz)

    def _cargar_recurso(self, nombre, url, cargar, vacio):
        for raiz in self._raices:
            try:
                archivo = _recurso(raiz, nombre)
                if archivo is not None:
                    resultado = cargar(raiz, archivo=archivo)
                    if resultado != vacio:
                        return resultado
            except (OSError, ValueError, ET.ParseError):
                continue
        try:
            archivo = lista_al_dia(url, nombre, descargar=self.descargar, abrir=self.abrir, carpeta=self.carpeta)
            if archivo is not None:
                resultado = cargar(self.raiz, archivo=archivo)
                if resultado != vacio:
                    return resultado
        except (OSError, ValueError, ET.ParseError):
            pass
        self.faltan.add(nombre)
        return vacio

    @property
    def roms(self):
        if self._roms is None:
            if self._recursos_en_linea:
                self._roms = self._cargar_recurso("arcaderoms.xml", ARCADE_URL, cargar_arcade, {})
            else:
                self._roms = cargar_arcade(self.raiz)
        return self._roms

    def datos_arcade(self, sistema, ruta):
        if _es_arcade(sistema.identificador) or _es_arcade(Path(sistema.carpeta).name):
            return self.roms.get(Path(ruta).stem.casefold())
        return None

    # ---------------------------------------------------------------- listas externas
    @property
    def catver(self):
        if self._catver is None:
            archivo = lista_al_dia(CATVER_URL, "catver.ini", descargar=self.descargar, abrir=self.abrir,
                                   carpeta=self.carpeta)
            self._catver = leer_catver(archivo) if archivo else {}
            if archivo is None:
                self.faltan.add("estilos de arcade (catver.ini)")
        return self._catver

    def dat(self, sistema_id):
        nombre = DATS_LIBRETRO.get(sistema_id.casefold())
        if nombre is None:
            return {}, {}
        if nombre not in self._dats:
            archivo = lista_al_dia(LIBRETRO_URL + quote(nombre), nombre, descargar=self.descargar,
                                   abrir=self.abrir, carpeta=self.carpeta)
            self._dats[nombre] = leer_dat_libretro(archivo) if archivo else ({}, {})
            if archivo is None:
                self.faltan.add(f"estilos de {sistema_id}")
        return self._dats[nombre]

    def fichas_destino(self, sistema):
        """Fichas del mismo sistema en RetroBat, por nombre de archivo (para juegos que se van a cargar)."""
        clave = str(sistema.carpeta)
        if clave not in self._destino:
            self._destino[clave] = {ruta.name.casefold(): datos for ruta, datos in leer_fichas(sistema.carpeta).items()}
        return self._destino[clave]

    # ---------------------------------------------------------------- estilo de un juego
    def estilo(self, sistema, ruta, genero="", *, buscar_destino=False):
        """Estilo del juego. `sistema` es un gestor_core.Sistema; `genero`, el texto de su ficha si la hay."""
        ruta = Path(ruta)
        arcade = _es_arcade(sistema.identificador) or _es_arcade(Path(sistema.carpeta).name)
        rom = self.datos_arcade(sistema, ruta)
        vertical = bool(rom and rom[2])
        if not genero and buscar_destino:
            genero = self.fichas_destino(sistema).get(ruta.name.casefold(), ("", "", False))[1]
        if genero:
            ids = ids_de_genero(genero, self.generos, self.nombres)
            if ids:
                return Estilo(ids, vertical, 413 in ids, False, "ficha")
        if arcade:
            texto = self.catver.get(ruta.stem.casefold())
            if texto is None and rom and rom[1]:
                texto = self.catver.get(rom[1])  # clon: estilo del juego original
            if texto:
                ids, adulto, no_juego = estilo_catver(texto, self.generos)
                etiqueta = re.sub(r"\s*\*\s*mature\s*\*", "", texto, flags=re.IGNORECASE).strip()
                return Estilo(ids, vertical, adulto, no_juego, "catver", etiqueta.split("/")[0].strip())
            return Estilo(frozenset(), vertical)
        por_nombre, por_crc = self.dat(sistema.identificador)
        if por_nombre or por_crc:
            registro = (por_nombre.get(clave_titulo(ruta.stem))
                        or por_nombre.get("~" + clave_titulo(titulo_base(ruta.stem))))
            if registro is None and por_crc:
                crc = _crc(ruta)
                registro = por_crc.get(crc) if crc else None
            if registro:
                titulo, texto = registro
                identificador = LIBRETRO_A_GENERO.get(texto.casefold())
                ids = (_con_padres((identificador,), self.generos) if identificador
                       else ids_de_genero(texto, self.generos, self.nombres))
                return Estilo(ids, False, 413 in ids, False, "libretro", texto, titulo)
        return Estilo()

    # ---------------------------------------------------------------- nombres y categorías
    def principales(self, estilo):
        """Géneros principales (sin padre) del estilo, en orden de importancia."""
        arriba = [i for i in estilo.ids if i in self.generos and self.generos[i].padre is None
                  and i not in GENEROS_EXCLUIDOS]
        return sorted(arriba, key=lambda i: (PRIORIDAD.index(i) if i in PRIORIDAD else len(PRIORIDAD), i))

    def nombre(self, estilo):
        """Nombre del estilo como se ve en el arcade (Fighting, Casino…)."""
        if estilo.no_juego:
            return NO_ES_JUEGO
        principales = self.principales(estilo)
        if not principales:
            return SIN_ESTILO
        genero = self.generos[principales[0]]
        return NOMBRES_ARCADE.get(genero.id) or genero.nombre_en or genero.nombre_es

    def nombre_es(self, nombre):
        """Explicación en español para el Gestor («Fighting» → «Lucha»)."""
        for genero in self.generos.values():
            if NOMBRES_ARCADE.get(genero.id, genero.nombre_en) == nombre and genero.nombre_es != nombre:
                return genero.nombre_es
        return ""

    def categorias(self, estilo):
        """Claves de las categorías del Gestor a las que pertenece (g14, vertical, runandgun…)."""
        claves = [f"g{i}" for i in self.principales(estilo)]
        if estilo.vertical:
            claves.append("vertical")
        if estilo.ids & RUN_AND_GUN:
            claves.append("runandgun")
        return claves
