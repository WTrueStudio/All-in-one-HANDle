"""Dades de previsió d'afluència per a l'agent de Q-Learning.

Aquest mòdul llegeix el CSV horari de Kangwon Land (agost de 2026) i el
converteix en el format que farà servir l'agent:

1. Dies operatius de 20 hores (de 06:00 a 02:00 del dia següent).
2. Totals de previsió per torn (5 torns de 4 hores).
3. Particions per a la validació creuada (3 blocs de 10 dies seguits).
4. Llindars per passar el total d'un torn a un nivell (0, 1, 2...). L'agent
   adoptat (A+B) fa servir 5 nivells; els agents de la fase 5, 3.

Tot és determinista: no hi ha cap atzar en aquest fitxer.
"""

import csv
from datetime import date, timedelta
from pathlib import Path


# Fitxer derivat pel grup a partir del CSV original dels quioscos.
# Ja exclou les files amb missatge d'error (100.919 entrades en total).
CSV_PATH = (
    Path(__file__).resolve().parent.parent
    / "dataset"
    / "afluencia_horaria_kangwonland_agosto_2026.csv"
)

# El casino obre a les 06:00 i tanca a les 02:00 del dia següent.
# Les mateixes hores fa servir el simulador (_OPENING_MINUTE = 6 * 60).
OPENING_HOUR = 6
HOURS_PER_DAY = 20          # de 06:00 a 02:00
HOURS_PER_SHIFT = 4         # igual que staff_shift_slots del simulador
SHIFTS_PER_DAY = 5          # 20 hores / 4 hores
NUMBER_OF_FOLDS = 3         # validació creuada amb 3 particions
# Nivells de previsió per defecte: 0 baix, 1 mitjà, 2 alt (agents de la fase 5).
# L'agent adoptat (A+B) en fa servir 5 i ho indica amb el paràmetre number_of_levels.
NUMBER_OF_LEVELS = 3


def load_hourly_entries(path=CSV_PATH):
    """Llegeix el CSV i retorna un diccionari {(data, hora): entrades}.

    La data és un objecte date i l'hora un enter de 0 a 23.
    """
    entries = {}
    # utf-8-sig treu el caràcter invisible (BOM) que hi ha a l'inici del fitxer.
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            day = date.fromisoformat(row["fecha"])
            hour = int(row["hora"])
            entries[(day, hour)] = int(row["entradas_emitidas"])
    return entries


def build_operating_days(entries):
    """Construeix els dies operatius a partir de les entrades per hora.

    Un dia operatiu D va de les 06:00 de D a les 02:00 de D+1, és a dir:
      - hores 6, 7, ..., 23 del dia D (18 hores)
      - hores 0 i 1 del dia D+1     (2 hores)
    Total: 20 hores. Les hores de 02:00 a 06:00 el casino està tancat.

    Retorna un diccionari {data: llista de 20 previsions}, ordenat per data.

    Si el CSV no té el dia D+1, el dia D no es pot completar i s'exclou.
    Això passa amb el 31 d'agost: el fitxer no té l'1 de setembre, i a més
    el mateix 31 d'agost només té dades de les hores 0 i 1 (el fitxer es va
    tallar aquell dia), que en realitat pertanyen al dia operatiu del 30.
    """
    # Primer busquem quines dates hi ha al CSV.
    dates_in_csv = set()
    for (day, hour) in entries:
        dates_in_csv.add(day)

    operating_days = {}
    for day in sorted(dates_in_csv):
        next_day = day + timedelta(days=1)
        if next_day not in dates_in_csv:
            # No tenim les hores 0 i 1 del dia següent: excloem el dia.
            continue

        forecast = []
        # Hores del mateix dia: de les 06:00 a les 23:00.
        for hour in range(OPENING_HOUR, 24):
            forecast.append(entries[(day, hour)])
        # Hores del dia següent que encara pertanyen a aquest dia: 00:00 i 01:00.
        for hour in range(0, HOURS_PER_DAY - (24 - OPENING_HOUR)):
            forecast.append(entries[(next_day, hour)])

        operating_days[day] = forecast
    return operating_days


def shift_totals(day_forecast):
    """Suma la previsió de cada torn de 4 hores.

    Exemple: el torn 0 són les hores 06:00-10:00, el torn 4 les 22:00-02:00.
    Retorna una llista de 5 enters.
    """
    totals = []
    for shift in range(SHIFTS_PER_DAY):
        first_hour = shift * HOURS_PER_SHIFT
        total = 0
        for position in range(first_hour, first_hour + HOURS_PER_SHIFT):
            total = total + day_forecast[position]
        totals.append(total)
    return totals


def make_folds(days):
    """Reparteix els dies en NUMBER_OF_FOLDS blocs de dies seguits.

    Amb 30 dies: [1-10 d'agost], [11-20 d'agost], [21-30 d'agost].
    Fem blocs seguits (i no intercalats) perquè un dia d'avaluació no tingui
    el dia anterior i el següent a l'entrenament: dies veïns s'assemblen molt
    i això afavoriria l'agent.
    """
    ordered = sorted(days)
    fold_size = len(ordered) // NUMBER_OF_FOLDS
    folds = []
    for fold in range(NUMBER_OF_FOLDS):
        start = fold * fold_size
        end = start + fold_size
        if fold == NUMBER_OF_FOLDS - 1:
            # Si els dies no es reparteixen exactament, l'últim bloc agafa la resta.
            end = len(ordered)
        folds.append(ordered[start:end])
    return folds


def split_fold(folds, fold_index):
    """Retorna (dies d'entrenament, dies d'avaluació) d'una partició.

    Els dies d'avaluació són el bloc fold_index; els d'entrenament, la resta.
    """
    evaluation_days = list(folds[fold_index])
    training_days = []
    for index in range(len(folds)):
        if index != fold_index:
            for day in folds[index]:
                training_days.append(day)
    return training_days, evaluation_days


def compute_level_thresholds(operating_days, training_days, number_of_levels=NUMBER_OF_LEVELS):
    """Calcula els llindars de nivell de cada torn amb els dies d'entrenament.

    Per a cada torn, ordenem els totals dels dies d'entrenament i agafem
    number_of_levels - 1 punts de tall, de manera que aproximadament la mateixa
    quantitat de dies quedi a cada nivell. Amb 3 nivells són terços; amb 5
    (variant A de les millores) són cinquens.

    IMPORTANT: només es fan servir els dies d'entrenament. Si féssim servir
    també els d'avaluació, l'agent "veuria" dades que no hauria de conèixer.

    Els llindars són per torn (no globals): així el nivell vol dir "més o
    menys gent del que és habitual en aquest torn", que és informació nova
    per a l'agent. Uns llindars globals només repetirien quin torn és.

    Retorna una llista de 5 elements (un per torn); cada element és una llista
    de number_of_levels - 1 llindars.
    """
    thresholds = []
    for shift in range(SHIFTS_PER_DAY):
        values = []
        for day in training_days:
            totals = shift_totals(operating_days[day])
            values.append(totals[shift])
        values.sort()

        cut_points = []
        for level in range(1, number_of_levels):
            # Amb 20 dies i 3 nivells: posicions 6 i 13 -> nivells de 6, 7 i 7 dies.
            # Amb 20 dies i 5 nivells: posicions 4, 8, 12 i 16 -> 4 dies per nivell.
            position = len(values) * level // number_of_levels
            cut_points.append(values[position])
        thresholds.append(cut_points)
    return thresholds


def forecast_level(total, shift_thresholds):
    """Converteix el total previst d'un torn en un nivell (0, 1, 2, ...).

    El nivell és el nombre de llindars que el total iguala o supera. Amb 2
    llindars (3 nivells):
      total <  llindar 1               -> nivell 0 (baix)
      llindar 1 <= total < llindar 2   -> nivell 1 (mitjà)
      total >= llindar 2               -> nivell 2 (alt)
    """
    level = 0
    for threshold in shift_thresholds:
        if total >= threshold:
            level = level + 1
    return level
