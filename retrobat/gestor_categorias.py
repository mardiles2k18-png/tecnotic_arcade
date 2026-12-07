"""Categorías de RetroBat por estilo de juego (pelea, disparos, vertical…), sin versiones repetidas.

RetroBat ya trae colecciones automáticas por género, pero muestran todas las versiones de cada
juego. El Gestor arma colecciones propias (custom-NOMBRE.cfg) con una sola versión por juego,
siempre prefiriendo la de arcade, y las activa en es_settings.cfg.

Datos que usa, todos de la propia instalación de RetroBat:
- emulationstation/resources/genres.xml: géneros con sus nombres en varios idiomas.
- emulationstation/resources/arcaderoms.xml: nombre real, clon de qué juego y si es vertical.
- roms/<sistema>/gamelist.xml: nombre y género de cada juego (las fichas del scraper).
"""
from dataclasses import dataclass, field
import json
from pathlib import Path
import posixpath
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from gestor_core import archivo_sistemas_retrobat, nombre_seguro, sistemas_instalados
from gestor_duplicados import marca_archivo
from gestor_teknoparrot_pantalla import guardar_ajustes, leer_ajustes

# Sistemas arcade: sus versiones siempre van primero en las categorías.
SISTEMAS_ARCADE = frozenset({
    "mame", "hbmame", "fbneo", "fba", "neogeo", "neogeo64", "cps1", "cps2", "cps3", "naomi", "naomi2",
    "atomiswave", "model2", "model3", "daphne", "teknoparrot", "triforce", "chihiro", "hikaru", "lindbergh",
    "namco2x6", "namco22", "namco3xx", "gaelco", "cave", "cave3rd", "stv", "segastv", "zinc", "arcade",
    "pgm", "pgm2", "taito", "konami", "sega", "psikyo", "nmk", "toaplan", "midway", "seibu",
})
# Géneros que RetroBat ya muestra en sus propias colecciones de control (pistola, volante…) o que no
# son un estilo de juego.
GENEROS_EXCLUIDOS = frozenset({32, 33, 34, 35, 413, 2974, 34})
# En el arcade las categorías se ven con el nombre en inglés que usan los muebles arcade.
NOMBRES_ARCADE = {
    14: "Fighting", 1: "Beat'em Up", 79: "Shoot'em Up", 2646: "Shooter", 7: "Platform", 28: "Racing",
    685: "Sports", 26: "Puzzle", 10: "Action", 13: "Adventure", 8: "RPG", 27: "Strategy", 40: "Simulation",
    31: "Pinball", 425: "Music & Dance", 2649: "Quiz", 320: "Casino", 42: "Card Games", 33: "Board Games",
    39: "Various", 34: "Compilation", 30: "Educational", 171: "Casual", 2648: "Hunting & Fishing",
    2650: "Animal Sports", 3511: "Thinking",
}
# clave, nombre en el arcade, explicación en español para el Gestor
ESPECIALES = (
    ("vertical", "Vertical Arcade", "juegos de pantalla vertical"),
    ("runandgun", "Run and Gun", "tipo Metal Slug"),
    ("saga_sf", "Street Fighter", "saga"),
    ("saga_mk", "Mortal Kombat", "saga"),
    ("saga_kof", "The King of Fighters", "saga"),
    ("saga_ms", "Metal Slug", "saga"),
)
# Sagas: el juego entra si su nombre (sin región ni versión) contiene alguno de estos textos.
SAGAS = {
    "saga_sf": (r"\bstreet fighter\b",),
    "saga_mk": (r"\bmortal kombat\b",),
    "saga_kof": (r"\bking of fighters\b", r"\bkof\b"),
    "saga_ms": (r"\bmetal slug\b",),
}
RUN_AND_GUN = frozenset({3026, 2903})  # Shooter / Run and Gun, Shooter / Run and Shoot
REGIONES = (("world", 0), ("mundo", 0), ("usa", 1), ("us", 1), ("america", 1), ("europe", 2), ("euro", 2),
            ("japan", 3), ("japon", 3), ("jp", 3))
MALAS = ("bootleg", "hack", "proto", "prototype", "beta", "demo", "sample", "pirate", "unl", "homebrew")


@dataclass(frozen=True)
class Genero:
    id: int
    nombre_en: str
    nombre_es: str
    padre: int | None


@dataclass(frozen=True)
class Juego:
    sistema: str
    ruta: Path
    nombre: str
    generos: frozenset
    vertical: bool
    arcade: bool
    clon: bool
    titulo: str
    relativa: str = ""
    arranque: str = "sin_probar"
    linea: str = ""  # cómo lo nombra RetroBat en una colección («./roms/mame/sf2.zip»)

    @property
    def clave(self):
        return f"{self.sistema}/{self.relativa or self.ruta.name}"

    @property
    def prioridad_arranque(self):
        return 0 if self.arranque == "arranca" else 2 if self.arranque == "falla" else 1


@dataclass
class Grupo:
    clave: str
    titulo: str
    versiones: list
    elegido: Juego


@dataclass
class Categoria:
    clave: str
    nombre: str  # como se ve en el arcade (inglés)
    archivo: str
    auto: str | None  # colección automática equivalente de RetroBat («_fight», «vertical»)
    ayuda: str = ""  # en español, solo para el Gestor
    grupos: list = field(default_factory=list)

    @property
    def descartadas(self):
        return sum(len(grupo.versiones) - 1 for grupo in self.grupos)


@dataclass
class Analisis:
    categorias: list
    sin_genero: int
    total: int


def _texto(nombre):
    return unicodedata.normalize("NFKD", nombre.casefold())


def clave_titulo(nombre):
    return "".join(letra for letra in _texto(nombre) if letra.isalnum())


def titulo_base(nombre):
    """Nombre sin región, fecha ni revisión: «Juego (USA) [!]» → «Juego»."""
    sin_marcas = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", nombre)
    return sin_marcas.strip(" -_.") or nombre.strip()


def clave_grupo(nombre):
    return clave_titulo(titulo_base(nombre))


def _recurso(raiz, nombre):
    es = Path(raiz) / "emulationstation"
    for carpeta in (es / ".emulationstation" / "resources", es / "resources"):
        if (carpeta / nombre).is_file():
            return carpeta / nombre
    return None


def cargar_generos(raiz, *, archivo=None):
    archivo = archivo or _recurso(raiz, "genres.xml")
    if archivo is None:
        raise ValueError("No se encontró la lista de géneros de RetroBat (emulationstation\\resources\\genres.xml).")
    generos, nombres = {}, {}
    for nodo in ET.parse(archivo).getroot().iter("genre"):
        try:
            identificador = int(nodo.findtext("id", "0"))
        except ValueError:
            continue
        if not identificador:
            continue
        padre = nodo.findtext("parent")
        nombre_en = (nodo.findtext("nom_en") or "").strip()
        generos[identificador] = Genero(identificador, nombre_en,
                                        (nodo.findtext("nom_es") or nombre_en).strip(),
                                        int(padre) if padre and padre.strip().isdigit() else None)
        for hijo in nodo:
            if (hijo.tag.startswith("nom_") or hijo.tag == "altname") and (hijo.text or "").strip():
                nombres.setdefault(hijo.text.strip().upper(), identificador)
    # Igual que RetroBat: los subgéneros también se reconocen como «PADRE / HIJO».
    for genero in list(generos.values()):
        padre = generos.get(genero.padre)
        if padre:
            for nombre_padre in {padre.nombre_en, padre.nombre_es}:
                for nombre_hijo in {genero.nombre_en, genero.nombre_es}:
                    nombres.setdefault(f"{nombre_padre} / {nombre_hijo}".upper(), genero.id)
    return generos, nombres


def ids_de_genero(texto, generos, nombres):
    """Ids del género escrito en la ficha, con sus géneros padre."""
    texto = (texto or "").strip().upper()
    if not texto:
        return frozenset()
    encontrados = set()
    if texto in nombres:
        encontrados.add(nombres[texto])
    else:
        for parte in texto.split(","):
            parte = parte.strip()
            if parte in nombres:
                encontrados.add(nombres[parte])
                continue
            for trozo in parte.split("/"):
                if trozo.strip() in nombres:
                    encontrados.add(nombres[trozo.strip()])
    for identificador in list(encontrados):
        padre = generos.get(identificador)
        while padre is not None and padre.padre and padre.padre not in encontrados:
            encontrados.add(padre.padre)
            padre = generos.get(padre.padre)
    return frozenset(encontrados)


def cargar_arcade(raiz, *, archivo=None):
    """ROMs arcade: id → (nombre real, clon de, vertical). Vacío si la instalación no trae la lista."""
    archivo = archivo or _recurso(raiz, "arcaderoms.xml")
    roms = {}
    if archivo is None:
        return roms
    for _, nodo in ET.iterparse(archivo):
        if nodo.tag == "rom":
            if nodo.get("device") != "true" and nodo.get("bios") != "true" and nodo.get("id"):
                roms[nodo.get("id").casefold()] = (nodo.get("name") or nodo.get("id"),
                                                    (nodo.get("cloneof") or "").casefold() or None,
                                                    nodo.get("vert") == "true")
            nodo.clear()
    return roms


def _es_arcade(sistema):
    return sistema.casefold() in SISTEMAS_ARCADE


def _leer_gamelist(sistema):
    archivo = sistema.carpeta / "gamelist.xml"
    fichas = {}
    if not archivo.is_file():
        return fichas
    try:
        raiz = ET.parse(archivo).getroot()
    except ET.ParseError:
        return fichas
    for juego in raiz.iter("game"):
        ruta = (juego.findtext("path") or "").strip()
        if not ruta:
            continue
        completa = (sistema.carpeta / ruta.replace("\\", "/").removeprefix("./")).resolve()
        if not completa.is_relative_to(sistema.carpeta):
            continue
        fichas[completa] = (
            (juego.findtext("name") or "").strip(),
            (juego.findtext("genre") or "").strip(),
            (juego.findtext("hidden") or "").strip().casefold() == "true",
        )
    return fichas


def _base_retrobat(texto):
    """Carpeta de un sistema tal como la escribe RetroBat en sus colecciones.

    RetroBat busca cada juego de una colección comparando el texto de la ruta, sin resolver accesos
    directos ni mayúsculas. Arma la ruta con el <path> de es_systems.cfg («~/../roms/mame», donde «~» es
    la carpeta emulationstation) y guarda las colecciones relativas a su carpeta raíz («./roms/mame»).
    Así la colección sigue sirviendo si el disco cambia de letra.
    """
    texto = texto.strip().replace("\\", "/")
    if texto.startswith("~"):
        relativa = posixpath.normpath("emulationstation" + texto[1:])
        if not relativa.startswith(".."):
            return "./" + relativa
        return None
    return texto.rstrip("/") or None


def _bases_retrobat(raiz):
    """{carpeta resuelta del sistema: carpeta como la escribe RetroBat}."""
    bases = {}
    try:
        sistemas = ET.parse(archivo_sistemas_retrobat(Path(raiz).resolve())).getroot().findall("system")
    except (OSError, ValueError, ET.ParseError):
        return bases
    for sistema in sistemas:
        texto = sistema.findtext("path", "")
        base = _base_retrobat(texto) if texto.strip() else None
        if base is None:
            continue
        carpeta = texto.strip().replace("\\", "/")
        carpeta = (Path(raiz) / carpeta.removeprefix("~/../")) if carpeta.startswith("~/../") else Path(carpeta)
        bases.setdefault(carpeta.resolve(), base)
    return bases


def leer_juegos(raiz, clasificador, informar=lambda *_: None, diagnosticos=None):
    """Juegos visibles de todos los sistemas con su estilo (ficha, catver.ini o libretro)."""
    roms = clasificador.roms
    sistemas = sistemas_instalados(Path(raiz))
    bases = _bases_retrobat(raiz)
    juegos, sin_genero = [], 0
    for numero, (identificador, sistema) in enumerate(sorted(sistemas.items()), 1):
        informar(numero, len(sistemas) + 1, f"Leyendo fichas de {sistema.nombre}…")
        if not sistema.carpeta.is_dir():
            continue
        fichas = _leer_gamelist(sistema)
        arcade = _es_arcade(sistema.identificador) or _es_arcade(identificador)
        # Juegos con ficha y, además, archivos sueltos de la carpeta (RetroBat también los muestra).
        rutas = set(fichas)
        if diagnosticos:
            rutas.update(ruta for ruta in diagnosticos if ruta.is_relative_to(sistema.carpeta))
        for archivo in sistema.carpeta.iterdir():
            if archivo.is_file() and archivo.suffix.casefold() in sistema.extensiones:
                rutas.add(archivo.resolve())
        for ruta in sorted(rutas):
            nombre, genero, oculto = fichas.get(ruta, ("", "", False))
            if oculto or not ruta.exists():
                continue
            rom = roms.get(ruta.stem.casefold()) if arcade else None
            nombre = nombre or (rom[0] if rom else ruta.stem)
            estilo = clasificador.estilo(sistema, ruta, genero)
            if estilo.no_juego:
                continue  # BIOS y otros sistemas que no son juegos
            if not estilo.ids:
                sin_genero += 1
            padre = rom[1] if rom else None
            titulo = roms[padre][0] if padre and padre in roms else (rom[0] if rom else nombre)
            estado = "sin_probar"
            previo = diagnosticos.get(ruta) if diagnosticos else None
            if previo:
                try:
                    if previo[0] == marca_archivo(ruta):
                        estado = previo[1]["estado"]
                except OSError:
                    pass
            relativa = ruta.relative_to(sistema.carpeta).as_posix()
            base = bases.get(sistema.carpeta)
            juegos.append(Juego(identificador, ruta, nombre, estilo.ids, estilo.vertical, arcade,
                                bool(padre), titulo_base(titulo), relativa, estado,
                                f"{base}/{relativa}" if base else ""))
    return juegos, sin_genero


def _prioridad(juego):
    """Menor es mejor: arcade siempre primero; luego versión normal, original, región y nombre."""
    marcas = " ".join(re.findall(r"[\(\[]([^\)\]]*)[\)\]]", juego.nombre)).casefold()
    palabras = set(re.findall(r"[a-z]+", _texto(marcas)))
    mala = any(palabra in palabras for palabra in MALAS)
    region = min((orden for nombre, orden in REGIONES if nombre in palabras), default=4)
    return (0 if juego.arcade else 1, int(mala), int(juego.clon), region, juego.nombre.casefold(), juego.clave)


def agrupar(juegos, elecciones):
    grupos = {}
    for juego in juegos:
        grupos.setdefault(clave_titulo(juego.titulo), []).append(juego)
    salida = []
    for clave, versiones in grupos.items():
        versiones.sort(key=lambda juego: (juego.prioridad_arranque, _prioridad(juego)))
        mejores = [v for v in versiones if v.prioridad_arranque == versiones[0].prioridad_arranque]
        anterior = elecciones.get(clave)
        elegido = next((v for v in mejores if v.clave == anterior), None)
        if elegido is None:
            # El Gestor 59 guardaba solo sistema/nombre, incluso para juegos en subcarpetas.
            elegido = next((v for v in mejores if f"{v.sistema}/{v.ruta.name}" == anterior), mejores[0])
        salida.append(Grupo(clave, versiones[0].titulo, versiones, elegido))
    return sorted(salida, key=lambda grupo: grupo.titulo.casefold())


def _nombre_auto(genero):
    corto = genero.nombre_en.casefold()
    for quitar in (" ", "'", ",", "-", "game"):
        corto = corto.replace(quitar, "")
    return "_" + corto


def _nombre_archivo(nombre):
    archivo = re.sub(r"\s*,\s*", " & ", nombre).strip()
    nombre_seguro(archivo)
    return archivo


def lista_categorias(generos):
    categorias = []
    for g in generos.values():
        if g.padre is not None or g.id in GENEROS_EXCLUIDOS:
            continue
        nombre = _nombre_archivo(NOMBRES_ARCADE.get(g.id) or g.nombre_en or g.nombre_es)
        categorias.append(Categoria(f"g{g.id}", nombre, nombre, _nombre_auto(g), g.nombre_es))
    categorias.sort(key=lambda c: c.nombre.casefold())
    categorias += [Categoria(clave, nombre, _nombre_archivo(nombre), "vertical" if clave == "vertical" else None,
                             ayuda) for clave, nombre, ayuda in ESPECIALES]
    return categorias


def _palabras(nombre):
    return " ".join(re.findall(r"[a-z0-9]+", "".join(l for l in _texto(nombre) if not unicodedata.combining(l))))


def es_de_saga(clave, *nombres):
    textos = [_palabras(nombre) for nombre in nombres if nombre]
    return any(re.search(patron, texto) for patron in SAGAS[clave] for texto in textos)


def _pertenece(categoria, juego, manuales=None):
    elegidas = (manuales or {}).get(juego.clave.casefold())
    if elegidas is not None:  # el usuario eligió a mano sus categorías: eso manda
        return categoria.clave in elegidas
    if categoria.clave in SAGAS:
        return es_de_saga(categoria.clave, juego.titulo, juego.nombre)
    if categoria.clave == "vertical":
        return juego.vertical
    if categoria.clave == "runandgun":
        return bool(juego.generos & RUN_AND_GUN)
    return int(categoria.clave[1:]) in juego.generos


def analizar(raiz, elecciones, informar=lambda *_: None, clasificador=None, *, diagnosticos=None):
    if clasificador is None:
        from gestor_estilos import Clasificador  # importación diferida: gestor_estilos usa este módulo
        informar(0, None, "Preparando las listas de estilos…")
        clasificador = Clasificador(raiz)
    from gestor_fichas import cargar_manuales
    juegos, sin_genero = leer_juegos(raiz, clasificador, informar, diagnosticos)
    manuales = cargar_manuales(raiz)
    categorias = lista_categorias(clasificador.generos)
    for categoria in categorias:
        categoria.grupos = agrupar([j for j in juegos if _pertenece(categoria, j, manuales)], elecciones)
    informar(1, 1, "Categorías listas")
    return Analisis(categorias, sin_genero, len(juegos))


# Estado propio del Gestor y escritura en RetroBat.

def _carpeta_colecciones(raiz):
    return Path(raiz) / "emulationstation" / ".emulationstation" / "collections"


def _archivo_estado(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor" / "categorias.json"


def estado_guardado(raiz):
    try:
        datos = json.loads(_archivo_estado(raiz).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    if not isinstance(datos, dict):
        datos = {}
    return {"activas": list(datos.get("activas", [])), "elecciones": dict(datos.get("elecciones", {})),
            "propias": dict(datos.get("propias", {})), "menu_aplicado": bool(datos.get("menu_aplicado"))}


def retrobat_abierto():
    try:
        salida = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=20,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.casefold()
    except (OSError, subprocess.SubprocessError):
        return False
    return '"emulationstation.exe"' in salida or '"retrobat.exe"' in salida


def _lista(valor):
    return [parte.strip() for parte in (valor or "").split(",") if parte.strip()]


MENU_PRINCIPAL = "UseCustomCollectionsSystemEx"  # RetroBat: «GROUP CUSTOM COLLECTIONS»; "false" = NEVER


def _sueltas_en_menu(config, fijar):
    """Cada categoría como un sistema más del menú principal, no dentro de la carpeta «Colecciones»."""
    fijar(MENU_PRINCIPAL, "false")
    # El ajuste antiguo (bool) ya no lo usa la versión actual; si quedara, se quita para que no confunda.
    for nodo in config.findall("bool[@name='UseCustomCollectionsSystem']"):
        config.remove(nodo)


def en_menu_principal(raiz):
    """True si RetroBat muestra las colecciones propias sueltas en el menú principal."""
    _, _, config = leer_ajustes(Path(raiz))
    nodos = config.findall(f"string[@name='{MENU_PRINCIPAL}']")
    return bool(nodos) and nodos[-1].get("value", "") == "false"


def asegurar_menu_principal(raiz):
    """Corrige el ajuste si hay categorías del Gestor activas y RetroBat las agrupa. Devuelve True si cambió.

    Las categorías guardadas con el Gestor 52 no escribían este ajuste, así que quedaban dentro de
    «Colecciones». Con RetroBat abierto no se toca nada: al salir reescribiría el archivo.
    """
    raiz = Path(raiz)
    estado = estado_guardado(raiz)
    # Se corrige una sola vez: si después el usuario elige agrupar en RetroBat, se respeta.
    if not estado["activas"] or estado.get("menu_aplicado") or en_menu_principal(raiz) or retrobat_abierto():
        return False
    archivo, original, config = leer_ajustes(raiz)

    def fijar(nombre, texto):
        nodos = config.findall(f"string[@name='{nombre}']")
        for nodo in nodos[1:]:
            config.remove(nodo)
        if nodos:
            nodos[0].set("value", texto)
        else:
            ET.SubElement(config, "string", name=nombre, value=texto)

    _sueltas_en_menu(config, fijar)
    guardar_ajustes(raiz, archivo, original, config)
    _marcar_menu_aplicado(raiz)
    return True


def rutas_antiguas(raiz):
    """True si alguna categoría del Gestor se guardó con rutas completas (Gestor 52 a 67).

    RetroBat no encuentra esos juegos si el disco cambió de letra o la ruta no coincide letra por
    letra, y la categoría se ve vacía. Al volver a guardar se escriben relativas («./roms/…»).
    """
    carpeta = _carpeta_colecciones(raiz)
    for nombre in estado_guardado(raiz)["propias"].values():
        try:
            lineas = (carpeta / f"custom-{nombre}.cfg").read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        if any(linea.strip() and not linea.strip().startswith(("./", "~/", "#")) for linea in lineas):
            return True
    return False


def _marcar_menu_aplicado(raiz):
    archivo = _archivo_estado(raiz)
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(datos, dict):
        datos["menu_aplicado"] = True
        archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")


def guardar(raiz, analisis, activas, elecciones):
    """Escribe las categorías activas en RetroBat. Las que se apagan se guardan como respaldo."""
    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de guardar las categorías: al salir reescribe sus ajustes.")
    raiz = Path(raiz)
    estado = estado_guardado(raiz)
    propias = estado["propias"]
    carpeta = _carpeta_colecciones(raiz)
    carpeta.mkdir(parents=True, exist_ok=True)
    por_clave = {c.clave: c for c in analisis.categorias}
    nuevas = [por_clave[clave] for clave in [c.clave for c in analisis.categorias] if clave in activas]

    for categoria in nuevas:
        archivo = carpeta / f"custom-{categoria.archivo}.cfg"
        if archivo.exists() and propias.get(categoria.clave) != categoria.archivo:
            raise ValueError(f"Ya existe una colección «{categoria.archivo}» que no creó el Gestor. "
                             "Cámbiale el nombre en RetroBat o elimínala antes.")

    # Las que se apagan: la colección se mueve a un respaldo, nunca se borra.
    retiradas = []
    for clave, archivo_nombre in list(propias.items()):
        if clave in activas and clave in por_clave and por_clave[clave].archivo == archivo_nombre:
            continue
        archivo = carpeta / f"custom-{archivo_nombre}.cfg"
        if archivo.is_file():
            respaldo = raiz / "user" / "tecnotics-gestor" / "categorias-retiradas"
            respaldo.mkdir(parents=True, exist_ok=True)
            destino = Path(tempfile.mkdtemp(dir=respaldo)) / archivo.name
            archivo.rename(destino)
        retiradas.append(archivo_nombre)
        del propias[clave]

    for categoria in nuevas:
        archivo = carpeta / f"custom-{categoria.archivo}.cfg"
        lineas = [grupo.elegido.linea or grupo.elegido.ruta.resolve().as_posix() for grupo in categoria.grupos]
        temporal = archivo.with_name(archivo.name + ".tmp")
        temporal.write_text("".join(f"{linea}\n" for linea in lineas), encoding="utf-8")
        temporal.replace(archivo)
        propias[categoria.clave] = categoria.archivo

    # es_settings.cfg: se agregan las propias y se apagan las automáticas que mostrarían repetidos.
    archivo, original, config = leer_ajustes(raiz)

    def valor(nombre):
        nodos = config.findall(f"string[@name='{nombre}']")
        return nodos[-1].get("value", "") if nodos else ""

    def fijar(nombre, texto):
        nodos = config.findall(f"string[@name='{nombre}']")
        for nodo in nodos[1:]:
            config.remove(nodo)
        if nodos:
            nodos[0].set("value", texto)
        else:
            ET.SubElement(config, "string", name=nombre, value=texto)

    nuestras = {c.archivo for c in nuevas}
    personalizadas = [n for n in _lista(valor("CollectionSystemsCustom"))
                      if n not in retiradas and n not in nuestras]
    personalizadas += [c.archivo for c in nuevas]
    apagar = {c.auto for c in nuevas if c.auto}
    automaticas = [n for n in _lista(valor("CollectionSystemsAuto")) if n not in apagar]
    fijar("CollectionSystemsCustom", ",".join(personalizadas))
    if nuevas:
        _sueltas_en_menu(config, fijar)
    if config.findall("string[@name='CollectionSystemsAuto']"):  # si no existe, RetroBat usa sus valores
        fijar("CollectionSystemsAuto", ",".join(automaticas))
    guardar_ajustes(raiz, archivo, original, config)

    # La elección comprobada también debe sobrevivir al cierre de la sesión de diagnóstico.
    elecciones = dict(elecciones)
    comprobadas = {}
    for categoria in nuevas:
        for grupo in categoria.grupos:
            if len(grupo.versiones) > 1 and grupo.elegido.arranque == "arranca":
                comprobadas.setdefault(grupo.clave, []).append(grupo.elegido.clave)
    for clave, versiones in comprobadas.items():
        if elecciones.get(clave) not in versiones:
            elecciones[clave] = versiones[0]

    estado_archivo = _archivo_estado(raiz)
    estado_archivo.parent.mkdir(parents=True, exist_ok=True)
    estado_archivo.write_text(json.dumps({
        "activas": [c.clave for c in nuevas], "elecciones": elecciones, "propias": propias,
        "menu_aplicado": bool(nuevas),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return [c.archivo for c in nuevas], retiradas


def _lineas_colecciones(raiz, nombres):
    carpeta = _carpeta_colecciones(raiz)
    lineas = {}
    for nombre in nombres:
        try:
            texto = (carpeta / f"custom-{nombre}.cfg").read_text(encoding="utf-8")
        except OSError:
            texto = ""
        lineas[nombre] = {linea.strip().casefold() for linea in texto.splitlines() if linea.strip()}
    return lineas


def huella_biblioteca(raiz, rutas):
    """Texto que cambia si cambian los juegos, sus fichas o las categorías elegidas a mano."""
    import hashlib
    partes = sorted(str(ruta).casefold() for ruta in rutas)
    carpetas = {Path(ruta).parent for ruta in rutas}
    for carpeta in sorted(carpetas):
        for ficha in (carpeta / "gamelist.xml",):
            try:
                partes.append(f"{ficha}:{ficha.stat().st_mtime_ns}")
            except OSError:
                pass
    manuales = Path(raiz) / "user" / "tecnotics-gestor" / "categorias-manuales.json"
    try:
        partes.append(manuales.read_text(encoding="utf-8"))
    except OSError:
        pass
    return hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def sincronizar_categorias(raiz, informar=lambda *_: None, *, rutas=None, activar=(), forzar=False):
    """Vuelve a escribir las categorías activas para que entren los juegos nuevos o cambiados.

    Devuelve un texto para el usuario, o "" si no había nada que hacer. Con RetroBat abierto no escribe
    (al salir reescribiría sus ajustes) y lo avisa. `activar` agrega categorías a las activas.
    """
    raiz = Path(raiz)
    estado = estado_guardado(raiz)
    activas = list(dict.fromkeys(estado["activas"] + list(activar)))
    if not activas:
        return ""
    huella = huella_biblioteca(raiz, rutas) if rutas is not None else None
    archivo = _archivo_estado(raiz)
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    if not forzar and not activar and huella is not None and datos.get("huella") == huella:
        return ""
    if retrobat_abierto():
        return ("RetroBat está abierto: ciérralo y pulsa Actualizar para que los juegos nuevos entren en "
                "sus categorías.")
    analisis = analizar(raiz, estado["elecciones"], informar)
    nombres = {c.clave: c.archivo for c in analisis.categorias}
    antes = _lineas_colecciones(raiz, [nombres[c] for c in activas if c in nombres])
    guardadas, _ = guardar(raiz, analisis, set(activas), estado["elecciones"])
    despues = _lineas_colecciones(raiz, guardadas)
    nuevos = {nombre: len(despues[nombre] - antes.get(nombre, set())) for nombre in guardadas}
    if huella is not None:
        try:
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            datos["huella"] = huella
            archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        except (OSError, ValueError):
            pass
    cambios = [f"{nombre} (+{cantidad})" for nombre, cantidad in nuevos.items() if cantidad]
    if not cambios:
        return "Categorías al día."
    return "Juegos agregados a sus categorías: " + ", ".join(cambios) + "."
