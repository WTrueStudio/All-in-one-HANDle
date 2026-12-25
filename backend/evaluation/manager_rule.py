"""Quarta referència: la "regla de gerent".

Representa un horari realista, no optimitzat: obrir taules i grups de
màquines en proporció a la gent que preveu el torn, amb una ràtio fixa.
El quadrant òptim continua sent la referència principal (D2 es mesura contra ell).

Regla (decidida per l'Oriol el 2026-12-09):

1. F = previsió del torn (suma de les 4 hores) x factor de demanda de l'escenari.
2. Unitats demanades, amb una ocupació objectiu u (0 < u <= 1):
     taules = F x 0,25 / (32 x u)   una taula: 6 seients x 240/45 min = 32 clients per torn
     grups  = F x 0,75 / (80 x u)   un grup: 10 màquines x 240/30 min = 80 clients per torn
   (0,25 és la part de clients que va a taules; 0,75 la que va a màquines.)
3. Arrodoniment al nivell permès més proper: taules {5, 10, 15, 20} i grups
   {6, 13, 19, 25}; els empats cap amunt. Així, amb el casino obert, mínim
   5 taules i 6 grups.
4. Pressupost: si l'acció demanada no és permesa, es tria l'acció permesa més
   propera a la demanada: la de menor |diferència de taules| + |diferència de grups|;
   en cas d'empat, la que té més taules. Aquí el mínim de 5 i 6 només s'aplica si
   és permès: si el pressupost no hi arriba, pot quedar per sota (fins i tot tancar).
   Es compta quantes vegades passa.
5. Calibratge: un u per escenari i partició, provant u = 0,30, 0,35, ..., 1,00
   només amb els dies d'entrenament, seeds de calibratge (100.000+) i 10
   repeticions. Es queda la u amb més recompensa mitjana.

La política fa servir env.forecast i env.shift: veu la previsió EXACTA del torn,
mentre que l'agent només en veu el nivell. S'ha de dir a la memòria.

Ús:  python -m backend.evaluation.manager_rule calibrate
"""

import csv
import json
import os
import sys
import time
from datetime import date, datetime

from backend.evaluation.baselines import (
    CALIBRATION_SEED_BASE,
    FROZEN_FILE,
    SCENARIOS,
    load_frozen,
    run_episode,
    calibration_seed,
)
from backend.evaluation.train import LOG_COLUMNS, LOG_FILE, build_env
from backend.simulation.casino_rl_env import ACTIONS, CLOSED_ACTION
from backend.simulation.forecast import HOURS_PER_SHIFT, NUMBER_OF_FOLDS, shift_totals
from backend.simulation.rewards import WAIT_PENALTY

# Factor de demanda de cada escenari. Han de coincidir amb _SCENARIOS
# d'environment.py (hi ha un test que ho comprova).
SCENARIO_DEMAND_FACTORS = {"low": 0.75, "normal": 1.0, "high": 1.25}

# Nivells permesos quan el casino és obert (sense el 0).
OPEN_TABLE_LEVELS = [5, 10, 15, 20]
OPEN_GROUP_LEVELS = [6, 13, 19, 25]

# Valors de u que es proven al calibratge: 0,30, 0,35, ..., 1,00.
U_VALUES = [round(0.30 + 0.05 * step, 2) for step in range(15)]
MANAGER_REPETITIONS = 10


# ----------------------------------------------------------------------
# La regla
# ----------------------------------------------------------------------
def clients_per_unit(parameters):
    """Clients que pot atendre una taula i un grup de màquines en un torn de 4 h.

    Retorna (per taula, per grup). Amb els valors per defecte: (32, 80).
    """
    shift_minutes = HOURS_PER_SHIFT * 60
    per_table = parameters.seats_per_table * shift_minutes / parameters.table_session_minutes
    per_group = parameters.machines_per_group * shift_minutes / parameters.machine_session_minutes
    return per_table, per_group


def requested_units(shift_forecast, scenario, u, parameters):
    """Taules i grups (sense arrodonir) que demana la regla per a un torn.

    shift_forecast: previsió del torn (suma de les 4 hores).
    """
    expected = shift_forecast * SCENARIO_DEMAND_FACTORS[scenario]
    per_table, per_group = clients_per_unit(parameters)
    table_share = parameters.table_customer_share          # 0,25
    tables = expected * table_share / (per_table * u)
    groups = expected * (1 - table_share) / (per_group * u)
    return tables, groups


def nearest_level(value, levels):
    """Nivell de la llista més proper a 'value'. Els empats van cap amunt.

    Com que la llista no té el 0, el resultat mai és menor que el primer nivell
    (el mínim amb el casino obert).
    """
    best = levels[0]
    for level in levels:
        # '<=' fa que, amb la mateixa distància, guanyi el nivell més alt
        # (la llista està ordenada de menor a major).
        if abs(value - level) <= abs(value - best):
            best = level
    return best


def requested_action(shift_forecast, scenario, u, parameters):
    """Acció (0..24) que demana la regla, abans de mirar el pressupost."""
    tables, groups = requested_units(shift_forecast, scenario, u, parameters)
    wanted = (nearest_level(tables, OPEN_TABLE_LEVELS), nearest_level(groups, OPEN_GROUP_LEVELS))
    return ACTIONS.index(wanted)


def closest_allowed_action(wanted, allowed):
    """Acció permesa més propera a la demanada.

    Distància = |diferència de taules| + |diferència de grups|. Amb la mateixa
    distància guanya la que té més taules. (No hi pot haver dues permeses amb la
    mateixa distància i les mateixes taules: la que té més grups que la demanada
    necessita més personal que ella i, per tant, tampoc no seria permesa.)
    """
    wanted_tables, wanted_groups = ACTIONS[wanted]
    best = None
    best_key = None
    for action in allowed:
        tables, groups = ACTIONS[action]
        distance = abs(tables - wanted_tables) + abs(groups - wanted_groups)
        # Menor distància primer; en empat, més taules (-taules més petit).
        key = (distance, -tables)
        if best is None or key < best_key:
            best = action
            best_key = key
    return best


class ManagerRulePolicy:
    """Política de la regla de gerent. Necessita l'entorn per veure la previsió exacta.

    adjusted compta els torns en què l'acció demanada no era permesa;
    decisions compta tots els torns decidits.
    """

    def __init__(self, env, scenario, u):
        self.env = env
        self.scenario = scenario
        self.u = u
        self.adjusted = 0
        self.decisions = 0

    def choose(self, state, allowed):
        shift_forecast = shift_totals(self.env.forecast)[self.env.shift]
        wanted = requested_action(shift_forecast, self.scenario, self.u, self.env.parameters)
        self.decisions = self.decisions + 1
        if wanted in allowed:
            return wanted
        # No hi ha prou hores: la permesa més propera (l'acció 0 sempre ho és).
        self.adjusted = self.adjusted + 1
        if CLOSED_ACTION not in allowed:
            raise ValueError("L'acció 0 hauria de ser sempre permesa.")
        return closest_allowed_action(wanted, allowed)


# ----------------------------------------------------------------------
# Calibratge
# ----------------------------------------------------------------------
def evaluate_u(env, days, scenario, u, repetitions=MANAGER_REPETITIONS,
               seed_base=CALIBRATION_SEED_BASE, wait_penalty=WAIT_PENALTY):
    """Recompensa mitjana per dia de la regla amb una u, i torns ajustats pel pressupost."""
    policy = ManagerRulePolicy(env, scenario, u)
    total = 0.0
    count = 0
    for day_index in range(len(days)):
        for repetition in range(repetitions):
            seed = calibration_seed(day_index, repetition, seed_base)
            reward, _ = run_episode(env, days[day_index], seed, policy, wait_penalty)
            total = total + reward
            count = count + 1
    return {"u": u, "reward": total / count, "adjusted": policy.adjusted,
            "decisions": policy.decisions}


def calibrate_case(scenario, fold, u_values=U_VALUES, repetitions=MANAGER_REPETITIONS):
    """Prova totes les u amb els dies d'entrenament d'una partició i retorna la millor."""
    env, training_days = build_env(scenario, fold)
    tried = []
    for u in u_values:
        tried.append(evaluate_u(env, training_days, scenario, u, repetitions))
    best = tried[0]
    for result in tried:
        if result["reward"] > best["reward"]:
            best = result
    return best, tried


def calibrate_all():
    """Calibra u per a cada escenari i partició i ho afegeix a additional_references.

    NOMÉS afegeix informació a la referència 'regla_gerent': no toca 'results'
    ni 'verification' (les referències congelades).
    """
    start = time.time()
    calibrated = []
    for scenario in SCENARIOS:
        for fold in range(NUMBER_OF_FOLDS):
            best, tried = calibrate_case(scenario, fold)
            calibrated.append({
                "scenario": scenario,
                "fold": fold,
                "u": best["u"],
                "mean_reward": best["reward"],
                "adjusted_shifts": best["adjusted"],
                "decisions": best["decisions"],
                "tried": tried,
            })
            print(f"{scenario} partició {fold + 1}: u = {best['u']:.2f}, "
                  f"recompensa {best['reward']:.1f}, torns ajustats "
                  f"{best['adjusted']}/{best['decisions']}", flush=True)

    frozen = load_frozen()
    for reference in frozen["additional_references"]:
        if reference["name"] == "regla_gerent":
            reference["rule"] = {
                "demand_factors": SCENARIO_DEMAND_FACTORS,
                "open_table_levels": OPEN_TABLE_LEVELS,
                "open_group_levels": OPEN_GROUP_LEVELS,
                "rounding": "nivell permès més proper, empats cap amunt (mínim 5 taules i 6 grups)",
                "budget": "si no és permesa: acció permesa amb menor |dif. taules| + |dif. grups|; "
                          "empat -> més taules; el mínim pot no complir-se",
                "decided_on": "2026-12-09",
            }
            reference["calibration"] = {
                "calibrated_on": date.today().isoformat(),
                "u_values": U_VALUES,
                "repetitions": MANAGER_REPETITIONS,
                "seed_base": CALIBRATION_SEED_BASE,
                "days": "dies d'entrenament de cada partició",
                "results": calibrated,
            }
    # Escrivim primer a un fitxer temporal i després el canviem pel bo d'un sol cop:
    # així ningú (p. ex. una validació en marxa) no pot llegir el JSON a mig escriure.
    temporary = FROZEN_FILE.with_suffix(".tmp")
    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(frozen, file, indent=2, ensure_ascii=False)
    os.replace(temporary, FROZEN_FILE)

    # Fila al registre d'experiments.
    summary = []
    for case in calibrated:
        summary.append(f"{case['scenario']} P{case['fold'] + 1} u={case['u']:.2f} "
                       f"(ajustats {case['adjusted_shifts']}/{case['decisions']})")
    row = {}
    for column in LOG_COLUMNS:
        row[column] = ""
    row["data"] = datetime.now().isoformat(timespec="minutes")
    row["etiqueta"] = "regla_gerent_calibratge"
    row["wait_penalty"] = WAIT_PENALTY
    row["variacio_ingressos"] = 0.2
    row["imprevistos"] = True
    row["segons"] = round(time.time() - start)
    row["nota"] = ("Regla de gerent calibrada: u en 0,30..1,00 (pas 0,05), dies d'entrenament, "
                   f"seeds 100000+, {MANAGER_REPETITIONS} rep. " + "; ".join(summary) + ".")
    with open(LOG_FILE, "a", encoding="utf-8", newline="") as file:
        csv.DictWriter(file, fieldnames=LOG_COLUMNS).writerow(row)
    return calibrated


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "calibrate":
        calibrate_all()
    else:
        print(__doc__)
