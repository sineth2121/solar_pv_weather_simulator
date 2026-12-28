"""Weather download, minute-level variation and PV simulation."""
from datetime import timedelta, timezone
import numpy as np, pandas as pd, pvlib, requests
from scipy.optimize import least_squares
from scipy.signal import lfilter

# Placeholder panel: replace with your datasheet values
PANEL = dict(voc=12.0, isc=0.60, vmp=10.0, imp=0.55, cells=20,
             alpha_sc=0.0003, beta_voc=-0.043)   # A/K (beta_voc is for reference only)
SITE = dict(name="My village", lat=7.0, lon=80.0, tilt=10, azimuth=180)

VARS = {"shortwave_radiation": "ghi", "direct_normal_irradiance": "dni",
        "diffuse_radiation": "dhi", "temperature_2m": "temp_air",
        "wind_speed_10m": "wind", "cloud_cover": "cloud",
        "relative_humidity_2m": "humidity", "rain": "rain"}
WEATHER = list(VARS.values())

def fetch(lat, lon, start=None, end=None, days=3):
    """Hourly history (start, end given) or forecast (next `days` days)."""
    p = dict(latitude=lat, longitude=lon, hourly=",".join(VARS),
             timezone="auto", wind_speed_unit="ms")
    if start:
        url = "https://archive-api.open-meteo.com/v1/archive"
        p.update(start_date=str(start), end_date=str(end))
    else:
        url = "https://api.open-meteo.com/v1/forecast"
        p.update(forecast_days=days + 1)
    r = requests.get(url, params=p, timeout=60)
    r.raise_for_status()
    j = r.json()
    tz = timezone(timedelta(seconds=j["utc_offset_seconds"]))
    df = pd.DataFrame(j["hourly"]).rename(columns=VARS)
    df.index = pd.to_datetime(df.pop("time")).dt.tz_localize(tz)
    df.index.name = "timestamp"
    df = df.dropna()
    if not start:   # keep future days only, starting tomorrow
        df = df[df.index.date > pd.Timestamp.now(tz).date()]
    return df

def to_minutes(h):
    idx = pd.date_range(h.index[0], h.index[-1], freq="1min", name="timestamp")
    out = {}
    for c in h.columns:
        s = h[c].astype(float)
        if c in ("ghi", "dni", "dhi"):   # hourly average, so centre it
            s = s.set_axis(s.index - pd.Timedelta("30min"))
        out[c] = np.interp(idx.asi8, s.index.asi8, s.values)
    return pd.DataFrame(out, index=idx)

def add_clouds(df, seed=1):
    """Passing clouds: strongest when the sky is partly cloudy."""
    rng = np.random.default_rng(seed)
    noise = lfilter([np.sqrt(1 - 0.92**2)], [1, -0.92], rng.standard_normal(len(df)))
    c = df.cloud.to_numpy() / 100
    m = np.clip(1 + 4 * c * (1 - c) * 0.35 * noise, 0.15, 1.15)
    d = df.copy()
    d["dni"] = df.dni * m
    d["ghi"] = df.dhi + np.maximum(df.ghi - df.dhi, 0) * m
    d["temp_air"] += lfilter([0.05], [1, -0.98], rng.standard_normal(len(df)))
    d["wind"] = np.maximum(df.wind * (1 + 0.2 * noise), 0)
    return d

def make_actual(forecast_hourly, seed=7):
    """The 'true' weather: the forecast plus forecast error plus passing clouds."""
    rng = np.random.default_rng(seed)
    n = len(forecast_hourly)
    e = lfilter([0.5], [1, -0.85], rng.standard_normal(n))
    h = forecast_hourly.copy()
    h["cloud"] = np.clip(h.cloud + 20 * e, 0, 100)
    k = np.clip(1 - 0.15 * e, 0.4, 1.2)
    for c in ("ghi", "dni", "dhi"):
        h[c] = h[c] * k
    h["temp_air"] += lfilter([0.4], [1, -0.85], rng.standard_normal(n))
    return add_clouds(to_minutes(h), seed)

def fit_panel(p):
    """Fit the single-diode parameters to the datasheet points."""
    a0 = p["cells"] * 1.3 * 0.02569
    def residual(x):
        il, lio, rs, rsh, a = x
        io = 10**lio
        cur = lambda v, i: il - io * np.expm1((v + i * rs) / a) - (v + i * rs) / rsh - i
        g = io / a * np.exp((p["vmp"] + p["imp"] * rs) / a) + 1 / rsh
        dp = p["imp"] - p["vmp"] * g / (1 + rs * g)
        return [cur(0, p["isc"]), cur(p["voc"], 0), cur(p["vmp"], p["imp"]), dp, 0.05 * (a - a0)]
    s = least_squares(residual, [p["isc"], -9, 0.5, 200, a0],
                      bounds=([0.9 * p["isc"], -15, 0, 20, 0.7 * a0],
                              [1.1 * p["isc"], -5, 5, 5000, 1.5 * a0]))
    il, lio, rs, rsh, a = s.x
    return dict(I_L_ref=il, I_o_ref=10**lio, R_s=rs, R_sh_ref=rsh, a_ref=a)

def simulate(w, site=SITE, panel=PANEL, curves=False, points=50):
    """Add plane-of-array light, cell temperature and MPP to minute weather."""
    loc = pvlib.location.Location(site["lat"], site["lon"])
    sun = loc.get_solarposition(w.index)
    poa = pvlib.irradiance.get_total_irradiance(
        site["tilt"], site["azimuth"], sun.apparent_zenith, sun.azimuth,
        w.dni, w.ghi, w.dhi)
    aoi = pvlib.irradiance.aoi(site["tilt"], site["azimuth"], sun.apparent_zenith, sun.azimuth)
    g = (poa.poa_direct * pvlib.iam.physical(aoi) + poa.poa_diffuse).fillna(0).clip(lower=0)
    out = w.copy()
    out["poa"] = g
    out["cell_temp"] = pvlib.temperature.faiman(g, w.temp_air, w.wind)
    day = (g > 1).to_numpy()
    for c in ["voc", "isc", "vmp", "imp", "pmp"]:
        out[c] = 0.0
    iv = pd.DataFrame(columns=["timestamp", "voltage", "current", "power"])
    if day.any():
        par = pvlib.pvsystem.calcparams_desoto(
            g.to_numpy()[day], out.cell_temp.to_numpy()[day],
            panel["alpha_sc"], **fit_panel(panel))
        il, io, rs, rsh, nns = (np.broadcast_to(np.asarray(x, float), day.sum()) for x in par)
        r = pvlib.pvsystem.singlediode(il, io, rs, rsh, nns)
        for col, key in zip(["voc", "isc", "vmp", "imp", "pmp"],
                            ["v_oc", "i_sc", "v_mp", "i_mp", "p_mp"]):
            out.loc[day, col] = np.asarray(r[key])
        if curves:
            v = np.asarray(r["v_oc"])[:, None] * np.linspace(0, 1, points)
            i = pvlib.pvsystem.i_from_v(v, il[:, None], io[:, None], rs[:, None],
                                        rsh[:, None], nns[:, None])
            iv = pd.DataFrame({"timestamp": np.repeat(out.index[day], points),
                               "voltage": v.ravel(), "current": i.ravel(),
                               "power": (v * i).ravel()})
    return (out, iv) if curves else out
