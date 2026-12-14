"""Juegos probados: compara los juegos que funcionaban en un RetroBat anterior con los de la instalación actual.

La referencia se toma una vez desde otro RetroBat (por ejemplo, la copia recuperada de un disco) y se guarda
dentro de la instalación actual, en user/tecnotics-gestor/referencia-juegos.json, para que siga disponible
aunque la copia antigua se borre. Al cargar una categoría o un sistema nuevo se ve si ya están los mismos
juegos que antes eran jugables, cuáles faltan, cuáles hay que volver a probar y cuáles son nuevos.
"""

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from gestor_categorias import SISTEMAS_ARCADE, cargar_arcade, clave_grupo
from gestor_core import sistemas_instalados
from gestor_sin_funcionar import leer_pruebas, prueba_guardada, registro_gestor

ARCHIVO = "referencia-juegos.json"
VERSION = 1

# Estados que muestra la pestaña.
JUGABLE = "Jugable"
NO_ARRANCA = "No arranca"
SIN_PROBAR = "Sin probar"
NO_ESTA = "No está"

_PRIORIDAD = {JUGABLE: 3, NO_ARRANCA: 2, SIN_PROBAR: 1, NO_ESTA: 0}
_CARPETAS_MEDIOS = {"images", "videos", "manuals", "media", "downloaded_images", "downloaded_videos"}
_ESTADO_PRUEBA = {"arranca": JUGABLE, "falla": NO_ARRANCA}


@dataclass
class JuegoLeido:
    clave: str
    sistema: str
    ruta: str  # relativa a la carpeta RetroBat, con «/»
    nombre: str
    estado: str
    motor: str = ""


@dataclass
class Fila:
    clave: str
    nombre: str
    sistemas_antes: set = field(default_factory=set)
    sistemas_ahora: set = field(default_factory=set)
    antes: str = NO_ESTA
    ahora: str = NO_ESTA
    motor_antes: str = ""
    categorias_antes: set = field(default_factory=set)
    categorias_ahora: set = field(default_factory=set)

    @property
    def categorias(self):
        return self.categorias_antes | self.categorias_ahora

    @property
    def grupo(self):
        """Clasificación para filtrar la tabla."""
        if self.antes == JUGABLE:
            if self.ahora == JUGABLE:
                return "igual"
            if self.ahora == NO_ESTA:
                return "falta"
            if self.ahora == SIN_PROBAR:
                return "por_probar"
            return "empeoro"
        if self.ahora == JUGABLE:
            return "nuevo"
        return "otro"


def _es_arcade(sistema):
    return sistema.casefold() in SISTEMAS_ARCADE or sistema.casefold() in ("teknoparrot", "psxarcade")


def clave_juego(sistema, archivo, nombre=""):
    """Identifica el mismo juego en dos instalaciones.

    En arcade manda el nombre del archivo (kof98.zip es el mismo juego en MAME, FBNeo o una subcarpeta);
    en los demás sistemas, el título sin región ni revisión dentro del mismo sistema.
    """
    base = Path(archivo).name
    if base.casefold().endswith((".zip", ".7z", ".teknoparrot")):
        base = base.rsplit(".", 1)[0]
    if _es_arcade(sistema):
        return "arcade:" + base.casefold()
    return f"{sistema.casefold()}:{clave_grupo(nombre or base) or base.casefold()}"


def _leer_fichas(carpeta):
    fichas = {}
    try:
        raiz = ET.parse(carpeta / "gamelist.xml").getroot()
    except (OSError, ET.ParseError):
        return fichas
    for juego in raiz.iter("game"):
        ruta = (juego.findtext("path") or "").strip().replace("\\", "/")
        if not ruta:
            continue
        completa = (carpeta / ruta.removeprefix("./")).resolve()
        fichas[completa] = ((juego.findtext("name") or "").strip(),
                            (juego.findtext("hidden") or "").strip().casefold() == "true")
    return fichas


def _archivos_juego(carpeta, extensiones):
    """Como RetroBat: archivos con extensión del sistema, también en subcarpetas.

    Una carpeta con extensión del sistema («Juego.teknoparrot») es un juego y no se recorre por dentro.
    """
    encontrados, pendientes = [], [carpeta]
    while pendientes:
        actual = pendientes.pop()
        try:
            entradas = list(actual.iterdir())
        except OSError:
            continue
        for entrada in entradas:
            if entrada.suffix.casefold() in extensiones:
                encontrados.append(entrada.resolve())
            elif entrada.is_dir() and entrada.name.casefold() not in _CARPETAS_MEDIOS:
                pendientes.append(entrada)
    return encontrados


def _estado_prueba(raiz, ruta, pruebas):
    guardada = prueba_guardada(raiz, ruta, pruebas)
    if guardada:
        return _ESTADO_PRUEBA.get(guardada.get("estado"), SIN_PROBAR), guardada.get("motor", "")
    return SIN_PROBAR, ""


def _estado_registrado(raiz, ruta, pruebas):
    """Estado de la prueba tal como quedó guardado, aunque el archivo haya cambiado después (copia antigua)."""
    try:
        previo = pruebas.get(Path(ruta).relative_to(raiz).as_posix())
    except ValueError:
        previo = None
    if isinstance(previo, dict):
        return _ESTADO_PRUEBA.get(previo.get("estado"), SIN_PROBAR), previo.get("motor", "")
    return SIN_PROBAR, ""


def leer_instalacion(raiz, informar=lambda *_: None, *, exigir_sin_cambios=True):
    """Juegos que RetroBat muestra en la instalación, con el resultado de su prueba."""
    raiz = Path(raiz).resolve()
    sistemas = sistemas_instalados(raiz)
    pruebas = leer_pruebas(raiz)
    roms = cargar_arcade(raiz)
    juegos = []
    for numero, (_, sistema) in enumerate(sorted(sistemas.items()), 1):
        informar(numero, len(sistemas) + 1, f"Leyendo {sistema.nombre}…")
        if not sistema.carpeta.is_dir():
            continue
        fichas = _leer_fichas(sistema.carpeta)
        rutas = {r for r, (_, oculto) in fichas.items() if not oculto}
        ocultas = {r for r, (_, oculto) in fichas.items() if oculto}
        rutas.update(_archivos_juego(sistema.carpeta, sistema.extensiones))
        nombre_sistema = sistema.carpeta.name.casefold()
        arcade = _es_arcade(nombre_sistema) or _es_arcade(sistema.identificador)
        for ruta in sorted(rutas - ocultas):
            if not ruta.exists() or not ruta.is_relative_to(raiz):
                continue
            nombre = fichas.get(ruta, ("", False))[0]
            if not nombre and arcade and (rom := roms.get(ruta.stem.casefold())):
                nombre = rom[0]
            nombre = nombre or ruta.stem
            if exigir_sin_cambios:
                estado, motor = _estado_prueba(raiz, ruta, pruebas)
            else:
                estado, motor = _estado_registrado(raiz, ruta, pruebas)
            juegos.append(JuegoLeido(clave_juego(nombre_sistema, ruta.name, nombre), nombre_sistema,
                                     ruta.relative_to(raiz).as_posix(), nombre, estado, motor))
    return juegos


def leer_categorias(raiz):
    """{ruta relativa a RetroBat («roms/mame/sf2.zip»): {categorías}} según las colecciones propias."""
    raiz = Path(raiz).resolve()
    carpeta = raiz / "emulationstation" / ".emulationstation" / "collections"
    resultado = {}
    for archivo in sorted(carpeta.glob("custom-*.cfg")) if carpeta.is_dir() else ():
        nombre = archivo.stem.removeprefix("custom-")
        try:
            lineas = archivo.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for linea in lineas:
            linea = linea.strip().replace("\\", "/")
            if not linea:
                continue
            if linea.startswith("./"):
                relativa = linea[2:]
            else:
                # Ruta completa, posiblemente de otra letra de disco: se toma desde «roms/».
                partes = linea.split("/")
                indices = [i for i, p in enumerate(partes) if p.casefold() == "roms"]
                if not indices:
                    continue
                relativa = "/".join(partes[indices[-1]:])
            resultado.setdefault(relativa.casefold(), set()).add(nombre)
    return resultado


def categorias_clasificadas(raiz, claves, informar=lambda *_: None):
    """{ruta relativa: {categorías}} calculadas por el Gestor, aunque la colección no esté en RetroBat.

    Sirve cuando la lista de una categoría se perdió o todavía no se activó. Si falta algo para
    clasificar (listas de estilos), devuelve lo que pueda sin interrumpir.
    """
    if not claves:
        return {}
    import gestor_categorias as gc
    raiz = Path(raiz).resolve()
    try:
        analisis = gc.analizar(raiz, gc.estado_guardado(raiz)["elecciones"], informar)
    except Exception:  # noqa: BLE001 - la comparación sigue con las colecciones guardadas
        return {}
    resultado = {}
    for categoria in analisis.categorias:
        if categoria.clave not in claves:
            continue
        for grupo in categoria.grupos:
            for juego in grupo.versiones:
                try:
                    relativa = Path(juego.ruta).resolve().relative_to(raiz).as_posix().casefold()
                except ValueError:
                    continue
                resultado.setdefault(relativa, set()).add(categoria.nombre)
    return resultado


def claves_activas(raiz):
    import gestor_categorias as gc
    return set(gc.estado_guardado(raiz)["activas"])


def _unir(a, b):
    for clave, valores in b.items():
        a.setdefault(clave, set()).update(valores)
    return a


def crear_referencia(origen, informar=lambda *_: None):
    """Lee el RetroBat anterior y devuelve la referencia lista para guardar."""
    origen = Path(origen).resolve()
    if not (origen / "roms").is_dir():
        raise ValueError("La carpeta elegida no es una instalación de RetroBat (no tiene «roms»).")
    juegos = leer_instalacion(origen, informar, exigir_sin_cambios=False)
    activas = claves_activas(origen)
    categorias = _unir(leer_categorias(origen), categorias_clasificadas(origen, activas, informar))
    datos = {}
    for juego in juegos:
        previo = datos.get(juego.clave)
        cats = sorted(categorias.get(juego.ruta.casefold(), ()))
        if previo is None:
            datos[juego.clave] = {"nombre": juego.nombre, "estado": juego.estado, "motor": juego.motor,
                                  "sistemas": [juego.sistema], "rutas": [juego.ruta], "categorias": cats}
            continue
        if juego.sistema not in previo["sistemas"]:
            previo["sistemas"].append(juego.sistema)
        previo["rutas"].append(juego.ruta)
        previo["categorias"] = sorted(set(previo["categorias"]) | set(cats))
        if _PRIORIDAD[juego.estado] > _PRIORIDAD[previo["estado"]]:
            previo.update(estado=juego.estado, motor=juego.motor, nombre=juego.nombre)
    # Otra copia del mismo juego (oculta en el menú o en otra subcarpeta) pudo quedar probada.
    for ruta, prueba in leer_pruebas(origen).items():
        partes = ruta.split("/")
        if len(partes) < 3 or not isinstance(prueba, dict):
            continue
        dato = datos.get(clave_juego(partes[1], partes[-1]))
        estado = _ESTADO_PRUEBA.get(prueba.get("estado"), SIN_PROBAR)
        if dato and _PRIORIDAD[estado] > _PRIORIDAD[dato["estado"]]:
            dato.update(estado=estado, motor=prueba.get("motor", ""))
    return {"version": VERSION, "origen": str(origen), "categorias_activas": sorted(activas), "fecha": datetime.now().isoformat(timespec="seconds"),
            "juegos": datos}


def guardar_referencia(raiz, referencia):
    destino = registro_gestor(Path(raiz), ARCHIVO)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp")
    temporal.write_text(json.dumps(referencia, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(destino)
    return destino


def leer_referencia(raiz):
    try:
        datos = json.loads(registro_gestor(Path(raiz), ARCHIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) and isinstance(datos.get("juegos"), dict) else None


def comparar(raiz, referencia, informar=lambda *_: None):
    """Filas con el estado de cada juego antes (referencia) y ahora (instalación actual)."""
    raiz = Path(raiz).resolve()
    filas = {}
    for clave, dato in (referencia or {}).get("juegos", {}).items():
        filas[clave] = Fila(clave, dato.get("nombre") or clave.split(":", 1)[-1], set(dato.get("sistemas", ())),
                            antes=dato.get("estado", SIN_PROBAR), motor_antes=dato.get("motor", ""),
                            categorias_antes=set(dato.get("categorias", ())))
    activas = claves_activas(raiz) | set((referencia or {}).get("categorias_activas", ()))
    categorias = _unir(leer_categorias(raiz), categorias_clasificadas(raiz, activas, informar))
    for juego in leer_instalacion(raiz, informar):
        fila = filas.get(juego.clave)
        if fila is None:
            fila = filas[juego.clave] = Fila(juego.clave, juego.nombre)
        fila.sistemas_ahora.add(juego.sistema)
        fila.categorias_ahora |= categorias.get(juego.ruta.casefold(), set())
        if _PRIORIDAD[juego.estado] > _PRIORIDAD[fila.ahora]:
            fila.ahora = juego.estado
    return sorted(filas.values(), key=lambda f: f.nombre.casefold())


def resumen(filas):
    """Conteos para el texto de arriba de la tabla."""
    antes = [f for f in filas if f.antes == JUGABLE]
    return {
        "jugables_antes": len(antes),
        "probados_antes": sum(1 for f in filas if f.antes in (JUGABLE, NO_ARRANCA)),
        "presentes": sum(1 for f in antes if f.ahora != NO_ESTA),
        "igual": sum(1 for f in antes if f.ahora == JUGABLE),
        "por_probar": sum(1 for f in antes if f.ahora == SIN_PROBAR),
        "empeoro": sum(1 for f in antes if f.ahora == NO_ARRANCA),
        "falta": sum(1 for f in antes if f.ahora == NO_ESTA),
        "nuevo": sum(1 for f in filas if f.grupo == "nuevo"),
        "jugables_ahora": sum(1 for f in filas if f.ahora == JUGABLE),
    }


def texto_resumen(datos):
    if not datos["jugables_antes"] and not datos["jugables_ahora"]:
        return "No hay juegos probados en esta selección."
    partes = [f"Antes: {datos['jugables_antes']} jugables (de {datos['probados_antes']} probados).",
              f"Ahora: {datos['jugables_ahora']} jugables."]
    if datos["jugables_antes"]:
        partes.append(f"De los que funcionaban: {datos['igual']} ya probados y jugables, "
                      f"{datos['por_probar']} por probar, {datos['empeoro']} ahora no arrancan y "
                      f"{datos['falta']} faltan.")
    if datos["nuevo"]:
        partes.append(f"{datos['nuevo']} jugables nuevos que antes no estaban o no arrancaban.")
    diferencia = datos["jugables_ahora"] - datos["jugables_antes"]
    if diferencia > 0:
        partes.append(f"Tienes {diferencia} jugables más que antes.")
    elif diferencia < 0:
        partes.append(f"Te faltan {-diferencia} jugables para igualar lo de antes.")
    else:
        partes.append("Tienes la misma cantidad de jugables que antes.")
    return " ".join(partes)


def exportar_csv(destino, filas):
    import csv
    with open(destino, "w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(("Juego", "Antes", "Ahora", "Sistemas antes", "Sistemas ahora", "Categorías"))
        for fila in filas:
            escritor.writerow((fila.nombre, fila.antes, fila.ahora, ", ".join(sorted(fila.sistemas_antes)),
                               ", ".join(sorted(fila.sistemas_ahora)), ", ".join(sorted(fila.categorias))))

