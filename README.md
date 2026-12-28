# Solar PV IV Simulator from Simulated Weather Variation

A Streamlit app and Python pipeline that simulates a small solar PV panel's
minute-by-minute output from historical or forecast weather. It produces I-V and
P-V curves, creates a training dataset, trains a machine-learning model to
predict MPP voltage and power, and compares predictions with synthetic truth.

## Requirements

- Python 3.10+
- Internet connection (Open-Meteo weather API and Folium map tiles)

## Setup and run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Optional virtual environment on Windows:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## App features

### Sidebar settings

- **Panel location**: site name, latitude, longitude, tilt (0-60 degrees), and
  facing/azimuth (0-359 degrees, where 180 = south). A Folium map marker shows
  the selected location.
- **Panel datasheet**: editable `Voc`, `Isc`, `Vmp`, `Imp`, and number of cells
  in series. Defaults are a placeholder 12 V panel (about 5.5 W).

### Live simulation tab

- Pick a past day (up to 6 days ago).
- Fetches hourly weather and converts it to minute-level weather with stochastic
  passing-cloud variation.
- Animated SVG scene shows:
  - Time of day, date, and output power.
  - Sun arc, day/night sky, stars, clouds, and rain.
  - Panel drawn in 3D so **tilt and facing** visibly change its orientation.
  - Compass with a **North marker** and an arrow showing the panel facing.
- Minute-of-day slider and **Play the day** animation.
- Metrics for plane-of-array irradiance, cell temperature, wind, `Vmp`, and
  `Pmp`.
- Interactive Plotly **I-V sweep** and **P-V sweep** with the maximum power
  point marked.
- Download the day's sweep data as `iv_<date>.csv`.

### Data logger tab

- Choose a **From** and **To** date range.
- Optional **Do not log these hours** filter to skip night-time rows. Defaults
  to 18:00-06:00, supports ranges that wrap past midnight, and can be disabled.
- Generates a minute-by-minute training log containing weather, plane-of-array
  irradiance, cell temperature, `voc`, `isc`, `vmp`, `imp`, and `pmp`.
- Download as `datalog.csv`.

### Future weather tab

- Choose 1-7 days ahead.
- Generates:
  - `forecast_weather.csv`: minute-level forecast weather, used as model input.
  - `forecast_truth.csv`: synthetic "actual" weather (forecast plus random error
    and passing clouds), simulated into the same PV output columns, used as
    answers for evaluation.
- Download both files.

### Compare tab

- Upload `predictions.csv` and `forecast_truth.csv`.
- Shows `Pmp` and `Vmp` **mean absolute error** and **RMSE** over daylight rows.
- Plots simulated versus predicted values over time.

## Command-line workflow

1. Configure location, tilt, facing, and panel datasheet in the sidebar.
2. Open **Data logger**, choose dates (and optionally skip night hours), create
   and download `datalog.csv`.
3. Train the model:
   ```bash
   python train_model.py datalog.csv
   ```
   This fits a `RandomForestRegressor` to predict `Vmp` and `Pmp` from weather
   features plus time-of-day and day-of-year sin/cos features. It prints
   test-set MAE and R2 for `vmp` and `pmp` and saves `mpp_model.joblib`.
4. Open **Future weather**, choose days ahead, generate and download
   `forecast_weather.csv` and `forecast_truth.csv`.
5. Predict:
   ```bash
   python predict.py forecast_weather.csv
   ```
   This writes `predictions.csv` with `pred_vmp` and `pred_pmp`, setting night
   rows (`ghi <= 1`) to zero.
6. Open **Compare** and upload `predictions.csv` and `forecast_truth.csv`.

## Simulated data accuracy

- **No real-world accuracy claim:** this simulator has not been validated
  against a physical solar panel or a calibrated weather station. Treat all
  outputs as physically plausible synthetic estimates, not measurements.
- **PV model:** uses standard `pvlib` models (solar position, plane-of-array
  irradiance, incidence-angle reflection, Faiman cell temperature, and the
  De Soto single-diode model). Single-diode parameters are fitted with
  `scipy.optimize.least_squares` to the panel datasheet points at reference
  conditions. Accuracy depends strongly on correct datasheet values, location,
  tilt, and azimuth.
- **Weather model:** hourly Open-Meteo historical/forecast data is real weather
  data, but minute-level variation is synthetic. Clouds, rain, temperature
  jitter, and wind variation are generated stochastically.
- **Synthetic truth:** `forecast_truth.csv` is not measured truth. It adds
  seeded random forecast error and passing clouds to the forecast, so the
  Compare tab measures how well the ML model learns the simulation rather than
  real forecast accuracy.
- **Idealizations:** the panel is always clean and unshaded, with no ageing,
  mismatch, wiring, inverter, or battery losses. The default panel is a
  placeholder.
- **Model metrics:** the test-set MAE and R2 printed by `train_model.py`, and
  the MAE/RMSE shown in the Compare tab, apply only to that dataset and
  configuration. Re-run them for your own location, dates, and panel.

## Tools and libraries used

- **Streamlit** - interactive web app, tabs, sidebar, downloads, and fragments
- **pvlib** - solar position, POA irradiance, AOI losses, cell temperature, and
  single-diode PV modeling
- **NumPy / pandas** - numerical processing and minute-level time-series data
- **SciPy** - least-squares diode parameter fitting and signal filtering for
  cloud/weather noise
- **scikit-learn** - RandomForest regression, MAE/R2 metrics, and model
  persistence via joblib
- **Plotly** - interactive I-V, P-V, and prediction comparison charts
- **Folium** - interactive location map
- **requests** - Open-Meteo historical archive and forecast APIs
- **Custom SVG** - cartoon scene, 3D-projected panel, and compass

## Assumptions and limits

- Default panel is a placeholder (12 V `Voc`, 10 V `Vmp`, about 5.5 W).
- The panel is always clean. No shading or ageing.
- Minute-level clouds and forecast "truth" are synthetic, not measurements.
- Results have not been validated against a real panel. State this in your
  report.
- `train_model.py` filters rows to `poa > 1`; night rows in the data log are
  intentionally zero.
