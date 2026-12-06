"""Turn the raw files from the Madrid portal into a clean table of hourly NO2."""

import zipfile

import pandas as pd

NO2_CODE = 8
HOUR_COLUMNS = [f"H{h:02d}" for h in range(1, 25)]
STATION_TYPES = {"UT": "traffic", "UF": "background", "S": "suburban"}


def read_stations(csv_path):
    """Read the stations file and keep its id, name, type and coordinates."""
    raw = pd.read_csv(csv_path, sep=";", encoding="utf-8-sig")
    return pd.DataFrame(
        {
            "station_id": raw["CODIGO_CORTO"],
            "name": raw["ESTACION"],
            "type": raw["COD_TIPO"].map(STATION_TYPES),
            "latitude": raw["LATITUD"],
            "longitude": raw["LONGITUD"],
        }
    )


def clean_raw(raw):
    """Turn a raw table (one row per station and day) into one row per station and hour."""
    no2 = raw[raw["MAGNITUD"] == NO2_CODE]

    for h in range(1, 25):
        h_col = f"H{h:02d}"
        v_col = f"V{h:02d}"
        no2[h_col] = no2[h_col].where(no2[v_col] == "V")

    long = no2.melt(
        id_vars=["ESTACION", "ANO", "MES", "DIA"],
        value_vars=HOUR_COLUMNS,
        var_name="hour",
        value_name="no2",
    )

    long["hour"] = long["hour"].str[1:].astype(int)
    long["date"] = pd.to_datetime(
        {"year": long["ANO"], "month": long["MES"], "day": long["DIA"]}
    )
    long = long.rename(columns={"ESTACION": "station_id"})
    long = long[["station_id", "date", "hour", "no2"]]
    return long.sort_values(["station_id", "date", "hour"], ignore_index=True)


def read_year(zip_path):
    """Read every monthly CSV inside one yearly ZIP and return its hourly NO2 rows."""
    months = []
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if name.endswith(".csv"):
                with z.open(name) as f:
                    months.append(pd.read_csv(f, sep=";"))

    return clean_raw(pd.concat(months, ignore_index=True))


def read_recent(csv_path):
    """Read the recent CSV (all months since 2025 in one file) and return its hourly NO2 rows."""
    return clean_raw(pd.read_csv(csv_path, sep=";"))


if __name__ == "__main__":
    from download_data import RAW_DIR

    for df in [read_year(RAW_DIR / "air_quality_2024.zip"), read_recent(RAW_DIR / "air_quality_recent.csv")]:
        print(df.head(3))
        print(df.shape, "| stations:", df["station_id"].nunique(), "| missing hours:", df["no2"].isna().sum())
        print("from", df["date"].min().date(), "to", df["date"].max().date())
        print()
