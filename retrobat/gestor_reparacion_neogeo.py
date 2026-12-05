"""Reconstruye la BIOS MVS europea con chips verificados de la propia biblioteca."""
from hashlib import sha1
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
from zlib import error as ZlibError

from gestor_core import publicar


# MAME 0.289: src/mame/snk/neogeo.cpp (NEOGEO_BIOS, NEO_SFIX, ROM_Y_ZOOM).
# Nombre, tamaño, CRC32 y SHA-1 de los cuatro chips que pide sonicwi3.
CHIPS = {
    "sfix.sfix": (131072, 0xc2ea0cfd, "fd4a618cdcdbf849374f0a50dd8efe9dbab706c3"),
    "000-lo.lo": (131072, 0x5a86cff2, "5992277debadeb64d1c1c64b0a92d9293eaf7e4a"),
    "sp-s2.sp1": (131072, 0x9036d879, "4f5ed7105b7128794654ce82b51723e16e389543"),
    "sm1.sm1": (131072, 0x94416d67, "42f9d7ddd6c0931fd64226a60dc73602b2819dcf"),
}


def _recoger(archivo, encontrados, exigir_nombres=False):
    """La tabla ZIP solo preselecciona. Validar los bytes antes de aceptarlos."""
    por_firma = {(tam, crc): (nombre, sha) for nombre, (tam, crc, sha) in CHIPS.items()}
    with ZipFile(archivo) as z:
        for entrada in z.infolist():
            firma = por_firma.get((entrada.file_size, entrada.CRC))
            if firma is None:
                continue
            nombre, esperado = firma
            if nombre in encontrados or (exigir_nombres and entrada.filename != nombre):
                continue
            try:
                with z.open(entrada) as f:
                    datos = f.read(CHIPS[nombre][0] + 1)
            except (BadZipFile, RuntimeError, OSError, EOFError, ZlibError):
                continue
            if len(datos) == CHIPS[nombre][0] and sha1(datos).hexdigest() == esperado:
                encontrados[nombre] = datos


def reparar(raiz, rom):
    """Devuelve el resultado de la reparación. El arranque se prueba por separado."""
    raiz = Path(raiz).resolve(strict=True)
    biblioteca = (raiz / "roms" / "mame").resolve(strict=True)
    juego = Path(rom).resolve(strict=True)
    if (not biblioteca.is_relative_to(raiz) or not juego.is_relative_to(biblioteca)
            or juego.stem.casefold() != "sonicwi3" or juego.suffix.lower() not in (".zip", ".7z")
            or not juego.is_file()):
        raise ValueError("Esta reparación está verificada para Aero Fighters 3 (sonicwi3) en MAME.")
    bios = (raiz / "bios").resolve(strict=True)
    if bios.parent != raiz or not bios.is_dir():
        raise ValueError("La carpeta bios debe pertenecer a la instalación de RetroBat seleccionada.")
    destino = bios / "neogeo.zip"
    if destino.exists() or destino.is_symlink():
        if destino.is_file() and not destino.is_symlink():
            presentes = {}
            try:
                _recoger(destino, presentes, exigir_nombres=True)
            except (BadZipFile, OSError, EOFError):
                pass
            if presentes.keys() == CHIPS.keys():
                return "La BIOS Neo Geo europea ya está verificada. Vuelve a probar el juego."
        raise ValueError("Ya existe bios/neogeo.zip. Revisa esa copia antes de reparar.")
    if (bios / "neogeo.7z").exists() or (bios / "neogeo").exists():
        raise ValueError("Hay otra BIOS Neo Geo en la carpeta bios. Revísala antes de añadir una copia.")

    encontrados = {}
    for sistema in ("mame", "neogeo", "fbneo"):
        carpeta = (raiz / "roms" / sistema).resolve()
        if not carpeta.is_relative_to(raiz) or not carpeta.is_dir():
            continue
        for archivo in carpeta.rglob("*"):
            if archivo.suffix.casefold() != ".zip" or not archivo.is_file() or not archivo.resolve().is_relative_to(carpeta):
                continue
            try:
                _recoger(archivo, encontrados)
            except (BadZipFile, OSError, EOFError):
                continue
            if encontrados.keys() == CHIPS.keys():
                break
        if encontrados.keys() == CHIPS.keys():
            break
    faltan = CHIPS.keys() - encontrados.keys()
    if faltan:
        raise ValueError("Falta firmware verificable en los ZIP locales: " + ", ".join(sorted(faltan)))
    with NamedTemporaryFile(dir=bios, suffix=".tmp", delete=False) as temporal:
        pendiente = Path(temporal.name)
    try:
        with ZipFile(pendiente, "w", compression=ZIP_DEFLATED) as z:
            for nombre in CHIPS:
                z.writestr(nombre, encontrados[nombre])
        verificados = {}
        _recoger(pendiente, verificados, exigir_nombres=True)
        if verificados != encontrados:
            raise OSError("No se pudo verificar la BIOS preparada.")
        publicar(pendiente, destino)
    finally:
        pendiente.unlink(missing_ok=True)
    return "BIOS Neo Geo europea reparada en bios/neogeo.zip con cuatro chips locales verificados. Vuelve a probar el juego."
