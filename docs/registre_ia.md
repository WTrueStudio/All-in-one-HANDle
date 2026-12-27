# Registre dâ€™Ãºs dâ€™IA

## Tasca 1. Jornada i descans del personal

- `backend/algorithms/backtracking.py` Â· `assign_shifts`, `assign_staff_blocks`, `_parse_worker`, `_parse_interval` i `_group_shifts`. Sâ€™ha definit la jornada operativa a partir de les 06:00 i sâ€™han admÃ¨s blocs i disponibilitats que creuen mitjanit. El bloc de 22:00 a 02:00 compta a la jornada en quÃ¨ comenÃ§a.
- `backend/algorithms/backtracking.py` Â· `_ShiftSearch.dfs_backtrack`. Sâ€™ha separat el control dels solapaments del descans entre jornades. La cerca restaura lâ€™Ãºltim bloc i les hores pendents quan desfÃ  una assignaciÃ³, i conserva les diferÃ¨ncies de descans que poden afectar una jornada posterior.
- `backend/algorithms/backtracking.py` Â· `_has_initial_coverage`. Sâ€™ha afegit una comprovaciÃ³ dâ€™hores disponibles per rol per descartar plans que superen les hores de la plantilla qualificada abans dâ€™entrar al DFS.
- `backend/tests/test_backtracking.py` i `backend/tests/test_backtracking.ipynb`. Sâ€™han afegit proves de blocs seguits i partits, solapaments, hores mÃ ximes, descans desprÃ©s de mitjanit i cobertura amb 58 empleats. Sâ€™han adaptat les comprovacions del notebook a la regla entre jornades.

## Tasca 2. CÃ²mput de les guÃ rdies

- `backend/algorithms/backtracking.py` Â· `assign_staff_blocks`, `_assign_shifts` i `_group_shifts`. Sâ€™han distingit els llocs de guÃ rdia dels de servei. Les guÃ rdies continuen requerint que la persona tingui el rol i estigui disponible durant el bloc.
- `backend/algorithms/backtracking.py` Â· `_ShiftSearch.dfs_backtrack` i `_has_initial_coverage`. La guÃ rdia bloqueja possibles solapaments, deixa intactes les hores disponibles i mantÃ© el descans calculat a partir de lâ€™Ãºltim bloc de servei. El filtre inicial nomÃ©s suma les hores de servei.
- `backend/tests/test_backtracking.py`. Sâ€™ha comprovat la cobertura amb 58 empleats i guÃ rdia de crupier a cada bloc, els lÃ­mits dâ€™hores i de descans, els solapaments amb guÃ rdies confirmades i la tria de guÃ rdia quan dues persones tenen descansos pendents diferents.

## Tasca 3. Motiu dâ€™un horari inviable

- `backend/algorithms/backtracking.py` Â· `assign_shifts`, `assign_staff_blocks` i `_assign_shifts`. Sâ€™ha afegit lâ€™opciÃ³ `return_reason=True` per obtenir el pla i el motiu. Les crides existents continuen retornant el pla o `None`.
- `backend/algorithms/backtracking.py` Â· `_has_initial_coverage`, `_describe_block_shortage` i `_format_time`. Sâ€™han afegit missatges sobre els llocs que falten per cobrir en un bloc, els candidats compartits entre llocs simultanis i les hores insuficients per rol o de la plantilla.
- `backend/algorithms/backtracking.py` Â· `_ShiftSearch.dfs_backtrack`. Quan es demana el motiu, es guarda el bloqueig dâ€™una de les branques que mÃ©s ha avanÃ§at i el motiu pel qual sâ€™han descartat candidats en aquella branca.
- `backend/tests/test_backtracking.py`. Sâ€™han comprovat les crides amb i sense motiu, els plans buits, els filtres de cobertura i un bloqueig per descans detectat durant el DFS.

## Tasca 4. ExplicaciÃ³ del backtracking

- `backend/algorithms/backtracking.py` Â· `_ShiftSearch.dfs_backtrack` i `_crew_options`. Sâ€™ha documentat quÃ¨ representa cada nivell del DFS, com es desfÃ  una tria i com els perfils equivalents permeten provar equips segons el nombre de persones de cada perfil.
- `backend/algorithms/backtracking.py` Â· `_has_initial_coverage`. Sâ€™han explicat les condicions necessÃ ries de candidats i hores de servei que permeten descartar plans abans de la cerca.
- `backend/tests/test_backtracking.py`. Sâ€™han afegit un cas en quÃ¨ desfer la primera tria permet trobar lâ€™horari i un cas en quÃ¨ la cobertura inicial passa perÃ² el DFS esgota els equips possibles.

## Tasca 5. Retard dâ€™arribada de la guÃ rdia

- `backend/simulation/environment.py` Â· `CasinoParameters` i `CasinoEnvironment.reset`. Sâ€™ha afegit `reserve_arrival_minutes`, amb 30 minuts per defecte, i una cua dâ€™arribades pendents perquÃ¨ la capacitat reflecteixi qui ja Ã©s al casino.
- `backend/simulation/environment.py` Â· `CasinoEnvironment._update_staff`, `_process_staff_arrivals`, `_set_open_units` i `step`. La reserva cobra el sou sencer des de lâ€™activaciÃ³ i compta per obrir unitats quan arriba. La simulaciÃ³ tracta lâ€™arribada com un esdeveniment dins la franja i descarta les arribades pendents del torn anterior quan comenÃ§a un torn nou.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_reserve_arrival.py`. Sâ€™ha documentat el retard i sâ€™han comprovat els costos, lâ€™arribada a mitja franja, el retard zero, les peticions repetides i el canvi de torn.

## Tasca 6. LÃ­mit de plantilla per rol

- `backend/simulation/environment.py` Â· `CasinoParameters`. Sâ€™han afegit mÃ xims configurables per rol a partir de la plantilla de 58 empleats del projecte.
- `backend/simulation/environment.py` Â· `CasinoEnvironment._limit_staff_requests` i `step`. Les peticions de servei i reserva comparteixen el mÃ xim i el servei tÃ© prioritat. Durant el torn sâ€™acota la peticiÃ³ de servei. `step()` retorna les places retallades per rol a `staff_trimmed_by_role`.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_staff_limits.py`. Sâ€™han documentat els mÃ xims i sâ€™han comprovat el cas exacte, els excessos de diversos rols, les activacions durant el torn, el lÃ­mit zero i la validaciÃ³ dels valors.

## Tasca 7. MÃ xim de taules i grups de mÃ quines

- `backend/simulation/environment.py` Â· `CasinoParameters` i `CasinoEnvironment.step`. Sâ€™han afegit mÃ xims configurables de 20 taules i 25 grups. Les peticions per quantitat es retallen abans de calcular la capacitat segons el personal. Els ID de grup fora de rang generen un error abans de canviar lâ€™estat de la simulaciÃ³.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_machine_groups.py`. Sâ€™han documentat els mÃ xims i sâ€™han comprovat els valors exactes, els excessos, els ID fora de rang, lâ€™ordre dels ID vÃ lids i el lÃ­mit zero.

## Tasca 8. Imprevistos de personal i demanda

- `backend/simulation/environment.py` Â· `CasinoParameters`, `CasinoEnvironment.reset`, `_sample_absences` i `_update_staff`. Sâ€™han afegit supÃ²sits configurables i un sorteig de baixes a cada plaÃ§a de la plantilla a lâ€™inici del torn. El sorteig usa `self._random` i la capacitat nomÃ©s incorpora les persones presents, amb la possibilitat dâ€™activar la guÃ rdia i mantenint el sou de la persona de baixa.
- `backend/simulation/environment.py` Â· `CasinoEnvironment._demand_spikes_for_slot`, `_arrivals_for_slot`, `_sample_arrival_offsets` i `step`. Sâ€™ha afegit un sorteig diari de pic i del seu minut dâ€™inici amb `self._random`. El multiplicador sâ€™aplica a la previsiÃ³ durant els minuts del pic. `step()` informa dels tipus dâ€™imprevistos i de les baixes de la plantilla programada.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_incidents.py`. Sâ€™han documentat els supÃ²sits i sâ€™han comprovat la reproducciÃ³ amb llavor, les diferÃ¨ncies entre polÃ­tiques, les baixes cobertes per la guÃ rdia, els pics parcials i nocturns i el cas amb imprevistos desactivats.

## Tasca 9. SupervisiÃ³ de taules

- `backend/simulation/environment.py` Â· `CasinoParameters`, `CasinoEnvironment.get_state`, `_update_staff` i `_calculate_capacity`. Sâ€™ha afegit una rÃ tio configurable de vuit taules per supervisor de servei. Els torns que inclouen el rol al servei o a la reserva apliquen la cobertura, tambÃ© si en demanen zero.
- `backend/simulation/environment.py` Â· `CasinoEnvironment._hourly_payroll` i `_hourly_costs`. Sâ€™ha aplicat el salari del supervisor tant a la plantilla com a la cobertura necessÃ ria per acabar partides de taula.
- `backend/dataset/fuentes_environment/README.md` i `referencias_parametros.csv`. Sâ€™ha documentat la rÃ tio i sâ€™ha registrat la mediana de 30,68 USD/h del mateix informe del BLS. Amb el factor 1,38 i lâ€™arrodoniment establert, el cost Ã©s de 42 USD/h.
- `backend/tests/test_supervisors.py`. Sâ€™han comprovat la cobertura i els costos de supervisiÃ³, lâ€™arribada de la reserva, les partides en curs i la compatibilitat de les crides que ometen el rol.

## Tasca 10. Seguretat proporcional a les unitats obertes

- `backend/simulation/environment.py` Â· `CasinoParameters` i `CasinoEnvironment._calculate_capacity`. Sâ€™ha afegit una rÃ tio configurable de deu unitats per vigilant. Les taules i els grups comparteixen la cobertura, amb prioritat per a les taules que tenen personal i desprÃ©s per als grups en lâ€™ordre solÂ·licitat.
- `backend/simulation/environment.py` Â· `CasinoEnvironment._hourly_costs`. El cost de seguretat es calcula arrodonint a lâ€™alÃ§a sobre les unitats en funcionament, incloses les que encara tenen partides en curs.
- `backend/dataset/fuentes_environment/README.md` i `backend/tests/test_security_coverage.py`. Sâ€™han documentat la rÃ tio i la prioritat. Les proves cobreixen el lÃ­mit exacte, una unitat de mÃ©s, la manca de vigilants, lâ€™arribada dâ€™una guÃ rdia i el cost de les partides en curs.

## Tasca 11. Fitxers generats de Python

- `.gitignore`. Sâ€™han afegit `__pycache__/` i `*.pyc` perquÃ¨ Git ignori els fitxers generats per Python.
- `backend/algorithms/__pycache__/backtracking.cpython-311.pyc` i `backend/simulation/__pycache__/environment.cpython-311.pyc`. Sâ€™han tret els dos fitxers de lâ€™Ã­ndex amb `git rm --cached` i sâ€™han conservat les cÃ²pies locals.
- `backend/tests/test_gitignore.py`. Sâ€™ha comprovat que Git ignora les memÃ²ries cau i el codi compilat, que admet fitxers font `.py` i que cap `.pyc` segueix rastrejat.

## Tasca 12. Pressupost diari dâ€™hores de servei

- `backend/simulation/environment.py`. Sâ€™ha afegit un pressupost diari per rol de vuit hores per plaÃ§a per defecte, configurable amb `max_daily_hours_per_worker` i desactivable amb `None`. El pressupost segueix la jornada que comenÃ§a a les 06:00 i imputa cada torn al dia en quÃ¨ comenÃ§a, inclÃ²s el de 22:00 a 02:00.
- El servei programat consumeix el torn sencer, incloses les baixes perquÃ¨ el bloc continua reservat. Les guÃ rdies nomÃ©s consumeixen hores entre lâ€™activaciÃ³ i el final del torn. `step()` informa dels retalls dâ€™hores separadament a `staff_trimmed_by_daily_hours` i `get_state()` mostra el saldo per rol.
- `backend/tests/test_daily_staff_hours.py` i `backend/dataset/fuentes_environment/README.md`. Sâ€™han comprovat els retalls, el reinici del saldo, les guÃ rdies i una jornada exactament al lÃ­mit que es pot assignar a 58 persones. El pressupost Ã©s una condiciÃ³ necessÃ ria, perÃ² no suficient. El backtracking continua validant els descansos, la disponibilitat i els solapaments i aplica `max_hours` a tot lâ€™horari rebut.

## Tasca 13. SupervisiÃ³ obligatÃ²ria de les taules

- `backend/simulation/environment.py` i `backend/dataset/fuentes_environment/README.md`. Ometre `supervisor` equival a programar-ne zero. La rÃ tio es desactiva amb `tables_per_supervisor=None`. El cost es cobra a `labor_cost`, tambÃ© per acabar partides en curs. Ometre `security` o `slot_attendant` ja equivalia a zero i aplicava els lÃ­mits de cobertura corresponents.
- `backend/tests/test_supervisors.py`. Lâ€™expectativa antiga dâ€™una taula oberta amb el rol omÃ¨s passa a zero. Les proves comproven tambÃ© els lÃ­mits de 8 i 16 taules, la desactivaciÃ³ explÃ­cita i els costos de supervisiÃ³.
- Les proves de retall de plantilla, cobertura de seguretat i arribada de reserves que necessiten obrir taules ara programen un supervisor. Els costos esperats que inclouen el personal de servei sumen els 42 USD/h del supervisor. La prova dâ€™una baixa de crupier amb un mÃ xim de zero supervisors desactiva la rÃ tio explÃ­citament per comprovar la mateixa baixa i el mateix reemplaÃ§ament.

### Crides existents que ometien el supervisor

LÃ­nies de la revisiÃ³ `78886b2`, abans dels canvis. Sâ€™han comptat les claus de servei i reserva, incloses les plantilles passades mitjanÃ§ant variables.

| Fitxer | LÃ­nies |
| --- | --- |
| `backend/demo.ipynb` | 145, 204, 252, 330, 331, 332, 333, 383 |
| `backend/tests/test_backtracking.ipynb` | 282 |
| `backend/tests/test_incidents.py` | 14, 15, 29, 50, 57, 69, 75, 91, 103, 106, 114, 117 |
| `backend/tests/test_machine_groups.py` | 14, 18, 26, 30, 38, 44, 51 |
| `backend/tests/test_reserve_arrival.py` | 50, 54, 67, 69, 79, 81, 87, 95, 106, 107, 112 |
| `backend/tests/test_security_coverage.py` | 12, 16, 21, 32, 42, 50, 53, 65, 67 |
| `backend/tests/test_staff_limits.py` | 24, 37, 40, 50 |
| `backend/tests/test_supervisors.py` | 21 |
| `backend/miniverse_routes.py` | Cap. El mÃ²dul dâ€™exportaciÃ³ de rutes de lâ€™Alex no crida `step()`. |

Les crides detectades sÃ³n dels notebooks i de les proves dâ€™Ignacio. Les que demanen zero taules poden continuar ometent el rol. TambÃ© sâ€™omet expressament a les proves que verifiquen el tancament de taules i el mode sense rÃ tio.
