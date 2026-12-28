# Village solar simulator

Needs Python 3.10+ and internet (weather and map).

    pip install -r requirements.txt
    streamlit run app.py

## Workflow
1. Enter your village latitude/longitude and panel datasheet in the sidebar.
2. Data logger tab: download datalog.csv.
3. `python train_model.py datalog.csv`
4. Future weather tab: download both forecast files.
5. `python predict.py forecast_weather.csv`
6. Compare tab: upload predictions.csv and forecast_truth.csv.

## Assumptions and limits
- The default panel is a placeholder (12 V Voc, 10 V Vmp, about 5.5 W).
- The panel is always clean. No shading or ageing.
- Minute-level clouds and forecast "truth" are synthetic, not measurements.
- Results have not been validated against a real panel. State this in your report.
