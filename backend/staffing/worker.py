"""Modelo interno de un trabajador ya validado para asignar turnos."""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Worker:
    """Trabajador normalizado y sus reglas de disponibilidad para el planificador."""

    id: str
    roles: frozenset[str]
    available_from: datetime
    available_until: datetime
    max_work: timedelta | None
    min_rest: timedelta

    def can_cover(self, role: str, start: datetime, end: datetime, work: timedelta) -> bool:
        """Indica si puede cubrir un puesto de ese rol en el intervalo indicado."""
        return (
            role in self.roles
            and self.available_from <= start
            and end <= self.available_until
            and (self.max_work is None or work <= self.max_work)
        )

    @property
    def available_work(self) -> timedelta:
        """Horas máximas de servicio que permite su ventana y su límite diario."""
        window = max(timedelta(), self.available_until - self.available_from)
        return window if self.max_work is None else min(window, self.max_work)
