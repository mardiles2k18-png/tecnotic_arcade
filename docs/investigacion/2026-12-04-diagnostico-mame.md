# Diagnóstico MAME en el Gestor 60

## Resultado en el disco de prueba

El registro de RetroBat identificó el núcleo libretro MAME y la pieza ausente sfix.sfix al abrir Aero Fighters 3 (sonicwi3.7z). Con la BIOS europea de Neo Geo preparada a partir de cuatro piezas presentes en archivos locales y verificadas por tamaño, CRC y SHA-1, el mismo núcleo MAME 0.289 ejecutó 600 fotogramas y terminó correctamente. La ROM conservó su SHA-256. La prueba acredita el arranque en ese motor. Los mandos, el audio y una partida completa requieren una prueba de juego.

## Criterios incorporados

- Un ZIP o 7z legible puede seguir necesitando un conjunto padre, BIOS, dispositivo o disco CHD. La revisión del contenedor y el arranque se muestran por separado. [Documentación de MAME](https://docs.mamedev.org/usingmame/aboutromsets.html)
- RetroBat admite distintos motores y ajustes por juego. Los fallos se atribuyen al motor probado y las selecciones automáticas ambiguas se indican en el diagnóstico. [Guía MAME de RetroBat](https://wiki.retrobat.org/systems-and-emulators/supported-game-systems/arcade/mame)
- La reparación de Aero Fighters 3 reutiliza datos locales, comprueba sus identificadores y respeta cualquier BIOS previa. [Definiciones de Neo Geo en MAME 0.289](https://github.com/mamedev/mame/blob/mame0289/src/mame/snk/neogeo.cpp)
- Una copia MAME puede proporcionar piezas a otros juegos. El Gestor conserva los archivos que podrían ser compartidos y utiliza las pruebas de arranque al recomendar qué versión mostrar en la colección.

## Uso

En Biblioteca, abrir **Diagnóstico MAME…**. Buscar por título o archivo. **Revisar lista** comprueba los contenedores y, cuando está disponible, la auditoría del emulador. **Probar selección** o **Probar lista** ejecuta una prueba breve de cada copia en un directorio temporal. El informe CSV incluye el motor, el resultado y el mensaje obtenido. La prueba se limita a los motores compatibles y puede detenerse entre juegos.
