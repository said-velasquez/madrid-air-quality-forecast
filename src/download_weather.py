"""Download hourly weather for central Madrid from Open-Meteo.

Three sources:
- the archive (observed weather), used to train the models;
- the previous runs API (the forecast issued the day before), used to test
  them in the same conditions as a real forecast;
- the forecast API (the latest forecast), used for the daily prediction.
"""

import pandas as pd
import requests

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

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

# The forecast wind is lower than ERA5, the weather the model was trained with.
# Mean daily difference in 2024 (forecast minus ERA5), from notebooks/04_features.ipynb.
WIND_BIAS = -1.4274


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


def get_latest_forecast(date):
    """Return the latest weather forecast for one date, one row per hour."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": date,
        "end_date": date,
        "hourly": ",".join(FORECAST_VARIABLES),
        "timezone": "Europe/Madrid",
    }
    response = requests.get(FORECAST_URL, params=params, timeout=60)
    response.raise_for_status()
    return to_date_and_hour(pd.DataFrame(response.json()["hourly"]))


def forecast_to_daily(forecast):
    """Turn an hourly forecast into the daily weather the model uses.

    Same summary as in notebooks/04_features.ipynb: the mean of each variable,
    the total precipitation, and the wind corrected with WIND_BIAS.
    """
    daily = forecast.groupby("date").agg(
        temperature=("temperature_2m", "mean"),
        precipitation=("precipitation", "sum"),
        wind_speed=("wind_speed_10m", "mean"),
        pressure=("surface_pressure", "mean"),
        humidity=("relative_humidity_2m", "mean"),
    )
    daily["wind_speed"] = daily["wind_speed"] - WIND_BIAS
    return daily


if __name__ == "__main__":
    tomorrow = (pd.Timestamp.now(tz="Europe/Madrid") + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    print(forecast_to_daily(get_latest_forecast(tomorrow)))
