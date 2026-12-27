# Miniverse · Visor del casino

El visor reproduce una jornada del casino. Muestra qué mesas y grupos de máquinas abren, dónde trabaja cada empleado y cómo se mueven los clientes.

## Abrir el visor en Windows

Necesitas Python 3.10 o posterior y Node.js con npm. Desde la raíz del repositorio, elige una de estas opciones.

| Objetivo | Comando |
| --- | --- |
| Elegir un plan de la carpeta [planes](planes/) | `.\iniciar-miniverse.cmd` |
| Generar una jornada con el agente entrenado | `.\iniciar-miniverse.cmd --qlearning` |
| Abrir un plan externo | `.\iniciar-miniverse.cmd "C:\planes\casino-plan.json"` |

La [guía del casino](docs/casino.md) explica el formato de los planes, los controles de reproducción y las pruebas de asientos y llegadas.

## Cómo llega una jornada al visor

1. [El generador](../backend/miniverse_qlearning.py) ejecuta la política de Q-Learning en el simulador y asigna el personal por turnos mediante backtracking. Si eliges un plan guardado, se usan sus asignaciones y visitas.
2. [El exportador](../backend/miniverse_routes.py) valida el plan y calcula las rutas con A* sobre el [plano del casino](demo/public/worlds/casino/world.json).
3. [El visor](demo/src/main.ts) carga la jornada y reproduce los movimientos en el navegador. El generador y el visor comparten los [tiempos de desplazamiento](demo/src/casinoTiming.json).

## Dónde está cada parte del visor

Empieza por [`main.ts`](demo/src/main.ts) para ver cómo se elige una jornada o una prueba. [`casino.ts`](demo/src/casino.ts) prepara el personal, el plano y la cámara.

| Carpeta de `demo/src/` | Qué encontrarás |
| --- | --- |
| [`playback/`](demo/src/playback/) | [`day.ts`](demo/src/playback/day.ts) coordina la jornada. [`clock.ts`](demo/src/playback/clock.ts) lleva el tiempo y busca la franja actual. `schedule.ts` coloca al personal y `visitors.ts` a los clientes. |
| [`scene/`](demo/src/scene/) | `layout.ts` coloca el mobiliario y los puestos de trabajo. `render.ts` decide qué se dibuja delante o detrás de cada mesa. |
| [`people/`](demo/src/people/) | Personajes, orientación al caminar y posturas en los asientos. |
| [`ui/`](demo/src/ui/) | [`playback.ts`](demo/src/ui/playback.ts) conecta los botones y la barra de tiempo con el reloj. Aquí también están el selector de planes, la cámara y los horarios del personal. |
| [`previews/`](demo/src/previews/) | Pruebas de llegadas y asientos. Los recorridos de prueba solo se usan en estas vistas. |
| [`engine/`](demo/src/engine/) | Lienzo, capas, cámara, animación de sprites y búsqueda A* de la prueba de llegadas. |
| [`styles/`](demo/src/styles/) | Estilos de la interfaz. `main.css` indica el orden de carga. |

Python también lee [`world.json`](demo/public/worlds/casino/world.json) y [`casinoTiming.json`](demo/src/casinoTiming.json). Los asientos del plan se identifican por su posición original en la lista `props` del plano. El visor conserva esos índices al ordenar los muebles para dibujarlos.

## Desarrollo

Desde `miniverse/`, ejecuta `npm ci` para instalar las dependencias, `npm run typecheck` para comprobar los tipos y `npm run build` para compilar el visor en `demo/dist/`.

Ejecuta `npm test` para comprobar la pausa y el reinicio en turnos que cruzan medianoche, los giros al caminar, los saltos de hora en las visitas y la visibilidad de las luces de las máquinas.

Usa `npm run dev` para abrir el visor en [localhost:3000](http://localhost:3000). El selector de planes necesita el servidor de desarrollo de Vite, que llama a Python desde [`/api/planes`](demo/vite.config.ts).

Para facilitar la revisión del código, usa nombres descriptivos, condicionales explícitos y bucles separados. Evita los ternarios y las comprensiones de listas.

El motor conserva componentes de Miniverse bajo [licencia MIT](LICENSE).
