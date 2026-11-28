# Decisiones

Una entrada por decisión importante. Formato:

```
## AAAA-MM-DD — Título corto
- Decisión: ...
- Por qué: ...
- Alternativas descartadas: ...
- Quién: usuario / Claude / Codex
```

## 2026-11-28 — La migración copia archivo por archivo
- Decisión: Migrar RetroBat publica cada archivo apenas termina de copiarlo. Usa un nombre `.tecnotics-parcial` mientras copia. Un error en un archivo se registra y no deshace lo demás. Un diario (`copiados.jsonl`) permite retomar sin releer lo ya copiado.
- Por qué: el modelo «todo o nada» perdió una copia de 535 GB por un solo fallo, sin decir dónde.
- Alternativas descartadas: mantener la copia atómica, que no sirve para copias de cientos de GB. Comparar solo por tamaño y fecha, que podría ocultar un archivo cambiado. El diario exige que el origen y la copia sigan iguales a lo registrado.
- Quién: usuario / Claude

## 2026-11-25 — Trabajo por turnos con memoria en el repositorio
- Decisión: Claude y Codex trabajan por turnos sobre la rama `main`; el estado
  vive en `docs/` y cada sesión termina con push a GitHub.
- Por qué: los dos agentes no comparten conversación; el repositorio es lo único común.
