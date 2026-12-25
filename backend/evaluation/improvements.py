"""Millores de l'agent: validació interna de tres variants i sostre.

Tot el que hi ha aquí ho va decidir l'Oriol el 2026-12-08, ABANS d'executar
res i de veure cap resultat (queda registrat a registre_experiments.csv):

1. Variants, ordenades de més simple a més complexa:
     actual: 3 nivells de previsió, alfa mínima 0,02, 30.000 episodis
     A:      5 nivells de previsió, alfa mínima 0,02, 30.000 episodis
     A+B:    5 nivells de previsió, alfa mínima 0,01, 60.000 episodis
   No es toquen les accions, la recompensa ni les referències congelades.

2. Validació interna, només amb la partició 1. Els seus 20 dies d'entrenament
   (11-30 d'agost) es parteixen en 14 per entrenar (11-24) i 6 per comparar
   (25-30). Els dies d'avaluació de la partició 1 (1-10 d'agost) NO es fan
   servir per a res. Els llindars de nivell es calculen només amb els 14 dies.
   LIMITACIÓ: aquests 20 dies són els d'avaluació de les particions 2 (11-20)
   i 3 (21-30). Per això la tria de la variant només és neta a la partició 1.

3. Regla d'adopció (fixada abans de veure resultats): una variant s'adopta
   només si millora en més d'un 1 % la que hi ha adoptada als 6 dies de
   validació. Si no, ens quedem la més simple. Concreció:
   - la millora d'una variant és la mitjana, sobre els 3 escenaris, de la
     millora relativa de la recompensa mitjana per dia;
   - es recorren les variants de més simple a més complexa: A es compara amb
     l'actual; A+B es compara amb la que hi hagi adoptada en aquell moment
     (l'actual si A no ha passat, A si ha passat).

4. Sostre: per a cada dia de validació, el millor horari fix (5 accions) per
   a AQUELL dia, triat coneixent-ne la previsió. Es tria amb seeds de
   calibratge i es mesura amb les mateixes seeds de validació que l'agent,
   així la tria no queda afavorida per la sort. Diu fins on es podria arribar
   aprofitant la previsió exacta: si l'agent ja hi és a prop, no val la pena
   continuar millorant-lo.

Seeds: entrenament 0..99.999 (com sempre), calibratge del sostre 100.000+,
validació interna 400.000+ (un rang nou que no toca els 300.000+ reservats
a l'avaluació final).

Ús (cada escenari es pot llançar en una terminal diferent, en paral·lel):
    python -m backend.evaluation.improvements validate low
    python -m backend.evaluation.improvements validate normal
    python -m backend.evaluation.improvements validate high
    python -m backend.evaluation.improvements decide
    python -m backend.evaluation.improvements train_adopted low     (i normal, high)
"""

import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent, train
from backend.evaluation.baselines import (
    SCENARIOS,
    ShiftSchedulePolicy,
    best_shift_schedule,
    calibration_seed,
    run_episode,
)
from backend.evaluation.train import (
    AGENTS_DIR,
    LOG_COLUMNS,
    LOG_FILE,
    find_frozen,
    state_coverage,
    train_one,
    visit_summary,
)
from backend.simulation.casino_rl_env import ACTIONS, CasinoRLEnv
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    NUMBER_OF_FOLDS,
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)
from backend.simulation.rewards import WAIT_PENALTY, shift_reward

EVALUATION_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVALUATION_DIR / "validacio_interna"

VALIDATION_FOLD = 0                 # partició 1 (índex 0)
INNER_VALIDATION_DAYS = 6           # els 6 últims dies d'entrenament es reserven per comparar
VALIDATION_SEED_BASE = 400_000      # seeds noves, només per a la validació interna
VALIDATION_REPETITIONS = 30         # 30 seeds per dia, com a l'avaluació final (D6)
CEILING_REPETITIONS = 10            # seeds de calibratge per triar l'horari de cada dia
ADOPTION_THRESHOLD = 0.01           # cal millorar més d'un 1 % per adoptar una variant
GAMMA = 1.0

# De més simple a més complexa. 'tag' és el sufix dels fitxers dels agents.
VARIANTS = [
    {"name": "actual", "tag": "actual", "levels": 3, "alpha_min": 0.02, "episodes": 30000},
    {"name": "A", "tag": "A", "levels": 5, "alpha_min": 0.02, "episodes": 30000},
    {"name": "A+B", "tag": "AB", "levels": 5, "alpha_min": 0.01, "episodes": 60000},
]


# ----------------------------------------------------------------------
# Dies i entorn de la validació interna
# ----------------------------------------------------------------------
def inner_split(training_days):
    """Parteix els dies d'entrenament en (14 per entrenar, 6 per comparar).

    Ordenem per data i reservem els 6 ÚLTIMS dies: així es valida amb dies
    posteriors als d'entrenament, com passaria fent servir l'agent de debò.
    """
    ordered = sorted(training_days)
    cut = len(ordered) - INNER_VALIDATION_DAYS
    return ordered[:cut], ordered[cut:]


def build_inner_env(scenario, number_of_levels):
    """Entorn per a la validació interna de la partició 1.

    Retorna (entorn, dies de la previsió, dies per entrenar, dies per comparar).
    Els llindars de nivell es calculen NOMÉS amb els 14 dies d'entrenament interns.
    """
    operating_days = build_operating_days(load_hourly_entries())
    training_days, _ = split_fold(make_folds(operating_days), VALIDATION_FOLD)
    inner_training, inner_validation = inner_split(training_days)
    thresholds = compute_level_thresholds(operating_days, inner_training, number_of_levels)
    parameters = CasinoParameters(incidents_enabled=True, revenue_variation=0.2)
    env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=parameters)
    return env, operating_days, inner_training, inner_validation


# ----------------------------------------------------------------------
# Mesurar una política dia a dia
# ----------------------------------------------------------------------
def empty_totals():
    return {"reward": 0.0, "profit": 0.0, "wait": 0.0, "arrivals": 0, "runs": 0}


def add_day(totals, env, day, day_index, policy, wait_penalty=WAIT_PENALTY,
            seed_base=VALIDATION_SEED_BASE, repetitions=VALIDATION_REPETITIONS):
    """Simula un dia amb totes les seves seeds i ho suma a 'totals'.

    Retorna la recompensa mitjana d'aquest dia. La seed depèn només de la
    posició del dia (day_index) i de la repetició: totes les polítiques veuen
    exactament els mateixos clients (comparació aparellada).
    """
    day_reward = 0.0
    for repetition in range(repetitions):
        seed = calibration_seed(day_index, repetition, seed_base)
        reward, infos = run_episode(env, day, seed, policy, wait_penalty)
        day_reward = day_reward + reward
        totals["reward"] = totals["reward"] + reward
        for info in infos:
            totals["profit"] = totals["profit"] + info["profit"]
            totals["wait"] = totals["wait"] + info["waiting_customer_minutes"]
            totals["arrivals"] = totals["arrivals"] + info["arrivals"]
        totals["runs"] = totals["runs"] + 1
    return day_reward / repetitions


def summarize(totals, per_day):
    """Passa de sumes a mitjanes per dia, i l'espera a minuts per client (D2)."""
    runs = totals["runs"]
    wait_per_client = 0.0
    if totals["arrivals"] > 0:
        wait_per_client = totals["wait"] / totals["arrivals"]
    return {
        "reward": totals["reward"] / runs,
        "profit": totals["profit"] / runs,
        "wait_customer_minutes": totals["wait"] / runs,
        "wait_per_client": wait_per_client,
        "per_day": per_day,
    }


def evaluate_by_day(env, days, policy, wait_penalty=WAIT_PENALTY,
                    seed_base=VALIDATION_SEED_BASE, repetitions=VALIDATION_REPETITIONS):
    """Mesura una política als dies donats. Inclou la recompensa de cada dia."""
    totals = empty_totals()
    per_day = []
    for day_index in range(len(days)):
        day_mean = add_day(totals, env, days[day_index], day_index, policy,
                           wait_penalty, seed_base, repetitions)
        per_day.append(day_mean)
    return summarize(totals, per_day)


# ----------------------------------------------------------------------
# Variants i sostre
# ----------------------------------------------------------------------
def train_variant(scenario, variant, wait_penalty=WAIT_PENALTY):
    """Entrena una variant amb els 14 dies i la mesura amb els 6 de validació."""
    start = time.time()
    env, _, inner_training, inner_validation = build_inner_env(scenario, variant["levels"])
    agent = QLearningAgent(alpha_min=variant["alpha_min"], gamma=GAMMA, seed=0)

    def reward_function(info):
        return shift_reward(info, wait_penalty)

    curve = train(env, agent, inner_training, variant["episodes"], reward_function)
    result = evaluate_by_day(env, inner_validation, GreedyPolicy(agent), wait_penalty)

    # Desem l'agent i la corba per poder-los mirar després.
    RESULTS_DIR.mkdir(exist_ok=True)
    name = f"validacio_{scenario}_{variant['tag']}"
    agent.save(RESULTS_DIR / f"{name}.json")
    with open(RESULTS_DIR / f"{name}_curve.json", "w", encoding="utf-8") as file:
        # Com a train.py, desem quants nivells de previsió fa servir l'agent.
        json.dump({"block": 500, "curve": curve, "number_of_levels": variant["levels"],
                   "alpha_min": variant["alpha_min"], "episodes": variant["episodes"]},
                  file, indent=1)

    states, pairs, few = visit_summary(agent)
    result["states_visited"] = states
    result["pairs_visited"] = pairs
    result["pairs_under_20_visits"] = few
    # Cobertura: estats assolibles amb els 14 dies d'entrenament que l'agent no ha vist.
    result["coverage"] = state_coverage(agent, env, inner_training)
    result["seconds"] = round(time.time() - start)
    return result


def compute_ceiling(scenario, wait_penalty=WAIT_PENALTY):
    """Sostre: el millor horari fix per a CADA dia de validació, coneixent-ne la previsió.

    Per a cada dia fem el mateix que amb el quadrant de referència (taula de
    torn x acció, enumeració amb pressupost i validació dels 5 millors), però
    només amb aquell dia. La tria es fa amb seeds de calibratge; després es
    mesura amb les seeds de validació, les mateixes que l'agent.
    """
    env, operating_days, _, inner_validation = build_inner_env(scenario, 3)
    totals = empty_totals()
    per_day = []
    schedules = []
    for day_index in range(len(inner_validation)):
        day = inner_validation[day_index]
        schedule, _ = best_shift_schedule(env, operating_days, env.thresholds, scenario,
                                          [day], wait_penalty, repetitions=CEILING_REPETITIONS)
        schedules.append(schedule)
        day_mean = add_day(totals, env, day, day_index, ShiftSchedulePolicy(schedule),
                           wait_penalty)
        per_day.append(day_mean)
    result = summarize(totals, per_day)
    result["schedules"] = []
    for schedule in schedules:
        units = []
        for action in schedule:
            units.append(list(ACTIONS[action]))
        result["schedules"].append(units)
    return result


def frozen_schedule_on_validation(scenario, wait_penalty=WAIT_PENALTY):
    """Quadrant congelat de la partició 1 mesurat als 6 dies de validació.

    NOMÉS INFORMATIU: aquest quadrant es va calibrar amb els 20 dies
    d'entrenament, que inclouen aquests 6, així que aquí juga amb avantatge.
    """
    env, _, _, inner_validation = build_inner_env(scenario, 3)
    frozen = find_frozen(scenario, VALIDATION_FOLD)
    return evaluate_by_day(env, inner_validation, ShiftSchedulePolicy(frozen["shift_schedule"]),
                           wait_penalty)


def validate_scenario(scenario):
    """Entrena i mesura les 3 variants, el sostre i el quadrant d'un escenari.

    Desa validacio_interna/resultats_<escenari>.json i escriu les files al registre.
    """
    results = {"scenario": scenario, "date": datetime.now().isoformat(timespec="minutes"),
               "variants": {}}
    for variant in VARIANTS:
        print(f"[{scenario}] variant {variant['name']} ...", flush=True)
        results["variants"][variant["name"]] = train_variant(scenario, variant)
        print(f"[{scenario}]   recompensa {results['variants'][variant['name']]['reward']:.1f}",
              flush=True)
    print(f"[{scenario}] sostre ...", flush=True)
    results["ceiling"] = compute_ceiling(scenario)
    results["frozen_schedule"] = frozen_schedule_on_validation(scenario)

    RESULTS_DIR.mkdir(exist_ok=True)
    with open(RESULTS_DIR / f"resultats_{scenario}.json", "w", encoding="utf-8") as file:
        json.dump(results, file, indent=1)
    log_scenario(results)
    return results


# ----------------------------------------------------------------------
# Regla d'adopció
# ----------------------------------------------------------------------
def relative_improvement(mean_rewards, candidate, reference):
    """Mitjana, sobre els escenaris, de (candidata - referència) / |referència|.

    mean_rewards: {escenari: {nom de variant: recompensa mitjana per dia}}.
    """
    total = 0.0
    for scenario in mean_rewards:
        old = mean_rewards[scenario][reference]
        new = mean_rewards[scenario][candidate]
        total = total + (new - old) / abs(old)
    return total / len(mean_rewards)


def decide_variant(mean_rewards, threshold=ADOPTION_THRESHOLD):
    """Aplica la regla d'adopció. Retorna (nom adoptat, passos de la decisió)."""
    adopted = VARIANTS[0]["name"]
    steps = []
    for variant in VARIANTS[1:]:
        gain = relative_improvement(mean_rewards, variant["name"], adopted)
        accepted = gain > threshold
        steps.append({"candidate": variant["name"], "compared_with": adopted,
                      "improvement_percent": round(gain * 100, 3), "adopted": accepted})
        if accepted:
            adopted = variant["name"]
    return adopted, steps


def decide():
    """Llegeix els resultats dels 3 escenaris, aplica la regla i ho registra."""
    mean_rewards = {}
    for scenario in SCENARIOS:
        with open(RESULTS_DIR / f"resultats_{scenario}.json", encoding="utf-8") as file:
            results = json.load(file)
        mean_rewards[scenario] = {}
        for name in results["variants"]:
            mean_rewards[scenario][name] = results["variants"][name]["reward"]
    adopted, steps = decide_variant(mean_rewards)
    decision = {"date": datetime.now().isoformat(timespec="minutes"),
                "threshold_percent": ADOPTION_THRESHOLD * 100,
                "mean_rewards": mean_rewards, "steps": steps, "adopted": adopted}
    with open(RESULTS_DIR / "decisio.json", "w", encoding="utf-8") as file:
        json.dump(decision, file, indent=1)

    text = []
    for step in steps:
        verdict = "s'adopta" if step["adopted"] else "no s'adopta"
        text.append(f"{step['candidate']} vs {step['compared_with']}: "
                    f"{step['improvement_percent']:+.2f} % -> {verdict}")
    write_log_row({"etiqueta": "validacio_interna_decisio", "particio": 1,
                   "nota": "Regla: adoptar si millora > 1 % (mitjana dels 3 escenaris, "
                           "6 dies de validacio). " + "; ".join(text)
                           + f". Variant adoptada: {adopted}."})
    return decision


def variant_by_name(name):
    for variant in VARIANTS:
        if variant["name"] == name:
            return variant
    raise ValueError(f"Variant desconeguda: {name}")


def train_adopted(scenario):
    """Torna a entrenar els agents d'un escenari (3 particions) amb la variant adoptada.

    Ara sí amb els 20 dies d'entrenament de cada partició, com els agents originals.
    Si s'ha quedat l'actual, no cal fer res: ja tenim els agents.
    """
    with open(RESULTS_DIR / "decisio.json", encoding="utf-8") as file:
        adopted = json.load(file)["adopted"]
    variant = variant_by_name(adopted)
    if variant["name"] == VARIANTS[0]["name"]:
        print("S'ha quedat la variant actual: els agents ja estan entrenats.")
        return
    for fold in range(NUMBER_OF_FOLDS):
        print(f"[{scenario}] partició {fold + 1} amb la variant {variant['name']} ...", flush=True)
        train_one(scenario, fold, episodes=variant["episodes"], alpha_min=variant["alpha_min"],
                  gamma=GAMMA, tag=variant["tag"], number_of_levels=variant["levels"],
                  note=f"Variant adoptada {variant['name']} a la validacio interna.")


# ----------------------------------------------------------------------
# Registre d'experiments
# ----------------------------------------------------------------------
def write_log_row(values):
    """Afegeix una fila al registre d'experiments (les columnes que falten queden buides)."""
    row = {}
    for column in LOG_COLUMNS:
        row[column] = ""
    row["data"] = datetime.now().isoformat(timespec="minutes")
    for key in values:
        row[key] = values[key]
    with open(LOG_FILE, "a", encoding="utf-8", newline="") as file:
        csv.DictWriter(file, fieldnames=LOG_COLUMNS).writerow(row)


def log_scenario(results):
    """Una fila per variant i una per al sostre."""
    scenario = results["scenario"]
    schedule = results["frozen_schedule"]
    ceiling = results["ceiling"]
    for variant in VARIANTS:
        result = results["variants"][variant["name"]]
        write_log_row({
            "etiqueta": f"validacio_{variant['tag']}_{scenario}",
            "escenari": scenario,
            "particio": 1,
            "episodis": variant["episodes"],
            "alpha_min": variant["alpha_min"],
            "gamma": GAMMA,
            "wait_penalty": WAIT_PENALTY,
            "variacio_ingressos": 0.2,
            "imprevistos": True,
            "estats_visitats": result["states_visited"],
            "parelles_visitades": result["pairs_visited"],
            "parelles_menys_20_visites": result["pairs_under_20_visits"],
            "agent_recompensa": round(result["reward"], 1),
            "quadrant_recompensa": round(schedule["reward"], 1),
            "agent_benefici": round(result["profit"], 1),
            "agent_espera_min_dia": round(result["wait_customer_minutes"], 1),
            "agent_espera_per_client": round(result["wait_per_client"], 2),
            "quadrant_benefici": round(schedule["profit"], 1),
            "quadrant_espera_min_dia": round(schedule["wait_customer_minutes"], 1),
            "quadrant_espera_per_client": round(schedule["wait_per_client"], 2),
            "segons": result["seconds"],
            "nota": (f"Validacio interna particio 1: 14 dies entrenament, 6 validacio (25-30 ago), "
                     f"seeds 400000+, 30 rep. nivells_previsio={variant['levels']}. "
                     f"estats_assolibles={result['coverage']['reachable']}, "
                     f"no_visitats={len(result['coverage']['missing'])}. "
                     f"Sostre {ceiling['reward']:.1f}. Quadrant nomes informatiu "
                     f"(calibrat amb dies que inclouen els de validacio)."),
        })
    write_log_row({
        "etiqueta": f"sostre_{scenario}",
        "escenari": scenario,
        "particio": 1,
        "wait_penalty": WAIT_PENALTY,
        "variacio_ingressos": 0.2,
        "imprevistos": True,
        "nota": (f"Sostre: millor horari fix de cada dia de validacio coneixent-ne la previsio "
                 f"(triat amb seeds de calibratge, mesurat amb les de validacio). "
                 f"Recompensa {ceiling['reward']:.1f}, benefici {ceiling['profit']:.1f}, "
                 f"espera per client {ceiling['wait_per_client']:.2f} min."),
    })


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "validate":
        validate_scenario(sys.argv[2])
    elif command == "decide":
        print(json.dumps(decide(), indent=1))
    elif command == "train_adopted":
        train_adopted(sys.argv[2])
    else:
        print(__doc__)
