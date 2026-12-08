"""Recompensa de l'agent de Q-Learning (i de les polítiques de referència).

La recompensa defineix l'OBJECTIU: què vol dir "gestionar bé el casino".
Per això no és un hiperparàmetre que s'ajusti per obtenir més benefici, sinó
un supòsit que es fixa abans d'entrenar i s'aplica igual a totes les polítiques.

    recompensa del torn = benefici del torn - WAIT_PENALTY x minuts-client d'espera

- El benefici ja ve del simulador: ingressos dels clients atesos menys tots els
  costos (sous, cost de cada unitat oberta, guàrdia). Com que inclou el cost
  per unitat oberta, l'agent no aprèn a obrir-ho tot.
- La penalització d'espera evita l'altre extrem: tancar unitats per estalviar
  i deixar gent a la cua. Els clients que acaben jugant després d'esperar no
  resten benefici, però sí que tenen un cost d'imatge per al casino.
"""

# Decisió D1: 1 minut d'espera d'un client val 0,42 $.
# Criteri: és el que aquell client hauria jugat en un minut a una màquina
# (25 $/h / 60 min = 0,4167 $/min). Fem servir el valor de màquines perquè
# 3 de cada 4 clients van a màquines. És un supòsit i s'ha de declarar.
WAIT_PENALTY = 0.42

# Valors per a l'anàlisi de sensibilitat (només per mostrar com canvien els
# resultats, NO per triar el "millor").
SENSITIVITY_PENALTIES = [0.0, 0.42, 1.0]


def shift_reward(info, wait_penalty=WAIT_PENALTY):
    """Recompensa d'un torn a partir del diccionari 'info' de CasinoRLEnv.step().

    info["profit"]: benefici del torn en $ (ingressos - costos).
    info["waiting_customer_minutes"]: suma dels minuts que han esperat
    tots els clients durant el torn (10 clients x 3 minuts = 30).
    """
    penalty = wait_penalty * info["waiting_customer_minutes"]
    return info["profit"] - penalty
