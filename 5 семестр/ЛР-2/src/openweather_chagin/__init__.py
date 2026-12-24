"""Библиотека для работы с OpenWeather API."""

from .client import WeatherClient
from .models import Weather
from .exceptions import (
    AuthenticationError,
    LocationNotFoundError,
    RateLimitError,
    RequestError,
    WeatherError,
)

__all__ = [
    "WeatherClient",
    "Weather",
    "WeatherError",
    "AuthenticationError",
    "LocationNotFoundError",
    "RateLimitError",
    "RequestError",
]
