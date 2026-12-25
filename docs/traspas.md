# Traspàs: agent de Q-Learning del gestor de casino (part de l'Oriol)

Actualitzat el 2026-12-25. Substitueix el traspàs anterior i les seves correccions, que ja hi són integrades.

## Versió final del projecte

**L'agent inicial (3 nivells de previsió, α mínima 0,02, 30.000 episodis).** Fitxers: `backend/evaluation/agents/q_<escenari>_p<n>.json`.

També vam provar una variant amb més nivells de previsió i més entrenament, inicialment escollida com a versió final. Com que a l'avaluació només va complir el criteri en 3 de 9 casos, vam tornar a l'agent inicial (6 de 9); en haver-ho decidit després de veure els resultats, aquesta xifra és orientativa.

L'Oriol ho va decidir el 2026-12-25. Després va treure aquella variant i `registre_experiments.csv` del repositori. Continuen a l'historial de git (commit `ffd45e6`) i `docs/registre_ia.md` explica què es va fer. Esborrany per a la memòria: `docs/esborrany_resultats.md`.

## Normes de treball (obligatòries)

- Parla amb l'Oriol en **català**. Sigues crític i realista. **Les decisions les pren l'Oriol:** abans de cada decisió de disseny, proposa-li opcions amb una recomanació i espera la resposta.
- **No facis commit ni push sense que l'Oriol t'ho demani.** Cap push forçat sense el seu permís explícit.
- **Els commits només tenen l'Oriol com a autor:** cap línia `Co-Authored-By` ni cap menció a la IA als missatges de commit o de PR.
- **No creïs ni modifiquis `backend/main.py`** sense consultar-ho: és un fitxer compartit amb l'equip. Les ordres de la fase 7 són a `backend/evaluation/evaluate.py`.
- Codi simple, amb bucles explícits i comentaris línia a línia en català. Els noms de variables i funcions, en anglès. Tests amb `unittest` a `backend/tests/`. S'executen **des de l'arrel del repositori**:
  `PYTHONIOENCODING=utf-8 python -B -m unittest discover -s backend/tests`
  Ara n'hi ha 154 i tots passen. Han d'estar en verd abans de cada commit.
- Cada aportació s'afegeix a `docs/registre_ia.md`, amb el mateix format que les tasques existents i el text "pendent de revisió per l'Oriol". **Aquest fitxer s'inclou als commits de la branca cada vegada.** Les entrades originals de les fases 1–5, que estaven en un altre clon, es van recuperar i fusionar el 2026-12-25.
- Cada decisió s'apunta a `docs/registre_ia.md`, amb data i motiu.
- **Prohibit** canviar les accions (25), la recompensa (benefici − 0,42 × minuts-client d'espera) i les referències congelades de `backend/evaluation/baselines_frozen.json` (`final: true`; no es poden tocar `results` ni `verification`). Tampoc es pot ajustar res mirant dies d'avaluació, ni manipular cap referència perquè l'agent guanyi: si te'l demanen, refusa-ho.
- **Rangs de seeds**, que no es poden barrejar:

  | Ús | Rang |
  |---|---|
  | Entrenament | 0–99.999 |
  | Calibratge | 100.000+ |
  | Verificació | 200.000+ |
  | Avaluació final | 300.000+ |

  La seed d'una simulació és `base + índex_dia × 100 + repetició`. La mateixa seed dona els mateixos clients amb qualsevol política (comparacions aparellades).
- Els fitxers del repositori fan servir finals de línia CRLF.

## Entorn

- Des del 2026-12-25 (fase 7): **Python 3.12.10**, **matplotlib 3.10.6** i **numpy 2.5.5**, en un Ryzen 5 9600X (6 nuclis físics). Abans: Python 3.13.9 (Anaconda) i numpy 2.3.5. S'ha comprovat que amb 3.12 surten els mateixos números en 3 agents de la fase 5 i els seus quadrants (low P1, normal P2 i high P3).
- Llibreries externes: només matplotlib (per a `backend/evaluation/plots.py`), que porta numpy. La resta del codi d'RL fa servir només la biblioteca estàndard.
- Els tests són `unittest`; `pytest` (8.4.2) és opcional.

## Branques

| Branca | Commit | Contingut |
|---|---|---|
| `agent-rl-final` | aquesta | Tot l'estat actual: agent final, referències, regla de gerent i resultats de la fase 7. **Treballa aquí.** |
| `agent-rl-millores` | `2e21273` a GitHub | Codi de la validació interna sense executar. L'Ignacio hi va fer un merge el 2026-12-10 que torna a portar a l'historial els commits antics (`cfdf056`, `18747f1`, `3ec85c6`, amb la línia de coautoria). El codi és idèntic al de `b42d39d`. No s'ha tocat. |
| `agent-rl` | `2566811` | Fases 1–5 i els 9 agents de 3 nivells. |

`agent-rl-final` surt de `b42d39d` (historial sense coautoria). El `main` local està endarrerit respecte d'`origin/main`; no s'ha tocat.

## Fitxers clau

- `backend/simulation/forecast.py`: previsió per dia, particions i llindars.
- `backend/simulation/casino_rl_env.py`: MDP (5 torns de 4 h; estat = torn, nivell de previsió, nivell d'hores; 25 accions amb màscara de pressupost). `reachable_states()` calcula sense simular quins estats es poden assolir.
- `backend/simulation/rewards.py`, `backend/algorithms/reinforcement.py` (Q-Learning).
- `backend/evaluation/baselines.py`: referències aleatòria, constant i quadrant òptim.
- `backend/evaluation/train.py`: entrenament. `state_coverage()` compara estats visitats i assolibles.
- `backend/evaluation/manager_rule.py`: regla de gerent (fase 6b).
- `backend/evaluation/evaluate.py`: avaluació final (fase 7), executada el 2026-12-25. Ordre `evaluate`; resultats a `resultats_fase7.json`.
- `backend/evaluation/plots.py`: 6 gràfics de la fase 7, a `backend/evaluation/figures/`.

## Decisions preses

- **Particions:** 3 blocs consecutius (1–10, 11–20 i 21–30 d'agost); s'entrena amb 20 dies i s'avalua amb 10; el 31 d'agost s'exclou.
- **D2, criteri d'èxit:** l'IC del 95 % de la diferència de recompensa per dia entre l'agent i el **quadrant òptim** ha de ser tot per sobre de 0, **i** l'espera per client no pot empitjorar més d'1 min. Globalment, l'agent és millor si ho compleix en **≥ 5 de 9 casos** a la condició amb imprevistos.
- **D6:** 30 seeds per dia d'avaluació.
- **Regla de gerent:** una u per escenari i partició; arrodoniment al nivell permès més proper (empats cap amunt; mínim 5 taules i 6 grups si és permès). Si l'acció no és permesa: l'acció permesa amb menor |dif. taules| + |dif. grups|, i en empat la que té més taules; es compta quantes vegades passa.
- La sensibilitat a l'espera (fase 7, punt 8) és opcional.

## Fet

### Fase 6b: regla de gerent (calibrada el 2026-12-09)

| Escenari | P1 | P2 | P3 | Torns ajustats pel pressupost (de 1.000) |
|---|---|---|---|---|
| low | 0,55 | 0,55 | 0,55 | 0, 0, 0 |
| normal | 0,60 | 0,60 | 0,60 | 20, 10, 30 |
| high | 0,65 | 0,60 | 0,70 | 40, 100, 50 |

Les u són a `additional_references` de `baselines_frozen.json` (claus `rule` i `calibration`); `results` i `verification` no han canviat.

### Altres

- Els 9 agents visiten els 30 estats assolibles.
- Ordres de la fase 7 a `evaluate.py` (no a `main.py`), amb els tests de la fase 7 ja escrits (cap dia d'avaluació a l'entrenament, calibratge ni llindars; seeds aparellades; D2; validació de plantilles; personal no retallat).

### Fase 7: avaluació final (executada el 2026-12-25)

Diferència de recompensa per dia agent − quadrant, amb imprevistos i IC del 95 %:

| Cas | Diferència | D2 |
|---|---|---|
| low P1 | +1.008 [312, 1.704] | sí |
| low P2 | +919 [359, 1.478] | sí |
| low P3 | +1.220 [541, 1.898] | sí |
| normal P1 | +380 [−245, 1.005] | no |
| normal P2 | +956 [442, 1.470] | sí |
| normal P3 | +511 [−220, 1.242] | no |
| high P1 | −612 [−1.398, 174] | no |
| high P2 | +1.468 [633, 2.304] | sí |
| high P3 | +1.415 [610, 2.219] | sí |
| **Total** | | **6/9** (orientatiu, vegeu l'inici) |
| low, 30 dies | +1.049 [719, 1.378] | sí |
| normal, 30 dies | +616 [285, 946] | sí |
| high, 30 dies | +757 [208, 1.306] | sí |

- Sense imprevistos: també 6/9. L'espera mai incompleix D2 (com a molt +0,59 min per client).
- Contra les altres referències, l'agent té tot l'IC per sobre de 0 en 9/9 casos contra l'aleatòria, 7/9 contra la constant i 5/9 contra la regla de gerent (cap a low).
- Comprovacions: personal retallat 0, dies sense plantilla 0, `baselines_frozen.json` sense canvis. La regla de gerent s'ajusta pel pressupost en 360 de 13.500 torns.

**Descans d'11 h:** l'avaluació valida cada dia per separat, i per tant no el comprova. Un script temporal (fora del repositori) ha mirat els 10 dies seguits de cada partició, rol per rol, i en els 9 casos hi ha un repartiment possible amb 11 h de descans i 8 h al dia. No té en compte dies lliures ni baixes, i a la majoria de casos cal tota la plantilla de seguretat (8 de 8).

## Pendent, per ordre

### Fase 8: tancament

- Secció de resultats per a la memòria, amb les limitacions:
  - la durada de les sessions (45 i 30 min) és un supòsit;
  - el màxim és pla i els marges són petits;
  - el quadrant és òptim només entre els horaris fixos;
  - la regla de gerent veu la previsió exacta i l'agent només en veu nivells;
  - la versió final es va triar després de veure els resultats: el 6/9 és orientatiu;
  - cada combinació s'ha entrenat una sola vegada (una seed), i per tant no se sap quanta diferència ve de l'atzar de l'entrenament;
  - 9 casos amb 10 dies d'un sol mes; els dies seguits no són del tot independents;
  - el descans d'11 h entre dies no es comprova dins de l'avaluació.
- Temes per a l'equip:
  - el canvi d'abast respecte de l'informe parcial (l'agent ja no decideix la plantilla; reserves i guàrdies queden fora);
  - la revisió de les referències per part d'un altre membre;
  - la confirmació de D2;
  - el merge de l'Ignacio a `agent-rl-millores`, que torna a portar els commits antics.
- L'Oriol revisa el codi i canvia "pendent de revisió" a `registre_ia.md`.
- PR cap a `main`, només quan l'Oriol ho demani.

## Decisions obertes de l'Oriol

- Calendari: lliurament previst el 31/12/2026 (límit 1/1/2027) i examen el 8/1/2027.
- Integració: exportar un dia de l'agent al format JSON de l'Alex (branca `casino/reproductor-jornada-json`). Es farà amb l'agent inicial, escenari normal, partició 1. Missatge per a l'Alex i l'Ignacio preparat; no s'implementa fins que l'Oriol ho confirmi.
- Què fer amb `agent-rl-millores` a GitHub, ara que `agent-rl-final` en conté tot l'estat.
