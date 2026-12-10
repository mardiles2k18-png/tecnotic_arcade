"""Juegos de TeknoParrot instalados en RetroBat: perfil, ejecutable, ajustes y prueba de arranque.

El perfil y el ejecutable se buscan con las mismas reglas que usa RetroBat al lanzar un juego
(emulatorLauncher/Generators/TeknoParrot.generator.cs: FindGameProfile, FindExecutable, FindBestExecutable),
para mostrar lo que de verdad se va a abrir.
"""
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
import xml.etree.ElementTree as ET

import gestor_teknoparrot as tp
import gestor_teknoparrot_controles as tc
from gestor_teknoparrot_pantalla import leer_ajustes

LIMITE_PRUEBA = 75          # segundos máximos esperando la ventana del juego
VENTANA_ESTABLE = 8         # segundos que la ventana debe seguir abierta para darlo por jugable
TAMANO_MINIMO = (300, 200)  # descarta avisos y ventanas auxiliares pequeñas
AUXILIARES = {"emulatorlauncher.exe", "teknoparrotui.exe", "conhost.exe", "cmd.exe", "openparrotloader.exe",
              "openparrotloader64.exe", "openparrotkonamiloader.exe", "budgieloader.exe", "emulationstation.exe",
              "retrobat.exe", "werfault.exe"}
CAMPO_PANTALLA = "Windowed"
CAMPO_MODO = "DisplayMode"
CAMPO_ENTRADA = "Input API"


@dataclass
class Campo:
    categoria: str
    nombre: str
    valor: str
    tipo: str
    opciones: tuple = ()


@dataclass
class JuegoTP:
    entrada: Path                 # carpeta o archivo en roms/teknoparrot
    nombre: str                   # nombre que muestra RetroBat
    perfil: str = ""              # id del GameProfile (RaidenIII)
    titulo: str = ""
    seguro: bool = True           # False si el perfil se dedujo por parecido
    perfil_usuario: Path | None = None
    guardado: str = ""            # GamePath escrito en el perfil del usuario
    ejecutable: Path | None = None  # el que RetroBat va a abrir
    como: str = ""                # de dónde sale el ejecutable
    esperados: frozenset = frozenset()
    campos: list = field(default_factory=list)
    error: str = ""
    ruta_rota: bool = False       # el GamePath guardado no existe (copiado de otro disco o PC)

    @property
    def clave(self):
        return self.entrada.name


def _texto_xml(ruta):
    return ET.parse(ruta).getroot()


def preparar_eliminacion(raiz, entrada):
    sistema = tp.sistema_teknoparrot(raiz)
    carpeta = sistema.carpeta
    biblioteca = raiz.resolve() / "roms"
    if (not carpeta.is_relative_to(biblioteca) or carpeta == biblioteca
            or not entrada.is_relative_to(carpeta) or entrada.resolve(strict=True) != entrada
            or entrada not in tp.entradas_instaladas(sistema)):
        raise ValueError(f"La ruta no corresponde a un juego instalado de TeknoParrot: {entrada}")

    pendientes = [entrada]
    marca = []
    tamano = 0
    while pendientes:
        ruta = pendientes.pop()
        datos = ruta.lstat()
        if stat.S_ISLNK(datos.st_mode) or getattr(datos, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"La ruta contiene un enlace: {ruta}")
        marca.append((ruta, datos.st_dev, datos.st_ino, datos.st_mtime_ns, datos.st_size))
        if stat.S_ISDIR(datos.st_mode):
            pendientes.extend(sorted(ruta.iterdir(), reverse=True))
        elif stat.S_ISREG(datos.st_mode):
            tamano += datos.st_size
        else:
            raise ValueError(f"Tipo de archivo no admitido: {ruta}")
    return marca, tamano


def eliminar_instalado(raiz, entrada, marca):
    from gestor_biblioteca import catalogo_juegos, guardar_catalogo
    from gestor_categorias import retrobat_abierto

    if retrobat_abierto():
        raise ValueError("Cierra RetroBat antes de eliminar el juego.")
    archivo, original, lista, juegos = catalogo_juegos(tp.sistema_teknoparrot(raiz))
    nodos = [nodo for ruta, coincidencias in juegos.items()
             if ruta.is_relative_to(entrada) for nodo in coincidencias]
    if preparar_eliminacion(raiz, entrada)[0] != marca:
        raise ValueError("Los archivos cambiaron. Vuelve a seleccionar el juego.")
    try:
        if entrada.is_dir():
            shutil.rmtree(entrada)
        else:
            entrada.unlink()
    except OSError as error:
        raise ValueError(f"El borrado puede haber quedado incompleto. La entrada del menú sigue disponible.\n"
                         f"{entrada}\n{error}") from error
    if nodos:
        try:
            for nodo in nodos:
                lista.remove(nodo)
            guardar_catalogo(archivo, original, lista)
        except (OSError, ValueError) as error:
            raise ValueError(f"Se borraron los archivos, pero no se pudo actualizar el menú.\n{error}") from error


def nombres_gamelist(carpeta):
    nombres = {}
    archivo = carpeta / "gamelist.xml"
    try:
        lista = _texto_xml(archivo)
    except (OSError, ET.ParseError):
        return nombres
    for juego in lista.iter("game"):
        ruta = (juego.findtext("path") or "").strip().replace("\\", "/")
        if ruta.startswith("./"):
            ruta = ruta[2:]
        if ruta and juego.findtext("name"):
            nombres[ruta.rstrip("/").casefold()] = juego.findtext("name").strip()
    return nombres


def info_yml(raiz):
    """teknoparrotInfo.yml de RetroBat: {juego o perfil: {'profile': .., 'executable': ..}}."""
    datos, actual = {}, None
    try:
        texto = (raiz / "system" / "tools" / "teknoparrotInfo.yml").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return datos
    for linea in texto.splitlines():
        if cabecera := re.fullmatch(r"([^\s#].*?):\s*(?:#.*)?", linea):
            actual = datos.setdefault(cabecera[1].strip("\"'"), {})
        elif actual is not None and (campo := re.fullmatch(r"\s+(\w+):\s*(.*?)\s*(?:\s+#.*)?", linea)):
            actual[campo[1]] = campo[2].strip("\"'")
    return datos


def limpiar_nombre(nombre):
    # CleanupGameName de RetroBat.
    return re.sub(r"\s+", " ", (nombre or "").replace(":", "").replace("-", "").replace(".", "")
                  .replace("'", "")).strip().casefold()


def _perfil_por_ruta_guardada(emulador, entrada):
    """Perfil del usuario cuyo GamePath apunta dentro de esta carpeta (aunque sea de otra letra de disco)."""
    fin = entrada.name.casefold()
    for archivo in sorted((emulador / "UserProfiles").glob("*.xml")):
        try:
            ruta = _texto_xml(archivo).findtext("GamePath", "").strip()
        except (OSError, ET.ParseError):
            continue
        partes = [p.casefold() for p in re.split(r"[\\/]+", ruta)]
        if fin in partes[:-1]:
            return archivo.stem
    return ""


def encontrar_perfil(emulador, entrada, perfiles, yml):
    """Devuelve (id de perfil, seguro)."""
    nombre = entrada.stem
    existentes = {p.id.casefold(): p for p in perfiles}
    if (dato := yml.get(nombre)) and dato.get("profile", "").casefold() in existentes:
        return existentes[dato["profile"].casefold()].id, True
    if nombre.casefold() in existentes:
        return existentes[nombre.casefold()].id, True
    if guardado := _perfil_por_ruta_guardada(emulador, entrada):
        if guardado.casefold() in existentes:
            return existentes[guardado.casefold()].id, True
    for perfil in perfiles:
        if perfil.titulo and (nombre.casefold() == perfil.titulo.casefold()
                              or limpiar_nombre(nombre) == limpiar_nombre(perfil.titulo)):
            return perfil.id, True
    if entrada.is_dir():
        for id_, dato in yml.items():
            exe = dato.get("executable", "")
            if id_.casefold() in existentes and exe and "/" in exe.replace("\\", "/") \
                    and (entrada / exe).is_file() and not (entrada / Path(exe).name).is_file():
                return existentes[id_.casefold()].id, True
    elegido = tp.reconocer_perfil(re.sub(r"[\[(].*?[\])]", " ", nombre), perfiles)
    if elegido:
        return elegido.id, False
    return "", False


def _buscar(carpeta, nombre):
    try:
        for actual, _, archivos in os.walk(carpeta):
            for archivo in archivos:
                if archivo.casefold() == nombre.casefold():
                    return Path(actual) / archivo
    except OSError:
        pass
    return None


def ejecutable_efectivo(juego, perfil_xml, yml, emulador):
    """Replica el orden de RetroBat: GamePath guardado si existe; si no, base interna y búsqueda por nombre."""
    if juego.guardado:
        ruta = Path(juego.guardado)
        if not ruta.is_absolute():
            ruta = emulador / ruta
        if ruta.is_file():
            return ruta, "Guardado en el perfil del juego"
        juego.ruta_rota = True
    carpeta = juego.entrada
    if not carpeta.is_dir():
        return None, "RetroBat lo descomprime al iniciar"
    if juego.guardado:
        # Ruta copiada de otra letra de disco o PC: el mismo archivo dentro de esta carpeta.
        partes = [p for p in re.split(r"[\\/]+", juego.guardado) if p]
        nombres = [p.casefold() for p in partes]
        if carpeta.name.casefold() in nombres[:-1]:
            ruta = carpeta.joinpath(*partes[nombres.index(carpeta.name.casefold()) + 1:])
            if ruta.is_file():
                return ruta, "La ruta guardada es de otra letra de disco: usa «Corregir rutas»"
    exe = (yml.get(juego.perfil) or {}).get("executable", "")
    if exe:
        for nombre in exe.split(";"):
            if (carpeta / nombre.strip()).is_file():
                return carpeta / nombre.strip(), "RetroBat lo busca al iniciar (lista de RetroBat)"
    for nombre in (perfil_xml.findtext("ExecutableName", "") if perfil_xml is not None else "").split(";"):
        if nombre.strip() and (ruta := _buscar(carpeta, Path(nombre.strip()).name)):
            return ruta, "RetroBat lo busca al iniciar (nombre del perfil)"
    for nombre in exe.split(";"):
        if nombre.strip() and (ruta := _buscar(carpeta, Path(nombre.strip()).name)):
            return ruta, "RetroBat lo busca al iniciar"
    return None, "No se encontró el ejecutable"


def leer_campos(xml):
    campos = []
    for info in xml.iter("FieldInformation"):
        opciones = tuple(o.text or "" for o in info.iter("string"))
        campos.append(Campo(info.findtext("CategoryName", "").strip(), info.findtext("FieldName", "").strip(),
                            (info.findtext("FieldValue") or "").strip(), info.findtext("FieldType", "").strip(),
                            opciones))
    return campos


def juegos_instalados(raiz):
    raiz = Path(raiz).resolve()
    emulador = tp.carpeta_emulador(raiz)
    sistema = tp.sistema_teknoparrot(raiz)
    perfiles = tp.perfiles_locales(emulador, raiz / "system" / "tools" / "teknoparrotInfo.yml")
    por_id = {p.id.casefold(): p for p in perfiles}
    yml = info_yml(raiz)
    yml_id = {k.casefold(): v for k, v in yml.items()}
    nombres = nombres_gamelist(sistema.carpeta)
    juegos = []
    for entrada in sorted(tp.entradas_instaladas(sistema), key=lambda r: r.name.casefold()):
        relativa = entrada.relative_to(sistema.carpeta).as_posix().casefold()
        juego = JuegoTP(entrada, nombres.get(relativa) or entrada.stem)
        try:
            juego.perfil, juego.seguro = encontrar_perfil(emulador, entrada, perfiles, yml)
            perfil = por_id.get(juego.perfil.casefold())
            if perfil is None:
                juego.error = "RetroBat no encuentra a qué juego de TeknoParrot corresponde esta carpeta."
                juegos.append(juego)
                continue
            juego.titulo, juego.esperados = perfil.titulo, perfil.esperado
            plantilla = _texto_xml(perfil.plantilla)
            usuario = emulador / "UserProfiles" / perfil.plantilla.name
            xml = plantilla
            if usuario.is_file():
                juego.perfil_usuario = usuario
                xml = _texto_xml(usuario)
                juego.guardado = xml.findtext("GamePath", "").strip()
            juego.campos = leer_campos(xml)
            juego.ejecutable, juego.como = ejecutable_efectivo(
                juego, plantilla, {juego.perfil: yml_id.get(juego.perfil.casefold(), {})}, emulador)
        except (OSError, ET.ParseError, ValueError) as error:
            juego.error = str(error)
        juegos.append(juego)
    return juegos


def campo(juego, nombre):
    return next((c for c in juego.campos if c.nombre.casefold() == nombre.casefold()), None)


def ajuste_pantalla(raiz):
    """Valor de teknoparrot.tp_fsmode y los de cada juego: (global, {nombre de entrada: valor})."""
    _, _, config = leer_ajustes(Path(raiz))
    general, por_juego = "", {}
    for nodo in config:
        nombre = nodo.get("name", "")
        if nombre.casefold() == "teknoparrot.tp_fsmode":
            general = nodo.get("value", "")
        elif (m := re.fullmatch(r'teknoparrot\["(.+)"\]\.tp_fsmode', nombre, re.I)):
            por_juego[m[1].casefold()] = nodo.get("value", "")
    return general, por_juego


def texto_pantalla(juego, general, por_juego):
    valor = por_juego.get(juego.entrada.name.replace("=", "").replace("#", "").casefold(), general)
    if valor in ("1", "2"):
        return "Pantalla completa (RetroBat)"
    if valor == "0":
        return "En ventana (RetroBat)"
    modo = campo(juego, CAMPO_MODO)
    if modo is not None:
        return "En ventana" if modo.valor == "Windowed" else "Pantalla completa"
    ventana = campo(juego, CAMPO_PANTALLA)
    if ventana is None:
        return "Lo decide el juego"
    return "En ventana" if ventana.valor in ("1", "true", "True") else "Pantalla completa"


# --- Cambios en el perfil del juego -------------------------------------------------------------

def _perfil_editable(raiz, juego):
    """XML del perfil del usuario; si no existe aún, parte de la plantilla como hace RetroBat."""
    emulador = tp.carpeta_emulador(Path(raiz).resolve())
    plantilla = emulador / "GameProfiles" / f"{juego.perfil}.xml"
    destino = emulador / "UserProfiles" / plantilla.name
    if not juego.perfil or not plantilla.is_file():
        raise ValueError("Este juego no tiene un perfil de TeknoParrot reconocido.")
    original = destino.read_bytes() if destino.is_file() else None
    xml = ET.fromstring(original) if original is not None else _texto_xml(plantilla)
    return destino, original, xml


def _guardar_perfil(raiz, destino, original, xml):
    for prefijo, uri in (("xsi", "http://www.w3.org/2001/XMLSchema-instance"),
                         ("xsd", "http://www.w3.org/2001/XMLSchema")):
        ET.register_namespace(prefijo, uri)
    datos = ET.tostring(xml, encoding="utf-8", xml_declaration=True)
    if datos == original:
        return None
    return tc.guardar_cambios(Path(raiz).resolve(), [tc.Cambio(destino, original, datos)], prefijo="teknoparrot-juego-")


def cambiar_campo(raiz, juego, nombre, valor):
    destino, original, xml = _perfil_editable(raiz, juego)
    for info in xml.iter("FieldInformation"):
        if info.findtext("FieldName", "").strip().casefold() == nombre.casefold():
            nodo = info.find("FieldValue")
            if nodo is None:
                nodo = ET.SubElement(info, "FieldValue")
            nodo.text = valor
            return _guardar_perfil(raiz, destino, original, xml)
    raise ValueError(f"Este juego no tiene el ajuste «{nombre}».")


def elegir_ejecutable(raiz, juego, ruta):
    ruta = Path(ruta).resolve()
    if not ruta.is_file():
        raise ValueError("El archivo elegido no existe.")
    if juego.entrada.is_dir() and not ruta.is_relative_to(juego.entrada.resolve()):
        raise ValueError("Elige un archivo que esté dentro de la carpeta del juego.")
    destino, original, xml = _perfil_editable(raiz, juego)
    nodo = xml.find("GamePath")
    if nodo is None:
        nodo = ET.SubElement(xml, "GamePath")
    nodo.text = str(ruta)
    return _guardar_perfil(raiz, destino, original, xml)


def corregir_ruta(raiz, juego):
    """Escribe en el perfil la ruta del ejecutable encontrado cuando la guardada no existe."""
    if not juego.ruta_rota or juego.ejecutable is None:
        return None
    return elegir_ejecutable(raiz, juego, juego.ejecutable)


def pantalla_juego(raiz, juego, completa):
    """Pantalla completa o ventana solo para este juego (opción de RetroBat por juego)."""
    archivo, original, config = leer_ajustes(Path(raiz).resolve())
    nombre = tc.prefijo_juego(juego.entrada) + "tp_fsmode"
    if not tc.actualizar_opcion(config, nombre, "1" if completa else "0"):
        return None
    datos = ET.tostring(config, encoding="utf-8", xml_declaration=True)
    return tc.guardar_cambios(Path(raiz).resolve(), [tc.Cambio(archivo, original, datos)], prefijo="teknoparrot-pantalla-")


# --- Prueba de arranque --------------------------------------------------------------------------

def _procesos():
    """{pid: (pid padre, nombre del exe)} con una instantánea de Windows."""
    import ctypes
    from ctypes import wintypes

    class ENTRADA(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    foto = k32.CreateToolhelp32Snapshot(2, 0)
    procesos = {}
    entrada = ENTRADA()
    entrada.dwSize = ctypes.sizeof(ENTRADA)
    try:
        ok = k32.Process32FirstW(foto, ctypes.byref(entrada))
        while ok:
            procesos[entrada.th32ProcessID] = (entrada.th32ParentProcessID, entrada.szExeFile.casefold())
            ok = k32.Process32NextW(foto, ctypes.byref(entrada))
    finally:
        k32.CloseHandle(foto)
    return procesos


def _ruta_proceso(pid):
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    manejador = k32.OpenProcess(0x1000, False, pid)
    if not manejador:
        return ""
    try:
        tamano = wintypes.DWORD(1024)
        texto = ctypes.create_unicode_buffer(1024)
        if k32.QueryFullProcessImageNameW(manejador, 0, texto, ctypes.byref(tamano)):
            return texto.value
    finally:
        k32.CloseHandle(manejador)
    return ""


def _ventanas():
    """[(pid, título, ancho, alto, clase)] de las ventanas visibles."""
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    ventanas = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visitar(hwnd, _):
        if u32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            rect = wintypes.RECT()
            u32.GetWindowRect(hwnd, ctypes.byref(rect))
            titulo = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, titulo, 256)
            clase = ctypes.create_unicode_buffer(128)
            u32.GetClassNameW(hwnd, clase, 128)
            ventanas.append((pid.value, titulo.value, rect.right - rect.left, rect.bottom - rect.top, clase.value))
        return True

    u32.EnumWindows(visitar, 0)
    return ventanas


def _familia(inicio, procesos, carpeta, conocidos):
    """Descendientes del lanzador y procesos cuyo ejecutable está dentro de la carpeta del juego."""
    # Un número de proceso puede reutilizarse: solo se sigue a los conocidos si su programa es el mismo.
    familia = {pid for pid, nombre in conocidos.items() if procesos.get(pid, (0, ""))[1] == nombre} | {inicio}
    cambio = True
    while cambio:
        cambio = False
        for pid, (padre, _) in procesos.items():
            if pid not in familia and padre in familia:
                familia.add(pid)
                cambio = True
    if carpeta:
        for pid, (_, nombre) in procesos.items():
            if pid not in familia and nombre.endswith(".exe") and nombre not in AUXILIARES:
                ruta = _ruta_proceso(pid)
                if ruta and Path(ruta).resolve().is_relative_to(carpeta):
                    familia.add(pid)
    return {pid for pid in familia if pid in procesos}


def _terminar(pids):
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _avisos_registro(registro, desde):
    """Errores que emulatorLauncher escribió durante la prueba."""
    try:
        with registro.open("rb") as flujo:
            flujo.seek(desde if registro.stat().st_size >= desde else 0)
            texto = flujo.read(512 * 1024).decode("utf-8", errors="replace")
    except OSError:
        return []
    lineas = []
    for linea in texto.splitlines():
        if "[ERROR]" in linea or "[Running] WARNING" in linea:
            lineas.append(re.sub(r"^\S+ \S+ \[\w+\]\s+", "", linea).strip())
    return lineas[-4:]


TRADUCCIONES = (
    (r"unable to find game executable", "RetroBat no encontró el ejecutable del juego. Usa «Corregir rutas» o "
                                        "«Cambiar ejecutable…»."),
    (r"unable to find game ?profile", "RetroBat no sabe a qué juego de TeknoParrot corresponde la carpeta."),
    (r"rpcs3 is not installed|ps3 firmware", "Falta el RPCS3 de TeknoParrot o el firmware PS3UPDAT.PUP en bios."),
)


def interpretar(eventos):
    """Convierte lo observado en un resultado. eventos: dict con claves de la prueba (sin Windows, para pruebas)."""
    if eventos.get("estable"):
        ventana = eventos["estable"]
        return dict(estado="arranca", motivo=f"El juego abrió su ventana ({ventana[2]}×{ventana[3]}) y siguió "
                    f"abierto {VENTANA_ESTABLE} s.", evidencia=f"{ventana[1] or ventana[4]} · {ventana[5]}")
    avisos = [t for t in eventos.get("avisos", []) if t]
    registro = eventos.get("registro", [])
    texto = " · ".join(dict.fromkeys(avisos + registro))[:400]
    for patron, motivo in TRADUCCIONES:
        if re.search(patron, " ".join(registro), re.I):
            return dict(estado="falla", motivo=motivo, evidencia=texto)
    if re.search(r"unsupported crc|crc", texto, re.I):
        return dict(estado="falla", motivo="TeknoParrot no admite esta copia del juego (CRC no compatible).",
                    evidencia=texto)
    if eventos.get("ventana_breve"):
        # El juego llegó a abrir: puede cerrarse por la prueba misma (pantalla completa exclusiva, foco).
        return dict(estado="sin_probar", motivo="Abrió su ventana y se cerró enseguida: pruébalo desde el menú "
                    "de RetroBat para confirmarlo.", evidencia=texto)
    if eventos.get("juego_sin_ventana"):
        return dict(estado="falla", motivo="El juego quedó abierto sin mostrar ninguna ventana.", evidencia=texto)
    if eventos.get("termino"):
        return dict(estado="falla", motivo="TeknoParrot se cerró sin abrir el juego.", evidencia=texto)
    return dict(estado="falla", motivo="El juego no mostró su ventana en el tiempo de la prueba.", evidencia=texto)


def probar(raiz, juego, cancelar=lambda: False, limite=LIMITE_PRUEBA):
    """Abre el juego igual que el menú de RetroBat, espera su ventana y lo cierra. Devuelve un resultado."""
    if os.name != "nt":
        raise OSError("La prueba de juegos funciona en Windows.")
    from gestor_firmware import abrir_emulador

    raiz = Path(raiz).resolve()
    lanzador = raiz / "emulationstation" / "emulatorLauncher.exe"
    if not lanzador.is_file():
        raise ValueError("No se encontró emulatorLauncher.exe de RetroBat.")
    carpeta = juego.entrada.resolve() if juego.entrada.is_dir() else None
    registro = lanzador.parent / "emulatorLauncher.log"
    try:
        inicio_registro = registro.stat().st_size
    except OSError:
        inicio_registro = 0
    proceso = abrir_emulador([str(lanzador), "-system", "teknoparrot", "-emulator", "teknoparrot",
                              "-rom", str(juego.entrada)], cwd=lanzador.parent)
    eventos = {"avisos": []}
    vistos = {proceso.pid: "emulatorlauncher.exe"}
    candidata, desde = None, None
    fin = time.monotonic() + limite
    try:
        while time.monotonic() < fin and not cancelar():
            time.sleep(0.7)
            procesos = _procesos()
            familia = _familia(proceso.pid, procesos, carpeta, vistos)
            vistos.update({pid: procesos[pid][1] for pid in familia})
            juego_vivo = any(procesos[p][1] not in AUXILIARES for p in familia)
            principal = None
            for pid, titulo, ancho, alto, clase in _ventanas():
                if pid not in familia:
                    continue
                nombre = procesos[pid][1]
                if nombre in AUXILIARES or clase == "ConsoleWindowClass":
                    if (titulo and nombre == "teknoparrotui.exe") or clase == "#32770":
                        eventos["avisos"].append(titulo)
                    continue
                if ancho >= TAMANO_MINIMO[0] and alto >= TAMANO_MINIMO[1]:
                    principal = (pid, titulo, ancho, alto, clase, nombre)
                    break
            if principal:
                if candidata is None:
                    candidata, desde = principal, time.monotonic()
                elif time.monotonic() - desde >= VENTANA_ESTABLE:
                    eventos["estable"] = candidata
                    break
            elif candidata is not None:
                eventos["ventana_breve"] = True
                candidata = None
            if not familia or (proceso.poll() is not None and not juego_vivo):
                eventos["termino"] = True
                break
        else:
            procesos = _procesos()
            eventos["juego_sin_ventana"] = any(procesos.get(p, (0, ""))[1] == n and n not in AUXILIARES
                                               for p, n in vistos.items() if p != proceso.pid)
    finally:
        actuales = _procesos()
        _terminar([p for p, n in vistos.items() if actuales.get(p, (0, ""))[1] == n])
        if proceso.poll() is None:
            proceso.kill()
    if cancelar() and "estable" not in eventos:
        return dict(estado="sin_probar", motivo="Prueba cancelada.", evidencia="")
    eventos["registro"] = _avisos_registro(registro, inicio_registro)
    resultado = interpretar(eventos)
    resultado["motor"] = "teknoparrot"
    return resultado


def guardar_resultados(raiz, resultados):
    from gestor_sin_funcionar import guardar_pruebas
    guardar_pruebas(Path(raiz).resolve(), {juego.entrada: res for juego, res in resultados})


def resultados_guardados(raiz, juegos):
    from gestor_sin_funcionar import leer_pruebas, prueba_guardada
    datos = leer_pruebas(Path(raiz).resolve())
    return {juego.clave: res for juego in juegos
            if (res := prueba_guardada(Path(raiz).resolve(), juego.entrada, datos))}

