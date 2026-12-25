"""Gràfics de l'avaluació final (PNG).

1. corbes_aprenentatge.png: recompensa mitjana per episodi durant l'entrenament.
2. benefici_per_escenari.png i espera_per_escenari.png: cada política amb l'IC
   del 95 % (30 dies d'avaluació per escenari). Benefici i espera van en
   gràfics separats: tenen escales diferents (mai dos eixos Y).
3. politica_apresa.png: acció de l'agent a cada estat (torn x nivells).
4. us_hores.png: hores fetes servir per rol respecte del pressupost diari.
5. diferencia_agent_quadrant.png: diferència de recompensa per dia (agent -
   quadrant) amb l'IC del 95 %. És el gràfic del criteri d'èxit: al 2, els IC de cada
   política inclouen les diferències entre dies i no serveixen per comparar-les.

Els gràfics 2, 4 i 5 necessiten resultats_avaluacio.json; l'1 i el 3, els agents.

Ús:  python -m backend.evaluation.plots [carpeta de sortida]
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # sense finestra: només desem fitxers
import matplotlib.pyplot as plt

from backend.evaluation.evaluate import (
    MAIN_CONDITION,
    POLICIES,
    RESULTS_FILE,
    T_PER_SCENARIO,
    build_evaluation_env,
    load_agent,
    mean_and_ci,
)
from backend.evaluation.baselines import SCENARIOS
from backend.evaluation.train import AGENTS_DIR
from backend.simulation.casino_rl_env import ACTIONS, ROLES, reachable_states, staff_for
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    HOURS_PER_SHIFT,
    NUMBER_OF_FOLDS,
    NUMBER_OF_LEVELS,
    SHIFTS_PER_DAY,
)

FIGURES_DIR = Path(__file__).resolve().parent / "figures"

# Paleta categòrica validada (validate_palette.js, mode clar): sempre el mateix
# color per a la mateixa política, en aquest ordre.
POLICY_COLORS = {"agent": "#257de0", "quadrant": "#f47230", "constant": "#00b894",
                 "aleatoria": "#f2a600", "regla_gerent": "#ee7fac"}
POLICY_LABELS = {"agent": "Agent", "quadrant": "Quadrant\nòptim (fix)", "constant": "Constant",
                 "aleatoria": "Aleatòria", "regla_gerent": "Regla de\ngerent"}
FOLD_COLORS = ["#257de0", "#f47230", "#00b894"]
SCENARIO_LABELS = {"low": "Baix", "normal": "Normal", "high": "Alt"}
ROLE_LABELS = {"dealer": "Crupiers", "supervisor": "Supervisors",
               "slot_attendant": "Màquines", "security": "Seguretat"}
TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e5e5e5"
# Rampa seqüencial blava (clar -> fosc) per a la magnitud de l'acció.
SEQUENTIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def style_axes(axes):
    """Eixos discrets: sense vores de dalt i dreta, graella suau al darrere."""
    axes.spines["top"].set_visible(False)
    axes.spines["right"].set_visible(False)
    axes.spines["left"].set_color(TEXT_SECONDARY)
    axes.spines["bottom"].set_color(TEXT_SECONDARY)
    axes.tick_params(colors=TEXT_SECONDARY, labelcolor=TEXT)
    axes.yaxis.grid(True, color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)


# ----------------------------------------------------------------------
# 1. Corbes d'aprenentatge
# ----------------------------------------------------------------------
def plot_learning_curves(output):
    figure, axes_list = plt.subplots(1, 3, figsize=(13, 3.8))
    for index in range(len(SCENARIOS)):
        scenario = SCENARIOS[index]
        axes = axes_list[index]
        for fold in range(NUMBER_OF_FOLDS):
            with open(AGENTS_DIR / f"q_{scenario}_p{fold + 1}_curve.json",
                      encoding="utf-8") as file:
                data = json.load(file)
            episodes = []
            for block in range(len(data["curve"])):
                episodes.append((block + 1) * data["block"])
            axes.plot(episodes, data["curve"], color=FOLD_COLORS[fold], linewidth=2,
                      label=f"Partició {fold + 1}")
        axes.set_title(f"Escenari {SCENARIO_LABELS[scenario].lower()}", color=TEXT, fontsize=11)
        axes.set_xlabel("Episodis (dies simulats)", color=TEXT_SECONDARY)
        if index == 0:
            axes.set_ylabel("Recompensa mitjana per episodi ($)", color=TEXT_SECONDARY)
        style_axes(axes)
    axes_list[0].legend(frameon=False, labelcolor=TEXT)
    figure.suptitle("Corbes d'aprenentatge (mitjana cada 500 episodis, amb exploració)",
                    color=TEXT)
    figure.tight_layout()
    figure.savefig(output / "corbes_aprenentatge.png", dpi=160)
    plt.close(figure)


# ----------------------------------------------------------------------
# 2. Benefici i espera per escenari amb IC
# ----------------------------------------------------------------------
def scenario_days(results, scenario, policy):
    """Els 30 dies d'avaluació (3 particions) d'una política a la condició principal."""
    days = []
    for case in results["conditions"][MAIN_CONDITION]["cases"]:
        if case["scenario"] == scenario:
            days = days + case["per_day"][policy]
    return days


def plot_metric_by_scenario(results, metric_name, values_of_day, ylabel, title, filename,
                            output):
    """Barres per política dins de cada escenari, amb l'IC del 95 % (30 dies)."""
    figure, axes_list = plt.subplots(1, 3, figsize=(13, 4.2))
    for index in range(len(SCENARIOS)):
        scenario = SCENARIOS[index]
        axes = axes_list[index]
        for position in range(len(POLICIES)):
            policy = POLICIES[position]
            values = []
            for day in scenario_days(results, scenario, policy):
                values.append(values_of_day(day))
            interval = mean_and_ci(values, T_PER_SCENARIO)
            axes.bar(position, interval["mean"], width=0.72, color=POLICY_COLORS[policy],
                     edgecolor="white", linewidth=2)
            axes.errorbar(position, interval["mean"],
                          yerr=[[interval["mean"] - interval["low"]],
                                [interval["high"] - interval["mean"]]],
                          color=TEXT, capsize=4, linewidth=1.2)
        axes.set_xticks(range(len(POLICIES)))
        axes.set_xticklabels([POLICY_LABELS[p] for p in POLICIES], fontsize=8)
        axes.set_title(f"Escenari {SCENARIO_LABELS[scenario].lower()}", color=TEXT, fontsize=11)
        if index == 0:
            axes.set_ylabel(ylabel, color=TEXT_SECONDARY)
        style_axes(axes)
    figure.suptitle(title, color=TEXT)
    figure.tight_layout()
    figure.savefig(output / filename, dpi=160)
    plt.close(figure)


def wait_of_day(day):
    if day["arrivals"] == 0:
        return 0.0
    return day["wait"] / day["arrivals"]


# ----------------------------------------------------------------------
# 3. Política apresa
# ----------------------------------------------------------------------
def plot_learned_policy(output, fold=0):
    """Per a cada escenari: files = (nivell de previsió, nivell d'hores), columnes = torn.

    Cada cel·la diu l'acció greedy (taules/grups) i el color en marca la mida
    (taules + grups). Els estats que no es poden assolir queden en blanc.
    """
    figure, axes_list = plt.subplots(1, 3, figsize=(14, 5.2))
    for index in range(len(SCENARIOS)):
        scenario = SCENARIOS[index]
        axes = axes_list[index]
        agent = load_agent(scenario, fold)
        env, training, _ = build_evaluation_env(scenario, fold, True)
        reachable = reachable_states(env, training)
        rows = []
        for level in range(NUMBER_OF_LEVELS - 1, -1, -1):
            for hours in [2, 1, 0]:
                rows.append((level, hours))
        for row in range(len(rows)):
            level, hours = rows[row]
            for shift in range(SHIFTS_PER_DAY):
                state = (shift, level, hours)
                if state not in reachable:
                    continue
                best = None
                for (seen_state, action), value in agent.q.items():
                    if seen_state == state and (best is None or value > best[1]):
                        best = (action, value)
                if best is None:
                    continue
                tables, groups = ACTIONS[best[0]]
                size = (tables + groups) / 45
                color = SEQUENTIAL[min(len(SEQUENTIAL) - 1, int(size * len(SEQUENTIAL)))]
                axes.add_patch(plt.Rectangle((shift, row), 0.94, 0.9, color=color))
                ink = "white" if size > 0.5 else TEXT
                axes.text(shift + 0.47, row + 0.45, f"{tables}/{groups}", ha="center",
                          va="center", fontsize=7.5, color=ink)
        axes.set_xlim(0, SHIFTS_PER_DAY)
        axes.set_ylim(len(rows), 0)
        axes.set_xticks([shift + 0.47 for shift in range(SHIFTS_PER_DAY)])
        axes.set_xticklabels(["06-10", "10-14", "14-18", "18-22", "22-02"], fontsize=8)
        axes.set_yticks([row + 0.45 for row in range(len(rows))])
        axes.set_yticklabels([f"prev. {l} · hores {h}" for l, h in rows], fontsize=7)
        axes.set_title(f"Escenari {SCENARIO_LABELS[scenario].lower()} (partició {fold + 1})",
                       color=TEXT, fontsize=11)
        for spine in axes.spines.values():
            spine.set_visible(False)
        axes.tick_params(length=0, labelcolor=TEXT)
    figure.suptitle("Política apresa: taules/grups per estat (blanc = estat no assolible)"
                   ,
                    color=TEXT)
    figure.tight_layout()
    figure.savefig(output / "politica_apresa.png", dpi=160)
    plt.close(figure)


# ----------------------------------------------------------------------
# 4. Ús d'hores per rol
# ----------------------------------------------------------------------
def plot_hours_usage(results, output):
    """Percentatge mitjà del pressupost diari de cada rol que gasta l'agent."""
    parameters = CasinoParameters()
    figure, axes_list = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True)
    for index in range(len(SCENARIOS)):
        scenario = SCENARIOS[index]
        axes = axes_list[index]
        for position in range(len(ROLES)):
            role = ROLES[position]
            budget = parameters.max_staff_by_role[role] * parameters.max_daily_hours_per_worker
            percentages = []
            for case in results["conditions"][MAIN_CONDITION]["cases"]:
                if case["scenario"] != scenario:
                    continue
                for day in case["agent_actions"]:
                    used = 0
                    for tables, groups in day:
                        used = used + staff_for(tables, groups, parameters)[role] * HOURS_PER_SHIFT
                    percentages.append(100 * used / budget)
            mean = sum(percentages) / len(percentages)
            axes.bar(position, mean, width=0.7, color="#257de0", edgecolor="white", linewidth=2)
            # Si la barra gairebé toca la línia del pressupost, el número va a dins.
            inside = mean > 95
            axes.text(position, mean - 6 if inside else mean + 2, f"{mean:.0f} %", ha="center",
                      fontsize=8, color="white" if inside else TEXT)
        axes.axhline(100, color=TEXT_SECONDARY, linewidth=1, linestyle="--")
        axes.text(len(ROLES) - 0.5, 101, "pressupost", ha="right", va="bottom", fontsize=8,
                  color=TEXT_SECONDARY)
        axes.set_xticks(range(len(ROLES)))
        axes.set_xticklabels([ROLE_LABELS[r] for r in ROLES], fontsize=8)
        axes.set_ylim(0, 115)
        axes.set_title(f"Escenari {SCENARIO_LABELS[scenario].lower()}", color=TEXT, fontsize=11)
        if index == 0:
            axes.set_ylabel("% de les hores diàries disponibles", color=TEXT_SECONDARY)
        style_axes(axes)
    figure.suptitle("Ús d'hores de l'agent per rol (mitjana dels 30 dies d'avaluació)"
                   ,
                    color=TEXT)
    figure.tight_layout()
    figure.savefig(output / "us_hores.png", dpi=160)
    plt.close(figure)


# ----------------------------------------------------------------------
# 5. Diferència agent - quadrant amb IC (criteri d'èxit)
# ----------------------------------------------------------------------
def plot_difference(results, title, filename, output):
    """Diferència de recompensa per dia amb l'IC, per partició i amb els 30 dies junts.

    Punt ple: compleix el criteri d'èxit (IC tot per sobre de 0 i espera que no empitjora més
    d'1 min). Punt buit: no el compleix.
    """
    condition = results["conditions"][MAIN_CONDITION]
    color = POLICY_COLORS["agent"]
    figure, axes_list = plt.subplots(1, 3, figsize=(13, 4.4), sharey=True)
    for index in range(len(SCENARIOS)):
        scenario = SCENARIOS[index]
        axes = axes_list[index]
        # Tres punts (un per partició) i un quart amb els 30 dies de l'escenari.
        checks = []
        for case in condition["cases"]:
            if case["scenario"] == scenario:
                checks.append(case["success"])
        checks.append(condition["by_scenario"][scenario])

        axes.axhline(0, color=TEXT_SECONDARY, linewidth=1)
        for position in range(len(checks)):
            interval = checks[position]["reward_difference"]
            face = color if checks[position]["passed"] else "white"
            axes.errorbar(position, interval["mean"],
                          yerr=[[interval["mean"] - interval["low"]],
                                [interval["high"] - interval["mean"]]],
                          fmt="o", markersize=9, color=color, markerfacecolor=face,
                          markeredgewidth=2, linewidth=2, capsize=4)
            axes.annotate(f"{interval['mean']:+.0f}", (position, interval["mean"]),
                          xytext=(10, 0), textcoords="offset points", va="center",
                          fontsize=9, color=TEXT)
        axes.axvline(2.5, color=GRID, linewidth=1)   # separa els casos del total
        axes.set_xlim(-0.5, 3.7)
        axes.set_xticks(range(4))
        axes.set_xticklabels(["Partició 1", "Partició 2", "Partició 3",
                              "30 dies\njunts"], fontsize=8)
        axes.set_title(f"Escenari {SCENARIO_LABELS[scenario].lower()}", color=TEXT, fontsize=11)
        if index == 0:
            axes.set_ylabel("Agent − quadrant ($ de recompensa per dia)", color=TEXT_SECONDARY)
        style_axes(axes)
    figure.suptitle(title, color=TEXT)
    figure.text(0.5, 0.01, "Per sobre de 0 guanya l'agent. Barres: IC del 95 %. "
                "Punt ple: compleix el criteri d'èxit. Punt buit: no el compleix.",
                ha="center", fontsize=9, color=TEXT_SECONDARY)
    figure.tight_layout(rect=(0, 0.05, 1, 1))
    figure.savefig(output / filename, dpi=160)
    plt.close(figure)


def plot_all(output=FIGURES_DIR):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    plot_learning_curves(output)
    plot_learned_policy(output)
    with open(RESULTS_FILE, encoding="utf-8") as file:
        results = json.load(file)
    plot_metric_by_scenario(results, "profit", lambda day: day["profit"],
                            "Benefici mitjà per dia ($)",
                            "Benefici per dia amb IC del 95 % (condició amb imprevistos)",
                            "benefici_per_escenari.png", output)
    plot_metric_by_scenario(results, "wait", wait_of_day, "Espera per client (min)",
                            "Espera per client amb IC del 95 % (condició amb imprevistos)",
                            "espera_per_escenari.png", output)
    plot_hours_usage(results, output)
    plot_difference(results, "Diferència amb el quadrant òptim (condició amb imprevistos)",
                    "diferencia_agent_quadrant.png", output)


if __name__ == "__main__":
    plot_all(sys.argv[1] if len(sys.argv) > 1 else FIGURES_DIR)
