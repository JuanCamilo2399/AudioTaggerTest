# Grabaciones de los robots UR3, UR10 y UR30

Audio de dos micrófonos y telemetría de tres brazos colaborativos de Universal Robots, grabados el 11 de diciembre de 2026 en dos laboratorios: el UR3 y el UR30 en AIA, y el UR10 en Colivri. Son 53 tomas, unos 47 minutos.

## Dónde están los datos

Los audios, la telemetría y los videos están en Google Drive: https://drive.google.com/drive/folders/1lWywBYnzYSLcIOYAGniHG0yAJX8FolXF?usp=sharing.

| Lugar | Contenido |
|---|---|
| GitHub (esta carpeta) | README, `tomas.csv`, `clips.csv`, y `etiquetas.csv` y `ficha.json` de cada toma |
| Google Drive, `robots_ur/` | Carpeta completa con la data obtenida de las grabaciones de los robots |
| Google Drive, `videos_robots_ur/` | Un MP4 por toma, con el nombre de la toma: el de `UR3/rondas/ronda_1` es `UR3_rondas_ronda_1.mp4` |

Para usar los datos, descarga `robots_ur/` de Drive y ponla en `python/data/robots_ur/`. Las rutas de `clips.csv` parten de esa carpeta.

## Qué hay
1
| Robot | Carpeta | Tomas | Duración | Contenido |
|---|---|---|---|---|
| UR3 | `rondas/` | 5 | 8,9 min | 5 articulaciones, una a la vez, a 20, 30 y 45 °/s |
| UR3 | `rutina_60/` | 27 | 11,1 min | La misma rutina de 7 movimientos a 60 °/s |
| UR3 | `pick_place/` | 1 | 1,3 min | 9 ciclos simulados, sin objeto |
| UR3 | `herramienta/` | 1 | 0,7 min | Brazo quieto; la herramienta se enciende y se apaga 9 veces |
| UR10 | `rondas/` | 5 | 15,5 min | 5 articulaciones, una a la vez, a 20, 30 y 45 °/s |
| UR10 | `pick_place/` | 1 | 1,6 min | 9 ciclos simulados, sin objeto |
| UR30 | `rutina_polyscope/` | 13 | 7,9 min | Un ciclo de 7 movimientos que se repite cada 8,27 s, hecho en PolyScope |

Aparte, `Fondo Laboratorios/` tiene el ruido de fondo de cada laboratorio: `Fondo AIA` y `Fondo Colivri` (este último con el UR10 encendido y quieto). Solo sirven para conocer el ruido del lugar.

## Estructura

```
robots_ur/
  tomas.csv                  una fila por grabación
  clips.csv                  una fila por movimiento y micrófono

  UR3/
    rondas/ronda_1 … ronda_5/
    rutina_60/toma_01 … toma_27/
    pick_place/
    herramienta/
  UR10/
    rondas/ronda_1 … ronda_5/
    pick_place/
  UR30/
    rutina_polyscope/toma_01 … toma_13/
  Fondo Laboratorios/        solo WAV
    Fondo AIA/
    Fondo Colivri/
```

Las tomas de los UR3 y UR10 traen:

| Archivo | Contenido |
|---|---|
| `audio_dbx.wav` | Micrófono 1. WAV mono, 48 kHz, 24 bits, sin procesar |
| `audio_earthworks.wav` | Micrófono 2, con el mismo formato y las mismas muestras |
| `rtde.csv` | Telemetría del robot a 125 Hz (UR3 y UR10) |
| `etiquetas.csv` | Inicio y fin de cada movimiento |
| `ficha.json` | Datos de la toma que guardó el programa de grabación, con los nombres de archivo y los micrófonos actualizados |

Nota: el UR30 solo tiene grabaciones de una rutina de polyscope, sin información de telemetría.

## Equipos

| Equipo | Detalle |
|---|---|
| Robots | UR3 y UR10 (CB3, PolyScope 3.15.8); UR30 (PolyScope 5.25.2) |
| Micrófono 1 | dbx RTA-M |
| Micrófono 2 | Earthworks M30 |
| Interfaz | Universal Audio Volt 2, por ASIO |
| Cámara | Logitech C270, 640×480. 30 cuadros por segundo con el UR3 y el UR10, 15 con el UR30 |

## Movimientos

**Rondas.** Cada ronda tiene 15 movimientos (5 articulaciones × 3 velocidades), con ida, vuelta y 1 s de reposo después de cada una. Las articulaciones (Hombro, Codo, Muñeca 1, Muñeca 2, Muñeca 3) van siempre en el mismo orden.

**Rutina a 60 °/s (UR3).** Las 27 tomas hacen los mismos movimientos, en este orden:

| Nº | Articulación | Desde | Hasta |
|---|---|---|---|
| 1 | Hombro | −90° | −43° |
| 2 | Hombro | −43° | −89° |
| 3 | Codo | −1° | −66° |
| 4 | Codo | −66° | 3° |
| 5 | Muñeca 1 | −90° | −4° |
| 6 | Muñeca 2 | 0° | −90° |
| 7 | Muñeca 2 | −90° | 96° |

**Pick and place.** Fases: `acercarse`, `bajar_a`, `pausa_a`, `subir_a`, `trasladar`, `bajar_b`, `pausa_b`, `subir_b`, `volver` y `reposo`.

**Rutina del UR30.** El ciclo tiene 7 movimientos :

| Nº | Movimiento | 
|---|---|
| 1 | `baja` | 
| 2 | `ajuste` | 
| 3 | `sube` | 
| 4 | `izquierda` | 
| 5 | `izquierda_corta` | 
| 6 | `levanta` | 
| 7 | `regresa` | 

## Etiquetas

| Tomas | De dónde salen las etiquetas |
|---|---|
| Rondas, pick and place y herramienta | Del programa del robot, que anuncia cada movimiento en los registros de RTDE |
| `rutina_60` | De la velocidad de cada articulación en la telemetría |
| UR30 | Del video: cada límite es un momento en que el brazo se detiene. |

Columnas de `etiquetas.csv`:

| Columna | Significado |
|---|---|
| `muestra` | Número del movimiento dentro de la toma. En el pick and place y en el UR30, número del ciclo |
| `articulacion` | `hombro`, `codo`, `muneca1`, `muneca2`, `muneca3`, `varias` o `ninguna` (brazo quieto) |
| `velocidad_grados_s` | Velocidad programada. En rutina_60, la máxima medida. Es 0 con el brazo quieto y está vacía en el UR30 (No se pudo obtener información de Telémetria) |
| `fase` | `ida`, `vuelta`, `reposo`, `movimiento`, `herramienta_encendida`, `herramienta_apagada`, la fase del pick and place o el movimiento del UR30 |
| `desde_grados`, `hasta_grados` | Ángulo al empezar y al terminar, cuando se mueve una sola articulación |
| `audio_inicio_s`, `audio_fin_s` | Segundos desde el inicio del WAV |
| `robot_inicio`, `robot_fin` | Tiempo en el reloj del robot (`timestamp` de `rtde.csv`) |
| `cuadro_inicio`, `cuadro_fin` | Cuadro del video |


## Tablas generales

**`tomas.csv`** tiene 51 filas, una por grabación: carpeta, robot, hora, duración, número de micrófonos, si tiene telemetría, partición y el nombre original de la grabación.

**`clips.csv`** tiene 2684 filas y reúne las etiquetas de todas las tomas. Cada fila es un pedazo de un WAV: dice en qué archivo está, en qué segundo empieza y termina, qué se movía y a qué partición pertenece. No hay un WAV por clip. El mismo movimiento sale dos veces, una por micrófono, con el mismo `clip_id`.

## División de los datos

La división es por rondas completas, para que una misma toma nunca quede en dos grupos:

| Partición | Rondas del UR3 y del UR10 |
|---|---|
| `entrenamiento` | 1, 2 y 3 |
| `validacion` | 4 |
| `prueba` | 5 |

La columna `pliegue` (1 a 5) sirve para rotar las rondas en validación cruzada. Los demás conjuntos no tienen partición asignada.

## Antes de usar los datos

- **Tonos:** cada toma tiene un tono puro al inicio y otro al final, para sincronizar con audio, telemetria y video.
- **Duración:** cada articulación tarda distinto en moverse.