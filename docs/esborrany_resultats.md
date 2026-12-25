# Resultats de l'agent de Q-Learning (esborrany per a la memòria)

Esborrany del 2026-12-25, pendent de revisió per l'Oriol.

## Resum

Hem avaluat dues versions de l'agent contra un quadrant fix optimitzat. La versió que havíem triat abans d'avaluar (A+B) **no compleix el criteri d'èxit**: guanya en 3 casos de 9 i en calien 5. La versió inicial, més senzilla, guanya en 6 de 9. La versió final del projecte és la inicial, però **ho hem decidit després de veure aquests resultats**. Per això el 6 de 9 és una indicació, no una confirmació.

## Què es va fixar abans d'avaluar

- **Dades:** 30 dies d'agost en tres particions de 10 dies. Cada agent s'entrena amb 20 dies i s'avalua amb els altres 10, en tres escenaris de demanda (baix, normal i alt). Són 9 casos.
- **Simulació:** 30 repeticions per dia, amb els mateixos clients per a totes les polítiques.
- **Rival principal:** el quadrant òptim, que és el millor horari que hem trobat entre els fixos, calculat amb els dies d'entrenament.
- **Criteri d'èxit (D2):** en un cas, l'agent és millor si l'interval de confiança (IC) del 95 % de la diferència de recompensa per dia és tot per sobre de 0 i l'espera per client no empitjora més d'1 minut. Globalment, ho ha de complir en almenys 5 dels 9 casos amb imprevistos.
- **Versió principal:** A+B. Es va triar amb una validació interna perquè millorava la versió inicial un 1,10 %, just per sobre del mínim de l'1 % que havíem fixat.
- **Versió secundària:** l'agent inicial, avaluat amb els mateixos dies i repeticions. Vam deixar escrit que no canviaríem de versió segons el resultat.

| | Agent inicial | A+B |
|---|---|---|
| Nivells de previsió | 3 | 5 |
| Estats assolibles | 30 | 50 |
| Taxa d'aprenentatge mínima | 0,02 | 0,01 |
| Episodis d'entrenament | 30.000 | 60.000 |

## Què va sortir

La diferència és agent − quadrant, en dòlars de recompensa per dia. L'espera és en minuts per client, i entre parèntesis hi ha el canvi respecte del quadrant. Tot és amb imprevistos.

### Versió A+B (resultat fixat abans)

| Escenari | Partició | Diferència [IC 95 %] | Espera agent / quadrant | Compleix D2 |
|---|---|---|---|---|
| Baix | 1 | +664 [−281, 1.609] | 0,63 / 1,91 (−1,28) | no |
| Baix | 2 | +1.299 [642, 1.957] | 1,36 / 1,23 (+0,13) | sí |
| Baix | 3 | +1.285 [569, 2.002] | 0,71 / 0,31 (+0,40) | sí |
| Normal | 1 | +15 [−507, 538] | 0,58 / 1,32 (−0,74) | no |
| Normal | 2 | +1.538 [−115, 3.192] | 1,89 / 2,43 (−0,55) | no |
| Normal | 3 | +985 [394, 1.575] | 0,76 / 0,60 (+0,16) | sí |
| Alt | 1 | −2.014 [−4.794, 766] | 2,96 / 2,10 (+0,86) | no |
| Alt | 2 | +183 [−1.827, 2.194] | 2,74 / 2,16 (+0,58) | no |
| Alt | 3 | +928 [−1.710, 3.565] | 1,44 / 0,83 (+0,61) | no |
| **Baix** | 30 dies | +1.083 [673, 1.493] | 0,90 / 1,21 (−0,31) | sí |
| **Normal** | 30 dies | +846 [262, 1.430] | 1,07 / 1,48 (−0,41) | sí |
| **Alt** | 30 dies | −301 [−1.646, 1.044] | 2,44 / 1,75 (+0,69) | no |

**Total: 3 de 9. No compleix el criteri global.** A la partició 1, l'única que no es va fer servir per triar A+B, en compleix 0 de 3.

![Diferència entre A+B i el quadrant](../backend/evaluation/figures/diferencia_agent_quadrant.png)

### Agent inicial (versió final)

| Escenari | Partició | Diferència [IC 95 %] | Espera agent / quadrant | Compleix D2 |
|---|---|---|---|---|
| Baix | 1 | +1.008 [312, 1.704] | 1,06 / 1,91 (−0,85) | sí |
| Baix | 2 | +919 [359, 1.478] | 1,52 / 1,23 (+0,28) | sí |
| Baix | 3 | +1.220 [541, 1.898] | 0,90 / 0,31 (+0,59) | sí |
| Normal | 1 | +380 [−245, 1.005] | 0,73 / 1,32 (−0,59) | no |
| Normal | 2 | +956 [442, 1.470] | 2,35 / 2,43 (−0,09) | sí |
| Normal | 3 | +511 [−220, 1.242] | 0,42 / 0,60 (−0,17) | no |
| Alt | 1 | −612 [−1.398, 174] | 2,42 / 2,10 (+0,32) | no |
| Alt | 2 | +1.468 [633, 2.304] | 2,26 / 2,16 (+0,10) | sí |
| Alt | 3 | +1.415 [610, 2.219] | 0,82 / 0,83 (0,00) | sí |
| **Baix** | 30 dies | +1.049 [719, 1.378] | 1,17 / 1,21 (−0,05) | sí |
| **Normal** | 30 dies | +616 [285, 946] | 1,18 / 1,48 (−0,30) | sí |
| **Alt** | 30 dies | +757 [208, 1.306] | 1,90 / 1,75 (+0,15) | sí |

**Total: 6 de 9.** A la partició 1 en compleix 1 de 3.

![Diferència entre l'agent inicial i el quadrant](../backend/evaluation/figures/agent_inicial/diferencia_agent_quadrant.png)

### Altres referències

Casos (de 9) en què l'IC de la diferència de recompensa és tot per sobre de 0:

| Contra | Agent inicial | A+B |
|---|---|---|
| Política aleatòria | 9 | 9 |
| Política constant | 7 | 6 |
| Regla de gerent | 5 | 6 |

La regla de gerent és un rival fort a l'escenari baix: cap de les dues versions la supera clarament en cap partició. Sense imprevistos, D2 dona el mateix recompte contra el quadrant: 6 de 9 l'agent inicial i 3 de 9 A+B.

## Per què hem tornat a l'agent inicial

1. **La millora no s'ha confirmat.** Amb els 30 dies junts, la diferència A+B − inicial és de +34 [−230, 298] a l'escenari baix, +230 [−207, 667] al normal i −1.058 [−2.075, −41] a l'alt.
2. **A+B té errors greus alguns dies.** En 4 dels 90 dies deixa un torn sense cap taula oberta. El pitjor, el 7 d'agost a l'escenari alt, perd 12.117 contra el quadrant. Aquell dia gasta massa hores al principi i arriba al torn de 22 a 2 h sense pressupost per obrir taules. L'agent inicial no deixa cap torn sense taules.
3. **És més senzill.** Té menys estats i s'entrena amb la meitat d'episodis.

Una explicació possible és que l'estat només distingeix 3 nivells d'hores restants, i l'agent no veu bé que s'acaben. És una interpretació feta a posteriori i no l'hem comprovada amb cap experiment.

La validació interna comparava les versions amb només 6 dies i el marge va ser de 0,10 punts sobre el mínim. Era poc per triar amb seguretat.

## Com s'han de llegir aquests resultats

- **El resultat confirmatori és el d'A+B, i és negatiu.** L'agent inicial s'ha escollit mirant els mateixos dies amb què s'avalua, i això pot fer-lo semblar millor del que és. Per confirmar-lo caldrien dies nous.
- Cada agent s'ha entrenat una sola vegada. No sabem quina part de la diferència és atzar de l'entrenament.
- Tots els dies són d'un sol mes, i els dies seguits no són del tot independents.
- El quadrant és òptim només entre els horaris fixos.
- La durada de les sessions (45 i 30 minuts) és un supòsit.
- La regla de gerent veu la previsió exacta i l'agent només en veu nivells.
- Hem validat la plantilla de cada dia per separat. El descans d'11 h entre dies no forma part de l'avaluació.
