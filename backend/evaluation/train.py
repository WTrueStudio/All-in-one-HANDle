"""Entrenament de l'agent i registre d'experiments.

Cada crida a train_one():
1. construeix l'entorn d'un escenari i una partició (només dies d'entrenament);
2. entrena l'agent de Q-Learning;
3. el compara ràpidament amb les referències congelades als dies
   d'entrenament (amb seeds de verificació, no les d'avaluació final);
4. desa l'agent (taula Q) i la corba d'aprenentatge;
5. afegeix una fila a registre_experiments.csv.

Ús:  python -m backend.evaluation.train low 0 30000 [variacio_ingressos] [nota]
"""

import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from backend.algorithms.reinforcement import GreedyPolicy, QLearningAgent, train
from backend.evaluation.baselines import (
    VERIFICATION_SEED_BASE,
    ConstantPolicy,
    RandomPolicy,
    ShiftSchedulePolicy,
    calibration_seed,
    load_frozen,
    run_episode,
)
from backend.simulation.casino_rl_env import ACTIONS, CasinoRLEnv
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    NUMBER_OF_LEVELS,
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)
from backend.simulation.rewards import WAIT_PENALTY, shift_reward

EVALUATION_DIR = Path(__file__).resolve().parent
AGENTS_DIR = EVALUATION_DIR / "agents"
LOG_FILE = EVALUATION_DIR / "registre_experiments.csv"
LOG_COLUMNS = [
    "data", "etiqueta", "escenari", "particio", "episodis", "alpha_min", "gamma",
    "epsilon_inicial", "epsilon_final", "wait_penalty", "variacio_ingressos",
    "imprevistos", "estats_visitats", "parelles_visitades", "parelles_menys_20_visites",
    "agent_recompensa", "quadrant_recompensa", "constant_recompensa",
    "aleatoria_recompensa", "agent_benefici", "agent_espera_min_client",
    "quadrant_benefici", "quadrant_espera_min_client", "segons", "nota",
]
QUICK_CHECK_REPETITIONS = 5


def build_env(scenario, fold, revenue_variation=0.2, incidents=True,
              number_of_levels=NUMBER_OF_LEVELS):
    """Entorn d'un escenari i una partició. Retorna (entorn, dies d'entrenament).

    number_of_levels: nivells de previsió de l'estat (3 l'agent actual, 5 la variant A).
    """
    operating_days = build_operating_days(load_hourly_entries())
    training_days, _ = split_fold(make_folds(operating_days), fold)
    thresholds = compute_level_thresholds(operating_days, training_days, number_of_levels)
    parameters = CasinoParameters(incidents_enabled=incidents, revenue_variation=revenue_variation)
    env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=parameters)
    return env, training_days


def evaluate_policy(env, days, policy, wait_penalty=WAIT_PENALTY,
                    seed_base=VERIFICATION_SEED_BASE, repetitions=QUICK_CHECK_REPETITIONS):
    """Mitjanes per dia de recompensa, benefici i espera d'una política."""
    reward_total = 0.0
    profit_total = 0.0
    wait_total = 0.0
    count = 0
    for day_index in range(len(days)):
        for repetition in range(repetitions):
            seed = calibration_seed(day_index, repetition, seed_base)
            reward, infos = run_episode(env, days[day_index], seed, policy, wait_penalty)
            reward_total = reward_total + reward
            for info in infos:
                profit_total = profit_total + info["profit"]
                wait_total = wait_total + info["waiting_customer_minutes"]
            count = count + 1
    return {
        "reward": reward_total / count,
        "profit": profit_total / count,
        "wait": wait_total / count,
    }


def visit_summary(agent):
    """Quants estats i parelles s'han visitat i quantes parelles tenen menys de 20 visites."""
    states = set()
    few = 0
    for (state, action), count in agent.visits.items():
        states.add(state)
        if count < 20:
            few = few + 1
    return len(states), len(agent.visits), few


def describe_policy(agent):
    """Retorna una llista (estat, acció preferida, unitats, Q, visites) per a cada estat vist.

    Per a cada estat agafem l'acció amb més Q entre les que s'han provat.
    """
    best = {}
    for (state, action), value in agent.q.items():
        if state not in best or value > best[state][1]:
            best[state] = (action, value)
    rows = []
    for state in sorted(best):
        action, value = best[state]
        rows.append((state, action, ACTIONS[action], value, agent.visits[(state, action)]))
    return rows


def find_frozen(scenario, fold):
    """Referències congelades d'un escenari i una partició."""
    frozen = load_frozen()
    for result in frozen["results"]:
        if result["scenario"] == scenario and result["fold"] == fold:
            return result
    raise ValueError(f"No hi ha referències congelades per a {scenario}, partició {fold}")


def train_one(scenario, fold, episodes=30000, alpha_min=0.02, gamma=1.0,
              revenue_variation=0.2, incidents=True, wait_penalty=WAIT_PENALTY,
              note="", tag="", seed=0, number_of_levels=NUMBER_OF_LEVELS):
    """Entrena un agent, el compara amb les referències i ho registra tot."""
    start = time.time()
    env, training_days = build_env(scenario, fold, revenue_variation, incidents,
                                   number_of_levels)
    agent = QLearningAgent(alpha_min=alpha_min, gamma=gamma, seed=seed)

    def reward_function(info):
        return shift_reward(info, wait_penalty)

    curve = train(env, agent, training_days, episodes, reward_function)

    # Comparació ràpida als dies d'entrenament, amb les mateixes seeds per a tots.
    frozen = find_frozen(scenario, fold)
    agent_result = evaluate_policy(env, training_days, GreedyPolicy(agent), wait_penalty)
    schedule_result = evaluate_policy(
        env, training_days, ShiftSchedulePolicy(frozen["shift_schedule"]), wait_penalty
    )
    constant_result = evaluate_policy(
        env, training_days, ConstantPolicy(frozen["constant_action"]), wait_penalty
    )
    random_result = evaluate_policy(
        env, training_days, RandomPolicy(VERIFICATION_SEED_BASE), wait_penalty
    )
    seconds = time.time() - start

    # Desem l'agent i la corba.
    AGENTS_DIR.mkdir(exist_ok=True)
    name = f"q_{scenario}_p{fold + 1}{('_' + tag) if tag else ''}"
    agent.save(AGENTS_DIR / f"{name}.json")
    with open(AGENTS_DIR / f"{name}_curve.json", "w", encoding="utf-8") as file:
        # Guardem també la configuració: a l'avaluació cal saber quants nivells
        # de previsió feia servir l'agent per tornar a calcular els mateixos llindars.
        json.dump({"block": 500, "curve": curve, "number_of_levels": number_of_levels,
                   "alpha_min": alpha_min, "episodes": episodes}, file, indent=1)

    # Fila al registre d'experiments.
    states, pairs, few = visit_summary(agent)
    row = {
        "data": datetime.now().isoformat(timespec="minutes"),
        "etiqueta": name,
        "escenari": scenario,
        "particio": fold + 1,
        "episodis": episodes,
        "alpha_min": alpha_min,
        "gamma": gamma,
        "epsilon_inicial": agent.epsilon_start,
        "epsilon_final": agent.epsilon_end,
        "wait_penalty": wait_penalty,
        "variacio_ingressos": revenue_variation,
        "imprevistos": incidents,
        "estats_visitats": states,
        "parelles_visitades": pairs,
        "parelles_menys_20_visites": few,
        "agent_recompensa": round(agent_result["reward"], 1),
        "quadrant_recompensa": round(schedule_result["reward"], 1),
        "constant_recompensa": round(constant_result["reward"], 1),
        "aleatoria_recompensa": round(random_result["reward"], 1),
        "agent_benefici": round(agent_result["profit"], 1),
        "agent_espera_min_client": round(agent_result["wait"], 1),
        "quadrant_benefici": round(schedule_result["profit"], 1),
        "quadrant_espera_min_client": round(schedule_result["wait"], 1),
        "segons": round(seconds),
        "nota": f"nivells_previsio={number_of_levels}. {note}".strip(),
    }
    new_file = not LOG_FILE.exists()
    with open(LOG_FILE, "a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=LOG_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)
    return agent, curve, row


if __name__ == "__main__":
    scenario = sys.argv[1]
    fold = int(sys.argv[2])
    episodes = int(sys.argv[3])
    revenue_variation = 0.2
    if len(sys.argv) > 4:
        revenue_variation = float(sys.argv[4])
    note = ""
    if len(sys.argv) > 5:
        note = sys.argv[5]
    tag = "" if revenue_variation == 0.2 else "sense_soroll"
    agent, curve, row = train_one(scenario, fold, episodes, revenue_variation=revenue_variation,
                                  note=note, tag=tag)
    print("Corba (recompensa mitjana cada 500 episodis):")
    print([round(value) for value in curve])
    print("Política apresa (estat -> acció):")
    for state, action, units, value, visits in describe_policy(agent):
        print(f"  {state} -> {units}  Q={value:.0f}  visites={visits}")
    for key in ["agent_recompensa", "quadrant_recompensa", "constant_recompensa",
                "aleatoria_recompensa", "agent_espera_min_client", "quadrant_espera_min_client",
                "estats_visitats", "parelles_menys_20_visites", "segons"]:
        print(f"{key}: {row[key]}")
