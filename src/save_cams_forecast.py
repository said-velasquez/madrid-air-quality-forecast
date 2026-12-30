"""Save today's CAMS NO2 forecast for every station, as a CSV file in cams_forecasts/.

The forecast comes from the Open-Meteo Air Quality API (cams_europe domain).
Open-Meteo only keeps the latest forecast for past days, so this script has to
run every day to keep the forecast that was issued one day ahead.
"""

import pandas as pd
import requests

from download_data import PROJECT_ROOT

API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
META_URL = "https://air-quality-api.open-meteo.com/data/cams_europe/static/meta.json"
CAMS_DIR = PROJECT_ROOT / "cams_forecasts"

# A copy of the station list, so the daily run does not depend on the city portal.
STATIONS_PATH = PROJECT_ROOT / "stations.csv"


def get_run_date():
    """Return the date (YYYY-MM-DD) of the CAMS run that the API is currently serving.

    CAMS Europe runs once a day and appears on Open-Meteo around midday UTC,
    so in the morning the API still serves the previous day's run.
    """
    response = requests.get(META_URL, timeout=60)
    response.raise_for_status()
    run_time = response.json()["last_run_initialisation_time"]
    return pd.Timestamp(run_time, unit="s").strftime("%Y-%m-%d")


def get_forecast(stations):
    """Return the hourly NO2 forecast (today and the next 3 days) for every station."""
    params = {
        "latitude": ",".join(str(lat) for lat in stations["latitude"]),
        "longitude": ",".join(str(lon) for lon in stations["longitude"]),
        "hourly": "nitrogen_dioxide",
        "domains": "cams_europe",
        "timezone": "Europe/Madrid",
        "forecast_days": 4,
    }
    response = requests.get(API_URL, params=params, timeout=60)
    response.raise_for_status()
    locations = response.json()

    tables = []
    for station_id, location in zip(stations["station_id"], locations):
        time = pd.to_datetime(location["hourly"]["time"])
        tables.append(
            pd.DataFrame(
                {
                    "station_id": station_id,
                    "target_date": time.strftime("%Y-%m-%d"),
                    "hour": time.hour + 1,
                    "no2": location["hourly"]["nitrogen_dioxide"],
                }
            )
        )
    return pd.concat(tables, ignore_index=True)


def main():
    CAMS_DIR.mkdir(exist_ok=True)

    issued_date = get_run_date()
    csv_path = CAMS_DIR / f"cams_{issued_date}.csv"

    # The first save of a run has all its days. A later save of the same run,
    # after midnight, would start at the new date and lose the first day.
    if csv_path.exists():
        print(f"{csv_path.name} already exists, waiting for the next CAMS run")
        return

    stations = pd.read_csv(STATIONS_PATH)
    forecast = get_forecast(stations)
    forecast.insert(1, "issued_date", issued_date)

    forecast.to_csv(csv_path, index=False)
    print(f"Saved {len(forecast)} rows to {csv_path.name}")


if __name__ == "__main__":
    main()
