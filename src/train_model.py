"""Train the LightGBM model with every day of observed data and save it to a file.

The daily forecast loads this file, so it does not need the database.
It reads data/features_observed.csv, which notebooks/04_features.ipynb creates.
"""

import pandas as pd
from lightgbm import LGBMRegressor

from download_data import PROJECT_ROOT

FEATURES_PATH = PROJECT_ROOT / "data" / "features_observed.csv"
MODEL_PATH = PROJECT_ROOT / "models" / "lightgbm_no2.txt"

# The same features, in the same order, as in notebooks/05_models.ipynb.
FEATURES = [
    "station_id",
    "weekday",
    "month",
    "no2_yesterday",
    "no2_week_ago",
    "no2_mean_7d",
    "holiday",
    "temperature",
    "precipitation",
    "wind_speed",
    "pressure",
    "humidity",
]


def train_model(features):
    """Train LightGBM with the default settings, as in the backtest."""
    model = LGBMRegressor(random_state=0, verbose=-1)
    model.fit(features[FEATURES], features["no2"])
    return model


def main():
    features = pd.read_csv(FEATURES_PATH, parse_dates=["date"])
    model = train_model(features)

    MODEL_PATH.parent.mkdir(exist_ok=True)
    model.booster_.save_model(MODEL_PATH)

    first_day = features["date"].min().date()
    last_day = features["date"].max().date()
    print(f"Trained with {len(features)} rows, from {first_day} to {last_day}")
    print(f"Saved the model to {MODEL_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
