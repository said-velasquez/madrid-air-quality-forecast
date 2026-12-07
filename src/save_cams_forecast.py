"""Save today's CAMS NO2 forecast for every station, as a CSV file in cams_forecasts/.

The forecast comes from the Open-Meteo Air Quality API (cams_europe domain).
Open-Meteo only keeps the latest forecast for past days, so this script has to
run every day to keep the forecast that was issued one day ahead.
"""

import pandas as pd
import requests

from download_data import PROJECT_ROOT, RAW_DIR, download_stations
from process_data import read_stations

API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
CAMS_DIR = PROJECT_ROOT / "cams_forecasts"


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
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CAMS_DIR.mkdir(exist_ok=True)

    stations = read_stations(download_stations())
    forecast = get_forecast(stations)

    issued_date = pd.Timestamp.now(tz="Europe/Madrid").strftime("%Y-%m-%d")
    forecast.insert(1, "issued_date", issued_date)

    csv_path = CAMS_DIR / f"cams_{issued_date}.csv"
    forecast.to_csv(csv_path, index=False)
    print(f"Saved {len(forecast)} rows to {csv_path.name}")


if __name__ == "__main__":
    main()
