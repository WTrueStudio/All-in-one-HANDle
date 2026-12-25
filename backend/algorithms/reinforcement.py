"""Agent de Q-Learning tabular.

L'agent guarda una taula Q: per a cada parella (estat, acció), quant val fer
aquella acció en aquell estat, és a dir, la recompensa que espera obtenir des
d'ara fins al final del dia si després continua actuant bé.

Després de cada pas (un torn) actualitza la taula amb la fórmula del Q-Learning:

    Q[s, a] <- Q[s, a] + alfa * (objectiu - Q[s, a])
    objectiu = r                                   si el dia s'ha acabat
    objectiu = r + gamma * max_a' Q[s', a']        si no

- r: recompensa del torn (rewards.py).
- max_a' Q[s', a']: el millor que l'agent creu que pot fer a partir del torn
  següent. El màxim es busca NOMÉS entre les accions permeses a s'.
- Fer servir el màxim (i no l'acció que farà de veritat) és el que fa que el
  Q-Learning sigui "off-policy": aprèn la política bona mentre explora.

Decisions (de l'Oriol):
- D3: alfa = max(1 / N(s, a), alpha_min), on N(s, a) és el nombre de vegades
  que s'ha actualitzat aquella parella. Al principi aprèn ràpid (fa la mitjana
  de les primeres mostres); després no baixa d'alpha_min perquè l'objectiu
  canvia mentre les altres Q milloren. alpha_min val 0,01 a l'agent adoptat
  (A+B, 60.000 episodis) i 0,02 (el valor per defecte) als agents de la fase 5.
- D4: gamma = 1. El dia té només 5 torns i acaba sempre, així que no cal
  descomptar el futur. Ho volem així perquè gastar hores al matí deixa menys
  personal per a la tarda: l'agent ha de valorar el futur tant com el present.
- Exploració epsilon-greedy: amb probabilitat epsilon tria una acció permesa
  a l'atzar; si no, la millor segons Q. Epsilon baixa de 1,0 a 0,05.
"""

import json
from random import Random


class QLearningAgent:
    def __init__(self, alpha_min=0.02, gamma=1.0, epsilon_start=1.0, epsilon_end=0.05, seed=0):
        self.alpha_min = alpha_min
        self.gamma = gamma
        self.epsilon_start = epsilon_start
        self.epsilon_end = epsilon_end
        self.epsilon = epsilon_start
        self.rng = Random(seed)
        self.q = {}        # {(estat, acció): valor}; si no hi és, val 0
        self.visits = {}   # {(estat, acció): nombre d'actualitzacions}

    # ------------------------------------------------------------------
    # Lectura de la taula
    # ------------------------------------------------------------------
    def get_q(self, state, action):
        """Valor Q d'una parella (0 si encara no s'ha vist mai)."""
        return self.q.get((state, action), 0.0)

    def best_action(self, state, allowed):
        """Acció permesa amb més Q. Els empats es desfan a l'atzar.

        Desfer empats a l'atzar és important al principi: totes les Q valen 0
        i, si triéssim sempre la primera, l'agent no provaria les altres.
        """
        best_value = None
        best_actions = []
        for action in allowed:
            value = self.get_q(state, action)
            if best_value is None or value > best_value:
                best_value = value
                best_actions = [action]
            elif value == best_value:
                best_actions.append(action)
        return self.rng.choice(best_actions)

    def best_value(self, state, allowed):
        """max_a Q[state, a] entre les accions permeses."""
        best = None
        for action in allowed:
            value = self.get_q(state, action)
            if best is None or value > best:
                best = value
        return best

    # ------------------------------------------------------------------
    # Decidir
    # ------------------------------------------------------------------
    def choose(self, state, allowed, explore=True):
        """Epsilon-greedy durant l'entrenament; sense explorar a l'avaluació."""
        if explore and self.rng.random() < self.epsilon:
            return self.rng.choice(allowed)
        return self.best_action(state, allowed)

    def set_epsilon_for_episode(self, episode, total_episodes, decay_fraction=0.7):
        """Epsilon baixa de manera geomètrica fins a epsilon_end.

        Arriba al mínim quan s'ha fet el 70 % dels episodis; a partir d'aquí
        es queda a epsilon_end (5 % d'exploració) fins al final.
        """
        decay_episodes = total_episodes * decay_fraction
        if episode >= decay_episodes:
            self.epsilon = self.epsilon_end
            return
        # factor per episodi tal que start * factor^decay_episodes = end
        factor = (self.epsilon_end / self.epsilon_start) ** (1.0 / decay_episodes)
        self.epsilon = self.epsilon_start * (factor ** episode)

    # ------------------------------------------------------------------
    # Aprendre
    # ------------------------------------------------------------------
    def update(self, state, action, reward, next_state, next_allowed, done):
        """Aplica la fórmula del Q-Learning a la parella (state, action)."""
        key = (state, action)
        self.visits[key] = self.visits.get(key, 0) + 1

        # D3: alfa = max(1/N, alpha_min)
        alpha = 1.0 / self.visits[key]
        if alpha < self.alpha_min:
            alpha = self.alpha_min

        if done:
            target = reward                       # no hi ha futur
        else:
            target = reward + self.gamma * self.best_value(next_state, next_allowed)

        old_value = self.get_q(state, action)
        self.q[key] = old_value + alpha * (target - old_value)

    # ------------------------------------------------------------------
    # Desar i carregar (JSON)
    # ------------------------------------------------------------------
    def save(self, path):
        """Desa la taula Q i les visites. Les claus són text: 'torn,nivell,hores|acció'."""
        data = {"q": {}, "visits": {}}
        for (state, action), value in self.q.items():
            data["q"][key_to_text(state, action)] = value
        for (state, action), count in self.visits.items():
            data["visits"][key_to_text(state, action)] = count
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=1)

    def load(self, path):
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        self.q = {}
        self.visits = {}
        for text, value in data["q"].items():
            self.q[text_to_key(text)] = value
        for text, count in data["visits"].items():
            self.visits[text_to_key(text)] = count


class GreedyPolicy:
    """Fa servir un agent ja entrenat sense explorar (per a l'avaluació)."""

    def __init__(self, agent):
        self.agent = agent

    def choose(self, state, allowed):
        return self.agent.choose(state, allowed, explore=False)


def key_to_text(state, action):
    return f"{state[0]},{state[1]},{state[2]}|{action}"


def text_to_key(text):
    state_text, action_text = text.split("|")
    parts = state_text.split(",")
    state = (int(parts[0]), int(parts[1]), int(parts[2]))
    return state, int(action_text)


def train(env, agent, training_days, episodes, reward_function, seed_offset=0, block=500):
    """Entrena l'agent durant 'episodes' dies simulats.

    A cada episodi tria un dia d'entrenament a l'atzar i fa servir una seed
    diferent (seed_offset + número d'episodi), de manera que l'agent veu molts
    dies diferents. Retorna la corba d'aprenentatge: la recompensa mitjana de
    cada bloc de 'block' episodis.
    """
    curve = []
    block_total = 0.0
    for episode in range(episodes):
        agent.set_epsilon_for_episode(episode, episodes)
        day = training_days[agent.rng.randrange(len(training_days))]
        state = env.reset(day, seed_offset + episode)
        episode_reward = 0.0
        done = False
        while not done:
            allowed = env.allowed_actions()
            action = agent.choose(state, allowed)
            next_state, info, done = env.step(action)
            reward = reward_function(info)
            next_allowed = []
            if not done:
                next_allowed = env.allowed_actions()
            agent.update(state, action, reward, next_state, next_allowed, done)
            episode_reward = episode_reward + reward
            state = next_state

        block_total = block_total + episode_reward
        if (episode + 1) % block == 0:
            curve.append(block_total / block)
            block_total = 0.0
    return curve
