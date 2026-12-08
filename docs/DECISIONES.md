# Decisiones

Una entrada por decisión importante. Formato:

```
## AAAA-MM-DD — Título corto
- Decisión: ...
- Por qué: ...
- Alternativas descartadas: ...
- Quién: usuario / Claude / Codex
```

## 2026-12-07 — Categorías a mano y nombre del archivo para el scraper
- Decisión: las categorías elegidas a mano se guardan en `user/tecnotics-gestor/categorias-manuales.json` y mandan sobre lo que deduce el Gestor; el estilo principal también se escribe como `<genre>` en la ficha. «Corregir nombre…» renombra el archivo del juego (el texto que busca el scraper) y actualiza la ficha, las colecciones y las elecciones; en sistemas arcade solo cambia el nombre visible. Las categorías activas se reescriben solas al pulsar Actualizar en la Biblioteca si cambió una huella de juegos, fichas y elecciones.
- Por qué: un nuevo scrapeo puede sobrescribir el género, y las colecciones de RetroBat son listas fijas que no ven los juegos agregados después de guardarlas. En arcade el nombre del archivo es el código de la ROM.
- Alternativas descartadas: cambiar solo el `<name>` (el scraper sigue buscando por el archivo); reescribir las categorías siempre (lento con miles de juegos).
- Quién: Mauricio pidió las funciones; Claude decidió cómo.

## 2026-11-28 — La migración copia archivo por archivo
- Decisión: Migrar RetroBat publica cada archivo apenas termina de copiarlo. Usa un nombre `.tecnotics-parcial` mientras copia. Un error en un archivo se registra y no deshace lo demás. Un diario (`copiados.jsonl`) permite retomar sin releer lo ya copiado.
- Por qué: el modelo «todo o nada» perdió una copia de 535 GB por un solo fallo, sin decir dónde.
- Alternativas descartadas: mantener la copia atómica, que no sirve para copias de cientos de GB. Comparar solo por tamaño y fecha, que podría ocultar un archivo cambiado. El diario exige que el origen y la copia sigan iguales a lo registrado.
- Quién: usuario / Claude

## 2026-11-25 — Trabajo por turnos con memoria en el repositorio
- Decisión: Claude y Codex trabajan por turnos sobre la rama `main`; el estado
  vive en `docs/` y cada sesión termina con push a GitHub.
- Por qué: los dos agentes no comparten conversación; el repositorio es lo único común.
