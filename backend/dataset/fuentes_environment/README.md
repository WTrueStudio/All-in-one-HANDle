# Fuentes del simulador del casino

Aquí explicamos de dónde salen los valores de [environment.py](../../simulation/environment.py). Si quieres rehacer las cuentas, las cifras originales están en [referencias_parametros.csv](referencias_parametros.csv).

## Ingresos de mesas y máquinas

Usamos la página 4 del informe del **Nevada Gaming Control Board**. Allí aparece cuánto ingresaron los casinos después de pagar los premios durante los doce meses terminados en agosto de 2026. La cifra se llama *Win Amount*. Tomamos dos filas, `Twenty One` para blackjack y `Total` dentro de `Slot Machines`. [Copia local del informe](nevada_gaming_revenue_2026-08.pdf#page=4) · [Informe original](https://prod.gaming.nv.gov/siteassets/content/about/gaming-revenue/monthly-revenue-report---august-2026.pdf#page=4)

La fila de blackjack da 1.242.370.000 USD para una media de 1.907 mesas. Al dividirlo por el número de mesas y por las 8.760 horas del año, obtenemos el ingreso por mesa y hora. Suponemos que una mesa tiene seis asientos y que, en promedio, está ocupado el 35 %. Al dividir el ingreso por esos 2,1 asientos ocupados, salen 35,41 USD por hora de juego y cliente. En el código lo redondeamos a **35 USD**.

Para las máquinas hacemos lo mismo con 10.952.175.000 USD y una media de 125.706 máquinas. Suponemos que cada máquina está ocupada el 40 % del tiempo. La cuenta da 24,86 USD por hora de uso y en el código usamos **25 USD**.

## Coste del personal

Las medianas de mayo de 2025 del **U.S. Bureau of Labor Statistics** son 16,50 USD/h para crupieres, 17,46 USD/h para otros trabajadores de servicios de juego y 18,28 USD/h para guardias de seguridad. La segunda cifra nos sirve para aproximar el salario del personal de máquinas. [Trabajadores de casinos](https://www.bls.gov/ooh/personal-care-and-service/gaming-services-occupations.htm) · [Personal de seguridad](https://www.bls.gov/ooh/protective-service/security-guards.htm) · [Informe salarial, páginas 15 y 16](https://www.bls.gov/news.release/archives/ocwage_05152026.pdf#page=15)

Para estimar lo que paga el casino, multiplicamos esos salarios por 1,38 y redondeamos. Así llegamos a **23 USD/h** por crupier (`dealer`), **24 USD/h** por empleado de máquinas (`slot_attendant`) y **25 USD/h** por guardia (`security`). Para el resto del personal usamos 25 USD/h.

## Afluencia y supuestos

El CSV de Kangwon Land contiene 744 franjas de una hora de agosto de 2026. Tomamos los tickets emitidos como referencia para la demanda. Al simular, esa cifra sirve como previsión y el número real de clientes de la franja se sortea con una distribución de Poisson. También se sortean la hora de llegada y la preferencia por mesa o máquina. [CSV horario de Kangwon Land](../afluencia_horaria_kangwonland_agosto_2026.csv)

Para empezar usamos un máximo de 30 minutos de espera. Suponemos sesiones de 45 minutos en mesas y 30 en máquinas, y que una de cada cuatro personas prefiere las mesas. También elegimos agrupar las máquinas de diez en diez. Mantener una mesa en servicio cuesta 4 USD/h y un grupo de máquinas, 6 USD/h. Puedes cambiar esos supuestos y la cobertura mínima de personal al configurar el simulador.

## Escenarios y turnos de personal

En el escenario bajo usamos el 75 % de la demanda prevista y del ingreso por hora ocupada. En el normal usamos el 100 % y en el alto, el 125 %. Sobre ese ingreso, cada franja aplica una variación aleatoria de hasta el 20 % en ambos sentidos. Estos porcentajes son supuestos del experimento.

Cada turno de personal dura cuatro franjas por defecto. Al empezar el turno elegimos quién queda de servicio y cuántas personas quedan de reserva por rol. La reserva cobra el 25 % de la tarifa normal mientras espera. Activar a alguien cuesta 20 USD y desde ese momento cobra la tarifa completa hasta el final del turno. Para comparar dos políticas, usad el mismo escenario, la misma previsión y la misma semilla en dos instancias del simulador.
