# Graph Report - tecnotic_arcade  (2026-12-10)

## Corpus Check
- 44 files · ~45,983 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 16 file(s) not represented in the graph (top: .ttf 5, (none) 3, .xml 3)

## Summary
- 547 nodes · 780 edges · 55 communities (33 shown, 22 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 48 edges (avg confidence: 0.86)
- Token cost: 341,061 input · 0 output

## Graph Freshness
- Built from commit: `3513b4f4`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Bienvenida del Modo Arcade
- Interfaz del Configurador
- Bitácora de sesiones
- Generador de recursos gráficos
- modo-arcade/LEEME.md
- Intros y música en el Gestor (propuesta para el Gestor 48)
- Programa del Configurador
- Configurador y bienvenida (7)
- Idea: «Juegos que fallaron…» y ocultar versiones que no arrancan
- Arranque Batocera y placa HP
- Instrucciones para agentes
- Funciones nativas de Windows
- Temas y créditos
- Encargo de Simon: el ícono nuevo de Tecnotics Arcade
- Versiones recientes del Gestor (14)
- Categorías por género
- Comunidad 16
- Juegos NAOMI Capcom vs SNK
- Estado
- Registro de cambios
- Comunidad 20
- Juegos Windows con Wine
- Comunidad 22
- Versiones recientes del Gestor (23)
- Comunidad 24
- Comunidad 25
- Configurador y bienvenida (26)
- Decisiones del proyecto
- Licencias de fuentes
- PIN del Modo Arcade
- Juegos CPS del disco D: que no se pudieron reparar (07-12-2026)
- Logo de arranque
- Compilar el Configurador
- Comunidad 36
- Comunidad 37
- Carpeta de diseño
- Carpeta de investigación
- Carpeta de planes
- Guardar en GitHub
- Placa HP ProOne
- Comunidad 44
- Comunidad 45
- Comunidad 46
- Comunidad 47
- Comunidad 48
- Comunidad 49
- Revisión del RetroBat recuperado (10-12-2026)
- Nota de memoria · Tecnotics
- Bitácora de sesiones

## God Nodes (most connected - your core abstractions)
1. `Bienvenida` - 52 edges
2. `Ventana` - 49 edges
3. `Bitácora de sesiones` - 17 edges
4. `Nativo` - 15 edges
5. `Tecnotics Arcade` - 11 edges
6. `DialogoPin` - 10 edges
7. `tecnotic_arcade — instrucciones para los agentes` - 10 edges
8. `Encargo de Simon: el ícono nuevo de Tecnotics Arcade` - 8 edges
9. `Convertir la música a OGG al pasarla a RetroBat` - 8 edges
10. `Intros y música en el Gestor (propuesta para el Gestor 48)` - 8 edges

## Surprising Connections (you probably didn't know these)
- `Configurador 1.2.0` --semantically_similar_to--> `Configurador (TecnoticsArcadeConfigurador.exe)`  [INFERRED] [semantically similar]
  docs/planes/2026-11-25-gestor-arcade-33-diseno.md → modo-arcade/LEEME.md
- `Tema discreto es-theme-oficina` --references--> `RetroBat / EmulationStation (menú objetivo)`  [EXTRACTED]
  README.md → docs/PROYECTO.md
- `Estructura de docs/diseno (GUIA, maquetas, recursos)` --conceptually_related_to--> `Equipo (roles)`  [INFERRED]
  docs/diseno/README.md → AGENTS.md
- `Una sola cuenta` --conceptually_related_to--> `Configurador 1.0.0 (una sola cuenta)`  [INFERRED]
  configurador/LEEME.md → CHANGELOG.md
- `Fase 5: modo quiosco (Shell Launcher)` --conceptually_related_to--> `Modo arcade con una sola cuenta (Shell = TecnoticsArcade.exe)`  [INFERRED]
  docs/plan-windows-retrobat.md → modo-arcade/LEEME.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Licencias OFL de tipografías de los temas** — themes_es_theme_oficina_art_fonts_ofl_ibmplexsans, themes_es_theme_tecnotics_art_fonts_ofl_anton, themes_es_theme_tecnotics_art_fonts_ofl_barlow, sil_open_font_license [EXTRACTED 1.00]
- **Problemas de permisos en discos de otro PC** — docs_bitacora_teknoparrot_permisos, docs_bitacora_gestor_71, docs_estado_gestor_permisos, docs_bitacora_gestor_70 [INFERRED 0.75]
- **Evolución de categorías de RetroBat (Gestores 52-73)** — docs_bitacora_gestor_52, docs_bitacora_gestor_53, docs_bitacora_gestor_54, docs_bitacora_gestor_68, docs_bitacora_gestor_73 [INFERRED 0.85]
- **Gestor 33: diseño, plan y componentes** — docs_planes_2026_11_25_gestor_arcade_33_diseno, docs_planes_2026_11_25_gestor_arcade_33_plan, retrobat_gestor_retrobat_pyw, retrobat_controller_studio_init [INFERRED 0.85]
- **Flujo de reparación de juegos CPS (Gestor 74)** — docs_bitacora_gestor_74, docs_bitacora_revisar_propio, docs_bitacora_gestor_piezas, docs_informes_2026_12_07_arcade_cps_sin_reparar_informe, docs_ideas_2026_12_07_juegos_que_fallaron_ocultar_versiones [INFERRED 0.85]
- **Protocolo de memoria compartida entre sesiones** — agents_inicio_de_sesion, agents_cierre_de_sesion, agents_memoria_del_proyecto [INFERRED 0.85]

## Communities (55 total, 22 thin omitted)

### Community 0 - "Bienvenida del Modo Arcade"
Cohesion: 0.07
Nodes (4): Bienvenida, Configuracion, Programa, Registro

### Community 1 - "Interfaz del Configurador"
Cohesion: 0.08
Nodes (7): DialogoPin, Actual, Nuevo, Repetido, Programa, Ventana, AlTerminar

### Community 2 - "Bitácora de sesiones"
Cohesion: 0.08
Nodes (22): Cierre de sesión Codex con Gestor 79, Cierre con el Gestor 80, Bloqueos: pruebas en el arcade pendientes, Bloqueos o dudas abiertas, En qué estamos, Estado actual, Gestor 79 publicado y ROM de CPS-I apartadas, Gestor 80 y apartado desde Diagnóstico arcade (+14 more)

### Community 3 - "Generador de recursos gráficos"
Cohesion: 0.12
Nodes (15): arte_tema(), boot_logo(), con_brillo(), fondo_base(), fotograma(), logo_vertical(), main(), pegar_centrado() (+7 more)

### Community 4 - "modo-arcade/LEEME.md"
Cohesion: 0.08
Nodes (25): Configurador 1.2.0, Configurador (TecnoticsArcadeConfigurador.exe), Fase 5: modo quiosco (Shell Launcher), Gestor Arcade Tecnoticis 33 (diseño), Actualización desde el Gestor (auto-update con proceso auxiliar y SHA-256), Actualización desde el Gestor, Gestor Arcade Tecnoticis 33, Pestaña Modo arcade (+17 more)

### Community 5 - "Intros y música en el Gestor (propuesta para el Gestor 48)"
Cohesion: 0.08
Nodes (24): Fase 6: copia maestra del disco, Fase 1: Windows mínimo (con internet, por última vez), Fase 2: probar los juegos de Windows, Fase 3: RetroBat, Fase 4: controles, Fase 5: modo quiosco (eliminar rastros de Windows), Fase 6: copia maestra, Fase 4: controles XInput (+16 more)

### Community 6 - "Programa del Configurador"
Cohesion: 0.14
Nodes (4): TecnoticsConfigurador, TecnoticsArcade, Mando, JOYINFOEX

### Community 7 - "Configurador y bienvenida (7)"
Cohesion: 0.10
Nodes (21): Pantalla de bienvenida de Tecnotics (TecnoticsArcade.cs), Configurador 1.0.0 (una sola cuenta), Compilar, Configurador Tecnotics Arcade (.exe portable), Ediciones de Windows, Ediciones de Windows (Enterprise vs Home/Pro), Pestañas, Una sola cuenta (+13 more)

### Community 8 - "Idea: «Juegos que fallaron…» y ocultar versiones que no arrancan"
Cohesion: 0.12
Nodes (19): FBNeo (fbneo_libretro), Gestor Arcade 60: Diagnóstico MAME, Gestor 61: piezas compartidas en sistemas arcade, Gestor 74: reparar juegos arcade de otra versión del emulador, gestor_piezas.py / Diagnóstico arcade, Marvel vs. Capcom (mvsc.zip, CPS2), Reparación CPS1-CPS3 del disco D:, gestor_piezas.revisar_propio / armar_propio (+11 more)

### Community 9 - "Arranque Batocera y placa HP"
Cohesion: 0.10
Nodes (21): 1. Vídeo de inicio, 2. Tema, 3. Logo fijo del primer instante, Al encender la máquina, Batocera enseña tres pantallas, Configuración de la placa HP ProOne 400 G2, Contenido, Instalación, Juegos de Windows: preparación automática (+13 more)

### Community 10 - "Instrucciones para agentes"
Cohesion: 0.11
Nodes (17): Al cerrar la sesión ("cerramos sesión"), Al empezar una sesión ("vamos a tecnotic_arcade"), Protocolo de cierre de sesión, Cómo hablar con el usuario, Datos técnicos, Entrega de versión: portable en dist/ y acceso en Escritorio, Equipo (roles), Gemini en el equipo (+9 more)

### Community 11 - "Funciones nativas de Windows"
Cohesion: 0.24
Nodes (3): Nativo, LSA_OBJECT_ATTRIBUTES, LSA_UNICODE_STRING

### Community 12 - "Temas y créditos"
Cohesion: 0.15
Nodes (13): EmulationStation, es-theme-AluBrush, Licencia CC-BY-NC-SA, Pegasus frontend, Créditos y procedencia, Theme carbon v2.4 original readme, Estado de validación, Instalar (+5 more)

### Community 13 - "Encargo de Simon: el ícono nuevo de Tecnotics Arcade"
Cohesion: 0.22
Nodes (8): Cómo trabajarlo, Encargo de Simon: el ícono nuevo de Tecnotics Arcade, Límites, Material, Para qué, Qué se entrega, Qué se pide, Respuesta del proyecto

### Community 14 - "Versiones recientes del Gestor (14)"
Cohesion: 0.25
Nodes (8): Cambios en el código (Gestor 49), Convertir la música a OGG al pasarla a RetroBat, FFmpeg como complemento opcional (m4a, aac, wma, opus), libsndfile / soundfile (conversión mp3, wav, flac a OGG), Opciones evaluadas, Prueba en este PC, Qué acepta RetroBat, Recomendación

### Community 15 - "Categorías por género"
Cohesion: 0.25
Nodes (7): Colecciones de RetroBat (pelea, disparos, vertical…) desde el Gestor, Cómo funciona por dentro, Estado del Gestor, Por confirmar en un RetroBat real, Propuesta (Gestor 52), Respuesta corta, Sin juegos repetidos (una versión por juego)

### Community 16 - "Comunidad 16"
Cohesion: 0.29
Nodes (7): Gestor 52: categorías sin repetidos, Gestor 53: categorías en el menú principal y en inglés, Gestor 54: estilos de juego en todo el Gestor, Gestor 55: Biblioteca por estilo y eliminar, Gestor 56: carpeta vs categoría, gestor_categorias.py, gestor_estilos.py (Clasificador: catver, libretro)

### Community 17 - "Juegos NAOMI Capcom vs SNK"
Cohesion: 0.29
Nodes (6): Capcom Vs. SNK: Millennium Fight 2000 — ¿a qué sistema pertenece?, Conclusión, Cómo usarlo en el arcade, Fuentes, Los otros juegos de la misma descarga, Qué hay en la carpeta

### Community 18 - "Estado"
Cohesion: 0.29
Nodes (7): Estado, Arcade, Botones, CuentaAtras, EnWindows, Menu, Pin

### Community 19 - "Registro de cambios"
Cohesion: 0.33
Nodes (5): 1.0.0 — 2026-11-20, 1.1.0 — 2026-11-20, 1.1.1 — 2026-11-20, 1.2.0 — 2026-11-20, Registro de cambios · Tecnotics Arcade

### Community 20 - "Comunidad 20"
Cohesion: 0.40
Nodes (6): Creative Studio, Gestor 66: activar tema, gráficas de categorías y sagas, Gestor 67 con las gráficas de Creative Studio, Gestor 68: categorías vacías en RetroBat, Estado: Gestor 66 temas y gráficas, Estado: Gestor 68 rutas de colección

### Community 21 - "Juegos Windows con Wine"
Cohesion: 0.73
Nodes (5): bin_runner(), log(), preparar_prefijo(), preparar_todos(), tecnotics-wine.sh script

### Community 22 - "Comunidad 22"
Cohesion: 0.40
Nodes (5): Gestor 71: permisos privados de las carpetas temporales, Gestor 72: juegos de Windows copiados completos, Estado: Gestor 71 y causa raíz de permisos, Estado: Gestor 72 publicado, gestor_permisos.heredar_permisos_en_temporales

### Community 23 - "Versiones recientes del Gestor (23)"
Cohesion: 0.50
Nodes (3): Gestor 45 y consolidación de ROMs, Gestor 46: migración que se puede retomar, Gestor 47: destino en la raíz del disco

### Community 24 - "Comunidad 24"
Cohesion: 0.67
Nodes (4): Gestor 69: administrador y RetroBat en modo arcade, Gestor 70: RetroBat como administrador en modo arcade, Estado: Gestor 70 y pantalla negra, Configurador de Modo arcade

### Community 25 - "Comunidad 25"
Cohesion: 0.67
Nodes (3): Gestor 73: categoría a mano, nombres para el scraper e informe, retrobat/gestor_fichas.py, Estado: Gestor 73 publicado

### Community 26 - "Configurador y bienvenida (26)"
Cohesion: 0.50
Nodes (4): Juegos NAOMI y otros de la descarga TeknoParrot, Street Fighter Zero 3 trabado en «Game Running», TeknoParrot, Scraper de TeknoParrot bloqueado por permisos

### Community 27 - "Decisiones del proyecto"
Cohesion: 0.50
Nodes (3): 2026-11-25 — Trabajo por turnos con memoria en el repositorio, 2026-11-28 — La migración copia archivo por archivo, Decisiones

### Community 28 - "Licencias de fuentes"
Cohesion: 0.50
Nodes (4): SIL Open Font License 1.1, Licencia OFL IBM Plex Sans, Licencia OFL Anton, Licencia OFL Barlow

### Community 29 - "PIN del Modo Arcade"
Cohesion: 0.67
Nodes (3): Configurador 1.1.0 (menú de salida y PIN obligatorio), Configurador 1.2.0 (Cambiar PIN), PIN del Modo Arcade

### Community 52 - "Revisión del RetroBat recuperado (10-12-2026)"
Cohesion: 0.29
Nodes (6): Lo que llegó bien, Lo que se perdió o llegó dañado, Pendiente, Recomendación, Reposición hecha (10-12, Claude), Revisión del RetroBat recuperado (10-12-2026)

### Community 53 - "Nota de memoria · Tecnotics"
Cohesion: 0.25
Nodes (7): Datos importantes, Decisiones tomadas, Falta, Hecho, Nota de memoria · Tecnotics, Objetivo, Para el chat nuevo

### Community 54 - "Bitácora de sesiones"
Cohesion: 0.12
Nodes (17): 2026-11-25 — Codex, 2026-11-25 — Generador de Proyectos IA Tecnotics, 2026-11-26 — Codex, 2026-11-26 — Codex · Adaptación de temas, 2026-11-26 — Codex · Migrar RetroBat, 2026-11-26 — Codex · TeknoParrot en un disco de otro PC, 2026-11-27 — Claude · Juegos NAOMI y otros de la descarga TeknoParrot, 2026-11-28 — Claude · Gestor 46: migración que se puede retomar (+9 more)

## Knowledge Gaps
- **70 isolated node(s):** `Actual`, `Nuevo`, `Repetido`, `Arcade`, `Botones` (+65 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 263 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Bienvenida` connect `Bienvenida del Modo Arcade` to `Interfaz del Configurador`, `Estado`, `Funciones nativas de Windows`, `Programa del Configurador`?**
  _High betweenness centrality (0.089) - this node is a cross-community bridge._
- **What connects `Actual`, `Nuevo`, `Repetido` to the rest of the system?**
  _70 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Bienvenida del Modo Arcade` be split into smaller, more focused modules?**
  _Cohesion score 0.0742447516641065 - nodes in this community are weakly interconnected._
- **Why does `Ventana` connect `Interfaz del Configurador` to `Bienvenida del Modo Arcade`, `Programa del Configurador`?**
  _High betweenness centrality (0.060) - this node is a cross-community bridge._
- **Should `Interfaz del Configurador` be split into smaller, more focused modules?**
  _Cohesion score 0.08065458796025717 - nodes in this community are weakly interconnected._
- **Why does `RetroBat` connect `Intros y música en el Gestor (propuesta para el Gestor 48)` to `Programa del Configurador`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Should `Bitácora de sesiones` be split into smaller, more focused modules?**
  _Cohesion score 0.07692307692307693 - nodes in this community are weakly interconnected._