"""AvaluaciÃ³ final de l'agent contra les quatre referÃ¨ncies.

Per a cada escenari (low, normal, high) i particiÃ³ (1, 2, 3):
1. Es carrega l'agent entrenat amb els 20 dies d'entrenament de la particiÃ³.
2. Els llindars de nivell es calculen amb els 20 dies d'entrenament de la particiÃ³.
3. Es mesuren 5 polÃ­tiques als 10 dies d'avaluaciÃ³, amb les MATEIXES seeds
   (300.000+, 30 repeticions per dia) i soroll d'ingressos de 0,2:
   agent (greedy), quadrant Ã²ptim, constant, aleatÃ²ria i regla de gerent.
4. Dues condicions: amb imprevistos (principal, la de l'entrenament) i sense
   imprevistos (secundÃ ria, mateixos agents i referÃ¨ncies).

Criteri d'Ã¨xit (fixat abans d'avaluar):
- En un escenari i particiÃ³, l'agent Ã©s millor si l'IC del 95 % de la diferÃ¨ncia
  de recompensa per dia (agent - quadrant Ã²ptim, n = 10 dies, t = 2,262) Ã©s tot
  per sobre de 0 I l'espera per client no empitjora mÃ©s d'1 minut.
- Globalment Ã©s millor si ho compleix en la majoria de casos: >= 5 de 9
  (condiciÃ³ amb imprevistos).
- TambÃ© s'informa per escenari amb els 30 dies junts (t = 2,045).
El criteri nomÃ©s es mesura contra el quadrant; contra les altres referÃ¨ncies s'informa
la diferÃ¨ncia i el seu IC, sense criteri.

A mÃ©s, la validaciÃ³ de plantilles: l'acciÃ³ de cada torn es converteix en
personal (staff_for) i cada dia es passa al backtracking (assign_staff_blocks)
amb la plantilla mÃ xima. Els dies que no es poden cobrir han de ser 0.
LIMITACIÃ“: cada dia es comprova per separat, i el descans mÃ­nim d'11 h nomÃ©s
actua entre dies diferents. Per tant, aquÃ­ el descans no queda comprovat.

Ãšs:
    python -m backend.evaluation.evaluate evaluate           (desa resultats_avaluacio.json)
"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from backend.algorithms.scheduler import assign_staff_blocks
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
from backend.evaluation.train import AGENTS_DIR, find_frozen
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
RESULTS_FILE = EVALUATION_DIR / "resultats_avaluacio.json"

EVALUATION_SEED_BASE = 300_000      # seeds reservades a l'avaluaciÃ³ final
EVALUATION_REPETITIONS = 30         # 30 seeds per dia d'avaluaciÃ³
REVENUE_VARIATION = 0.2
T_PER_CASE = 2.262                  # t de Student, 9 graus de llibertat (10 dies)
T_PER_SCENARIO = 2.045              # t de Student, 29 graus de llibertat (30 dies)
MAX_WAIT_WORSENING = 1.0            # l'espera per client pot empitjorar com a molt 1 min
MAJORITY = 5                        # majoria: 5 de 9 casos
WORKERS = 6                         # casos que se simulen alhora (6 nuclis fÃ­sics)

POLICIES = ["agent", "quadrant", "constant", "aleatoria", "regla_gerent"]
REFERENCES = ["quadrant", "constant", "aleatoria", "regla_gerent"]
CONDITIONS = [("amb_imprevistos", True), ("sense_imprevistos", False)]
MAIN_CONDITION = "amb_imprevistos"

# Blocs del dia per al backtracking (els 5 torns) i plantilla mÃ xima.
SHIFT_BLOCKS = [("06:00", "10:00"), ("10:00", "14:00"), ("14:00", "18:00"),
                ("18:00", "22:00"), ("22:00", "02:00")]
MAX_HOURS_PER_WORKER = 8
MIN_REST_HOURS = 11                 # nomÃ©s actua entre dies; aquÃ­ es valida dia a dia


# ----------------------------------------------------------------------
# Agent i entorn d'avaluaciÃ³
# ----------------------------------------------------------------------
def load_agent(scenario, fold):
    """Carrega l'agent entrenat d'un escenari i una particiÃ³."""
    agent = QLearningAgent(seed=0)
    agent.load(AGENTS_DIR / f"q_{scenario}_p{fold + 1}.json")
    return agent


def build_evaluation_env(scenario, fold, incidents):
    """Entorn d'una particiÃ³. Retorna (entorn, dies d'entrenament, dies d'avaluaciÃ³).

    Els llindars es calculen NOMÃ‰S amb els 20 dies d'entrenament.
    """
    operating_days = build_operating_days(load_hourly_entries())
    training_days, evaluation_days = split_fold(make_folds(operating_days), fold)
    thresholds = compute_level_thresholds(operating_days, training_days)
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
    raise ValueError(f"La regla de gerent no estÃ  calibrada per a {scenario}, particiÃ³ {fold}")


# ----------------------------------------------------------------------
# SimulaciÃ³
# ----------------------------------------------------------------------
METRICS = ["reward", "profit", "wait", "arrivals", "served", "abandoned"]


def empty_day():
    day = {}
    for metric in METRICS:
        day[metric] = 0.0
    return day


def simulate_policies(env, days, policies, seed_base=EVALUATION_SEED_BASE,
                      repetitions=EVALUATION_REPETITIONS, wait_penalty=WAIT_PENALTY):
    """Simula totes les polÃ­tiques amb les mateixes seeds.

    policies: {nom: funciÃ³(seed) -> polÃ­tica}. La funciÃ³ rep la seed perquÃ¨
    l'aleatÃ²ria tingui el seu propi atzar reproduÃ¯ble a cada simulaciÃ³.
    Retorna (per_day, actions, trimmed):
      per_day[nom]: llista (un element per dia) de mitjanes de les mÃ¨triques;
      actions[nom]: accions de cada dia a la primera repeticiÃ³;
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
# EstadÃ­stica
# ----------------------------------------------------------------------
def mean_and_ci(values, t_value):
    """Mitjana i interval de confianÃ§a del 95 % amb t de Student.

    IC = mitjana +- t x s / arrel(n), amb s la desviaciÃ³ estÃ ndard mostral (n - 1).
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
    """Espera per client: suma d'espera / suma d'arribades (no la mitjana de rÃ tios)."""
    wait = 0.0
    arrivals = 0.0
    for day in days:
        wait = wait + day["wait"]
        arrivals = arrivals + day["arrivals"]
    if arrivals == 0:
        return 0.0
    return wait / arrivals


def day_differences(per_day, metric, policy, reference):
    """DiferÃ¨ncia dia a dia (polÃ­tica - referÃ¨ncia) d'una mÃ¨trica."""
    differences = []
    for index in range(len(per_day[policy])):
        differences.append(per_day[policy][index][metric] - per_day[reference][index][metric])
    return differences


def success_check(reward_differences, agent_days, quadrant_days, t_value):
    """Aplica el criteri d'Ã¨xit a un conjunt de dies. Retorna l'IC, l'espera i si passa."""
    interval = mean_and_ci(reward_differences, t_value)
    wait_difference = wait_per_client(agent_days) - wait_per_client(quadrant_days)
    passed = interval["low"] > 0 and wait_difference <= MAX_WAIT_WORSENING
    return {"reward_difference": interval, "wait_per_client_difference": wait_difference,
            "passed": passed}


# ----------------------------------------------------------------------
# ValidaciÃ³ de plantilles amb el backtracking
# ----------------------------------------------------------------------
def staff_workers(parameters):
    """Plantilla mÃ xima: una persona per plaÃ§a de max_staff_by_role, 8 h al dia."""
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
# Un cas (escenari, particiÃ³, condiciÃ³)
# ----------------------------------------------------------------------
def evaluate_case(scenario, fold, incidents, repetitions=EVALUATION_REPETITIONS):
    agent = load_agent(scenario, fold)
    env, _, evaluation_days = build_evaluation_env(scenario, fold, incidents)
    frozen = find_frozen(scenario, fold)
    manager = ManagerRulePolicy(env, scenario, manager_u(scenario, fold))

    # Cada entrada torna la polÃ­tica que es fa servir en una simulaciÃ³.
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
        "evaluation_days": [day.isoformat() for day in evaluation_days],
        "per_day": per_day,
        "summary": summary,
        "comparisons": comparisons,
        "success": success_check(day_differences(per_day, "reward", "agent", "quadrant"),
                       per_day["agent"], per_day["quadrant"], T_PER_CASE),
        "agent_actions": [[list(ACTIONS[a]) for a in day] for day in actions["agent"]],
        "staff_trimmed": trimmed,
        "manager_adjusted_shifts": manager.adjusted,
        "manager_decisions": manager.decisions,
        "days_not_staffable": uncovered,
    }


def aggregate_by_scenario(cases):
    """Criteri d'Ã¨xit per escenari amb els 30 dies de les 3 particions (t = 2,045)."""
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
        aggregated[scenario] = success_check(differences, agent_days, quadrant_days, T_PER_SCENARIO)
    return aggregated


def count_passed(cases):
    """Nombre de casos que compleixen el criteri d'Ã¨xit."""
    passed = 0
    for case in cases:
        if case["success"]["passed"]:
            passed = passed + 1
    return passed


def evaluate_all(repetitions=EVALUATION_REPETITIONS):
    """AvaluaciÃ³ completa dels 9 agents. Desa els resultats a RESULTS_FILE.

    Els casos se simulen en paralÂ·lel. AixÃ² no canvia cap resultat: cada cas tÃ©
    el seu entorn i les seeds nomÃ©s depenen del dia i de la repeticiÃ³.
    """
    results = {"date": datetime.now().isoformat(timespec="minutes"),
               "seed_base": EVALUATION_SEED_BASE, "repetitions": repetitions,
               "conditions": {}}
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        # Primer demanem tots els casos; desprÃ©s en recollim els resultats en ordre.
        jobs = {}
        for condition, incidents in CONDITIONS:
            jobs[condition] = []
            for scenario in SCENARIOS:
                for fold in range(NUMBER_OF_FOLDS):
                    jobs[condition].append(pool.submit(evaluate_case, scenario, fold,
                                                       incidents, repetitions))
        for condition, incidents in CONDITIONS:
            cases = []
            for job in jobs[condition]:
                case = job.result()
                print(f"[{condition}] {case['scenario']} particiÃ³ {case['fold'] + 1} fet",
                      flush=True)
                cases.append(case)
            passed = count_passed(cases)
            results["conditions"][condition] = {
                "cases": cases,
                "by_scenario": aggregate_by_scenario(cases),
                "cases_passed": passed,
                "majority_passed": passed >= MAJORITY,
            }
            print(f"[{condition}] Criteri d'Ã¨xit: {passed}/9 casos", flush=True)

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=1)
    return results


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "evaluate":
        evaluate_all()
    else:
        print(__doc__)
