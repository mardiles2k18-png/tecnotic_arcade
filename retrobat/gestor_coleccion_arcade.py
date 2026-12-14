"""Colección arcade: cuántos juegos oficiales jugables tiene cada sistema, cuáles tienes y cuáles faltan.

Fuentes:
- Lista oficial de MAME (-listxml de la versión instalada): da la placa de cada juego (atributo
  «sourcefile»: cps1.cpp, cps2.cpp, neogeo.cpp…), si es clon de otro, el fabricante, el año y si
  la emulación está terminada («driver status»).
- Lista oficial de FinalBurn Neo para el sistema «fbneo».
- catver.ini para la categoría (Fighter, Shooter…) y para descartar lo que no es un juego arcade.

Un «juego» agrupa su versión principal y sus clones (regiones y revisiones). Solo cuentan los juegos
oficiales jugables: sin copias no oficiales, hacks, prototipos ni emulación incompleta.
"""

from dataclasses import dataclass, field
from datetime import datetime
import csv
import gzip
import json
import os
from pathlib import Path
import re
import tempfile
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile

FORMATO = 1
NO_OFICIAL = re.compile(r"bootleg|hack|homebrew|prototype|\bproto\b|phoenix edition|unlicensed|pirate|"
                        r"fan[ -]?made|\bdemo\b|location test", re.I)
# Primer nivel de catver.ini que corresponde a juegos de salón.
CATEGORIAS_ARCADE = {"shooter", "fighter", "sports", "platform", "driving", "maze", "puzzle", "quiz",
                     "music game", "ball & paddle", "climbing", "whac-a-mole", "multiplay", "multigame",
                     "misc.", "arcade"}
PLACAS = {
    "cps1": ({"cps1.cpp"}, None),
    "cps2": ({"cps2.cpp"}, None),
    "cps3": ({"cps3.cpp"}, None),
    "neogeo": ({"neogeo.cpp"}, None),
    "naomi": ({"naomi.cpp", "naomigd.cpp"}, {"naomi", "naomigd", "hod2bios", "f355bios", "f355dlx", "airlbios"}),
    "naomi2": ({"naomi.cpp"}, {"naomi2"}),
    "atomiswave": ({"dc_atomiswave.cpp", "naomi.cpp"}, {"awbios"}),
}
NOMBRES = {"mame": "MAME", "fbneo": "FinalBurn Neo", "cps1": "Capcom CPS-1", "cps2": "Capcom CPS-2",
           "cps3": "Capcom CPS-3", "neogeo": "Neo Geo", "naomi": "Sega NAOMI", "naomi2": "Sega NAOMI 2",
           "atomiswave": "Sammy Atomiswave"}


@dataclass
class Juego:
    clave: str  # nombre de la versión principal (armwar)
    titulo: str
    categoria: str
    anio: str
    fabricante: str
    versiones: list = field(default_factory=list)  # nombres oficiales de archivo, la principal primero
    tienes: list = field(default_factory=list)  # archivos de tu biblioteca de este juego
    jugables: list = field(default_factory=list)
    fallan: list = field(default_factory=list)

    @property
    def estado(self):
        if self.jugables:
            return "Tienes · jugable"
        if self.tienes and len(self.fallan) == len(self.tienes):
            return "Tienes · no arranca"
        if self.tienes:
            return "Tienes · sin probar"
        return "Falta"


@dataclass
class Coleccion:
    sistema: str
    juegos: list
    no_reconocidos: list
    fuente: str

    @property
    def tienes(self):
        return [j for j in self.juegos if j.tienes]

    @property
    def faltan(self):
        return [j for j in self.juegos if not j.tienes]


# ------------------------------------------------------------------ lectura de las listas oficiales

def leer_lista_xml(flujo):
    """Lee -listxml de MAME o el DAT de FBNeo a {nombre: datos} con lo necesario para contar juegos."""
    maquinas = {}
    for _, nodo in ET.iterparse(flujo, events=("end",)):
        if nodo.tag not in ("machine", "game"):
            continue
        nombre = (nodo.get("name") or "").casefold()
        if nombre:
            driver = nodo.find("driver")
            maquinas[nombre] = {
                "d": nodo.findtext("description") or nombre,
                "c": (nodo.get("cloneof") or "").casefold(),
                "p": (nodo.get("romof") or "").casefold(),
                "s": Path((nodo.get("sourcefile") or "").replace("\\", "/")).name.casefold(),
                "f": nodo.findtext("manufacturer") or "",
                "y": nodo.findtext("year") or "",
                "e": driver.get("status", "") if driver is not None else "",
                "k": (nodo.get("isbios") == "yes" or nodo.get("isdevice") == "yes"
                      or nodo.get("runnable") == "no" or nodo.get("ismechanical") == "yes"),
            }
        nodo.clear()
    return maquinas


def _carpeta():
    import gestor_complementos
    return gestor_complementos.carpeta_complementos() / "coleccion"


def _guardar(destino, datos):
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destino.parent, suffix=".tmp", delete=False) as salida:
        temporal = Path(salida.name)
    try:
        with gzip.open(temporal, "wt", encoding="utf-8") as escritura:
            json.dump({"formato": FORMATO, "maquinas": datos}, escritura, separators=(",", ":"))
        os.replace(temporal, destino)
    finally:
        temporal.unlink(missing_ok=True)


def _leer(archivo):
    try:
        with gzip.open(archivo, "rt", encoding="utf-8") as entrada:
            datos = json.load(entrada)
    except (OSError, ValueError):
        return None
    return datos.get("maquinas") if isinstance(datos, dict) and datos.get("formato") == FORMATO else None


def lista_mame(raiz, informar, *, carpeta=None, descargar_catalogo=None):
    from gestor_bios import version_mame
    _, version = version_mame(Path(raiz))
    if not version:
        raise ValueError("No se identificó la versión de MAME instalada en RetroBat; se necesita para su lista oficial.")
    destino = Path(carpeta or _carpeta()) / f"mame-{version}.json.gz"
    guardada = _leer(destino) if destino.is_file() else None
    if guardada:
        return guardada, f"MAME {version}"
    if descargar_catalogo is None:
        from gestor_bios import descargar_catalogo
    with tempfile.TemporaryDirectory(prefix="tecnotics-coleccion-") as temporal:
        archivo = Path(temporal) / "mame.zip"
        descargar_catalogo(version, archivo, informar)
        informar(0, None, f"Leyendo la lista oficial de MAME {version} (puede tardar un minuto)…")
        with ZipFile(archivo) as comprimido:
            xml = next(i for i in comprimido.infolist() if i.filename.lower().endswith(".xml"))
            with comprimido.open(xml) as flujo:
                maquinas = leer_lista_xml(flujo)
    _guardar(destino, maquinas)
    return maquinas, f"MAME {version}"


def lista_fbneo(informar, *, carpeta=None, abrir=None):
    from gestor_piezas import LIMITE_FBNEO, URL_FBNEO
    import gestor_complementos
    destino = Path(carpeta or _carpeta()) / "fbneo.json.gz"
    guardada = _leer(destino) if destino.is_file() else None
    if guardada and time.time() - destino.stat().st_mtime < 30 * 86400:
        return guardada, "FinalBurn Neo"
    abrir = abrir or gestor_complementos._abrir_internet
    try:
        informar(0, None, "Descargando la lista oficial de FinalBurn Neo…")
        with tempfile.TemporaryDirectory(prefix="tecnotics-coleccion-") as temporal:
            archivo = Path(temporal) / "fbneo.dat"
            total = 0
            with abrir(URL_FBNEO, 30) as respuesta, archivo.open("wb") as salida:
                while bloque := respuesta.read(1024 * 1024):
                    total += len(bloque)
                    if total > LIMITE_FBNEO:
                        raise ValueError("La lista de FBNeo es más grande de lo esperado.")
                    salida.write(bloque)
            with archivo.open("rb") as flujo:
                maquinas = leer_lista_xml(flujo)
        if len(maquinas) < 1000:
            raise ValueError("La lista de FBNeo descargada está incompleta.")
        _guardar(destino, maquinas)
        return maquinas, "FinalBurn Neo"
    except (OSError, ValueError, ET.ParseError):
        if guardada:
            return guardada, "FinalBurn Neo"
        raise


def categorias_catver(informar):
    import gestor_estilos
    informar(0, None, "Leyendo las categorías de los juegos (catver.ini)…")
    archivo = gestor_estilos.lista_al_dia(gestor_estilos.CATVER_URL, "catver.ini")
    return gestor_estilos.leer_catver(archivo) if archivo else {}


# ------------------------------------------------------------------ cálculo

def _bios_raiz(maquinas, nombre):
    vistos, actual = set(), nombre
    while maquinas.get(actual, {}).get("p") and actual not in vistos:
        vistos.add(actual)
        actual = maquinas[actual]["p"]
    return actual


def es_oficial_jugable(datos, categoria, *, exigir_catver, estado_mame=False):
    # El estado de la emulación es de MAME: NAOMI o CPS se juegan en RetroBat con Flycast o FBNeo.
    if datos.get("k") or (estado_mame and datos.get("e") == "preliminary"):
        return False
    if NO_OFICIAL.search(datos.get("d", "")) or NO_OFICIAL.search(datos.get("f", "")):
        return False
    if categoria:
        principal = categoria.split("/")[0].replace("* Mature *", "").strip().casefold()
        return principal in CATEGORIAS_ARCADE
    return not exigir_catver


def pertenece(sistema, nombre, maquinas):
    if sistema in ("mame", "fbneo"):
        return True
    placas, bios = PLACAS[sistema]
    datos = maquinas[nombre]
    if datos.get("s") not in placas:
        return False
    return bios is None or _bios_raiz(maquinas, nombre) in bios


def titulo_limpio(descripcion):
    return re.sub(r"\s*\(.*$", "", descripcion).strip() or descripcion


def calcular(sistema, maquinas, catver, archivos, pruebas, *, fuente=""):
    """archivos: rutas de la biblioteca del sistema. pruebas: {ruta: estado} de las pruebas guardadas."""
    exigir_catver = sistema == "mame"
    juegos, del_sistema = {}, set()
    for nombre, datos in maquinas.items():
        if not pertenece(sistema, nombre, maquinas):
            continue
        del_sistema.add(nombre)
        clave = datos.get("c") or nombre
        categoria = catver.get(nombre) or catver.get(clave, "")
        if not es_oficial_jugable(datos, categoria, exigir_catver=exigir_catver, estado_mame=sistema == "mame"):
            continue
        principal = maquinas.get(clave, datos)
        juego = juegos.get(clave)
        if juego is None:
            juego = juegos[clave] = Juego(clave, titulo_limpio(principal.get("d", clave)),
                                          catver.get(clave) or categoria, principal.get("y", ""),
                                          principal.get("f", ""))
        juego.versiones.append(nombre)
    for juego in juegos.values():
        juego.versiones.sort(key=lambda n: (n != juego.clave, n))
    no_reconocidos = []
    for ruta in archivos:
        nombre = Path(ruta).stem.casefold()
        datos = maquinas.get(nombre)
        if datos is None or nombre not in del_sistema:
            otro = next((s for s in PLACAS if datos is not None and pertenece(s, nombre, maquinas)), None)
            if otro is None and datos is not None:
                otro = "placa:" + (datos.get("s") or "otra").removesuffix(".cpp")
            no_reconocidos.append((Path(ruta), otro))
            continue
        juego = juegos.get(datos.get("c") or nombre)
        if juego is None:  # versión no oficial (Phoenix, hack…) de un juego oficial
            juego = juegos.get(datos.get("c", ""))
        if juego is None:
            continue
        juego.tienes.append(Path(ruta))
        if pruebas.get(Path(ruta)) == "arranca":
            juego.jugables.append(Path(ruta))
        elif pruebas.get(Path(ruta)) == "falla":
            juego.fallan.append(Path(ruta))
    orden = sorted(juegos.values(), key=lambda j: j.titulo.casefold())
    return Coleccion(sistema, orden, no_reconocidos, fuente)


def coleccion(raiz, sistema, informar):
    """Arma la colección de un sistema con la biblioteca de RetroBat y las pruebas guardadas en ella."""
    from gestor_diagnostico_ui import archivos_mame
    from gestor_sin_funcionar import leer_pruebas, prueba_guardada

    raiz = Path(raiz).resolve()
    if sistema == "fbneo":
        maquinas, fuente = lista_fbneo(informar)
    else:
        maquinas, fuente = lista_mame(raiz, informar)
    catver = categorias_catver(informar)
    informar(0, None, "Comparando con tu biblioteca…")
    try:
        archivos = archivos_mame(raiz, sistema)
    except ValueError:
        archivos = []
    guardadas = leer_pruebas(raiz)
    pruebas = {}
    for ruta in archivos:
        previo = prueba_guardada(raiz, ruta, guardadas)
        if previo:
            pruebas[ruta] = previo.get("estado")
    return calcular(sistema, maquinas, catver, archivos, pruebas, fuente=fuente)


# ------------------------------------------------------------------ informe

def explicar_no_reconocido(otro):
    if otro and otro.startswith("placa:"):
        return (f"es un juego oficial de otra placa ({otro[6:]}); puede funcionar igual, "
                "pero no cuenta en este sistema")
    if otro:
        return f"es de {NOMBRES[otro]}: muévelo a roms/{otro}"
    return "no está en la lista oficial (nombre distinto, CD u otra versión)"


def guardar_informe(raiz, col):
    """Escribe un TXT (para leer) y un CSV (para planilla) en user/tecnotics-gestor/informes. Devuelve el TXT."""
    carpeta = Path(raiz) / "user" / "tecnotics-gestor" / "informes"
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    base = carpeta / f"coleccion-{col.sistema}-{marca}"
    nombre = NOMBRES.get(col.sistema, col.sistema)
    jugables = sum(1 for j in col.juegos if j.jugables)
    lineas = [
        f"Colección arcade · {nombre} · {datetime.now():%d-%m-%Y %H:%M}",
        f"Lista oficial: {col.fuente}. Solo juegos oficiales jugables (sin copias no oficiales, hacks ni prototipos).",
        "",
        f"Juegos oficiales: {len(col.juegos)} (en {sum(len(j.versiones) for j in col.juegos)} versiones)",
        f"Tienes: {len(col.tienes)} · jugables confirmados: {jugables}",
        f"Faltan: {len(col.faltan)}",
        f"Archivos de tu biblioteca que no están en la lista oficial: {len(col.no_reconocidos)}",
        "",
        "=== JUEGOS QUE FALTAN ===",
        "Busca el archivo principal; las otras versiones (regiones) también sirven.",
        "",
    ]
    por_categoria = {}
    for juego in col.faltan:
        por_categoria.setdefault(juego.categoria.split("/")[0].replace("* Mature *", "").strip() or "Sin categoría",
                                 []).append(juego)
    for categoria in sorted(por_categoria, key=str.casefold):
        lineas.append(f"--- {categoria} ({len(por_categoria[categoria])}) ---")
        for juego in por_categoria[categoria]:
            otras = ", ".join(f"{v}.zip" for v in juego.versiones[1:6])
            lineas.append(f"{juego.titulo} ({juego.anio}, {juego.fabricante})")
            lineas.append(f"    Archivo: {juego.clave}.zip" + (f" · otras versiones: {otras}" if otras else ""))
        lineas.append("")
    lineas += ["=== JUEGOS QUE TIENES ===", ""]
    for juego in col.tienes:
        lineas.append(f"{juego.titulo} · {juego.estado} · " + ", ".join(r.name for r in juego.tienes))
    if col.no_reconocidos:
        lineas += ["", "=== ARCHIVOS QUE NO ESTÁN EN LA LISTA OFICIAL DE ESTE SISTEMA ===", ""]
        lineas += [f"{r.name} · {explicar_no_reconocido(otro)}" for r, otro in col.no_reconocidos]
    texto = base.with_suffix(".txt")
    texto.write_text("\n".join(lineas) + "\n", encoding="utf-8-sig")
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8-sig") as archivo:
        salida = csv.writer(archivo, delimiter=";")
        salida.writerow(("Juego", "Categoría", "Año", "Fabricante", "Estado", "Archivo principal",
                         "Versiones oficiales", "Tus archivos"))
        for juego in col.juegos:
            salida.writerow((juego.titulo, juego.categoria, juego.anio, juego.fabricante, juego.estado,
                             f"{juego.clave}.zip", " ".join(juego.versiones),
                             " ".join(r.name for r in juego.tienes)))
    return texto
