"""Usage: python predict.py forecast_weather.csv"""
import sys, joblib, pandas as pd
from train_model import features

df = pd.read_csv(sys.argv[1])
pred = joblib.load("mpp_model.joblib").predict(features(df))
out = pd.DataFrame({"timestamp": df.timestamp, "pred_vmp": pred[:, 0], "pred_pmp": pred[:, 1]})
out.loc[(df.ghi <= 1).to_numpy(), ["pred_vmp", "pred_pmp"]] = 0
out.to_csv("predictions.csv", index=False)
print("Saved predictions.csv")
