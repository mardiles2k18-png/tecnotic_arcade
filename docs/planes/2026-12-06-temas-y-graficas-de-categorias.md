# Plan: temas y gráficas de las categorías (Gestor 66)

**Pedido de Mauricio (06-12):** en el Gestor 65, «Configurar RetroBat».
**Jefe de proyecto:** Claude. **Estado:** esperando visto bueno de Mauricio.

## Qué se quiere

1. Que las categorías del menú principal (Beat'em Up, Fighting, Shoot'em Up, Vertical
   Arcade, Run and Gun) se vean con logo y fondo propios en el tema, y no en blanco.
2. Poder **activar un tema** desde el Gestor, sin abrir RetroBat.
3. Categorías nuevas **por saga**: Street Fighter, Mortal Kombat, The King of Fighters y
   Metal Slug.
4. Un estilo gráfico «extraordinario» de arcade para cada una de las 9 categorías.

## Reparto del equipo

| Rol | Tarea | Entrega |
|---|---|---|
| Investigador | Cómo nombra RetroBat el tema de una colección y qué archivos usa cada tema por sistema (logo, fondo, tamaños). | `docs/investigacion/2026-12-06-graficas-de-colecciones-en-temas.md` |
| Programador | Botón «Activar tema». Revisión y «Agregar gráficas…» por categoría. Categorías por saga. Pruebas. | Gestor 66 (código en `claude/temas-categorias`) |
| Diseño gráfico | **Se deriva a Creative Studio.** Logo y fondo de las 9 categorías, en el formato que diga el informe. Arte original o con licencia libre. | Encargo en `TECNOTICS-CREATIVE-STUDIO/docs/encargos/` |
| Jefe de proyecto | Plan, encargo, entrega del portable, bitácora y estado. | Este archivo, `docs/ESTADO.md` |

## Cambios en el Gestor

### A. Temas → «Activar tema»
- Botón nuevo junto a «Exportar ZIP…». Se habilita al elegir un tema que no esté activo.
- Exige RetroBat cerrado (al salir, RetroBat reescribe sus ajustes).
- Cambia `ThemeSet` en `es_settings.cfg`, dejando copia de respaldo en
  `user/tecnotics-gestor/respaldos-ajustes` (el mismo respaldo que ya usan las categorías).
- La lista se actualiza y muestra el nuevo «Activo».

### B. Categorías → gráficas en el tema
- Columna nueva «Gráficas en el tema»: «Sí», «Faltan» o «—» (si la categoría no está activa).
  Revisa el tema activo con la receta del investigador.
- Según el informe del investigador, RetroBat busca las gráficas de una colección por su
  nombre exacto (con espacios y apóstrofo): basta copiar imágenes, no hace falta XML.
  Cada tema las guarda en carpetas distintas (Carbon: `art/logos/collections/`,
  `art/background/`; Reload: `art/logos/`, `art/background classic/`…). El Gestor reconoce
  esas dos formas.
- Botón «Agregar gráficas…» para la categoría elegida. Tres orígenes, en este orden:
  1. **Las del propio tema**: Carbon y Reload ya traen logo y fondo para las colecciones
     automáticas de RetroBat (lucha, beat'em up, shoot'em up, run and gun, vertical). El
     Gestor las copia con el nombre de nuestra categoría. Resultado inmediato.
  2. **Paquete Tecnotics** que viene dentro del Gestor (las gráficas de Creative Studio,
     cuando las entregue). Para las sagas, mientras tanto, el Gestor genera un logo y un
     fondo sencillos con la marca Tecnotics y el nombre, para que nunca quede en blanco.
  3. **Imágenes propias**: Mauricio elige un logo y un fondo, y el Gestor los copia con el
     nombre y la carpeta que exige el tema.
- Caso (a): al guardar categorías nuevas, si al tema le faltan gráficas, el Gestor pregunta
  «¿Agregar las gráficas al tema?».
- Caso (b): categoría ya activa sin gráficas → aparece «Faltan» y se usa el botón.
- Nunca reemplaza una gráfica que ya trae el tema sin preguntar; lo reemplazado queda en
  `user/tecnotics-gestor/respaldos-temas`.

### C. Categorías por saga
- Cuatro categorías especiales nuevas, como Vertical Arcade y Run and Gun:
  Street Fighter, Mortal Kombat, The King of Fighters y Metal Slug.
- Un juego entra si su nombre (sin región ni versión) contiene el nombre de la saga, en
  cualquier sistema. Ejemplos: «Street Fighter Alpha 3», «Super Street Fighter II Turbo»,
  «Ultimate Mortal Kombat 3», «The King of Fighters '98», «Metal Slug X».
  Se excluyen cruces de otra saga (por ejemplo, «Marvel vs. Capcom» no entra en Street Fighter).
- Sigue valiendo la regla de una sola versión por juego (prefiere arcade, Mundo o USA).

## Pruebas
- Activar tema: con RetroBat cerrado cambia `ThemeSet` y deja respaldo; con RetroBat abierto
  avisa y no toca nada; un tema que no existe da error.
- Gráficas: detecta si faltan, las copia con el nombre correcto (incluidos espacios y
  apóstrofos, como «Beat'em Up»), no pisa lo existente sin respaldo.
- Sagas: los nombres de ejemplo entran en su saga y los cruces quedan fuera.
- Prueba de ventana: el botón «Activar tema» y la columna nueva aparecen y responden.

## Entrega
Portable 66 en `dist/`, acceso «Gestor Arcade Tecnoticis 66» en el Escritorio, retiro del
acceso 65, bitácora y estado. La prueba visual final en el arcade queda para Mauricio
(el disco E: con RetroBat se desconectó durante el análisis).
