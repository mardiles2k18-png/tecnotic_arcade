"""Comparación e inventario de juegos, con respaldo para cambios de biblioteca."""

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import unicodedata
from uuid import uuid4

from gestor_core import (
    Sistema, copiar, copiar_juego_windows, destinos_accesos_windows, discos_mame, requiere_importacion_manual,
    tamanio_copia, ubicacion_juego_windows,
)

NOMBRE_RESPALDO = re.compile(r"([0-9]{8}-[0-9]{6})-[0-9a-f]{8}")


@dataclass(frozen=True)
class Entrada:
    sistema: Sistema
    ruta: Path
    archivo: Path | None
    marca: tuple
    bytes: int | None = None


@dataclass(frozen=True)
class Comparacion:
    estado: str
    evidencia: str
    origen: Path
    instalada: Entrada
    marca_origen: tuple
    marca_instalada: tuple | None
    unidades: str
    bytes_origen: int | None
    bytes_instalados: int | None


@dataclass(frozen=True)
class Grupo:
    nombre: str
    evidencia: str
    entradas: tuple[Entrada, ...]


@dataclass(frozen=True)
class Respaldo:
    carpeta: Path
    fecha: datetime
    rutas: tuple[str, ...]
    bytes: int | None
    marca: tuple[int, int, int]


def marca_archivo(ruta):
    info = ruta.stat()
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


def clave_titulo(nombre):
    texto = unicodedata.normalize("NFKD", nombre.casefold())
    return "".join(letra for letra in texto if letra.isalnum())


def sha256(ruta):
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").digest()


def mismo_archivo(primero, segundo):
    return (primero.is_file() and segundo.is_file()
            and primero.stat().st_size == segundo.stat().st_size and sha256(primero) == sha256(segundo))


def leer_entradas(sistema, accesos=None):
    if sistema.identificador == "windows":
        if accesos is None:
            accesos = destinos_accesos_windows(sistema.carpeta)
        archivos = accesos.items()
    else:
        archivos = ((ruta, ruta) for ruta in sistema.carpeta.rglob("*")
                    if ruta.suffix.lower() in sistema.extensiones and (ruta.is_file() or ruta.is_dir()))
    for ruta, archivo in archivos:
        try:
            tamano = archivo.stat().st_size if archivo and archivo.is_file() else None
            yield Entrada(sistema, ruta, archivo, marca_archivo(ruta), tamano)
        except OSError:
            continue


def candidato_windows(candidatos, instalada):
    if instalada.archivo:
        equivalentes = [ruta for ruta in candidatos if ruta.name.casefold() == instalada.archivo.name.casefold()]
        if len(equivalentes) == 1:
            return equivalentes[0]
    return candidatos[0] if len(candidatos) == 1 else None


def producto_windows(origen, destino):
    script = """
        [Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        $rutas = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
        $metadatos = foreach ($ruta in $rutas) {
            $f = (Get-Item -LiteralPath $ruta -ErrorAction Stop).VersionInfo
            [PSCustomObject]@{ Producto = $f.ProductName; Archivo = $f.OriginalFilename }
        }
        ConvertTo-Json -InputObject @($metadatos) -Compress
    """
    resultado = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        input=json.dumps([str(origen), str(destino)]), encoding="utf-8", capture_output=True,
        check=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    datos = json.loads(resultado.stdout)
    primero, segundo = (clave_titulo(x["Producto"] or "") for x in datos)
    genericos = {"unrealengine", "unity", "unityplayer", "launcher", "game", "windows", "renpy"}
    if primero and primero == segundo and primero not in genericos:
        return datos[0]["Producto"]
    return ""


def comparar_juego(candidato, instalada, origen, *, medir_paquetes=False):
    sistema = instalada.sistema
    es_windows = sistema.identificador == "windows"
    archivo = instalada.archivo
    marca = marca_archivo(candidato)
    unidad = "Ejecutables" if es_windows else "Archivos"
    tam_nuevo = marca[-1] if candidato.is_file() else None
    marca_instalada = marca_archivo(archivo) if archivo and archivo.is_file() else None
    tam_instalado = marca_instalada[-1] if marca_instalada else None
    if archivo is None:
        estado, razon = "Acceso directo roto", "No se encontró el destino del acceso directo instalado."
    elif candidato.resolve() == archivo.resolve():
        estado, razon = "Misma ruta", "RetroBat ya apunta al mismo archivo de origen."
    elif tam_nuevo is not None and tam_nuevo == tam_instalado and mismo_archivo(candidato, archivo):
        estado = "Ejecutable idéntico" if es_windows else "Archivo idéntico"
        razon = "Los SHA-256 coinciden. Esta huella corresponde al ejecutable." if es_windows else "Los SHA-256 del archivo coinciden."
    elif sistema.es_mame and candidato.stem.casefold() == instalada.ruta.stem.casefold():
        estado, razon = "Mismo set MAME · archivo distinto", "El identificador del set es el mismo. Su contenido o compresión difiere."
    else:
        producto = ""
        if es_windows and tam_instalado is not None:
            try:
                producto = producto_windows(candidato, archivo)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        if producto:
            estado, razon = "Probable mismo juego · distinto", f"Ambos ejecutables declaran el producto «{producto}»."
        else:
            estado, razon = "Nombre en uso · revisar", "El nombre coincide, pero los archivos difieren o no se pudo comprobar su identidad."

    if medir_paquetes and archivo is not None:
        if es_windows:
            partes = candidato.relative_to(origen).parts
            cola = partes[1:]
            if cola and tuple(p.casefold() for p in cola) == tuple(p.casefold() for p in archivo.parts[-len(cola):]):
                paquete = archivo.parents[len(cola) - 1]
                titulo = clave_titulo(partes[0])
                if titulo and (clave_titulo(paquete.name).startswith(titulo)
                               or clave_titulo(paquete.name) == clave_titulo(instalada.ruta.stem)):
                    unidad = "Carpetas del juego"
                    tam_nuevo = tamanio_copia(origen / partes[0])
                    tam_instalado = tamanio_copia(paquete)
                    razon += " Los tamaños de carpeta por sí solos no prueban que sus archivos sean iguales."
        elif sistema.es_mame:
            discos_nuevos = discos_mame(candidato)
            discos_instalados = discos_mame(archivo)
            if discos_nuevos or discos_instalados:
                unidad = "ROM y discos asociados"
                tam_nuevo = tamanio_copia(candidato) + sum(d.stat().st_size for d in discos_nuevos)
                tam_instalado = tamanio_copia(archivo) + sum(d.stat().st_size for d in discos_instalados)
    return Comparacion(estado, razon, candidato, instalada, marca, marca_instalada, unidad, tam_nuevo, tam_instalado)


def buscar_duplicados(sistemas, informar):
    por_titulo, por_tamano, por_archivo = {}, {}, {}
    for indice, sistema in enumerate(sistemas.values()):
        informar(indice, len(sistemas), "Inventariando títulos de RetroBat…")
        for entrada in leer_entradas(sistema):
            if entrada.ruta in por_archivo:
                continue
            if entrada.ruta.name.startswith("._") and entrada.ruta.is_file():
                try:
                    with entrada.ruta.open("rb") as auxiliar:
                        if auxiliar.read(4) == b"\x00\x05\x16\x07":
                            continue
                except OSError:
                    pass
            por_archivo[entrada.ruta] = entrada
            titulo = clave_titulo(entrada.ruta.stem)
            if titulo:
                por_titulo.setdefault(titulo, []).append(entrada)
            if entrada.bytes and entrada.archivo:
                por_tamano.setdefault(entrada.bytes, []).append(entrada)

    candidatos = [entrada for entradas in por_tamano.values() if len(entradas) > 1 for entrada in entradas]
    huellas, por_huella = {}, {}
    for indice, entrada in enumerate(candidatos):
        informar(indice, len(candidatos), "Verificando huellas SHA-256 de los archivos…")
        try:
            if entrada.archivo not in huellas:
                huellas[entrada.archivo] = sha256(entrada.archivo)
            por_huella.setdefault(huellas[entrada.archivo], []).append(entrada)
        except OSError:
            continue

    grupos = []
    conjuntos = set()
    for entradas in por_huella.values():
        if len(entradas) > 1:
            conjuntos.add(frozenset(x.ruta for x in entradas))
            evidencia = ("Mismo ejecutable" if any(x.sistema.identificador == "windows" for x in entradas)
                         else "Archivos idénticos")
            grupos.append(Grupo(entradas[0].ruta.stem, evidencia, tuple(entradas)))
    for entradas in por_titulo.values():
        if len(entradas) > 1 and frozenset(x.ruta for x in entradas) not in conjuntos:
            grupos.append(Grupo(entradas[0].ruta.stem, "Nombre coincidente · verificar", tuple(entradas)))
    return unir_coincidencias(grupos)


def unir_coincidencias(grupos):
    """Deja cada ruta en un solo grupo aunque coincida por nombre y por huella."""
    por_ruta = {}
    for indice, grupo in enumerate(grupos):
        for entrada in grupo.entradas:
            por_ruta.setdefault(entrada.ruta, []).append(indice)

    pendientes = set(range(len(grupos)))
    resultado = []
    for inicio, grupo in enumerate(grupos):
        if inicio not in pendientes:
            continue
        pendientes.remove(inicio)
        relacionados = [inicio]
        entradas = {}
        cantidad = 0
        while relacionados:
            actual = grupos[relacionados.pop()]
            cantidad += 1
            for entrada in actual.entradas:
                if entrada.ruta in entradas:
                    continue
                entradas[entrada.ruta] = entrada
                for vecino in por_ruta[entrada.ruta]:
                    if vecino in pendientes:
                        pendientes.remove(vecino)
                        relacionados.append(vecino)
        if cantidad == 1:
            resultado.append(grupo)
        else:
            copias = tuple(sorted(entradas.values(), key=lambda e: (e.sistema.nombre.casefold(), str(e.ruta).casefold())))
            resultado.append(Grupo(grupo.nombre, "Coincidencias relacionadas · verificar", copias))
    return sorted(resultado, key=lambda g: (g.nombre.casefold(), g.evidencia))


def registrar_diagnostico(cache, rom, marca_previa, resultado, *, solo_archivos=False):
    """Solo asocia la prueba a la copia exacta que se abrió."""
    ruta = Path(rom)
    if not resultado.get("ruta") or Path(resultado["ruta"]) != ruta:
        return False
    try:
        vigente = marca_archivo(ruta) == marca_previa
    except OSError:
        vigente = False
    if not vigente:
        cache.pop(ruta, None)
        return False
    anterior = cache.get(ruta)
    if (solo_archivos and resultado["estado"] in {"sin_probar", "verificado"}
            and anterior and anterior[0] == marca_previa
            and anterior[1]["estado"] in {"arranca", "falla"}
            and anterior[1].get("motor") == resultado.get("motor")):
        return True
    cache[ruta] = (marca_previa, resultado)
    return True


def diagnostico_entrada(cache, entrada):
    registro = cache.get(entrada.ruta)
    if registro and registro[0] == entrada.marca:
        return registro[1]
    return None


def plan_duplicados(grupos, marcadas):
    """En MAME las coincidencias pueden ser BIOS, conjuntos padre o discos compartidos."""
    conservar, retirar = [], []
    for grupo in grupos:
        # Para estos grupos se marca la copia que arrancó en la lista. Una coincidencia
        # de nombre o de hash no demuestra que un tercero pueda prescindir de esa ruta.
        if any(entrada.sistema.es_mame for entrada in grupo.entradas):
            continue
        protegidas = [entrada for entrada in grupo.entradas if entrada.ruta in marcadas]
        if (protegidas and len(protegidas) < len(grupo.entradas)
                and not motivo_retiro_duplicados(grupo.entradas)):
            conservar.extend(protegidas)
            retirar.extend(entrada for entrada in grupo.entradas if entrada.ruta not in marcadas)
    return conservar, retirar


def motivo_retiro_duplicados(entradas):
    """Protege el juego completo cuando una fila representa una pieza o una carpeta."""
    for entrada in entradas:
        ruta = entrada.ruta
        try:
            if ruta.is_dir():
                return f"{ruta.name} es una carpeta de juego. Revísala como un conjunto."
            if entrada.sistema.identificador != "windows" and requiere_importacion_manual(ruta):
                return f"{ruta.name} tiene archivos asociados. Revisa el juego completo."
            if ruta.suffix.casefold() in {".iso", ".chd"} and any(
                    otra.suffix.casefold() in {".cue", ".gdi", ".ccd", ".toc", ".mds", ".m3u", ".m3u8"}
                    for otra in ruta.parent.iterdir()):
                return f"{ruta.name} puede ser parte de un disco o una lista con archivos asociados."
        except OSError:
            return f"No se pudieron verificar los archivos asociados a {ruta.name}."
    return None


def recomendar_duplicados_arcade(raiz, grupo, conservar, informar, *, diagnosticos):
    """Da recomendaciones de solo lectura, sin autorizar el movimiento de ROMs arcade."""
    from xml.etree.ElementTree import ParseError
    from gestor_piezas import SISTEMAS, catalogo_para

    catalogos = {}
    resultado = {}
    for entrada in grupo.entradas:
        ruta = entrada.ruta
        sistema = entrada.sistema.identificador
        if not entrada.sistema.es_mame and sistema not in SISTEMAS:
            resultado[ruta] = ("Revisar", "La otra copia pertenece a un sistema distinto.")
            continue
        tipo = SISTEMAS.get(sistema, ("mame", ""))[0]
        if tipo not in catalogos:
            try:
                catalogos[tipo] = catalogo_para(raiz, sistema, informar)
            except (OSError, ValueError, ParseError):
                catalogos[tipo] = {}
        catalogo = catalogos[tipo]
        nombre = ruta.stem.casefold()
        ficha = catalogo.get(nombre)
        try:
            validar_entrada(raiz, entrada)
            if ficha is None:
                resultado[ruta] = ("Revisar", "El catálogo disponible no identifica este archivo.")
                continue
            if ficha.get("b") or ficha.get("x"):
                resultado[ruta] = ("No retirar", "El catálogo identifica este archivo como BIOS o dispositivo compartido.")
                continue
            # Se comprueba la carpeta donde el emulador puede buscar el set padre.
            instalados = {archivo.stem.casefold() for archivo in ruta.parent.iterdir()
                          if archivo.suffix.casefold() in {".zip", ".7z"} or archivo.is_dir()}
            dependientes = sorted(juego for juego in instalados - {nombre}
                                  if nombre in dependencias_catalogo(catalogo, juego))
            if dependientes:
                detalle = ", ".join(dependientes[:4])
                if len(dependientes) > 4:
                    detalle += f" y {len(dependientes) - 4} más"
                resultado[ruta] = ("No retirar", f"Puede aportar archivos a {detalle}, en esta misma carpeta.")
            elif ruta in conservar:
                resultado[ruta] = ("Conservar", "Versión elegida.")
            elif discos_mame(ruta):
                resultado[ruta] = ("Revisar", "Hay imágenes de disco asociadas a esta copia.")
            else:
                elegidas = [otra for otra in grupo.entradas if otra.ruta in conservar
                            and otra.sistema == entrada.sistema and otra.ruta.name.casefold() == ruta.name.casefold()
                            and (diagnostico_entrada(diagnosticos, otra) or {}).get("estado") == "arranca"]
                for otra in elegidas:
                    validar_entrada(raiz, otra)
                if any(not discos_mame(otra.ruta) and mismo_archivo(ruta, otra.ruta) for otra in elegidas):
                    resultado[ruta] = ("Candidata a retirar", "Es idéntica a la elegida y no se hallaron dependencias en su carpeta.")
                else:
                    resultado[ruta] = ("Revisar", "Hace falta una copia idéntica del mismo sistema, elegida y con arranque comprobado.")
        except (OSError, ValueError):
            resultado[ruta] = ("Revisar", "La copia cambió o no se pudo verificar. Actualiza la búsqueda.")
    return resultado


def dependencias_catalogo(catalogo, juego):
    vistos = {juego}
    pendientes = [juego]
    while pendientes:
        ficha = catalogo.get(pendientes.pop(), {})
        for nombre in (ficha.get("p"), ficha.get("c"), *ficha.get("v", ())):
            if nombre and nombre not in vistos:
                vistos.add(nombre)
                pendientes.append(nombre)
    return vistos - {juego}


def carpeta_respaldos(raiz):
    return raiz / "user" / "tecnotics-gestor" / "respaldos"


def es_enlace_respaldo(info):
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def zona_respaldos(raiz):
    raiz = raiz.resolve(strict=True)
    zona = carpeta_respaldos(raiz)
    for carpeta in (zona.parent.parent, zona.parent, zona):
        try:
            info = carpeta.lstat()
        except FileNotFoundError:
            break
        if es_enlace_respaldo(info) or not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"La ruta de respaldos no es una carpeta local: {carpeta}")
    return zona


def rutas_respaldo(carpeta):
    manifiesto = carpeta / "originales.json"
    try:
        info = manifiesto.lstat()
        if es_enlace_respaldo(info) or not stat.S_ISREG(info.st_mode):
            return ()
        registros = json.loads(manifiesto.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    if not isinstance(registros, list):
        return ()
    return tuple(
        f"{'library/windows' if registro.get('zona') == 'windows' else 'roms'}/{registro['ruta']}"
        for registro in registros if isinstance(registro, dict) and isinstance(registro.get("ruta"), str)
    )


def tamano_respaldo(carpeta):
    pendientes = [carpeta]
    total = 0
    try:
        while pendientes:
            with os.scandir(pendientes.pop()) as entradas:
                for entrada in entradas:
                    info = entrada.stat(follow_symlinks=False)
                    if es_enlace_respaldo(info):
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        pendientes.append(entrada.path)
                    elif stat.S_ISREG(info.st_mode):
                        total += info.st_size
    except OSError:
        return None
    return total


def listar_respaldos(raiz):
    zona = zona_respaldos(raiz)
    try:
        carpetas = sorted(zona.iterdir(), reverse=True)
    except FileNotFoundError:
        return []
    respaldos = []
    for carpeta in carpetas:
        nombre = NOMBRE_RESPALDO.fullmatch(carpeta.name)
        if not nombre:
            continue
        try:
            fecha = datetime.strptime(nombre[1], "%Y%m%d-%H%M%S")
            info = carpeta.lstat()
        except (FileNotFoundError, ValueError):
            continue
        if stat.S_ISDIR(info.st_mode) and not es_enlace_respaldo(info):
            marca = (info.st_dev, info.st_ino, info.st_mtime_ns)
            respaldos.append(Respaldo(carpeta, fecha, rutas_respaldo(carpeta), tamano_respaldo(carpeta), marca))
    return respaldos


def quitar_solo_lectura(funcion, ruta, exc_info):
    error = exc_info[1]
    if os.name == "nt" and isinstance(error, PermissionError) and funcion is os.unlink:
        info = Path(ruta).lstat()
        if stat.S_ISREG(info.st_mode) and not es_enlace_respaldo(info) and info.st_nlink == 1:
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY:
                os.chmod(ruta, info.st_mode | stat.S_IWRITE)
                funcion(ruta)
                return
    raise error


def eliminar_respaldos(raiz, respaldos):
    eliminados = 0
    errores = []
    for respaldo in respaldos:
        carpeta = respaldo.carpeta
        try:
            if carpeta.parent != zona_respaldos(raiz) or not NOMBRE_RESPALDO.fullmatch(carpeta.name):
                raise ValueError("La carpeta está fuera de la zona de respaldos del gestor.")
            info = carpeta.lstat()
            if (not stat.S_ISDIR(info.st_mode) or es_enlace_respaldo(info)
                    or (info.st_dev, info.st_ino, info.st_mtime_ns) != respaldo.marca):
                raise ValueError("La carpeta cambió desde la última consulta.")
            # onerror mantiene la compatibilidad con Python 3.11 al ejecutar desde el código fuente.
            shutil.rmtree(carpeta, onerror=quitar_solo_lectura)
        except (OSError, ValueError) as error:
            errores.append(f"{carpeta.name}: {error}")
        else:
            eliminados += 1
    return eliminados, errores


def validar_entrada(raiz, entrada):
    ruta = entrada.ruta
    base = (raiz / "roms").resolve()
    resuelta = ruta.resolve()
    if (resuelta == base or not resuelta.is_relative_to(base)
            or not resuelta.is_relative_to(entrada.sistema.carpeta.resolve()) or resuelta != ruta.absolute()):
        raise ValueError(f"Ruta de biblioteca no válida: {ruta}")
    if marca_archivo(ruta) != entrada.marca:
        raise ValueError(f"El archivo cambió desde la verificación: {ruta}")


def guardar_respaldo(raiz, rutas, *, mover, incluir_windows=False):
    base = (raiz / "roms").resolve()
    ruta_respaldo = carpeta_respaldos(raiz) / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    biblioteca = raiz.resolve() / "library" / "windows"
    pares = []
    manifiesto = []
    for ruta in rutas:
        if ruta.resolve() != ruta:
            raise ValueError(f"No se puede respaldar una ruta enlazada: {ruta}")
        if ruta != base and ruta.is_relative_to(base):
            relativo = ruta.relative_to(base).as_posix()
            manifiesto.append({"ruta": relativo})
            copia = ruta_respaldo / "archivos" / relativo
        elif incluir_windows and ruta.parent == biblioteca:
            manifiesto.append({"ruta": ruta.name, "zona": "windows"})
            copia = ruta_respaldo / "windows" / ruta.name
        else:
            raise ValueError(f"No se puede respaldar una ruta fuera de la biblioteca: {ruta}")
        pares.append((ruta, copia))
    ruta_respaldo.mkdir(parents=True)
    (ruta_respaldo / "originales.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
    completados = []
    try:
        for ruta, copia in pares:
            copia.parent.mkdir(parents=True, exist_ok=True)
            if mover:
                ruta.rename(copia)
                completados.append((ruta, copia))
            else:
                copiar(ruta, copia)
    except OSError:
        for ruta, copia in reversed(completados):
            copia.rename(ruta)
        raise
    return ruta_respaldo


def retirar_entradas(raiz, conservar, retirar):
    if not conservar or not retirar:
        raise ValueError("Debe quedar al menos una copia en la biblioteca.")
    if any(entrada.sistema.es_mame for entrada in (*conservar, *retirar)):
        raise ValueError("Un grupo de MAME puede incluir archivos que necesita otro juego. Se conservan sus copias.")
    protegidas = {entrada.ruta for entrada in conservar}
    elegidas = {entrada.ruta for entrada in retirar}
    if protegidas & elegidas:
        raise ValueError("Una misma copia figura como conservada y retirada.")
    for entrada in (*conservar, *retirar):
        validar_entrada(raiz, entrada)
    motivo = motivo_retiro_duplicados((*conservar, *retirar))
    if motivo:
        raise ValueError(motivo)
    return guardar_respaldo(raiz, sorted(elegidas), mover=True)


def se_puede_reemplazar(comparacion):
    entrada, candidato = comparacion.instalada, comparacion.origen
    if not candidato.is_file() or candidato.resolve() == (entrada.archivo or entrada.ruta).resolve():
        return False
    if entrada.sistema.identificador == "windows":
        return entrada.ruta.suffix.lower() == ".lnk" and candidato.suffix.lower() == ".exe"
    return (entrada.ruta.is_file() and entrada.ruta.suffix.casefold() == candidato.suffix.casefold()
            and not requiere_importacion_manual(entrada.ruta) and not requiere_importacion_manual(candidato)
            and not (entrada.sistema.es_mame and (discos_mame(candidato) or discos_mame(entrada.ruta))))


def reemplazar_entrada(raiz, origen, comparacion, informar):
    entrada, candidato = comparacion.instalada, comparacion.origen

    def validar_comparacion():
        validar_entrada(raiz, entrada)
        if marca_archivo(candidato) != comparacion.marca_origen:
            raise ValueError("El juego de origen cambió desde la comparación.")
        if comparacion.marca_instalada and marca_archivo(entrada.archivo) != comparacion.marca_instalada:
            raise ValueError("El archivo instalado cambió desde la comparación.")

    validar_comparacion()
    if not se_puede_reemplazar(comparacion):
        raise ValueError("Este formato o paquete requiere un reemplazo manual.")
    es_windows = entrada.sistema.identificador == "windows"
    biblioteca = (raiz / "library" / "windows").resolve()
    sufijo = uuid4().hex[:8]
    nombre = f"{entrada.ruta.stem[:72]}-{sufijo}"
    fuente = ubicacion_juego_windows(origen, candidato, biblioteca, nombre)[0] if es_windows else candidato
    total = tamanio_copia(fuente) + 1
    copiado = 0

    def avanzar(cantidad):
        nonlocal copiado
        copiado += cantidad
        informar(min(copiado, total - 1), total, "Preparando el reemplazo…")

    informar(0, total, "Preparando el reemplazo…")
    con_copia = False
    with tempfile.TemporaryDirectory(dir=entrada.ruta.parent) as temporal:
        preparado = Path(temporal) / (nombre + entrada.ruta.suffix)
        if es_windows:
            copiar_juego_windows(origen, candidato, biblioteca, preparado, avanzar)
            con_copia = True
        else:
            copiar(candidato, preparado, avanzar)
        try:
            validar_comparacion()
            respaldo = guardar_respaldo(raiz, [entrada.ruta], mover=False)
            validar_comparacion()
            preparado.replace(entrada.ruta)
        except (OSError, ValueError):
            if con_copia:
                nueva = biblioteca / nombre
                if nueva.resolve().parent == biblioteca and nueva.resolve() == nueva:
                    with tempfile.TemporaryDirectory(dir=biblioteca) as deshacer:
                        nueva.rename(Path(deshacer) / nombre)
            raise
    return respaldo


def restaurar_respaldo(raiz, respaldo):
    base = (raiz / "roms").resolve()
    zona = carpeta_respaldos(raiz).resolve()
    respaldo = respaldo.resolve()
    if respaldo.parent != zona:
        raise ValueError("Selecciona una carpeta de respaldo creada por el gestor.")
    registros = json.loads((respaldo / "originales.json").read_text(encoding="utf-8"))
    pares = []
    for registro in registros:
        if registro.get("zona") == "windows":
            destino_base = raiz.resolve() / "library" / "windows"
            origen_base = respaldo / "windows"
            if Path(registro["ruta"]).name != registro["ruta"]:
                raise ValueError("Ruta inválida en el respaldo de Windows.")
        else:
            destino_base, origen_base = base, respaldo / "archivos"
        destino = (destino_base / registro["ruta"]).resolve()
        copia = (origen_base / registro["ruta"]).resolve()
        if destino == destino_base or not destino.is_relative_to(destino_base) or not copia.is_relative_to(origen_base):
            raise ValueError("El respaldo tiene una ruta que sale de la biblioteca.")
        if not copia.exists():
            raise FileNotFoundError(f"No queda una copia para restaurar: {copia}")
        vacia = False
        if destino.exists():
            # RetroBat puede volver a crear vacía la carpeta de un sistema retirado.
            vacia = copia.is_dir() and destino.is_dir() and not destino.is_symlink() and not any(destino.iterdir())
            if not vacia:
                raise FileExistsError(f"Hay una copia en {destino}. Se conserva el respaldo.")
        pares.append((copia, destino, vacia))
    restaurados = []
    try:
        for copia, destino, vacia in pares:
            destino.parent.mkdir(parents=True, exist_ok=True)
            if vacia:
                destino.rmdir()
            try:
                copia.rename(destino)
            except OSError:
                if vacia:
                    destino.mkdir(exist_ok=True)
                raise
            restaurados.append((copia, destino, vacia))
    except OSError:
        for copia, destino, vacia in reversed(restaurados):
            destino.rename(copia)
            if vacia:
                destino.mkdir()
        raise
    limpiar_respaldo_restaurado(respaldo)
    return len(pares)


def limpiar_respaldo_restaurado(respaldo):
    """Quita la carpeta del respaldo si ya no le queda ningún archivo."""
    for _, _, archivos in os.walk(respaldo):
        if any(nombre != "originales.json" for nombre in archivos):
            return
    for actual, carpetas, archivos in os.walk(respaldo, topdown=False):
        for nombre in archivos:
            os.unlink(os.path.join(actual, nombre))
        os.rmdir(actual)


def restaurar_respaldos(raiz, respaldos):
    """Devuelve a la biblioteca los respaldos elegidos en la ventana. Sigue con los demás si uno falla."""
    restaurados = 0
    errores = []
    for respaldo in respaldos:
        carpeta = respaldo.carpeta
        try:
            if carpeta.parent != zona_respaldos(raiz) or not NOMBRE_RESPALDO.fullmatch(carpeta.name):
                raise ValueError("La carpeta está fuera de la zona de respaldos del gestor.")
            info = carpeta.lstat()
            if (not stat.S_ISDIR(info.st_mode) or es_enlace_respaldo(info)
                    or (info.st_dev, info.st_ino, info.st_mtime_ns) != respaldo.marca):
                raise ValueError("La carpeta cambió desde la última consulta.")
            restaurar_respaldo(raiz, carpeta)
        except (OSError, ValueError, KeyError) as error:
            errores.append(f"{', '.join(respaldo.rutas) or carpeta.name}: {error}")
        else:
            restaurados += 1
    return restaurados, errores
