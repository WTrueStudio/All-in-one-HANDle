# Taules finals

### Escenaris de demanda

- Període: 01-08-2026 06:00 a 02-08-2026 02:00; 20 franges i 5.013 tiquets de previsió.
- Llavors: 42 a 71; mitjana i desviació estàndard mostral.
- Plantilla: 6 crupiers, 3 empleats de màquines, 2 vigilants i 1 supervisor.
- Es demanen 8 taules i 14 grups; s'obren 6 taules i 14 grups. Espera màxima 30 min.
- Sessions de 45 min a taules i 30 min a màquines; preferència per taules 25 %; variació d'ingressos del 20 %; incidències desactivades.

| Escenari | Arribades | Atesos | Espera mitjana (min) | Espera acumulada (clients·min) | Abandonaments | Ingressos estimats (USD) |
|---:|---:|---:|---:|---:|---:|---:|
| Baix | 3.745 ± 50 | 3.620 ± 48 | 4,94 ± 0,32 | 18.508 ± 1.290 | 126 ± 22 | 41.899 ± 1.131 |
| Normal | 4.981 ± 66 | 4.596 ± 52 | 7,51 ± 0,63 | 37.424 ± 3.393 | 385 ± 29 | 69.185 ± 2.387 |
| Alt | 6.234 ± 77 | 5.408 ± 41 | 19,43 ± 1,45 | 121.180 ± 10.130 | 826 ± 56 | 100.195 ± 3.125 |

### Costos

| Escenari | Cost personal (USD) | Cost instal·lacions (USD) | Benefici calculat (USD) |
|---:|---:|---:|---:|
| Baix | 6.040 ± 0 | 2.160 ± 0 | 33.699 ± 1.131 |
| Normal | 6.040 ± 0 | 2.160 ± 0 | 60.985 ± 2.387 |
| Alt | 6.040 ± 0 | 2.160 ± 0 | 91.995 ± 3.125 |

La cua final és zero en totes les rèpliques. Els ingressos són estimacions del model, no registres comptables reals.

## Baixa d'un crupier

| Cas | Arribades previstes | Arribades | Atesos | Espera mitjana (min) | Espera acumulada (clients·min) | Abandonaments | Taules per franja | Reserves activades | Ingressos estimats (USD) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Control | 190 | 178 | 178 | 0,09 | 15,7 | 0 | 6 / 6 | 0 | 3.162,75 |
| Baixa | 190 | 178 | 178 | 0,72 | 128,4 | 0 | 5 / 6 | 1 | 3.163,57 |

La llavor 3 produeix una baixa programada de crupier. Les arribades simulades coincideixen entre control i baixa. En tots dos casos la cua acaba buida i es mantenen oberts 14 grups de màquines.

## Backtracking

Plantilla sintètica: 30 crupiers, 12 empleats de màquines, 8 vigilants i 8 supervisors. Blocs 06-10, 10-14, 14-18 i 18-22; es demanen 15, 19, 14 i 12 crupiers, amb una reserva per bloc. Disponibilitat 06-22, màxim 8 h i descans mínim d'11 h. Els temps són medianes de 9 crides amb Python 3.11.0.

| Cas | Treballadors | Llocs de servei | Reserves | Solució | Mediana (ms) | Rang (ms) | Motiu si falla |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Plantilla completa | 58 | 60 | 4 | Sí | 1,178 | 1,014 a 1,761 |  |
| Baixa d'un crupier | 57 | 60 | 4 | No | 0,650 | 0,602 a 0,919 | El rol 'dealer' necesita 240 h de servicio y sus candidatos disponen de 232 h. |
| Conflicte de solapament | 2 | 3 | 0 | No | 0,106 | 0,103 a 0,223 | No se encontrÃ³ un horario completo. Una de las ramas que mÃ¡s avanzaron se bloqueÃ³ aquÃ­. El bloque 12:00â€“16:00 queda con 1 de 1 puestos de servicio sin cubrir para el rol 'supervisor'. Candidatos descartados en esa rama (1 por solapamiento). |

### Auditoria del pla vàlid

- Llocs coberts: 60 de servei i 4 de reserva.
- Treballadors unics utilitzats: 30; hores totals de servei: 240.
- Hores de servei per crupier: 8 a 8.
- Rols, disponibilitat, absència de solapaments i màxim d'hores: validats.
- Descans exacte d'11 h acceptat; 10 h 59 min rebutjat.
- Motiu retornat per al cas de baixa: El rol 'dealer' necesita 240 h de servicio y sus candidatos disponen de 232 h.
