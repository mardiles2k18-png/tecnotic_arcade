"""Estilos en «Cargar sistemas»: ver el estilo de cada juego y dejar fuera estilos enteros (p. ej. Casino).

Aquí va solo la lógica, sin ventanas, para poder probarla. La pestaña la usa desde gestor-retrobat.pyw.
"""
from collections import Counter
import json
from pathlib import Path
import tempfile
from xml.etree.ElementTree import ParseError

from gestor_core import NUEVO_LISTO, NUEVO_PENDIENTE, REPETIDO_ORIGEN
import gestor_estilos

SIN_DATO = "—"
NO_ES_JUEGO = gestor_estilos.NO_ES_JUEGO
CLAVE_PREFERENCIA = "estilos_excluidos"
NOTA_NO_ES_JUEGO = ("BIOS y piezas que los juegos necesitan para arrancar. Los juegos de MAME usan BIOS como "
                    "neogeo.zip: déjalo marcado.")
# Estados de juegos nuevos (los que se pueden traer); los ya instalados no cuentan como «dejados fuera».
ESTADOS_NUEVOS = (NUEVO_LISTO, NUEVO_PENDIENTE, REPETIDO_ORIGEN)


def crear_clasificador(raiz, fabrica=None):
    """Clasificador de estilos, o None si no se puede (faltan archivos de RetroBat, sin permisos…)."""
    try:
        return (fabrica or gestor_estilos.Clasificador)(raiz)
    except Exception:  # el estilo es opcional: sin él se sigue cargando juegos
        return None


def aviso_estilos(clasificador, excluidos):
    """Texto para avisar que el filtro por estilo no se pudo aplicar del todo, o «»."""
    if clasificador is None:
        texto = "No se pudo saber el estilo de los juegos (faltan listas de RetroBat)."
    elif clasificador.faltan:
        texto = (f"Sin internet: falta la lista de {', '.join(sorted(clasificador.faltan))}; "
                 "esos juegos salen «Sin estilo».")
    else:
        return ""
    if excluidos:
        texto += " Revisa a mano los estilos que no querías pasar."
    return texto


def estilos_de_filas(clasificador, sistema, origen, archivos, informar=None):
    """Nombre del estilo de cada archivo (None → «—»), y su explicación en español por nombre.

    Usa primero la ficha de la carpeta de origen (gamelist.xml) y, si no hay, la de RetroBat."""
    if clasificador is None:
        return [SIN_DATO] * len(archivos), {}
    try:
        fichas = gestor_estilos.leer_fichas(origen)
    except OSError:
        fichas = {}
    nombres, espanol = [], {}
    for indice, archivo in enumerate(archivos):
        if informar:
            informar(indice, len(archivos), "Buscando el estilo de cada juego…")
        if archivo is None:
            nombres.append(SIN_DATO)
            continue
        archivo = Path(archivo)
        try:
            genero = fichas.get(archivo.resolve(), ("", "", False))[1] if fichas else ""
            estilo = clasificador.estilo(sistema, archivo, genero, buscar_destino=not genero)
            nombre = clasificador.nombre(estilo)
        except Exception:  # un archivo raro no debe frenar la verificación de la carpeta
            nombre = SIN_DATO
        nombres.append(nombre)
        if nombre != SIN_DATO and nombre not in espanol:
            espanol[nombre] = clasificador.nombre_es(nombre)
    return nombres, espanol


def contar_estilos(estilos):
    """[(estilo, cantidad)] de los estilos presentes, del más común al menos común. «—» no se cuenta."""
    conteo = Counter(estilo for estilo in estilos if estilo and estilo != SIN_DATO)
    return sorted(conteo.items(), key=lambda par: (-par[1], par[0].casefold()))


def texto_opcion(nombre, cantidad, nombre_es=""):
    """«Fighting (Lucha) — 120»."""
    extra = f" ({nombre_es})" if nombre_es and nombre_es != nombre else ""
    return f"{nombre}{extra} — {cantidad}"


def opciones(conteo, excluidos):
    """[(estilo, cantidad, marcado)] para la ventana de estilos: todo marcado salvo lo que el usuario excluyó."""
    return [(nombre, cantidad, nombre not in excluidos) for nombre, cantidad in conteo]


def combinar_excluidos(previos, presentes, desmarcados):
    """Excluidos tras aceptar la ventana: se recuerdan los de otras listas y se aplican los de esta."""
    presentes = set(presentes)
    return {nombre for nombre in previos if nombre not in presentes} | (set(desmarcados) & presentes)


def a_marcar(filas, estilos_fila, excluidos):
    """Filas que «Marcar listos» marca: juegos nuevos listos cuyo estilo no está excluido."""
    return [item for item, fila in filas.items()
            if fila[3] == NUEVO_LISTO and estilos_fila.get(item, SIN_DATO) not in excluidos]


def fuera_por_estilo(filas, estilos_fila, excluidos, marcados=()):
    """Cuántos juegos nuevos quedan fuera por su estilo (los que el usuario marcó a mano no cuentan)."""
    if not excluidos:
        return 0
    return sum(1 for item, fila in filas.items()
               if fila[3] in ESTADOS_NUEVOS and item not in marcados
               and estilos_fila.get(item, SIN_DATO) in excluidos)


def leer_preferencias(archivo):
    try:
        datos = json.loads(Path(archivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def leer_excluidos(archivo):
    valor = leer_preferencias(archivo).get(CLAVE_PREFERENCIA, [])
    return {str(nombre) for nombre in valor} if isinstance(valor, list) else set()


def actualizar_preferencias(archivo, cambios):
    """Guarda `cambios` en el archivo de preferencias sin borrar lo demás (escritura segura)."""
    archivo = Path(archivo)
    datos = leer_preferencias(archivo)
    datos.update(cambios)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archivo.parent) as temporal:
        nuevo = Path(temporal) / archivo.name
        nuevo.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        nuevo.replace(archivo)


def guardar_excluidos(archivo, excluidos):
    actualizar_preferencias(archivo, {CLAVE_PREFERENCIA: sorted(excluidos, key=str.casefold)})
