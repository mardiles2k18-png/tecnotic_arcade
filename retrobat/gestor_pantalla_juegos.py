"""Marco decorativo (bezel) y tamaño de la imagen de los juegos para toda la instalación de RetroBat.

RetroBat guarda estas opciones en es_settings.cfg:
- «DECORATIONS» → global.bezel ("none" quita el marco). También existen <sistema>.bezel y
  <sistema>["juego"].bezel, que mandan sobre el global; para que valga en todos los sistemas se quitan.
- «GAME ASPECT RATIO» → global.ratio ("full" estira la imagen a toda la pantalla).
- global.nopauseonlostfocus ("1" = no pausar el juego cuando su ventana pierde el foco). RetroBat lo
  traduce en cada juego a pause_nonactive de RetroArch; sin él, una ventana abierta delante (por ejemplo
  el Explorador) deja el juego en pausa y en negro.
- teknoparrot.tp_fsmode ("1" = pantalla completa). Sin él, el lanzador de RetroBat deja en ventana los
  juegos de TeknoParrot cuyo perfil de fábrica viene en ventana, que son casi todos.
"""

from pathlib import Path
import xml.etree.ElementTree as ET

from gestor_teknoparrot_pantalla import guardar_ajustes, leer_ajustes


def _valor(config, nombre):
    nodos = config.findall(f"string[@name='{nombre}']")
    return nodos[-1].get("value", "") if nodos else ""


def _quitar(config, sufijo):
    """Quita los ajustes que terminan en `sufijo` (globales, por sistema y por juego). Devuelve cuántos."""
    nodos = [n for n in list(config) if isinstance(n.tag, str) and n.get("name", "").endswith(sufijo)]
    for nodo in nodos:
        config.remove(nodo)
    return len(nodos)


def _fijar(config, nombre, valor):
    for nodo in config.findall(f"*[@name='{nombre}']"):
        config.remove(nodo)
    ET.SubElement(config, "string", name=nombre, value=valor)


def leer_estado(raiz):
    """{"marco": muestra decoraciones, "estirar": estira la imagen, "pausar": pausa al perder el foco,
    "teknoparrot_completa": TeknoParrot forzado a pantalla completa}."""
    _, _, config = leer_ajustes(Path(raiz))
    return {"marco": _valor(config, "global.bezel").casefold() != "none",
            "estirar": _valor(config, "global.ratio").casefold() == "full",
            "pausar": _valor(config, "global.nopauseonlostfocus").casefold() not in ("1", "true"),
            "teknoparrot_completa": _valor(config, "teknoparrot.tp_fsmode") in ("1", "2")}


def aplicar(raiz, *, marco, estirar, pausar=None, teknoparrot_completa=None):
    """Aplica las opciones a todos los sistemas (None deja esa opción como está).

    Deja respaldo de es_settings.cfg. Devuelve el respaldo."""
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar la pantalla de los juegos: al salir reescribe sus ajustes.")
    raiz = Path(raiz)
    archivo, original, config = leer_ajustes(raiz)
    # Las decoraciones elegidas por sistema o por juego mandan sobre el ajuste global.
    _quitar(config, ".bezel")
    if not marco:
        _fijar(config, "global.bezel", "none")
    _quitar(config, ".ratio")
    if estirar:
        _fijar(config, "global.ratio", "full")
        # El escalado por números enteros deja bordes negros aunque se estire la imagen.
        _quitar(config, ".integerscale")
    if pausar is not None:
        _quitar(config, ".nopauseonlostfocus")
        if not pausar:
            _fijar(config, "global.nopauseonlostfocus", "1")
    if teknoparrot_completa is not None:
        # Los ajustes por juego mandan sobre el del sistema.
        _quitar(config, ".tp_fsmode")
        if teknoparrot_completa:
            _fijar(config, "teknoparrot.tp_fsmode", "1")
    return guardar_ajustes(raiz, archivo, original, config)
