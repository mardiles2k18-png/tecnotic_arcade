# Familia de íconos Tecnotics

Entrega de Creative Studio del 3 de diciembre de 2026, opción A aprobada por Mauricio.
Los archivos se conservan sin modificar. Cada ICO contiene siete tamaños: 16, 24, 32, 48, 64, 128 y 256 px.

| Herramienta | Archivos verificados | Recurso actual y dónde debe verse |
|---|---|---|
| Drive Medic | [SVG](svg/drive-medic.svg) · [PNG](png/drive-medic.png) · [ICO](ico/drive-medic.ico) | `src/TecnoticsDriveMedic.App/Assets/tecnotics-drive-medic.ico` se usa en el ejecutable y en las ventanas. El actualizador apunta el acceso directo al ícono del ejecutable. |
| Tecnotics Dock | [SVG](svg/tecnotics-dock.svg) · [PNG](png/tecnotics-dock.png) · [ICO](ico/tecnotics-dock.ico) | `assets/app.ico` es el ícono del ejecutable y se incluye como recurso. Revisar bandeja, accesos e instalador al integrar. |
| Tecnotics Arcade | [SVG](svg/tecnotics-arcade.svg) · [PNG](png/tecnotics-arcade.png) · [ICO](ico/tecnotics-arcade.ico) | `modo-arcade/logo.png` es una referencia visual. El configurador toma el ícono de su ejecutable para la ventana. Usar el ICO del producto en el ejecutable y su acceso, y revisar qué recurso carga el modo Arcade antes de sustituir imágenes. |
| Generador de Proyectos IA Tecnotics | [SVG](svg/generador-proyectos-ia-tecnotics.svg) · [PNG](png/generador-proyectos-ia-tecnotics.png) · [ICO](ico/generador-proyectos-ia-tecnotics.ico) | `assets/app/generador.ico` se pasa al empaquetador del ejecutable. El acceso directo toma el ícono de ese ejecutable. |
| Tecnotics Creative Studio | [SVG](svg/tecnotics-creative-studio.svg) · [PNG](png/tecnotics-creative-studio.png) · [ICO](ico/tecnotics-creative-studio.ico) | `src/Tecnotics.Studio/Assets/tecnotics.ico` se usa en el ejecutable y en la ventana de campaña. Revisar el acceso y cualquier instalador al integrar. |
| Tecnotics Media Organizer | [SVG](svg/tecnotics-media-organizer.svg) · [PNG](png/tecnotics-media-organizer.png) · [ICO](ico/tecnotics-media-organizer.ico) | El proyecto de escritorio tiene el campo `ApplicationIcon` vacío. Incorporar el ICO para el ejecutable y confirmar cómo asignarlo a la ventana y los accesos. |
| Tecnotics PC Display | [SVG](svg/tecnotics-pc-display.svg) · [PNG](png/tecnotics-pc-display.png) · [ICO](ico/tecnotics-pc-display.ico) | `src/Turing.App/Assets/tecnotics.ico` se usa en el ejecutable y se incluye como recurso para la bandeja. Revisar el acceso y cualquier instalador al integrar. |
| Simon | [SVG](svg/simon.svg) · [PNG](png/simon.png) · [ICO](ico/simon.ico) | Biblioteca y posibles accesos web. El ICO sirve para un eventual acceso de Windows. Tecnotics Platform debe confirmar qué archivo y tamaños necesita la Biblioteca. |

