# Fuentes del simulador del casino

Aquí explicamos de dónde salen los valores de [environment.py](../../simulation/environment.py). Si quieres rehacer las cuentas, las cifras originales están en [referencias_parametros.csv](referencias_parametros.csv).

## Ingresos de mesas y máquinas

Usamos la página 4 del informe del **Nevada Gaming Control Board**. Allí aparece cuánto ingresaron los casinos después de pagar los premios durante los doce meses terminados en agosto de 2026. La cifra se llama *Win Amount*. Tomamos dos filas, `Twenty One` para blackjack y `Total` dentro de `Slot Machines`. [Copia local del informe](nevada_gaming_revenue_2026-08.pdf#page=4) · [Informe original](https://prod.gaming.nv.gov/siteassets/content/about/gaming-revenue/monthly-revenue-report---august-2026.pdf#page=4)

La fila de blackjack da 1.242.370.000 USD para una media de 1.907 mesas. Al dividirlo por el número de mesas y por las 8.760 horas del año, obtenemos el ingreso por mesa y hora. Suponemos que una mesa tiene seis asientos y que, en promedio, está ocupado el 35 %. Al dividir el ingreso por esos 2,1 asientos ocupados, salen 35,41 USD por hora de juego y cliente. En el código lo redondeamos a **35 USD**.

Para las máquinas hacemos lo mismo con 10.952.175.000 USD y una media de 125.706 máquinas. Suponemos que cada máquina está ocupada el 40 % del tiempo. La cuenta da 24,86 USD por hora de uso y en el código usamos **25 USD**.

## Coste del personal

Las medianas de mayo de 2025 del **U.S. Bureau of Labor Statistics** son 16,50 USD/h para crupieres, 17,46 USD/h para otros trabajadores de servicios de juego y 18,28 USD/h para guardias de seguridad. La segunda cifra nos sirve para aproximar el salario del personal de máquinas. [Trabajadores de casinos](https://www.bls.gov/ooh/personal-care-and-service/gaming-services-occupations.htm) · [Personal de seguridad](https://www.bls.gov/ooh/protective-service/security-guards.htm) · [Informe salarial, páginas 15 y 16](https://www.bls.gov/news.release/archives/ocwage_05152026.pdf#page=15)

Para estimar lo que paga el casino, multiplicamos esos salarios por 1,38 y redondeamos. Así llegamos a **23 USD/h** por crupier (`dealer`), **24 USD/h** por empleado de máquinas (`slot_attendant`) y **25 USD/h** por guardia (`security`). Para el resto del personal usamos 25 USD/h.

La mediana de *First-line supervisors of gambling services workers* es de 30,68 USD/h. Al aplicar el factor 1,38, el coste estimado es de 42,34 USD/h. Usamos **42 USD/h** para `supervisor_hourly_cost`, con el mismo redondeo de los demás roles. [Informe salarial, página 16](https://www.bls.gov/news.release/archives/ocwage_05152026.pdf#page=16)

## Afluencia y supuestos

El CSV de Kangwon Land contiene 744 franjas de una hora de agosto de 2026. Tomamos los tickets emitidos como referencia para la demanda. Al simular, esa cifra sirve como previsión y el número real de clientes de la franja se sortea con una distribución de Poisson. También se sortean la hora de llegada y la preferencia por mesa o máquina. [CSV horario de Kangwon Land](../afluencia_horaria_kangwonland_agosto_2026.csv)

Para empezar usamos un máximo de 30 minutos de espera. Suponemos sesiones de 45 minutos en mesas y 30 en máquinas, y que una de cada cuatro personas prefiere las mesas. También elegimos agrupar las máquinas de diez en diez. Mantener una mesa en servicio cuesta 4 USD/h y un grupo de máquinas, 6 USD/h. Puedes cambiar esos supuestos y la cobertura mínima de personal al configurar el simulador.

Suponemos que el personal de reserva tarda 30 minutos en llegar desde que se le llama (`reserve_arrival_minutes`). Con `0`, se incorpora de inmediato. Desde la llamada cobra la tarifa completa y solo aporta capacidad al llegar. Si la llegada coincide con el inicio de una franja del mismo turno, puede trabajar durante toda esa franja. Si el turno acaba antes de la llegada o en ese mismo minuto, el coste salarial termina con el turno.

El límite de plantilla por turno suma personal de servicio y de reserva. Partimos de 30 crupieres, 12 empleados de máquinas, 8 vigilantes y 8 supervisores. `max_staff_by_role` permite cambiar el máximo de cada rol y poner límites a roles adicionales. Al empezar el turno se asigna primero la plantilla de servicio y luego se cubre la reserva con las plazas que quedan. Durante el turno, el máximo se aplica a la cantidad total de personal activo que se solicita. `step()` indica las plazas recortadas en `staff_trimmed_by_role`.

El presupuesto diario por rol multiplica ese máximo por `max_daily_hours_per_worker` (8 h por defecto, `None` para desactivarlo). La jornada empieza a las 06:00 y cada turno se imputa a la jornada en la que empieza, incluido el de 22:00 a 02:00. El servicio programado consume todo el turno, incluidas las bajas, porque el bloque sigue reservado en el horario. La guardia en espera no consume presupuesto. Al activarla, se descuentan las horas desde la llamada hasta el fin del turno. `step()` informa de estos recortes en `staff_trimmed_by_daily_hours` y `get_state()` muestra el saldo en horas en `<rol>_hours_left` (`None` con el presupuesto desactivado).

Este presupuesto es una condición necesaria para cubrir el servicio con la plantilla disponible, pero no es suficiente. La validación final corresponde a `assign_staff_blocks`, que comprueba descansos, disponibilidad y solapamientos, y aplica el `max_hours` de cada persona a todos los bloques de servicio del horario que recibe. Los bloques que se le pasan como reserva solo bloquean la disponibilidad de la persona.

Suponemos que el casino dispone de 20 mesas (`max_tables`) y 25 grupos de máquinas (`max_machine_groups`). Las peticiones por cantidad se recortan al máximo antes de comprobar la cobertura de personal. Si se piden grupos concretos, sus IDs deben estar entre 1 y `max_machine_groups`. Un máximo de 0 deshabilita ese tipo de unidad.

Cada supervisor en servicio puede cubrir hasta ocho mesas por defecto (`tables_per_supervisor`). Si se omite `supervisor` del servicio y de la reserva al programar el turno, se programan cero supervisores y no se abren mesas. El coste de la supervisión se incluye en `labor_cost`, también mientras terminan las partidas en curso. Configura `tables_per_supervisor=None` para desactivar explícitamente esta cobertura.

Suponemos que cada vigilante en servicio puede cubrir hasta diez unidades (`units_per_security_guard`). Una unidad es una mesa o un grupo de máquinas. Cuando hay unidades abiertas se necesita al menos un vigilante y se puede exigir un mínimo mayor con `minimum_security_staff`. Si la cobertura es insuficiente, se asigna primero a las mesas que cuentan con personal y después a los grupos en el orden solicitado. Las partidas en curso conservan la cobertura necesaria hasta terminar.

Los imprevistos están desactivados por defecto (`incidents_enabled`). Al activarlos, la probabilidad de baja es del 2 % por persona al inicio del turno (`absence_probability`). Sorteamos todas las plazas de cada rol incluido en `max_staff_by_role`, aunque la política programe menos personas. Si hay una baja en una plaza programada, la persona cobra el turno y queda fuera de servicio. Se puede llamar a alguien de reserva para cubrirla.

Cada jornada tiene un 10 % de probabilidad de que haya un pico (`demand_spike_probability`). El inicio se sortea entre los minutos del horario de 06:00 a 02:00 que dejan tiempo para todo el pico. Por defecto dura 180 minutos (`demand_spike_duration_minutes`) y multiplica la tasa de llegadas prevista por 1,5 (`demand_spike_multiplier`) en esos minutos. Cuando se reproduce un recuento conocido, se conserva ese recuento. `step()` indica en `incidents` si hubo bajas en el sorteo del turno o un pico en la franja. `absences_by_role` indica cuántas bajas afectaron al personal programado.

## Escenarios y turnos de personal

En el escenario bajo usamos el 75 % de la demanda prevista y del ingreso por hora ocupada. En el normal usamos el 100 % y en el alto, el 125 %. Sobre ese ingreso, cada franja aplica una variación aleatoria de hasta el 20 % en ambos sentidos. Estos porcentajes son supuestos del experimento.

Cada turno de personal dura cuatro franjas por defecto. Al empezar el turno elegimos quién queda de servicio y cuántas personas quedan de reserva por rol. La reserva cobra el 25 % de la tarifa normal mientras espera. Activar a alguien cuesta 20 USD y desde ese momento cobra la tarifa completa hasta el final del turno. Para comparar dos políticas, usad el mismo escenario, la misma previsión y la misma semilla en dos instancias del simulador.
