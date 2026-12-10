# Estado actual

**Turno:** libre
**Última actualización:** 2026-12-06

## En qué estamos

- **Gestor 65:** publicado ([Portable 65](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-65-a2ab9e7)), compilado y probado en GitHub Actions; huella SHA-256 verificada. la ventana «Respaldos…» de Biblioteca tiene el botón «Restaurar seleccionados…». Devuelve a su lugar un sistema, categoría o juego retirado, aunque RetroBat haya vuelto a crear vacía la carpeta del sistema; no pisa archivos nuevos y quita el respaldo ya restaurado. Portable en `dist/` y acceso del Escritorio verificados. Código en `claude/restaurar-respaldos` (sobre el Gestor 64 de `codex/configurar-lanzadores`). Publicado en `codex/gestor-arcade-33` (a2ab9e7) con OK de Mauricio. En `dist/` de este PC sigue la compilación local de la 65 (mismo código) porque estaba abierta; reemplazarla por la oficial cuando se cierre. Los juegos sueltos vuelven sin su ficha del gamelist (RetroBat los vuelve a listar al escanear).

- **Gestor 64:** la carga de TeknoParrot permite seleccionar un juego ya migrado, revisar su ejecutable y guardar su perfil sin copiar los archivos de juego. Verificado en una instalación temporal con juego migrado antes de crear el perfil. Pendiente comprobar la actualización desde la 62 y el arranque en el arcade de Mauricio.

- **Gestor 63 (prueba local):** portable y acceso del Escritorio verificados. Configura el mando desde Mandos y aplica la palanca izquierda en sistemas digitales compatibles de RetroArch y MAME. Pasaron 263 pruebas y se omitieron cinco. Código respaldado en [revisión 5](https://github.com/mardiles2k18-png/tecnotic_arcade/pull/5), pendiente de integrar. Falta probar un mando físico, diagonales, sensibilidad analógica y reconexión en el arcade.

- **Gestor 62:** publicado y con acceso verificado en el Escritorio. Al abrirse, si falta la Barra de juegos de Xbox, apaga la grabación de juegos y el botón Xbox del usuario (sin administrador) para que Windows no interrumpa los juegos con «Necesitas una aplicación nueva para abrir este vínculo a ms-gamingoverlay». La optimización «gamebar» del Modo arcade hace lo mismo. 252 pruebas pasan (5 omitidas). Falta confirmarlo en el arcade. [Portable 62](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-62-ef84d51)

- **Gestor 61:** publicado ([Portable 61](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-61-3137cc8)). «Diagnóstico arcade…» en Biblioteca revisa mame, fbneo, cps1-3, neogeo, naomi, naomi2 y atomiswave con los catálogos oficiales de MAME y FBNeo. «Reparar piezas…» arma BIOS, dispositivos y juegos padre con chips verificados de la propia biblioteca (o de otra carpeta), completa sin borrar, con respaldo en `user/tecnotics-gestor/respaldos-piezas`, y ofrece copiar a FBNeo los juegos que MAME rechaza por `qsound`. Las BIOS comerciales no tienen fuente legal de descarga: el informe dice qué copiar y dónde. 250 pruebas pasan (5 omitidas). Con el respaldo real se pueden armar 23 piezas en MAME (neogeo para 48 juegos), 6 en CPS2, 5 en FBNeo, naomi2 y awbios. Código en `claude/bios-sistemas` (bf3e5e6). Investigación en `docs/investigacion/2026-12-05-piezas-arcade.md`.

Gestor 60 publicado y probado. La regla del 10 % quedó respaldada también en la rama del Gestor (5a117e1). Aero Fighters 3 arrancó tras la reparación local de su BIOS.

- **Gestor 60** publicado y verificado en el Escritorio. Biblioteca incluye Diagnóstico MAME y reparación local de la BIOS europea para Aero Fighters 3. Repetidos y Categorías usan el arranque comprobado. Prueba real del disco: 523 archivos, 362 arranques, 139 fallos con el núcleo probado y 22 sin confirmar. En 134 de esos fallos RetroBat puede seleccionar otro núcleo. El informe detallado quedó local en dist/Diagnostico-MAME-523.csv. [Portable 60](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-60-9567b1a)

- **Gestor 59:** publicado y con acceso verificado en el Escritorio. En **Migrar RetroBat → Verificar migración** se puede marcar un sistema entero, categorías completas o juegos sueltos. Usa las fichas existentes o los catálogos de RetroBat, CatVer y libretro. Los catálogos se guardan para volver a usarlos sin internet. Pasaron 213 pruebas y se omitieron 4. Se verificó la selección y copia desde MAME con catálogos reales y archivos de prueba. Falta probar la biblioteca del usuario en el arcade. Código en `codex/gestor-arcade-33`, commit `87785d6`. [Portable 59](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-59-87785d6)

- **Gestor 58:** publicado y con acceso verificado en el Escritorio. En un PC sin RetroBat, ofrece descargar y abrir el instalador estable oficial. También se puede iniciar desde **Inicio → Instalar RetroBat…**. Verifica el archivo por SHA-256 y detecta la instalación al terminar. Pasaron 209 pruebas y se omitieron 4. Una copia aislada de la 57 descargó la 58, la verificó, se cerró y actualizó su acceso de prueba. Falta probar una instalación oficial completa en un PC limpio. Código en codex/gestor-arcade-33, commit c7dfef3. [Portable 58](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-58-c7dfef3)

- **Gestor 57:** publicado y con acceso verificado en el Escritorio. En **Configurar RetroBat → Complementos de Windows → Instalar complementos…** prepara Visual C++ x86 y x64, DirectX clásico, .NET Framework 3.5 y 4.8, XNA 4.0, OpenAL y DirectPlay. Usa internet y pide permiso de administrador una vez. Pasaron 205 pruebas y se omitieron 4. Se verificaron el menú, las descargas y el arranque del portable. Falta ejecutar la instalación completa en el arcade. Código en codex/gestor-arcade-33, commit d4b39f3. [Portable 57](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-57-d4b39f3)

- **Gestor 56:** publicado y en el Escritorio. «Categoría» quedó solo para el estilo de juego (lo que aparece en el menú de RetroBat) y «carpeta» para las subcarpetas de un sistema, en Cargar sistemas, Biblioteca y BIOS. Código en codex/gestor-arcade-33, commit f362a63. Pasaron 212 pruebas y se omitieron 4.

- **Gestor 55:** publicado y en el Escritorio. La Biblioteca abre en «Ver por: Estilo de juego» con el árbol Sistema → Categoría → Juego. Los botones «Eliminar sistema…», «Eliminar categoría…» y «Eliminar juego…» mueven todo a un respaldo recuperable. Código en codex/gestor-arcade-33, commit 7fb2aa6. Pasaron 212 pruebas y se omitieron 4.

- **Gestor 54:** publicado y en el Escritorio. El estilo de juego (Fighting, Casino, Shoot'em Up…) ahora se usa en tres pestañas. (1) **Categorías:** las guardadas con el 52 se pasan solas al menú principal al pulsar «Revisar juegos» con RetroBat cerrado, una sola vez. (2) **Biblioteca:** «Ver por: Estilo de juego» y «Eliminar juegos de este estilo…», con respaldo; no se lleva juegos que comparten carpeta y exige RetroBat cerrado. (3) **Cargar sistemas:** columna Estilo y botón «Estilos…» para no pasar, por ejemplo, Casino; lo excluido se recuerda. El estilo sale de la ficha, de catver.ini (arcade) o de las listas de libretro (consolas); se descargan y se guardan para usarlas sin internet. Código en codex/gestor-arcade-33, commit dd9f84c. Pasaron 194 pruebas y se omitieron 4.

- **Gestor 53:** publicado y en el Escritorio. Las categorías aparecen sueltas en el menú principal, junto a los sistemas (`UseCustomCollectionsSystemEx=false`), y no dentro de una carpeta. Tienen nombre de arcade en inglés: Fighting, Shoot'em Up, Beat'em Up, Platform, Racing, Vertical Arcade, Run and Gun… En el Gestor se ve también la explicación en español. Si ya existía «Lucha», al guardar se retira con respaldo y queda «Fighting». Código en codex/gestor-arcade-33, commit d99ae21. Pasaron 152 pruebas y se omitieron 4.

- **Gestor 52:** publicado y en el Escritorio. Nueva sub-pestaña **Configurar RetroBat → Categorías**: activa categorías por estilo (Lucha, Shoot'em Up, Plataforma…, sacadas del `genres.xml` de la instalación), **Vertical arcade** y **Tipo Metal Slug (Run and Gun)**. Cada juego aparece una sola vez: siempre gana la versión arcade (original, Mundo o USA), y se puede elegir otra en «Ver versiones…». Al guardar apaga las colecciones automáticas equivalentes de RetroBat. Código en codex/gestor-arcade-33, commit be23a9a. Pasaron 151 pruebas y se omitieron 4.

- **Gestor 51:** publicado y en el Escritorio. **Se actualiza solo:** al abrirse busca en GitHub una versión más nueva. Si la hay, la descarga sin preguntar (con SHA-256 verificado) como `Gestor-Arcade-Tecnoticis-N.exe` junto a la actual, pasa los accesos del Escritorio a la nueva, se cierra y abre la nueva, que avisa «se actualizó solo de la X a la Y». La versión vieja se conserva. Las versiones 49 y anteriores todavía preguntan «¿Deseas actualizar?»: hay que responder «Sí» una vez y desde la 51 ya no se pregunta. Código en codex/gestor-arcade-33, commit 70689c0. Pasaron 137 pruebas y se omitieron 4.

- **Gestor 49:** publicado y en el Escritorio. Al importar música, mp3, wav, flac y aiff se convierten a OGG con un convertidor incluido; m4a, aac, wma, opus y webm, con FFmpeg. Al abrir, si falta FFmpeg, el Gestor avisa y lo instala en segundo plano: con internet lo descarga de la publicación oficial y, sin internet, usa la copia que trae el portable (por eso pesa 78 MB). Código en codex/gestor-arcade-33, commit 34d8118. Pasaron 133 pruebas y se omitieron 4.

- **Gestor 48:** publicado y en el Escritorio. Configurar RetroBat ahora tiene sub-pestañas Temas, Intros y Música. Se importan carpetas enteras (o archivos) con vista previa, sin reemplazar nada; la intro se activa con su duración real, al azar o se apaga; botón «Intro Tecnotics»; quitar deja respaldo. Código en codex/gestor-arcade-33, commit 8e66333. Pasaron 118 pruebas y se omitieron 4. Plan en `docs/planes/2026-12-01-intros-y-musica.md`.

- **Gestor 47:** publicado y en el Escritorio. Corrige el error «enlace o archivo especial» al elegir la raíz de un disco (por ejemplo C:/) como destino: ahora pide una carpeta (como C:\Sistemas Retrobat) y salta las uniones de Windows. Código en codex/gestor-arcade-33, commit 3380af5. Pasaron 90 pruebas y se omitieron 4.

- **Gestor 46:** publicado y en el Escritorio. Migrar RetroBat ahora copia archivo por archivo: si algo falla, lo copiado se conserva, el error queda en una bitácora del destino (`user/tecnotics-gestor/migraciones`) y se puede retomar con «Verificar migración» sin volver a copiar. Tiene botón «Detener copia». Código en codex/gestor-arcade-33, commit 554c3e1. Pasaron 88 pruebas y se omitieron 4.

- **Gestor 45:** publicado y disponible en el Escritorio. Verificar migración compara instalaciones, respaldos y carpetas de juegos, reconoce sistemas y detecta ROMs de un archivo renombradas. Versión en codex/gestor-arcade-33, commit 0603d6a. Pasaron 69 pruebas y se omitieron 4.

- **Juegos NAOMI:** los dos Capcom Vs. SNK ya funcionan en RetroBat (`roms\naomi`). Bloody Roar 3 (System 246) y Dragon Ball Zenkai Battle Royale (System 357) quedan para TeknoParrot, sin probar. Detalle en `docs/investigacion/2026-11-27-capcom-vs-snk-naomi.md`.

- **Gestor, permisos en discos de otro PC:** se recuperó el acceso a la configuración de RetroBat y a TeknoParrot en el disco revisado. El Gestor ahora distingue un emulador inaccesible de uno ausente al preparar un sistema. Pasaron 66 pruebas y se omitieron 4. Corrección en el commit 96358fb.

- **Gestor 41:** publicado con la pestaña Migrar RetroBat. Compara dos instalaciones, permite copiar sistemas o juegos elegidos con BIOS, fichas y medios, y guarda un respaldo si se elige reemplazar una ROM del destino. Se verificaron siete pruebas de migración y el arranque del portable. [Portable 41](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-41-77af9d7)

- **Gestor Arcade Tecnoticis:** el portable 40 está publicado y su arranque se verificó en GitHub Actions. Se retiró el scraper integrado. Las descargas de fichas y medios se hacen en RetroBat. En **Configurar RetroBat → Temas** se pueden listar temas, exportar e importar ZIP y retirar temas con respaldo. Se protege el activo y la importación con otro nombre conserva el original. [PR #4](https://github.com/mardiles2k18-png/tecnotic_arcade/pull/4) · [Portable 40](https://github.com/mardiles2k18-png/tecnotic_arcade/releases/tag/retrobat-manager-preview-40-a1318d5)
- **Tema AluBrush:** disponible en `main`, con los recursos y el XML verificados. Sigue pendiente la prueba visual en RetroBat.

- **Temas adaptados:** Hypertocera AI, Batocer Club Reloaded, DarkGames y Reload tienen copias ZIP con la marca Tecnotics en la carpeta de temas del Escritorio. Los cuatro pasaron por el importador del Gestor en una instalación temporal.

El [estado general del ecosistema](https://github.com/mardiles2k18-png/tecnotic_arcade/blob/main/docs/estado-proyecto.md) conserva el inventario histórico.

## Próximos pasos

0. En el arcade: abrir el Gestor 62 (se actualiza solo), confirmar que ya no aparece el aviso de ms-gamingoverlay y usar **Biblioteca → Diagnóstico arcade… → Reparar piezas…** en MAME, CPS2, NAOMI 2 y Atomiswave. Probar los juegos reparados y los copiados a FBNeo.

Revisar dist/Diagnostico-MAME-523.csv. Priorizar los cinco fallos detectados con motor definido, después los 134 fallos del núcleo probado con selección automática y los 22 sin confirmar.

1. Probar **Migrar RetroBat** del Gestor 59 con la biblioteca real. Verificar que aparecen las categorías de MAME, copiar una categoría con juegos elegidos y comprobar que abren en RetroBat. Revisar el ZIP padre y las BIOS si algún juego de un set dividido no arranca. Repetir el respaldo de `E:\RetroBat` en `C:\Sistemas Retrobat` y revisar la bitácora y el disco E: si vuelven los errores del 26 de noviembre.
2. Probar la instalación de RetroBat desde el Gestor 59 en un PC limpio y **Complementos de Windows** en el arcade con internet y tras revisión humana. Confirmar el resultado, reiniciar si se solicita y abrir juegos de Windows desde RetroBat.
3. Validar RetroBat en el equipo real. Revisar Fighting y Vertical Arcade en el menú principal (sin duplicados, rutas reconocidas y juegos sin estilo), la importación de intros y música, y los logos y pantallas de carga de los cuatro temas. Probar también importar y retirar un tema.
4. Validar en el equipo dedicado el arranque, el PIN, la restauración del Modo arcade y la edición de Windows. Probar la carga de juegos con TeknoParrot, el aviso de acceso denegado y si admite palanca y cruceta simultáneas.
5. Revisar el PR #4 y verificar el paso de una versión anterior a la 41 desde el actualizador.

## Bloqueos o dudas abiertas

Falta completar las pruebas en el arcade y revisar cómo se ven las cuatro adaptaciones en RetroBat.
