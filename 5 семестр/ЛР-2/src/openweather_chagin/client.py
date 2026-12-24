"""HTTP-клиент для OpenWeather API."""

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

import requests

from .exceptions import (
    AuthenticationError,
    LocationNotFoundError,
    RateLimitError,
    RequestError,
)
from .models import Weather


class WeatherClient:
    """Получение информации о погоде по городу или координатам."""

    BASE_URL = "https://api.openweathermap.org"

    def __init__(
        self,
        api_key: str,
        units: str = "metric",
        lang: str = "ru",
        timeout: float = 10.0,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Укажите API-ключ OpenWeather.")
        if units not in ("metric", "imperial", "standard"):
            raise ValueError("Допустимые единицы: metric, imperial, standard.")
        if not isinstance(lang, str) or not lang.strip():
            raise ValueError("Укажите язык описания погоды.")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Таймаут должен быть положительным числом.")

        self._api_key = api_key.strip()
        self.units = units
        self.lang = lang
        self.timeout = timeout

    def _request(self, path: str, params: Dict[str, Any]) -> Any:
        """Отправляет запрос и преобразует ошибки HTTP в исключения."""
        try:
            response = requests.get(
                self.BASE_URL + path,
                params={**params, "appid": self._api_key},
                timeout=self.timeout,
            )
        except requests.RequestException:
            # Не передаём наружу URL запроса: в нём может быть API-ключ.
            raise RequestError("Не удалось связаться с OpenWeather.") from None

        if response.status_code == 401:
            raise AuthenticationError("OpenWeather не принял API-ключ.")
        if response.status_code == 404:
            raise LocationNotFoundError("Местоположение не найдено.")
        if response.status_code == 429:
            raise RateLimitError("Превышен лимит запросов OpenWeather.")
        if not 200 <= response.status_code < 300:
            raise RequestError("Ошибка HTTP: {}".format(response.status_code))

        try:
            return response.json()
        except ValueError:
            raise RequestError("Сервер вернул некорректный JSON.") from None

    @staticmethod
    def _validate_coords(lat: float, lon: float) -> None:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Широта должна быть от -90 до 90, долгота от -180 до 180.")

    def _geocode(self, city: str) -> Tuple[float, float]:
        """Преобразует название города в географические координаты."""
        if not isinstance(city, str) or not city.strip():
            raise ValueError("Укажите название города.")
        data = self._request("/geo/1.0/direct", {"q": city.strip(), "limit": 1})
        if not isinstance(data, list):
            raise RequestError("Неожиданный формат ответа геокодера.")
        if not data:
            raise LocationNotFoundError("Город не найден.")
        try:
            lat, lon = float(data[0]["lat"]), float(data[0]["lon"])
            self._validate_coords(lat, lon)
            return lat, lon
        except (KeyError, IndexError, TypeError, ValueError):
            raise RequestError("Некорректные данные геокодера.") from None

    def _weather_params(self, lat: float, lon: float) -> Dict[str, Any]:
        self._validate_coords(lat, lon)
        return {"lat": lat, "lon": lon, "units": self.units, "lang": self.lang}

    def _parse_weather(self, data: Dict[str, Any], city: str) -> Weather:
        try:
            main = data["main"]
            return Weather(
                city=city,
                time=datetime.fromtimestamp(data["dt"], tz=timezone.utc),
                temperature=float(main["temp"]),
                feels_like=float(main["feels_like"]),
                humidity=int(main["humidity"]),
                pressure=int(main["pressure"]),
                wind_speed=float(data["wind"]["speed"]),
                description=data["weather"][0]["description"],
                units=self.units,
            )
        except (KeyError, IndexError, TypeError, ValueError, OverflowError, OSError):
            raise RequestError("Ответ OpenWeather не содержит ожидаемых данных.") from None

    def current(self, city: str) -> Weather:
        """Текущая погода по названию города (например, 'London,GB')."""
        lat, lon = self._geocode(city)
        return self.current_by_coords(lat, lon)

    def current_by_coords(self, lat: float, lon: float) -> Weather:
        """Текущая погода по широте и долготе."""
        data = self._request("/data/2.5/weather", self._weather_params(lat, lon))
        if not isinstance(data, dict):
            raise RequestError("Неожиданный формат данных о погоде.")
        return self._parse_weather(data, str(data.get("name", "")))

    def forecast(self, city: str) -> List[Weather]:
        """Прогноз на пять дней с шагом в три часа по названию города."""
        lat, lon = self._geocode(city)
        return self.forecast_by_coords(lat, lon)

    def forecast_by_coords(self, lat: float, lon: float) -> List[Weather]:
        """Прогноз на пять дней с шагом в три часа по координатам."""
        data = self._request("/data/2.5/forecast", self._weather_params(lat, lon))
        try:
            city = data["city"]["name"]
            entries = data["list"]
            if not isinstance(entries, list):
                raise TypeError
            return [self._parse_weather(entry, city) for entry in entries]
        except (KeyError, IndexError, TypeError, ValueError):
            raise RequestError("Неожиданный формат данных прогноза.") from None
