"""Fase 7: avaluació final de l'agent contra les quatre referències.

Per a cada escenari (low, normal, high) i partició (1, 2, 3):
1. Es carrega l'agent adoptat a la fase 6a amb el seu nombre de nivells.
2. Els llindars de nivell es calculen amb els 20 dies d'entrenament de la partició.
3. Es mesuren 5 polítiques als 10 dies d'avaluació, amb les MATEIXES seeds
   (300.000+, 30 repeticions per dia, D6) i soroll d'ingressos de 0,2:
   agent (greedy), quadrant òptim, constant, aleatòria i regla de gerent.
4. Dues condicions: amb imprevistos (principal, la de l'entrenament) i sense
   imprevistos (secundària, mateixos agents i referències).

Criteri d'èxit D2 (decidit per l'Oriol abans d'avaluar):
- En un escenari i partició, l'agent és millor si l'IC del 95 % de la diferència
  de recompensa per dia (agent - quadrant òptim, n = 10 dies, t = 2,262) és tot
  per sobre de 0 I l'espera per client no empitjora més d'1 minut.
- Globalment és millor si ho compleix en la majoria de casos: >= 5 de 9
  (condició amb imprevistos).
- També s'informa per escenari amb els 30 dies junts (t = 2,045).
D2 només es mesura contra el quadrant; contra les altres referències s'informa
la diferència i el seu IC, sense criteri.

A més, la validació de plantilles: l'acció de cada torn es converteix en
personal (staff_for) i cada dia es passa al backtracking (assign_staff_blocks)
amb la plantilla màxima. Els dies que no es poden cobrir han de ser 0.
LIMITACIÓ: cada dia es comprova per separat, i el descans mínim d'11 h només
actua entre dies diferents. Per tant, aquí el descans no queda comprovat.

Resultat principal i secundari (preregistrat el 2026-12-25):
- Principal: la variant adoptada (A+B), amb D2 sobre els 9 casos.
- La partició 1 s'informa també a part: és l'única neta respecte de la tria
  de la variant (vegeu improvements.py).
- Secundari: els 9 agents de la fase 5, amb els mateixos dies i seeds. No serveix
  per canviar de variant.
- Decisió posterior (2026-12-25, després de veure els resultats): la versió final
  del projecte és l'agent de la fase 5. Vegeu decisio_versio_final al registre.

Ús:
    python -m backend.evaluation.evaluate evaluate           (principal: resultats_fase7.json)
    python -m backend.evaluation.evaluate evaluate_old       (secundari: resultats_fase7_agents_fase5.json)
    python -m backend.evaluation.evaluate train low 0        (entrena la variant adoptada)
"""

import csv
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from backend.algorithms.backtracking import assign_staff_blocks
from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent
from backend.evaluation.baselines import (
    SCENARIOS,
    ConstantPolicy,
    RandomPolicy,
    ShiftSchedulePolicy,
    calibration_seed,
    load_frozen,
    run_episode,
)
from backend.evaluation.manager_rule import ManagerRulePolicy
from backend.evaluation.train import (
    AGENTS_DIR,
    LOG_COLUMNS,
    LOG_FILE,
    agent_number_of_levels,
    find_frozen,
    train_one,
)
from backend.simulation.casino_rl_env import ACTIONS, ROLES, CasinoRLEnv, staff_for
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    NUMBER_OF_FOLDS,
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)
from backend.simulation.rewards import WAIT_PENALTY

EVALUATION_DIR = Path(__file__).resolve().parent
RESULTS_FILE = EVALUATION_DIR / "resultats_fase7.json"
OLD_RESULTS_FILE = EVALUATION_DIR / "resultats_fase7_agents_fase5.json"
DECISION_FILE = EVALUATION_DIR / "validacio_interna" / "decisio.json"

EVALUATION_SEED_BASE = 300_000      # seeds reservades a l'avaluació final
EVALUATION_REPETITIONS = 30         # D6: 30 seeds per dia d'avaluació
REVENUE_VARIATION = 0.2
T_PER_CASE = 2.262                  # t de Student, 9 graus de llibertat (10 dies)
T_PER_SCENARIO = 2.045              # t de Student, 29 graus de llibertat (30 dies)
MAX_WAIT_WORSENING = 1.0            # D2: l'espera per client pot empitjorar com a molt 1 min
MAJORITY = 5                        # D2: majoria = 5 de 9 casos
CLEAN_FOLD = 0                      # partició 1: l'única neta respecte de la tria de la variant
WORKERS = 6                         # casos que se simulen alhora (6 nuclis físics)

POLICIES = ["agent", "quadrant", "constant", "aleatoria", "regla_gerent"]
REFERENCES = ["quadrant", "constant", "aleatoria", "regla_gerent"]
CONDITIONS = [("amb_imprevistos", True), ("sense_imprevistos", False)]
MAIN_CONDITION = "amb_imprevistos"

# Blocs del dia per al backtracking (els 5 torns) i plantilla màxima.
SHIFT_BLOCKS = [("06:00", "10:00"), ("10:00", "14:00"), ("14:00", "18:00"),
                ("18:00", "22:00"), ("22:00", "02:00")]
MAX_HOURS_PER_WORKER = 8
MIN_REST_HOURS = 11                 # només actua entre dies; aquí es valida dia a dia


# ----------------------------------------------------------------------
# Agent adoptat i entorn d'avaluació
# ----------------------------------------------------------------------
VARIANT_TAGS = {"actual": "", "A": "A", "A+B": "AB"}


def adopted_tag():
    """Sufix dels fitxers de l'agent adoptat a la fase 6a ('' si es queda l'actual)."""
    with open(DECISION_FILE, encoding="utf-8") as file:
        adopted = json.load(file)["adopted"]
    return VARIANT_TAGS[adopted]


def load_agent(scenario, fold, tag):
    """Carrega un agent entrenat. Retorna (agent, nombre de nivells de previsió)."""
    name = f"q_{scenario}_p{fold + 1}{('_' + tag) if tag else ''}"
    agent = QLearningAgent(seed=0)
    agent.load(AGENTS_DIR / f"{name}.json")
    levels = agent_number_of_levels(AGENTS_DIR / f"{name}_curve.json")
    return agent, levels


def build_evaluation_env(scenario, fold, number_of_levels, incidents):
    """Entorn d'una partició. Retorna (entorn, dies d'entrenament, dies d'avaluació).

    Els llindars es calculen NOMÉS amb els 20 dies d'entrenament.
    """
    operating_days = build_operating_days(load_hourly_entries())
    training_days, evaluation_days = split_fold(make_folds(operating_days), fold)
    thresholds = compute_level_thresholds(operating_days, training_days, number_of_levels)
    parameters = CasinoParameters(incidents_enabled=incidents, revenue_variation=REVENUE_VARIATION)
    env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=parameters)
    return env, training_days, evaluation_days


def manager_u(scenario, fold):
    """u calibrada de la regla de gerent (additional_references del JSON congelat)."""
    frozen = load_frozen()
    for reference in frozen["additional_references"]:
        if reference["name"] != "regla_gerent":
            continue
        for case in reference["calibration"]["results"]:
            if case["scenario"] == scenario and case["fold"] == fold:
                return case["u"]
    raise ValueError(f"La regla de gerent no està calibrada per a {scenario}, partició {fold}")


# ----------------------------------------------------------------------
# Simulació
# ----------------------------------------------------------------------
METRICS = ["reward", "profit", "wait", "arrivals", "served", "abandoned"]


def empty_day():
    day = {}
    for metric in METRICS:
        day[metric] = 0.0
    return day


def simulate_policies(env, days, policies, seed_base=EVALUATION_SEED_BASE,
                      repetitions=EVALUATION_REPETITIONS, wait_penalty=WAIT_PENALTY):
    """Simula totes les polítiques amb les mateixes seeds.

    policies: {nom: funció(seed) -> política}. La funció rep la seed perquè
    l'aleatòria tingui el seu propi atzar reproduïble a cada simulació.
    Retorna (per_day, actions, trimmed):
      per_day[nom]: llista (un element per dia) de mitjanes de les mètriques;
      actions[nom]: accions de cada dia a la primera repetició;
      trimmed[nom]: persones retallades en total (ha de ser 0).
    """
    per_day = {}
    actions = {}
    trimmed = {}
    for name in policies:
        per_day[name] = []
        actions[name] = []
        trimmed[name] = 0

    for day_index in range(len(days)):
        for name in policies:
            totals = empty_day()
            for repetition in range(repetitions):
                seed = calibration_seed(day_index, repetition, seed_base)
                policy = policies[name](seed)
                reward, infos = run_episode(env, days[day_index], seed, policy, wait_penalty)
                totals["reward"] = totals["reward"] + reward
                for info in infos:
                    totals["profit"] = totals["profit"] + info["profit"]
                    totals["wait"] = totals["wait"] + info["waiting_customer_minutes"]
                    totals["arrivals"] = totals["arrivals"] + info["arrivals"]
                    totals["served"] = totals["served"] + info["served_customers"]
                    totals["abandoned"] = totals["abandoned"] + info["abandoned_customers"]
                    trimmed[name] = trimmed[name] + info["staff_trimmed"]
                if repetition == 0:
                    day_actions = []
                    for info in infos:
                        day_actions.append(info["action"])
                    actions[name].append(day_actions)
            # Mitjana de les repeticions per a aquest dia.
            for metric in METRICS:
                totals[metric] = totals[metric] / repetitions
            per_day[name].append(totals)
    return per_day, actions, trimmed


# ----------------------------------------------------------------------
# Estadística
# ----------------------------------------------------------------------
def mean_and_ci(values, t_value):
    """Mitjana i interval de confiança del 95 % amb t de Student.

    IC = mitjana +- t x s / arrel(n), amb s la desviació estàndard mostral (n - 1).
    """
    n = len(values)
    mean = sum(values) / n
    squares = 0.0
    for value in values:
        squares = squares + (value - mean) ** 2
    deviation = math.sqrt(squares / (n - 1))
    half_width = t_value * deviation / math.sqrt(n)
    return {"n": n, "mean": mean, "low": mean - half_width, "high": mean + half_width}


def wait_per_client(days):
    """Espera per client: suma d'espera / suma d'arribades (no la mitjana de ràtios)."""
    wait = 0.0
    arrivals = 0.0
    for day in days:
        wait = wait + day["wait"]
        arrivals = arrivals + day["arrivals"]
    if arrivals == 0:
        return 0.0
    return wait / arrivals


def day_differences(per_day, metric, policy, reference):
    """Diferència dia a dia (política - referència) d'una mètrica."""
    differences = []
    for index in range(len(per_day[policy])):
        differences.append(per_day[policy][index][metric] - per_day[reference][index][metric])
    return differences


def d2_check(reward_differences, agent_days, quadrant_days, t_value):
    """Aplica D2 a un conjunt de dies. Retorna l'IC, la diferència d'espera i si passa."""
    interval = mean_and_ci(reward_differences, t_value)
    wait_difference = wait_per_client(agent_days) - wait_per_client(quadrant_days)
    passed = interval["low"] > 0 and wait_difference <= MAX_WAIT_WORSENING
    return {"reward_difference": interval, "wait_per_client_difference": wait_difference,
            "passed": passed}


# ----------------------------------------------------------------------
# Validació de plantilles amb el backtracking
# ----------------------------------------------------------------------
def staff_workers(parameters):
    """Plantilla màxima: una persona per plaça de max_staff_by_role, 8 h al dia."""
    workers = []
    for role in ROLES:
        for index in range(parameters.max_staff_by_role[role]):
            workers.append({
                "id": f"{role}-{index}",
                "roles": [role],
                "available": ("06:00", "02:00"),
                "max_hours": MAX_HOURS_PER_WORKER,
                "min_rest_hours": MIN_REST_HOURS,
            })
    return workers


def day_can_be_staffed(day_actions, parameters):
    """Comprova amb el backtracking si les 5 accions d'un dia es poden cobrir."""
    blocks = []
    for shift in range(len(day_actions)):
        tables, groups = ACTIONS[day_actions[shift]]
        staff = staff_for(tables, groups, parameters)
        start, end = SHIFT_BLOCKS[shift]
        blocks.append({"id": shift, "start": start, "end": end,
                       "staff_by_role": staff, "reserve_by_role": {}})
    plan = assign_staff_blocks(staff_workers(parameters), blocks)
    return plan is not None


# ----------------------------------------------------------------------
# Un cas (escenari, partició, condició)
# ----------------------------------------------------------------------
def evaluate_case(scenario, fold, incidents, tag, repetitions=EVALUATION_REPETITIONS):
    agent, levels = load_agent(scenario, fold, tag)
    env, _, evaluation_days = build_evaluation_env(scenario, fold, levels, incidents)
    frozen = find_frozen(scenario, fold)
    manager = ManagerRulePolicy(env, scenario, manager_u(scenario, fold))

    # Cada entrada torna la política que es fa servir en una simulació.
    policies = {
        "agent": lambda seed: GreedyPolicy(agent),
        "quadrant": lambda seed: ShiftSchedulePolicy(frozen["shift_schedule"]),
        "constant": lambda seed: ConstantPolicy(frozen["constant_action"]),
        "aleatoria": lambda seed: RandomPolicy(seed),
        "regla_gerent": lambda seed: manager,   # la mateixa, per comptar els ajustos
    }
    per_day, actions, trimmed = simulate_policies(env, evaluation_days, policies,
                                                  repetitions=repetitions)

    summary = {}
    for name in POLICIES:
        means = {}
        for metric in METRICS:
            total = 0.0
            for day in per_day[name]:
                total = total + day[metric]
            means[metric] = total / len(per_day[name])
        means["wait_per_client"] = wait_per_client(per_day[name])
        summary[name] = means

    comparisons = {}
    for reference in REFERENCES:
        comparisons[reference] = {
            "reward": mean_and_ci(day_differences(per_day, "reward", "agent", reference),
                                  T_PER_CASE),
            "profit": mean_and_ci(day_differences(per_day, "profit", "agent", reference),
                                  T_PER_CASE),
            "wait_per_client": (summary["agent"]["wait_per_client"]
                                - summary[reference]["wait_per_client"]),
        }

    uncovered = 0
    for day_actions in actions["agent"]:
        if not day_can_be_staffed(day_actions, env.parameters):
            uncovered = uncovered + 1

    return {
        "scenario": scenario,
        "fold": fold,
        "incidents": incidents,
        "number_of_levels": levels,
        "evaluation_days": [day.isoformat() for day in evaluation_days],
        "per_day": per_day,
        "summary": summary,
        "comparisons": comparisons,
        "d2": d2_check(day_differences(per_day, "reward", "agent", "quadrant"),
                       per_day["agent"], per_day["quadrant"], T_PER_CASE),
        "agent_actions": [[list(ACTIONS[a]) for a in day] for day in actions["agent"]],
        "staff_trimmed": trimmed,
        "manager_adjusted_shifts": manager.adjusted,
        "manager_decisions": manager.decisions,
        "days_not_staffable": uncovered,
    }


def aggregate_by_scenario(cases):
    """D2 per escenari amb els 30 dies de les 3 particions (t = 2,045)."""
    aggregated = {}
    for scenario in SCENARIOS:
        differences = []
        agent_days = []
        quadrant_days = []
        for case in cases:
            if case["scenario"] != scenario:
                continue
            differences = differences + day_differences(case["per_day"], "reward",
                                                        "agent", "quadrant")
            agent_days = agent_days + case["per_day"]["agent"]
            quadrant_days = quadrant_days + case["per_day"]["quadrant"]
        aggregated[scenario] = d2_check(differences, agent_days, quadrant_days, T_PER_SCENARIO)
    return aggregated


def count_passed(cases):
    """Nombre de casos que compleixen D2."""
    passed = 0
    for case in cases:
        if case["d2"]["passed"]:
            passed = passed + 1
    return passed


def evaluate_all(tag, results_file, label, repetitions=EVALUATION_REPETITIONS):
    """Avaluació completa d'un grup de 9 agents. Desa el JSON i una fila al registre.

    tag: sufix dels agents ('AB' els adoptats, '' els de la fase 5).
    Els casos se simulen en paral·lel. Això no canvia cap resultat: cada cas té
    el seu entorn i les seeds només depenen del dia i de la repetició.
    """
    start = time.time()
    results = {"date": datetime.now().isoformat(timespec="minutes"), "agent_tag": tag,
               "seed_base": EVALUATION_SEED_BASE, "repetitions": repetitions,
               "conditions": {}}
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        # Primer demanem tots els casos; després en recollim els resultats en ordre.
        jobs = {}
        for condition, incidents in CONDITIONS:
            jobs[condition] = []
            for scenario in SCENARIOS:
                for fold in range(NUMBER_OF_FOLDS):
                    jobs[condition].append(pool.submit(evaluate_case, scenario, fold,
                                                       incidents, tag, repetitions))
        for condition, incidents in CONDITIONS:
            cases = []
            for job in jobs[condition]:
                case = job.result()
                print(f"[{condition}] {case['scenario']} partició {case['fold'] + 1} fet",
                      flush=True)
                cases.append(case)
            clean_cases = []
            for case in cases:
                if case["fold"] == CLEAN_FOLD:
                    clean_cases.append(case)
            passed = count_passed(cases)
            results["conditions"][condition] = {
                "cases": cases,
                "by_scenario": aggregate_by_scenario(cases),
                "d2_cases_passed": passed,
                "d2_majority": passed >= MAJORITY,
                "d2_clean_fold_passed": count_passed(clean_cases),   # de 3 (només informatiu)
            }

    with open(results_file, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=1)

    main = results["conditions"][MAIN_CONDITION]
    secondary = results["conditions"]["sense_imprevistos"]
    row = {}
    for column in LOG_COLUMNS:
        row[column] = ""
    row["data"] = datetime.now().isoformat(timespec="minutes")
    row["etiqueta"] = label
    row["wait_penalty"] = WAIT_PENALTY
    row["variacio_ingressos"] = REVENUE_VARIATION
    row["imprevistos"] = True
    row["segons"] = round(time.time() - start)
    row["nota"] = (f"Avaluacio final: agents '{tag or 'fase 5'}', 10 dies d'avaluacio per particio, "
                   f"seeds 300000+, {repetitions} rep. D2 amb imprevistos: "
                   f"{main['d2_cases_passed']}/9 casos (majoria: {main['d2_majority']}). "
                   f"Particio 1 (neta): {main['d2_clean_fold_passed']}/3. "
                   f"Sense imprevistos: {secondary['d2_cases_passed']}/9. "
                   f"Detall a {results_file.name}.")
    with open(LOG_FILE, "a", encoding="utf-8", newline="") as file:
        csv.DictWriter(file, fieldnames=LOG_COLUMNS).writerow(row)
    return results


def train_adopted_case(scenario, fold):
    """Entrena l'agent d'un escenari i una partició amb la variant adoptada a la fase 6a."""
    from backend.evaluation.improvements import VARIANTS
    with open(DECISION_FILE, encoding="utf-8") as file:
        adopted = json.load(file)["adopted"]
    if adopted == "actual":
        # Sense sufix, train_one sobreescriuria els agents de la fase 5.
        print("S'ha quedat la variant actual: els agents ja estan entrenats.")
        return None
    for variant in VARIANTS:
        if variant["name"] == adopted:
            return train_one(scenario, fold, episodes=variant["episodes"],
                             alpha_min=variant["alpha_min"], tag=VARIANT_TAGS[adopted],
                             number_of_levels=variant["levels"],
                             note=f"Variant adoptada {adopted}.")
    raise ValueError(f"Variant desconeguda: {adopted}")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "evaluate":
        evaluate_all(adopted_tag(), RESULTS_FILE, "avaluacio_final_fase7")
    elif command == "evaluate_old":
        evaluate_all("", OLD_RESULTS_FILE, "avaluacio_secundaria_agents_fase5")
    elif command == "train":
        train_adopted_case(sys.argv[2], int(sys.argv[3]))
    else:
        print(__doc__)
