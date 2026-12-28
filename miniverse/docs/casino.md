# Casino · Miniverse

[Ver el plano en hora punta](casino-visor.webp)

Ejecuta `iniciar-miniverse.cmd` desde la raíz del proyecto. En **Cargar jornada**, elige un plan y pulsa **Iniciar jornada**. Puedes consultar la **Guía del visor** en cualquier momento.

El cielo del reloj cambia con la hora simulada. En el plano general, M identifica una mesa y G un grupo de máquinas. El número después del punto indica cuántos clientes están sentados. Desmarca **Etiquetas** para ver el mobiliario y los personajes sin esos indicadores. Abre **Horarios del personal** y pulsa la tarea de alguien de turno para seguirlo con la cámara.

## Qué me tenéis que pasar

Usad [el plan de ejemplo](casino-plan.ejemplo.json) como plantilla del JSON que recibe el visor. La [jornada de afluencia baja](../planes/Jornada%20de%20prueba%20-%20afluencia%20baja.json) cubre de 06:00 a 02:00 con 15 empleados de prueba. Incluid los empleados y las franjas en orden cronológico, también si el día cruza la medianoche.

| Campo | Quién lo rellena | Qué poner |
| --- | --- | --- |
| `empleados` | Ignacio | Un ID único por persona, su nombre y dónde empieza. Usad `descanso` para el personal en sala o `control_personal` para quien se incorpora de guardia. |
| `franjas[].id` | Oriol e Ignacio | El rango horario en formato `HH:MM-HH:MM`, por ejemplo `09:00-10:00` o `23:00-00:00`. Para mostrar un cierre, indicad una franja con todas las instalaciones cerradas y el personal fuera de turno. |
| `franjas[].abiertas` | Oriol | Lista de instalaciones que quedaron abiertas al aplicar la decisión. Por ejemplo, `["taula_1", "grup_4", "grup_9"]`. Usad `[]` cuando todas estén cerradas. |
| `franjas[].taules`, `franjas[].grups` | Oriol | Alternativa a `abiertas` para abrir por orden de ID. Por ejemplo, con `taules: 8` se abren de `taula_1` a `taula_8`. |
| `franjas[].asignaciones` | Ignacio | Incluid el ID de cada empleado con su destino, por ejemplo `"ana": "taula_1"`. Usad `null` si está fuera de turno y `"control_personal"` si debe esperar en el control de turnos. |

**Casino** (`"mapa": "casino"`) mide 113 × 54 casillas. Desde la entrada norte se llega al control de turnos y a la sala de personal, arriba a la derecha. Hay tres bancos de máquinas al oeste, dos al sureste y dos pits de mesas al este. Los bancos del sureste son más grandes y dejan una casilla de paso junto a la pared inferior. El bar está al suroeste. En cada pit hay dos filas de cinco mesas. Los crupieres y el supervisor acceden desde el pasillo interior. Cada grupo contiene cinco máquinas por lado, pegadas espalda con espalda. Las filas de mesas dejan dos casillas entre mesas y hasta la pared derecha. Los ID siguen la posición física. Las mesas se numeran por pit, fila y columna. Los grupos se numeran por banco y de izquierda a derecha. Las unidades abiertas conservan su color y llevan un indicador verde. Las cerradas se muestran en gris.

El [plano de Casino](../demo/public/worlds/casino/world.json) incluye el tamaño, la matriz booleana `walkable` y los elementos en `destinos`. Cada elemento indica su tipo, las celdas que ocupa y la casilla de acceso del empleado. `pit` identifica la isla de cada mesa y `banco` la fila doble de cada grupo. La huella de una sala incluye su interior. Las huellas de las mesas y los bancos son obstáculos.

Los bancos dejan una casilla libre a cada lado del pasillo central. Cada máquina tiene un taburete en el borde exterior de su fila. El color de las máquinas sigue el orden de los grupos y alterna azul, verde petróleo, violeta y granate. Cada mesa indica su `juego` y número de plazas (`places`). Póquer tiene dos taburetes delante y tres a cada lado, con el puesto del crupier centrado detrás. Ruleta tiene tres delante y dos a la derecha, en L junto a las apuestas. Blackjack tiene cinco plazas alrededor del arco y deja libre el lado del crupier.

También se puede mandar a un empleado a `entrada` o `descanso`. Hay dos puestos junto a la entrada (`seguretat_1`, `seguretat_2`) y un puesto de supervisión al extremo este de cada pit (`supervisor_1`, `supervisor_2`). Las asignaciones a mesas o grupos requieren que la unidad esté abierta en esa franja. Mantened `"version": 1` y `"mapa": "casino"`.

Oriol pasa a Ignacio los puestos necesarios por rol y las aperturas efectivas. El simulador devuelve `open_tables` y `open_machine_group_ids` al final de la franja. Convertid el número de mesas en IDs desde `taula_1` y cada ID de grupo en `grup_N`. El resultado de `assign_staff_blocks` agrupa los IDs de los trabajadores por bloque y rol. Para cada franja, Ignacio indica el destino del plano de cada persona de ese bloque. Varios empleados pueden compartir un destino de seguridad o supervisión.

## Cargar el plan del equipo

Guardad el JSON con el nombre que os resulte cómodo. En Windows, ejecutad este comando desde la raíz del proyecto con la ruta del archivo.

```powershell
.\iniciar-miniverse.cmd "C:\planes\casino-plan.json"
```

El comando valida el plan, calcula los recorridos con A* y abre la reproducción del equipo en el mismo visor. Si el servidor ya está en marcha, ejecutad este comando y abrid la [reproducción del equipo](http://localhost:3000/?prueba=plan-equipo). Recargad esa página para leer una versión nueva.

```powershell
python -B -m backend.miniverse_routes "C:\planes\casino-plan.json" --equipo
```

El archivo generado es `miniverse/demo/public/worlds/casino/rutas-equipo.json`. Se guarda localmente y las pruebas de mañana y tarde usan sus propios archivos. Repetid la conversión con el JSON de origen cuando cambie el plano o el horario.

## Reproducir el agente Q-Learning

Para generar una jornada con el agente entrenado y abrirla en Miniverse, ejecutad desde la raíz del proyecto:

```powershell
.\iniciar-miniverse.cmd --qlearning
```

Por defecto usa el agente `normal`, partición 3, el primer día de evaluación y una semilla fija. El generador aplica la política greedy, convierte las cinco acciones en aperturas de mesas y grupos, asigna el personal por rol y usa las llegadas muestreadas por el simulador para animar a los clientes: entran, esperan un asiento disponible, juegan y salen. Las visitas que no encuentran una instalación abierta o asiento dentro de la espera máxima no aparecen en el visor. El archivo resultante es `miniverse/demo/public/worlds/casino/rutas-equipo.json`.

El generador sortea visitas de **2 a 4 horas simuladas**, con mayor frecuencia alrededor de **2 h 45 min**. La duración incluye los trayectos y la espera. Si llega la hora de cierre, el cliente se levanta con tiempo para salir antes de las 02:00. El rango es un supuesto del visor, inspirado en un estudio de Australia Meridional que observó una visita media de **2 h 42 min** entre usuarios habituales de máquinas. [Informe para la Independent Gambling Authority](https://www.researchgate.net/publication/277870726_The_Relevance_and_Role_of_Gaming_Machine_Games_and_Game_Features_on_the_Play_of_Problem_Gamblers_REPORT_Prepared_for_Independent_Gambling_Authority_South_Australia_EGM_games_and_game_features)

También se puede generar la reproducción manualmente y elegir otro escenario, partición o día de evaluación:

```powershell
python -B -m backend.miniverse_qlearning --scenario high --partition 2 --day 3
```

`--day` empieza en 1 dentro de los días de evaluación de la partición. `--seed` selecciona la semilla. Cada ejecución reemplaza `rutas-equipo.json`. Si queréis conservar una jornada para compararla después, usad `--output` con otro nombre, por ejemplo `--output jornada-high-p2-d3.json`.

## Reproducir la jornada

La [jornada de afluencia alta](../planes/Jornada%20de%20prueba%20-%20afluencia%20alta.json) simula 1.351 visitas con 75 empleados repartidos en tres turnos. Abre hasta 16 mesas y 25 grupos de máquinas durante el pico nocturno.

Guarda nuevos planes en `miniverse/planes/` y aparecerán en la lista sin reiniciar. El reloj avanza por las franjas del JSON y cruza la medianoche. Usa **Pausar** para detener la reproducción, mueve la ficha de la cronología para ir a una hora concreta o pulsa **Reiniciar** para volver al inicio. A velocidad **1×**, una hora del casino dura 20 segundos en pantalla. El selector va de **0,25×** a **16×**.

La jornada de ejemplo incluye visitas de prueba repartidas durante el día. El reloj controla su entrada, el recorrido al asiento, el tiempo de juego y la salida.

Para reproducir las visitas de una jornada del equipo, incluid la lista `clientes` en el JSON del plan. Cada registro lleva un `id` único, la `instalacion` y cuatro marcas en minutos desde el inicio de la jornada, con decimales si los necesitáis. Por ejemplo, si el plan empieza a las 06:00, este cliente entra a las 06:02 y sale a las 06:42.

```json
{"id": "cliente_1", "instalacion": "grup_3", "llegada": 2, "sentado": 12, "seLevanta": 34, "salida": 42}
```

El exportador asigna un taburete libre y calcula la ruta desde la entrada con A*. Al levantarse, el visitante recorre el camino de vuelta. Clientes y personal caminan al mismo ritmo. El visor conserva las horas de asiento de los planes importados y puede adelantar el inicio de la caminata o retrasar la salida si el trayecto necesita más tiempo del indicado en el JSON.

Puedes preparar las rutas y arrancar el visor manualmente con Python 3.10+ y Node.js instalados.

```powershell
python -B -m unittest discover -s backend/tests -v
python -B -m backend.miniverse_routes "miniverse/planes/Jornada de prueba - afluencia baja.json" --stdout
python -B -m backend.miniverse_routes miniverse/docs/casino-plan.ejemplo.json
python -B -m backend.miniverse_routes miniverse/docs/casino-plan.turno-corto.json -o miniverse/demo/public/worlds/casino/rutas-turno-corto.json
cd miniverse
npm ci
npm run build
npm run dev
```

## Pruebas de animación

Abre [la prueba de asientos](http://localhost:3000/?prueba=asiento) para ver a los visitantes en una mesa de póquer, una de blackjack y una de ruleta. En póquer se reparten las cartas de los jugadores antes de mostrar las comunitarias. Usa **Ver máquinas** para ver las animaciones de los visitantes en los taburetes. El parámetro `personaje` permite usar un mismo personaje en toda la prueba. [Ejemplo con Nova](http://localhost:3000/?personaje=nova)

El reparto incluye a Lucía (Argentina), Kenji (Japón), Amina (Marruecos) y Kwame (Ghana), junto con Morty, Dexter, Nova y Rio. La prueba mixta coloca al reparto completo tanto en mesas como en máquinas.

El visor ya incluye las imágenes. Si editas los personajes, [seated.py](../scripts/seated.py) define las posturas y los gestos comunes. El orden de las filas y los 12 fotogramas de cada animación deben coincidir con [seats.ts](../demo/src/people/seats.ts).

Para regenerar las imágenes necesitas Pillow. Estos comandos se ejecutan desde la raíz del repositorio y sobrescriben las imágenes correspondientes.

| Personajes | Comando |
| --- | --- |
| Lucía, Kenji, Amina y Kwame | `python miniverse/scripts/draw-casino-visitors.py` |
| Morty, Dexter, Nova y Rio, solo las posturas en los asientos | `python miniverse/scripts/draw-seated-citizens.py` |
| Solo Nova | `python miniverse/scripts/draw-seated-citizens.py nova` |

La prueba de llegadas arranca al cargar y muestra a 14 visitantes entrar por la puerta principal y sentarse en mesas y máquinas durante 30 segundos. Cada repetición baraja a los ocho visitantes para repartirlos por el casino. El contador indica cuántos han entrado y cuántos se han sentado. [Prueba de llegadas](http://localhost:3000/?prueba=llegadas)

En la prueba de asientos, **Iniciar reproducción** carga el turno de ejemplo en el visor. El [turno de mañana](http://localhost:3000/?prueba=manana&vista=plano) y el [turno de tarde](http://localhost:3000/?prueba=turno-corto&vista=plano) también se pueden abrir directamente.

La cámara se adapta al tamaño de la ventana y el botón **Pantalla completa** amplía la vista. Arrastra el mapa o enfoca el lienzo y usa las flechas. Usa la rueda o los botones − y + para cambiar el zoom.

## Qué devuelve Python

Cada franja incluye una ruta y una distancia por empleado, además de `distancia_total`. Las rutas incluyen la casilla de partida y la de llegada. Cada paso cuesta una casilla y el algoritmo prueba movimientos horizontales y verticales. La distancia Manhattan estima los pasos que faltan si no hubiese obstáculos.

Si el empleado ya está en el destino, la distancia es `0`. Si está fuera de turno, se oculta en el plano y reaparece desde su ubicación inicial al incorporarse. Si no puede llegar, la ruta es `[]`, la distancia es `null` y el empleado conserva su posición para la franja siguiente. El total suma los desplazamientos posibles. Para comparar políticas, revisad también las asignaciones con distancia `null`.

La vista y Python leen `walkable` del plano del casino. Los recorridos se calculan para cada persona sobre los obstáculos del mapa. Dos empleados pueden compartir una casilla.
