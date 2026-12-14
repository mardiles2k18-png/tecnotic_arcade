# Bitácora de sesiones

Lo más reciente va arriba. Formato:

```
## AAAA-MM-DD — Claude | Codex
- Hecho: ...
- Pendiente: ...
- Notas para el otro agente: ...
```

## 2026-12-14 — Claude · Gestor 94: pantalla de juegos ordenada y opciones de máquina arcade
- Pedido de Mauricio: la pantalla «Configurar RetroBat → Pantalla de juegos» no se entendía; quería que el juego siempre quede adelante, pantalla completa también para juegos de Windows y un menú restringido que no deje abrir el emulador con combinaciones de botones (le pasa con MAME).
- Hecho: `retrobat/gestor_arcade_bloqueo.py` y la pestaña rehecha en dos columnas (Imagen · Pantalla completa · Máquina arcade). La casilla «Pausar…» se reemplazó por «Mantener el juego siempre adelante»: `global.nopauseonlostfocus=1`, `[RetroBat] DisableWindowsInterface=2` y el ayudante `user/tecnotics-gestor/juego-al-frente.ps1` que RetroBat abre con un `AppLauncherN` libre. «Juegos de Windows a pantalla completa» usa el mismo ayudante (quita el borde y estira la ventana; RetroBat no tiene esa opción). «Menú restringido»: `[EmulationStation] InterfaceMode=1`, `global.disable_controlcenter=1`, `DisableWindowsInterface=3` y `user/inputmapping/controller_hotkeys.yml` + `retroarch_controller_hotkeys.yml` con solo Hotkey + Start (salir). Al quitarlo se devuelven los archivos de atajos que hubiera.
- Fuentes revisadas: código de RetroBat emulatorLauncher (`Libretro.Controllers.cs`, `Mame64.Controllers.cs`, `Program.cs`, `Hotkeys.cs`), `system/resources/inputmapping/controller_hotkeys.yml` y la wiki `retrobat.ini`.
- Verificado: 5 pruebas nuevas, suite 363 sin fallos (4 omitidas); el ayudante se probó en este PC con un juego falso: lo dejó en 1280×720 sin borde y devolvió el juego al frente al taparlo otra ventana. Captura de la pestaña revisada en pantalla 1280×720. No hay RetroBat en este PC (D: no conectado): falta probar con RetroBat real.
- Límite: con MAME independiente (mame64) RetroBat reescribe en cada partida Hotkey + Botón 1 = menú de MAME y no deja quitarlo; el Gestor lo avisa. Con MAME de RetroArch (lo normal) queda bloqueado. Juegos de Steam/Epic no los ve el ayudante (no son hijos de RetroBat).
- Código en `claude/gestor-94` (f717814), publicado con un avance directo a `codex/gestor-arcade-33`. GitHub compiló y pasó la autoprueba del portable; huella SHA-256 comprobada, portable en `dist/` y acceso «Gestor Arcade Tecnoticis 94» en el Escritorio (retirado el de la 93). Encargo de revisión de seguridad dejado en `tecnotics-security/docs/encargos/2026-12-14-gestor-arcade-94.md` (sin subir a ese repositorio).
- Pendiente: que Mauricio active las tres casillas con RetroBat cerrado y pruebe un juego de MAME, uno de Windows y uno de TeknoParrot.
- Cierre: turno libre.

## 2026-12-13 — Gemini · Acceso directo del Gestor 93 en el Escritorio
- Hecho: se comprobó que la última publicación en GitHub y en `dist/` es el **Gestor Arcade Tecnoticis 93** (`dist/Gestor-Arcade-Tecnoticis-93.exe`, SHA-256 verificado contra `Gestor-Arcade-Tecnoticis-93.exe.sha256.txt`) y se creó el acceso directo `C:\Users\Tecnotics\Desktop\Gestor Arcade Tecnoticis 93.lnk` apuntando a ese ejecutable (no había accesos anteriores del Gestor en el Escritorio ni en el Escritorio público).
- Verificado: comprobación de destino existente, carpeta de trabajo (`dist/`) y ausencia de accesos anteriores en el Escritorio. No se abrió el ejecutable portable porque requiere elevación de administrador.
- Pendiente: las pruebas de Mauricio pendientes desde la sesión del 10-12 (tomar referencia en el RetroBat nuevo, reponer ZIP dañados y Model 2/ZiNc).
- Cierre: turno libre.

## 2026-12-10 — Claude · Gestor 93: pestaña «Juegos probados»
- Pedido de Mauricio: va a armar un RetroBat nuevo con el Gestor y quiere ver los juegos que antes funcionaban, para saber al agregar una categoría si ya tiene los mismos jugables o más.
- Hecho: `retrobat/gestor_probados.py` + `gestor_probados_ui.py`, pestaña «Juegos probados» después de Biblioteca. «Tomar referencia de otro RetroBat…» lee la carpeta antigua (juegos visibles, también en subcarpetas; resultados de `diagnostico-arcade.json`, aunque el archivo haya cambiado; copias ocultas del mismo juego; categorías de las colecciones y recalculadas con el clasificador del Gestor) y la guarda en `user/tecnotics-gestor/referencia-juegos.json` del RetroBat actual. Compara por categoría o sistema: sigue jugable, por probar, falta, ya no arranca o jugable nuevo, con resumen e informe CSV. Arcade se reconoce por el nombre del ZIP en cualquier sistema; consolas por título sin región dentro del sistema.
- Referencia del RetroBat recuperado: 1 667 juegos, 403 jugables (Fighting 152, Shoot'em Up 91, Vertical Arcade 85, Beat'em Up 42, Run and Gun 30, Street Fighter 26, KOF 18, Metal Slug 7, Mortal Kombat 4). `custom-Beat'em Up.cfg` llegó con el contenido de una imagen; el clasificador suple esa categoría.
- Verificado: 5 pruebas nuevas, suite 371 sin fallos (4 omitidas); pestaña revisada con capturas sobre un RetroBat nuevo de prueba. GitHub compiló la 93 (la primera compilación falló porque la autoprueba del portable no conocía la pestaña; corregido en `3061963`). Huella comprobada, portable en `dist/` y acceso «Gestor Arcade Tecnoticis 93» en el Escritorio (retirado el de la 92). No se abrió el portable aquí (pide permiso de administrador).
- La 93 incluye la 92 (eliminar juegos de TeknoParrot), que estaba sin publicar.
- Pendiente: que Mauricio, en el RetroBat nuevo, pulse «Tomar referencia de otro RetroBat…» y elija `D:\Videos Intro y musica\RetroBat 2026`.
- Consulta de Mauricio (SSD o disco mecánico): para arcade y cartuchos la jugabilidad es igual; cambian la carga del menú, los videos de vista previa y la apertura de juegos. En los juegos de Windows, TeknoParrot y los de CD/DVD sí puede haber cargas largas y tirones. El disco actual (ST2000LM007, 5 400 rpm) es lento y frágil en un arcade. Recomendado: SSD de 1 TB, o al menos el programa, los emuladores, Windows y TeknoParrot en SSD.
- Cierre: turno libre.

## 2026-12-10 — Claude · Revisión y reposición del RetroBat recuperado
- Mauricio perdió el disco de trabajo. La copia recuperada está en `D:\Videos Intro y musica\RetroBat 2026` (271 542 archivos, 354,7 GB). `D:\RetroBat` es una instalación vieja de 2025.
- Revisión: llegaron bien el programa, los emuladores, las BIOS, los juegos de Windows, los temas, 6 de 9 categorías y los datos del Gestor. Se perdieron `es_settings.cfg` (RetroBat lo rehízo con 201 bytes al abrirse hoy), 19 de 21 perfiles de TeknoParrot, 6 `gamelist.xml`, `roms\model2` y `roms\psxarcade`. Además hay 111 ZIP dañados de 1 371. Informe: `docs/informes/2026-12-10-revision-retrobat-recuperado.md`.
- Repuesto (con respaldo previo en `user	ecnotics-gestor
espaldos61210-antes-reposicion`): ajustes desde el respaldo del Gestor del 08-12 más los 5 cambios posteriores, 6 fichas de juegos rescatadas y completadas, y 19 perfiles de TeknoParrot. Los 28 archivos se leen como XML válido. No se abrió RetroBat.
- Hallazgo: `es_log.1.txt` del 09-12 muestra que esa instalación ya corría desde `C:\RetroBat` y que cps1, cps2, fbneo y sega32x ya tenían la ficha dañada antes de perder el disco.
- Pendiente: reponer los ZIP dañados, Model 2 y ZiNc desde `D:\Videos Intro y musica\colecciones 2026` (con 7-Zip, sin ejecutar los .exe); Mauricio debe probar RetroBat; scrapear de nuevo cps1 y snes.
- Cierre: turno libre.

## 2026-12-09 — Codex · Gestor 92: eliminar juegos de TeknoParrot
- Hecho: se integró la entrega de Creative Studio. «Eliminar del sistema…» confirma la ruta y el tamaño, borra los archivos del juego seleccionado y retira su entrada del menú. Street Fighter Zero 3 sigue instalado.
- Verificado: confirmación y cancelación en la ventana, borrado en una biblioteca temporal, 366 pruebas ejecutadas (4 omitidas, sin fallos) y arranque del portable. El acceso «Gestor Arcade Tecnoticis 92» del Escritorio apunta al ejecutable en `dist/`.
- Pendiente: publicar el portable oficial en GitHub y comprobar la actualización desde la versión 91 en otro entorno. El aviso de publicación sigue programado.
- Notas para el otro agente: código en `codex/eliminar-juego-teknoparrot` (68adb11). El portable compilado es local. Turno libre. El mapa de código se actualizó en la rama del Gestor. La actualización semántica de documentos quedó pendiente porque Graphify no encontró una clave de proveedor configurada.

## 2026-12-09 — Claude · Gestor 91: juegos de TeknoParrot, ajustes y probador
- Pedido de Mauricio: ver sus juegos de TeknoParrot, su configuración (pantalla completa, qué ejecutable usa) y un probador como el de los otros arcades. No existía: solo había el panel para agregar juegos.
- Hecho: `retrobat/gestor_teknoparrot_biblioteca.py` + `gestor_teknoparrot_juegos_ui.py`, botón «Juegos y ajustes…» en Emuladores → TeknoParrot. Perfil y ejecutable con las reglas de `TeknoParrot.generator.cs`; pantalla por juego (`teknoparrot["<carpeta>"].tp_fsmode`); cambiar `GamePath` o cualquier ajuste del perfil; «Corregir rutas»; probador que lanza `emulatorLauncher`, espera una ventana estable 8 s y lee `emulatorLauncher.log`; resultados en `diagnostico-arcade.json`, así «Ocultar los que no arrancan» sirve también para TeknoParrot (ahora acepta carpetas). 8 pruebas nuevas; suite 365 sin fallos.
- Error mío al empezar: trabajé en E: (otro disco). Mauricio avisó que el de todos los días es D:\RetroBat. En E: se restauraron los 2 perfiles cambiados y se quitaron los resultados guardados.
- Hallazgo: D: se llamaba E: hasta el 09-12 en la madrugada y los 21 `UserProfiles` tenían `GamePath` con E:. En el otro disco RetroBat 8.4 fallaba con «Unable to find game executable» por eso. Corregidas las 21 rutas en D: con respaldo.
- Prueba en D:: 13 jugables; no arrancan Blade Arcus y SF Zero 3 (ya conocidos); 6 «sin confirmar» (Battle Fantasia, BlazBlue CS2, Chaos Breaker, Gryzor, KOF 98 UM, SF III 3rd Strike): abren su ventana y se cierran al segundo. En Battle Fantasia no cambia permitiendo el primer plano y el perfil solo difiere en la letra de la ruta; la sesión anterior sí abría. Causa sin confirmar.
- Publicado: commit `c9b4fa9` en `codex/gestor-arcade-33`; GitHub compiló la 91 (verde), huella comprobada, acceso «Gestor Arcade Tecnoticis 91» en el Escritorio (retirado el de la 90). No se abrió el portable aquí (pide permiso de administrador).
- Pendiente: que Mauricio abra los 6 «sin confirmar» desde el menú; si abren, ajustar el probador (falso negativo); si no, investigar el cierre.
- Próximo propuesto: revisar en todo D:\RetroBat otras rutas guardadas con E: (accesos de Windows, categorías) tras el cambio de letra; agregar `psxarcade` a `SISTEMAS_ARCADE`; «Probar lista» en NAOMI, Atomiswave y MAME.
- Cierre: turno libre. Código del Gestor en `codex/gestor-arcade-33` (y `claude/gestor-91`, carpeta `.worktrees/gestor-teknoparrot`). Mapa del código actualizado con `graphify update .`; la parte semántica no se ejecutó.

## 2026-12-09 — Claude · TeknoParrot: pantalla completa, mandos y juegos que no abren
- Mauricio: los juegos de TeknoParrot no salían a pantalla completa, algunos no respondían al mando y otros no abrían.
- Pantalla: `TeknoParrot.generator.cs` de RetroBat deja en ventana los juegos cuyo GameProfile viene «Windowed», salvo que exista `tp_fsmode`. Hecho en E: `teknoparrot.tp_fsmode = 1` en `es_settings.cfg` (respaldo `es_settings.cfg.antes-tpfs.bak`). Probado lanzando los 21 con `emulatorLauncher` (la opción también se puede pasar como `-tp_fsmode 1` por línea de comandos): todos los que arrancan quedan a pantalla completa. Varios usan pantalla completa exclusiva a su resolución (BattleFantasia 1280x768, KOF MI y Daemon Bride 640x480): `GetSystemMetrics` cambia a esa medida.
- King of Fighters 98 UM: el perfil tenía `GamePath` = `game.inf` (existe, así que RetroBat no lo corrige) y su GameProfile no trae `ExecutableName`. Puesto `launcher.exe`; ya arranca.
- Crimzon Clover: era el único perfil en DirectInput con el mando genérico antiguo (`Gamepad`, GUID 6da371e0…). Pasado a XInput dispositivo 0 con palanca izquierda, A disparo, B fijar, X bomba, Back moneda y Start (respaldo `UserProfiles\CrimzonClover.xml.antes-xinput.bak`). Los demás ya estaban en XInput 0 con jugador 1 completo.
- No arrancan: Blade Arcus («Unsupported CRC»: copia del juego no admitida por este TeknoParrot 1.0.0.2352), Chaos Breaker (queda `game.exe` vivo sin ventana) y Street Fighter Zero 3 (OpenParrotLoader sin `game.exe`); los dos últimos fallan también en ventana. Respaldo de todos los perfiles antes de los cambios: `user\tecnotics-gestor\teknoparrot-userprofiles-antes-pantalla`.
- Gestor 90: casilla «Abrir los juegos de TeknoParrot a pantalla completa» en Configurar RetroBat → Pantalla de juegos (`gestor_pantalla_juegos.aplicar(..., teknoparrot_completa=)`; quita también los `tp_fsmode` por juego). 1 prueba nueva; suite 349 sin fallos nuevos (los 10 de FFmpeg). Commit `c4f8965`. GitHub compiló la 90 (verde), huella comprobada, el portable abre, lee `teknoparrot_completa: True` en E: y acceso «Gestor Arcade Tecnoticis 90» en el Escritorio (retirado el de la 89).
- Pendiente: que Mauricio pruebe los mandos juego por juego; decidir si se actualiza TeknoParrot o se consiguen versiones admitidas de Blade Arcus, Chaos Breaker y Street Fighter Zero 3.
- Cierre: turno libre. Se actualizó el mapa del código (`graphify update .`); la parte semántica de `/graphify --update` no se ejecutó (solo cambiaron bitácora y estado).

## 2026-12-08 — Claude · ZiNc no aparecía en el menú
- Mauricio copió 38 juegos ZiNc (Sony ZN: Tekken, Street Fighter EX, Soul Edge…) en `roms\zinc`, pero RetroBat no tiene un sistema `zinc`: esos juegos van en `psxarcade` («PSX Arcade»).
- Hecho (solo en E:): se movió todo (zips, `gamelist.xml`, `images`, `videos`) a `roms\psxarcade`, que estaba vacía, y se borró `roms\zinc`. El emulador por defecto (`arcadeduck`) y `zinc` no están instalados, así que en `es_settings.cfg` quedó `psxarcade.emulator = libretro` y `psxarcade.core = mame` (respaldo `es_settings.cfg.antes-psxarcade.bak`). Probado con capturas: Tekken y Street Fighter EX arrancan.
- Pendiente (Gestor, menor): `gestor_categorias.SISTEMAS_ARCADE` tiene `zinc` pero no `psxarcade`.

## 2026-12-08 — Claude · Gestor 89: mandos de Sega Model 2
- Mauricio: el mando no respondía en los juegos de Model 2; además prefiere moverse con la palanca izquierda.
- Causa: con el 8BitDo Ultimate 2C (XInput, también listado en DirectInput) la configuración automática de RetroBat escribía el mando número 2 en `CFG/<juego>.input`; m2emulator, con XInput activo, lo tiene como 1.
- Hecho: `retrobat/gestor_mandos_model2.py` + pestaña Mandos → «Sega Model 2». Activa `model2.m2_joystick_autoconfig = template` (plantillas de RetroBat, mando 1 y 2) y, con «palanca izquierda», cambia cruceta (`02 03 00 01`) por palanca (`06 07 04 05`) en vf2, fvipers, doa, lastbrnx y schamp; originales en `user/tecnotics-gestor/model2-plantillas-originales`. 3 pruebas nuevas. Aplicado en E: y Mauricio confirmó que juega Virtua Fighter 2 con la palanca. Commit `662c88d`. GitHub compiló la 89 (verde), huella comprobada, el portable abre y acceso «Gestor Arcade Tecnoticis 89» en el Escritorio (retirado el de la 88).
- Nota: en `es_settings.cfg` de E: quedó también `model2.m2_forcep1index = 1` de la prueba; con plantillas no se usa.

## 2026-12-08 — Claude · Sega Model 2: faltaba un archivo de DirectX
- Mauricio agregó Sega Model 2 (30 juegos) y al lanzar salía «no se encontró d3dx9_42.dll» (`emulator_multicpu.exe`).
- Causa: el emulador Model 2 necesita los componentes antiguos de DirectX 9 (junio 2010); Windows trae solo algunos (`D3DX9_43`).
- Hecho: se instaló con el `DXSETUP.exe` oficial de Microsoft (firma válida) que ya estaba en `library\windows\Ultimate Marvel vs. Capcom 3\_CommonRedist\DirectX\Jun2010` (`/silent`, código 0). Ahora hay `D3DX9_40`–`43` en System32 y SysWOW64. Daytona USA abre y se ve (captura).
- En otros PC ya lo cubre el Gestor: Configurar RetroBat → Complementos de Windows → «Instalar complementos…» baja el mismo `directx_Jun2010_redist.exe` de Microsoft y corre `DXSETUP /silent` (`gestor_juegos_windows.py`). No hace falta cambio.
## 2026-12-08 — Claude · Juegos que quedaban en pausa al abrir
- Mauricio: cada juego lanzado desde RetroBat quedaba en negro y en pausa.
- Causa: RetroArch pausa el juego cuando su ventana pierde el foco (`pause_nonactive`), y una ventana del Explorador abierta («music») se lo quitaba. RetroBat reescribe ese valor en cada juego según la opción `nopauseonlostfocus` (código de `LibRetro.Generator.cs`), así que editar `retroarch.cfg` no basta.
- Hecho (solo en este PC, E:\RetroBat): `<string name="global.nopauseonlostfocus" value="1" />` en `es_settings.cfg` (respaldo `es_settings.cfg.antes-pausa.bak`). Probado lanzando `fhawk` y pasando el foco al Explorador: `pause_nonactive = "false"` y el juego siguió corriendo.
- Gestor 88: casilla «Pausar el juego cuando otra ventana pasa delante» en Configurar RetroBat → Pantalla de juegos (`gestor_pantalla_juegos.aplicar(..., pausar=)`; quita también los `*.nopauseonlostfocus` por sistema). 1 prueba nueva; suite 345 sin fallos nuevos (los 10 de FFmpeg de siempre). Probado sobre copia de `es_settings.cfg` de E:. Commit `c416c2c`. GitHub compiló la 88 (verde), huella comprobada, el portable abre y acceso «Gestor Arcade Tecnoticis 88» en el Escritorio (retirado el de la 87).

## 2026-12-08 — Claude · Gestor 87: ocultar del menú los que no arrancan
- Mauricio: que RetroBat muestre solo los jugables, para que sus hijos no entren a juegos que no abren; en todos los sistemas.
- Hecho: `retrobat/gestor_ocultar_no_arrancan.py` y dos botones en Diagnóstico arcade. Marca `hidden` en cada `gamelist.xml` según las pruebas guardadas, `ShowHiddenGames=false`, registro en `user/tecnotics-gestor/ocultos-no-arrancan.json`; si luego arranca, vuelve al menú; no toca lo ocultado por duplicados. 3 pruebas nuevas. En E: (solo lectura) afectaría a 18 de CPS-2; CPS-3 tiene 4 jugables y ningún fallo; los otros sistemas aún no tienen pruebas. Fallo local de categorías solo por RetroBat abierto. Commit `2430705`. GitHub compiló la 87 (verde), huella comprobada y acceso «Gestor Arcade Tecnoticis 87» en el Escritorio.

## 2026-12-08 — Claude · Gestor 86: principales que necesitan los jugables
- Mauricio: en CPS-2 tiene 42 «Jugable» y 18 «No arranca», y «Apartar los que no arrancan» no movía los 18.
- Causa: los 18 son las versiones principales (1944, armwar, sfa, vsav, xmvsf…) de versiones Phoenix que sí son jugables y toman archivos de ellas. El Gestor hacía bien en dejarlas, pero la ventana las seguía mostrando como «No arranca».
- Hecho: estado «Necesario para un jugable» (`piezas_de_jugables` en `gestor_diagnostico_ui.py`), con el nombre de la versión que lo usa; «Apartar…» lo excluye. En `apartar_no_arrancan`, si el principal y todas sus versiones fallan, salen juntos. 2 pruebas nuevas; suite completa sin fallos nuevos (los 10 de FFmpeg de siempre; una de respaldos falló una vez por tiempo y pasó 3 de 3 sola). Commit `61704dd`. GitHub compiló la 86 (verde), huella comprobada y acceso «Gestor Arcade Tecnoticis 86» en el Escritorio.

## 2026-12-08 — Claude · Gestor 85: Colección arcade
- Pedido de Mauricio: ver por sistema arcade cuántos juegos oficiales existen, cuáles tiene y cuáles faltan, con categorías; solo juegos oficiales jugables.
- Hecho: `retrobat/gestor_coleccion_arcade.py` (cálculo e informe) y `gestor_coleccion_ui.py` (ventana), botón «Colección arcade…» en Biblioteca. Placa por `sourcefile` del -listxml de MAME (se guarda un índice propio en `complementos/coleccion`); FBNeo usa su DAT; categorías de catver.ini. Excluye bootleg, hack, prototipo, demo y lo que no es juego de salón; el «preliminary» de MAME solo aplica al sistema MAME. Archivos fuera de la lista se explican (por ejemplo `bbros.zip` en CPS-1 es de la placa Mitchell; `xtrmhnt2.zip` en NAOMI es de Atomiswave).
- Números reales en E: (MAME 0.289): CPS-1 35 juegos (tienes 24), CPS-2 39 (tienes 32), CPS-3 6 (tienes 4), Neo Geo 144 (0), NAOMI 149 (38), NAOMI 2 23 (3), Atomiswave 28 (16), MAME 3289 (372), FBNeo 2564 (5).
- Verificado: 3 pruebas nuevas; la ventana abre con E:. Una prueba de temas falló solo porque RetroBat estaba abierto en este PC (no corrige categorías con RetroBat abierto, como corresponde). Commit `145e7c8`. GitHub compiló y probó la 85 sin RetroBat abierto (todo en verde), huella comprobada y acceso «Gestor Arcade Tecnoticis 85» en el Escritorio.

## 2026-12-08 — Claude · Gestor 84: marco decorativo e imagen estirada
- Mauricio logró jugar JoJo's Venture (consiguió la versión arcade) y pidió quitar el marco decorativo para todos los sistemas y que los juegos llenen la pantalla.
- Hecho: `retrobat/gestor_pantalla_juegos.py` y la sub-pestaña «Pantalla de juegos» en Configurar RetroBat. Casillas «Mostrar el marco decorativo» (`global.bezel=none`) y «Estirar la imagen» (`global.ratio=full`). Se quitan las elecciones por sistema o juego que mandarían sobre el global. RetroBat cerrado y respaldo de `es_settings.cfg`.
- Verificado: pruebas nuevas (`test_gestor_pantalla_juegos.py`), la sub-pestaña lee bien E: (con marco, forma original). Commit `47ac94e`. GitHub publicó la 84 (huella comprobada) y quedó el acceso «Gestor Arcade Tecnoticis 84» en el Escritorio. Falta que Mauricio guarde y lo vea en RetroBat.

## 2026-12-07 — Claude · Gestor 83: FBNeo con nombre desconocido
- Mauricio vio que «JoJo's Venture (US) [CP3000U0G - CAP-JJK0A0] [N.A.].zip» salía «Jugable», pero en RetroBat mostraba «Romset is unknown» en pantalla blanca.
- Causa: FBNeo reconoce el juego por el nombre del archivo; si no lo conoce, muestra el aviso y RetroArch sigue corriendo con código 0. Ahora `interpretar_nucleo` exige «Romset name» y «Driver successfully started».
- Ese ZIP no es una ROM arcade: es el CD de instalación de CPS-3 (.img/.ccd/.sub) con escaneos. No se puede reparar; hay que conseguir `jojou.zip` (y su versión principal `jojo.zip`).
- Hecho: `identificar_set` y `pista_nombre` en `gestor_piezas.py` (reconoce el juego por los CRC del ZIP o explica el CD y sugiere la versión), botón «Corregir nombre del archivo…» (`renombrar_set`, conserva ficha y colecciones). Las pruebas guardadas por la 82 se repiten (`VERSION_PRUEBAS = 2`).
- Verificado: CPS-3 real en E:: JoJo = No arranca; redearth, sfiii2 y sfiii3 = Jugable. 334 pruebas (fallan solo las 10 de música por el FFmpeg local). Commit `75b98aa`. GitHub publicó la 83 (huella comprobada) y quedó el acceso «Gestor Arcade Tecnoticis 83» en el Escritorio.

## 2026-12-07 — Claude · Gestor 82: Diagnóstico arcade con prueba real
- Pedido de Mauricio: «Revisar lista» en CPS-1 solo decía «Archivos verificados». Quiere saber si cada juego abre, ver aparte los que no, repararlos si se puede y, si no, moverlos a `roms/Sin funcionar/<sistema>` con un informe TXT, y que quede registro en el RetroBat.
- Hecho: `diagnosticar_sistema` en `gestor_diagnostico_mame.py` abre cada juego con el núcleo que RetroBat usa para su sistema (FBNeo en CPS/Neo Geo, Flycast en NAOMI/Atomiswave, MAME) y lee el registro de RetroArch (`interpretar_nucleo`). Estados «Jugable», «No arranca» y «Sin comprobar», con vistas y conteos. «Apartar los que no arrancan…» (`apartar_no_arrancan` en `gestor_sin_funcionar.py`) mueve los archivos, protege los que otros juegos usan como piezas y escribe `Juegos que no arrancan.txt`. Registros: `user/tecnotics-gestor/diagnostico-arcade.json` (las pruebas se recuperan al abrir, también en otro PC) y `sin-funcionar.json`.
- Verificado: prueba real en E: con 1941, sf2 y willow de CPS-1 = Jugable; un ZIP de 1941 recortado = No arranca con los chips que faltan. Pruebas automáticas nuevas para la ventana, el apartado y el informe. Commit `8ee4a98`. GitHub publicó la 82 (huella comprobada) y quedó el acceso «Gestor Arcade Tecnoticis 82» en el Escritorio.
- Pendiente: probar NAOMI y Atomiswave (Flycast) con juegos reales; la lectura de su registro es genérica.

## 2026-12-07 — Claude · Gestor 81: duplicados que siguen al disco
- Pedido de Mauricio: las marcas de duplicados hechas en otro PC no se veían en este y los juegos repetidos seguían en RetroBat. Quiere doble clic para dejar una copia y una lista «Fuera del sistema» con opción de volver a ingresar.
- Hecho: módulo `retrobat/gestor_duplicados_registro.py`. Las decisiones se guardan en `user/tecnotics-gestor/duplicados.json` dentro del RetroBat (rutas relativas, historial con equipo y fecha). Doble clic oculta las otras copias del grupo en sus `gamelist.xml` (los archivos no se mueven) y fija `ShowHiddenGames=false`. Vista nueva «Fuera del sistema por selección» con «Volver a ingresar». Las marcas locales de versiones anteriores se pasan al registro al abrir; lo ya oculto en los gamelist cuenta como fuera.
- Verificado: GitHub compiló y publicó la 81 (huella comprobada), acceso «Gestor Arcade Tecnoticis 81» en el Escritorio. 13 pruebas de duplicados (una nueva simula doble clic, otro PC y reingreso). Las 10 de música fallan como siempre por el FFmpeg local. Commit `49d59a3` en `codex/gestor-arcade-33` y `claude/duplicados-retrobat`.
- Pendiente: las marcas hechas en el otro PC con el Gestor 80 quedaron en las preferencias de ese PC; se recuperan solas si se abre la ventana de duplicados con la 81 en ese PC.

## 2026-12-07 — Codex · Cierre con el Gestor 80
- Entregado: el botón de apartado está en Diagnóstico arcade y el cuadro de resultados reserva espacio para sus botones. Pasaron las pruebas del Gestor, se publicó la 80 y quedó verificada la actualización desde la 79 y su acceso del Escritorio.
- Para retomar: usar el Gestor 80 para verificar el apartado desde la lista real de MAME. Ace Driver tiene una pieza de dispositivo faltante y Rival Schools tiene dos archivos faltantes de su propio ZIP. La revisión de las capturas no movió estos juegos.
- Turno libre. El código está en `codex/gestor-arcade-33` y el portable oficial en `dist/`.

## 2026-12-07 — Codex · Gestor 80 muestra el botón de apartado en Diagnóstico arcade
- Hecho: se añadió «Apartar juegos sin funcionar» a la lista de diagnóstico. Revisa solo los juegos seleccionados y confirma su nombre antes de moverlos. La barra de botones del resultado mantiene su altura.
- Verificado: pruebas de selección, diseño del cuadro y reparación. GitHub publicó desde `1b082cd`; se probó la actualización de 79 a 80 y el acceso quedó en el Escritorio. No se movieron los ZIP de las capturas.

## 2026-12-07 — Codex · Cierre de sesión
- Entregado: Gestor 79 publicado, con acceso en el Escritorio y actualización verificada desde la 77. Incluye las listas «Pendientes» y «Decididos» y la opción «Apartar juegos sin funcionar».
- Verificado: se conservaron intactos los ZIP de Mega Twins, Nemo y Warriors of Fate en `D:/RetroBat/roms/Sin funcionar/cps1`, junto a su CSV. El inventario activo de CPS-I quedó con 25 archivos.
- Para retomar: comprobar el menú de RetroBat en D: y seguir con CPS2 y CPS3. Las ramas de código y memoria quedaron respaldadas en GitHub. El turno queda libre.

## 2026-12-07 — Codex · Gestor 79 aparta juegos que siguen incompletos
- Hecho: se movieron Mega Twins, Nemo y Warriors of Fate fuera del sistema CPS-I activo de D:, a `roms/Sin funcionar/cps1`. El CSV de esa carpeta identifica nombres, faltantes y rutas. Se verificó que no se detectaron juegos del sistema dependientes de esos ZIP y que sus huellas no cambiaron.
- Verificado: 25 archivos quedan en el inventario activo de CPS-I. La 79 se publicó desde `1e2a601`, pasó la verificación de GitHub Actions y se probó la actualización desde la 77 en un entorno aislado. Quedó el acceso de la 79 en el Escritorio.

## 2026-12-07 — Codex · Pendientes y Decididos del Gestor 78
- Hecho: marcar una copia mueve su grupo a «Decididos» y conserva la elección tras volver a buscar. Si se quitan todas las marcas, el grupo vuelve a «Pendientes». Aplicar la selección sigue siendo una acción aparte.
- Verificado: pruebas de persistencia en la ventana, importación de marcas previas de MAME, edición y vuelta a pendientes. Siguen válidas las 21 rutas marcadas en D:. Se compiló un portable local del commit `d6d12e6`.
- Pendiente: GitHub mantiene la compilación oficial en cola (`47899748338`). Una vez publicada, verificar el actualizador desde la 77 y sustituir el acceso del Escritorio.

## 2026-12-07 — Codex · Gestor 77 aplica solo el grupo seleccionado
- El intento de aplicar CrossFire en la 76 se detuvo por un archivo de Sonic 3D Blast que pertenecía a otro grupo marcado. Se limitó la operación al grupo activo y se protegieron discos con varias piezas y carpetas de juegos.
- Verificado: los archivos de CrossFire de Mega Drive y NES y las piezas de Sonic siguen en D:. Pasaron las pruebas del cambio y GitHub publicó el portable de `e219db8`. El primer intento de actualización rechazó una descarga cuya huella no coincidía. La descarga directa y el reintento con el actualizador de la 76 coincidieron con el SHA-256 oficial. Quedó el acceso de la 77 en el Escritorio.

## 2026-12-07 — Codex · Gestor 76 aplica la selección de duplicados arcade
- Hecho: «Aplicar selección» guarda la visibilidad del grupo activo de MAME en las fichas de RetroBat. Las copias ocultas siguen en disco y marcar todas permite mostrarlas otra vez.
- Verificado: aplicación y reversión en una copia aislada de 1941 de MAME y CPS-I, compilación y arranque en GitHub Actions, actualización de 75 a 76 con el actualizador de la 75 y acceso del Escritorio a la 76. Publicación en `92adb48`.

## 2026-12-07 — Codex · Publicación del Gestor 75
- Publicado el Gestor 75 con la revisión de dependencias para duplicados arcade. GitHub Actions compiló y probó el portable desde el commit `53ff1c1`.
- Verificado: el actualizador de la 74 detectó y descargó la 75 desde GitHub en una carpeta aislada, validó su SHA-256 y migró el acceso de prueba. El acceso del Escritorio de este PC apunta al portable 75 en `dist/`.
- Pendiente: revisar las recomendaciones de las copias reales de 1941 con los catálogos correspondientes.

## 2026-12-07 — Codex · Validación en la máquina arcade
- Verificado por Mauricio: RetroBat abre desde la bienvenida, el PIN permite volver al escritorio de Windows y las categorías muestran sus juegos, logos y fondos.
- Pendiente: recuperar los 17 juegos de CPS1 a CPS3 sin una versión jugable y completar la información de los juegos de Windows identificados en el informe del Gestor.

## 2026-12-07 — Claude · Gestor 74: juegos arcade de otra versión del emulador
- Hecho: Marvel vs. Capcom (`D:\RetroBat\roms\cps2\mvsc.zip`) daba en FBNeo «one of your romsets is missing files for THIS VERSION»: le faltaban `mvsc.key` y el `mvce.04a` correcto (CRC 436c5a4e). Es un set de una versión anterior. Las piezas correctas estaban en `roms\mame\Lucha\mvsc.zip` (merged). El diagnóstico arcade solo revisaba piezas compartidas y daba estos juegos por completos. Ahora `gestor_piezas.revisar_propio` agrega la pieza «el propio juego» cuando al ZIP le faltan chips del catálogo, y `armar_propio` lo rehace con chips verificados de otros archivos, conserva el resto y deja un respaldo en `user\tecnotics-gestor\respaldos-piezas`. Si no hay chips, el informe explica que es un set de otra versión. Commit 491b9a3 en `codex/gestor-arcade-33` (también `claude/gestor-74`), release `retrobat-manager-preview-74-491b9a3`, portable en `dist/` con la huella verificada y el acceso 74 en el Escritorio.
- Verificado: 319 pruebas pasaron y se omitieron 4 (3 nuevas). En D: se repararon las 10 versiones de mvsc. RetroArch con `fbneo_libretro.dll` abrió mvsc y mvscu: «No missing files, proceeding» e «Initialized driver».
- Después, con el OK de Mauricio, se repararon todos los de CPS1 a CPS3 del disco D:. Ahora funcionan 25 de 28 en CPS1, 42 de 228 en CPS2 y 3 de 5 en CPS3. Se probaron en FBNeo sf2, ffight, 19xx y msh, y arrancan. A 127 de los restantes solo les falta la llave `.key`, que no está en ningún archivo del disco. 123 archivos tienen otra versión del mismo juego que funciona, y 17 juegos no tienen ninguna versión jugable. Detalle en `docs/informes/2026-12-07-arcade-cps-sin-reparar.md`.
- Pendiente: conseguir los sets actuales de esos 17 juegos. Idea: que el Gestor oculte en RetroBat las versiones que no arrancan cuando existe otra que sí.
- Notas para el otro agente: para probar FBNeo a mano, lanza RetroArch desde PowerShell con rutas de Windows; desde Git Bash la ruta del ZIP se pierde («No romset found at .\mvsc»).

## 2026-12-07 — Claude · Gestor 73: categoría a mano, nombres para el scraper e informe
- Hecho: con el disco `D:\RetroBat` (de otro PC, conectado con adaptador) Mauricio vio juegos de Windows sin categoría y Metal Slug XX fuera de «Metal Slug». Causa: las colecciones del Gestor solo se escribían al guardar en Categorías, así que los juegos agregados después no entraban. En la Biblioteca se agregaron: «Asignar categoría…», que muestra una lista para marcar las categorías a mano (varias a la vez, con oferta de activar las apagadas); la reescritura automática de las categorías activas al pulsar Actualizar si cambió la huella; «Corregir nombre…», que propone un nombre limpio y renombra también el archivo; e «Informe de juegos sin información…», con un CSV y un HTML que indican qué falta, la razón probable y el nombre sugerido. Código en `retrobat/gestor_fichas.py`. Commits 32f7fdd y 5d6da4c en `codex/gestor-arcade-33` (también `claude/gestor-73`), release `retrobat-manager-preview-73-5d6da4c`, portable en `dist/` con la huella verificada y el acceso 73 en el Escritorio (se retiró el del 72).
- Verificado: 316 pruebas pasaron y se omitieron 4 (14 nuevas en `test_gestor_fichas.py`). En `D:\RetroBat` la puesta al día agregó 11 juegos de Windows a sus categorías: Metal Slug XX entró en Metal Slug y Run and Gun. Las ventanas nuevas se abrieron en una prueba con Tk. El informe de Windows tiene 17 juegos y quedó en `D:\RetroBat\user\tecnotics-gestor\informes` y en `docs/informes/2026-12-07-juegos-windows-sin-informacion.*`. «DiscContentPC» es Mortal Kombat Komplete Edition (abre `MKKE.exe`).
- Pendiente: que Mauricio corrija los nombres (DiscContentPC → Mortal Kombat Komplete Edition y los que el informe sugiere), asigne a mano las categorías que falten y vuelva a scrapear en RetroBat. Luego, generar de nuevo el informe y dejar el encargo a Creative Studio con los juegos que sigan sin información. No se abrió el portable 73 porque pide administrador.
- Notas para el otro agente: los accesos de `D:\RetroBat\roms\windows` apuntan a `C:\RetroBat\library\windows\…`, que no existe en este PC. `destinos_accesos_windows(..., solo_existentes=False)` los lee igual para el informe. El workflow del portable no se dispara si solo cambia `test_gestor_version.py`: usar `gh workflow run`.

## 2026-12-06 — Claude · Gestor 72: juegos de Windows copiados completos
- Hecho: «Cargar sistemas» copia la carpeta completa de cada juego de Windows a `library\windows` cuando el juego está fuera de RetroBat, y deja el acceso en `roms\windows`. Los juegos con acceso pero sin copia se marcan para copiarlos, y su acceso se corrige. Se agregaron 3 pruebas con accesos reales. Commit 63e9c7e, release `retrobat-manager-preview-72-63e9c7e`, con el portable en `dist/` y el acceso en el Escritorio.
- Pendiente: copiar los 8 juegos desde el disco D: original. Migrar RetroBat aún no copia el juego de un `.lnk` (solo avisa). Confirmar en el arcade.
- Notas para el otro agente: las carpetas de juegos no van directo en `roms\windows` porque RetroBat acepta `.exe` como juego y listaría cada ejecutable suelto.

## 2026-12-06 — Claude · Gestor 71: permisos privados de las carpetas temporales
- Hecho: los juegos de Windows no abrían porque sus `.lnk` solo eran legibles por administradores. Python crea las carpetas temporales con un DACL privado y el Gestor movía los archivos desde ahí. Ahora las carpetas temporales heredan los permisos, y el Gestor repara una vez los permisos de toda la instalación. Commit 05c690d, release `retrobat-manager-preview-71-05c690d`, con el portable en `dist/` y el acceso en el Escritorio.
- Pendiente: que Mauricio abra el Gestor 71 con el disco conectado (pide administrador) y deje terminar «Reparando permisos de RetroBat…». Después, revisar que `E:\RetroBat\roms\windows\*.lnk` se lean y que los juegos abran. Reinstalar Modo arcade con el 71 en el arcade.
- Notas para el otro agente: cualquier archivo nuevo que se publique desde una carpeta temporal debe usar el módulo `tempfile` ya parcheado (lo hace `gestor_core` al importarse). Sin elevar, no se pudo probar `icacls /reset` en E:.

## 2026-12-06 — Claude · Gestor 70: RetroBat como administrador en el modo arcade
- Hecho: con el 69, el arcade quedaba en negro tras la bienvenida. El modo arcade ahora abre y cierra RetroBat como administrador con dos tareas de Windows, sin aviso de UAC. Commit 9882cfc, release `retrobat-manager-preview-70-9882cfc`, con el portable en `dist/` y el acceso en el Escritorio (se retiró el del 69).
- Pendiente: en el arcade, reinstalar Modo arcade con el Gestor 70 (casilla de administrador marcada) y reiniciar. Si sigue en negro, leer `%TEMP%\TecnoticsArcade-registro.txt` y `emulationstation/.emulationstation/es_log.txt`, y probar a desmarcar «Abrir también RetroBat en modo arcade».
- Notas para el otro agente: no se pudo probar en este PC la tarea con privilegios más altos lanzada desde una cuenta sin elevar.

## 2026-12-06 — Claude · Gestor 69: administrador y RetroBat en modo arcade
- Hecho: el portable pide siempre permiso de administrador. El Configurador de Modo arcade pone RetroBat en su modo arcade oficial (`DisableWindowsInterface=3` y `NoExitMenu=1`) y, si se marca la opción, en modo quiosco. Guarda los valores anteriores y los restaura al desactivar. Se probó la escritura del ini con la API de Windows. Commit 5838b53, release `retrobat-manager-preview-69-5838b53`, con el portable en `dist/` y el acceso en el Escritorio (se retiró el del 68).
- Pendiente: probarlo en el arcade. Reinstalar Modo arcade con la casilla marcada y comprobar que Ctrl+Alt+F12 y el PIN siguen funcionando con RetroBat bloqueando las teclas.
- Notas para el otro agente: si la versión de RetroBat del arcade no trae `DisableWindowsInterface` (ver `system/resources/retrobat_template.ini`), el valor se ignora sin dar error.

## 2026-12-06 — Claude · Gestor 68: categorías vacías en RetroBat
- Hecho: Mauricio mostró en el arcade las categorías del Gestor 66 sin juegos. En el código de RetroBat, una colección personalizada busca cada línea en un mapa de rutas exactas, sensible al texto. RetroBat arma la ruta con el `<path>` de es_systems (`~/../roms/x`, normalizado como texto) y escribe sus colecciones relativas a la raíz (`./roms/x/juego`). El Gestor escribía `ruta.resolve().as_posix()`: absoluta y con accesos y mayúsculas resueltos. Ahora usa `Juego.linea`, calculada con `_base_retrobat`, y `rutas_antiguas` hace que «Revisar juegos» vuelva a guardar las categorías del Gestor con rutas viejas.
- Verificado: 273 pruebas pasaron y se omitieron 5. Hay pruebas nuevas de rutas y de la corrección automática desde la ventana. Se publicó el 68 en GitHub Actions; la huella SHA-256 coincide, el portable abre con el título 68 y su acceso quedó en el Escritorio en lugar del 67.
- Pendiente: confirmar en el arcade que las categorías muestran juegos. Si siguen vacías, mirar en `es_log.txt` las líneas «Couldn't find game referenced at '…'» y comparar con las rutas que muestra RetroBat.

## 2026-12-06 — Claude · Gestor 67 con las gráficas de Creative Studio
- Hecho: Creative Studio (Codex) entregó 18 archivos, logo y fondo de las 9 categorías, en su carpeta local `docs/encargos/entregas/2026-12-06-graficas-categorias-arcade/`. Al cierre de esta sesión no estaban subidos a su GitHub. Mauricio los aprobó. Se copiaron a `logo/graficas-categorias/` y el paquete Tecnotics pasó a tener prioridad sobre las imágenes del tema. Hay dos pruebas nuevas: el paquete gana y el paquete incluido trae las 9 categorías con sus tamaños.
- Aviso de derechos: se le explicó a Mauricio que varios fondos y logos imitan personajes y logos oficiales (Ryu y Ken, el escenario de Sagat, KOF, Metal Slug, Final Fight) y que el repositorio es público. Decidió «Publicar igual».
- Verificado: 269 pruebas pasaron y se omitieron 5. Las 10 de música fallan por el FFmpeg local. GitHub Actions compiló y publicó el 67. La huella SHA-256 coincide. El portable abre con el título 67 y trae los 18 archivos dentro. El acceso 67 quedó en el Escritorio y se retiró el 66.
- Pendiente: probar en el arcade con E: conectado (Categorías → Revisar juegos → Guardar → Agregar gráficas) y ver los logos en RetroBat.

## 2026-12-06 — Claude · Scraper de TeknoParrot bloqueado por permisos
- Hecho: el scraper de RetroBat no podía con TeknoParrot. Al reconectar el disco E:, `roms/teknoparrot/gamelist.xml`, `es_settings.cfg` y el tema «Tecnotics Reload» tenían permisos de otro PC: solo SYSTEM y Administradores, sin herencia. Se hizo `takeown` como administrador sobre `emulationstation/.emulationstation` y `roms/teknoparrot`. Después, `icacls /grant Tecnotics:(OI)(CI)M /T`. Ojo: en los archivos con permisos protegidos, el `/T` recursivo no basta; hubo que dar el permiso archivo por archivo (`icacls <archivo> /grant Tecnotics:M`). Se verificó que la cuenta puede abrir todos los archivos de las dos carpetas.
- Verificado: los 21 juegos de TeknoParrot ya tienen ficha con imagen en `gamelist.xml`. El registro muestra 5 respuestas «Rom non trouvée» de ScreenScraper a las 14:33-14:36, mientras el archivo estaba bloqueado.
- Pendiente: que Mauricio repita el scraper y confirme. Idea para el Gestor: detectar archivos de RetroBat que la cuenta no puede abrir y ofrecer el arreglo.

## 2026-12-06 — Claude · Gestor 66: activar tema, gráficas de categorías y sagas
- Hecho (equipo de trabajo): el jefe de proyecto hizo el plan y el reparto, que Mauricio aprobó. El investigador revisó el código de RetroBat: una colección usa su nombre exacto como `${system.theme}` y basta con copiar las imágenes, sin XML. Carbon: `art/logos/collections/`, `art/background/*.jpg`. Reload: `art/logos/`, `art/background classic|videogames|fanart/`. El programador hizo el Gestor 66 con «Activar tema», «Gráficas en el tema» y «Agregar gráficas…», y las 4 sagas. El diseño se encargó a Creative Studio: logo de unos 1000×300 y fondo de 1920×1080 para 9 categorías, sin arte oficial de Capcom, SNK ni NetherRealm.
- Verificado: 267 pruebas pasaron y se omitieron 5. Hay pruebas nuevas en `test_gestor_temas_graficas.py` y `test_gestor_temas_graficas_ui.py`. Las 10 de `test_gestor_medios` fallan solo en este PC porque se niega el acceso a `%LOCALAPPDATA%\Tecnotics\Gestor\complementos\ffmpeg\ffmpeg.exe`. GitHub Actions compiló y publicó el 66. La huella SHA-256 coincide, el portable abre con el título 66 y el acceso del Escritorio apunta a `dist/`. Se retiró el acceso 65.
- Pendiente: prueba visual en el arcade (el disco E: se desconectó durante el trabajo). Cuando llegue la entrega de Creative Studio, integrarla en `logo/graficas-categorias/`. No se ejecutó la parte semántica de `/graphify --update`; solo se actualizó el mapa del código.
- Notas para el otro agente: turno libre. Código en `codex/gestor-arcade-33` (56908a8) y `claude/temas-categorias`. Copia de trabajo en `.worktrees/temas`.

## 2026-12-06 — Claude · Street Fighter Zero 3 trabado en «Game Running»
- Hecho: Windows volvía a negar el acceso a `E:\RetroBat\roms\teknoparrot` y `E:\RetroBat\emulators\teknoparrot` (disco de otro PC). Con permiso de administrador se dio acceso de modificación a la cuenta: 63.874 y 10.748 archivos, sin errores. El perfil de SFZ3 ya apuntaba a `E:` (RetroBat lo reescribe al lanzar); el «C:\RetroBat» que mostraba el Gestor era la lectura antigua. Battle Fantasia tenía `C:\RetroBat` en su perfil: corregido a `E:`, con respaldo en `user/tecnotics-gestor/teknoparrot-respaldos`.
- Pendiente: el arranque de las 13:08 quedó trabado (TeknoParrotUi y OpenParrotLoader vivos, sin `game.exe`). Hay que cerrarlo con «Force Quit Game» y volver a probar SFZ3. `dbzenkai.xml` apunta a `C:\RetroBat` y su carpeta no está en roms. Idea para el Gestor: avisar de «acceso denegado» en la ficha del juego en lugar de «el ejecutable no existe», y corregir rutas de perfiles con otra letra de disco.
- Diagnóstico posterior: SFZ3 se cae siempre a los ~30 s, antes de crear ventana (APPCRASH 0xc0000005 en TeknoParrot.dll+0x4451b30). El volcado muestra una escritura en 0xb1325f = game.exe+0x71325f, que en esta copia cae en `.text` (solo lectura). Esta copia tiene `.text` en 0x20000, poco habitual; la de SF III 3rd Strike lo tiene en 0x1000 y sí arranca con el mismo TeknoParrot y la misma config. Cambiar Input API (DirectInput) o DisplayMode (Fullscreen) no cambió nada; el perfil quedó como estaba (XInput, Windowed). Conclusión: la copia de `game.exe` de SFZ3 no es la que espera TeknoParrot; hay que reemplazarla por una copia original de la que sea dueño el usuario. Lector de volcados probado: paquete `minidump` de Python.
- Notas para el otro agente: turno libre. Si vuelve el acceso denegado en E:, repetir `icacls <carpeta> /grant <usuario>:(OI)(CI)M /T /C` como administrador.

## 2026-12-05 — Codex · Perfiles de mando del Gestor 63

- Hecho: captura guiada de mandos y movimiento con palanca izquierda en sistemas digitales compatibles. Portable local y acceso del Escritorio verificados.
- Verificado: 263 pruebas pasaron y cinco se omitieron. El código está en `codex/perfiles-mando`, commit `b57e56a`, y la revisión 5 sigue en borrador.
- Pendiente: probar en Metal Slug las diagonales, en un juego analógico la sensibilidad y con dos mandos la reconexión. Después revisar la integración. Turno libre.

## 2026-12-05 — Claude · Gestor 61: piezas compartidas en todos los sistemas arcade

- Hecho: investigación de los 139 fallos del informe MAME (casi todos son BIOS, dispositivos o padres que faltan) y de las fuentes de internet (solo los catálogos son legales; RetroBat no publica BIOS comerciales). Nuevo `gestor_piezas.py` y ventana «Diagnóstico arcade…» con selector de sistema y «Reparar piezas…». Se retiró la reparación fija de Aero Fighters 3, que ahora cubre la reparación general.
- Verificado: 250 pruebas (5 omitidas). Con el catálogo real de FBNeo y MAME 0.289 sobre `C:\Sistemas Retrobat`: 12 piezas reales armadas y verificadas en carpeta temporal; prueba de la ventana sobre una copia de CPS2 (203 → 207 completos, padre completado en su lugar con respaldo).
- Publicado: Gestor 61 (con OK de Mauricio) y Gestor 62, que evita el aviso de ms-gamingoverlay cuando falta la Barra de juegos de Xbox. Ambos compilados y probados en GitHub Actions; huella verificada y acceso del Escritorio en la 62.
- Pendiente: probar en el arcade la reparación de piezas y que no vuelva el aviso.
- Notas para el otro agente: código en `claude/bios-sistemas`. Copia de trabajo en `..	ecnotic_arcade-bios`.

## 2026-12-05 — Codex · Cierre de sesión

- Hecho. Gestor 60 publicado y probado. La regla del 10 % quedó respaldada también en la rama del Gestor (5a117e1). Aero Fighters 3 arrancó tras la reparación local de su BIOS.
- Pendiente. Revisar dist/Diagnostico-MAME-523.csv. Priorizar los cinco fallos detectados con motor definido, después los 134 fallos del núcleo probado con selección automática y los 22 sin confirmar.
- Traspaso. El informe con rutas de la biblioteca y el portable están en dist/ de este PC. El ejecutable oficial también está en la publicación de GitHub. Turno libre.

## 2026-12-04 — Codex · Gestor Arcade 60

**Gestor 60** publicado y verificado en el Escritorio. Biblioteca incluye Diagnóstico MAME y reparación local de la BIOS europea para Aero Fighters 3. Repetidos y Categorías usan el arranque comprobado. Prueba real del disco: 523 archivos, 362 arranques, 139 fallos con el núcleo probado y 22 sin confirmar. En 134 de esos fallos RetroBat puede seleccionar otro núcleo. El informe detallado quedó local en dist/Diagnostico-MAME-523.csv. [Portable 60](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-60-9567b1a)

Se verificó el SHA-256 del portable oficial y su prueba de arranque devolvió OK. En la suite local hubo 236 pruebas aprobadas y 5 omitidas. Aero Fighters 3 ejecutó 600 fotogramas tras la reparación.

## 2026-12-03 — Codex · Cierre de sesión del Gestor 59

- Hecho: la migración muestra las categorías del sistema y permite marcar una categoría o ajustar la selección juego por juego. Para los juegos sin ficha se consultan los títulos de RetroBat, las categorías de CatVer y las listas de libretro.
- Verificado: pasaron 213 pruebas y se omitieron 4. Una prueba en la ventana de Windows reconoció `sf2.zip` como Street Fighter II con los catálogos públicos y copió únicamente los dos juegos elegidos. Se publicó el portable, se verificó la descarga y el arranque local, y se actualizó el acceso del Escritorio.
- Pendiente: probar la migración con la biblioteca real. Algunos sets divididos de MAME requieren copiar también el ZIP padre o la BIOS que está en la carpeta de juegos.
- Notas para el otro agente: turno libre. La prueba con la biblioteca real queda como primer paso. Código en `codex/gestor-arcade-33`, commit `87785d6`. [Portable 59](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-59-87785d6)

## 2026-12-03 — Codex · Cierre de sesión del Gestor 58

- Hecho: en un PC sin una instalación detectada de RetroBat, el Gestor ofrece descargar y abrir el instalador oficial. La opción también aparece en **Inicio → Instalar RetroBat…**. Verifica el SHA-256 y guarda la carpeta detectada al terminar.
- Verificado: pasaron 209 pruebas y se omitieron 4. El portable compiló y se publicó en GitHub. Una copia aislada del Gestor 57 descargó y verificó la 58, se cerró y actualizó su acceso de prueba. El acceso oficial del Escritorio apunta al nuevo portable.
- Pendiente: completar la instalación de RetroBat en un PC limpio y probar los complementos y los juegos de Windows en el arcade.
- Notas para el otro agente: turno libre. Código en la rama codex/gestor-arcade-33, commit c7dfef3. [Portable 58](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-58-c7dfef3)

## 2026-12-03 — Codex · Cierre de sesión del Gestor 57

- Hecho: se confirmó que el Gestor 56 solo instalaba FFmpeg. El 57 añade **Configurar RetroBat → Complementos de Windows**, con instalación automática de los componentes compartidos y un resumen de lo instalado, lo pendiente y los reinicios necesarios. Se publicó el portable y se verificó el nuevo acceso en el Escritorio.
- Verificado: 205 pruebas pasaron y 4 se omitieron. Se comprobó el menú, la cancelación, las descargas y el arranque del portable. GitHub Actions compiló y publicó la versión.
- Pendiente: ejecutar la instalación completa en el arcade y comprobar el arranque de sus juegos de Windows desde RetroBat.
- Notas para el otro agente: turno libre. Código en `codex/gestor-arcade-33`, commit `d4b39f3`. [Portable 57](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-57-d4b39f3)

## 2026-12-01 — Claude · Gestor 56: «carpeta» y «categoría» ya no se confunden
- Hecho: el usuario pidió que se vean igual en todo el Gestor, para no volver a confundirse con «Sin categoría». Ahora **categoría** es solo el estilo de juego (lo que va al menú de RetroBat) y **carpeta** es la subcarpeta dentro de un sistema. Cambios: en Cargar sistemas, «Carpeta dentro del sistema (opcional)» y «Nueva carpeta…». En la Biblioteca, «Ver por: Categoría (estilo) / Carpeta», «Sin carpeta» y el botón «Eliminar categoría…» o «Eliminar carpeta…» según la vista. En BIOS se aplica el mismo criterio. Se revisaron las demás pestañas: Configurar RetroBat → Categorías, la columna Estilo de Cargar sistemas y los duplicados ya usaban el estilo o no muestran categorías.
- Verificado: 212 pruebas (4 omitidas). El Gestor abre como 56 con los textos nuevos, leídos desde los widgets.
- Pendiente: prueba en el RetroBat real.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/carpetas, commit f362a63. La constante `SIN_CARPETA` está en gestor_preparar.

## 2026-12-01 — Claude · Gestor 55: Biblioteca por estilo y eliminar sistema, categoría o juego
- Hecho: el usuario veía «Sin categoría» en la Biblioteca y creía que no se creaban las categorías. Era la vista «Carpetas» (subcarpeta dentro del sistema). Pidió que la Biblioteca abra por estilo y poder eliminar el sistema, la categoría o un juego. Ahora abre en «Ver por: Estilo de juego». En las dos vistas, el árbol es Sistema → Categoría → Juego. «Eliminar juegos de este estilo…» pasa a ser «Eliminar categoría…» y actúa solo en ese sistema (antes, con «Todos los sistemas», tomaba el estilo en todos). Por carpeta, también quita la carpeta si queda vacía. Siguen las dobles confirmaciones de «Sin estilo» y «No es un juego».
- Verificado: 212 pruebas (4 omitidas), con 5 pruebas de ventana nuevas en `test_gestor_biblioteca_ui.py` (también en GitHub Actions). El Gestor abre con título 55 y la Biblioteca en «Estilo de juego».
- Pendiente: prueba en el RetroBat real.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/biblioteca-estilo, commit 7fb2aa6.

## 2026-12-01 — Claude · Gestor 54: estilos de juego en todo el Gestor
- Hecho: el usuario vio que las categorías seguían dentro de «Colecciones». El código de RetroBat confirma que `UseCustomCollectionsSystemEx=false` es «GROUP CUSTOM COLLECTIONS: NEVER». La causa: lo guardado con el 52 no tenía ese ajuste y el 53 solo lo escribía al pulsar Guardar. `asegurar_menu_principal` lo corrige al revisar, con RetroBat cerrado, una sola vez (`menu_aplicado` en categorias.json), y quita el bool antiguo `UseCustomCollectionsSystem`.
- Hecho (equipo de trabajo: 2 investigadores, 2 programadores en paralelo, 1 revisor de código):
  - **Base común:** `gestor_estilos.py` (Clasificador). El estilo sale de la ficha; si no hay, de catver.ini de AntoPISA/Progetto-SNAPS (arcade, por ROM, con los clones según `cloneof`); y si tampoco, de libretro-database metadat/genre (consolas, por nombre No-Intro o CRC del zip). Las listas se guardan en `%LOCALAPPDATA%\Tecnotics\Gestor\complementos\estilos` y se renuevan cada 30 días; si una descarga falla, no se reintenta en 6 h. catver no tiene licencia explícita, por eso se descarga en vez de incluirse en el portable. Con catver real (50.368 entradas): unas 24.000 son Casino (Slot Machine, Gambling, Electromechanical…) y unas 13.000 no son juegos.
  - **Biblioteca** (`gestor_biblioteca.py`/`_ui.py`): vista por estilo y `eliminar_juegos` con un respaldo por sistema. Salta los juegos que comparten carpeta con otro que no se elimina, reintenta juego por juego si un archivo está en uso y exige RetroBat cerrado. «Sin estilo» y «No es un juego» piden una segunda confirmación.
  - **Cargar sistemas** (`gestor_cargar_estilos.py` + pyw): columna Estilo, diálogo «Estilos…», `estilos_excluidos` en las preferencias (`guardar_instalacion` ahora las conserva). Si no se pudo saber el estilo y hay estilos excluidos, no importa solo.
- Verificado: 194 pruebas (4 omitidas) y pruebas de ventana leyendo widgets. Revisión de código: se corrigieron los 13 hallazgos o se dejaron explicados. Portable 54 oficial: arranque OK.
- Pendiente: prueba en el RetroBat real (ver Estado).
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/categorias-todo, commit dd9f84c. Portable 54 en `dist/` con acceso en el Escritorio. Hallazgo de la revisión no corregido: el borrado masivo toma la marca del archivo al confirmar, no al listar (riesgo bajo).

## 2026-12-01 — Claude · Cierre de sesión (Gestores 48 a 53)
- Hecho: en esta sesión salieron seis versiones del Gestor. 48: intros y música desde carpetas. 49: música a OGG y complemento FFmpeg, que se descarga o se instala desde el ejecutable. 50 y 51: actualización automática sin preguntar. 52: categorías por estilo sin versiones repetidas, con prioridad arcade. 53: categorías sueltas en el menú principal y con nombre en inglés. Cada una tiene su entrada abajo.
- Pendiente: probar todo en un RetroBat real (intro completa, música OGG, categorías en el menú principal sin repetidos y juegos sin estilo). Los pasos están en Estado.
- Notas para el otro agente: turno libre. El código está en codex/gestor-arcade-33, commit d99ae21. El portable 53 oficial está en `dist/`, con acceso en el Escritorio.

## 2026-12-01 — Claude · Gestor 53: categorías en el menú principal y en inglés
- Hecho: el usuario pidió que las categorías salgan sueltas en el menú principal (no agrupadas en «Colecciones») y con el nombre en inglés de los arcades («Lucha» no se veía bien). `guardar` ahora fija `UseCustomCollectionsSystemEx=false` en `es_settings.cfg`, que es la opción «GROUP CUSTOM COLLECTIONS: NEVER» de RetroBat. Esto afecta también a las colecciones propias del usuario. `NOMBRES_ARCADE` da el nombre de arcade por id de género (Fighting, Beat'em Up, Shoot'em Up, Shooter, Platform, Racing, Sports, Puzzle…); los demás usan `nom_en`, con «,» → «&». Especiales: «Vertical Arcade» y «Run and Gun». La tabla del Gestor muestra «Fighting (Lucha)».
- Verificado: 152 pruebas (4 omitidas), incluido el paso de «Lucha» a «Fighting» con respaldo. La ventana se revisó leyendo el contenido de los widgets, sin capturas. El portable 53 oficial arranca OK.
- Pendiente: probar en un RetroBat real que se ven en el menú principal y si el tema muestra logos para esos nombres.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/categorias-menu, commit d99ae21. Portable 53 oficial en `dist/`, con acceso en el Escritorio.

## 2026-12-01 — Claude · Gestor 52: categorías sin repetidos
- Hecho: investigación en `docs/investigacion/2026-12-01-colecciones-por-genero.md`. Las colecciones automáticas de RetroBat por género muestran todas las versiones; el usuario quiere una por juego y **siempre la de arcade**. `gestor_categorias.py` lee `emulationstation/resources/genres.xml` (nombres en varios idiomas; acepta «Padre / Hijo», separa por «,» y «/» como RetroBat), `arcaderoms.xml` (nombre real, `cloneof`, `vert="true"`) y los `gamelist.xml` (sin los ocultos). Agrupa por título sin región ni fecha, con el padre MAME para los clones. Orden: arcade → versión normal (sin bootleg, hack, beta…) → original antes que clon → Mundo, USA, Europa, Japón. Escribe `collections/custom-NOMBRE.cfg` con rutas absolutas (RetroBat las acepta tal cual), suma a `CollectionSystemsCustom` y quita de `CollectionSystemsAuto` la automática equivalente (`_fight`, `vertical`). Las desmarcadas van a `user/tecnotics-gestor/categorias-retiradas`. El estado queda en `user/tecnotics-gestor/categorias.json` y no se guarda con RetroBat abierto.
- Verificado: 151 pruebas (4 omitidas). En la ventana, con un RetroBat de prueba, Lucha quedó con sf2 (MAME, World) y sf2ce, y se descartaron 4 versiones (USA, Japón, SNES y un bootleg de Mega Drive). Arranque del portable 52 oficial: OK.
- Pendiente: prueba en un RetroBat real (ver Estado).
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/categorias, commit be23a9a. Portable 52 oficial en `dist/`, con acceso en el Escritorio. No usar capturas de pantalla con ImageGrab para probar ventanas en este PC: el usuario lo usa a la vez y sale lo que tenga encima. Verificar con el estado de los widgets.

## 2026-12-01 — Claude · Gestores 50 y 51: actualización automática
- Hecho: el usuario abrió el 48 y no vio aviso de versión nueva. Al revisarlo, el 48 sí mostraba «Hay una versión nueva disponible (49). ¿Deseas actualizar?», pero esperaba «Sí»/«No». Probablemente se abrió antes de que GitHub publicara la 49, o el aviso quedó detrás de otra ventana. El usuario pidió que cualquier versión vieja se actualice sola.
- Hecho: Gestor 50/51. `buscar_actualizacion_gestor` ya no pregunta. `gestor_actualizacion.descargar` guarda `Gestor-Arcade-Tecnoticis-N.exe` junto a la actual (no la vuelve a bajar si ya está íntegra). `aplicar` espera a que se cierre el proceso viejo, mueve los accesos del Escritorio del usuario y del público que apuntaban al exe viejo y abre el nuevo. `escribir_aviso`/`leer_aviso` (`%LOCALAPPDATA%\Tecnotics\Gestorctualizacion.json`) muestran «se actualizó solo de la X a la Y». `reparar_nombre` renombra el exe cuando una versión vieja se actualizó dentro del mismo archivo (…-48.exe con la 50 adentro). La 51 corrige que se borrara un acceso cuyo nombre ya era el de la versión nueva.
- Verificado: 137 pruebas (4 omitidas), incluido el reemplazo real con accesos de prueba. De punta a punta, con las publicaciones reales de GitHub: (1) una copia del 48, al responder «Sí», pasó a la 50 y se renombró sola; (2) un 50 en un PC simulado sin FFmpeg se actualizó solo a la 51 sin ninguna pregunta, movió el acceso a «Gestor Arcade Tecnoticis 51» y la 51 avisó y siguió abierta.
- Pendiente: nada de esta función. Las versiones ≤49 que ya están en otros PC preguntarán una última vez.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/autoactualizar, commit 70689c0. En `dist/` quedó el portable 51 oficial de GitHub (mismo SHA que la publicación), no una compilación local, para que la autoactualización lo reconozca. Se retiró el 50 local. Al publicar una versión nueva, basta con que GitHub Actions la publique: los Gestores abiertos se actualizan solos.

## 2026-12-01 — Claude · Gestor 49: música a OGG y complemento FFmpeg
- Hecho: investigación en `docs/investigacion/2026-12-01-conversion-audio-ogg.md`. RetroBat acepta mp3, ogg, wav y flac, pero el usuario quiere todo en OGG. Gestor 49: la música que no es OGG se convierte a OGG Vorbis al importarla. mp3, wav, flac y aiff usan libsndfile (`soundfile`, 2,4 MB, va en el portable); m4a, aac, wma, opus y webm usan FFmpeg. El registro `user/tecnotics-gestor/musica-convertida.json` evita convertir dos veces lo mismo.
- Hecho: `gestor_complementos.py` instala FFmpeg al abrir el Gestor, en segundo plano y con un aviso. Con internet busca la última «essentials_build.7z» de GyanD/codexffmpeg en GitHub y comprueba su SHA-256; sin internet (o si la descarga falla) usa `ffmpeg-9.1-essentials_build.7z`, que va dentro del portable con SHA fijo. Queda en `%LOCALAPPDATA%\Tecnotics\Gestor\complementos\ffmpeg`.
- Verificado: pasaron 133 pruebas y se omitieron 4. La prueba de arranque del portable 49 instaló la copia incluida sin red y convirtió mp3 y m4a. La descarga real tardó 6 s. En la ventana se importaron mp3, flac, m4a y ogg: los cuatro quedaron en OGG Vorbis.
- Pendiente: probar en un RetroBat real que la música suena.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/musica-ogg, commit 34d8118. `compilar_portable.py` descarga el FFmpeg incluido (37 MB) con SHA fijo, igual que hace con 7-Zip. Portable 49 en `dist/`, con acceso en el Escritorio.

## 2026-12-01 — Claude · Gestor 48: intros y música
- Hecho: el equipo evaluó la función (plan en `docs/planes/2026-12-01-intros-y-musica.md`). Gestor 48: Configurar RetroBat pasa a sub-pestañas Temas, Intros y Música. Importar carpeta o archivos con vista previa («se copiará», «con otro nombre», «ya está»), copia sin reemplazar y con «Detener copia». Intros: usar una, al azar o sin intro; se escribe `VideoDuration` con la duración leída del MP4 (RetroBat corta a 6,5 s por defecto). «Intro Tecnotics» copia y activa la intro de la marca. Quitar mueve a `user/tecnotics-gestor/medios-retirados`. Pasaron 118 pruebas y se omitieron 4; se probó la ventana con un RetroBat de prueba y el arranque del portable.
- Pendiente: probar en un RetroBat real que la intro se ve completa y suena la música; confirmar si admite música por sistema.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/intros-musica, commit 8e66333 (lógica en `gestor_medios.py`, ventana en `gestor_medios_ui.py`). Portable 48 en `dist/` con acceso en el Escritorio. El portable pesa 40 MB (el 47, 32 MB): PyInstaller incluye numpy y cryptography del Python de este PC; conviene compilar en un entorno limpio.

## 2026-11-28 — Claude · Gestor 47: destino en la raíz del disco
- Hecho: al verificar `E:/RetroBat` contra `C:/` salió «La migración no puede usar un enlace o archivo especial: C:\ProgramData\Microsoft\Windows\Start Menu\Programas». Causa: con la raíz del disco como destino, el Gestor buscaba sistemas en todo C:, tomaba la carpeta `Windows` como el sistema «windows» y chocaba con una unión de Windows. Gestor 47: rechaza la raíz de un disco como destino con un mensaje claro (sugiere `C:\Sistemas Retrobat`) y salta las uniones o enlaces dentro de un sistema en vez de detener todo. Pasaron 90 pruebas y se omitieron 4. Arranque del portable comprobado.
- Pendiente: que el usuario repita el respaldo con destino `C:\Sistemas Retrobat`.
- Notas para el otro agente: código en codex/gestor-arcade-33 y claude/migracion-reanudable, commit 3380af5. Portable 47 en `dist/` con acceso en el Escritorio.

## 2026-11-28 — Claude · Gestor 46: migración que se puede retomar
- Hecho: el usuario intentó respaldar `E:\RetroBat` en `C:\Sistemas Retrobat` y, tras mucho rato, no quedó nada copiado. Causa: el Gestor 45 copiaba los 535 GB (23.949 archivos) a una carpeta temporal y solo publicaba al final; un solo archivo con problema deshacía todo. El mensaje exacto se perdió. Descarté rutas largas, archivos ilegibles y choques en el plan; hoy no hubo errores de disco.
- Hecho: Gestor 46. La copia publica cada archivo al terminarlo. Un error se anota y la copia sigue. Se detiene sola si el disco se llena, se desconecta o fallan 10 archivos seguidos. Hay bitácora por migración y un diario de copiados en `user/tecnotics-gestor/migraciones` del destino. Se agregaron los botones «Detener copia» y «Ver bitácoras» y un informe final con los errores y cómo retomar. Al volver a comparar, lo ya copiado no se relee. Pasaron 88 pruebas y se omitieron 4. También se probó con NES y SNES reales: se detuvo al 40 %, se retomó y terminó todo «Igual».
- Pendiente: que el usuario repita el respaldo grande con el Gestor 46.
- Notas para el otro agente: el código está en codex/gestor-arcade-33, commit 554c3e1. También está en la rama claude/migracion-reanudable. El portable 46 está en `dist/`, con acceso en el Escritorio. Ojo: el disco E: (RetroTic) registró errores de disco y de NTFS el 26-11 a las 23:13. Conviene revisarlo con chkdsk si vuelven los fallos.

## 2026-11-28 — Codex · Gestor 45 y consolidación de ROMs
- Hecho: publicado el Gestor 45 con selección múltiple, detección de sistemas en carpetas externas y comparación por contenido. El acceso directo del Escritorio apunta al portable verificado.
- Pendiente: probar con la colección real en varios discos. Si hay varias carpetas del mismo sistema, se verifican por separado.
- Notas para el otro agente: código en codex/gestor-arcade-33, commit 0603d6a. La memoria compartida está en esta rama. Turno libre.

## 2026-11-27 — Claude · Juegos NAOMI y otros de la descarga TeknoParrot
- Hecho: investigué a qué sistema pertenecen los juegos de `Downloads\Teknoparrot`. Los dos Capcom Vs. SNK son Sega NAOMI y conviene correrlos en RetroBat con Flycast. Bloody Roar 3 es Namco System 246 y Dragon Ball Zenkai Battle Royale es Namco System 357, una placa basada en PS3. Esos dos conviene correrlos con TeknoParrot. Informe en `docs/investigacion/2026-11-27-capcom-vs-snk-naomi.md`.
- Hecho: el usuario confirmó que los dos Capcom Vs. SNK ya funcionan en su carpeta `naomi`. Le pasé páginas para ver los juegos de NAOMI por género (Arcade Database, Sega Retro, Emulation General Wiki).
- Pendiente: probar Bloody Roar 3 y Dragon Ball en TeknoParrot; Dragon Ball necesita un PC potente. Si el usuario lo pide, armar una tabla de juegos NAOMI por género que sirvan con palanca y botones.
- Notas para el otro agente: turno libre. El mapa de Graphify se actualizó solo en la parte de código. La actualización semántica detectó 74 archivos pendientes (35 imágenes y un video) y se dejó para una sesión dedicada, por su costo.

## 2026-11-26 — Codex · TeknoParrot en un disco de otro PC
- Hecho: restauré el acceso de la cuenta a `es_settings.cfg` y a la carpeta de TeknoParrot del disco revisado. La cuenta pudo leer los cinco componentes base y listar 2.544 perfiles.
- Hecho: el Gestor ahora muestra la ruta afectada si Windows deniega el acceso a un emulador al preparar el sistema. La prueba reprodujo el aviso anterior y verificó la corrección. Pasaron 66 pruebas y se omitieron 4. Cambio subido como 96358fb.
- Pendiente: verificar la carga de uno o varios juegos desde el portable actualizado y el aviso en pantalla.
- Notas para el otro agente: turno libre. La corrección informa del bloqueo. Los permisos de otros discos siguen bajo control de Windows.

## 2026-11-26 — Codex · Migrar RetroBat
- Hecho: el equipo agregó la pestaña Migrar RetroBat en el Gestor 41. Se probó la copia selectiva de ROM, BIOS, fichas y medios entre instalaciones temporales, así como el reemplazo con respaldo.
- Hecho: GitHub Actions verificó las siete pruebas de migración y el arranque del portable antes de publicarlo. Código en el PR #4, commit 77af9d7.
- Pendiente: probar el portable 41 en el arcade y verificar el salto desde una versión anterior en otro PC.
- Notas para el otro agente: turno libre. La versión 37 incluye un aviso de actualización al arrancar el portable y consulta publicaciones de GitHub. Falta probar ese aviso y la instalación de la 41 desde el ejecutable 37.

## 2026-11-26 — Codex · Adaptación de temas
- Hecho: preparé cuatro copias con marca Tecnotics de Hypertocera AI, Batocer Club Reloaded, DarkGames y Reload en la carpeta de temas que indicó Mauricio. Se conservaron los originales, los créditos y los identificadores internos.
- Hecho: los cuatro ZIP superaron la verificación de integridad y se importaron con el Gestor en una instalación temporal.
- Pendiente: comprobar cómo se ven en RetroBat, incluidas las pantallas de inicio y los videos.
- Notas para el otro agente: turno libre. Los ZIP adaptados están en el Escritorio.

## 2026-11-26 — Codex
- Hecho: retiré el scraper integrado del Gestor a petición de Mauricio. Se conservaron las fichas y los recursos existentes.
- Hecho: el equipo implementó el listado, exportación e importación ZIP y retiro con respaldo de temas. Verificamos el flujo en una instalación temporal. GitHub Actions comprobó el arranque y publicó el portable 40, commit a1318d5 en el PR #4.
- Pendiente: probar la versión 40 en el arcade y adaptar con los logos de Tecnotics el tema que Mauricio exporte.
- Notas para el otro agente: turno libre. El aviso a Arcade Database quedó sin enviar y se cierra como tarea al retirar la integración. Windows bloqueó el ejecutable de Graphify en este equipo.

## 2026-11-25 — Codex
- Hecho: sincronicé el repositorio, revisé la memoria compartida y tomé el turno.
- Hecho: actualicé el objetivo, el inventario y el estado con el registro de main y la rama del Gestor. La Vista previa 31 se probó con el mando de Mauricio y la 32 es la publicada. El ejecutable del Configurador confirma la versión 1.2.0.
- Hecho: Mauricio confirmó que la Vista previa 32 funcionó bien.
- Hecho: Mauricio aprobó el diseño de la versión 33. Quedaron registrados el diseño y el plan de implementación en docs/planes/.
- Hecho: incorporé al diseño y al plan el aviso y la actualización del portable desde la aplicación.
- Hecho: compilé y verifiqué el arranque de una prueba local de la 33 con nombre, numeración y vista renovada de mandos. Código: codex/gestor-arcade-33, commit 01019ab. Siguen pendientes Modo arcade y la actualización integrada.
- Hecho: publiqué Gestor Arcade Tecnoticis 33 con Modo arcade, mandos renovados y actualización desde el Gestor. Arranque del portable, descarga oficial con SHA-256 y reemplazo con un ejecutable de prueba verificados. PR #4.
- Hecho: publiqué las versiones 34 a 36. La 34 aplica palanca izquierda o cruceta, la 35 separa juegos de TeknoParrot configurados y pendientes y la 36 fue la primera prueba de scraping.
- Hecho: rehice el scraping en la 37, con selector de sistema y recursos y una prueba real con Metal Slug. La 38 añade Pausar, Reanudar y Cancelar. Verifiqué el arranque del portable 38 y que cancelar guarda los resultados preparados. La rama del Gestor quedó en el commit 8e255b4, PR #4.
- Pendiente: reconectar Gmail para enviar el aviso autorizado a Arcade Database y publicar la 38. Validar la búsqueda en el arcade, la actualización integrada, el Modo arcade y AluBrush. Investigar cobertura de Windows y TeknoParrot y movimiento simultáneo con palanca y cruceta.
- Notas para el otro agente: el portable 38 es local. El código está en codex/gestor-arcade-33. Turno libre.

## 2026-11-25 — Generador de Proyectos IA Tecnotics
- Hecho: memoria compartida, equipo de skills, Graphify y respaldo en GitHub.
- Pendiente: primera sesión de trabajo.
