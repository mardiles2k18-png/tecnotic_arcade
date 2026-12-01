# Colecciones de RetroBat (pelea, disparos, vertical…) desde el Gestor

Fecha: 2026-12-01 · Investigó: Claude (investigador y programador).
Pedido: activar desde el Gestor las categorías de RetroBat, como juegos de
pelea, de tipo Metal Slug o de pantalla vertical, para que en el arcade se vean
juntos los juegos de todos los sistemas.

## Respuesta corta

Sí. RetroBat tiene **colecciones automáticas**: menús que juntan juegos de
todos los sistemas según una regla. Cada una aparece en el arcade como si
fuera un sistema más, con todos sus juegos. Hay dos condiciones:

1. **Géneros (pelea, disparos, plataformas…):** solo aparecen los juegos que
   tienen el género guardado en sus fichas (`gamelist.xml`). Ese dato se
   obtiene al descargar las fichas en RetroBat (*scraper*). Un juego sin ficha
   no entra en ninguna colección de género.
2. **Pantalla vertical («vertical arcade»):** no necesita fichas. RetroBat
   reconoce los juegos verticales por el nombre de la ROM con una lista de MAME
   que trae incluida. Solo funciona en sistemas arcade (MAME, FBNeo, NAOMI…).

## Cómo funciona por dentro

Fuentes: [wiki de RetroBat, colecciones](https://wiki.retrobat.org/navigation/game-collections)
y el código de su EmulationStation
([CollectionSystemManager.cpp](https://github.com/RetroBat-Official/emulationstation/blob/master/es-app/src/CollectionSystemManager.cpp),
`Genres.cpp`, `FileData.cpp`).

- **Dónde se activan:** en `emulationstation\.emulationstation\es_settings.cfg`,
  clave `CollectionSystemsAuto`, con los nombres separados por comas. En
  RetroBat es el menú *GAME COLLECTION SETTINGS → AUTOMATIC GAME COLLECTIONS*.
- **Colecciones fijas** (nombre interno → en pantalla): `all` todos los juegos,
  `favorites`, `recent`, `2players`, `4players`, `neverplayed`,
  `retroachievements`, `arcade`, **`vertical` vertical arcade**, `lightgun`,
  `wheel`, `trackball` y `spinner`.
- **Por género:** una colección por cada género principal. El nombre interno
  es `_` + el nombre en inglés en minúsculas, sin espacios, apóstrofos, comas,
  guiones ni la palabra «game». Por ejemplo, Fighting queda `_fighting`. Un
  juego entra si su género, o un subgénero de ese género, está en sus fichas.
  RetroBat traduce el texto del género a números con su lista `genres.xml`,
  que trae nombres en español, inglés, francés y otros idiomas.
- **Por sistema arcade:** una por placa (CPS-1, CPS-2, Neo Geo, NAOMI…), según
  el dato «sistema arcade» de las fichas.
- **Vertical:** `isVerticalArcadeGame()` solo vale para sistemas arcade y
  consulta la lista de MAME por nombre de ROM.
- **Colecciones dinámicas** (con filtros propios, como «pelea de 2 jugadores»):
  son archivos `NOMBRE.xcc` en `emulationstation\.emulationstation\collections`.
  Las editables son `custom-NOMBRE.cfg`, con una ruta de juego por línea.

## Estado del Gestor

El Gestor hoy no lee géneros ni toca las colecciones. Ya sabe leer y guardar
`es_settings.cfg` con respaldo (`leer_ajustes` y `guardar_ajustes`, que usa
TeknoParrot).

## Propuesta (Gestor 52)

Nueva sub-pestaña **Configurar RetroBat → Categorías**:

1. **Lista de categorías con casillas**, para activar o desactivar:
   - Por estilo de juego: Pelea, Beat'em up, Disparos (Shoot'em up), Plataformas,
     Carreras, Deportes, Puzle…, sacadas del `genres.xml` de la propia
     instalación para usar los nombres exactos que reconoce RetroBat.
   - Especiales: Vertical arcade, Arcade, 2 jugadores, Favoritos,
     Pistola, Volante…
2. Junto a cada una, **cuántos juegos entrarían hoy**. El Gestor lo calcula
   leyendo los `gamelist.xml` de todos los sistemas. Así se ve si una
   categoría quedaría vacía porque faltan fichas.
3. Aviso claro: «X juegos no tienen género. Descarga sus fichas en RetroBat
   (Scraper) para que entren en las categorías».
4. **Guardar**: escribe `CollectionSystemsAuto` en `es_settings.cfg` con
   respaldo, sin tocar otras opciones. Si RetroBat está abierto, pide cerrarlo,
   porque RetroBat reescribe ese archivo al salir.
5. Opcional, segunda etapa: crear colecciones propias con filtros (por
   ejemplo, «Pelea para 2 jugadores» o «Tipo Metal Slug»: Run and gun).

### Por confirmar en un RetroBat real

- La ruta exacta de `genres.xml` dentro de RetroBat y los nombres de los
  géneros (Fighting, Shoot'em up, Run and gun…).
- Que RetroBat respete `CollectionSystemsAuto` editado por fuera con
  RetroBat cerrado.
- Cuántos juegos del arcade ya tienen género en sus fichas.
