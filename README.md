# Madrid air quality forecast

> **Work in progress.** The data pipeline, the database and the baselines are done. The forecasting models, the backtest and the dashboard are next.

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
4. **Models:** linear regression and LightGBM, with recent NO2, calendar and weather features. *(in progress)*
5. **Backtesting:** rolling origin over 2025, retraining every month, with the weather forecast issued the day before. MAE, RMSE and % improvement over persistence, per station. *(next)*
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

## Known limitations

- The models are trained with observed weather (ERA5) but tested with the weather forecast, as in real use. The forecast wind is on average about 1.4 km/h lower than ERA5, so it has to be corrected.
- The weather comes from a single point in central Madrid, used for every station.
- CAMS has a resolution of about 11 km, so nearby stations get the same forecast.
- The city council updates the historical file once a month, so recent days are only available with a delay.
- Open-Meteo's default historical weather mixes several sources over the years (the mean wind jumps in 2017), so only ERA5 is used.

## Repository structure

```
src/                 download, cleaning and database scripts
notebooks/           exploration (03_sql_eda.ipynb has the SQL analysis and baselines)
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
