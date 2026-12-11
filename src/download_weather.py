"""Download hourly weather for central Madrid from the Open-Meteo archive."""

import pandas as pd
import requests

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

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


def get_weather(start_date, end_date):
    """Return one row per date and hour (1-24) with the weather variables."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(VARIABLES),
        "timezone": "Europe/Madrid",
    }
    response = requests.get(ARCHIVE_URL, params=params, timeout=120)
    response.raise_for_status()
    weather = pd.DataFrame(response.json()["hourly"])

    # Open-Meteo starts each day at 00:00; the measurements start at hour 1.
    time = pd.to_datetime(weather["time"])
    weather.insert(0, "date", time.dt.strftime("%Y-%m-%d"))
    weather.insert(1, "hour", time.dt.hour + 1)
    return weather.drop(columns="time")


if __name__ == "__main__":
    print(get_weather("2024-01-01", "2024-01-02"))
