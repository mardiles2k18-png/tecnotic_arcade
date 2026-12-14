# Gráficas propias para colecciones personalizadas en los temas de RetroBat

Investigación: Claude (rol investigador), 2026-12-06.
Fuentes primarias: código fuente de EmulationStation de RetroBat y de los temas, revisados en GitHub en estas versiones:

- EmulationStation RetroBat, rama `master`, commit `db10c3c` (5-dic-2026): https://github.com/RetroBat-Official/emulationstation/tree/db10c3caccdbdb70a0f12ff699665d14d672de57
- Tema Carbon de RetroBat, commit `d9629d1` (3-dic-2026): https://github.com/RetroBat-Official/es-theme-carbon/tree/d9629d1a2aa9970c1c9b6089f10724d756b25ca9
- Tema RELOAD de RobG66 («A theme for Batocera and Retrobat!»), commit `20cf7f0` (19-dic-2025): https://github.com/RobG66/es-theme-RELOAD-/tree/20cf7f01eb53992e659c77033c5747b1c97cedab

Abreviaturas de enlaces: `ES` = `https://github.com/RetroBat-Official/emulationstation/blob/db10c3caccdbdb70a0f12ff699665d14d672de57`, `CARBON` = `https://github.com/RetroBat-Official/es-theme-carbon/blob/d9629d1a2aa9970c1c9b6089f10724d756b25ca9`, `RELOAD` = `https://github.com/RobG66/es-theme-RELOAD-/blob/20cf7f01eb53992e659c77033c5747b1c97cedab`.

## Resumen para Mauricio (5 líneas)

1. Cada colección personalizada usa como «nombre de tema» su nombre exacto, tal como está en el archivo `custom-<Nombre>.cfg`: mayúsculas, espacios y apóstrofos incluidos.
2. Los temas Carbon y Reload ya buscan solos un logo y un fondo con ese nombre. No hace falta escribir ningún XML: basta con copiar las imágenes con el nombre correcto en la carpeta correcta.
3. Si falta la imagen, el tema muestra lo de siempre: el nombre en texto o un fondo genérico. No se rompe nada.
4. Para «Fighting» en Carbon: `art/logos/collections/Fighting.svg` (o `.png`) y `art/background/Fighting.jpg`. En Reload: `art/logos/Fighting.svg` (o `.png`) y `art/background classic/Fighting.png` (o `.jpg`).
5. Medidas: fondos de 1920×1080 y logos horizontales con fondo transparente (unas 3 veces más anchos que altos). Los nombres con apóstrofo, como «Beat'em Up», funcionan tal cual.

## Hallazgos

### 1. Qué «tema» recibe una colección personalizada

- **El nombre sale del archivo.** `getCollectionsFromConfigFolder()` recorre la carpeta `collections` y, para cada `custom-<X>.cfg`, quita el prefijo `custom-` y la extensión `.cfg`, sin cambiar nada más (`filename.substr(7, filename.size()-11)`). También acepta `<X>.xcc` (colecciones con filtro) y usa el nombre del archivo sin extensión.
  `ES/es-app/src/CollectionSystemManager.cpp#L1434-L1460` (línea clave L1452).
- **El tema es ese mismo nombre.** `addNewCustomCollection(name)` asigna `decl.themeFolder = name; decl.name = name; decl.longName = name;`.
  `ES/es-app/src/CollectionSystemManager.cpp#L920-L927`.
  Luego, `createNewCollectionEntry` copia ese valor en `md.themeFolder`, `md.name` y `md.fullName`. Además fija `manufacturer` y `hardwareType` en `"Custom collections"`.
  `ES/es-app/src/CollectionSystemManager.cpp#L930-L940`.
- **Las variables del tema.** `${system.theme}` = `getThemeFolder()` y `${system.name}` = `getName()`, así que las dos valen el nombre tal cual. Por ejemplo, `Fighting`, `Beat'em Up` o `Run and Gun`, sin pasar a minúsculas ni cambiar espacios ni apóstrofos. `${system.collection}` vale verdadero.
  `ES/es-app/src/SystemData.cpp#L42-L66` (theme en L47, collection en L52) y la carga de variables en `ES/es-app/src/SystemData.cpp#L1588-L1685`.
- **Qué `theme.xml` se carga.** `SystemData::getThemePath()` busca primero `<tema>/<themeFolder>/theme.xml`. Si no existe, usa el `theme.xml` raíz del tema, que sigue recibiendo `${system.theme}` = nombre de la colección.
  `ES/es-app/src/SystemData.cpp#L1433-L1458` y `ES/es-core/src/ThemeData.h#L92` (`path + "/" + system + "/theme.xml"`).
- **El tema genérico `custom-collections`** solo lo usa la colección contenedora que agrupa las colecciones (`CUSTOM_COLLECTION ... "custom-collections"`). Una colección individual **no** hereda automáticamente las gráficas de `custom-collections`: usa su propio nombre y, si el tema no tiene imagen para él, muestra lo que el tema tenga por defecto (ver punto 2).
  `ES/es-app/src/CollectionSystemManager.cpp#L56` y `#L373`.
- **El ajuste `UseCustomCollectionsSystemEx`** (menú «AGRUPAR COLECCIONES PERSONALIZADAS»: `""` = «sin tema», `"false"` = NUNCA, `"true"` = SIEMPRE):
  - `"false"`: cada colección se muestra en el menú principal, con o sin gráficas.
  - `""`: solo se muestran por separado las colecciones que el tema «conoce». Las demás van dentro de la carpeta agrupada. El tema conoce una colección si tiene la carpeta `<tema>/<Nombre>/theme.xml` o si su nombre aparece en una línea del archivo `<tema>/collections.info`.
  `ES/es-app/src/CollectionSystemManager.cpp#L1285-L1300`, `#L1349-L1395` (lectura de `collections.info`) y `ES/es-app/src/guis/GuiCollectionSystemsOptions.cpp#L305-L312`.
  Con `false`, que es el valor que usa el arcade, `collections.info` no es necesario, pero no estorba.

### 2. Cómo declara un tema las gráficas por sistema y qué pasa si falta un archivo

- Los temas modernos (Carbon, Reload) **no** usan una carpeta por sistema. Tienen un solo `theme.xml` raíz con rutas del tipo `./art/logos/${system.theme}.svg`. La carpeta `<tema>/<sistema>/theme.xml` sigue siendo válida, pero es opcional.
- **Varias `<path>` seguidas son la cadena de respaldo.** En `processElement`, para cada propiedad de tipo ruta, el valor solo se guarda **si el archivo existe**. Si no existe, se registra un aviso y se conserva el valor anterior. Por eso los temas escriben primero un `default` y después la ruta con `${system.theme}`: gana la **última ruta que exista**.
  `ES/es-core/src/ThemeData.cpp#L1842-L1905` (comprobación `fileExists` en L1893 y respaldo relativo a la raíz en L1898-L1903).
- **Respaldo automático a `default`:** solo existe en `<include>` con la sintaxis antigua `$system` (sin llaves). Si ese archivo no existe, ES prueba con `default`. Con `${system.theme}` (con llaves) **no hay respaldo automático**: el `<include>` simplemente se omite con un aviso en el log.
  `ES/es-core/src/ThemeData.cpp#L1107-L1140` (condición `relPath.find("${") == std::string::npos`).
- **No existe un atributo `ifCheckExists`** en este código. Sí hay condiciones `if="..."` que evalúan expresiones. Entre sus funciones están `exists(...)`, `firstfile(...)` y `lower(...)`.
  `ES/es-core/src/ThemeData.cpp#L1304-L1321` y `ES/es-core/src/utils/MathExpr.cpp#L47-L61`.
- Si no aparece ningún logo, el carrusel muestra el texto `logoText` con el nombre (en Carbon, `visible = !exists({system:logo})`).
  `CARBON/subsets/systemview/horizontaldark.xml#L32-L40`.
- En Windows, la comprobación de existencia del archivo no distingue mayúsculas de minúsculas (`fileExists` → sistema de archivos). Aun así, conviene copiar el nombre exacto.

### 3. Tema Carbon (versión RetroBat)

- Trae un `collections.info` con 111 nombres de colecciones «conocidas», entre ellos `Beatem Up`, `Shootem Up`, `King of Fighters`, `Street Fighter` y `Baldur's Gate`. No incluye `Fighting`, `Run and Gun` ni `Vertical Arcade`.
  `CARBON/collections.info`. Su propio comentario explica que sirve para no tener que crear `<carpeta>/theme.xml` por colección.
- **Logo de colección:** el bloque `<image name="logo" if="{system.collection}">` busca en `art/logos/collections/${system.theme}.png|.svg` y en las variantes `-w.png|-w.svg` (blanco).
  `CARBON/views/system.xml#L43-L48` (carrusel) y `CARBON/views/common.xml#L75-L80` (cabecera de la lista de juegos).
  Antes busca también en `art/logos/${system.theme}.png|.svg|-${lang}`, así que esa ruta funciona igual (`CARBON/views/system.xml#L32-L41`).
  Ejemplos que trae: 122 archivos en `art/logos/collections/`, como `Art of Fight.svg`, `Beatem Up.png` y `Baldur's Gate.svg`.
- **Fondo:** la vista de sistemas por defecto (`systembackground` = `consoles` → `batomachines.xml`) prueba en orden `{random:fanart}`, `art/background/collections/${system.theme}.jpg` y `art/background/${system.theme}.jpg`. Gana el último archivo que exista.
  `CARBON/subsets/systembackground/batomachines.xml#L12-L23`.
  Las vistas de lista de juegos (`basic`, `detailed`, `grid`) solo usan `art/background/${system.theme}.jpg`.
  `CARBON/views/detailed.xml#L77-L85` y `CARBON/views/basic.xml#L22`.
  **Conclusión:** en Carbon conviene poner el fondo en `art/background/<Nombre>.jpg`, porque sirve en las dos vistas. Solo se aceptan `.jpg`.
- **Otras gráficas opcionales:**
  - `art/consoles/${system.theme}.png`: imagen «mini-consoles», solo en ese subconjunto (`CARBON/subsets/systembackground/consoles.xml#L8-L10`).
  - `art/controllers/${system.theme}.svg`: dibujo del control, oculto en el fondo por defecto (`CARBON/views/system.xml#L72-L84`). Se tiñe con `${baseColor}`, así que conviene un SVG de un solo color.
- **Tamaños en pantalla** (resolución de diseño 1920×1080): el carrusel por defecto (`darkened`) usa `logoSize 0.17 × 0.1` con `logoScale 1.6`, es decir, unos 520×170 px como máximo (`CARBON/subsets/systemview/horizontaldark.xml#L11-L17`). La cabecera de la lista de juegos usa `maxSize 0.26 × 0.11`, unos 500×120 px (`CARBON/views/common.xml#L70`).

### 4. Tema Reload (RobG66)

Nota: Mauricio usa una copia adaptada llamada «Tecnotics Reload». No pude revisarla porque no está en este PC (la unidad `E:` de RetroBat no estaba montada). Lo que sigue describe el original. La copia conserva los identificadores internos, según la bitácora del 26-nov, así que debería comportarse igual, pero **falta confirmarlo con la copia real**.

- No trae `collections.info`.
- **Logo:** no tiene subcarpeta de colecciones. Todo va en `art/logos/` con el patrón `${system.theme}.png`, `.svg`, `-${lang}`, `-${region}` y `-w.svg`.
  `RELOAD/views/system/wheel.xml#L94-L130` y `RELOAD/views/gamelist/common.xml#L12-L45`.
  El subconjunto «System Logo Priority» viene en `white` por defecto. Con ese valor, el orden es: `.png` → `.svg` → … → `-w.svg`, y gana el último que exista. Si hay `.png` y `.svg`, se usa el `.svg`.
  Ejemplos con nombres de colección: `art/logos/King of Fighters.svg`, `Beatem Up.png`, `Metal Slug.png`, `Baldur's Gate.svg` y `Dungeons & Dragons.svg`.
- **Fondo de la vista de sistemas:** depende del subconjunto «System View Background Image». El primero, `Classic`, es el predeterminado:
  - Classic: `art/background classic/default.png`, después `${system.theme}.png|.jpg|.webp|.bmp` (`RELOAD/includes/background/system-classic.xml#L13-L17`).
  - Videogames: `art/background videogames/default.jpg`, después `${system.theme}` y `-${region}` (`RELOAD/includes/background/system-videogames.xml#L13-L22`).
  - Wallpapers: `{random}`, después `art/background fanart/${system.theme}.*` (`RELOAD/includes/background/system-fanart.xml#L12-L16`).
  - Las listas de juegos usan las mismas carpetas (`RELOAD/includes/background/games-*.xml`).
  Ejemplos de colecciones personalizadas que ya trae: `art/background videogames/Fight Games.jpg`, `Technos Arcade.jpg` y `art/background fanart/collection - mario.jpg`.
- **Otras gráficas opcionales:**
  - Puntero de la rueda: `art/wheel/pointers/${system.theme}.png`, solo con la rueda a la derecha (`RELOAD/views/system/wheel.xml#L73-L84`). Trae 724 archivos, por ejemplo `2-Player Games.png`.
  - Imagen de consola junto al video: `art/consoles/${system.theme}.png` (`RELOAD/includes/video/large.xml#L46-L58`).
  - Video del sistema: `videos/${system.theme}.mp4|.flv|.avi` (`RELOAD/includes/video/large.xml#L13-L16`).
  - Las colecciones muestran además un ícono fijo, `art/icons/collection1.png` (`RELOAD/views/system/wheel.xml#L135-L142`).
  - El ícono de control o consola de la lista de juegos usa `{game:system}`, es decir, el sistema real de cada juego y no el de la colección (`RELOAD/includes/hardware/*.xml`), así que no hace falta preparar uno para la colección.
- **Tamaños en pantalla:** rueda `logoSize 0.15 × 0.25` × `logoScale 1.3`, unos 375×350 px. Logo superior de colección: `maxSize 0.25 × 0.10`, unos 480×108 px (`RELOAD/views/system/wheel.xml#L14-L15` y `#L83-L92`).

### Tabla de archivos y medidas

Medidas tomadas de los archivos de ejemplo que traen los temas. La resolución de diseño es 1920×1080 (los dos temas usan coordenadas relativas).

| Tema | Pieza | Carpeta y nombre | Formatos | Medida del ejemplo | Recomendación |
|---|---|---|---|---|---|
| Carbon | Logo de colección | `art/logos/collections/<Nombre>.svg` (o `.png`; `-w` = versión blanca) | svg, png | `Art of Fight.svg` viewBox 700×540; `Beatem Up.png` 1162×347; `Albert Odyssey.png` 500×188 | SVG, o PNG transparente de unos 1000×300 (proporción ~3:1) |
| Carbon | Fondo | `art/background/<Nombre>.jpg` (vale para sistemas y listas). Alternativa: `art/background/collections/<Nombre>.jpg` (solo sistemas) | solo jpg | `collections/Art of Fight.jpg` 1920×1080; `custom-collections.jpg` 1280×720 | JPG de 1920×1080, menos de 300 KB |
| Carbon | Consola (opcional) | `art/consoles/<Nombre>.png` | png | `custom-collections.png` 400×300; `arcade.png` 424×283 | PNG transparente de ~400×300 |
| Carbon | Control (opcional) | `art/controllers/<Nombre>.svg` | svg | `auto-fight.svg` 599×351 | SVG de un color (el tema lo tiñe) |
| Reload | Logo | `art/logos/<Nombre>.svg` (o `.png`; `-w.svg` blanco gana si existe) | svg, png | `King of Fighters.svg` viewBox 700×236; `Metal Slug.png` 1500×681; `Beatem Up.png` 1162×347 | SVG, o PNG transparente de unos 1000×330 |
| Reload | Fondo (Classic, por defecto) | `art/background classic/<Nombre>.png` | png, jpg, webp, bmp | `default.png` y `PC Games.png` 1920×1080 | 1920×1080 (JPG o WEBP para que pese menos) |
| Reload | Fondo (Videogames) | `art/background videogames/<Nombre>.jpg` | png, jpg, webp, bmp | `Fight Games.jpg` 1920×1080 | 1920×1080 |
| Reload | Fondo (Wallpapers) | `art/background fanart/<Nombre>.jpg` | png, jpg, webp, bmp | `auto-fight.jpg` 1280×720 | 1920×1080 |
| Reload | Puntero de rueda (opcional) | `art/wheel/pointers/<Nombre>.png` | png | `default.png` 181×326 | PNG transparente de 181×326 |
| Reload | Consola (opcional) | `art/consoles/<Nombre>.png` | png | `custom-collections.png` 400×300 | PNG transparente de ~400×300 |
| Reload | Video (opcional) | `videos/<Nombre>.mp4` | mp4, flv, avi | (no trae ejemplos) | — |

Las colecciones automáticas de género usan otros nombres, como `auto-fight`, `auto-beatemup`, `auto-shootemup`, `auto-runandgun` y `auto-verticalarcade`. Sus imágenes ya existen en los dos temas y pueden servir de base visual. Sin embargo, **no se aplican** a una colección personalizada llamada «Fighting»: habría que copiarlas con el nuevo nombre.

## Receta práctica

Para que la colección personalizada `collections/custom-Fighting.cfg` tenga logo y fondo propios:

1. Toma el nombre exacto del `.cfg` sin `custom-` ni `.cfg`. Ejemplos: `Fighting`, `Beat'em Up`, `Run and Gun`, `Shoot'em Up`, `Vertical Arcade`.
2. **Carbon**, dentro de `emulationstation/.emulationstation/themes/<carpeta del tema>/`:
   - `art/logos/collections/Fighting.svg` (o `Fighting.png` transparente).
   - `art/background/Fighting.jpg` (1920×1080, solo JPG).
   - Opcional: `art/consoles/Fighting.png`.
3. **Reload / Tecnotics Reload**:
   - `art/logos/Fighting.svg` (o `.png`). Si hay `.png` y `.svg`, gana el `.svg`. Si existe `Fighting-w.svg`, gana ese.
   - Fondo en `art/background classic/Fighting.png` (o `.jpg`/`.webp`), que es el predeterminado. Para cubrir las otras opciones del menú del tema, copia el mismo fondo también en `art/background videogames/Fighting.jpg` y en `art/background fanart/Fighting.jpg`.
   - Opcional: `art/wheel/pointers/Fighting.png`.
4. **No hace falta ningún XML.** Los dos temas ya usan `${system.theme}` en su `theme.xml` raíz. Tampoco hay que crear `themes/<tema>/Fighting/theme.xml`. Ese archivo, igual que una línea en `collections.info`, solo cambia algo si el ajuste «Agrupar colecciones» está en «sin tema» (`""`). Con `UseCustomCollectionsSystemEx=false` no hace falta. Si se quiere asegurar el caso «sin tema», basta con añadir el nombre como una línea en `<tema>/collections.info` (ES lo lee en cualquier tema, aunque el tema no lo traiga).
5. **Nombres con espacio y apóstrofo:** se copian tal cual, por ejemplo `art/logos/collections/Beat'em Up.svg`. Windows los acepta y ES no los cambia. Hay precedentes en los temas: `Baldur's Gate.svg` (Carbon y Reload, y `Baldur's Gate` en `collections.info`) y `Dungeons & Dragons.svg`. Precaución: el apóstrofo debe ser el recto (`'`), el mismo del `.cfg`, no el tipográfico (`’`).
6. Reinicia EmulationStation o recarga los temas desde el menú para ver los cambios. Si una imagen no aparece, revisa `es_log.txt`: ES escribe «could not find file …» con la ruta exacta que buscó (`ThemeData.cpp#L1905`).

## Lo que no se pudo confirmar

- No revisé el contenido de la copia «Tecnotics Reload»: puede tener carpetas renombradas. Hay que mirar su `views/system/wheel.xml` y `includes/background/*.xml` antes de copiar.
- No probé en un RetroBat real. Las conclusiones vienen de leer el código fuente de las versiones indicadas. La versión de ES instalada en el arcade podría ser algo más antigua, aunque la lógica de `themeFolder = name` lleva años igual en el fork de Batocera.
- Las medidas recomendadas son una deducción a partir de los ejemplos y de los tamaños en pantalla del tema. Ningún documento oficial las fija.
