"""Edición de nombres y retirada de juegos instalados (uno a uno o todos los de un estilo)."""
from collections import defaultdict
import io
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

from gestor_core import CARPETAS_MULTIMEDIA, destinos_accesos_windows, discos_mame, requiere_importacion_manual
from gestor_duplicados import clave_titulo, guardar_respaldo, marca_archivo, restaurar_respaldo, validar_entrada
from gestor_estilos import NO_ES_JUEGO, SIN_ESTILO, Clasificador, leer_fichas


def catalogo_juegos(sistema):
    archivo = sistema.carpeta / "gamelist.xml"
    if archivo.is_symlink():
        raise ValueError("El catálogo es un enlace a otro archivo.")
    original = archivo.read_bytes() if archivo.exists() else None
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    lista = ET.fromstring(original, parser=parser) if original is not None else ET.Element("gameList")
    if lista.tag != "gameList":
        raise ValueError("gamelist.xml no contiene una lista de juegos.")
    juegos = {}
    for nodo in lista.findall("game") + lista.findall("folder"):
        texto = nodo.findtext("path", "").strip().replace("\\", "/")
        if texto:
            ruta = sistema.carpeta / texto
            # Las rutas con .. pueden aparecer en metadatos antiguos.
            if ".." in ruta.parts:
                ruta = ruta.resolve()
            juegos.setdefault(ruta, []).append(nodo)
    return archivo, original, lista, juegos


def guardar_catalogo(archivo, original, lista):
    buffer = io.BytesIO()
    ET.ElementTree(lista).write(buffer, encoding="utf-8", xml_declaration=True)
    contenido = buffer.getvalue()
    guardar_contenido_catalogo(archivo, original, contenido)
    return contenido


def guardar_contenido_catalogo(archivo, original, contenido):
    if archivo.is_symlink():
        raise ValueError("El catálogo es un enlace a otro archivo.")
    actual = archivo.read_bytes() if archivo.exists() else None
    if actual != original:
        raise ValueError("RetroBat modificó el catálogo. Actualiza la biblioteca e inténtalo de nuevo.")
    if contenido is None:
        archivo.unlink()
        return
    with tempfile.TemporaryDirectory(dir=archivo.parent) as temporal:
        preparado = Path(temporal) / archivo.name
        preparado.write_bytes(contenido)
        preparado.replace(archivo)


def aplicar_visibilidad_duplicados(raiz, grupo, visibles):
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de cambiar qué versiones se ven en el menú.")
    if not visibles or not visibles <= {entrada.ruta for entrada in grupo.entradas}:
        raise ValueError("Marca al menos una versión del grupo para conservarla visible.")

    catalogos = {}
    for entrada in grupo.entradas:
        validar_entrada(raiz, entrada)
        sistema = entrada.sistema
        archivo = sistema.carpeta / "gamelist.xml"
        if archivo not in catalogos:
            catalogos[archivo] = catalogo_juegos(sistema)
        _, _, lista, juegos = catalogos[archivo]
        nodos = juegos.get(entrada.ruta)
        if not nodos:
            if entrada.ruta in visibles:
                continue
            nodo = ET.SubElement(lista, "folder" if entrada.ruta.is_dir() else "game")
            ET.SubElement(nodo, "path").text = "./" + entrada.ruta.relative_to(sistema.carpeta).as_posix()
            ET.SubElement(nodo, "name").text = entrada.ruta.stem
            nodos = [nodo]
        for nodo in nodos:
            oculto = nodo.find("hidden")
            if oculto is None:
                oculto = ET.SubElement(nodo, "hidden")
            oculto.text = "false" if entrada.ruta in visibles else "true"

    completados = []
    try:
        for archivo, original, lista, _ in catalogos.values():
            if original is None and not len(lista):
                continue
            escrito = guardar_catalogo(archivo, original, lista)
            completados.append((archivo, escrito, original))
    except (OSError, ValueError):
        for archivo, escrito, original in reversed(completados):
            guardar_contenido_catalogo(archivo, escrito, original)
        raise


def editar_nombre(raiz, entrada, nombre):
    nombre = nombre.strip()
    if not nombre or any(ord(caracter) < 32 for caracter in nombre):
        raise ValueError("Escribe un nombre válido.")
    validar_entrada(raiz, entrada)
    archivo, original, lista, juegos = catalogo_juegos(entrada.sistema)
    nodos = juegos.get(entrada.ruta)
    if not nodos:
        nodo = ET.SubElement(lista, "game")
        ET.SubElement(nodo, "path").text = "./" + entrada.ruta.relative_to(entrada.sistema.carpeta).as_posix()
        nodos = [nodo]
    for nodo in nodos:
        etiqueta = nodo.find("name")
        if etiqueta is None:
            etiqueta = ET.SubElement(nodo, "name")
        etiqueta.text = nombre
    guardar_catalogo(archivo, original, lista)
    return nombre


def archivos_windows(raiz, entrada):
    ruta = entrada.ruta
    accesos = destinos_accesos_windows(entrada.sistema.carpeta)
    es_acceso = ruta.suffix.lower() == ".lnk"
    objetivo = accesos.get(ruta) if es_acceso else ruta
    if objetivo is None:
        return [ruta]

    biblioteca = raiz.resolve() / "library" / "windows"
    roms = entrada.sistema.carpeta.resolve()
    if objetivo.is_relative_to(biblioteca):
        partes = objetivo.relative_to(biblioteca).parts
        paquete = biblioteca / partes[0] if len(partes) > 1 else None
    elif objetivo.is_relative_to(roms):
        paquete = objetivo
        if objetivo.is_file():
            nombre = clave_titulo(ruta.stem)
            for carpeta in objetivo.parents:
                if carpeta == roms:
                    break
                if carpeta.suffix.lower() in {".pc", ".win", ".windows"} or clave_titulo(carpeta.name) == nombre:
                    paquete = carpeta
                    break
        if any(parte.casefold() in CARPETAS_MULTIMEDIA
               for parte in paquete.relative_to(roms).parts):
            return [ruta]
    else:
        # Se puede retirar el acceso sin alterar una instalación externa.
        return [ruta]

    if paquete is None:
        return [ruta]
    if any(otro != ruta and (otro.is_relative_to(paquete) or
                             (destino is not None and destino.is_relative_to(paquete)))
           for otro, destino in accesos.items()):
        if es_acceso:
            return [ruta]
        raise ValueError("Otro acceso directo usa estos archivos. Retira primero el acceso compartido.")
    return [paquete] if ruta.is_relative_to(paquete) else [ruta, paquete]


def plan_eliminar(raiz, entrada):
    validar_entrada(raiz, entrada)
    ruta = entrada.ruta
    rutas = [ruta]
    if entrada.sistema.identificador == "windows" and (
            ruta.is_dir() or ruta.suffix.lower() in {".exe", ".lnk"}):
        rutas = archivos_windows(raiz, entrada)
    elif requiere_importacion_manual(ruta):
        raise ValueError("Este juego utiliza un formato con archivos asociados. Debe eliminarse manualmente.")
    elif entrada.sistema.es_mame and ruta.suffix.lower() in {".zip", ".7z"}:
        for otra in (ruta.with_suffix(".zip"), ruta.with_suffix(".7z")):
            if otra != ruta and otra.exists() and discos_mame(ruta):
                raise ValueError("Otra ROM usa la misma carpeta de discos. Revísala antes de eliminar el juego.")
        rutas.extend(discos_mame(ruta))
    return tuple((archivo, marca_archivo(archivo)) for archivo in rutas)


def eliminar_juego(raiz, entrada, plan):
    if plan_eliminar(raiz, entrada) != plan:
        raise ValueError("Los archivos cambiaron. Vuelve a revisar el juego.")
    archivo, original, lista, juegos = catalogo_juegos(entrada.sistema)
    rutas = [ruta for ruta, _ in plan]
    nodos = [nodo for ruta, entradas in juegos.items()
             if any(ruta.is_relative_to(retirada) for retirada in rutas) for nodo in entradas]
    respaldo = guardar_respaldo(raiz, rutas, mover=True, incluir_windows=True)
    if nodos:
        try:
            for nodo in nodos:
                lista.remove(nodo)
            guardar_catalogo(archivo, original, lista)
        except (OSError, ValueError):
            restaurar_respaldo(raiz, respaldo)
            raise
    return respaldo


# ---------------------------------------------------------------------- juegos por estilo
def estilos_juegos(raiz, juegos, informar=None, previos=None, faltan=None):
    """Estilo de cada juego instalado: ruta → (nombre del arcade, explicación en español).

    `previos` reutiliza estilos ya calculados (para no repetir el trabajo tras retirar un juego).
    Puede descargar listas de estilos: se llama siempre en segundo plano. Falla con ValueError u
    OSError si RetroBat no tiene genres.xml.
    """
    previos = previos or {}
    estilos = {juego.ruta: previos[juego.ruta] for juego in juegos if juego.ruta in previos}
    pendientes = [juego for juego in juegos if juego.ruta not in estilos]
    if not pendientes:
        return estilos
    from gestor_categorias import lista_categorias
    from gestor_fichas import cargar_manuales, clave_juego
    clasificador = Clasificador(raiz)
    manuales = cargar_manuales(raiz)
    por_clave = {c.clave: c for c in lista_categorias(clasificador.generos)} if manuales else {}
    fichas = {}
    explicaciones = {}
    for indice, juego in enumerate(pendientes):
        elegidas = manuales.get(clave_juego(juego.clave, juego.sistema.carpeta, juego.ruta)) if manuales else None
        estilo = next((por_clave[c] for c in elegidas or () if c.startswith("g") and c in por_clave), None)
        if estilo is not None:  # categoría elegida a mano
            estilos[juego.ruta] = (estilo.nombre, estilo.ayuda if estilo.ayuda != estilo.nombre else "")
            continue
        if informar:
            informar(indice, len(pendientes), "Revisando el estilo de cada juego…")
        carpeta = str(juego.sistema.carpeta)
        if carpeta not in fichas:
            fichas[carpeta] = leer_fichas(juego.sistema.carpeta)
        try:
            resuelta = juego.ruta.resolve()
        except OSError:
            resuelta = juego.ruta
        genero = (fichas[carpeta].get(resuelta) or fichas[carpeta].get(juego.ruta) or ("", "", False))[1]
        nombre = clasificador.nombre(clasificador.estilo(juego.sistema, juego.ruta, genero))
        if nombre not in explicaciones:
            explicaciones[nombre] = "" if nombre in (SIN_ESTILO, NO_ES_JUEGO) else clasificador.nombre_es(nombre)
        estilos[juego.ruta] = (nombre, explicaciones[nombre])
    if faltan is not None:
        faltan.update(clasificador.faltan)
    return estilos


def agrupar_por_estilo(juegos, estilos):
    """[(nombre, explicación, juegos)] de más a menos juegos; «Sin estilo» y «No es un juego» al final."""
    grupos = defaultdict(list)
    explicaciones = {}
    for juego in juegos:
        nombre, explicacion = estilos.get(juego.ruta, (SIN_ESTILO, ""))
        grupos[nombre].append(juego)
        explicaciones.setdefault(nombre, explicacion)
    finales = (SIN_ESTILO, NO_ES_JUEGO)
    orden = sorted(grupos, key=lambda n: (finales.index(n) + 1 if n in finales else 0,
                                          -len(grupos[n]) if n not in finales else 0, n.casefold()))
    return [(nombre, explicaciones[nombre], grupos[nombre]) for nombre in orden]


def _dentro(ruta, conjunto):
    """True si la ruta o alguna de sus carpetas está en el conjunto (sin is_relative_to, que es lento)."""
    return ruta in conjunto or any(padre in conjunto for padre in ruta.parents)


def eliminar_juegos(raiz, entradas, informar=None, instalados=None):
    """Retira varios juegos a respaldos recuperables. Nunca borra nada de forma definitiva.

    Devuelve (eliminados, respaldos, errores). Se saltan, y se explican en `errores`:
    - los juegos que no se pueden retirar solos (formatos con archivos asociados, accesos compartidos…);
    - los que comparten carpeta con otro juego instalado que NO está en la selección (`instalados` es
      la lista de rutas de todos los juegos de la biblioteca), para no llevarse juegos que no se pidieron.
    Se hace un respaldo y una sola escritura de gamelist.xml por sistema; si mover el grupo falla
    (un archivo en uso), se reintenta juego por juego.
    """
    from gestor_categorias import retrobat_abierto
    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de retirar juegos: al salir podría volver a escribir sus listas.")
    seleccion = {entrada.ruta for entrada in entradas}
    otros = {Path(ruta) for ruta in (instalados or ())} - seleccion
    ocupadas = set(otros)
    for ruta in otros:
        ocupadas.update(ruta.parents)
    por_sistema = defaultdict(list)
    for entrada in entradas:
        por_sistema[entrada.sistema].append(entrada)
    total = len(entradas)
    hecho = 0
    eliminados = 0
    respaldos = []
    errores = []

    def explicar(entrada, error):
        errores.append(f"{entrada.sistema.nombre} · {entrada.ruta.name}: {error or type(error).__name__}")

    for sistema, grupo in por_sistema.items():
        validas, planes, rutas = [], {}, {}
        for entrada in grupo:
            if informar:
                informar(hecho, total, "Retirando los juegos…")
            hecho += 1
            try:
                plan = plan_eliminar(raiz, entrada)
            except (OSError, ValueError) as error:
                explicar(entrada, error)
                continue
            compartida = next((ruta for ruta, _ in plan if ruta != entrada.ruta and ruta in ocupadas), None)
            if compartida is not None:
                explicar(entrada, f"comparte la carpeta {compartida.name} con otro juego que no se eliminó. "
                                  "Retíralo uno por uno si quieres quitarlo.")
                continue
            validas.append(entrada)
            planes[entrada] = plan
            for ruta, _ in plan:
                rutas.setdefault(ruta, None)
        if not validas:
            continue
        # Si una ruta queda dentro de otra que también se retira, basta con mover la de fuera.
        fuera = set()
        for ruta in sorted(rutas, key=lambda r: len(r.parts)):
            if not any(padre in fuera for padre in ruta.parents):
                fuera.add(ruta)
        rutas = [ruta for ruta in rutas if ruta in fuera]
        try:
            archivo, original, lista, juegos = catalogo_juegos(sistema)
        except (OSError, ValueError, ET.ParseError) as error:
            for entrada in validas:
                explicar(entrada, f"no se pudo leer gamelist.xml ({error})")
            continue
        conjunto = set(rutas)
        nodos = [nodo for ruta, nodos_ruta in juegos.items() if _dentro(ruta, conjunto) for nodo in nodos_ruta]
        try:
            respaldo = guardar_respaldo(raiz, rutas, mover=True, incluir_windows=True)
        except (OSError, ValueError):
            # Un archivo en uso no debe frenar todo el sistema: se intenta juego por juego.
            for entrada in validas:
                try:
                    respaldos.append(eliminar_juego(raiz, entrada, planes[entrada]))
                    eliminados += 1
                except (OSError, ValueError, ET.ParseError) as error:
                    explicar(entrada, error)
            continue
        if nodos:
            try:
                for nodo in nodos:
                    lista.remove(nodo)
                guardar_catalogo(archivo, original, lista)
            except (OSError, ValueError) as error:
                try:
                    restaurar_respaldo(raiz, respaldo)
                except (OSError, ValueError) as fallo:
                    errores.append(f"{sistema.nombre}: no se pudieron devolver los archivos ({fallo}). "
                                   f"Están en el respaldo {respaldo}")
                for entrada in validas:
                    explicar(entrada, f"no se pudo actualizar gamelist.xml ({error})")
                continue
        eliminados += len(validas)
        respaldos.append(respaldo)
    if informar:
        informar(total, total, "Retirando los juegos…")
    return eliminados, respaldos, errores
