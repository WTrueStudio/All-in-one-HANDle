# All-in-one HANDle · Gestión inteligente de un casino

El sistema decide, turno a turno, cuántas mesas y grupos de máquinas abrir, quién trabaja en cada puesto y cómo se desplaza el personal. Puedes seguir la jornada en un visor 2D desde el navegador.

Proyecto final de Inteligencia Artificial de la **Universitat de Barcelona**, por Oriol Morancho, Ignacio Dalmau y Alexander Borda.

![Plano del casino en hora punta en el visor de Miniverse](miniverse/docs/casino-visor.webp)

## Vídeo de la demo

[▶ Ver el vídeo de la demostración](docs/Resultat_IA_proj_All_in_One_Handle_demo.mp4)

## Cómo funciona

| Parte | Qué hace | Código |
| --- | --- | --- |
| Simulador | Genera llegadas, colas y abandonos. Calcula ingresos y costes. | [`simulation/`](backend/simulation/) |
| Q-learning | Decide cuántas mesas y grupos de máquinas abrir en cada turno. | [`reinforcement.py`](backend/algorithms/reinforcement.py) |
| Backtracking | Asigna turnos respetando roles, disponibilidad, horas máximas y descansos. | [`scheduler.py`](backend/algorithms/scheduler.py) y [`backtracking.py`](backend/algorithms/backtracking.py) |
| A\* | Busca el camino más corto entre dos puntos sin atravesar obstáculos. | [`astar.py`](backend/algorithms/astar.py) |
| Generación de jornadas | Integra el simulador, el agente entrenado y la asignación de personal. | [`miniverse_qlearning.py`](backend/miniverse_qlearning.py) |
| Exportación de rutas | Convierte el plan en recorridos para el visor. | [`miniverse_routes.py`](backend/miniverse_routes.py) |
| Miniverse | Muestra a los clientes y al personal durante la jornada. | [`miniverse/`](miniverse/) |

### Arquitectura

Si el agente abre dos mesas más, el simulador calcula cuántos crupieres hacen falta. El planificador busca quién puede cubrir esos puestos y A\* calcula los recorridos. Miniverse reproduce la jornada a partir del JSON generado.

[Diagrama de arquitectura](UML/arquitectura.puml) · [Otros diagramas UML](UML/)

## Requisitos

- Python 3.10 o posterior.
- Node.js con npm para el visor (recomendado a partir de la versión 20).
- Jupyter Notebook, IPython, Matplotlib y NetworkX para los notebooks.
- pytest (opcional para las pruebas de Python).

## Inicio rápido

Clona el repositorio para probar los agentes ya entrenados.

```bash
git clone https://github.com/WTrueStudio/All-in-one-HANDle.git
cd All-in-one-HANDle
```

### Windows

```powershell
.\iniciar-miniverse.cmd
```

Elige un día del 1 al 10 (del 21 al 30 de agosto). El script genera la jornada con demanda normal, instala las dependencias que falten y abre el navegador.

También puedes abrir un plan propio.

```powershell
.\iniciar-miniverse.cmd "C:\planes\casino-plan.json"
```

### Linux y macOS

```bash
python3 -m backend.miniverse_qlearning --scenario normal --partition 3 --day 1
cd miniverse
npm ci
npm run dev
```

Abre [la jornada en el navegador](http://localhost:3000/?prueba=plan-equipo).

La [guía del casino](miniverse/docs/casino.md) explica los controles del visor y el formato del [plan de ejemplo](miniverse/docs/casino-plan.ejemplo.json).

## Entrenamiento y evaluación

El repositorio incluye [nueve agentes](backend/evaluation/agents/), uno por combinación de demanda (`low`, `normal`, `high`) y partición. Cada partición usa 20 días para entrenar y 10 para evaluar.

Desde la raíz, usa `python` o `python3` según tu instalación.

```bash
# Generar otra jornada para el visor
python -m backend.miniverse_qlearning --scenario high --partition 2 --day 3

# Evaluar los nueve agentes y sobrescribir resultats_avaluacio.json
python -m backend.evaluation.evaluate evaluate
```

El generador numera las particiones del **1 al 3** y el entrenamiento, del **0 al 2**. El ejemplo entrena durante 5.000 episodios y **sobrescribe el modelo y su curva de aprendizaje** (`q_normal_p1.json` y `q_normal_p1_curve.json`). Los agentes incluidos usaron 30.000 episodios.

```bash
python -m backend.evaluation.train normal 0 5000
```

## Resultados

Comparamos al agente con un cuadrante fijo de turnos. La [recompensa](backend/simulation/rewards.py) es el beneficio menos **0,42 USD por cada minuto que espera un cliente**.

Un caso se supera si el intervalo de confianza del 95 % de la mejora en recompensa queda por encima de cero y la espera media por cliente aumenta como máximo un minuto.

**Mejora media de la recompensa diaria frente al cuadrante fijo (USD)**

| Demanda | Con imprevistos | Sin imprevistos |
| --- | ---: | ---: |
| Baja | +1.049 | +1.194 |
| Normal | +616 | +547 |
| Alta | +757 | +920 |

Al agrupar los 30 días, los tres niveles de demanda cumplen el criterio. Por separado, lo cumplen **6 de 9 combinaciones** de demanda y partición, tanto con imprevistos como sin ellos.

Con demanda normal e imprevistos, el beneficio diario subió **188 USD** y la espera media bajó de **1,48 a 1,18 minutos por cliente**. Esos 18 segundos menos por cliente explican el resto de la mejora de 616 USD en recompensa.

En algunas particiones, la regla del gerente o el cuadrante fijo obtuvieron más beneficio que el agente.

[Análisis](resultats/agent.ipynb) · [Evaluación completa](backend/evaluation/resultats_avaluacio.json) · [Pruebas del simulador y del backtracking](resultats/README.md)

### Limitaciones

La afluencia procede de un único mes. La duración de las partidas y la espera máxima son supuestos del simulador. El agente solo puede ajustar las aperturas al inicio de cada turno.

## Datos y supuestos

- La **afluencia** se basa en las [entradas por hora de Kangwon Land](backend/dataset/afluencia_horaria_kangwonland_agosto_2026.csv) (Corea del Sur) de agosto de 2026.
- Los **ingresos** se estiman a partir de un informe del Nevada Gaming Control Board.
- Los **salarios** se basan en datos del U.S. Bureau of Labor Statistics.
- La **plantilla y su disponibilidad** se simulan.

Los beneficios son estimaciones del modelo. Las [fuentes del simulador](backend/dataset/fuentes_environment/README.md) explican los cálculos y supuestos.

## Estructura

```text
backend/
  algorithms/    Q-learning, backtracking y A*
  simulation/    entorno del casino y recompensa
  evaluation/    entrenamiento, comparativas y agentes
  dataset/       datos y fuentes
  staffing/      plantilla y disponibilidad del personal
  tests/         pruebas en Python
miniverse/       visor web en TypeScript y Vite
resultats/       experimentos y tablas
docs/            guía y memoria del proyecto
UML/             diagramas de arquitectura y algoritmos
```

## Pruebas

```bash
# Backend, desde la raíz
python -m pytest backend/tests

# Alternativa con la biblioteca estándar de Python
python -m unittest discover -s backend/tests

# Visor, desde la raíz
cd miniverse
npm ci
npm test
npm run typecheck
```

## Créditos y licencia

El visor parte de [Miniverse](https://github.com/ianscott313/miniverse). Sus componentes originales conservan la [licencia MIT](miniverse/LICENSE).
