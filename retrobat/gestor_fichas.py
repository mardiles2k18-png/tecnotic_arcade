"""Categorías elegidas a mano, nombres corregidos para el scraper e informe de juegos sin información.

- Categorías a mano: el usuario elige de una lista a qué categorías pertenece un juego. La elección se
  guarda en user/tecnotics-gestor/categorias-manuales.json y manda sobre lo que deduce el Gestor, así
  que no se pierde al volver a scrapear. El estilo principal también se escribe como <genre> en la ficha.
- Corregir nombre: cambia el nombre que se ve en RetroBat y, si el sistema lo permite, el nombre del
  archivo, que es el texto que usa el scraper para buscar el juego. Actualiza la ficha y las categorías.
- Informe: lista los juegos sin ficha o sin imágenes, con la razón probable y un nombre sugerido, en una
  hoja de cálculo (CSV) y en un documento (HTML) para pedir el arte que falta.
"""
import csv
from datetime import datetime
import html
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from gestor_core import destinos_accesos_windows, nombre_seguro

ARCHIVO_MANUALES = "categorias-manuales.json"
# Campos de la ficha que se revisan en el informe: etiqueta de gamelist.xml → nombre para el usuario.
MEDIOS = (("image", "imagen"), ("thumbnail", "caja"), ("marquee", "logo"), ("video", "video"))
DATOS = (("desc", "descripción"), ("releasedate", "año"), ("genre", "género"), ("developer", "desarrollador"))
# Nombres de archivo que no dicen qué juego es (carpetas del disco o del instalador).
GENERICOS = {"disccontentpc", "disccontent", "disc", "game", "games", "launcher", "setup", "start", "play",
             "binaries", "win64", "win32", "bin", "app", "main", "client", "data", "pc", "juego"}
# Texto que suele venir del que subió el juego y que confunde la búsqueda.
SOBRANTES = r"build|repack|gog|steam|portable|complete pack|pc|multi\d*|eng|esp|spanish|español|update"
DE_FANS = ("remake", "fan", "mod", "hack", "recargado", "homebrew", "fangame", "edition by", "mugen", "openbor")


def _carpeta_gestor(raiz):
    return Path(raiz) / "user" / "tecnotics-gestor"


def _texto(nodo, etiqueta):
    return (nodo.findtext(etiqueta) or "").strip() if nodo is not None else ""


# --------------------------------------------------------------------------- categorías a mano
def clave_juego(clave_sistema, carpeta, ruta):
    """Clave estable del juego: «windows/metal slug xx.lnk» (sistema y ruta dentro de su carpeta)."""
    try:
        relativa = Path(ruta).resolve().relative_to(Path(carpeta).resolve()).as_posix()
    except ValueError:
        relativa = Path(ruta).name
    return f"{clave_sistema}/{relativa}".casefold()


def cargar_manuales(raiz):
    """{clave del juego: [claves de categoría]}. Vacío si todavía no se eligió nada a mano."""
    try:
        datos = json.loads((_carpeta_gestor(raiz) / ARCHIVO_MANUALES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict):
        return {}
    return {str(clave).casefold(): [str(c) for c in valor] for clave, valor in datos.items()
            if isinstance(valor, list)}


def _guardar_manuales(raiz, manuales):
    archivo = _carpeta_gestor(raiz) / ARCHIVO_MANUALES
    archivo.parent.mkdir(parents=True, exist_ok=True)
    temporal = archivo.with_name(archivo.name + ".tmp")
    temporal.write_text(json.dumps(dict(sorted(manuales.items())), ensure_ascii=False, indent=1),
                        encoding="utf-8")
    temporal.replace(archivo)


def asignar_categorias(raiz, juegos, claves, generos):
    """Guarda a mano las categorías de uno o varios juegos (JuegoRetroBat). `claves` vacío = automático.

    El primer estilo elegido (Fighting, Beat'em Up…) se escribe también como género en la ficha, para
    que RetroBat y la Biblioteca lo vean igual. Devuelve los nombres de los juegos cambiados.
    """
    from gestor_biblioteca import catalogo_juegos, guardar_catalogo
    from gestor_categorias import retrobat_abierto
    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar categorías: al salir reescribe las fichas.")
    claves = list(dict.fromkeys(claves))
    manuales = cargar_manuales(raiz)
    estilo = next((int(c[1:]) for c in claves if c.startswith("g") and c[1:].isdigit()), None)
    genero = generos.get(estilo) if estilo is not None else None
    por_sistema = {}
    for juego in juegos:
        clave = clave_juego(juego.clave, juego.sistema.carpeta, juego.ruta)
        if claves:
            manuales[clave] = claves
        else:
            manuales.pop(clave, None)
        por_sistema.setdefault(juego.sistema, []).append(juego)
    if genero is not None:
        for sistema, lista in por_sistema.items():
            archivo, original, catalogo, nodos = catalogo_juegos(sistema)
            for juego in lista:
                encontrados = nodos.get(juego.ruta)
                if not encontrados:
                    nodo = ET.SubElement(catalogo, "game")
                    ET.SubElement(nodo, "path").text = "./" + juego.ruta.relative_to(sistema.carpeta).as_posix()
                    ET.SubElement(nodo, "name").text = juego.titulo
                    encontrados = [nodo]
                for nodo in encontrados:
                    etiqueta = nodo.find("genre")
                    if etiqueta is None:
                        etiqueta = ET.SubElement(nodo, "genre")
                    etiqueta.text = genero.nombre_es or genero.nombre_en
            guardar_catalogo(archivo, original, catalogo)
    _guardar_manuales(raiz, manuales)
    return [juego.titulo for juego in juegos]


def categorias_actuales(raiz, juego, nombre_estilo, categorias):
    """Claves de categoría que el juego tiene ahora (a mano, o deducidas), para marcar la lista."""
    from gestor_categorias import SAGAS, es_de_saga
    manual = cargar_manuales(raiz).get(clave_juego(juego.clave, juego.sistema.carpeta, juego.ruta))
    if manual is not None:
        return list(manual)
    claves = [c.clave for c in categorias if c.clave.startswith("g") and c.nombre == nombre_estilo]
    claves += [clave for clave in SAGAS if es_de_saga(clave, juego.titulo, juego.ruta.stem)]
    return claves


# --------------------------------------------------------------------------- nombre para el scraper
def es_generico(nombre):
    return re.sub(r"[^a-z0-9]", "", nombre.casefold()) in GENERICOS or bool(
        re.fullmatch(r"disc\w*|setup\w*|launcher\w*", nombre.casefold()))


def nombre_sugerido(nombre):
    """Nombre limpio para buscar el juego: sin etiquetas de quien lo subió, versiones ni marcas."""
    texto = nombre.strip()
    if "_" in texto and " " in texto:
        texto = re.sub(r"_[^\s_]+$", "", texto)  # «Soldiers' Soul_ElEnemigos» → «Soldiers' Soul»
    texto = texto.replace("_", " ")
    texto = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", " ", texto)
    texto = re.sub(r"\s*[-–]?\s*\b(?:v|ver\.?|version|versión)\s*\d+(?:[.\d]*).*$", "", texto, flags=re.I)
    texto = re.sub(r"\s*[-–]\s*\d+(?:\.\d+)+.*$", "", texto)
    texto = re.sub(r"\s+\d+(?:\.\d+){1,}\s*$", "", texto)
    anterior = None
    while anterior != texto:
        anterior = texto
        texto = re.sub(rf"[\s\-–]+(?:{SOBRANTES})\s*$", "", texto, flags=re.I)
    texto = re.sub(r"\s{2,}", " ", texto).strip(" -–_.")
    return texto or nombre.strip()


def puede_renombrar_archivo(juego):
    """En arcade el nombre del archivo es el código de la ROM: cambiarlo rompe el juego."""
    from gestor_categorias import _es_arcade
    return not (_es_arcade(juego.sistema.identificador) or _es_arcade(juego.clave)
                or getattr(juego.sistema, "es_mame", False))


def _reemplazar_en_colecciones(raiz, carpeta_sistema, vieja, nueva):
    """Cambia la ruta del juego en las colecciones de RetroBat. Devuelve cuántas líneas cambió."""
    carpeta = Path(raiz) / "emulationstation" / ".emulationstation" / "collections"
    fin = f"/{carpeta_sistema.name}/{vieja}".casefold()
    cambios = 0
    for archivo in sorted(carpeta.glob("custom-*.cfg")) if carpeta.is_dir() else ():
        try:
            lineas = archivo.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        nuevas = []
        for linea in lineas:
            limpia = linea.strip().replace("\\", "/")
            if limpia.casefold().endswith(fin):
                linea = limpia[: len(limpia) - len(vieja)] + nueva
                cambios += 1
            nuevas.append(linea)
        if nuevas != lineas:
            temporal = archivo.with_name(archivo.name + ".tmp")
            temporal.write_text("".join(f"{linea}\n" for linea in nuevas), encoding="utf-8")
            temporal.replace(archivo)
    return cambios


def corregir_nombre(raiz, juego, nombre, *, renombrar_archivo=True):
    """Nombre visible en RetroBat y, si se pide, nombre del archivo (el que busca el scraper).

    Devuelve la ruta final del juego. Con RetroBat abierto no se toca nada.
    """
    from gestor_biblioteca import catalogo_juegos, guardar_catalogo
    from gestor_categorias import retrobat_abierto
    nombre = nombre.strip()
    if not nombre or any(ord(letra) < 32 for letra in nombre):
        raise ValueError("Escribe un nombre válido.")
    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de corregir el nombre: al salir reescribe las fichas.")
    sistema = juego.sistema
    ruta = juego.ruta
    if not ruta.exists():
        raise ValueError("El juego ya no está en su carpeta. Pulsa Actualizar.")
    nueva_ruta = ruta
    if renombrar_archivo:
        if not puede_renombrar_archivo(juego):
            raise ValueError("En los sistemas arcade el archivo tiene el código de la ROM y no se puede renombrar.")
        archivo = re.sub(r'[<>:"/\\|?*]', " ", nombre)
        archivo = re.sub(r"\s{2,}", " ", archivo).strip(" .")
        nombre_seguro(archivo)
        sufijo = ruta.suffix if ruta.is_file() or ruta.suffix.casefold() in {".pc", ".win", ".windows"} else ""
        nueva_ruta = ruta.with_name(archivo + sufijo)
        if nueva_ruta != ruta and nueva_ruta.exists() and nueva_ruta.resolve() != ruta.resolve():
            raise ValueError(f"Ya existe otro juego llamado «{nueva_ruta.name}» en {sistema.nombre}.")

    ficha, original, catalogo, nodos = catalogo_juegos(sistema)
    vieja_rel = ruta.relative_to(sistema.carpeta).as_posix()
    nueva_rel = nueva_ruta.relative_to(sistema.carpeta).as_posix()
    encontrados = nodos.get(ruta)
    if not encontrados:
        nodo = ET.SubElement(catalogo, "game")
        ET.SubElement(nodo, "path")
        encontrados = [nodo]
    for nodo in encontrados:
        nodo.find("path").text = "./" + nueva_rel
        etiqueta = nodo.find("name")
        if etiqueta is None:
            etiqueta = ET.SubElement(nodo, "name")
        etiqueta.text = nombre

    if nueva_ruta != ruta:
        if nueva_ruta.name.casefold() == ruta.name.casefold():  # solo mayúsculas: Windows necesita un paso intermedio
            intermedia = ruta.with_name(ruta.name + ".tecnotics-renombrando")
            ruta.rename(intermedia)
            intermedia.rename(nueva_ruta)
        else:
            ruta.rename(nueva_ruta)
    try:
        guardar_catalogo(ficha, original, catalogo)
    except (OSError, ValueError):
        if nueva_ruta != ruta:
            nueva_ruta.rename(ruta)
        raise
    if nueva_ruta != ruta:
        _reemplazar_en_colecciones(raiz, sistema.carpeta, vieja_rel, nueva_rel)
        manuales = cargar_manuales(raiz)
        vieja_clave = clave_juego(juego.clave, sistema.carpeta, ruta)
        if vieja_clave in manuales:
            manuales[f"{juego.clave}/{nueva_rel}".casefold()] = manuales.pop(vieja_clave)
            _guardar_manuales(raiz, manuales)
    return nueva_ruta


# --------------------------------------------------------------------------- informe del scraper
def _existe(sistema, texto):
    if not texto:
        return False
    ruta = Path(texto.replace("\\", "/"))
    if not ruta.is_absolute():
        ruta = sistema.carpeta / texto.replace("\\", "/").removeprefix("./")
    return ruta.is_file()


def razon_probable(juego, nodo, sugerido, destino=None):
    """Explicación en palabras simples de por qué el scraper no encontró el juego, y qué hacer."""
    nombre = juego.ruta.stem
    if es_generico(nombre):
        abre = f" (abre {destino.name})" if destino else ""
        return ("Nombre genérico", f"El archivo se llama «{nombre}»{abre}, que no es el nombre del juego. "
                "El scraper busca por ese nombre. Revisa qué juego es y usa «Corregir nombre…».")
    if sugerido and sugerido.casefold() != nombre.casefold():
        return ("Texto de más en el nombre", f"El nombre «{nombre}» tiene texto que confunde la búsqueda. "
                f"Prueba con «{sugerido}» (Corregir nombre…) y vuelve a scrapear.")
    palabras = nombre.casefold()
    if any(re.search(rf"\b{re.escape(p)}\b", palabras) for p in DE_FANS):
        return ("Juego de fans o modificado", "Parece un juego hecho por fans o una versión modificada. "
                "Las bases de datos del scraper casi nunca los tienen: hay que crear su arte.")
    if nodo is None:
        return ("Sin scrapear", "Todavía no tiene ficha. Scrapéalo en RetroBat; si no aparece, revisa el nombre.")
    if _texto(nodo, "desc") and not _existe(juego.sistema, _texto(nodo, "image")):
        return ("Ficha sin imágenes", "Se encontró la ficha pero no las imágenes. Vuelve a scrapear solo los "
                "medios o crea las imágenes.")
    if not puede_renombrar_archivo(juego):
        return ("ROM no reconocida", "El scraper no reconoce esta ROM (puede ser un hack, un clon raro o un "
                "archivo distinto del oficial). Revisa la ROM o crea su arte.")
    return ("No está en la base del scraper", "El nombre parece correcto, pero la base del scraper no lo tiene "
            "o lo conoce con otro nombre (juego reciente, poco conocido o versión de PC). Busca su nombre "
            "oficial o crea su arte.")


def filas_informe(juegos, informar=None):
    """Una fila por juego sin descripción o sin imagen: lo que se sabe, lo que falta y la razón probable."""
    from gestor_biblioteca import catalogo_juegos
    filas = []
    catalogos, accesos = {}, {}
    for indice, juego in enumerate(juegos):
        if informar:
            informar(indice, len(juegos), "Revisando las fichas de cada juego…")
        sistema = juego.sistema
        if sistema not in catalogos:
            try:
                catalogos[sistema] = catalogo_juegos(sistema)[3]
            except (OSError, ValueError, ET.ParseError):
                catalogos[sistema] = {}
            accesos[sistema] = (destinos_accesos_windows(sistema.carpeta, solo_existentes=False)
                                if sistema.identificador == "windows" else {})
        nodos = catalogos[sistema].get(juego.ruta)
        nodo = nodos[0] if nodos else None
        faltan = [nombre for etiqueta, nombre in DATOS if not _texto(nodo, etiqueta)]
        faltan += [nombre for etiqueta, nombre in MEDIOS if not _existe(sistema, _texto(nodo, etiqueta))]
        if "descripción" not in faltan and "imagen" not in faltan:
            continue
        destino = accesos[sistema].get(juego.ruta)
        sugerido = "" if es_generico(juego.ruta.stem) else nombre_sugerido(juego.ruta.stem)
        tipo, razon = razon_probable(juego, nodo, sugerido, destino)
        fecha = _texto(nodo, "releasedate")
        filas.append({
            "Sistema": sistema.nombre,
            "Juego": juego.titulo,
            "Archivo": juego.ruta.name,
            "Año": fecha[:4] if fecha[:4].isdigit() else "",
            "Género": _texto(nodo, "genre"),
            "Desarrollador": _texto(nodo, "developer"),
            "Estado": "Sin información" if "descripción" in faltan and "imagen" in faltan else "Incompleto",
            "Qué falta": ", ".join(faltan),
            "Razón probable": tipo,
            "Explicación": razon,
            "Nombre sugerido": sugerido if sugerido.casefold() != juego.ruta.stem.casefold() else "",
            "Programa que abre": str(destino) if destino else "",
        })
    return sorted(filas, key=lambda f: (f["Sistema"].casefold(), f["Estado"] != "Sin información",
                                        f["Juego"].casefold()))


def _documento(filas, titulo, fecha):
    columnas = ("Juego", "Sistema", "Año", "Género", "Qué falta", "Razón probable", "Nombre sugerido")
    cuerpo = "".join(
        "<tr>" + "".join(f"<td>{html.escape(fila[c])}</td>" for c in columnas) + "</tr>"
        + f"<tr class='nota'><td colspan='{len(columnas)}'>{html.escape(fila['Explicación'])}</td></tr>"
        for fila in filas)
    sin = sum(f["Estado"] == "Sin información" for f in filas)
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>{html.escape(titulo)}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1c1c1c;background:#fff}}
h1{{font-size:22px;margin:0 0 4px}} p{{max-width:900px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f0f0f0}} tr.nota td{{color:#555;font-size:12px;border-top:none}}
</style></head><body>
<h1>{html.escape(titulo)}</h1>
<p>Generado por el Gestor Arcade Tecnoticis el {fecha}. {len(filas)} juegos con ficha incompleta,
{sin} de ellos sin ninguna información.</p>
<p><b>Para Creative Studio:</b> por cada juego hace falta lo indicado en «Qué falta»: <i>imagen</i>
(captura o arte principal, 16:9), <i>caja</i> (portada vertical), <i>logo</i> (fondo transparente),
<i>video</i> (10–30 s de juego) y <i>descripción</i> (2–4 líneas en español). Arte original o con
licencia libre.</p>
<table><thead><tr>{''.join(f'<th>{c}</th>' for c in columnas)}</tr></thead><tbody>{cuerpo}</tbody></table>
</body></html>"""


def guardar_informe(raiz, filas, alcance="todos los sistemas"):
    """Escribe el CSV (se abre con Excel) y el documento HTML. Devuelve (csv, html)."""
    carpeta = _carpeta_gestor(raiz) / "informes"
    carpeta.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    base = carpeta / f"juegos-sin-informacion-{ahora:%Y%m%d-%H%M%S}"
    tabla = base.with_suffix(".csv")
    with tabla.open("w", encoding="utf-8-sig", newline="") as salida:
        columnas = list(filas[0]) if filas else ["Sistema", "Juego", "Archivo"]
        escritor = csv.DictWriter(salida, fieldnames=columnas, delimiter=";")
        escritor.writeheader()
        escritor.writerows(filas)
    documento = base.with_suffix(".html")
    documento.write_text(_documento(filas, f"Juegos sin información ({alcance})", f"{ahora:%d-%m-%Y %H:%M}"),
                         encoding="utf-8")
    return tabla, documento
