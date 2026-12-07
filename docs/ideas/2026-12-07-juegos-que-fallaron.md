# Idea: «Juegos que fallaron…» y ocultar versiones que no arrancan

Propuesta del 07-12-2026, conversada con Mauricio y todavía sin aprobar.

## 1. Lista de juegos que fallaron (Biblioteca)

RetroBat no tiene un informe de juegos que no arrancan, pero deja estos registros:

- `emulationstation\emulatorLauncher.log`: historial de cada arranque, con `-system`, `-emulator`, `-core`, `-rom` y el final («Process exited with code N»). En juegos de Windows anota «Process : X not running» cuando el juego no abre.
- `emulationstation\.emulationstation\es_launch_stdout.log`: el detalle del emulador, por ejemplo «ROM … is missing» de FBNeo. **Solo guarda el último juego** y se sobrescribe en cada arranque.
- `emulationstation\.emulationstation\es_log.txt`: errores de RetroBat y del scraper (404 «Rom/Iso/Dossier non trouvée», sin nombre de juego).

Aviso: FBNeo termina con código 0 aunque muestre su pantalla de error, así que el código de salida no basta.

Propuesta:
- Leer `emulatorLauncher.log` y listar juego, sistema, emulador, fecha y motivo (no abrió, se cerró al instante o código de error).
- Para no perder el detalle, guardar una copia de `es_launch_stdout.log` después de cada juego que falle. Se podría hacer desde la bienvenida del modo arcade o con un proceso del Gestor.

## 2. Ocultar en RetroBat las versiones que no arrancan

En el disco D: hay 123 archivos CPS que no arrancan, pero de cada uno existe otra versión del mismo juego que sí funciona. El Gestor podría marcarlos `<hidden>true</hidden>` en `gamelist.xml`, con respaldo, para que en el arcade solo se vean juegos que abren.
