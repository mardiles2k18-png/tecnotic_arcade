# Graph Report - tecnotic_arcade  (2026-12-05)

## Corpus Check
- 40 files · ~34,063 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 15 file(s) not represented in the graph (top: .ttf 5, (none) 3, .xml 3)

## Summary
- 480 nodes · 718 edges · 43 communities (29 shown, 14 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 32 edges (avg confidence: 0.83)
- Token cost: 231,247 input · 0 output

## Graph Freshness
- Built from commit: `2c89433a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Bienvenida del Modo Arcade
- Interfaz del Configurador
- Generador de recursos gráficos
- Bitácora de sesiones
- Gestor Arcade Tecnoticis 33 (diseño)
- 2026-12-01-intros-y-musica.md
- Programa del Configurador
- Funciones nativas de Windows
- Versiones recientes del Gestor
- Instrucciones para agentes
- Arranque Batocera y placa HP
- Configurador y bienvenida
- Temas y créditos
- Categorías por género
- Juegos NAOMI Capcom vs SNK
- Estados del Modo Arcade
- Registro de cambios
- Lectura de mandos
- Juegos Windows con Wine
- Historial del Gestor 33-51
- Decisiones del proyecto
- Licencias de fuentes
- PIN del Modo Arcade
- Logo de arranque
- Compilar el Configurador
- Carpeta de diseño
- Carpeta de investigación
- Carpeta de planes
- Guardar en GitHub
- Placa HP ProOne
- Encargo de Simon: el ícono nuevo de Tecnotics Arcade
- modo-arcade/LEEME.md
- Nota de memoria · Tecnotics
- Intros y música en el Gestor (propuesta para el Gestor 48)
- plan-windows-retrobat.md
- Plan: Tecnotics Arcade con Windows 10 LTSC + RetroBat
- Gestor Arcade Tecnoticis 33 Implementation Plan

## God Nodes (most connected - your core abstractions)
1. `Bienvenida` - 53 edges
2. `Ventana` - 49 edges
3. `Bitácora de sesiones` - 17 edges
4. `Nativo` - 15 edges
5. `Tecnotics Arcade` - 11 edges
6. `DialogoPin` - 10 edges
7. `tecnotic_arcade — instrucciones para los agentes` - 10 edges
8. `Convertir la música a OGG al pasarla a RetroBat` - 9 edges
9. `Encargo de Simon: el ícono nuevo de Tecnotics Arcade` - 8 edges
10. `Intros y música en el Gestor (propuesta para el Gestor 48)` - 8 edges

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

## Communities (43 total, 14 thin omitted)

### Community 0 - "Bienvenida del Modo Arcade"
Cohesion: 0.07
Nodes (3): Bienvenida, Configuracion, Registro

### Community 1 - "Interfaz del Configurador"
Cohesion: 0.09
Nodes (6): DialogoPin, Actual, Nuevo, Repetido, Ventana, AlTerminar

### Community 2 - "Generador de recursos gráficos"
Cohesion: 0.12
Nodes (15): arte_tema(), boot_logo(), con_brillo(), fondo_base(), fotograma(), logo_vertical(), main(), pegar_centrado() (+7 more)

### Community 3 - "Bitácora de sesiones"
Cohesion: 0.06
Nodes (29): 2026-11-25 — Codex, 2026-11-25 — Generador de Proyectos IA Tecnotics, 2026-11-26 — Codex, 2026-11-26 — Codex · Adaptación de temas, 2026-11-26 — Codex · Migrar RetroBat, 2026-11-26 — Codex · TeknoParrot en un disco de otro PC, 2026-11-27 — Claude · Juegos NAOMI y otros de la descarga TeknoParrot, 2026-11-28 — Claude · Gestor 46: migración que se puede retomar (+21 more)

### Community 4 - "Gestor Arcade Tecnoticis 33 (diseño)"
Cohesion: 0.20
Nodes (10): Gestor Arcade Tecnoticis 33 (diseño), Actualización desde el Gestor (auto-update con proceso auxiliar y SHA-256), Actualización desde el Gestor, Gestor Arcade Tecnoticis 33, Vista frontal del mando compartida (Mandos y TeknoParrot), Plan: tarea Actualización desde la aplicación, Plan: tarea Modo arcade, Plan: tarea Vista de mandos (Controller Studio) (+2 more)

### Community 5 - "2026-12-01-intros-y-musica.md"
Cohesion: 0.25
Nodes (7): Fase 3: RetroBat, gestor_medios.py, gestor_temas.py (patrón Temas), PanelMedios (Intros y música), retrobat.ini [SplashScreen] (EnableIntro, RandomVideo, VideoDuration), Gestor Arcade Tecnoticis, RetroBat

### Community 6 - "Programa del Configurador"
Cohesion: 0.13
Nodes (4): Programa, TecnoticsConfigurador, TecnoticsArcade, Programa

### Community 7 - "Funciones nativas de Windows"
Cohesion: 0.21
Nodes (3): Nativo, LSA_OBJECT_ATTRIBUTES, LSA_UNICODE_STRING

### Community 8 - "Versiones recientes del Gestor"
Cohesion: 0.09
Nodes (21): Gestor 47: rechazo de la raíz del disco como destino, Gestor 48: intros y música, Gestor 49: música a OGG y complemento FFmpeg, Gestor 52: categorías sin repetidos, Gestor 53: categorías sueltas y en inglés, Migrar RetroBat (Gestores 41, 45, 46, 47), Próximos pasos y pruebas pendientes en RetroBat real, Probar la migración con la biblioteca real (+13 more)

### Community 9 - "Instrucciones para agentes"
Cohesion: 0.10
Nodes (17): Al cerrar la sesión ("cerramos sesión"), Al empezar una sesión ("vamos a tecnotic_arcade"), Protocolo de cierre de sesión, Cómo hablar con el usuario, Datos técnicos, Entrega de versión: portable en dist/ y acceso en Escritorio, Equipo (roles), Gemini en el equipo (+9 more)

### Community 10 - "Arranque Batocera y placa HP"
Cohesion: 0.10
Nodes (21): 1. Vídeo de inicio, 2. Tema, 3. Logo fijo del primer instante, Al encender la máquina, Batocera enseña tres pantallas, Configuración de la placa HP ProOne 400 G2, Contenido, Instalación, Juegos de Windows: preparación automática (+13 more)

### Community 11 - "Configurador y bienvenida"
Cohesion: 0.12
Nodes (18): Pantalla de bienvenida de Tecnotics (TecnoticsArcade.cs), Configurador 1.0.0 (una sola cuenta), Compilar, Configurador Tecnotics Arcade (.exe portable), Ediciones de Windows, Ediciones de Windows (Enterprise vs Home/Pro), Pestañas, Una sola cuenta (+10 more)

### Community 12 - "Temas y créditos"
Cohesion: 0.15
Nodes (13): EmulationStation, es-theme-AluBrush, Licencia CC-BY-NC-SA, Pegasus frontend, Créditos y procedencia, Theme carbon v2.4 original readme, Estado de validación, Instalar (+5 more)

### Community 13 - "Categorías por género"
Cohesion: 0.25
Nodes (7): Colecciones de RetroBat (pelea, disparos, vertical…) desde el Gestor, Cómo funciona por dentro, Estado del Gestor, Por confirmar en un RetroBat real, Propuesta (Gestor 52), Respuesta corta, Sin juegos repetidos (una versión por juego)

### Community 14 - "Juegos NAOMI Capcom vs SNK"
Cohesion: 0.29
Nodes (6): Capcom Vs. SNK: Millennium Fight 2000 — ¿a qué sistema pertenece?, Conclusión, Cómo usarlo en el arcade, Fuentes, Los otros juegos de la misma descarga, Qué hay en la carpeta

### Community 15 - "Estados del Modo Arcade"
Cohesion: 0.29
Nodes (7): Estado, Arcade, Botones, CuentaAtras, EnWindows, Menu, Pin

### Community 16 - "Registro de cambios"
Cohesion: 0.33
Nodes (5): 1.0.0 — 2026-11-20, 1.1.0 — 2026-11-20, 1.1.1 — 2026-11-20, 1.2.0 — 2026-11-20, Registro de cambios · Tecnotics Arcade

### Community 18 - "Juegos Windows con Wine"
Cohesion: 0.73
Nodes (5): bin_runner(), log(), preparar_prefijo(), preparar_todos(), tecnotics-wine.sh script

### Community 19 - "Historial del Gestor 33-51"
Cohesion: 0.50
Nodes (4): Gestores 33 a 38 (Modo arcade, mandos, actualizador, scraper), Gestor 40: temas ZIP y retiro del scraper, Gestores 50 y 51: actualización automática, Temas adaptados con marca Tecnotics (Hypertocera, Batocer Club, DarkGames, Reload)

### Community 20 - "Decisiones del proyecto"
Cohesion: 0.50
Nodes (3): 2026-11-25 — Trabajo por turnos con memoria en el repositorio, 2026-11-28 — La migración copia archivo por archivo, Decisiones

### Community 21 - "Licencias de fuentes"
Cohesion: 0.50
Nodes (4): SIL Open Font License 1.1, Licencia OFL IBM Plex Sans, Licencia OFL Anton, Licencia OFL Barlow

### Community 22 - "PIN del Modo Arcade"
Cohesion: 0.67
Nodes (3): Configurador 1.1.0 (menú de salida y PIN obligatorio), Configurador 1.2.0 (Cambiar PIN), PIN del Modo Arcade

### Community 36 - "Encargo de Simon: el ícono nuevo de Tecnotics Arcade"
Cohesion: 0.22
Nodes (8): Cómo trabajarlo, Encargo de Simon: el ícono nuevo de Tecnotics Arcade, Límites, Material, Para qué, Qué se entrega, Qué se pide, Respuesta del proyecto

### Community 37 - "modo-arcade/LEEME.md"
Cohesion: 0.25
Nodes (7): Configurador 1.2.0, Configurador (TecnoticsArcadeConfigurador.exe), Pestaña Modo arcade, Cómo funciona (una sola cuenta), Modo Windows con combinación secreta y PIN, Parámetros, Si algo falla al arrancar

### Community 38 - "Nota de memoria · Tecnotics"
Cohesion: 0.25
Nodes (7): Datos importantes, Decisiones tomadas, Falta, Hecho, Nota de memoria · Tecnotics, Objetivo, Para el chat nuevo

### Community 39 - "Intros y música en el Gestor (propuesta para el Gestor 48)"
Cohesion: 0.25
Nodes (8): Diseñador gráfico — cómo se ve, Elegir IA, Intros y música en el Gestor (propuesta para el Gestor 48), Investigador — cómo lo maneja RetroBat, Jefe de proyecto — alcance, Programador y analista — cómo hacerlo, Qué existe hoy, Qué pidió el usuario

### Community 40 - "plan-windows-retrobat.md"
Cohesion: 0.33
Nodes (5): Fase 6: copia maestra del disco, Fase 4: controles XInput, Fase 5: modo quiosco (Shell Launcher), Fase 1: Windows mínimo, Modo arcade con una sola cuenta (Shell = TecnoticsArcade.exe)

### Community 41 - "Plan: Tecnotics Arcade con Windows 10 LTSC + RetroBat"
Cohesion: 0.33
Nodes (6): Fase 1: Windows mínimo (con internet, por última vez), Fase 2: probar los juegos de Windows, Fase 4: controles, Fase 5: modo quiosco (eliminar rastros de Windows), Fase 6: copia maestra, Plan: Tecnotics Arcade con Windows 10 LTSC + RetroBat

### Community 42 - "Gestor Arcade Tecnoticis 33 Implementation Plan"
Cohesion: 0.33
Nodes (6): 1. Nombre y versión, 2. Modo arcade, 3. Vista de mandos, 4. Actualización desde la aplicación, 5. Entrega, Gestor Arcade Tecnoticis 33 Implementation Plan

## Knowledge Gaps
- **45 isolated node(s):** `Actual`, `Nuevo`, `Repetido`, `Arcade`, `Botones` (+40 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 223 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Bienvenida` connect `Bienvenida del Modo Arcade` to `Interfaz del Configurador`, `Programa del Configurador`, `Funciones nativas de Windows`, `Estados del Modo Arcade`, `Lectura de mandos`?**
  _High betweenness centrality (0.121) - this node is a cross-community bridge._
- **What connects `Actual`, `Nuevo`, `Repetido` to the rest of the system?**
  _45 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Bienvenida del Modo Arcade` be split into smaller, more focused modules?**
  _Cohesion score 0.07322068612391193 - nodes in this community are weakly interconnected._
- **Why does `Ventana` connect `Interfaz del Configurador` to `Bienvenida del Modo Arcade`, `Programa del Configurador`?**
  _High betweenness centrality (0.082) - this node is a cross-community bridge._
- **Should `Interfaz del Configurador` be split into smaller, more focused modules?**
  _Cohesion score 0.08636363636363636 - nodes in this community are weakly interconnected._
- **Why does `RetroBat` connect `2026-12-01-intros-y-musica.md` to `Programa del Configurador`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._
- **Should `Generador de recursos gráficos` be split into smaller, more focused modules?**
  _Cohesion score 0.11724137931034483 - nodes in this community are weakly interconnected._