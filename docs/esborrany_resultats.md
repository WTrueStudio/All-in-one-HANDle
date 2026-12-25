# Resultats de l'agent de Q-Learning (esborrany per a la memòria)

Esborrany del 2026-12-25, pendent de revisió per l'Oriol.

## Resum

Hem comparat l'agent de Q-Learning amb un quadrant fix optimitzat. L'agent compleix el criteri d'èxit en 6 de 9 casos, i amb els 30 dies junts el compleix en els tres escenaris.

També vam provar una variant amb més nivells de previsió i més entrenament, inicialment escollida com a versió final. Com que a l'avaluació només va complir el criteri en 3 de 9 casos, vam tornar a l'agent inicial (6 de 9); en haver-ho decidit després de veure els resultats, aquesta xifra és orientativa.

## Què es va fixar abans d'avaluar

- **Dades:** 30 dies d'agost en tres particions de 10 dies. Cada agent s'entrena amb 20 dies i s'avalua amb els altres 10, en tres escenaris de demanda (baix, normal i alt). Són 9 casos.
- **Simulació:** 30 repeticions per dia, amb els mateixos clients per a totes les polítiques.
- **Rival principal:** el quadrant òptim, que és el millor horari que hem trobat entre els fixos, calculat amb els dies d'entrenament.
- **Criteri d'èxit (D2):** en un cas, l'agent és millor si l'interval de confiança (IC) del 95 % de la diferència de recompensa per dia és tot per sobre de 0 i l'espera per client no empitjora més d'1 minut. Globalment, ho ha de complir en almenys 5 dels 9 casos amb imprevistos.

L'agent té 3 nivells de previsió i 30 estats assolibles, una taxa d'aprenentatge mínima de 0,02 i 30.000 episodis d'entrenament.

## Què va sortir

La diferència és agent − quadrant, en dòlars de recompensa per dia. L'espera és en minuts per client, i entre parèntesis hi ha el canvi respecte del quadrant. Tot és amb imprevistos.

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

![Diferència entre l'agent i el quadrant](../backend/evaluation/figures/diferencia_agent_quadrant.png)

### Altres referències

Casos (de 9) en què l'IC de la diferència de recompensa és tot per sobre de 0:

| Contra | Agent |
|---|---|
| Política aleatòria | 9 |
| Política constant | 7 |
| Regla de gerent | 5 |

La regla de gerent és un rival fort a l'escenari baix: l'agent no la supera clarament en cap partició. Sense imprevistos, l'agent també compleix D2 contra el quadrant en 6 de 9 casos.

## Com s'han de llegir aquests resultats

- Cada agent s'ha entrenat una sola vegada. No sabem quina part de la diferència és atzar de l'entrenament.
- Tots els dies són d'un sol mes, i els dies seguits no són del tot independents.
- El quadrant és òptim només entre els horaris fixos.
- La durada de les sessions (45 i 30 minuts) és un supòsit.
- La regla de gerent veu la previsió exacta i l'agent només en veu nivells.
- Hem validat la plantilla de cada dia per separat. El descans d'11 h entre dies no forma part de l'avaluació.
