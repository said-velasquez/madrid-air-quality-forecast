"""Build the SQLite database: download the raw files, clean them and load them."""

import sqlite3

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
from process_data import read_recent, read_stations, read_year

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

    n_stations = conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0]
    n_rows = conn.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
    print(f"Database ready: {n_stations} stations, {n_rows} hourly rows")
    conn.close()


if __name__ == "__main__":
    main()
