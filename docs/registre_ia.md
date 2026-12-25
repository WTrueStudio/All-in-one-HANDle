# Registre d’ús d’IA

## Tasca 1. Jornada i descans del personal

- `backend/algorithms/backtracking.py` · `assign_shifts`, `assign_staff_blocks`, `_parse_worker`, `_parse_interval` i `_group_shifts`. S’ha definit la jornada operativa a partir de les 06:00 i s’han admès blocs i disponibilitats que creuen mitjanit. El bloc de 22:00 a 02:00 compta a la jornada en què comença.
- `backend/algorithms/backtracking.py` · `_ShiftSearch.dfs_backtrack`. S’ha separat el control dels solapaments del descans entre jornades. La cerca restaura l’últim bloc i les hores pendents quan desfà una assignació, i conserva les diferències de descans que poden afectar una jornada posterior.
- `backend/algorithms/backtracking.py` · `_has_initial_coverage`. S’ha afegit una comprovació d’hores disponibles per rol per descartar plans que superen les hores de la plantilla qualificada abans d’entrar al DFS.
- `backend/tests/test_backtracking.py` i `backend/tests/test_backtracking.ipynb`. S’han afegit proves de blocs seguits i partits, solapaments, hores màximes, descans després de mitjanit i cobertura amb 58 empleats. S’han adaptat les comprovacions del notebook a la regla entre jornades.

## Tasca 2. Còmput de les guàrdies

- `backend/algorithms/backtracking.py` · `assign_staff_blocks`, `_assign_shifts` i `_group_shifts`. S’han distingit els llocs de guàrdia dels de servei. Les guàrdies continuen requerint que la persona tingui el rol i estigui disponible durant el bloc.
- `backend/algorithms/backtracking.py` · `_ShiftSearch.dfs_backtrack` i `_has_initial_coverage`. La guàrdia bloqueja possibles solapaments, deixa intactes les hores disponibles i manté el descans calculat a partir de l’últim bloc de servei. El filtre inicial només suma les hores de servei.
- `backend/tests/test_backtracking.py`. S’ha comprovat la cobertura amb 58 empleats i guàrdia de crupier a cada bloc, els límits d’hores i de descans, els solapaments amb guàrdies confirmades i la tria de guàrdia quan dues persones tenen descansos pendents diferents.

## Tasca 3. Motiu d’un horari inviable

- `backend/algorithms/backtracking.py` · `assign_shifts`, `assign_staff_blocks` i `_assign_shifts`. S’ha afegit l’opció `return_reason=True` per obtenir el pla i el motiu. Les crides existents continuen retornant el pla o `None`.
- `backend/algorithms/backtracking.py` · `_has_initial_coverage`, `_describe_block_shortage` i `_format_time`. S’han afegit missatges sobre els llocs que falten per cobrir en un bloc, els candidats compartits entre llocs simultanis i les hores insuficients per rol o de la plantilla.
- `backend/algorithms/backtracking.py` · `_ShiftSearch.dfs_backtrack`. Quan es demana el motiu, es guarda el bloqueig d’una de les branques que més ha avançat i el motiu pel qual s’han descartat candidats en aquella branca.
- `backend/tests/test_backtracking.py`. S’han comprovat les crides amb i sense motiu, els plans buits, els filtres de cobertura i un bloqueig per descans detectat durant el DFS.

## Tasca 4. Explicació del backtracking

- `backend/algorithms/backtracking.py` · `_ShiftSearch.dfs_backtrack` i `_crew_options`. S’ha documentat què representa cada nivell del DFS, com es desfà una tria i com els perfils equivalents permeten provar equips segons el nombre de persones de cada perfil.
- `backend/algorithms/backtracking.py` · `_has_initial_coverage`. S’han explicat les condicions necessàries de candidats i hores de servei que permeten descartar plans abans de la cerca.
- `backend/tests/test_backtracking.py`. S’han afegit un cas en què desfer la primera tria permet trobar l’horari i un cas en què la cobertura inicial passa però el DFS esgota els equips possibles.

## Tasca 5. Retard d’arribada de la guàrdia

- `backend/simulation/environment.py` · `CasinoParameters` i `CasinoEnvironment.reset`. S’ha afegit `reserve_arrival_minutes`, amb 30 minuts per defecte, i una cua d’arribades pendents perquè la capacitat reflecteixi qui ja és al casino.
- `backend/simulation/environment.py` · `CasinoEnvironment._update_staff`, `_process_staff_arrivals`, `_set_open_units` i `step`. La reserva cobra el sou sencer des de l’activació i compta per obrir unitats quan arriba. La simulació tracta l’arribada com un esdeveniment dins la franja i descarta les arribades pendents del torn anterior quan comença un torn nou.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_reserve_arrival.py`. S’ha documentat el retard i s’han comprovat els costos, l’arribada a mitja franja, el retard zero, les peticions repetides i el canvi de torn.

## Tasca 6. Límit de plantilla per rol

- `backend/simulation/environment.py` · `CasinoParameters`. S’han afegit màxims configurables per rol a partir de la plantilla de 58 empleats del projecte.
- `backend/simulation/environment.py` · `CasinoEnvironment._limit_staff_requests` i `step`. Les peticions de servei i reserva comparteixen el màxim i el servei té prioritat. Durant el torn s’acota la petició de servei. `step()` retorna les places retallades per rol a `staff_trimmed_by_role`.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_staff_limits.py`. S’han documentat els màxims i s’han comprovat el cas exacte, els excessos de diversos rols, les activacions durant el torn, el límit zero i la validació dels valors.

## Tasca 7. Màxim de taules i grups de màquines

- `backend/simulation/environment.py` · `CasinoParameters` i `CasinoEnvironment.step`. S’han afegit màxims configurables de 20 taules i 25 grups. Les peticions per quantitat es retallen abans de calcular la capacitat segons el personal. Els ID de grup fora de rang generen un error abans de canviar l’estat de la simulació.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_machine_groups.py`. S’han documentat els màxims i s’han comprovat els valors exactes, els excessos, els ID fora de rang, l’ordre dels ID vàlids i el límit zero.

## Tasca 8. Imprevistos de personal i demanda

- `backend/simulation/environment.py` · `CasinoParameters`, `CasinoEnvironment.reset`, `_sample_absences` i `_update_staff`. S’han afegit supòsits configurables i un sorteig de baixes a cada plaça de la plantilla a l’inici del torn. El sorteig usa `self._random` i la capacitat només incorpora les persones presents, amb la possibilitat d’activar la guàrdia i mantenint el sou de la persona de baixa.
- `backend/simulation/environment.py` · `CasinoEnvironment._demand_spikes_for_slot`, `_arrivals_for_slot`, `_sample_arrival_offsets` i `step`. S’ha afegit un sorteig diari de pic i del seu minut d’inici amb `self._random`. El multiplicador s’aplica a la previsió durant els minuts del pic. `step()` informa dels tipus d’imprevistos i de les baixes de la plantilla programada.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_incidents.py`. S’han documentat els supòsits i s’han comprovat la reproducció amb llavor, les diferències entre polítiques, les baixes cobertes per la guàrdia, els pics parcials i nocturns i el cas amb imprevistos desactivats.

## Tasca 9. Supervisió de taules

- `backend/simulation/environment.py` · `CasinoParameters`, `CasinoEnvironment.get_state`, `_update_staff` i `_calculate_capacity`. S’ha afegit una ràtio configurable de vuit taules per supervisor de servei. Els torns que inclouen el rol al servei o a la reserva apliquen la cobertura, també si en demanen zero.
- `backend/simulation/environment.py` · `CasinoEnvironment._hourly_payroll` i `_hourly_costs`. S’ha aplicat el salari del supervisor tant a la plantilla com a la cobertura necessària per acabar partides de taula.
- `backend/dataset/fuentes_environment/README.md` i `referencias_parametros.csv`. S’ha documentat la ràtio i s’ha registrat la mediana de 30,68 USD/h del mateix informe del BLS. Amb el factor 1,38 i l’arrodoniment establert, el cost és de 42 USD/h.
- `backend/tests/test_supervisors.py`. S’han comprovat la cobertura i els costos de supervisió, l’arribada de la reserva, les partides en curs i la compatibilitat de les crides que ometen el rol.

## Tasca 10. Seguretat proporcional a les unitats obertes

- `backend/simulation/environment.py` · `CasinoParameters` i `CasinoEnvironment._calculate_capacity`. S’ha afegit una ràtio configurable de deu unitats per vigilant. Les taules i els grups comparteixen la cobertura, amb prioritat per a les taules que tenen personal i després per als grups en l’ordre sol·licitat.
- `backend/simulation/environment.py` · `CasinoEnvironment._hourly_costs`. El cost de seguretat es calcula arrodonint a l’alça sobre les unitats en funcionament, incloses les que encara tenen partides en curs.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_security_coverage.py`. S’han documentat la ràtio i la prioritat. Les proves cobreixen el límit exacte, una unitat de més, la manca de vigilants, l’arribada d’una guàrdia i el cost de les partides en curs.

## Tasca 11. Fitxers generats de Python

- `.gitignore`. S’han afegit `__pycache__/` i `*.pyc` perquè Git ignori els fitxers generats per Python.
- `backend/algorithms/__pycache__/backtracking.cpython-311.pyc` i `backend/simulation/__pycache__/environment.cpython-311.pyc`. S’han tret els dos fitxers de l’índex amb `git rm --cached` i s’han conservat les còpies locals.
- `backend/tests/test_gitignore.py`. S’ha comprovat que Git ignora les memòries cau i el codi compilat, que admet fitxers font `.py` i que cap `.pyc` segueix rastrejat.

## Tasca 12. Pressupost diari d’hores de servei

- `backend/simulation/environment.py`. S’ha afegit un pressupost diari per rol de vuit hores per plaça per defecte, configurable amb `max_daily_hours_per_worker` i desactivable amb `None`. El pressupost segueix la jornada que comença a les 06:00 i imputa cada torn al dia en què comença, inclòs el de 22:00 a 02:00.
- El servei programat consumeix el torn sencer, incloses les baixes perquè el bloc continua reservat. Les guàrdies només consumeixen hores entre l’activació i el final del torn. `step()` informa dels retalls d’hores separadament a `staff_trimmed_by_daily_hours` i `get_state()` mostra el saldo per rol.
- `backend/tests/test_daily_staff_hours.py` i `backend/dataset/fuentes_environment/README.md`. S’han comprovat els retalls, el reinici del saldo, les guàrdies i una jornada exactament al límit que es pot assignar a 58 persones. El pressupost és una condició necessària, però no suficient. El backtracking continua validant els descansos, la disponibilitat i els solapaments i aplica `max_hours` a tot l’horari rebut.

## Tasca 13. Supervisió obligatòria de les taules

- `backend/simulation/environment.py` i `backend/dataset/fuentes_environment/README.md`. Ometre `supervisor` equival a programar-ne zero. La ràtio es desactiva amb `tables_per_supervisor=None`. El cost es cobra a `labor_cost`, també per acabar partides en curs. Ometre `security` o `slot_attendant` ja equivalia a zero i aplicava els límits de cobertura corresponents.
- `backend/tests/test_supervisors.py`. L’expectativa antiga d’una taula oberta amb el rol omès passa a zero. Les proves comproven també els límits de 8 i 16 taules, la desactivació explícita i els costos de supervisió.
- Les proves de retall de plantilla, cobertura de seguretat i arribada de reserves que necessiten obrir taules ara programen un supervisor. Els costos esperats que inclouen el personal de servei sumen els 42 USD/h del supervisor. La prova d’una baixa de crupier amb un màxim de zero supervisors desactiva la ràtio explícitament per comprovar la mateixa baixa i el mateix reemplaçament.

### Crides existents que ometien el supervisor

Línies de la revisió `78886b2`, abans dels canvis. S’han comptat les claus de servei i reserva, incloses les plantilles passades mitjançant variables.

| Fitxer | Línies |
| --- | --- |
| `backend/debug_backend.ipynb` | 145, 204, 252, 330, 331, 332, 333, 383 |
| `backend/tests/test_backtracking.ipynb` | 282 |
| `backend/tests/test_incidents.py` | 14, 15, 29, 50, 57, 69, 75, 91, 103, 106, 114, 117 |
| `backend/tests/test_machine_groups.py` | 14, 18, 26, 30, 38, 44, 51 |
| `backend/tests/test_reserve_arrival.py` | 50, 54, 67, 69, 79, 81, 87, 95, 106, 107, 112 |
| `backend/tests/test_security_coverage.py` | 12, 16, 21, 32, 42, 50, 53, 65, 67 |
| `backend/tests/test_staff_limits.py` | 24, 37, 40, 50 |
| `backend/tests/test_supervisors.py` | 21 |
| `backend/miniverse_routes.py` | Cap. El mòdul d’exportació de rutes de l’Alex no crida `step()`. |

Les crides detectades són dels notebooks i de les proves d’Ignacio. Les que demanen zero taules poden continuar ometent el rol. També s’omet expressament a les proves que verifiquen el tancament de taules i el mode sense ràtio.
