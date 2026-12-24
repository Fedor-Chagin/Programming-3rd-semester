"""Исключения, которые может возвращать библиотека."""


class WeatherError(Exception):
    """Базовая ошибка работы с OpenWeather."""


class AuthenticationError(WeatherError):
    """API-ключ не принят сервером."""


class LocationNotFoundError(WeatherError):
    """Местоположение не найдено."""


class RateLimitError(WeatherError):
    """Превышено допустимое количество запросов."""


class RequestError(WeatherError):
    """Ошибка сети, сервера или формата ответа."""
