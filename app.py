from datetime import date, timedelta
import folium, numpy as np, pandas as pd, plotly.express as px
import streamlit as st, streamlit.components.v1 as components
import sim
from scene import scene

st.set_page_config(page_title="Village solar simulator", page_icon="☀️", layout="wide")
st.title("☀️ Village solar simulator")

with st.sidebar:
    st.header("Panel location")
    name = st.text_input("Name", sim.SITE["name"])
    lat = st.number_input("Latitude", -90.0, 90.0, sim.SITE["lat"], format="%.5f")
    lon = st.number_input("Longitude", -180.0, 180.0, sim.SITE["lon"], format="%.5f")
    site = dict(lat=lat, lon=lon,
                tilt=st.slider("Tilt (°)", 0, 60, sim.SITE["tilt"]),
                azimuth=st.slider("Facing (°, 180 = south)", 0, 359, sim.SITE["azimuth"]))
    m = folium.Map([lat, lon], zoom_start=11)
    folium.Marker([lat, lon], tooltip=folium.Tooltip(f"{name}: 10 V panel", permanent=True)).add_to(m)
    components.html(m.get_root().render(), height=260)
    st.header("Panel datasheet")
    panel = dict(sim.PANEL)
    for k, label in [("voc", "Voc (V)"), ("isc", "Isc (A)"), ("vmp", "Vmp (V)"), ("imp", "Imp (A)")]:
        panel[k] = st.number_input(label, value=panel[k])
    panel["cells"] = st.number_input("Cells in series", value=panel["cells"])

@st.cache_data(ttl=3600)
def get(*a, **k):
    return sim.fetch(*a, **k)

def csv(df, index=True):
    return df.round(4).to_csv(index=index).encode()

live, log, future, compare = st.tabs(["Live simulation", "Data logger", "Future weather", "Compare"])

with live:
    day = st.date_input("Day", date.today() - timedelta(7), max_value=date.today() - timedelta(6))
    try:
        hourly = get(lat, lon, day, day)
        df, iv = sim.simulate(sim.add_clouds(sim.to_minutes(hourly), day.toordinal()),
                              site, panel, curves=True)
        play = st.toggle("Play the day")
        st.session_state.setdefault("minute", 720)

        @st.fragment(run_every=0.7 if play else None)
        def show():
            if play:
                st.session_state.minute = (st.session_state.minute + 10) % len(df)
            n = st.slider("Minute of day", 0, len(df) - 1, key="minute")
            t, r = df.index[n], df.iloc[n]
            st.image(scene(r, t, site), width=800)
            c = st.columns(5)
            for col, (lab, val) in zip(c, [("Light on panel", f"{r.poa:.0f} W/m²"),
                    ("Cell temp", f"{r.cell_temp:.1f} °C"), ("Wind", f"{r.wind:.1f} m/s"),
                    ("Vmp", f"{r.vmp:.2f} V"), ("Pmp", f"{r.pmp:.2f} W")]):
                col.metric(lab, val)
            one = iv[iv.timestamp == t]
            if len(one):
                a, b = st.columns(2)
                a.plotly_chart(px.line(one, x="voltage", y="current", title="I-V sweep"), key="iv")
                fig = px.line(one, x="voltage", y="power", title="P-V sweep")
                fig.add_scatter(x=[r.vmp], y=[r.pmp], name="MPP", marker_size=12)
                b.plotly_chart(fig, key="pv")
            else:
                st.info("No sunlight at this time. Move the slider to daytime.")
        show()
        st.download_button("Download this day's sweeps", csv(iv, False), f"iv_{day}.csv")
    except Exception as e:
        st.error(f"Could not simulate. Check your internet and settings. Details: {e}")

with log:
    st.write("Make a minute-by-minute training log from past weather.")
    a, b = st.columns(2)
    start = a.date_input("From", date.today() - timedelta(372))
    end = b.date_input("To", date.today() - timedelta(7))
    st.markdown("**Do not log these hours**")
    skip_hours = st.toggle("Skip these hours (night)", value=True)
    c, e = st.columns(2)
    hours = list(range(24))
    skip_from = c.selectbox("From hour", hours, index=18, format_func=lambda h: f"{h:02d}:00",
                            disabled=not skip_hours)
    skip_to = e.selectbox("To hour", hours, index=6, format_func=lambda h: f"{h:02d}:00",
                          disabled=not skip_hours)
    st.caption("Start is inclusive, end is exclusive. Times wrap past midnight; equal hours skip nothing.")
    if st.button("Create datalog"):
        with st.spinner("Simulating..."):
            w = sim.add_clouds(sim.to_minutes(get(lat, lon, start, end)))
            removed = 0
            if skip_hours and skip_from != skip_to:
                h = w.index.hour
                mask = ((h >= skip_from) | (h < skip_to)) if skip_from > skip_to else ((h >= skip_from) & (h < skip_to))
                removed = int(mask.sum())
                w = w[~mask]
            if w.empty:
                st.session_state.pop("log", None)
                st.warning("No rows left after skipping those hours. Adjust the dates or hour range.")
            else:
                d = sim.simulate(w, site, panel)
                st.session_state.log = csv(d)
                msg = f"{len(d):,} rows ready"
                if removed:
                    msg += f" (skipped {removed:,} rows from {skip_from:02d}:00 to {skip_to:02d}:00)"
                st.success(msg)
    if "log" in st.session_state:
        st.download_button("Download datalog.csv", st.session_state.log, "datalog.csv")

with future:
    days = st.slider("Days ahead", 1, 7, 3)
    if st.button("Create forecast files"):
        h = get(lat, lon, days=days)
        forecast = sim.to_minutes(h)
        truth = sim.simulate(sim.make_actual(h), site, panel)
        st.session_state.fc = (csv(forecast), csv(truth))
    if "fc" in st.session_state:
        st.download_button("Download forecast_weather.csv (model input)", st.session_state.fc[0], "forecast_weather.csv")
        st.download_button("Download forecast_truth.csv (answers)", st.session_state.fc[1], "forecast_truth.csv")

with compare:
    fp = st.file_uploader("predictions.csv", type="csv")
    ft = st.file_uploader("forecast_truth.csv", type="csv")
    if fp and ft:
        j = pd.read_csv(ft).merge(pd.read_csv(fp), on="timestamp")
        j = j[j.poa > 1]
        if j.empty:
            st.warning("No matching daytime rows. Use files from the same forecast.")
        else:
            for c, unit in [("pmp", "W"), ("vmp", "V")]:
                err = j["pred_" + c] - j[c]
                a, b = st.columns(2)
                a.metric(f"{c.upper()} mean absolute error", f"{err.abs().mean():.3f} {unit}")
                b.metric(f"{c.upper()} RMSE", f"{np.sqrt((err**2).mean()):.3f} {unit}")
                st.plotly_chart(px.line(j, x="timestamp", y=[c, "pred_" + c], title=f"{c.upper()}: simulated and predicted"))
