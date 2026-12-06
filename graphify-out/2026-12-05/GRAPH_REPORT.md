# Graph Report - tecnotic_arcade  (2026-12-03)

## Corpus Check
- Corpus is ~32,064 words - fits in a single context window. You may not need a graph.

## Summary
- 463 nodes · 703 edges · 36 communities (22 shown, 14 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 32 edges (avg confidence: 0.83)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Bienvenida del Modo Arcade
- Interfaz del Configurador
- Estados del Modo Arcade
- Lectura de mandos
- Programa del Configurador
- Funciones nativas de Windows
- Generador de recursos gráficos
- Arranque Batocera y placa HP
- Configurador y bienvenida
- Temas y créditos
- Categorías por género
- Juegos NAOMI Capcom vs SNK
- Registro de cambios
- Juegos Windows con Wine
- Decisiones del proyecto
- Logo de arranque
- Compilar el Configurador
- Carpeta de diseño
- Carpeta de investigación
- Bitácora de sesiones
- Carpeta de planes
- Guardar en GitHub
- Placa HP ProOne
- Configurador y Gestor 33
- Plan Windows + RetroBat
- Versiones recientes del Gestor
- Instrucciones para agentes
- Historial del Gestor 33-51
- Licencias de fuentes
- PIN del Modo Arcade

## God Nodes (most connected - your core abstractions)
1. `Bienvenida` - 53 edges
2. `Ventana` - 49 edges
3. `Bitácora de sesiones` - 17 edges
4. `Nativo` - 15 edges
5. `Tecnotics Arcade` - 11 edges
6. `DialogoPin` - 10 edges
7. `tecnotic_arcade — instrucciones para los agentes` - 10 edges
8. `Convertir la música a OGG al pasarla a RetroBat` - 9 edges
9. `Intros y música en el Gestor (propuesta para el Gestor 48)` - 8 edges
10. `Configuracion` - 7 edges

## Surprising Connections (you probably didn't know these)
- `Configurador 1.2.0` --semantically_similar_to--> `Configurador (TecnoticsArcadeConfigurador.exe)`  [INFERRED] [semantically similar]
  docs/planes/2026-11-25-gestor-arcade-33-diseno.md → modo-arcade/LEEME.md
- `Tema discreto es-theme-oficina` --references--> `RetroBat / EmulationStation (menú objetivo)`  [EXTRACTED]
  README.md → docs/PROYECTO.md
- `Una sola cuenta` --conceptually_related_to--> `Configurador 1.0.0 (una sola cuenta)`  [INFERRED]
  configurador/LEEME.md → CHANGELOG.md
- `Estructura de docs/diseno (GUIA, maquetas, recursos)` --conceptually_related_to--> `Equipo (roles)`  [INFERRED]
  docs/diseno/README.md → AGENTS.md
- `Configurador Tecnotics Arcade (.exe portable)` --references--> `Pantalla de bienvenida de Tecnotics (TecnoticsArcade.cs)`  [EXTRACTED]
  configurador/LEEME.md → CHANGELOG.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Licencias OFL de tipografías de los temas** — themes_es_theme_oficina_art_fonts_ofl_ibmplexsans, themes_es_theme_tecnotics_art_fonts_ofl_anton, themes_es_theme_tecnotics_art_fonts_ofl_barlow, sil_open_font_license [EXTRACTED 1.00]
- **Gestor 33: diseño, plan y componentes** — docs_planes_2026_11_25_gestor_arcade_33_diseno, docs_planes_2026_11_25_gestor_arcade_33_plan, retrobat_gestor_retrobat_pyw, retrobat_controller_studio_init [INFERRED 0.85]
- **Funciones de Configurar RetroBat del Gestor (intros, música OGG, categorías)** — docs_bitacora_gestor_48_intros_musica, docs_bitacora_gestor_49_musica_ogg, docs_bitacora_gestor_52_categorias, docs_bitacora_gestor_53_menu_principal [INFERRED 0.85]
- **Protocolo de memoria compartida entre sesiones** — agents_inicio_de_sesion, agents_cierre_de_sesion, agents_memoria_del_proyecto, docs_decisiones_turnos_memoria_repo [INFERRED 0.85]

## Communities (36 total, 14 thin omitted)

### Community 0 - "Bienvenida del Modo Arcade"
Cohesion: 0.07
Nodes (3): Bienvenida, Configuracion, Registro

### Community 1 - "Interfaz del Configurador"
Cohesion: 0.09
Nodes (6): DialogoPin, Ventana, AlTerminar, Actual, Nuevo, Repetido

### Community 15 - "Estados del Modo Arcade"
Cohesion: 0.29
Nodes (7): Estado, Arcade, Botones, CuentaAtras, EnWindows, Menu, Pin

### Community 6 - "Programa del Configurador"
Cohesion: 0.13
Nodes (4): Programa, Programa, TecnoticsConfigurador, TecnoticsArcade

### Community 7 - "Funciones nativas de Windows"
Cohesion: 0.21
Nodes (3): Nativo, LSA_OBJECT_ATTRIBUTES, LSA_UNICODE_STRING

### Community 2 - "Generador de recursos gráficos"
Cohesion: 0.12
Nodes (15): arte_tema(), boot_logo(), con_brillo(), fondo_base(), fotograma(), logo_vertical(), main(), pegar_centrado() (+7 more)

### Community 10 - "Arranque Batocera y placa HP"
Cohesion: 0.10
Nodes (21): 1. Vídeo de inicio, 2. Tema, 3. Logo fijo del primer instante, Al encender la máquina, Batocera enseña tres pantallas, Configuración de la placa HP ProOne 400 G2, Contenido, Instalación, Juegos de Windows: preparación automática (+13 more)

### Community 11 - "Configurador y bienvenida"
Cohesion: 0.12
Nodes (18): Compilar, Ediciones de Windows, Pestañas, Una sola cuenta, Pantalla de bienvenida de Tecnotics (TecnoticsArcade.cs), Ediciones de Windows (Enterprise vs Home/Pro), TeknoParrot: permisos en disco de otro PC, Juegos NAOMI y TeknoParrot (estado) (+10 more)

### Community 12 - "Temas y créditos"
Cohesion: 0.15
Nodes (13): Créditos y procedencia, Estado de validación, Instalar, Logo, Sistemas nuevos (versión 0.3), Tema Tecnotics basado en AluBrush, Uso, Theme carbon v2.4 original readme (+5 more)

### Community 13 - "Categorías por género"
Cohesion: 0.25
Nodes (7): Colecciones de RetroBat (pelea, disparos, vertical…) desde el Gestor, Cómo funciona por dentro, Estado del Gestor, Por confirmar en un RetroBat real, Propuesta (Gestor 52), Respuesta corta, Sin juegos repetidos (una versión por juego)

### Community 14 - "Juegos NAOMI Capcom vs SNK"
Cohesion: 0.29
Nodes (6): Capcom Vs. SNK: Millennium Fight 2000 — ¿a qué sistema pertenece?, Conclusión, Cómo usarlo en el arcade, Fuentes, Los otros juegos de la misma descarga, Qué hay en la carpeta

### Community 16 - "Registro de cambios"
Cohesion: 0.33
Nodes (5): 1.0.0 — 2026-11-20, 1.1.0 — 2026-11-20, 1.1.1 — 2026-11-20, 1.2.0 — 2026-11-20, Registro de cambios · Tecnotics Arcade

### Community 18 - "Juegos Windows con Wine"
Cohesion: 0.73
Nodes (5): bin_runner(), log(), preparar_prefijo(), preparar_todos(), tecnotics-wine.sh script

### Community 20 - "Decisiones del proyecto"
Cohesion: 0.50
Nodes (3): 2026-11-25 — Trabajo por turnos con memoria en el repositorio, 2026-11-28 — La migración copia archivo por archivo, Decisiones

### Community 3 - "Bitácora de sesiones"
Cohesion: 0.06
Nodes (29): 2026-11-25 — Codex, 2026-11-25 — Generador de Proyectos IA Tecnotics, 2026-11-26 — Codex, 2026-11-26 — Codex · Adaptación de temas, 2026-11-26 — Codex · Migrar RetroBat, 2026-11-26 — Codex · TeknoParrot en un disco de otro PC, 2026-11-27 — Claude · Juegos NAOMI y otros de la descarga TeknoParrot, 2026-11-28 — Claude · Gestor 46: migración que se puede retomar (+21 more)

### Community 4 - "Configurador y Gestor 33"
Cohesion: 0.08
Nodes (25): Actualización desde el Gestor, Gestor Arcade Tecnoticis 33, 1. Nombre y versión, 2. Modo arcade, 3. Vista de mandos, 4. Actualización desde la aplicación, 5. Entrega, Gestor Arcade Tecnoticis 33 Implementation Plan (+17 more)

### Community 5 - "Plan Windows + RetroBat"
Cohesion: 0.08
Nodes (24): Fase 1: Windows mínimo (con internet, por última vez), Fase 2: probar los juegos de Windows, Fase 3: RetroBat, Fase 4: controles, Fase 5: modo quiosco (eliminar rastros de Windows), Fase 6: copia maestra, Plan: Tecnotics Arcade con Windows 10 LTSC + RetroBat, Diseñador gráfico — cómo se ve (+16 more)

### Community 8 - "Versiones recientes del Gestor"
Cohesion: 0.09
Nodes (21): Cambios en el código (Gestor 49), Convertir la música a OGG al pasarla a RetroBat, Opciones evaluadas, Prueba en este PC, Qué acepta RetroBat, Recomendación, Gestor 47: rechazo de la raíz del disco como destino, Gestor 48: intros y música (+13 more)

### Community 9 - "Instrucciones para agentes"
Cohesion: 0.10
Nodes (17): Al cerrar la sesión ("cerramos sesión"), Al empezar una sesión ("vamos a tecnotic_arcade"), Cómo hablar con el usuario, Datos técnicos, Equipo (roles), Gemini en el equipo, graphify, Memoria del proyecto (+9 more)

### Community 19 - "Historial del Gestor 33-51"
Cohesion: 0.50
Nodes (4): Gestores 33 a 38 (Modo arcade, mandos, actualizador, scraper), Gestor 40: temas ZIP y retiro del scraper, Gestores 50 y 51: actualización automática, Temas adaptados con marca Tecnotics (Hypertocera, Batocer Club, DarkGames, Reload)

### Community 21 - "Licencias de fuentes"
Cohesion: 0.50
Nodes (4): SIL Open Font License 1.1, Licencia OFL IBM Plex Sans, Licencia OFL Anton, Licencia OFL Barlow

### Community 22 - "PIN del Modo Arcade"
Cohesion: 0.67
Nodes (3): PIN del Modo Arcade, Configurador 1.1.0 (menú de salida y PIN obligatorio), Configurador 1.2.0 (Cambiar PIN)

## Knowledge Gaps
- **45 isolated node(s):** `Actual`, `Nuevo`, `Repetido`, `Arcade`, `Botones` (+40 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 208 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Bienvenida` connect `Bienvenida del Modo Arcade` to `Interfaz del Configurador`, `Programa del Configurador`, `Funciones nativas de Windows`, `Estados del Modo Arcade`, `Lectura de mandos`?**
  _High betweenness centrality (0.130) - this node is a cross-community bridge._
- **What connects `Actual`, `Nuevo`, `Repetido` to the rest of the system?**
  _45 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Bienvenida del Modo Arcade` be split into smaller, more focused modules?**
  _Cohesion score 0.07322068612391193 - nodes in this community are weakly interconnected._
- **Why does `Ventana` connect `Interfaz del Configurador` to `Bienvenida del Modo Arcade`, `Programa del Configurador`?**
  _High betweenness centrality (0.088) - this node is a cross-community bridge._
- **Should `Interfaz del Configurador` be split into smaller, more focused modules?**
  _Cohesion score 0.08636363636363636 - nodes in this community are weakly interconnected._
- **Why does `RetroBat` connect `Plan Windows + RetroBat` to `Programa del Configurador`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._
- **Should `Programa del Configurador` be split into smaller, more focused modules?**
  _Cohesion score 0.12648221343873517 - nodes in this community are weakly interconnected._