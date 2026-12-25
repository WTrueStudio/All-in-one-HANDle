# Traspàs: agent de Q-Learning del gestor de casino (part de l'Oriol)

Actualitzat el 2026-12-25. Substitueix el traspàs anterior i les seves correccions, que ja hi són integrades.

## Normes de treball (obligatòries)

- Parla amb l'Oriol en **català**. Sigues crític i realista. **Les decisions les pren l'Oriol:** abans de cada decisió de disseny, proposa-li opcions amb una recomanació i espera la resposta.
- **No facis commit ni push sense que l'Oriol t'ho demani.** Cap push forçat sense el seu permís explícit.
- **Els commits només tenen l'Oriol com a autor:** cap línia `Co-Authored-By` ni cap menció a la IA als missatges de commit o de PR.
- **No creïs ni modifiquis `backend/main.py`** sense consultar-ho: és un fitxer compartit amb l'equip. Les ordres de la fase 7 són a `backend/evaluation/evaluate.py`.
- Codi simple, amb bucles explícits i comentaris línia a línia en català. Els noms de variables i funcions, en anglès. Tests amb `unittest` a `backend/tests/`. S'executen **des de l'arrel del repositori**:
  `PYTHONIOENCODING=utf-8 python -B -m unittest discover -s backend/tests`
  Ara n'hi ha 170 i tots passen. Han d'estar en verd abans de cada commit.
- Cada aportació s'afegeix a `docs/registre_ia.md`, amb el mateix format que les tasques existents i el text "pendent de revisió per l'Oriol". **Aquest fitxer s'inclou als commits de la branca cada vegada.** Les entrades de la feina d'RL de les fases 1–5 es van escriure en un altre clon i no hi són: l'Oriol les buscarà; si no les troba, s'han de reconstruir a partir de `registre_experiments.csv` i dels commits, marcant-les com a "reconstruït".
- Cada decisió o experiment queda registrat a `backend/evaluation/registre_experiments.csv`, amb data i motiu, **abans** de veure'n els resultats.
- **Prohibit** canviar les accions (25), la recompensa (benefici − 0,42 × minuts-client d'espera) i les referències congelades de `backend/evaluation/baselines_frozen.json` (`final: true`; no es poden tocar `results` ni `verification`). Tampoc es pot ajustar res mirant dies d'avaluació, ni manipular cap referència perquè l'agent guanyi: si te'l demanen, refusa-ho.
- **Rangs de seeds**, que no es poden barrejar:

  | Ús | Rang |
  |---|---|
  | Entrenament | 0–99.999 |
  | Calibratge | 100.000+ |
  | Verificació | 200.000+ |
  | Avaluació final | 300.000+ |
  | Validació interna de les millores | 400.000+ |

  La seed d'una simulació és `base + índex_dia × 100 + repetició`. La mateixa seed dona els mateixos clients amb qualsevol política (comparacions aparellades).
- Els fitxers del repositori fan servir finals de línia CRLF.

## Entorn

- Python 3.13.9 (Anaconda).
- Llibreries externes: només **matplotlib 3.10.6** (per a `backend/evaluation/plots.py`), que porta **numpy 2.3.5**. La resta del codi d'RL fa servir només la biblioteca estàndard.
- Els tests són `unittest`; `pytest` (8.4.2) és opcional.

## Branques

| Branca | Commit | Contingut |
|---|---|---|
| `agent-rl-final` | aquesta | Tot l'estat actual: fases 6a (validació i decisió) i 6b fetes, codi de la fase 7 preparat. **Treballa aquí.** |
| `agent-rl-millores` | `2e21273` a GitHub | Codi de la validació interna sense executar. L'Ignacio hi va fer un merge el 2026-12-10 que torna a portar a l'historial els commits antics (`cfdf056`, `18747f1`, `3ec85c6`, amb la línia de coautoria). El codi és idèntic al de `b42d39d`. No s'ha tocat. |
| `agent-rl` | `2566811` | Fases 1–5 i els 9 agents de 3 nivells. |

`agent-rl-final` surt de `b42d39d` (historial sense coautoria). El `main` local està endarrerit respecte d'`origin/main`; no s'ha tocat.

## Fitxers clau

- `backend/simulation/forecast.py`: previsió per dia, particions i llindars.
- `backend/simulation/casino_rl_env.py`: MDP (5 torns de 4 h; estat = torn, nivell de previsió, nivell d'hores; 25 accions amb màscara de pressupost). `reachable_states()` calcula sense simular quins estats es poden assolir.
- `backend/simulation/rewards.py`, `backend/algorithms/reinforcement.py` (Q-Learning).
- `backend/evaluation/baselines.py`: referències aleatòria, constant i quadrant òptim.
- `backend/evaluation/train.py`: entrenament i registre. `agent_number_of_levels()` retorna 3 per als agents de la fase 5 (la seva corba no té `number_of_levels`). `state_coverage()` compara estats visitats i assolibles.
- `backend/evaluation/improvements.py`: validació interna de les millores (fase 6a).
- `backend/evaluation/manager_rule.py`: regla de gerent (fase 6b).
- `backend/evaluation/evaluate.py`: avaluació final (fase 7). **Escrit i provat amb tests, no executat.**
- `backend/evaluation/plots.py`: gràfics de la fase 7. Les corbes i la política apresa s'han provat amb els agents antics; la resta necessita `resultats_fase7.json`.
- `backend/evaluation/validacio_interna/`: agents, corbes i resultats de la fase 6a, i `decisio.json`.

**Columnes d'espera del CSV:** `agent_espera_min_dia` i `quadrant_espera_min_dia` són minuts-client d'espera **per dia** (abans es deien `..._min_client`, un nom erroni). `agent_espera_per_client` i `quadrant_espera_per_client` són l'espera per client real (suma d'espera / suma d'arribades); queden buides a les files anteriors al canvi.

## Decisions preses

- **Particions:** 3 blocs consecutius (1–10, 11–20 i 21–30 d'agost); s'entrena amb 20 dies i s'avalua amb 10; el 31 d'agost s'exclou.
- **D2, criteri d'èxit:** l'IC del 95 % de la diferència de recompensa per dia entre l'agent i el **quadrant òptim** ha de ser tot per sobre de 0, **i** l'espera per client no pot empitjorar més d'1 min. Globalment, l'agent és millor si ho compleix en **≥ 5 de 9 casos** a la condició amb imprevistos.
- **D6:** 30 seeds per dia d'avaluació.
- Els agents de la fase 5 es tracten com a agents de 3 nivells.
- **Regla de gerent:** una u per escenari i partició; arrodoniment al nivell permès més proper (empats cap amunt; mínim 5 taules i 6 grups si és permès). Si l'acció no és permesa: l'acció permesa amb menor |dif. taules| + |dif. grups|, i en empat la que té més taules; es compta quantes vegades passa.
- A la memòria, el sostre de la validació interna s'anomena **"sostre aproximat"**.
- La sensibilitat a l'espera (fase 7, punt 8) és opcional.

## Fet

### Fase 6a: validació interna (executada el 2026-12-09)

Partició 1, 14 dies per entrenar i 6 per comparar (25–30 d'agost), seeds 400.000+, 30 per dia. Recompensa mitjana per dia:

| Escenari | Variant | Recompensa | vs actual | Distància al sostre aprox. | Espera per client | Estats |
|---|---|---|---|---|---|---|
| low | actual | 17.561 | — | −0,27 % (per sobre) | 0,65 min | 30/30 |
| | A | 17.198 | −2,07 % | 1,81 % | 1,11 min | 50/50 |
| | A+B | 17.253 | −1,76 % | 1,50 % | 1,27 min | 50/50 |
| normal | actual | 35.283 | — | 1,25 % | 0,58 min | 30/30 |
| | A | 35.296 | +0,04 % | 1,21 % | 0,88 min | 50/50 |
| | A+B | 35.683 | +1,13 % | 0,13 % | 0,62 min | 50/50 |
| high | actual | 57.977 | — | 4,91 % | 1,62 min | 30/30 |
| | A | 60.003 | +3,50 % | 1,59 % | 1,19 min | 50/50 |
| | A+B | 60.254 | +3,93 % | 1,18 % | 1,50 min | 50/50 |

**Decisió (`decisio.json`):** A contra actual, +0,49 % → no s'adopta; A+B contra actual, +1,10 % → **s'adopta A+B** (5 nivells, α mínima 0,01, 60.000 episodis).

Lectura per a la memòria, sense reinterpretar la decisió:
- El marge és molt petit (0,10 punts per sobre de l'1 %) i dins del soroll amb 6 dies.
- La millora ve sobretot de `high`; a `low` A+B empitjora i l'espera per client gairebé es duplica.
- A+B canvia dues coses alhora; no se sap quina aporta la millora.
- El "sostre aproximat" no és un límit estricte: a `low` l'agent actual el supera.
- A `high`, l'agent actual treia menys que el quadrant (57.977 contra 59.915). És només informatiu, perquè el quadrant es va calibrar amb aquests dies, però suggereix que a `high` D2 serà difícil.

### Fase 6b: regla de gerent (calibrada el 2026-12-09)

| Escenari | P1 | P2 | P3 | Torns ajustats pel pressupost (de 1.000) |
|---|---|---|---|---|
| low | 0,55 | 0,55 | 0,55 | 0, 0, 0 |
| normal | 0,60 | 0,60 | 0,60 | 20, 10, 30 |
| high | 0,65 | 0,60 | 0,70 | 40, 100, 50 |

Les u són a `additional_references` de `baselines_frozen.json` (claus `rule` i `calibration`); `results` i `verification` no han canviat.

### Altres

- Els 9 agents de la fase 5 visiten els 30 estats assolibles.
- Ordres de la fase 7 a `evaluate.py` (no a `main.py`), amb els tests de la fase 7 ja escrits (cap dia d'avaluació a l'entrenament, calibratge ni llindars; seeds aparellades; D2; validació de plantilles; personal no retallat).

## Pendent, per ordre

### 1. Tancar la fase 6a: entrenar els agents definitius A+B

No s'ha llançat. Cal l'aprovació de l'Oriol abans de començar.

- Per escenari (3 particions seguides): `python -m backend.evaluation.improvements train_adopted <low|normal|high>`
- O per partició, per llançar-les en paral·lel: `python -m backend.evaluation.evaluate train <escenari> <0|1|2>`
- Es desen com a `backend/evaluation/agents/q_<escenari>_p<n>_AB.json`, sense sobreescriure els antics.
- Durada orientativa a l'ordinador anterior (6 nuclis físics): cada entrenament A+B de la validació va trigar 70–115 min amb 4 processos alhora. Amb 20 dies, una mica més.
- En acabar, comprova: cada agent visita tots els estats assolibles (fins a 65 amb 5 nivells; la nota del CSV ho diu), la seva `_curve.json` té `number_of_levels: 5`, i el CSV no té files barrejades (escriptures en paral·lel).

### 2. Fase 7: avaluació final

1. `python -m backend.evaluation.evaluate evaluate` (llegeix `decisio.json` i carrega els agents `_AB`). Desa `backend/evaluation/resultats_fase7.json` i afegeix una fila resum al CSV.
2. `python -m backend.evaluation.plots` (desa els gràfics a `backend/evaluation/figures/`).
3. Comprovacions:
   - `staff_trimmed` és 0 a totes les polítiques;
   - `days_not_staffable` és 0 a tots els casos;
   - `baselines_frozen.json` no té canvis a `results` ni a `verification`;
   - es compta quantes vegades la regla de gerent s'ajusta pel pressupost.
4. Explica els resultats tal com surten, inclosos D2 per cas i per escenari i la diferència amb les quatre referències. Si l'agent no compleix D2, s'explica sense canviar el criteri. El quadrant és òptim **només entre els horaris fixos** i s'ha d'anomenar així; a `low` la regla de gerent probablement el superarà.
5. Sensibilitat a l'espera (0 / 0,42 / 1, només a `normal`): opcional. Si es fa, resultats a part; no substitueix les referències congelades.

### 3. Fase 8: tancament

- Secció de resultats per a la memòria, amb les limitacions:
  - la durada de les sessions (45 i 30 min) és un supòsit;
  - el màxim és pla i els marges són petits;
  - el quadrant és òptim només entre els horaris fixos;
  - la regla de gerent veu la previsió exacta i l'agent només en veu nivells;
  - l'adopció d'A+B és per un marge petit i barreja dos canvis.
- Temes per a l'equip:
  - el canvi d'abast respecte de l'informe parcial (l'agent ja no decideix la plantilla; reserves i guàrdies queden fora);
  - la revisió de les referències per part d'un altre membre;
  - la confirmació de D2;
  - el merge de l'Ignacio a `agent-rl-millores`, que torna a portar els commits antics.
- L'Oriol revisa el codi i canvia "pendent de revisió" a `registre_ia.md`.
- PR cap a `main`, només quan l'Oriol ho demani.

## Decisions obertes de l'Oriol

- Si s'omple `quadrant_espera_per_client` a les 9 files `validacio_*` del 2026-12-09 amb el valor de `validacio_interna/resultats_<escenari>.json` (`frozen_schedule.wait_per_client`), o es deixen buides com ara.
- El calendari anterior (lliurament intern el 22 de desembre) ja ha passat: cal confirmar el termini nou.
- Què fer amb `agent-rl-millores` a GitHub, ara que `agent-rl-final` en conté tot l'estat.
