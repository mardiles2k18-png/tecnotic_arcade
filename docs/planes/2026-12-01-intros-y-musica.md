# Intros y música en el Gestor (propuesta para el Gestor 48)

Fecha: 2026-12-01 · Evaluó: Claude con los cuatro roles del equipo.
Código base: rama `codex/gestor-arcade-33` (Gestor 47, commit 3380af5).

## Qué pidió el usuario

Poder pasar videos de intro y música a RetroBat eligiendo una **carpeta**, con
la misma dinámica de otras pestañas (como Temas): ver lo instalado, importar,
quitar y abrir la carpeta.

## Qué existe hoy

En **Configurar RetroBat → Sonido y arranque** hay dos botones sueltos
(`gestor-retrobat.pyw`, funciones `intro` e `importar_musica`):

- **Instalar intro…**: elige *un* MP4, lo copia a
  `emulationstation\.emulationstation\video` y activa la intro en
  `retrobat.ini` (`[SplashScreen]`: `EnableIntro=1`, `RandomVideo=0`,
  `FileName=<video>`).
- **Importar música…**: elige archivos sueltos (`mp3`, `ogg`, `wav`, `flac`) y
  los copia a `emulationstation\.emulationstation\music`.

Faltan: elegir una carpeta entera, ver qué hay instalado, cambiar la intro
activa, intro al azar, apagar la intro, ajustar la duración, escuchar o ver,
y quitar con respaldo.

## Investigador — cómo lo maneja RetroBat

Fuente: [wiki de RetroBat, retrobat.ini](https://wiki.retrobat.org/advanced-features/retrobat.ini)
y [estructura de carpetas](https://wiki.retrobat.org/get-started/retrobat-folder-structure).

- `[SplashScreen]` en `retrobat.ini`: `EnableIntro` (0/1), `FileName`,
  `FilePath` (`default` = carpeta de videos de RetroBat), `RandomVideo` (1 = una
  al azar de la carpeta) y `VideoDuration` en milisegundos (por defecto 6500).
- **Importante:** con 6500 ms, una intro más larga se corta a los 6,5 s. El
  Gestor debe ajustar `VideoDuration` al largo del video.
- La música del menú se toma de la carpeta `music`; RetroBat admite mp3, ogg,
  wav y flac.
- **Por confirmar en una instalación real:** el nombre exacto de la carpeta de
  videos con `FilePath=default` y si RetroBat admite música por sistema
  (subcarpetas, como hace Batocera).

## Jefe de proyecto — alcance

Dentro del Gestor 48:

1. Reemplazar el grupo «Sonido y arranque» de **Configurar RetroBat** por un
   panel **Intros y música** con dos listas (Intros | Música), igual que Temas.
2. **Intros**: lista de videos instalados (nombre, duración, estado «Activa»).
   Botones: *Importar carpeta…*, *Usar esta intro*, *Intro al azar*,
   *Sin intro*, *Ver*, *Quitar…*, *Abrir carpeta*.
3. **Música**: lista de canciones (nombre, formato, tamaño). Botones:
   *Importar carpeta…*, *Importar archivos…*, *Escuchar*, *Quitar…*,
   *Abrir carpeta*.
4. Al importar una carpeta: ventana de vista previa con lo que se va a copiar,
   marcando «ya está» (mismo contenido, se salta) y «nombre repetido» (se
   copia con sufijo, sin pisar nada). Copia con barra de progreso y botón
   para detener, como en Migrar.
5. Botón **Intro Tecnotics**: instala la intro de la marca
   (`arranque/splash/tecnotics-arcade.mp4`) con un clic.

Fuera de alcance por ahora (queda como idea): convertir formatos de video o
audio, recortar o normalizar volumen.

Entrega: portable 48 en `dist/`, acceso en el Escritorio y retiro del anterior.

## Programador y analista — cómo hacerlo

- Lógica nueva en `retrobat/gestor_medios.py` (sin ventanas, se puede probar)
  y la interfaz en `retrobat/gestor_medios_ui.py` (`PanelMedios`), siguiendo
  el patrón `gestor_temas.py` / `gestor_temas_ui.py`.
- Reutilizar `copiar_con_progreso`, `editar_ini` (ya respeta UTF-16 de
  `retrobat.ini`) y `_carpeta_local` (rechaza enlaces y uniones de Windows).
- Duración del video: leerla del propio MP4 (cabecera `mvhd`) sin instalar
  programas extra; si no se puede leer, dejar 6500 y avisar.
- Quitar = mover a `user\tecnotics-gestor\respaldos\medios\<fecha>`, nunca
  borrar. Si se quita la intro activa, apagar la intro en `retrobat.ini`.
- Pruebas primero (`retrobat/test_gestor_medios.py`): escaneo de carpeta con
  subcarpetas, formatos no admitidos, duplicados por contenido, nombre
  repetido con sufijo, edición del ini (activa, al azar, apagada, duración),
  enlaces rechazados y respaldo al quitar.
- Seguridad: solo extensiones permitidas, nunca seguir enlaces, nunca
  sobrescribir, nombres saneados con `nombre_seguro`.

## Diseñador gráfico — cómo se ve

- Misma estética que la lista de Temas: tabla, texto de ayuda debajo y una
  fila de botones. Las dos listas en sub-pestañas «Intros» y «Música» para no
  alargar la pantalla.
- La intro activa se marca con «● Activa» en la columna Estado.
- Texto de ayuda en palabras simples: «La intro se ve al encender RetroBat.
  Recomendado: MP4 en 1920×1080, de 5 a 15 segundos».
- Sin colores nuevos: se usan los de la marca Tecnotics que ya tiene el Gestor.

## Elegir IA

Programarlo: Claude (Opus, esfuerzo medio) o Codex; es una pestaña nueva con
pruebas, sin investigación pesada.
