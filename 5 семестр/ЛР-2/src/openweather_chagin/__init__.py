"""Библиотека для работы с OpenWeather API."""

from .client import WeatherClient
from .exceptions import (
    AuthenticationError,
    LocationNotFoundError,
    RateLimitError,
    RequestError,
    WeatherError,
)
from .models import Weather

__all__ = [
    "WeatherClient",
    "Weather",
    "WeatherError",
    "AuthenticationError",
    "LocationNotFoundError",
    "RateLimitError",
    "RequestError",
]
