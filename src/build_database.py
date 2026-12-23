"""Build the SQLite database: download the raw files, clean them and load them."""

import sqlite3

import pandas as pd

from download_data import (
    FIRST_YEAR,
    PROJECT_ROOT,
    RAW_DIR,
    download_recent,
    download_stations,
    download_year,
    get_file_urls,
    get_recent_url,
)
from download_weather import FIRST_FORECAST_DATE, get_weather, get_weather_forecast
from process_data import read_recent, read_stations, read_year
from save_cams_forecast import CAMS_DIR

DB_PATH = PROJECT_ROOT / "data" / "madrid_air.db"

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS stations (
    station_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    type       TEXT NOT NULL,
    latitude   REAL NOT NULL,
    longitude  REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS measurements (
    station_id INTEGER NOT NULL REFERENCES stations (station_id),
    date       TEXT    NOT NULL,
    hour       INTEGER NOT NULL,
    no2        REAL,
    PRIMARY KEY (station_id, date, hour)
);

CREATE TABLE IF NOT EXISTS cams_forecasts (
    station_id  INTEGER NOT NULL REFERENCES stations (station_id),
    issued_date TEXT    NOT NULL,
    target_date TEXT    NOT NULL,
    hour        INTEGER NOT NULL,
    no2         REAL,
    PRIMARY KEY (station_id, issued_date, target_date, hour)
);

CREATE TABLE IF NOT EXISTS weather (
    date                  TEXT    NOT NULL,
    hour                  INTEGER NOT NULL,
    temperature_2m        REAL,
    precipitation         REAL,
    wind_speed_10m        REAL,
    wind_direction_10m    REAL,
    surface_pressure      REAL,
    relative_humidity_2m  REAL,
    boundary_layer_height REAL,
    PRIMARY KEY (date, hour)
);

CREATE TABLE IF NOT EXISTS weather_forecast (
    date                  TEXT    NOT NULL,
    hour                  INTEGER NOT NULL,
    temperature_2m        REAL,
    precipitation         REAL,
    wind_speed_10m        REAL,
    wind_direction_10m    REAL,
    surface_pressure      REAL,
    relative_humidity_2m  REAL,
    PRIMARY KEY (date, hour)
);

DROP VIEW IF EXISTS daily_no2;
CREATE VIEW daily_no2 AS
SELECT
    station_id,
    date,
    AVG(no2)   AS mean_no2,
    COUNT(no2) AS valid_hours
FROM measurements
GROUP BY station_id, date
HAVING COUNT(no2) >= 18;
"""


def save_stations(conn, stations):
    """Insert the stations, replacing any station that is already in the table."""
    rows = stations.itertuples(index=False, name=None)
    conn.executemany("INSERT OR REPLACE INTO stations VALUES (?, ?, ?, ?, ?)", rows)


def save_measurements(conn, measurements):
    """Insert hourly rows, replacing any row with the same station, date and hour."""
    measurements = measurements.assign(date=measurements["date"].dt.strftime("%Y-%m-%d"))
    rows = measurements.itertuples(index=False, name=None)
    conn.executemany("INSERT OR REPLACE INTO measurements VALUES (?, ?, ?, ?)", rows)


def read_cams_forecasts():
    """Read every daily CAMS file in cams_forecasts/ into one table."""
    tables = []
    for path in sorted(CAMS_DIR.glob("cams_*.csv")):
        tables.append(pd.read_csv(path))
    return pd.concat(tables, ignore_index=True)


def save_cams_forecasts(conn, forecasts):
    """Insert CAMS rows, replacing any row with the same station, issue date, target date and hour."""
    rows = forecasts.itertuples(index=False, name=None)
    conn.executemany("INSERT OR REPLACE INTO cams_forecasts VALUES (?, ?, ?, ?, ?)", rows)


def save_weather(conn, weather):
    """Insert hourly weather, replacing any row with the same date and hour."""
    rows = weather.itertuples(index=False, name=None)
    conn.executemany("INSERT OR REPLACE INTO weather VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def save_weather_forecast(conn, forecast):
    """Insert the day-ahead weather forecast, replacing any row with the same date and hour."""
    rows = forecast.itertuples(index=False, name=None)
    conn.executemany("INSERT OR REPLACE INTO weather_forecast VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(CREATE_TABLES)

    stations = read_stations(download_stations())
    save_stations(conn, stations)
    conn.commit()

    urls = get_file_urls()
    for year in sorted(urls):
        if year >= FIRST_YEAR:
            zip_path = download_year(year, urls[year])
            save_measurements(conn, read_year(zip_path))
            conn.commit()

    recent_path = download_recent(get_recent_url())
    save_measurements(conn, read_recent(recent_path))
    conn.commit()

    save_cams_forecasts(conn, read_cams_forecasts())
    conn.commit()

    yesterday = pd.Timestamp.now(tz="Europe/Madrid") - pd.Timedelta(days=1)
    save_weather(conn, get_weather(f"{FIRST_YEAR}-01-01", yesterday.strftime("%Y-%m-%d")))
    conn.commit()

    forecast = get_weather_forecast(FIRST_FORECAST_DATE, yesterday.strftime("%Y-%m-%d"))
    save_weather_forecast(conn, forecast)
    conn.commit()

    n_stations = conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
    n_rows = conn.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
    n_cams = conn.execute("SELECT COUNT(*) FROM cams_forecasts").fetchone()[0]
    n_weather = conn.execute("SELECT COUNT(*) FROM weather").fetchone()[0]
    n_forecast = conn.execute("SELECT COUNT(*) FROM weather_forecast").fetchone()[0]
    print(
        f"Database ready: {n_stations} stations, {n_rows} hourly rows, "
        f"{n_cams} CAMS rows, {n_weather} weather rows, {n_forecast} forecast rows"
    )
    conn.close()


if __name__ == "__main__":
    main()
