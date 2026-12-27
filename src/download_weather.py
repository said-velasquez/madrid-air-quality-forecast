"""Download hourly weather for central Madrid from Open-Meteo.

Two sources:
- the archive (observed weather), used to train the models;
- the previous runs API (the forecast issued the day before), used to test
  them in the same conditions as a real forecast.
"""

import pandas as pd
import requests

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"

# First day with a full day-ahead forecast in the previous runs API.
FIRST_FORECAST_DATE = "2024-01-20"

# Puerta del Sol, the centre of Madrid. Every station uses this weather.
LATITUDE = 40.4168
LONGITUDE = -3.7038

VARIABLES = [
    "temperature_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
    "surface_pressure",
    "relative_humidity_2m",
    "boundary_layer_height",
]

# The forecasts have no boundary layer height, so it is left out.
FORECAST_VARIABLES = [v for v in VARIABLES if v != "boundary_layer_height"]


def to_date_and_hour(weather):
    """Replace Open-Meteo's time column with date and hour (1-24)."""
    # Open-Meteo starts each day at 00:00; the measurements start at hour 1.
    time = pd.to_datetime(weather["time"])
    weather.insert(0, "date", time.dt.strftime("%Y-%m-%d"))
    weather.insert(1, "hour", time.dt.hour + 1)
    return weather.drop(columns="time")


def get_weather(start_date, end_date):
    """Return the observed weather, one row per date and hour.

    Only ERA5 is used. By default Open-Meteo mixes several sources over the
    years, which makes the wind jump (about 8.5 km/h a year before 2017, 10.7
    from 2017 to 2024). ERA5 arrives about 5 days late, so the last days are empty.
    """
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(VARIABLES),
        "models": "era5",
        "timezone": "Europe/Madrid",
    }
    response = requests.get(ARCHIVE_URL, params=params, timeout=120)
    response.raise_for_status()
    return to_date_and_hour(pd.DataFrame(response.json()["hourly"]))


def get_weather_forecast(start_date, end_date):
    """Return the weather forecast issued the day before, one row per date and hour."""
    # "_previous_day1" asks for the forecast made one day earlier.
    forecast_names = [f"{variable}_previous_day1" for variable in FORECAST_VARIABLES]
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(forecast_names),
        "timezone": "Europe/Madrid",
    }
    response = requests.get(PREVIOUS_RUNS_URL, params=params, timeout=300)
    response.raise_for_status()
    forecast = pd.DataFrame(response.json()["hourly"])

    # Use the same column names as the observed weather.
    forecast = forecast.rename(columns=dict(zip(forecast_names, FORECAST_VARIABLES)))
    return to_date_and_hour(forecast)


if __name__ == "__main__":
    print(get_weather_forecast("2025-01-05", "2025-01-06"))
