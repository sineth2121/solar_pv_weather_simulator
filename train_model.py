"""Usage: python train_model.py datalog.csv"""
import sys, joblib, numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sim import WEATHER

def features(df):
    t = pd.to_datetime(df.timestamp)
    x = df[WEATHER].copy()
    for name, val, per in (("hour", t.dt.hour + t.dt.minute / 60, 24), ("doy", t.dt.dayofyear, 365)):
        x[name + "_sin"] = np.sin(2 * np.pi * val / per)
        x[name + "_cos"] = np.cos(2 * np.pi * val / per)
    return x

if __name__ == "__main__":
    df = pd.read_csv(sys.argv[1])
    df = df[df.poa > 1].reset_index(drop=True)
    cut = int(len(df) * 0.8)          # train on earlier dates, test on later
    X, y = features(df), df[["vmp", "pmp"]]
    model = RandomForestRegressor(n_estimators=60, min_samples_leaf=5, n_jobs=-1, random_state=1)
    model.fit(X[:cut], y[:cut])
    pred = model.predict(X[cut:])
    for k, c in enumerate(y):
        print(c, "MAE", round(mean_absolute_error(y[c][cut:], pred[:, k]), 4),
              "R2", round(r2_score(y[c][cut:], pred[:, k]), 4))
    joblib.dump(model, "mpp_model.joblib")
    print("Saved mpp_model.joblib")
