# Piezas compartidas en los sistemas arcade (Gestor 61)

## Pregunta

El Gestor 60 reparaba solo la BIOS europea de Neo Geo para Aero Fighters 3. ¿Qué otros sistemas de RetroBat tienen el mismo problema y qué se puede resolver con internet?

## Qué falta en la biblioteca real

Informe de 523 juegos MAME (Gestor 60): de 139 fallos, casi todos son **piezas compartidas** y no daños en el juego. Las más repetidas: `qsound` (42 juegos CPS2), `segabill` y `jvs13551` (Sega), `naomi` y `awbios`, `stvbios`, `coh3002c` (Sony ZN), chips Namco y juegos padre de clones (msh, mvsc, sfa3…). Solo 21 juegos tenían piezas propias malas.

Revisión estática del respaldo `C:\Sistemas Retrobat` con los catálogos oficiales:

| Sistema | Catálogo | Completos | Con piezas pendientes | Armables con chips propios |
|---|---|---|---|---|
| mame | MAME 0.289 | 360 | 135 | 23 piezas (neogeo, naomi, awbios, coh3002c, pgm…) |
| cps1 | FBNeo | 32 | 1 | 1 (pang) |
| cps2 | FBNeo | 203 | 24 | 6 (sfa, mvsc, xmvsf, ddsom, ssf2t, pzloop2) |
| cps3 | FBNeo | 5 | 0 | — |
| fbneo | FBNeo | 1499 | 52 | 5 (cchip, commando…) |
| naomi | MAME (solo BIOS, Flycast) | 129 | 0 | — |
| naomi2 | MAME (solo BIOS) | 0 | 12 | naomi2 |
| atomiswave | MAME (solo BIOS) | 2 | 23 | awbios |

## Fuentes de internet

- **Legales y usadas:** catálogo XML oficial de MAME (por versión, con SHA-256 publicado) y DAT oficial de FinalBurn Neo (GitHub de libretro). Se guardan en `%LOCALAPPDATA%\Tecnotics\Gestor\complementos\piezas`.
- **Repositorio de BIOS de RetroBat** (`RetroBat-Official/retrobat-bios`): solo trae archivos de libre distribución (hash y plugins de MAME, C-BIOS, ScummVM, Dolphin). No contiene `neogeo.zip`, `naomi.zip`, `qsound.zip`, `stvbios.zip` ni BIOS de consolas.
- **ROM gratuitas de mamedev.org:** unos 30 juegos completos; no incluyen BIOS ni dispositivos.
- **Conclusión:** las BIOS y dispositivos comerciales no tienen fuente legal de descarga. El Gestor los arma con chips verificados de los propios archivos del usuario o informa exactamente qué copiar y dónde.

## Reglas aplicadas

- De padres y BIOS se exigen solo las ROM que el juego hereda (`merge` en el catálogo), no el set completo. De los dispositivos, todas.
- En MAME vale la BIOS predeterminada (`biosset default`). FBNeo no marca alternativas: para `neogeo` y `pgm` basta una versión además de los chips fijos.
- Flycast (naomi, naomi2, atomiswave) solo necesita la BIOS en `bios/dc`; los dispositivos de MAME (jvs13551, segadimm, mie) no aplican.
- Destino: MAME → `bios/`, FBNeo/CPS/Neo Geo → `bios/fbneo/`, Flycast → `bios/dc/`.
- Cada chip se verifica (tamaño, CRC y SHA-1 si existe) antes de escribirlo. Un ZIP existente se completa sin quitarle nada y antes se respalda en `user/tecnotics-gestor/respaldos-piezas/`. Los ZIP de los juegos nunca se modifican (sí puede completarse un juego padre de otra versión).
- **FBNeo no exige `qsound`**: los juegos CPS2 que MAME rechaza por esa pieza pueden funcionar en FBNeo. RetroBat no ofrece FBNeo dentro del sistema MAME, así que el Gestor ofrece copiar esos juegos (con su padre) a `roms/fbneo`, sin tocar el original.

## Pendiente

- Prueba en el RetroBat real del arcade: reparar, actualizar la lista y abrir juegos CPS2, Neo Geo (MAME), NAOMI 2 y Atomiswave.
- Comprobar que FBNeo encuentra un juego padre armado en `bios/fbneo` cuando el padre no está junto al juego.
