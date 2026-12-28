# Madrid air quality forecast

> **Work in progress.** The data pipeline, the database, the baselines and a first backtest of the models (5 stations) are done. The daily forecast pipeline, the comparison with CAMS and the dashboard are next.

## The question

Can tomorrow's daily mean NO2 at each Madrid monitoring station be predicted better than:

1. **persistence** ("tomorrow will be the same as today"), and
2. the official **CAMS** forecast (Copernicus Atmosphere Monitoring Service)?

NO2 in Madrid comes mostly from traffic, and it depends a lot on the weather. On calm days it stays in the city, and on windy days it gets carried away. The idea is to see whether a model using weather and calendar features can beat these two references.

## Data

| Source | What | Period |
|---|---|---|
| [Madrid City Council open data](https://datos.madrid.es) | Hourly NO2 at the 24 air quality stations, plus the station list | 2010 to today (updated monthly) |
| [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5) | Hourly observed temperature, precipitation, wind speed and direction, pressure and humidity (central Madrid) | 2010 to about 5 days ago |
| [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api) | The same weather variables as forecast the day before | 20 Jan 2024 to yesterday |
| [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CAMS Europe) | Hourly NO2 forecast for each station | saved every day since 6 Dec 2026 |

Everything is loaded into a SQLite database with five tables: `stations`, `measurements` (about 3.5 million hourly rows), `weather`, `weather_forecast` and `cams_forecasts`. There is also a view, `daily_no2`, with the daily mean per station. A day only counts if at least 18 of its 24 hours are valid.

Open-Meteo only keeps the latest CAMS forecast for past days, not the one issued the day before. To compare fairly, a GitHub Actions workflow saves the CAMS forecast every day into `cams_forecasts/`.

## Method

1. **Data and database:** download, clean and load everything into SQLite. *(done)*
2. **Exploration in SQL:** daily means, joins with the weather, window functions, weekdays vs weekends. *(done)*
3. **Baselines:** persistence and same day last week. *(done)*
4. **Models:** linear regression and LightGBM, one model for all stations, with recent NO2, calendar and weather features. *(done for 5 stations)*
5. **Backtesting:** rolling origin over 2025, retraining every month, with the weather forecast issued the day before. MAE, RMSE and % improvement over persistence, per station. *(done for 5 stations)*
6. **Daily pipeline** with GitHub Actions: download, predict and save. *(CAMS part running)*
7. **Dashboard** in Streamlit with tomorrow's forecast for each station. *(planned)*

Development uses 5 stations of different types: Escuelas Aguirre and Plaza Elíptica (traffic), Plaza del Carmen and Vallecas (urban background), and Casa de Campo (suburban). The final backtest will use all of them.

## Results so far

### What the exploration showed (2025)

- **Stations:** Plaza Elíptica (traffic) has the highest mean NO2, 31.7 µg/m³. El Pardo (suburban) has the lowest, 9.4. Station type does not explain everything: the 2nd and 3rd highest are background stations.
- **Weekends:** Sunday has about 32% less NO2 than Wednesday (16.9 vs 25.0 µg/m³).
- **Wind:** days with a mean wind under 5 km/h average 35.8 µg/m³, against 16.2 on days with 10-15 km/h.

### Baselines (2025)

Error in µg/m³. Both baselines are scored on the same days.

| Station | Type | Days | Persistence MAE | Persistence RMSE | Last week MAE | Last week RMSE |
|---|---|---|---|---|---|---|
| Escuelas Aguirre | traffic | 353 | 7.0 | 9.4 | 10.1 | 13.3 |
| Plaza Elíptica | traffic | 343 | 8.0 | 10.2 | 13.3 | 17.2 |
| Plaza del Carmen | background | 356 | 6.9 | 9.2 | 10.4 | 13.8 |
| Vallecas | background | 350 | 7.9 | 10.6 | 11.3 | 15.0 |
| Casa de Campo | suburban | 348 | 6.0 | 8.2 | 9.0 | 12.8 |

Persistence beats the weekly baseline at all 5 stations, so it is the one the models have to beat. Most of its biggest misses happen when the wind changes from one day to the next. For example, at Vallecas on 27 October 2025 the NO2 went from 9.2 to 42.3 when the wind dropped from 8.4 to 4.3 km/h.

### Backtest of the models (2025)

Each model predicts tomorrow's daily mean NO2 from:

- the NO2 of today, of one week ago, and the mean of the last 7 days,
- the day of the week, the month and whether it is a public holiday,
- tomorrow's weather (temperature, precipitation, wind speed, pressure, humidity).

At the start of each month of 2025, a new model is trained with every day from 2015 until the day before, using the observed weather. Then it predicts that month using the weather forecast issued the day before, which is what would be available in real use.

MAE in µg/m³, on the same days for the three methods:

| Station | Days | Persistence | Linear regression | LightGBM | LightGBM vs persistence |
|---|---|---|---|---|---|
| Escuelas Aguirre | 353 | 7.02 | 6.25 | 5.10 | -27% |
| Plaza Elíptica | 337 | 8.00 | 6.45 | 5.99 | -25% |
| Plaza del Carmen | 356 | 6.94 | 5.64 | 5.09 | -27% |
| Vallecas | 350 | 7.94 | 5.90 | 5.50 | -31% |
| Casa de Campo | 346 | 5.97 | 4.84 | 4.13 | -31% |
| **All stations** | **1,742** | **7.17** | **5.81** | **5.16** | **-28%** |

Both models beat persistence at every station, and LightGBM is the best at every station. The RMSE goes down too: for example from 10.64 to 7.01 at Vallecas, so the model avoids many of the big misses. LightGBM uses its default settings; nothing was tuned by looking at 2025.

The NO2 of the day before is by far the most useful feature for LightGBM (72% of the gain), followed by the wind (9%), the mean of the last 7 days (6%) and the day of the week (3%). The model mostly starts from the last measured value (today's NO2) and corrects it with the weather and the calendar.

Plaza Elíptica and Casa de Campo have a few fewer days than in the baselines, because the 7-day mean needs at least 5 of the previous 7 days measured, and some days come right after a gap in the data.

## Known limitations

- The models are trained with observed weather (ERA5) but tested with the weather forecast, as in real use. The forecast wind is on average about 1.4 km/h lower than ERA5, so it has to be corrected.
- The weather comes from a single point in central Madrid, used for every station.
- CAMS has a resolution of about 11 km, so nearby stations get the same forecast.
- The city council updates the historical file once a month, so recent days are only available with a delay.
- Open-Meteo's default historical weather mixes several sources over the years (the mean wind jumps in 2017), so only ERA5 is used.
- The backtest so far covers 5 stations and one year (2025). The models are not yet compared with CAMS, because the city council publishes December's measurements in January.

## Repository structure

```
src/                 download, cleaning and database scripts
notebooks/           03_sql_eda: SQL analysis and baselines
                     04_features: the model features
                     05_models: models and backtest
cams_forecasts/      daily CAMS forecasts saved by the workflow
.github/workflows/   daily workflow that saves the CAMS forecast
```

## How to run it

Made with Python 3.13.

```bash
python -m venv .venv
.venv\Scripts\activate          # on Linux or macOS: source .venv/bin/activate
pip install -r requirements.txt
python src/build_database.py
```

This downloads the raw files into `data/` and builds `data/madrid_air.db`. It can be run again to update the data without creating duplicates.

## Data credits

Air quality data from the Madrid City Council open data portal. Weather and CAMS data from [Open-Meteo](https://open-meteo.com) (CC BY 4.0), which uses ERA5 and Copernicus Atmosphere Monitoring Service information.
