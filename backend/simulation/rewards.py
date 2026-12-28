"""
Recompensa: benefici menys penalització per espera.
"""

# 1 minut d'espera d'un client val 0,42 $.
# Criteri: és el que aquell client hauria jugat en un minut a una màquina
# (25 $/h / 60 min = 0,4167 $/min). Fem servir el valor de màquines perquè
# 3 de cada 4 clients van a màquines. És un supòsit.
WAIT_PENALTY = 0.42


def shift_reward(info, wait_penalty=WAIT_PENALTY):
    """Recompensa d'un torn a partir del diccionari 'info' de CasinoRLEnv.step().

    info["profit"]: benefici del torn en $ (ingressos - costos).
    info["waiting_customer_minutes"]: suma dels minuts que han esperat
    tots els clients durant el torn (10 clients x 3 minuts = 30).
    """
    penalty = wait_penalty * info["waiting_customer_minutes"]
    return info["profit"] - penalty
