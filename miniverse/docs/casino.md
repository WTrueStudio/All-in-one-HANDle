# Miniverse del casino

## Qué me tenéis que pasar

Copiad [el ejemplo de Casino](casino-plan.ejemplo.json) para el plano compacto o [el ejemplo de Casino 2](casino-2-plan.ejemplo.json) para el plano grande. Rellenad los empleados y las franjas en el orden en que se simulan.

| Campo | Quién lo rellena | Qué poner |
| --- | --- | --- |
| `empleados` | Ignacio | Un ID único por persona, su nombre y dónde empieza. Usad `entrada` o `descanso`. |
| `franjas[].id` | Oriol e Ignacio | La misma etiqueta de franja para la decisión y las asignaciones, por ejemplo `09:00-10:00`. |
| `franjas[].abiertas` | Oriol | Los ID de las mesas y grupos de máquinas abiertos en esa franja. Usad `[]` si todo está cerrado. |
| `franjas[].asignaciones` | Ignacio | Un destino por empleado, usando su ID. Por ejemplo, `"ana": "mesa_1"`. Si se queda en el mismo sitio, repetid el destino. |

**Casino** (`"mapa": "casino"`) mide 36 × 30 casillas. Tiene dos mesas de blackjack, seis de póquer, cuatro bancos dobles verticales a la izquierda, un banco doble horizontal al fondo y una barra en L en la esquina superior derecha. Sus destinos están en el [plano compacto](../demo/public/worlds/casino/world.json).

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

También se puede mandar a un empleado a `entrada` o `descanso`, y a `bar` en Casino. Si asignáis a alguien a una instalación, tiene que figurar en `abiertas` para esa franja. Mantened `"version": 1` y el identificador de vuestro mapa.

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

Abre [Casino](http://localhost:3000/?world=casino&vista=plano) o [Casino 2](http://localhost:3000/?world=casino-2&vista=plano). Puedes pasar de uno a otro con el selector. Arrastra el mapa o enfoca el lienzo y usa las flechas. Usa la rueda o los botones − y + para cambiar el zoom. La primera franja arranca al cargar. Pulsa **Siguiente franja** cuando terminen de caminar. **Cargar prueba de tarde** vuelve a colocar a los empleados en sus posiciones iniciales y aplica las aperturas de la primera franja.

Para usar el plan real, vuelve a ejecutar el comando de Python con el archivo del equipo y recarga el casino. Python escribe `rutas.json` dentro del mundo que indica el campo `mapa`. Si quieres guardar resultados de varias políticas para compararlos, añade `-o resultado-politica.json` al comando.

## Qué devuelve Python

Cada franja incluye una ruta y una distancia por empleado, además de `distancia_total`. Las rutas incluyen la casilla de partida y la de llegada. Cada paso cuesta una casilla y el algoritmo prueba movimientos horizontales y verticales. La distancia Manhattan estima los pasos que faltan si no hubiese obstáculos.

Si el empleado ya está en el destino, la distancia es `0`. Si no puede llegar, la ruta es `[]`, la distancia es `null` y el empleado conserva su posición para la franja siguiente. El total suma los desplazamientos posibles. Para comparar políticas, revisad también las asignaciones con distancia `null`.

La vista y Python leen `walkable` del plano seleccionado. Los recorridos se calculan para cada persona sobre los obstáculos del mapa. Dos empleados pueden compartir una casilla.

## Distribución de Casino 2

La entrada principal está abajo a la derecha. Las 17 columnas del perímetro están alineadas por lados, con seis máquinas alrededor de cada una. Hacia el interior hay filas dobles escalonadas de cuatro a ocho máquinas por lado, con cortes y pasos entre los bancos. En total hay 414 máquinas y 16 mesas, distribuidas alrededor de un centro despejado. El paseo rojo rodea las mesas y conecta con la entrada. El centro y las zonas reservadas para los servicios son espacios de moqueta libre. La circulación del personal usa todos los pasos transitables de la cuadrícula.
