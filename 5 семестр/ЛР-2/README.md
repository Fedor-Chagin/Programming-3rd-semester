# ЛР-2. openweather-chagin

Разработка Python-пакета для работы с OpenWeather API и подготовки к публикации в TestPyPI.

**Пакет на TestPyPI:** [openweather-chagin 0.1.0](https://test.pypi.org/project/openweather-chagin/0.1.0/)

**Исходный код:** [GitHub](https://github.com/Fedor-Chagin/Programming-3rd-semester/tree/main/5%20%D1%81%D0%B5%D0%BC%D0%B5%D1%81%D1%82%D1%80/%D0%9B%D0%A0-2)

### Исследование существующих пакетов

- [requests](https://pypi.org/project/requests/) — библиотека для отправки HTTP-запросов и получения ответов. Используется непосредственно в данном проекте.
- [yandex-weather-api](https://pypi.org/project/yandex-weather-api/) — клиент API Яндекс Погоды, поддерживающий синхронные и асинхронные запросы.
- [python-open-weather](https://pypi.org/project/python-open-weather/) — библиотека получения текущей погоды по названию города. Возвращает данные о температуре, влажности, давлении и состоянии погоды.

В собственной библиотеке реализовано получение текущей погоды и прогноза по городу или координатам. Для удобства данные представлены в виде объекта Weather с отдельными атрибутами.

### Структура проекта

```
ЛР-2/
├── src/
│   └── openweather_chagin/
│       ├── __init__.py
│       ├── client.py
│       ├── models.py
│       ├── exceptions.py
│       └── py.typed
├── tests/
│   └── test_weather.py
├── ci/
│   └── openweather-ci.yml
├── requirements-dev.txt
├── .gitignore
├── LICENSE
├── MANIFEST.in
├── pyproject.toml
└── README.md
```

**client.py** содержит класс WeatherClient, который отправляет HTTP-запросы к OpenWeather API с помощью requests. При поиске по названию города сервис геокодирования получает широту и долготу, которые затем используются для запроса погоды.

**models.py** содержит модель Weather, в которую преобразуется JSON-ответ сервера.

**exceptions.py** содержит классы ошибок библиотеки (некорректный ключ, ненайденный город, превышение лимита запросов, ошибки сети).

**pyproject.toml** описывает имя, версию, зависимости и требования пакета, а также способ его сборки с помощью setuptools.

**__init__.py** определяет доступные при импорте классы библиотеки, а tests/ содержит модульные тесты.

### Установка

Требования: Python 3.8 или новее, API-ключ OpenWeather.

Для локальной установки из папки ЛР-2:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

В Windows (PowerShell) активация окружения: `.venv\Scripts\Activate.ps1`.

### Пример использования

Для получения реальных данных необходим ключ из [личного кабинета OpenWeather](https://home.openweathermap.org/api_keys).

На macOS (zsh) ключ можно передать программе через переменную окружения (команда read вводит ключ скрытно, без записи в историю команд):

```bash
read -s "OPENWEATHER_API_KEY?OpenWeather API key: " # zsh
export OPENWEATHER_API_KEY
echo
```

В Python:

```python
import os
from openweather_chagin import WeatherClient

client = WeatherClient(api_key=os.environ["OPENWEATHER_API_KEY"])

weather = client.current("Saint Petersburg")

print("Город:", weather.city)
print("Температура:", weather.temperature, "°C")
print("Ощущается как:", weather.feels_like, "°C")
print("Влажность:", weather.humidity, "%")
print("Давление:", weather.pressure, "гПа")
print("Скорость ветра:", weather.wind_speed, "м/с")
print("Описание:", weather.description)

forecast = client.forecast("Saint Petersburg")
for point in forecast[:3]:
    print(point.time, point.temperature, point.description)
```

Помимо поиска по городу, погоду можно получить по географическим координатам:

```python
weather = client.current_by_coords(59.93, 30.31)
forecast = client.forecast_by_coords(59.93, 30.31)
```

### API библиотеки

Параметры конструктора WeatherClient:

| Параметр | Назначение |
|---|---|
| api_key | Ключ доступа к OpenWeather (обязательный) |
| units | metric (по умолчанию), imperial или standard |
| lang | Язык описания погоды, по умолчанию ru |
| timeout | Максимальное ожидание ответа, по умолчанию 10 секунд |

Методы:

| Метод | Результат |
|---|---|
| current(city) | Текущая погода по городу |
| current_by_coords(lat, lon) | Текущая погода по координатам |
| forecast(city) | Прогноз по городу на пять дней с шагом в три часа |
| forecast_by_coords(lat, lon) | Такой же прогноз по координатам |

В metric температура в °C, скорость ветра в м/с; в imperial температура в °F, скорость в милях/ч; в standard температура в K, скорость в м/с. Давление и влажность остаются в гПа и процентах. Время возвращается в UTC.

### Обработка ошибок

```python
from openweather_chagin import WeatherError, LocationNotFoundError

try:
    weather = client.current("Несуществующий город")
except LocationNotFoundError:
    print("Город не найден")
except WeatherError as error:
    print(error)
```

### Тестирование

```bash
python -m unittest discover -s tests -v
```

В тестах HTTP-запросы подменяются объектами Mock, поэтому для их выполнения не нужен API-ключ и подключение к интернету.

### Покрытие кода и проверка качества

Для разработки используются дополнительные инструменты Coverage и Ruff из файла requirements-dev.txt. Они не являются зависимостями самой библиотеки и не устанавливаются конечному пользователю.

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check src tests
python -m coverage run -m unittest discover -s tests -v
python -m coverage report
```

Результат проверки на Python 3.14.6 (macOS):

```text
All checks passed!
Ran 16 tests
OK

Name                                   Stmts   Miss  Cover
----------------------------------------------------------
src/openweather_chagin/__init__.py         4      0   100%
src/openweather_chagin/client.py          86      0   100%
src/openweather_chagin/exceptions.py       5      0   100%
src/openweather_chagin/models.py           4      0   100%
----------------------------------------------------------
TOTAL                                     99      0   100%
```

Coverage измеряет покрытие исполняемых строк библиотеки. 100% покрытия не гарантирует отсутствия ошибок, но показывает, что каждая измеряемая строка была выполнена хотя бы в одном тесте. В первоначальной версии было 12 тестов; после расширения проверок некорректных ответов API их стало 16.

### Непрерывная интеграция (CI)

Для автоматического запуска тестов используется GitHub Actions. Workflow должен находиться в корне Git-репозитория, в .github/workflows/openweather-ci.yml. Его исходная копия находится в ci/openweather-ci.yml.

При изменениях в ЛР-2 и pull request GitHub создаёт временные окружения на Linux, Windows и macOS, выполняет тесты на Python 3.10–3.14, а на Linux дополнительно проверяет Python 3.8 и 3.9. Отдельная задача проверяет код через Ruff, собирает дистрибутивы и проверяет их через Twine. CI не использует API-ключ: сетевые запросы в тестах подменяются объектами Mock.

Если хотя бы один тест, проверка качества, требование 100% покрытия или проверка пакета не выполнены, соответствующая задача получит статус Failed. Это сигнал о необходимости исправить проект, а не ошибка на компьютере пользователя установленной библиотеки. Публикация новых версий автоматически не выполняется.

### Сборка и публикация

Сборка дистрибутивов в формате wheel и исходного архива:

```bash
python -m pip install build twine
python -m build
python -m twine check dist/*
```

Для публикации необходимо отдельно зарегистрироваться на [TestPyPI](https://test.pypi.org/account/register/), подтвердить почту, настроить двухфакторную аутентификацию и создать API-токен. Перед публикацией исходный код должен быть размещён на GitHub по ссылке, указанной в метаданных проекта.

```bash
python -m twine upload --repository testpypi dist/*
```

При запросе токена необходимо вводить его только в терминале, не сохраняя в исходном коде.

После публикации проверить установку в новом виртуальном окружении:

```bash
python -m pip install requests
python -m pip install --index-url https://test.pypi.org/simple/ --no-deps openweather-chagin
python -c "from openweather_chagin import WeatherClient; print(WeatherClient)"
```

Результат установки опубликованного пакета в чистом виртуальном окружении:

```text
Looking in indexes: https://test.pypi.org/simple/
Downloading openweather_chagin-0.1.0-py3-none-any.whl (10 kB)
Successfully installed openweather-chagin-0.1.0
<class 'openweather_chagin.client.WeatherClient'>
```

Результат публикации:

```text
Uploading openweather_chagin-0.1.0-py3-none-any.whl
Uploading openweather_chagin-0.1.0.tar.gz

View at:
https://test.pypi.org/project/openweather-chagin/0.1.0/
```

### Результат

Пакет собран в исходный архив и универсальный wheel средствами setuptools. Для первоначального выпуска все 12 модульных тестов успешно выполнены в Python 3.11 как для исходного кода, так и после локальной установки wheel. Тесты также успешно выполнены в Python 3.14.6. Синтаксис проекта совместим с Python 3.8+, совместимость со всеми промежуточными версиями отдельно не проверялась.

Результат модульных тестов:

```text
Ran 12 tests
OK
```

Проверка дистрибутивов:

```text
Checking dist/openweather_chagin-0.1.0-py3-none-any.whl: PASSED
Checking dist/openweather_chagin-0.1.0.tar.gz: PASSED
```

Проверка реального HTTP-запроса 24 декабря 2026 г. по городу Saint Petersburg:

```text
Weather(city='Новая Голландия', time=datetime.datetime(2026, 12, 24, 4, 32, 9, tzinfo=datetime.timezone.utc), temperature=1.74, feels_like=-2.74, humidity=92, pressure=1012, wind_speed=5.0, description='небольшой проливной дождь', units='metric')
```

Проверка прогноза (первые пять значений, время UTC):

```text
2026-12-24 06:00:00+00:00 1.74 небольшой дождь
2026-12-24 09:00:00+00:00 2.43 небольшой дождь
2026-12-24 12:00:00+00:00 3.63 пасмурно
2026-12-24 15:00:00+00:00 5.85 пасмурно
2026-12-24 18:00:00+00:00 6.9 пасмурно
```

Значения получены из OpenWeather API, а название локации соответствует названию, которое вернул сервис для запрошенных координат. Пакет версии 0.1.0 опубликован на TestPyPI.

Лицензия: MIT.
