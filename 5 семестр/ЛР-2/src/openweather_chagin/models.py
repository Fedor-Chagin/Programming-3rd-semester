"""Модели данных, возвращаемых клиентом."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Weather:
    """Снимок текущей или прогнозируемой погоды.

    Температура и скорость ветра зависят от выбранных единиц.
    Давление — в гПа, влажность — в процентах, время — UTC.
    """

    city: str
    time: datetime
    temperature: float
    feels_like: float
    humidity: int
    pressure: int
    wind_speed: float
    description: str
    units: str
