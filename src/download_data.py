"""Download hourly air quality files from the Madrid open data portal."""

from pathlib import Path

import requests

DATASET_ID = "201200-0-calidad-aire-horario"
API_URL = "https://datos.madrid.es/api/3/action/package_show"

STATIONS_URL = "https://datos.madrid.es/dataset/212629-0-estaciones-control-aire/resource/212629-0-estaciones-control-aire-csv/download/212629-0-estaciones-control-aire-csv.csv"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
FIRST_YEAR = 2010


def get_resources():
    """Ask the portal API for the list of files in the hourly air quality dataset."""
    response = requests.get(API_URL, params={"id": DATASET_ID})
    response.raise_for_status()
    return response.json()["result"]["resources"]


def get_file_urls():
    """Return a dict mapping each year (int) to the download URL of its ZIP file."""
    file_urls = {}
    for resource in get_resources():
        description = resource["description"]
        year_text = description.split(". ")[-1]
        if year_text.isdigit():
            file_urls[int(year_text)] = resource["url"]

    return file_urls


def download_year(year, url):
    """Download the ZIP file for one year into data/raw, unless it is already there."""
    zip_path = RAW_DIR / f"air_quality_{year}.zip"
    if zip_path.exists():
        print(f"{year}: already downloaded")
        return zip_path

    response = requests.get(url, timeout=60)
    response.raise_for_status()
    zip_path.write_bytes(response.content)
    print(f"{year}: downloaded")
    return zip_path


def get_recent_url():
    """Return the URL of the CSV with the current years ("Desde 2025"), updated monthly."""
    for resource in get_resources():
        if "Desde" in resource["description"] and resource["format"] == "CSV":
            return resource["url"]
    raise ValueError("Recent CSV file not found in the portal")


def download_recent(url):
    """Download the recent CSV into data/raw. Always downloads, since it changes every month."""
    csv_path = RAW_DIR / "air_quality_recent.csv"
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    csv_path.write_bytes(response.content)
    print("recent file: downloaded")
    return csv_path


def download_stations():
    """Download the list of monitoring stations into data/raw."""
    csv_path = RAW_DIR / "stations.csv"
    response = requests.get(STATIONS_URL, timeout=60)
    response.raise_for_status()
    csv_path.write_bytes(response.content)
    print("stations file: downloaded")
    return csv_path


if __name__ == "__main__":
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    urls = get_file_urls()
    for year in sorted(urls):
        if year >= FIRST_YEAR:
            download_year(year, urls[year])
    download_recent(get_recent_url())
