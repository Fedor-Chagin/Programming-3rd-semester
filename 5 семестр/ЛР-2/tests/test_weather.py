import unittest
from datetime import timezone
from unittest.mock import Mock, patch

import requests

from openweather_chagin import (
    AuthenticationError,
    LocationNotFoundError,
    RateLimitError,
    RequestError,
    Weather,
    WeatherClient,
)


def response(data=None, status=200):
    result = Mock(status_code=status)
    result.json.return_value = data
    return result


SAMPLE = {
    "name": "Saint Petersburg",
    "dt": 1700000000,
    "main": {"temp": 5.2, "feels_like": 1.8, "humidity": 80, "pressure": 1014},
    "wind": {"speed": 3.5},
    "weather": [{"description": "облачно"}],
}


class WeatherClientTests(unittest.TestCase):
    def setUp(self):
        self.client = WeatherClient("test-key")

    @patch("openweather_chagin.client.requests.get")
    def test_current_by_coords(self, get):
        get.return_value = response(SAMPLE)
        weather = self.client.current_by_coords(59.93, 30.31)
        self.assertIsInstance(weather, Weather)
        self.assertEqual(weather.city, "Saint Petersburg")
        self.assertEqual(weather.temperature, 5.2)
        self.assertEqual(weather.feels_like, 1.8)
        self.assertEqual(weather.humidity, 80)
        self.assertEqual(weather.pressure, 1014)
        self.assertEqual(weather.wind_speed, 3.5)
        self.assertEqual(weather.description, "облачно")
        self.assertEqual(weather.time.tzinfo, timezone.utc)
        self.assertEqual(weather.units, "metric")
        get.assert_called_once_with(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "lat": 59.93, "lon": 30.31, "units": "metric",
                "lang": "ru", "appid": "test-key",
            },
            timeout=10.0,
        )

    @patch("openweather_chagin.client.requests.get")
    def test_current_by_city(self, get):
        get.side_effect = [
            response([{"lat": 59.93, "lon": 30.31}]),
            response(SAMPLE),
        ]
        self.assertEqual(self.client.current("Saint Petersburg").temperature, 5.2)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[0].kwargs["params"]["q"], "Saint Petersburg")

    @patch("openweather_chagin.client.requests.get")
    def test_forecast(self, get):
        second = dict(SAMPLE, dt=SAMPLE["dt"] + 10800)
        get.side_effect = [
            response([{"lat": 59.93, "lon": 30.31}]),
            response({"city": {"name": "Saint Petersburg"}, "list": [SAMPLE, second]}),
        ]
        result = self.client.forecast("Saint Petersburg")
        self.assertEqual(len(result), 2)
        self.assertEqual((result[1].time - result[0].time).total_seconds(), 10800)
        self.assertTrue(get.call_args.args[0].endswith("/data/2.5/forecast"))

    @patch("openweather_chagin.client.requests.get")
    def test_custom_settings(self, get):
        get.return_value = response(SAMPLE)
        client = WeatherClient("test-key", units="imperial", lang="en", timeout=3)
        self.assertEqual(client.current_by_coords(0, 0).units, "imperial")
        self.assertEqual(get.call_args.kwargs["params"]["lang"], "en")
        self.assertEqual(get.call_args.kwargs["timeout"], 3)

    def test_invalid_key(self):
        with self.assertRaises(ValueError):
            WeatherClient(" ")

    def test_invalid_settings(self):
        with self.assertRaises(ValueError):
            WeatherClient("key", units="wrong")
        with self.assertRaises(ValueError):
            WeatherClient("key", timeout=0)
        with self.assertRaises(ValueError):
            WeatherClient("key", lang="")

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_location(self, get):
        with self.assertRaises(ValueError):
            self.client.current_by_coords(91, 0)
        with self.assertRaises(ValueError):
            self.client.current_by_coords(0, float("nan"))
        with self.assertRaises(ValueError):
            self.client.current("")
        get.assert_not_called()

    @patch("openweather_chagin.client.requests.get")
    def test_unknown_city(self, get):
        get.return_value = response([])
        with self.assertRaises(LocationNotFoundError):
            self.client.current("unknown-city")

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_geocoding_response(self, get):
        for data in ({"lat": 59.93}, [{"lat": 59.93}], [{"lat": 91, "lon": 0}]):
            with self.subTest(data=data):
                get.return_value = response(data)
                with self.assertRaises(RequestError):
                    self.client.current("Saint Petersburg")

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_current_response_type(self, get):
        get.return_value = response([])
        with self.assertRaises(RequestError):
            self.client.current_by_coords(0, 0)

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_forecast_response(self, get):
        for data in (
            {},
            {"city": {"name": "Saint Petersburg"}, "list": {}},
            {"city": {"name": "Saint Petersburg"}, "list": [{}]},
        ):
            with self.subTest(data=data):
                get.return_value = response(data)
                with self.assertRaises(RequestError):
                    self.client.forecast_by_coords(0, 0)

    @patch("openweather_chagin.client.requests.get")
    def test_forecast_by_coords(self, get):
        get.return_value = response(
            {"city": {"name": "Saint Petersburg"}, "list": [SAMPLE]}
        )
        result = self.client.forecast_by_coords(59.93, 30.31)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].city, "Saint Petersburg")
        self.assertEqual(result[0].temperature, 5.2)
        get.assert_called_once()

    @patch("openweather_chagin.client.requests.get")
    def test_http_errors(self, get):
        for status, error in [
            (401, AuthenticationError),
            (404, LocationNotFoundError),
            (429, RateLimitError),
            (500, RequestError),
        ]:
            with self.subTest(status=status):
                get.return_value = response(status=status)
                with self.assertRaises(error):
                    self.client.current_by_coords(0, 0)

    @patch("openweather_chagin.client.requests.get")
    def test_timeout_does_not_expose_key(self, get):
        get.side_effect = requests.Timeout("https://example.org/?appid=test-key")
        with self.assertRaises(RequestError) as context:
            self.client.current_by_coords(0, 0)
        self.assertNotIn("test-key", str(context.exception))

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_json(self, get):
        get.return_value = response()
        get.return_value.json.side_effect = ValueError()
        with self.assertRaises(RequestError):
            self.client.current_by_coords(0, 0)

    @patch("openweather_chagin.client.requests.get")
    def test_invalid_response(self, get):
        get.return_value = response({"unexpected": True})
        with self.assertRaises(RequestError):
            self.client.current_by_coords(0, 0)


if __name__ == "__main__":
    unittest.main()
