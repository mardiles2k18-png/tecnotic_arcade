# Convertir la música a OGG al pasarla a RetroBat

Fecha: 2026-12-01 · Investigó: Claude (rol investigador y programador).
Pedido: que el Gestor convierta mp3 y otros audios comunes a OGG al
importarlos. Si falta algún complemento: incluirlo en el ejecutable para usarlo
sin internet, o descargarlo en segundo plano y avisar al usuario.

## Qué acepta RetroBat

Según el [wiki de RetroBat](https://wiki.retrobat.org/get-started/retrobat-folder-structure),
la música del menú puede estar en **mp3, ogg, wav y flac**. Toca al azar lo
que hay en `music` y en sus subcarpetas. Con la opción «solo música del
sistema», usa la subcarpeta de cada consola (por ejemplo `music\3do`).

Por eso el mp3 no hace falta convertirlo para que suene. Igual conviene
pasarlo a OGG: es el formato que trae RetroBat y deja todo uniforme. Los
formatos que RetroBat **no** acepta (m4a, aac, wma, opus) sí necesitan
conversión obligatoria.

## Opciones evaluadas

| Convertidor | Qué lee | Peso | Sin internet |
|---|---|---|---|
| **libsndfile** (por medio de `soundfile`) | mp3, wav, flac, ogg, aiff | **2,4 MB** | Sí, va dentro del ejecutable |
| FFmpeg | casi todo (m4a, aac, wma, opus, video) | 80 a 220 MB | Solo si se incluye o ya se descargó |
| oggenc | wav, flac (no mp3) | 1 a 3 MB | Sí, pero no lee mp3 |

## Prueba en este PC

- `soundfile` 0.13.1 trae libsndfile 1.2.2, que lee MP3 y escribe OGG
  Vorbis.
- Una canción mp3 de 3 minutos se convirtió a OGG Vorbis en **1,5 s**, con
  la duración intacta (180,0 s) y 44,1 kHz estéreo (lo confirmó ffprobe).
- Un m4a dio «Format not recognised»: para ese tipo de archivo se necesita
  FFmpeg.
- El FFmpeg instalado aquí (build completa) pesa 222 MB.

## Recomendación

1. **Incluir libsndfile en el ejecutable** (2,4 MB; numpy ya viene en el
   portable). Así mp3, wav y flac se convierten a OGG sin internet y sin
   instalar nada.
2. **FFmpeg como complemento opcional**, solo para m4a, aac, wma y opus:
   - Al abrir el Gestor se revisa si está en
     `%LOCALAPPDATA%\Tecnotics\Gestor\complementos\ffmpeg`.
   - Si falta y hay internet, se descarga en segundo plano desde una
     publicación oficial, se comprueba su suma de verificación y se guarda
     solo `ffmpeg.exe`. El Gestor muestra un aviso: «Se está instalando el
     complemento FFmpeg para convertir audios m4a, aac, wma y opus».
   - Si no hay internet, esos archivos aparecen en la vista previa como
     «Necesita el complemento FFmpeg (sin internet)». Los demás se convierten
     igual.
   - Incluir FFmpeg dentro del ejecutable haría que el portable pase de unos
     40 MB a 120–260 MB. Solo vale la pena si el arcade nunca tendrá internet
     y se usan esos formatos.
3. Ajustes de conversión: OGG Vorbis, misma frecuencia y canales, calidad
   alta (`compression_level` 0,3 a 0,4). Los ogg se copian tal cual.
4. En la vista previa, la columna «Qué pasará» dice «Se convertirá a OGG».
   Para no convertir dos veces lo mismo, se guarda un registro
   (`user\tecnotics-gestor\musica-convertida.json`) con la huella de cada
   original y el nombre del OGG que generó.
5. Licencias: libsndfile es LGPL y se usa como DLL aparte, lo que está
   permitido. De FFmpeg conviene descargar una build LGPL.

## Cambios en el código (Gestor 49)

- `gestor_medios.py`: en el plan de música, el estado pasa a «convertir» con
  el nombre `.ogg`. Se agregan `convertir_a_ogg(origen, destino, avanzar)` con
  `soundfile` y la vía FFmpeg para los formatos extra.
- `gestor_complementos.py` (nuevo): detecta, descarga y verifica FFmpeg en
  segundo plano, y avisa en la barra de estado.
- `compilar_portable.py`: agregar `--collect-binaries soundfile` (o
  `--add-binary` del DLL `_soundfile_data`).
- Pruebas: conversión mp3, wav y flac a OGG, archivo dañado, m4a sin FFmpeg,
  registro que evita convertir dos veces, y descarga simulada del
  complemento.
