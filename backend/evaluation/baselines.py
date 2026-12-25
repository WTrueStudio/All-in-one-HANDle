"""Polítiques de referència (sense aprenentatge) per comparar-les amb l'agent.

En aquest fitxer hi ha tres referències, de menys a més exigent (la quarta, la
regla de gerent, és a manager_rule.py):

1. Aleatòria: a cada torn tria una acció permesa a l'atzar. És el control
   mínim: si l'agent no la supera, hi ha un error.
2. Fixa constant: la mateixa acció a tots els torns de tots els dies. Es tria
   la millor de les accions que es poden mantenir els 5 torns sense passar-se
   del pressupost d'hores.
3. Fixa per torn: cada torn té la seva acció, la mateixa tots els dies (com
   un quadrant de torns fet per un gerent). Es tria així:
     a) Taula (torn, acció): recompensa mitjana de cada acció a cada torn,
        simulant els dies d'entrenament SENSE pressupost d'hores (si no, les
        accions grans es retallarien als últims torns i la taula mentiria).
     b) Enumeració: es proven totes les combinacions de 5 accions (25^5) que
        caben al pressupost d'hores i es queden les millors segons la taula.
     c) Validació: les millors combinacions es simulen senceres, AMB
        pressupost, i es tria la que dona més recompensa de veritat.

Regles perquè la comparació sigui justa:
- Les referències es calibren només amb els dies d'entrenament de cada
  partició i per a cada escenari, igual que l'agent.
- Fan servir la mateixa recompensa que l'agent (rewards.py).
- Les seeds de calibratge són diferents de les d'avaluació.
"""

import json
import time
from datetime import date
from pathlib import Path
from random import Random

from backend.simulation.casino_rl_env import ACTIONS, ROLES, CasinoRLEnv, staff_for
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    HOURS_PER_SHIFT,
    SHIFTS_PER_DAY,
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)
from backend.simulation.rewards import WAIT_PENALTY, shift_reward


# Rangs de seeds, separats perquè mai no coincideixin:
#   0 - 99.999        entrenament de l'agent (una seed per episodi)
#   100.000 - ...     calibratge de les referències
#   200.000 - ...     verificació de les referències amb seeds noves
#   300.000 - ...     avaluació final (evaluate.py)
CALIBRATION_SEED_BASE = 100_000
VERIFICATION_SEED_BASE = 200_000
CALIBRATION_REPETITIONS = 5     # simulacions de cada dia d'entrenament
TOP_COMBINATIONS = 5            # combinacions que es validen simulant-les

SCENARIOS = ["low", "normal", "high"]
FROZEN_FILE = Path(__file__).resolve().parent / "baselines_frozen.json"


# ----------------------------------------------------------------------
# Les tres polítiques. Totes tenen el mateix mètode: choose(estat, permeses).
# ----------------------------------------------------------------------
class RandomPolicy:
    """Tria una acció permesa a l'atzar."""

    def __init__(self, seed):
        self.rng = Random(seed)

    def choose(self, state, allowed):
        return self.rng.choice(allowed)


class ConstantPolicy:
    """Fa sempre la mateixa acció."""

    def __init__(self, action):
        self.action = action

    def choose(self, state, allowed):
        return self.action


class ShiftSchedulePolicy:
    """Fa l'acció del quadrant que toca segons el torn (state[0])."""

    def __init__(self, schedule):
        self.schedule = list(schedule)   # 5 accions, una per torn

    def choose(self, state, allowed):
        shift = state[0]
        return self.schedule[shift]


# ----------------------------------------------------------------------
# Eines comunes
# ----------------------------------------------------------------------
def calibration_seed(day_index, repetition, seed_base=CALIBRATION_SEED_BASE):
    """Seed única per a cada (dia d'entrenament, repetició) a partir d'una base."""
    return seed_base + day_index * 100 + repetition


def run_episode(env, day, seed, policy, wait_penalty=WAIT_PENALTY):
    """Simula un dia sencer amb una política.

    Retorna (recompensa total del dia, llista dels 5 'info' dels torns).
    Si la política demana una acció no permesa (no hauria de passar), es
    produeix un error: no la canviem en silenci.
    """
    state = env.reset(day, seed)
    total_reward = 0.0
    infos = []
    done = False
    while not done:
        action = policy.choose(state, env.allowed_actions())
        state, info, done = env.step(action)
        total_reward = total_reward + shift_reward(info, wait_penalty)
        infos.append(info)
    return total_reward, infos


def hours_per_action(parameters):
    """Hores que gasta cada acció en un torn, per rol: {acció: {rol: hores}}."""
    usage = {}
    for action in range(len(ACTIONS)):
        tables, groups = ACTIONS[action]
        staff = staff_for(tables, groups, parameters)
        usage[action] = {}
        for role in ROLES:
            usage[action][role] = staff[role] * HOURS_PER_SHIFT
    return usage


def fits_budget(schedule, usage, budget):
    """Comprova si una llista d'accions (una per torn) cap al pressupost diari."""
    for role in ROLES:
        if budget[role] is None:
            continue
        total = 0
        for action in schedule:
            total = total + usage[action][role]
        if total > budget[role]:
            return False
    return True


def mean_reward(env, days, policy, wait_penalty=WAIT_PENALTY,
                seed_base=CALIBRATION_SEED_BASE, repetitions=CALIBRATION_REPETITIONS):
    """Recompensa mitjana per dia d'una política sobre els dies donats."""
    total = 0.0
    count = 0
    for day_index in range(len(days)):
        for repetition in range(repetitions):
            seed = calibration_seed(day_index, repetition, seed_base)
            reward, _ = run_episode(env, days[day_index], seed, policy, wait_penalty)
            total = total + reward
            count = count + 1
    return total / count


# ----------------------------------------------------------------------
# 2. Fixa constant
# ----------------------------------------------------------------------
def best_constant_action(env, training_days, wait_penalty=WAIT_PENALTY,
                         repetitions=CALIBRATION_REPETITIONS):
    """Prova totes les accions que caben els 5 torns i retorna (millor acció, mitjanes)."""
    usage = hours_per_action(env.parameters)
    results = {}
    for action in range(len(ACTIONS)):
        schedule = [action] * SHIFTS_PER_DAY
        if not fits_budget(schedule, usage, env.daily_budget):
            continue   # no es pot mantenir tot el dia
        results[action] = mean_reward(
            env, training_days, ConstantPolicy(action), wait_penalty, repetitions=repetitions
        )

    best_action = None
    for action in results:
        if best_action is None or results[action] > results[best_action]:
            best_action = action
    return best_action, results


# ----------------------------------------------------------------------
# 3. Fixa per torn
# ----------------------------------------------------------------------
def shift_action_table(operating_days, thresholds, scenario, parameters, training_days,
                       wait_penalty=WAIT_PENALTY, seed_base=CALIBRATION_SEED_BASE,
                       repetitions=CALIBRATION_REPETITIONS):
    """Pas a): recompensa mitjana de cada (torn, acció), SENSE pressupost d'hores.

    Per a cada acció simulem els dies d'entrenament amb aquesta acció a tots
    els torns i apuntem la recompensa de cada torn per separat.
    Retorna table[torn][acció].
    """
    # Mateixos paràmetres però amb el pressupost diari desactivat (None).
    unlimited = CasinoParameters(
        incidents_enabled=parameters.incidents_enabled,
        revenue_variation=parameters.revenue_variation,
        max_daily_hours_per_worker=None,
    )
    env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=unlimited)

    table = []
    for shift in range(SHIFTS_PER_DAY):
        table.append([0.0] * len(ACTIONS))

    runs = len(training_days) * repetitions   # simulacions per acció
    for action in range(len(ACTIONS)):
        policy = ConstantPolicy(action)
        for day_index in range(len(training_days)):
            for repetition in range(repetitions):
                seed = calibration_seed(day_index, repetition, seed_base)
                _, infos = run_episode(env, training_days[day_index], seed, policy, wait_penalty)
                for shift in range(SHIFTS_PER_DAY):
                    table[shift][action] = table[shift][action] + shift_reward(
                        infos[shift], wait_penalty
                    )

    # Passem de sumes a mitjanes.
    for shift in range(SHIFTS_PER_DAY):
        for action in range(len(ACTIONS)):
            table[shift][action] = table[shift][action] / runs
    return table


def best_schedules_by_table(table, usage, budget, how_many=TOP_COMBINATIONS):
    """Pas b): enumera totes les combinacions de 5 accions que caben al pressupost.

    Fem 5 bucles niats (un per torn). Abans d'entrar al bucle següent comprovem
    si les hores gastades fins ara ja superen el pressupost: si és així, no cal
    provar cap continuació (poda). Retorna les 'how_many' millors combinacions
    segons la taula, com a llista de (valor estimat, [a0, a1, a2, a3, a4]).
    """
    best = []   # llista ordenada de més a menys valor
    actions = range(len(ACTIONS))

    for a0 in actions:
        if not fits_budget([a0], usage, budget):
            continue
        for a1 in actions:
            if not fits_budget([a0, a1], usage, budget):
                continue
            for a2 in actions:
                if not fits_budget([a0, a1, a2], usage, budget):
                    continue
                for a3 in actions:
                    if not fits_budget([a0, a1, a2, a3], usage, budget):
                        continue
                    for a4 in actions:
                        schedule = [a0, a1, a2, a3, a4]
                        if not fits_budget(schedule, usage, budget):
                            continue
                        value = (table[0][a0] + table[1][a1] + table[2][a2]
                                 + table[3][a3] + table[4][a4])
                        insert_if_among_best(best, value, schedule, how_many)
    return best


def insert_if_among_best(best, value, schedule, how_many):
    """Afegeix (valor, quadrant) a 'best' si és dels 'how_many' millors.

    'best' està ordenada de més a menys valor. Busquem la posició on toca
    i, si la llista es fa massa llarga, traiem l'últim (el pitjor).
    """
    if len(best) == how_many and value <= best[-1][0]:
        return
    position = 0
    while position < len(best) and best[position][0] >= value:
        position = position + 1
    best.insert(position, (value, schedule))
    if len(best) > how_many:
        best.pop()


def best_shift_schedule(env, operating_days, thresholds, scenario, training_days,
                        wait_penalty=WAIT_PENALTY, repetitions=CALIBRATION_REPETITIONS):
    """Passos a), b) i c). Retorna (millor quadrant, informació del calibratge)."""
    table = shift_action_table(
        operating_days, thresholds, scenario, env.parameters, training_days, wait_penalty,
        repetitions=repetitions,
    )
    usage = hours_per_action(env.parameters)
    candidates = best_schedules_by_table(table, usage, env.daily_budget)

    # Pas c): simulem cada candidat sencer, amb pressupost, i triem el millor real.
    validated = []
    for estimated, schedule in candidates:
        simulated = mean_reward(
            env, training_days, ShiftSchedulePolicy(schedule), wait_penalty,
            repetitions=repetitions,
        )
        validated.append({"schedule": schedule, "estimated": estimated, "simulated": simulated})

    best = validated[0]
    for candidate in validated:
        if candidate["simulated"] > best["simulated"]:
            best = candidate
    return best["schedule"], {"table": table, "candidates": validated}


# ----------------------------------------------------------------------
# Calibratge complet i congelació
# ----------------------------------------------------------------------
def calibrate_all(wait_penalty=WAIT_PENALTY, repetitions=CALIBRATION_REPETITIONS):
    """Calibra les referències per a cada escenari i partició i les desa congelades."""
    operating_days = build_operating_days(load_hourly_entries())
    folds = make_folds(operating_days)
    # Mateixes condicions que l'entrenament final de l'agent:
    # imprevistos activats i variació d'ingressos per defecte (20 %).
    parameters = CasinoParameters(incidents_enabled=True)

    frozen = {
        "frozen_on": date.today().isoformat(),
        "wait_penalty": wait_penalty,
        "calibration_repetitions": repetitions,
        "incidents_enabled": True,
        "revenue_variation": parameters.revenue_variation,
        "results": [],
    }
    for scenario in SCENARIOS:
        for fold_index in range(len(folds)):
            start = time.time()
            training_days, _ = split_fold(folds, fold_index)
            thresholds = compute_level_thresholds(operating_days, training_days)
            env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=parameters)

            constant, constant_results = best_constant_action(
                env, training_days, wait_penalty, repetitions
            )
            schedule, details = best_shift_schedule(
                env, operating_days, thresholds, scenario, training_days, wait_penalty,
                repetitions,
            )
            frozen["results"].append({
                "scenario": scenario,
                "fold": fold_index,
                "constant_action": constant,
                "constant_units": list(ACTIONS[constant]),
                "constant_mean_reward": constant_results[constant],
                "shift_schedule": schedule,
                "shift_schedule_units": [list(ACTIONS[action]) for action in schedule],
                "shift_candidates": details["candidates"],
            })
            print(f"{scenario} partició {fold_index + 1}: constant {ACTIONS[constant]}, "
                  f"quadrant {[ACTIONS[a] for a in schedule]} ({time.time() - start:.0f} s)")

    with open(FROZEN_FILE, "w", encoding="utf-8") as file:
        json.dump(frozen, file, indent=2, ensure_ascii=False)
    return frozen


def load_frozen():
    """Llegeix les referències congelades."""
    with open(FROZEN_FILE, encoding="utf-8") as file:
        return json.load(file)


def verify_frozen(wait_penalty=WAIT_PENALTY, repetitions=CALIBRATION_REPETITIONS):
    """Comprova les referències congelades amb seeds noves (VERIFICATION_SEED_BASE).

    Per a cada escenari i partició:
      1. Recompensa mitjana de l'aleatòria, la constant i el quadrant amb seeds
         noves, i comprova que quadrant >= constant >= aleatòria.
      2. Torna a fer la taula (torn, acció) amb seeds noves i l'enumeració, i
         comprova que el quadrant triat continua entre els 5 millors.
    Si tot passa, marca el fitxer com a verificat i hi posa la data.
    """
    frozen = load_frozen()
    operating_days = build_operating_days(load_hourly_entries())
    folds = make_folds(operating_days)
    parameters = CasinoParameters(incidents_enabled=True)

    all_passed = True
    verification = []
    for result in frozen["results"]:
        scenario = result["scenario"]
        fold_index = result["fold"]
        training_days, _ = split_fold(folds, fold_index)
        thresholds = compute_level_thresholds(operating_days, training_days)
        env = CasinoRLEnv(operating_days, thresholds, scenario=scenario, parameters=parameters)

        # 1. Les tres polítiques amb seeds noves.
        random_reward = mean_reward(
            env, training_days, RandomPolicy(VERIFICATION_SEED_BASE), wait_penalty,
            VERIFICATION_SEED_BASE, repetitions,
        )
        constant_reward = mean_reward(
            env, training_days, ConstantPolicy(result["constant_action"]), wait_penalty,
            VERIFICATION_SEED_BASE, repetitions,
        )
        schedule_reward = mean_reward(
            env, training_days, ShiftSchedulePolicy(result["shift_schedule"]), wait_penalty,
            VERIFICATION_SEED_BASE, repetitions,
        )
        order_ok = schedule_reward >= constant_reward >= random_reward

        # 2. Taula nova i enumeració nova amb seeds noves.
        new_table = shift_action_table(
            operating_days, thresholds, scenario, parameters, training_days, wait_penalty,
            VERIFICATION_SEED_BASE, repetitions,
        )
        new_best = best_schedules_by_table(
            new_table, hours_per_action(parameters), env.daily_budget
        )
        new_top = []
        for value, schedule in new_best:
            new_top.append(schedule)
        position = None
        if result["shift_schedule"] in new_top:
            position = new_top.index(result["shift_schedule"]) + 1
        top_ok = position is not None

        passed = order_ok and top_ok
        if not passed:
            all_passed = False
        verification.append({
            "scenario": scenario,
            "fold": fold_index,
            "random_reward": random_reward,
            "constant_reward": constant_reward,
            "schedule_reward": schedule_reward,
            "order_ok": order_ok,
            "position_in_new_top5": position,
            "new_top5": new_top,
            "passed": passed,
        })
        print(f"{scenario} partició {fold_index + 1}: aleatòria {random_reward:.0f}, "
              f"constant {constant_reward:.0f}, quadrant {schedule_reward:.0f}, "
              f"ordre {'OK' if order_ok else 'FALLA'}, "
              f"posició al nou top-5: {position if top_ok else 'FORA'}")

    frozen["verification_seed_base"] = VERIFICATION_SEED_BASE
    frozen["verification"] = verification
    frozen["verified"] = all_passed
    if all_passed:
        frozen["frozen_on"] = date.today().isoformat()
    with open(FROZEN_FILE, "w", encoding="utf-8") as file:
        json.dump(frozen, file, indent=2, ensure_ascii=False)
    print("TOT CORRECTE: referències congelades." if all_passed else "HI HA FALLADES.")
    return all_passed


def apply_tolerance_criterion(tolerance=0.005, repetitions=CALIBRATION_REPETITIONS):
    """Criteri nou de verificació: el quadrant triat a menys d'un 0,5 % del millor.

    Història: el criteri inicial demanava que, amb seeds noves, el quadrant
    triat sortís entre els 5 millors de la taula nova. Amb 10 repeticions
    fallava en 2 de 9 casos per diferències del 0,10 % i el 0,21 %: el màxim
    és pla i diversos quadrants són equivalents dins del soroll de la simulació.

    Criteri nou: simulem amb seeds noves el quadrant triat i els 5 millors de
    la taula nova; el quadrant triat passa si la seva recompensa és com a molt
    un 'tolerance' (0,5 %) més baixa que la del millor d'ells.
    Els quadrants triats NO es canvien. El canvi es fa abans d'entrenar l'agent.
    """
    frozen = load_frozen()
    operating_days = build_operating_days(load_hourly_entries())
    folds = make_folds(operating_days)
    parameters = CasinoParameters(incidents_enabled=True)

    all_passed = True
    old_failures = []
    for result, check in zip(frozen["results"], frozen["verification"]):
        if not check["passed"]:
            old_failures.append(f"{result['scenario']} partició {result['fold'] + 1}")
        training_days, _ = split_fold(folds, result["fold"])
        thresholds = compute_level_thresholds(operating_days, training_days)
        env = CasinoRLEnv(
            operating_days, thresholds, scenario=result["scenario"], parameters=parameters
        )
        best_reward = check["schedule_reward"]   # el triat també compta com a candidat
        best_schedule = result["shift_schedule"]
        for schedule in check["new_top5"]:
            reward = mean_reward(
                env, training_days, ShiftSchedulePolicy(schedule), WAIT_PENALTY,
                VERIFICATION_SEED_BASE, repetitions,
            )
            if reward > best_reward:
                best_reward = reward
                best_schedule = schedule
        gap = (best_reward - check["schedule_reward"]) / best_reward
        passed = check["order_ok"] and gap <= tolerance
        if not passed:
            all_passed = False
        check["best_new_schedule"] = best_schedule
        check["best_new_reward"] = best_reward
        check["gap_percent"] = round(gap * 100, 3)
        check["passed_top5_criterion"] = check["passed"]
        check["passed"] = passed
        print(f"{result['scenario']} partició {result['fold'] + 1}: diferència amb el millor "
              f"{gap * 100:.2f} % -> {'OK' if passed else 'FALLA'}")

    frozen["criteria_history"] = [
        {
            "criterion": "top5",
            "description": "Amb seeds noves, el quadrant triat ha de sortir entre els 5 "
                           "millors de la taula nova.",
            "result": f"Falla en {len(old_failures)} de {len(frozen['results'])} casos "
                      f"({', '.join(old_failures)}) amb {repetitions} repeticions.",
        },
        {
            "criterion": "tolerance",
            "tolerance_percent": tolerance * 100,
            "adopted_on": date.today().isoformat(),
            "description": "Amb seeds noves, la recompensa del quadrant triat ha d'estar a "
                           "menys d'un 0,5 % de la del millor quadrant (triat o top-5 nou).",
            "reason": "El màxim és pla: les fallades del criteri top-5 eren del 0,10 % i el "
                      "0,21 %, dins del soroll de la simulació. Els quadrants triats no "
                      "es canvien. Canvi decidit per l'Oriol abans d'entrenar l'agent.",
            "result": "Passa" if all_passed else "Falla",
        },
    ]
    frozen["verified"] = all_passed
    if all_passed:
        frozen["frozen_on"] = date.today().isoformat()
    with open(FROZEN_FILE, "w", encoding="utf-8") as file:
        json.dump(frozen, file, indent=2, ensure_ascii=False)
    print("TOT CORRECTE: referències congelades." if all_passed else "HI HA FALLADES.")
    return all_passed


def replace_with_verified_best_and_freeze(scenario, fold_index):
    """Substitueix un quadrant pel millor trobat a la verificació i congela tot.

    Només es fa servir per a low, partició 3: el quadrant triat quedava un
    0,55 % per sota del millor quadrant de la verificació (criteri: 0,5 %).
    El nou quadrant dona MÉS recompensa: la referència es reforça, no s'afebleix.
    Després d'això les referències queden congelades definitivament.
    """
    frozen = load_frozen()
    for result, check in zip(frozen["results"], frozen["verification"]):
        if result["scenario"] != scenario or result["fold"] != fold_index:
            continue
        original = result["shift_schedule"]
        new = check["best_new_schedule"]
        result["original_shift_schedule"] = original
        result["original_shift_schedule_units"] = result["shift_schedule_units"]
        result["shift_schedule"] = new
        result["shift_schedule_units"] = [list(ACTIONS[action]) for action in new]
        result["replacement_note"] = (
            f"Quadrant substituït el {date.today().isoformat()}: el triat quedava un "
            f"{check['gap_percent']} % per sota del millor de la verificació. "
            "Es reforça la referència (més recompensa), no s'afebleix."
        )
        check["original_schedule_reward"] = check["schedule_reward"]
        check["schedule_reward"] = check["best_new_reward"]
        check["original_gap_percent"] = check["gap_percent"]
        check["gap_percent"] = 0.0
        check["passed"] = True
        frozen["criteria_history"].append({
            "change": "replace_schedule",
            "scenario": scenario,
            "fold": fold_index,
            "date": date.today().isoformat(),
            "original_schedule": result["original_shift_schedule_units"],
            "new_schedule": result["shift_schedule_units"],
            "gap_percent": check["original_gap_percent"],
            "reason": "Es reforça la referència: el quadrant nou dona més recompensa "
                      "amb seeds noves. Decidit per l'Oriol abans d'entrenar l'agent.",
        })
        print(f"{scenario} partició {fold_index + 1}: "
              f"{result['original_shift_schedule_units']} -> {result['shift_schedule_units']}")

    all_passed = True
    for check in frozen["verification"]:
        if not check["passed"]:
            all_passed = False
    frozen["verified"] = all_passed
    frozen["frozen_on"] = date.today().isoformat()
    frozen["final"] = True
    frozen["final_note"] = ("Referències congelades definitivament: no es tornen a "
                            "verificar ni a canviar, surti el que surti amb l'agent.")
    with open(FROZEN_FILE, "w", encoding="utf-8") as file:
        json.dump(frozen, file, indent=2, ensure_ascii=False)
    print("Verificades:", all_passed, "| congelades definitivament")
    return all_passed


if __name__ == "__main__":
    import sys
    # python -m backend.evaluation.baselines tolerance 10  -> criteri del 0,5 %
    if len(sys.argv) > 1 and sys.argv[1] == "tolerance":
        apply_tolerance_criterion(repetitions=int(sys.argv[2]))
        sys.exit()
    # python -m backend.evaluation.baselines            -> calibrar
    # python -m backend.evaluation.baselines verify     -> verificar amb seeds noves
    # python -m backend.evaluation.baselines calibrate 10  -> calibrar amb 10 repeticions
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "verify":
        repetitions = CALIBRATION_REPETITIONS
        if len(sys.argv) > 2:
            repetitions = int(sys.argv[2])
        verify_frozen(repetitions=repetitions)
    else:
        repetitions = CALIBRATION_REPETITIONS
        if len(sys.argv) > 2:
            repetitions = int(sys.argv[2])
        calibrate_all(repetitions=repetitions)
