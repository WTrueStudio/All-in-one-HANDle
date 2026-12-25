"""Proves de l'embolcall de l'entorn per a l'agent (backend/simulation/casino_rl_env.py)."""

import unittest
from random import Random

from backend.simulation.casino_rl_env import (
    ACTIONS,
    CLOSED_ACTION,
    CasinoRLEnv,
    staff_for,
)
from backend.simulation.environment import CasinoParameters
from backend.simulation.forecast import (
    build_operating_days,
    compute_level_thresholds,
    load_hourly_entries,
    make_folds,
    split_fold,
)


def make_env(incidents=True, scenario="normal"):
    """Entorn amb els dies d'entrenament de la partició 1."""
    days = build_operating_days(load_hourly_entries())
    training, _ = split_fold(make_folds(days), 0)
    thresholds = compute_level_thresholds(days, training)
    parameters = CasinoParameters(incidents_enabled=incidents)
    return CasinoRLEnv(days, thresholds, scenario=scenario, parameters=parameters), training


def run_day(env, day, seed, choose):
    """Executa un dia sencer. 'choose' rep (estat, accions permeses) i retorna una acció."""
    state = env.reset(day, seed)
    infos = []
    done = False
    while not done:
        action = choose(state, env.allowed_actions())
        state, info, done = env.step(action)
        infos.append(info)
    return infos


class StaffTests(unittest.TestCase):
    def test_actions_grid_has_25_actions_and_action_0_is_closed(self):
        self.assertEqual(len(ACTIONS), 25)
        self.assertEqual(ACTIONS[CLOSED_ACTION], (0, 0))
        self.assertEqual(ACTIONS[-1], (20, 25))

    def test_staff_ratios(self):
        parameters = CasinoParameters()
        self.assertEqual(
            staff_for(20, 25, parameters),
            {"dealer": 20, "supervisor": 3, "slot_attendant": 5, "security": 5},
        )
        self.assertEqual(
            staff_for(5, 6, parameters),
            {"dealer": 5, "supervisor": 1, "slot_attendant": 2, "security": 2},
        )
        self.assertEqual(
            staff_for(0, 0, parameters),
            {"dealer": 0, "supervisor": 0, "slot_attendant": 0, "security": 0},
        )


class EpisodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env, cls.training = make_env()

    def test_day_has_five_steps_and_final_state_is_none(self):
        infos = run_day(self.env, self.training[0], 1, lambda s, a: a[-1])
        self.assertEqual(len(infos), 5)
        self.assertIsNone(self.env.state())
        with self.assertRaises(RuntimeError):
            self.env.step(CLOSED_ACTION)

    def test_initial_state_has_all_hours(self):
        state = self.env.reset(self.training[0], 1)
        self.assertEqual(state[0], 0)
        self.assertIn(state[1], (0, 1, 2))
        self.assertEqual(state[2], 2)
        self.assertEqual(len(self.env.allowed_actions()), 25)

    def test_forbidden_action_is_rejected(self):
        # Obrim-ho tot tres torns: seguretat (16 blocs) ja no arriba al quart.
        self.env.reset(self.training[0], 1)
        for _ in range(3):
            self.env.step(len(ACTIONS) - 1)
        self.assertNotIn(len(ACTIONS) - 1, self.env.allowed_actions())
        self.assertIn(CLOSED_ACTION, self.env.allowed_actions())
        with self.assertRaises(ValueError):
            self.env.step(len(ACTIONS) - 1)

    def test_same_seed_and_actions_give_identical_results(self):
        first = run_day(self.env, self.training[3], 42, lambda s, a: a[len(a) // 2])
        second = run_day(self.env, self.training[3], 42, lambda s, a: a[len(a) // 2])
        self.assertEqual(first, second)

    def test_different_actions_see_the_same_customers(self):
        small = run_day(self.env, self.training[5], 7, lambda s, a: a[1])
        large = run_day(self.env, self.training[5], 7, lambda s, a: a[-1])
        for info_small, info_large in zip(small, large):
            self.assertEqual(info_small["hourly_arrivals"], info_large["hourly_arrivals"])
        # I, en canvi, els resultats econòmics sí que són diferents.
        self.assertNotEqual(small[0]["profit"], large[0]["profit"])

    def test_requested_units_open_when_nobody_is_absent(self):
        env, training = make_env(incidents=False)
        infos = run_day(env, training[0], 3, lambda s, a: a[-1])
        for info in infos:
            for open_tables in info["hourly_open_tables"]:
                self.assertEqual(open_tables, info["tables"])
            for open_groups in info["hourly_open_groups"]:
                self.assertEqual(open_groups, info["groups"])


class RandomPolicyTests(unittest.TestCase):
    def test_random_days_never_trim_staff_and_states_stay_in_range(self):
        env, training = make_env()
        rng = Random(0)
        for episode in range(200):
            day = training[rng.randrange(len(training))]
            state = env.reset(day, episode)
            done = False
            while not done:
                shift, level, hours = state
                self.assertTrue(0 <= shift <= 4)
                self.assertIn(level, (0, 1, 2))
                self.assertIn(hours, (0, 1, 2))
                allowed = env.allowed_actions()
                self.assertIn(CLOSED_ACTION, allowed)
                state, info, done = env.step(rng.choice(allowed))
                self.assertEqual(info["staff_trimmed"], 0)


if __name__ == "__main__":
    unittest.main()
