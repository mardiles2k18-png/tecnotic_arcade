"""Gráficas (logo y fondo) de las categorías del Gestor dentro de un tema de RetroBat.

RetroBat busca las imágenes de una colección personalizada por su nombre exacto
(`custom-Beat'em Up.cfg` → `${system.theme}` = «Beat'em Up»). Los temas modernos no necesitan XML
por sistema: basta con copiar las imágenes con ese nombre en las carpetas que usa el tema.
Detalle en docs/investigacion/2026-12-06-graficas-de-colecciones-en-temas.md.

Orígenes, en orden:
1. «paquete»: las gráficas de Tecnotics (Creative Studio) que vienen con el Gestor
   (logo/graficas-categorias/<Nombre>/logo.png y fondo.jpg).
2. «tema»: imágenes que el propio tema ya trae para la colección automática equivalente
   (auto-fight, Beatem Up, King of Fighters…).
3. «generado»: un logo y un fondo sencillos con la marca Tecnotics, para que nunca quede en blanco.
4. «propias»: imágenes que elige el usuario.
"""
from dataclasses import dataclass
from pathlib import Path
import shutil
import tempfile

from gestor_temas import _carpeta_local, _tema_instalado, listar_temas

CIAN, NARANJA, OSCURO = (110, 198, 216), (241, 142, 25), (17, 20, 24)
FUENTES_LETRA = ("impact.ttf", "bahnschrift.ttf", "arialbd.ttf", "segoeuib.ttf")

# Nombres con los que los temas Carbon y Reload ya traen gráficas parecidas.
EQUIVALENTES = {
    "fighting": ("auto-fight", "Fight Games", "Fighting Games", "fighting"),
    "beat'em up": ("auto-beatemup", "Beatem Up", "beatemup"),
    "shoot'em up": ("auto-shootemup", "Shootem Up", "shootemup"),
    "run and gun": ("auto-runandgun", "runandgun"),
    "vertical arcade": ("auto-verticalarcade", "auto-vertical", "vertical"),
    "street fighter": ("Street Fighter",),
    "mortal kombat": ("Mortal Kombat",),
    "the king of fighters": ("King of Fighters", "KOF"),
    "metal slug": ("Metal Slug",),
}
RASTER = (".png", ".jpg", ".jpeg", ".webp")
LOGO = (".svg", ".png")


@dataclass(frozen=True)
class Ranura:
    nombre: str  # «logo» o «fondo»
    destinos: tuple  # carpetas relativas al tema donde se copia
    extensiones: tuple  # la primera es la preferida al convertir
    busqueda: tuple  # carpetas donde el tema puede tener ya esa imagen


@dataclass(frozen=True)
class Disposicion:
    tipo: str
    ranuras: tuple


def disposicion(carpeta):
    """Reconoce cómo guarda el tema las gráficas por sistema. None si no se reconoce."""
    carpeta = Path(carpeta)
    art = carpeta / "art"
    if (art / "logos" / "collections").is_dir():  # es-theme-carbon
        return Disposicion("carbon", (
            Ranura("logo", ("art/logos/collections",), LOGO, ("art/logos/collections", "art/logos")),
            Ranura("fondo", ("art/background",), (".jpg",), ("art/background", "art/background/collections")),
        ))
    if (art / "background classic").is_dir():  # Reload
        fondos = tuple(f"art/{nombre}" for nombre in ("background classic", "background videogames",
                                                       "background fanart") if (art / nombre).is_dir())
        return Disposicion("reload", (
            Ranura("logo", ("art/logos",), LOGO, ("art/logos",)),
            Ranura("fondo", fondos, (".jpg", ".png", ".webp"), fondos),
        ))
    if (art / "logos").is_dir() and (art / "background").is_dir():
        return Disposicion("general", (
            Ranura("logo", ("art/logos",), LOGO, ("art/logos",)),
            Ranura("fondo", ("art/background",), (".jpg", ".png"), ("art/background",)),
        ))
    return None


def _buscar(carpeta, relativas, nombres, extensiones):
    """Primer archivo cuyo nombre (sin extensión, sin distinguir mayúsculas) coincide."""
    for nombre in nombres:
        for relativa in relativas:
            directorio = carpeta / relativa
            if not directorio.is_dir():
                continue
            for archivo in sorted(directorio.iterdir()):
                if (archivo.is_file() and archivo.suffix.casefold() in extensiones
                        and archivo.stem.casefold() == nombre.casefold()):
                    return archivo
    return None


def _ranura_completa(carpeta, ranura, nombre):
    nombres = (nombre, f"{nombre}-w") if ranura.nombre == "logo" else (nombre,)
    return all(_buscar(carpeta, (destino,), nombres, ranura.extensiones) for destino in ranura.destinos[:1])


def faltantes(carpeta, nombre):
    """Ranuras («logo», «fondo») que el tema no tiene para esta categoría. None si no se reconoce."""
    forma = disposicion(carpeta)
    if forma is None:
        return None
    return [r.nombre for r in forma.ranuras if not _ranura_completa(Path(carpeta), r, nombre)]


def tema_activo(raiz):
    activo = next((tema for tema in listar_temas(raiz) if tema.activo), None)
    return None if activo is None else _tema_instalado(raiz, activo.nombre)


def estado_categorias(raiz, nombres):
    """{categoría: «Sí» | «Faltan» | «Tema no compatible» | «Sin tema»} para el tema activo."""
    try:
        carpeta = tema_activo(raiz)
    except (OSError, ValueError):
        carpeta = None
    salida = {}
    for nombre in nombres:
        if carpeta is None:
            salida[nombre] = "Sin tema"
            continue
        faltan = faltantes(carpeta, nombre)
        salida[nombre] = "Tema no compatible" if faltan is None else "Faltan" if faltan else "Sí"
    return salida


# Orígenes de las imágenes.

def _equivalentes(nombre):
    propios = EQUIVALENTES.get(nombre.casefold(), ())
    corto = "".join(letra for letra in nombre.casefold() if letra.isalnum())
    return tuple(dict.fromkeys((*propios, f"auto-{corto}")))


def desde_tema(carpeta, nombre):
    """Imágenes que el tema ya trae para la colección automática equivalente."""
    forma = disposicion(carpeta)
    if forma is None:
        return {}
    salida = {}
    for ranura in forma.ranuras:
        permitidas = LOGO if ranura.nombre == "logo" else RASTER
        encontrado = _buscar(Path(carpeta), ranura.busqueda, _equivalentes(nombre), permitidas)
        if encontrado is not None:
            salida[ranura.nombre] = encontrado
    return salida


def desde_paquete(paquete, nombre):
    """Gráficas de Tecnotics incluidas en el Gestor: <paquete>/<Nombre>/logo.* y fondo.*."""
    carpeta = Path(paquete) / nombre if paquete else None
    if carpeta is None or not carpeta.is_dir():
        return {}
    salida = {}
    for ranura, permitidas in (("logo", LOGO), ("fondo", RASTER)):
        encontrado = _buscar(carpeta, (".",), (ranura,), permitidas)
        if encontrado is not None:
            salida[ranura] = encontrado
    return salida


def _letra(tamano):
    from PIL import ImageFont
    fuentes = Path(r"C:\Windows\Fonts")
    for archivo in FUENTES_LETRA:
        try:
            return ImageFont.truetype(str(fuentes / archivo), tamano)
        except OSError:
            continue
    return ImageFont.load_default(tamano)


def _texto_ajustado(dibujo, texto, ancho, alto):
    tamano = alto
    while tamano > 12:
        letra = _letra(tamano)
        caja = dibujo.textbbox((0, 0), texto, font=letra)
        if caja[2] - caja[0] <= ancho and caja[3] - caja[1] <= alto:
            return letra, caja
        tamano -= 4
    letra = _letra(12)
    return letra, dibujo.textbbox((0, 0), texto, font=letra)


def generar(nombre, carpeta):
    """Logo (1000×300, transparente) y fondo (1920×1080) sencillos con los colores de Tecnotics."""
    from PIL import Image, ImageDraw, ImageFilter
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    texto = nombre.upper()

    logo = Image.new("RGBA", (1000, 300), (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(logo)
    letra, caja = _texto_ajustado(dibujo, texto, 940, 200)
    x = (1000 - (caja[2] - caja[0])) // 2 - caja[0]
    y = (300 - (caja[3] - caja[1])) // 2 - caja[1]
    brillo = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    ImageDraw.Draw(brillo).text((x, y), texto, font=letra, fill=CIAN + (255,))
    logo.alpha_composite(brillo.filter(ImageFilter.GaussianBlur(10)))
    dibujo.text((x + 5, y + 5), texto, font=letra, fill=NARANJA + (255,))
    dibujo.text((x, y), texto, font=letra, fill=(244, 247, 248, 255), stroke_width=4, stroke_fill=OSCURO + (255,))
    archivo_logo = carpeta / "logo.png"
    logo.save(archivo_logo)

    fondo = Image.new("RGB", (1920, 1080), OSCURO)
    dibujo = ImageDraw.Draw(fondo)
    for fila in range(1080):  # degradado vertical de oscuro a azul petróleo
        mezcla = fila / 1079
        color = tuple(int(OSCURO[i] * (1 - mezcla) + (12, 52, 64)[i] * mezcla) for i in range(3))
        dibujo.line([(0, fila), (1920, fila)], fill=color)
    horizonte = 620
    for paso in range(0, 1921, 120):  # rejilla de neón en perspectiva
        dibujo.line([(960 + (paso - 960) * 0.15, horizonte), (paso * 2 - 960, 1080)], fill=(40, 110, 124), width=2)
    for indice in range(1, 12):
        y_linea = horizonte + int((1080 - horizonte) * (indice / 11) ** 1.8)
        dibujo.line([(0, y_linea), (1920, y_linea)], fill=(40, 110, 124), width=2)
    dibujo.line([(0, horizonte), (1920, horizonte)], fill=NARANJA, width=4)
    sol = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    ImageDraw.Draw(sol).ellipse((760, horizonte - 200, 1160, horizonte + 200), fill=NARANJA + (90,))
    fondo.paste(sol.filter(ImageFilter.GaussianBlur(30)), (0, 0), sol.filter(ImageFilter.GaussianBlur(30)))
    dibujo = ImageDraw.Draw(fondo)
    letra, caja = _texto_ajustado(dibujo, texto, 1700, 160)
    x = (1920 - (caja[2] - caja[0])) // 2 - caja[0]
    sombra = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).text((x, 330 - caja[1]), texto, font=letra, fill=CIAN + (200,))
    sombra = sombra.filter(ImageFilter.GaussianBlur(14))
    fondo.paste(sombra, (0, 0), sombra)
    dibujo.text((x, 330 - caja[1]), texto, font=letra, fill=(244, 247, 248))
    archivo_fondo = carpeta / "fondo.jpg"
    fondo.save(archivo_fondo, quality=88)
    return {"logo": archivo_logo, "fondo": archivo_fondo}


# Copia al tema.

def _copiar(origen, destino):
    """Copia o convierte la imagen. Devuelve False si no se puede (por ejemplo, SVG a JPG)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")
    if origen.suffix.casefold() == destino.suffix.casefold():
        shutil.copyfile(origen, temporal)
    elif origen.suffix.casefold() in RASTER and destino.suffix.casefold() in RASTER:
        from PIL import Image
        with Image.open(origen) as imagen:
            if destino.suffix.casefold() in (".jpg", ".jpeg"):
                imagen.convert("RGB").save(temporal, format="JPEG", quality=88)
            else:
                imagen.save(temporal, format="PNG" if destino.suffix.casefold() == ".png" else "WEBP")
    else:
        return False
    temporal.replace(destino)
    return True


def _respaldar(raiz, tema, archivo, respaldo):
    if respaldo[0] is None:
        carpeta = _carpeta_local(raiz, "user", "tecnotics-gestor", "respaldos-temas")
        carpeta.mkdir(parents=True, exist_ok=True)
        respaldo[0] = Path(tempfile.mkdtemp(prefix=f"{tema.name}-", dir=carpeta))
    destino = respaldo[0] / archivo.relative_to(tema)
    destino.parent.mkdir(parents=True, exist_ok=True)
    archivo.rename(destino)


def agregar(raiz, nombre_tema, nombre, imagenes, *, reemplazar=False):
    """Copia {«logo»: ruta, «fondo»: ruta} al tema con el nombre de la categoría.

    Sin «reemplazar» solo completa lo que falta. Lo que se reemplaza queda en
    user/tecnotics-gestor/respaldos-temas. Devuelve la lista de archivos escritos.
    """
    if "/" in nombre or "\\" in nombre or nombre.strip(" .") != nombre or not nombre:
        raise ValueError(f"Nombre de categoría no válido: {nombre}")
    tema = _tema_instalado(raiz, nombre_tema)
    forma = disposicion(tema)
    if forma is None:
        raise ValueError(f"No se reconoce dónde guarda las gráficas el tema {tema.name}.")
    escritos, respaldo = [], [None]
    for ranura in forma.ranuras:
        origen = imagenes.get(ranura.nombre)
        if origen is None:
            continue
        origen = Path(origen)
        if not reemplazar and _ranura_completa(tema, ranura, nombre):
            continue
        extension = origen.suffix.casefold()
        if extension not in ranura.extensiones:
            extension = ranura.extensiones[0]
        for relativa in ranura.destinos:
            carpeta = tema / relativa
            anteriores = [a for a in (carpeta.iterdir() if carpeta.is_dir() else ())
                          if a.is_file() and a.stem.casefold() in (nombre.casefold(), f"{nombre}-w".casefold())
                          and a.suffix.casefold() in ranura.extensiones]
            if anteriores and not reemplazar:
                continue
            destino = carpeta / f"{nombre}{extension}"
            for anterior in anteriores:
                _respaldar(raiz, tema, anterior, respaldo)
            if _copiar(origen, destino):
                escritos.append(destino)
    return escritos


def preparar(raiz, nombre, paquete=None, trabajo=None):
    """Mejor juego de imágenes para la categoría en el tema activo: (origen, {ranura: ruta})."""
    tema = tema_activo(raiz)
    if tema is None:
        raise ValueError("No hay un tema instalado en RetroBat.")
    imagenes, origen = {}, []
    for etiqueta, encontradas in (("paquete", desde_paquete(paquete, nombre)), ("tema", desde_tema(tema, nombre))):
        for ranura, ruta in encontradas.items():
            if ranura not in imagenes:
                imagenes[ranura] = ruta
                origen.append(etiqueta)
    if len(imagenes) < 2:
        carpeta = Path(trabajo or tempfile.mkdtemp()) / "generado"
        for ranura, ruta in generar(nombre, carpeta).items():
            if ranura not in imagenes:
                imagenes[ranura] = ruta
                origen.append("generado")
    return tema, sorted(set(origen)), imagenes


def completar(raiz, nombres, paquete=None):
    """Agrega al tema activo las gráficas que falten de cada categoría. Devuelve {categoría: archivos}."""
    salida = {}
    with tempfile.TemporaryDirectory() as trabajo:
        for numero, nombre in enumerate(nombres):
            tema = tema_activo(raiz)
            if tema is None or not faltantes(tema, nombre):
                continue
            tema, _, imagenes = preparar(raiz, nombre, paquete, Path(trabajo) / str(numero))
            salida[nombre] = agregar(raiz, tema.name, nombre, imagenes)
    return salida


__all__ = ["agregar", "completar", "desde_paquete", "desde_tema", "disposicion", "estado_categorias",
           "faltantes", "generar", "preparar", "tema_activo"]
