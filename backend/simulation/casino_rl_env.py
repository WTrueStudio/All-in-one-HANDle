"""Embolcall del simulador per a l'agent de Q-Learning.

El simulador (CasinoEnvironment) treballa hora a hora i amb números exactes
(clients, persones, taules). L'agent de Q-Learning necessita una altra cosa:

- decidir una vegada per torn (5 torns de 4 hores al dia);
- veure un estat petit i discret (pocs nivells);
- triar entre poques accions.

Aquest fitxer fa la traducció entre els dos mons:

    agent  --acció (0..24)-->  embolcall  --4 crides a step()-->  simulador
    agent  <--estat (nivells)--  embolcall  <--resultats per hora--  simulador

L'embolcall NO calcula la recompensa. Només mesura què ha passat al torn
(benefici, espera, clients perduts...). La recompensa és a rewards.py, perquè
defineix l'objectiu i ha de ser la mateixa per a l'agent i per a les polítiques
de referència.
"""

from backend.simulation.environment import CasinoEnvironment, CasinoParameters
from backend.simulation.forecast import (
    HOURS_PER_SHIFT,
    SHIFTS_PER_DAY,
    forecast_level,
    shift_totals,
)


# Primera franja del dia operatiu: la franja 6 són les 06:00.
FIRST_SLOT = 6

# Nivells d'obertura: 0 %, 25 %, 50 %, 75 % i 100 %.
# Taules: 20 com a màxim. Grups de màquines: 25 com a màxim.
# Valors posats a mà (no fem servir round(): a Python round(12.5) dona 12).
# Regla única: arrodonim a l'enter més proper i les meitats cap amunt
# (25 % de 25 = 6,25 -> 6; 50 % = 12,5 -> 13; 75 % = 18,75 -> 19).
# Amb 12 o 13 grups la plantilla seria la mateixa (3 persones de màquines,
# i els mateixos vigilants en totes les combinacions de taules).
TABLE_LEVELS = [0, 5, 10, 15, 20]
GROUP_LEVELS = [0, 6, 13, 19, 25]

# Llista de totes les accions. L'acció número i és ACTIONS[i] = (taules, grups).
# 5 nivells de taules x 5 nivells de grups = 25 accions.
ACTIONS = []
for tables in TABLE_LEVELS:
    for groups in GROUP_LEVELS:
        ACTIONS.append((tables, groups))

# L'acció 0 és (0 taules, 0 grups): tancar-ho tot durant el torn. No gasta
# cap hora, per tant sempre està permesa i la llista d'accions mai queda buida.
CLOSED_ACTION = 0

# Nivell d'hores restants. Fracció del pressupost diari que queda
# al rol més escàs:
#   més del 60 %       -> nivell 2 (en queden moltes)
#   entre 30 % i 60 %  -> nivell 1
#   menys del 30 %     -> nivell 0 (en queden poques)
HOURS_LEVEL_LIMITS = [0.30, 0.60]

# Rols que fa servir la plantilla. El supervisor hi és sempre (encara que
# sigui 0): si s'omet, el simulador no obre cap taula.
ROLES = ["dealer", "supervisor", "slot_attendant", "security"]


def divide_rounding_up(amount, per_person):
    """Persones necessàries per cobrir 'amount' unitats si cadascuna en cobreix 'per_person'.

    Exemple: 13 taules amb 8 taules per supervisor -> 2 supervisors.
    """
    people = amount // per_person
    if amount % per_person != 0:
        people = people + 1
    return people


def staff_for(tables, groups, parameters):
    """Calcula la plantilla necessària per obrir 'tables' taules i 'groups' grups.

    Les ràtios són les del simulador (CasinoParameters):
      - 1 crupier per taula;
      - 1 supervisor cada 8 taules;
      - 1 persona de màquines cada 5 grups;
      - 1 vigilant cada 10 unitats (taules + grups).
    """
    staff = {}
    staff["dealer"] = tables
    staff["supervisor"] = divide_rounding_up(tables, parameters.tables_per_supervisor)
    staff["slot_attendant"] = divide_rounding_up(groups, parameters.groups_per_attendant)
    staff["security"] = divide_rounding_up(tables + groups, parameters.units_per_security_guard)
    return staff


def hours_level_from(remaining, daily_budget):
    """Nivell d'hores restants (0, 1 o 2) a partir de les hores que queden a cada rol.

    remaining: {rol: hores que queden avui} (None = rol sense límit diari).
    daily_budget: {rol: pressupost diari complet en hores} (None = sense límit).
    El nivell el marca el rol més escàs (vegeu HOURS_LEVEL_LIMITS).
    """
    lowest_fraction = 1.0
    for role in ROLES:
        budget = daily_budget[role]
        # Els rols sense límit (o sense pressupost) no compten.
        if budget is None or budget == 0 or remaining[role] is None:
            continue
        fraction = remaining[role] / budget
        if fraction < lowest_fraction:
            lowest_fraction = fraction

    # Cada límit superat puja un nivell: >30 % -> 1, >60 % -> 2.
    level = 0
    for limit in HOURS_LEVEL_LIMITS:
        if lowest_fraction > limit:
            level = level + 1
    return level


def action_fits(action, remaining, parameters):
    """Comprova si una acció es pot pagar amb les hores que queden (màscara de pressupost).

    Una acció hi cap si, per a cada rol, persones x 4 hores <= hores restants.
    """
    tables, groups = ACTIONS[action]
    staff = staff_for(tables, groups, parameters)
    for role in ROLES:
        if remaining[role] is None:
            continue   # rol sense límit diari
        needed = staff[role] * HOURS_PER_SHIFT
        if needed > remaining[role]:
            return False
    return True


def reachable_states(env, days):
    """Tots els estats que l'agent es pot trobar en aquests dies amb accions permeses.

    Serveix per comprovar la cobertura de l'entrenament: un agent hauria d'haver
    visitat tots aquests estats.

    No cal simular: les hores que gasta un torn no depenen de l'atzar. Cada
    acció gasta persones x 4 hores per rol (les absències també ocupen el bloc
    i l'embolcall no crida reserves), i el nivell de previsió de cada torn surt
    de la previsió del dia i dels llindars. Per a cada dia recorrem, torn a torn,
    totes les combinacions d'hores restants que es poden assolir.
    """
    states = set()
    for day in days:
        totals = shift_totals(env.operating_days[day])
        # Al començar el dia queda tot el pressupost.
        frontier = [dict(env.daily_budget)]
        for shift in range(SHIFTS_PER_DAY):
            level = forecast_level(totals[shift], env.thresholds[shift])
            # Hores restants possibles al torn següent; la clau evita repetits.
            next_frontier = {}
            for remaining in frontier:
                states.add((shift, level, hours_level_from(remaining, env.daily_budget)))
                for action in range(len(ACTIONS)):
                    if not action_fits(action, remaining, env.parameters):
                        continue
                    tables, groups = ACTIONS[action]
                    staff = staff_for(tables, groups, env.parameters)
                    after = {}
                    for role in ROLES:
                        if remaining[role] is None:
                            after[role] = None
                        else:
                            after[role] = remaining[role] - staff[role] * HOURS_PER_SHIFT
                    key = tuple(after[role] for role in ROLES)
                    next_frontier[key] = after
            frontier = list(next_frontier.values())
    return states


class CasinoRLEnv:
    """Entorn per torns per a l'agent de Q-Learning.

    Un episodi és un dia operatiu (06:00-02:00) i té 5 passos, un per torn.

    Estat: tupla (torn, nivell de previsió, nivell d'hores)
      - torn: 0..4
      - nivell de previsió del torn: 0 baix, 1 mitjà, 2 alt (forecast.py)
      - nivell d'hores restants: 0 poques, 1 mitjanes, 2 moltes
    Acció: número de 0 a 24 (vegeu ACTIONS).
    """

    def __init__(self, operating_days, thresholds, scenario="normal", parameters=None):
        # operating_days: {data: 20 previsions horàries} (forecast.build_operating_days)
        # thresholds: llindars de nivell per torn (forecast.compute_level_thresholds),
        #             calculats NOMÉS amb els dies d'entrenament de la partició.
        self.operating_days = operating_days
        self.thresholds = thresholds
        if parameters is None:
            parameters = CasinoParameters()
        self.parameters = parameters
        self.simulator = CasinoEnvironment(parameters=parameters, scenario=scenario)

        # Pressupost diari complet de cada rol, en hores (p. ex. 30 crupiers x 8 h = 240 h).
        self.daily_budget = {}
        for role in ROLES:
            limit = parameters.max_staff_by_role.get(role)
            if limit is None or parameters.max_daily_hours_per_worker is None:
                self.daily_budget[role] = None   # sense límit diari
            else:
                self.daily_budget[role] = limit * parameters.max_daily_hours_per_worker

        self.forecast = None
        self.shift = 0
        self.done = True

    # ------------------------------------------------------------------
    # Inici d'un episodi
    # ------------------------------------------------------------------
    def reset(self, day, seed):
        """Comença un dia nou i retorna l'estat inicial.

        La seed fixa l'atzar del simulador (arribades, sort del casino,
        imprevistos). Amb la mateixa seed, dues polítiques diferents veuen
        exactament els mateixos clients: això permet comparar-les de manera justa.
        """
        self.forecast = self.operating_days[day]
        self.simulator.reset(start_slot=FIRST_SLOT, seed=seed)
        self.shift = 0
        self.done = False
        return self.state()

    # ------------------------------------------------------------------
    # Què veu l'agent
    # ------------------------------------------------------------------
    def hours_left(self):
        """Hores de servei que queden avui a cada rol (None = sense límit)."""
        first_hour = self.shift * HOURS_PER_SHIFT
        simulator_state = self.simulator.get_state(self.forecast[first_hour])
        remaining = {}
        for role in ROLES:
            remaining[role] = simulator_state.get(role + "_hours_left")
        return remaining

    def hours_level(self):
        """Nivell d'hores restants segons el rol més escàs (0, 1 o 2)."""
        return hours_level_from(self.hours_left(), self.daily_budget)

    def state(self):
        """Estat discret actual: (torn, nivell de previsió, nivell d'hores).

        Quan el dia s'ha acabat retorna None (estat final).
        """
        if self.done:
            return None
        total = shift_totals(self.forecast)[self.shift]
        level = forecast_level(total, self.thresholds[self.shift])
        return (self.shift, level, self.hours_level())

    def allowed_actions(self):
        """Accions que es poden pagar amb les hores que queden (màscara).

        Una acció és permesa si, per a cada rol, persones x 4 hores <= hores restants.
        Així el simulador mai no ha de retallar la plantilla en silenci.
        """
        remaining = self.hours_left()
        allowed = []
        for action in range(len(ACTIONS)):
            if action_fits(action, remaining, self.parameters):
                allowed.append(action)
        return allowed

    # ------------------------------------------------------------------
    # Un pas = un torn de 4 hores
    # ------------------------------------------------------------------
    def step(self, action):
        """Aplica l'acció durant tot el torn i retorna (nou estat, info, final).

        'info' és un diccionari amb el que ha passat al torn (benefici, espera,
        clients perduts, hores...). La recompensa es calcula fora, a rewards.py.
        """
        if self.done:
            raise RuntimeError("El dia ja s'ha acabat: crida reset() abans de step().")
        if action not in self.allowed_actions():
            raise ValueError(f"L'acció {action} no és permesa en aquest estat.")

        tables, groups = ACTIONS[action]
        staff = staff_for(tables, groups, self.parameters)

        # Acumuladors del torn.
        info = {
            "shift": self.shift,
            "action": action,
            "tables": tables,
            "groups": groups,
            "staff": dict(staff),
            "profit": 0.0,
            "revenue": 0.0,
            "costs": 0.0,
            "waiting_customer_minutes": 0.0,
            "arrivals": 0,
            "served_customers": 0,
            "abandoned_customers": 0,
            "staff_trimmed": 0,          # ha de ser sempre 0 gràcies a la màscara
            "hourly_arrivals": [],
            "hourly_open_tables": [],
            "hourly_open_groups": [],
            "customer_arrivals": [],
        }

        # 4 hores amb la mateixa plantilla i les mateixes unitats.
        # A la primera hora del torn el simulador fixa la plantilla; a les altres
        # tres li passem els mateixos números i no canvia res.
        first_hour = self.shift * HOURS_PER_SHIFT
        for hour in range(first_hour, first_hour + HOURS_PER_SHIFT):
            result = self.simulator.step(self.forecast[hour], staff, tables, groups)

            info["profit"] = info["profit"] + result["profit"]
            info["revenue"] = info["revenue"] + result["revenue"]
            info["costs"] = info["costs"] + result["costs"]
            info["waiting_customer_minutes"] = (
                info["waiting_customer_minutes"] + result["waiting_customer_minutes"]
            )
            info["arrivals"] = info["arrivals"] + result["arrivals"]
            info["served_customers"] = info["served_customers"] + result["served_customers"]
            info["abandoned_customers"] = (
                info["abandoned_customers"] + result["abandoned_customers"]
            )
            for count in result["staff_trimmed_by_role"].values():
                info["staff_trimmed"] = info["staff_trimmed"] + count
            for count in result["staff_trimmed_by_daily_hours"].values():
                info["staff_trimmed"] = info["staff_trimmed"] + count
            info["hourly_arrivals"].append(result["arrivals"])
            info["hourly_open_tables"].append(result["open_tables"])
            info["hourly_open_groups"].append(result["open_machine_groups"])
            info["customer_arrivals"].extend({
                "minute": customer["minute"] - FIRST_SLOT * 60,
                "type": customer["type"],
                "tables": result["open_tables"],
                "groups": result["open_machine_group_ids"],
            } for customer in result["customer_arrivals"])

        # Passem al torn següent.
        self.shift = self.shift + 1
        if self.shift == SHIFTS_PER_DAY:
            self.done = True
        return self.state(), info, self.done
