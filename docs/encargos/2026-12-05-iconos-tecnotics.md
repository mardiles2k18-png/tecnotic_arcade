# Encargo de Simon: el ícono nuevo de Tecnotics Arcade

- **Para:** tecnotic_arcade · **Lo trabaja:** Codex, con el equipo de trabajo del proyecto
- **Equipo recomendado:** Codex · modelo intermedio o superior · esfuerzo medio
- **Pedido por:** Mauricio, vía Simon (Claude) · **Fecha:** 2026-12-05
- **Aprobado por Mauricio:** 2026-12-05 («has trabajar a codex y que incorpore los iconos a cada proyecto con todo el equipo de trabajo»)
- **Estado:** nuevo

## Qué se pide

Incorporar a Tecnotics Arcade su ícono nuevo de la familia Tecnotics que entregó Creative Studio
(opción A, «chip de contorno», elegida por Mauricio), para que la herramienta se reconozca en el
escritorio, la barra de tareas y sus ventanas.

- Poner el ICO del producto en los ejecutables (Gestor/configurador) y sus accesos directos. La ventana del configurador toma el ícono de su ejecutable.
- `modo-arcade/logo.png` es una referencia visual: antes de cambiar imágenes del modo Arcade, revisa qué recurso carga y no lo reemplaces a ciegas.
- Trabaja en la rama que usa el proyecto (la predeterminada en GitHub, `claude/sweet-noether-plai9b`, según `docs/ESTADO.md`).

## Para qué

Que Mauricio distinga cada herramienta Tecnotics de un vistazo, con una identidad común.

## Material

- Entrega de Creative Studio (haz `git pull` en esa carpeta antes):
  `C:\Users\Tecnotics\Proyectos\tecnotics-creative-studio\docs\encargos\entregas\2026-12-03-iconos-herramientas-tecnotics`
  o en GitHub: https://github.com/mardiles2k18-png/TECNOTICS-CREATIVE-STUDIO/tree/main/docs/encargos/entregas/2026-12-03-iconos-herramientas-tecnotics
- Archivos de esta herramienta: `ico/tecnotics-arcade.ico` (16, 24, 32, 48, 64, 128 y 256 px),
  `png/tecnotics-arcade.png` (256 px, transparente) y `svg/tecnotics-arcade.svg` (editable).
- Ficha de la herramienta y comprobaciones: `LEEME.md` de esa carpeta. Vista de toda la familia: `lamina-final.png`.

## Cómo trabajarlo

Di «equipo de trabajo» (ver `AGENTS.md`) y usa los roles del proyecto:
- **Jefe de proyecto:** toma el turno en `docs/ESTADO.md`, arma un plan corto y registra la entrada en `docs/BITACORA.md`.
- **Programador y analista:** busca dónde se usa hoy el ícono (ejecutable, ventanas, bandeja, accesos,
  instalador), hace el cambio, compila y corre las pruebas que tenga el proyecto.
- **Diseñador gráfico** (con `marca-tecnotics`): revisa que se vea bien a 16, 24 y 32 px en fondo claro y oscuro.
- Antes de cerrar, `verification-before-completion`: comprueba con evidencia (compilación, captura o lectura del recurso).

## Qué se entrega

- El ícono nuevo en todos los lugares donde la herramienta muestra su ícono, compilando sin errores.
- Una captura o comprobación de dónde se ve (guárdala en `docs/` si el proyecto acostumbra).
- «Respuesta del proyecto» completa abajo, `docs/BITACORA.md` y `docs/ESTADO.md` al día, turno libre.

## Límites

- Trabaja con las reglas y el turno de este proyecto (`AGENTS.md`). Commits con `[codex]`, `git push` al terminar.
- No cambies el dibujo del ícono: si algo se ve mal, anótalo y se le pide a Creative Studio.
- No publiques una versión nueva, instalador ni actualización sin un OK aparte de Mauricio.
- Si algo necesita una decisión de Mauricio, deja el Estado en «trancado» con la pregunta y avísale:
  `gh workflow run avisar.yml -R mardiles2k18-png/Simon_plus -f texto="<proyecto>: <pregunta>"`

## Respuesta del proyecto
<!-- Codex escribe aquí: qué cambió, dónde se ve, cómo lo verificó y qué falta.
     Después cambia "Estado" arriba a «listo» (o «trancado») y haz commit y push. -->
