# Revisión del RetroBat recuperado (10-12-2026)

Revisado por Claude. Solo lectura: no se cambió nada en el disco.

- Copia recuperada: `D:\Videos Intro y musica\RetroBat 2026` (disco ST2000LM, «ArcadeTecno»).
- 271 542 archivos, 354,7 GB. Copiada el 10-12 entre 01:08 y 04:34.
- `D:\RetroBat` es otra instalación antigua (noviembre 2025) y no sirve para reponer lo perdido.
- RetroBat se abrió hoy a las 08:31 y 08:44 desde la copia recuperada.

## Lo que llegó bien

- Programa RetroBat, 144 emuladores (incluidos `m2emulator` y `teknoparrot`), BIOS y partidas guardadas.
- Juegos de Windows: 29 carpetas en `library\windows` y sus 28 accesos `.lnk`. (Saint Seiya The Hades llegó vacía.)
- Temas «Tecnotics Reload» y «Tecnotics Hypertocera AI».
- 6 categorías: Beat'em Up (43), Fighting (278), Metal Slug (8), Street Fighter (28), The King of Fighters (19), Vertical Arcade (185).
- Datos del Gestor: `duplicados.json`, `diagnostico-arcade.json`, `ocultos-no-arrancan.json`, `sin-funcionar.json`, `categorias*.json`.
- Mandos de EmulationStation (`es_input.cfg`, 8BitDo, Xbox, PS4, DualSense, Switch).
- Fichas de juegos sanas: atomiswave, cps3, mame, megadrive, naomi, naomi2, nes, saturn, teknoparrot.

## Lo que se perdió o llegó dañado

1. **Ajustes generales de RetroBat (`es_settings.cfg`)**. Llegó dañado y RetroBat lo rehízo hoy casi vacío (201 bytes: idioma, tema y último sistema). Se perdieron el tema activo, las categorías en el menú principal, «sin marco», «no pausar», TeknoParrot a pantalla completa, Model 2 con plantillas, psxarcade, etc. `es_settings.cfg.antes-tpfs.bak` llegó vacío.
   - **Se puede recuperar**: hay 40 respaldos del Gestor en `user\tecnotics-gestor\respaldos-ajustes`. El más nuevo es `es_settings-o7hoymrx.cfg.bak` (08-12 14:23, 5 423 bytes). Le faltan los cambios posteriores: `global.nopauseonlostfocus = 1`, `teknoparrot.tp_fsmode = 1`, `model2.m2_joystick_autoconfig = template`, `psxarcade.emulator/core`.
2. **TeknoParrot**: quedan 2 de 21 perfiles en `emulators\teknoparrot\UserProfiles` (dbzenkai con ruta C:, SamuraiSpiritsSen con ruta D:\RetroBat). Los respaldos por juego (`respaldos-mandos\teknoparrot-juego-*`) llegaron como carpetas vacías. Falta la carpeta de Street Fighter Zero 3 y la de Samurai Spirits Sen está vacía. Los 20 juegos restantes tienen sus archivos.
   - Se pierden con los perfiles: rutas de cada juego, mandos XInput (Crimzon Clover), `launcher.exe` de KOF 98 UM.
3. **Fichas de juegos (`gamelist.xml`) dañadas**: cps1, cps2, fbneo, sega32x, snes y windows (esta, 0 bytes). Hay un respaldo de la de windows del 06-12 en `user\tecnotics-gestor\respaldos\20261206-201849-24dd9157\archivos\windows\gamelist.xml`. Las otras se rehacen con el scraper.
4. **Juegos ZIP dañados: 111 de 1 371** (prueba de integridad de cada ZIP):
   - mame 80 de 412 (casi todo Lucha: KOF 95–2003, Samurai Shodown, Street Fighter 2, Garou, Mortal Kombat…; además Metal Slug 2–4 y 1941).
   - cps2 9 de 59, fbneo 5 de 8, cps1 3 de 25, sega32x 2, naomi2 1 (vf4evoct), megadrive 1, `Sin funcionar` 9.
   - Lista completa: `docs/informes/2026-12-10-zip-danados-retrobat-recuperado.txt`.
5. **Sistemas vacíos que tenían juegos**: `model2` (30 juegos agregados el 08-12) y `psxarcade` (38 juegos ZiNc movidos el 08-12).
6. Faltan 3 de las 9 categorías: Shoot'em Up, Run and Gun y Mortal Kombat.
7. Algunos videos de vista previa quedaron en 0 bytes (8 archivos); no afectan al juego.

## Recomendación

- **No abrir RetroBat** desde la copia recuperada hasta reponer los ajustes: cada vez que abre puede reescribir archivos dañados.
- Orden propuesto: (1) reponer `es_settings.cfg` desde el respaldo del 08-12 y aplicar los 4 cambios posteriores; (2) reponer la ficha de Windows; (3) rehacer los perfiles de TeknoParrot con el Gestor (Emuladores → TeknoParrot → «Juegos y ajustes…» → «Corregir rutas») y reaplicar pantalla completa y mandos; (4) volver a copiar desde el origen los 111 ZIP dañados, Model 2, ZiNc y SF Zero 3; (5) scrapear de nuevo cps1, cps2, fbneo, sega32x y snes.
- Si el disco original todavía existe, conviene que un servicio de recuperación intente de nuevo solo las carpetas `roms\mame`, `roms\cps*`, `roms\model2`, `roms\psxarcade` y `emulators\teknoparrot\UserProfiles`.

## Reposición hecha (10-12, Claude)

Antes de tocar nada se copió todo lo cambiado a `user\tecnotics-gestor\respaldos\20261210-antes-reposicion`.

- **Ajustes (`es_settings.cfg`)**: repuesto desde `es_settings-o7hoymrx.cfg.bak` (08-12 14:23) más `global.nopauseonlostfocus = 1`, `teknoparrot.tp_fsmode = 1`, `model2.m2_joystick_autoconfig = template`, `psxarcade.emulator = libretro` y `psxarcade.core = mame`. Tema activo: Tecnotics Reload (el de las gráficas de categorías; RetroBat había dejado Hypertocera al rehacer el archivo). Se quitaron los 21 `teknoparrot[...].disableautocontrollers = 1`: los mandos se guardaban en los perfiles perdidos, así que ahora RetroBat configura el mando solo.
- **Fichas de juegos**: se rescataron las fichas sanas y se crearon fichas nuevas para los juegos sin ficha, con las imágenes y videos que llegaron. cps1 25 nuevas; cps2 124 rescatadas + 25 nuevas; fbneo 446 + 4; sega32x 11 + 13; snes 56 nuevas; windows 8 (respaldo 06-12) + 21 nuevas. Las de cps1 y snes no tenían nada legible (eran ceros o basura). Conviene scrapear de nuevo esos sistemas para recuperar textos.
- **TeknoParrot**: perfiles rehechos con `gestor_teknoparrot_biblioteca.elegir_ejecutable` (rama del Gestor 92) para 19 juegos, con la ruta en la carpeta recuperada. Ejecutables elegidos a mano: Blade Arcus `Game\crus.exe`, BlazBlue CS2 `game.exe`, Fighting Climax Ignition `Game\RingGame.exe`, KOF 98 UM `launcher.exe`, KOF MI `game.exe`, VT4 `VT4_RING_r.exe`. Samurai Spirits Sen quedó sin perfil: su carpeta solo trae `Backup\game.exe`.
- Verificado: los 28 archivos repuestos se leen como XML válido. **No se abrió RetroBat ni se probó ningún juego.**

## Pendiente

- Reponer los 111 ZIP dañados, Model 2 y ZiNc. Los paquetes originales están en `D:\Videos Intro y musica\colecciones 2026`: `cp-system-1-2-3-full-pack.exe`, `FBNeo-Mega-Pack.exe`, `sega-model-2-mega-pack.exe`, `mame\`, `Neo Geo Completo\`, `Street Fighter Zero 3 (2014) [Taito NESiCAxLive] [TP].zip`, entre otros. Son autoextraíbles: abrirlos con 7-Zip (instalado), sin ejecutarlos.
- Mauricio: abrir RetroBat y revisar tema, categorías, juegos de Windows y TeknoParrot con mando.
- Si se mueve la carpeta RetroBat a otra ruta, usar en el Gestor «Corregir rutas» de TeknoParrot.
