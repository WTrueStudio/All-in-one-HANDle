# Miniverse del casino

## Qué me tenéis que pasar

Copiad [el ejemplo de Casino](casino-plan.ejemplo.json) para el plano compacto o [el ejemplo de Casino 2](casino-2-plan.ejemplo.json) para el plano grande. Rellenad los empleados y las franjas en el orden en que se simulan.

| Campo | Quién lo rellena | Qué poner |
| --- | --- | --- |
| `empleados` | Ignacio | Un ID único por persona, su nombre y dónde empieza. En Casino, usad `descanso` para el personal en sala o `control_personal` para quien se incorpora de guardia. En Casino 2, usad `descanso` o `entrada`. |
| `franjas[].id` | Oriol e Ignacio | La misma etiqueta de franja para la decisión y las asignaciones, por ejemplo `09:00-10:00`. |
| `franjas[].taules`, `franjas[].grups` | Oriol | En Casino, cantidades de mesas (0–20) y grupos (0–25). Por ejemplo, con `taules: 8` se abren de `taula_1` a `taula_8`. |
| `franjas[].abiertas` | Oriol | En Casino 2, los ID de las mesas y grupos de máquinas abiertos en esa franja. Usad `[]` si todo está cerrado. |
| `franjas[].asignaciones` | Ignacio | Un destino por empleado. Por ejemplo, `"ana": "taula_1"` en Casino. Si se queda en el mismo sitio, repetid el destino. |

**Casino** (`"mapa": "casino"`) mide 113 × 54 casillas. Desde la entrada norte se llega al control de turnos y a la sala de personal, arriba a la derecha. Hay tres bancos de máquinas al oeste, dos al sureste y dos pits de mesas al este. Los bancos del sureste son más grandes y dejan una casilla de paso junto a la pared inferior. El bar está al suroeste. En cada pit hay dos filas de cinco mesas. Los crupieres y el supervisor acceden desde el pasillo interior. Cada grupo contiene cinco máquinas por lado, pegadas espalda con espalda. Las filas de mesas dejan dos casillas entre mesas y hasta la pared derecha. Los ID siguen la posición física. Las mesas se numeran por pit, fila y columna. Los grupos se numeran por banco y de izquierda a derecha. Las unidades abiertas conservan su color y llevan un indicador verde. Las cerradas se muestran en gris.

El [plano de Casino](../demo/public/worlds/casino/world.json) incluye el tamaño, la matriz booleana `walkable` y los elementos en `destinos`. Cada elemento indica su tipo, las celdas que ocupa y la casilla de acceso del empleado. `pit` identifica la isla de cada mesa y `banco` la fila doble de cada grupo. La huella de una sala incluye su interior. Las huellas de las mesas y los bancos son obstáculos.

Los bancos dejan una casilla libre a cada lado del pasillo central. Cada máquina tiene un taburete en el borde exterior de su fila. El color de las máquinas sigue el orden de los grupos y alterna azul, verde petróleo, violeta y granate. Cada mesa indica su `juego` y número de plazas (`places`). Póquer tiene dos taburetes delante y tres a cada lado, con el puesto del crupier centrado detrás. Ruleta tiene tres delante y dos a la derecha, en L junto a las apuestas. Blackjack tiene cinco plazas alrededor del arco y deja libre el lado del crupier.

**Casino 2** (`"mapa": "casino-2"`) mantiene el plano de 92 × 66 casillas. Los ID de sus instalaciones figuran en la tabla y en el [plano grande](../demo/public/worlds/casino-2/world.json).

| ID | Instalación |
| --- | --- |
| `mesa_1` a `mesa_4` | Ruletas |
| `blackjack_1` a `blackjack_10` | Mesas de blackjack |
| `poquer_1`, `poquer_2` | Póquer |
| `maquinas_1` | Bancos del oeste |
| `maquinas_2` | Bancos del norte |
| `maquinas_3` | Bancos del este |
| `maquinas_4` | Bancos del sur |

También se puede mandar a un empleado a `entrada` o `descanso`. En Casino hay dos puestos junto a la entrada (`seguretat_1`, `seguretat_2`) y dos entre las mesas (`supervisor_1`, `supervisor_2`). Las asignaciones a mesas o grupos requieren que la unidad esté abierta en esa franja. Mantened `"version": 1` y el identificador de vuestro mapa.

Oriol pasa a Ignacio los puestos necesarios por rol junto con la decisión de apertura. Ignacio los convierte en asignaciones a personas concretas. Para Miniverse basta el JSON de ejemplo con las aperturas y asignaciones juntas.

## Cómo probarlo

Desde la raíz del proyecto, con Python 3.10+ y Node.js instalados:

```powershell
python -B -m unittest discover -s backend/tests -v
python -B -m backend.miniverse_routes miniverse/docs/casino-plan.ejemplo.json
python -B -m backend.miniverse_routes miniverse/docs/casino-plan.turno-corto.json -o miniverse/demo/public/worlds/casino/rutas-turno-corto.json
python -B -m backend.miniverse_routes miniverse/docs/casino-2-plan.ejemplo.json
python -B -m backend.miniverse_routes miniverse/docs/casino-2-plan.turno-corto.json -o miniverse/demo/public/worlds/casino-2/rutas-turno-corto.json
cd miniverse
npm ci
npm run build --workspace=packages/core
npm run dev
```

Abre [Casino](http://localhost:3000/?world=casino) para ver a los nuevos visitantes en una mesa de póquer, una de blackjack y una de ruleta. En póquer se reparten las cartas de los jugadores antes de mostrar las comunitarias. Usa **Ver máquinas** para ver las animaciones de los visitantes en los taburetes. El parámetro `personaje` permite usar un mismo personaje en toda la prueba. [Ejemplo con Nova](http://localhost:3000/?world=casino&personaje=nova)

Con Pillow instalado, ejecuta `python miniverse/scripts/draw-casino-citizens.py` desde la raíz del proyecto para regenerar los nuevos visitantes y los uniformes del personal. Los empleados cambian de uniforme según su destino al avanzar la franja. Los atlas originales de Morty, Dexter, Nova y Rio se regeneran con `python miniverse/scripts/draw-seated-citizens.py`.

En la prueba de llegadas, pulsa **Iniciar llegadas** para ver a 14 visitantes entrar por la puerta principal y sentarse en mesas y máquinas durante 30 segundos. Cada repetición elige a sus visitantes al azar de un catálogo de 26 clientes. El contador indica cuántos han entrado y cuántos se han sentado. [Prueba de llegadas](http://localhost:3000/?world=casino&prueba=llegadas)

**Iniciar simulación** retira a los jugadores de prueba y arranca la primera franja. El [enlace directo a la prueba de mañana](http://localhost:3000/?world=casino&prueba=manana&vista=plano) inicia esa franja al cargar. Puedes usar el selector para abrir [Casino 2](http://localhost:3000/?world=casino-2&vista=plano). En Casino la cámara se adapta al tamaño de la ventana y el botón **Pantalla completa** amplía la vista. Arrastra el mapa o enfoca el lienzo y usa las flechas. Usa la rueda o los botones − y + para cambiar el zoom. Pulsa **Siguiente franja** cuando terminen de caminar. **Cargar prueba de tarde** vuelve a colocar a los empleados en sus posiciones iniciales y aplica las aperturas de la primera franja.

Para usar el plan real, vuelve a ejecutar el comando de Python con el archivo del equipo y recarga el casino. Python escribe `rutas.json` dentro del mundo que indica el campo `mapa`. Si quieres guardar resultados de varias políticas para compararlos, añade `-o resultado-politica.json` al comando.

## Qué devuelve Python

Cada franja incluye una ruta y una distancia por empleado, además de `distancia_total`. Las rutas incluyen la casilla de partida y la de llegada. Cada paso cuesta una casilla y el algoritmo prueba movimientos horizontales y verticales. La distancia Manhattan estima los pasos que faltan si no hubiese obstáculos.

Si el empleado ya está en el destino, la distancia es `0`. Si no puede llegar, la ruta es `[]`, la distancia es `null` y el empleado conserva su posición para la franja siguiente. El total suma los desplazamientos posibles. Para comparar políticas, revisad también las asignaciones con distancia `null`.

La vista y Python leen `walkable` del plano seleccionado. Los recorridos se calculan para cada persona sobre los obstáculos del mapa. Dos empleados pueden compartir una casilla.

## Distribución de Casino 2

La entrada principal está abajo a la derecha. Las 17 columnas del perímetro están alineadas por lados, con seis máquinas alrededor de cada una. Hacia el interior hay filas dobles escalonadas de cuatro a ocho máquinas por lado, con cortes y pasos entre los bancos. En total hay 414 máquinas y 16 mesas, distribuidas alrededor de un centro despejado. El paseo rojo rodea las mesas y conecta con la entrada. El centro y las zonas reservadas para los servicios son espacios de moqueta libre. La circulación del personal usa todos los pasos transitables de la cuadrícula.
