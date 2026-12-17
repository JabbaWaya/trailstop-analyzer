"""Streamlit-App: Trailing-Stop-Risikoanalyse per ISIN oder WKN.

Start:  uv run --locked streamlit run app.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from trailstop import analytic as an
from trailstop.data import (
    is_valid_isin,
    is_valid_wkn,
    load_csv,
    load_yahoo,
    resolve_identifier,
)
from trailstop.engine import evaluate
from trailstop.models import (
    fit_markov,
    simulate_bootstrap,
    simulate_gbm,
    simulate_markov,
)
from trailstop.report import (
    ALL_MODELS,
    MODEL_BOOT,
    MODEL_COLORS,
    MODEL_GBM,
    MODEL_LEVY,
    MODEL_MARKOV,
    ModelView,
    drawdown_table,
    fmt_days,
    fmt_num,
    fmt_pct,
    model_recommendations,
    tldr_distance_table,
)
from trailstop.stats import compute_base_stats, day_tuples, top_drawdowns

st.set_page_config(page_title="Trailing-Stop-Analyse", page_icon="📉", layout="wide")


# ------------------------------------------------------------------ Caching
@st.cache_data(ttl=6 * 3600, show_spinner="Wertpapier wird aufgelöst …")
def cached_resolve(identifier: str) -> list[tuple[str, str]]:
    return [(c.symbol, c.label) for c in resolve_identifier(identifier)]


@st.cache_data(ttl=3600, show_spinner="Kursdaten werden geladen …")
def cached_yahoo(symbol: str, years: int):
    return load_yahoo(symbol, years)


@st.cache_data(show_spinner=False)
def cached_csv(content: bytes) -> pd.DataFrame:
    return load_csv(content)


@st.cache_resource(max_entries=3, show_spinner="Pfade werden simuliert …")
def run_simulations(hist: np.ndarray, sig_day: float, mu_day: float, zero_drift: bool,
                    n_paths: int, sim_days: int, n_states: int, block: float, seed: int):
    ss = np.random.SeedSequence(seed)
    r_markov, r_boot, r_gbm = (np.random.default_rng(s) for s in ss.spawn(3))
    mm = fit_markov(hist, n_states)
    res = {
        MODEL_MARKOV: evaluate(MODEL_MARKOV, simulate_markov(hist, mm, n_paths, sim_days, r_markov, zero_drift), r_markov),
        MODEL_BOOT: evaluate(MODEL_BOOT, simulate_bootstrap(hist, block, n_paths, sim_days, r_boot, zero_drift), r_boot),
        MODEL_GBM: evaluate(MODEL_GBM, simulate_gbm(sig_day, 0.0 if zero_drift else mu_day, n_paths, sim_days, r_gbm), r_gbm),
    }
    return res, mm


def plot(fig: go.Figure, height: int = 380):
    fig.update_layout(height=height, margin={"l": 10, "r": 10, "t": 50, "b": 10},
                      legend={"orientation": "h", "yanchor": "top", "y": -0.18, "x": 0})
    st.plotly_chart(fig, width="stretch")


# ------------------------------------------------------------------ Sidebar
with st.sidebar:
    st.header("Eingaben")
    identifier = st.text_input("ISIN oder WKN", value="IE00B4L5YC18").strip().upper()
    upload = st.file_uploader("…oder Kurs-CSV hochladen (Datum, Open, High, Low, Close)", type=["csv", "txt"])

    symbols: list[str] = []  # gewählter Ticker zuerst, danach Ausweich-Ticker
    if upload is None:
        if not (is_valid_isin(identifier) or is_valid_wkn(identifier)):
            st.error("Ungültige ISIN (Format/Prüfziffer) oder WKN (6 alphanumerische Zeichen).")
            st.stop()
        candidates = cached_resolve(identifier)
        manual = st.text_input("Ticker manuell (optional, Yahoo-Format, z. B. EUNM.DE)", value="").strip()
        if manual:
            symbols = [manual]
        elif candidates:
            labels = [lbl for _, lbl in candidates]
            choice = st.selectbox("Börsenplatz / Ticker", labels, index=0)
            i = labels.index(choice)
            symbols = [s for s, _ in candidates[i:]] + [s for s, _ in candidates[:i]]
        else:
            st.error("Kein Ticker zu dieser Kennung gefunden – bitte Ticker manuell eingeben oder CSV hochladen.")
            st.stop()

    st.divider()
    confidence = st.slider("Sicherheitsniveau (keine Auslösung)", 0.80, 0.995, 0.95, 0.005, format="%.3f")
    horizon = st.number_input("Überwachungszeitraum (Börsentage)", 1, 60, 10)
    model_years = st.slider("Historie für Modelle (Jahre)", 1, 10, 3)
    chart_years = st.select_slider("Kursdiagramm (Jahre)", options=[1, 2, 3], value=1)
    vol_basis = st.radio("Vola-Basis für Formeln und GBM", ["1 Jahr", "Modellhistorie"], horizontal=True)
    lead = st.selectbox("Leitmodell (bestimmt den empfohlenen Abstand)", ALL_MODELS, index=0)
    drift_mode = st.radio("Markttrend", ["Ohne Trend (reiner Zufallspfad)", "Historischer Trend"])
    zero_drift = drift_mode.startswith("Ohne")

    with st.expander("Simulationseinstellungen"):
        n_paths = st.select_slider("Anzahl Pfade", [2000, 5000, 10000, 20000, 40000], value=10000)
        sim_days = st.select_slider("Simulationslänge (Börsentage)", [252, 378, 504, 756], value=504)
        n_states = st.slider("Markov-Zustände", 3, 9, 5)
        block = st.slider("Mittlere Blocklänge Bootstrap (Tage)", 1, 20, 5)
        seed = st.number_input("Zufalls-Seed", 0, 10_000, 42)

# ------------------------------------------------------------------ Daten
if upload is not None:
    try:
        df_full = cached_csv(upload.getvalue())
    except Exception as exc:  # noqa: BLE001
        st.error(f"CSV konnte nicht gelesen werden: {exc}")
        st.stop()
    name, source = upload.name, "CSV"
    currency = st.sidebar.text_input("Währung der CSV", "EUR").upper()
else:
    errors = []
    for symbol in symbols:
        try:
            df_full, currency, name = cached_yahoo(symbol, max(model_years, chart_years))
            if len(df_full) >= 120:
                break
            errors.append(f"{symbol}: nur {len(df_full)} Tage")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{symbol}: {exc}")
    else:
        st.error("Kursdaten konnten nicht geladen werden:\n\n" + "\n\n".join(errors))
        st.stop()
    if symbol != symbols[0]:
        st.warning(f"{symbols[0]} lieferte keine verwertbaren Daten – verwende {symbol}.")
    source = f"Yahoo Finance ({symbol})"

if len(df_full) < 120:
    st.error("Zu wenige Kursdaten (< 120 Handelstage).")
    st.stop()

cur = "€" if currency in ("EUR", "") else currency
stats, df_model = compute_base_stats(df_full, model_years)
hist = day_tuples(df_model)
vol = stats.vol_annual_1y if vol_basis == "1 Jahr" else stats.vol_annual
sig_d = an.sigma_day(vol)
P0 = stats.price

sim_days = max(sim_days, 252)
sims, markov_model = run_simulations(hist, sig_d, stats.mean_log_return, zero_drift,
                                     int(n_paths), int(sim_days), int(n_states), float(block), int(seed))
models = {name_: ModelView(name_, sim=sims[name_]) for name_ in sims}
models[MODEL_LEVY] = ModelView(MODEL_LEVY, sig_day=sig_d)

b_opt = models[lead].stop(confidence, horizon)
d_opt = an.log_to_pct(b_opt)
stop_price = P0 * (1 - d_opt)
alpha = 1 - confidence

# ------------------------------------------------------------------ Kopf
st.title("Trailing-Stop-Risikoanalyse")
identifier_label = (
    f"{'ISIN' if is_valid_isin(identifier) else 'WKN'} {identifier}"
    if upload is None
    else "ISIN –"
)
st.caption(f"{name} · {identifier_label} · Quelle: {source} · "
           f"Stand {stats.date:%d.%m.%Y} · Modellhistorie ab {stats.history_start:%d.%m.%Y} ({stats.n_days} Tage)")

if not stats.has_intraday:
    st.warning("Die Daten enthalten kaum Tageshoch/-tief-Spannen. Simulierte Auslösungen beruhen dann "
               "faktisch nur auf Schlusskursen und unterschätzen das Risiko.")

# ================================================================== I
st.header("I. Marktdaten und Drawdowns")
chart_start = df_full.index[-1] - pd.DateOffset(years=chart_years)
chart_history = df_full[df_full.index > chart_start]
drawdowns = top_drawdowns(chart_history["Close"])
m = st.columns(6)
m[0].metric("Aktueller Kurs", f"{fmt_num(P0)} {cur}", help=f"Schlusskurs {stats.date:%d.%m.%Y}")
m[1].metric("Jahres-Vola (1 J.)", fmt_pct(stats.vol_annual_1y), help="σ der täglichen Log-Renditen · √252")
m[2].metric(f"Jahres-Vola ({model_years} J.)", fmt_pct(stats.vol_annual))
m[3].metric("52-Wochen-Hoch", f"{fmt_num(stats.high_52w)} {cur}", help=f"Tageshoch am {stats.high_52w_date:%d.%m.%Y}")
m[4].metric("52-Wochen-Tief", f"{fmt_num(stats.low_52w)} {cur}", help=f"Tagestief am {stats.low_52w_date:%d.%m.%Y}")
m[5].metric("Max. Drawdown 1 J.", fmt_pct(-stats.mdd_close.depth),
            help=f"Schlusskurse: Peak {stats.mdd_close.peak_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.peak_price)}) "
                 f"→ Tief {stats.mdd_close.trough_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.trough_price)})")

st.markdown(
    f"- **Max. Drawdown (Schlusskurse):** {fmt_pct(stats.mdd_close.depth)} — Peak "
    f"{stats.mdd_close.peak_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.peak_price)} {cur}) → Tief "
    f"{stats.mdd_close.trough_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.trough_price)} {cur})\n"
    f"- **Max. Drawdown (Tageshoch → Tagestief, maßgeblich für Stops):** {fmt_pct(stats.mdd_intraday.depth)} — "
    f"{stats.mdd_intraday.peak_date:%d.%m.%Y} → {stats.mdd_intraday.trough_date:%d.%m.%Y}\n"
    f"- Abstand zum 52W-Hoch: {fmt_pct(P0 / stats.high_52w - 1)}, zum 52W-Tief: {fmt_pct(P0 / stats.low_52w - 1)}"
)

fig = go.Figure()
fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["High"], line={"width": 0}, showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["Low"], fill="tonexty", line={"width": 0},
                         fillcolor="rgba(42,111,219,0.18)", name="Tagesspanne"))
fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["Close"], name="Schlusskurs",
                         line={"color": "#2a6fdb", "width": 2}))
drawdown_colors = ["#c0392b", "#e07a1f", "#2e9e6a", "#8a5cc2", "#2a6fdb"]
for rank, drawdown in enumerate(drawdowns):
    episode = chart_history.loc[drawdown.peak_date:drawdown.trough_date, "Close"]
    fig.add_trace(go.Scatter(
        x=episode.index,
        y=episode,
        mode="lines+markers",
        name=f"Drawdown {rank + 1}: {fmt_pct(drawdown.depth, 1)}",
        line={"color": drawdown_colors[rank], "width": 4 if rank == 0 else 2},
        marker={"size": 5},
    ))
fig.add_hline(y=stats.high_52w, line_dash="dot", line_color="#2e9e6a", annotation_text="52W-Hoch")
fig.add_hline(y=stats.low_52w, line_dash="dot", line_color="#c0392b", annotation_text="52W-Tief")
fig.add_hline(y=stop_price, line_dash="dash", line_color="#e07a1f", annotation_text="Erster Stop")
fig.update_layout(title=f"Kursverlauf und größte Drawdowns ({chart_years} J.)", yaxis_title=cur)
plot(fig, 420)
drawdown_display = drawdown_table(drawdowns)
drawdown_display["Hochdatum"] = drawdown_display["Hochdatum"].map(lambda date: date.strftime("%d.%m.%Y"))
drawdown_display["Tiefdatum"] = drawdown_display["Tiefdatum"].map(lambda date: date.strftime("%d.%m.%Y"))
drawdown_display["Rückgang"] = drawdown_display["Rückgang"].map(lambda depth: fmt_pct(depth, 1))
st.dataframe(drawdown_display, hide_index=True, width="stretch")
st.caption("Drawdowns sind Schlusskurs-basiert; die Dauer zählt Handelstage vom Hoch bis zum Tief.")

# ================================================================== II
st.header("II. TLDR")
st.markdown(
    f"**Leitmodell:** {lead} · **Empfehlung:** {fmt_pct(d_opt)} Abstand "
    f"(erster Stop-Kurs **{fmt_num(stop_price)} {cur}**) · "
    f"**Halbwertszeit (Zeit bis 50 % Auslösewahrscheinlichkeit):** "
    f"{fmt_days(models[lead].halflife(b_opt), sim_days)} Handelstage."
)
st.caption(
    f"Modellvergleich bei {fmt_pct(confidence, 1)} Sicherheitsniveau und {horizon} Handelstagen. "
    "Die Wahrscheinlichkeiten der Abstandsübersicht beziehen sich auf das Leitmodell."
)

recommendations = model_recommendations(models, confidence, horizon, P0)
recommendation_display = recommendations.copy()
recommendation_display["Trailing-Abstand"] = recommendation_display["Trailing-Abstand"].map(fmt_pct)
recommendation_display["Stop-Kurs"] = recommendation_display["Stop-Kurs"].map(
    lambda price: f"{fmt_num(price)} {cur}"
)
p_horizon = f"P(Auslösung ≤ {horizon} T)"
recommendation_display[p_horizon] = recommendation_display[p_horizon].map(lambda p: fmt_pct(p, 1))
recommendation_display["Halbwertszeit (Börsentage)"] = recommendation_display[
    "Halbwertszeit (Börsentage)"
].map(lambda days: fmt_days(days, sim_days))
st.dataframe(recommendation_display, hide_index=True, width="stretch")

distance_results = tldr_distance_table(models, lead, confidence, horizon, P0)
distance_display = distance_results.copy()
distance_display["Trailing-Abstand"] = distance_display["Trailing-Abstand"].map(
    lambda distance: fmt_pct(distance, 0)
)
distance_display["Stop-Kurs"] = distance_display["Stop-Kurs"].map(
    lambda price: f"{fmt_num(price)} {cur}"
)
for column in distance_display.columns:
    if column.startswith("P(Auslösung"):
        distance_display[column] = distance_display[column].map(lambda p: fmt_pct(p, 1))
distance_display["Halbwertszeit (Börsentage)"] = distance_display[
    "Halbwertszeit (Börsentage)"
].map(lambda days: fmt_days(days, sim_days))
st.dataframe(distance_display, hide_index=True, width="stretch")
st.download_button(
    "TLDR-Tabelle als CSV herunterladen",
    distance_results.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
    file_name=f"trailing_stop_{identifier}.csv",
    mime="text/csv",
)

# ================================================================== III
st.header("III. Modellergebnisse")
st.subheader(f"Wahrscheinlichkeit der Auslösung innerhalb {horizon} Tagen je Stop-Abstand")
grid = np.linspace(0.002, max(0.25, d_opt * 2.5), 160)
fig = go.Figure()
for name_, model in models.items():
    probabilities = [model.p(an.pct_to_log(distance), horizon) for distance in grid]
    fig.add_trace(go.Scatter(
        x=grid * 100,
        y=np.array(probabilities) * 100,
        name=name_,
        line={"color": MODEL_COLORS[name_], "width": 3 if name_ == lead else 1.6,
              "dash": "dot" if not model.is_sim else None},
    ))
fig.add_hline(y=alpha * 100, line_dash="dash", line_color="#c0392b",
              annotation_text=f"{alpha * 100:.1f} %")
fig.add_vline(x=d_opt * 100, line_dash="dash", line_color="#444")
fig.update_layout(
    xaxis_title="Trailing-Abstand (%)",
    yaxis_title="P(Auslösung) %",
    yaxis_range=[0, 100],
)
plot(fig)

descriptions = {
    MODEL_MARKOV: (
        "Tagesrenditen werden in Quantilzustände eingeteilt. Der nächste Zustand wird aus der "
        "historischen Übergangsmatrix gezogen; anschließend wird ein historisches Tages-Tupel "
        "mit Hoch und Tief aus diesem Zustand verwendet. So werden Abhängigkeiten zwischen "
        "aufeinanderfolgenden Renditezuständen abgebildet."
    ),
    MODEL_BOOT: (
        "Der stationäre Block-Bootstrap setzt Blöcke aufeinanderfolgender historischer "
        "Tages-Tupel neu zusammen. Dadurch bleiben die beobachtete Renditeverteilung und "
        "kurzfristige zeitliche Abhängigkeiten erhalten, ohne eine Verteilungsform vorzugeben."
    ),
    MODEL_GBM: (
        "Die GBM simuliert Log-Renditen mit konstanter Volatilität. Tageshoch und -tief werden "
        "aus den jeweiligen Brownschen-Brücken-Verteilungen bei festem Tagesendkurs gezogen. "
        "Die beiden Extrema werden separat gezogen; ihr gemeinsames Verhalten ist daher angenähert."
    ),
    MODEL_LEVY: (
        "Die Lévy-Formel ist eine analytische Referenz für einen nachlaufenden Stop unter "
        "kontinuierlicher, driftloser Brownscher Bewegung. Sie nutzt keine empirischen "
        "Renditeblöcke oder Tageshoch-/Tiefdaten."
    ),
}
model_tabs = st.tabs(ALL_MODELS)
for model_name, tab in zip(ALL_MODELS, model_tabs):
    with tab:
        model = models[model_name]
        model_log_distance = model.stop(confidence, horizon)
        model_distance = an.log_to_pct(model_log_distance)
        model_columns = st.columns(3)
        model_columns[0].metric("Empfohlener Abstand", fmt_pct(model_distance))
        model_columns[1].metric(
            f"P(Auslösung ≤ {horizon} T)",
            fmt_pct(model.p(model_log_distance, horizon), 1),
        )
        model_columns[2].metric(
            "Halbwertszeit",
            f"{fmt_days(model.halflife(model_log_distance), sim_days)} Handelstage",
        )
        st.markdown(descriptions[model_name])

        if model.is_sim:
            drawdown_distribution = (
                1 - np.exp(-sims[model_name].maxdd[:, 251].astype(float))
            ) * 100
            fig = go.Figure(go.Histogram(
                x=drawdown_distribution,
                nbinsx=80,
                histnorm="percent",
                marker_color=MODEL_COLORS[model_name],
            ))
            fig.update_layout(
                title="Verteilung des maximalen Drawdowns in einem Jahr",
                xaxis_title="Maximaler Drawdown (%)",
                yaxis_title="% der Pfade",
            )
            plot(fig)

        if model_name == MODEL_MARKOV:
            st.markdown(
                f"Die Simulation startet im heutigen Zustand "
                f"*{markov_model.labels[markov_model.start_state]}*. "
                f"Diagonale Werte über {1 / n_states:.2f} zeigen, wie häufig ein Zustand "
                "auf sich selbst folgt."
            )
            fig = go.Figure(go.Heatmap(
                z=markov_model.transition,
                x=markov_model.labels,
                y=markov_model.labels,
                colorscale="Blues",
                text=np.round(markov_model.transition, 2),
                texttemplate="%{text}",
                colorbar={"title": "P"},
            ))
            fig.update_layout(
                title="Übergangsmatrix (Zeile = heute, Spalte = nächster Handelstag)",
                yaxis_autorange="reversed",
            )
            plot(fig, 420)

        if model_name == MODEL_LEVY:
            days_axis = np.arange(1, sim_days + 1)
            fig = go.Figure(go.Scatter(
                x=days_axis,
                y=model.curve(model_log_distance, sim_days) * 100,
                name=MODEL_LEVY,
                line={"color": MODEL_COLORS[MODEL_LEVY], "width": 2},
            ))
            fig.add_hline(y=50, line_dash="dash", annotation_text="50 %")
            fig.update_layout(
                title=f"Auslösewahrscheinlichkeit über die Zeit bei {fmt_pct(model_distance)} Abstand",
                xaxis_title="Börsentage",
                yaxis_title="Auslösewahrscheinlichkeit (%)",
            )
            plot(fig)

# ================================================================== IV
st.header("IV. Gegenrechnungen & Realitätschecks")
st.subheader("Halbwertszeit")
hl_rows = [{"Modell": n_, "Halbwertszeit (Börsentage)": fmt_days(mv.halflife(b_opt), sim_days)} for n_, mv in models.items()]
cA, cB = st.columns([1, 2])
cA.dataframe(pd.DataFrame(hl_rows), hide_index=True, width="stretch")
cA.caption(f"Für den Abstand {fmt_pct(d_opt)}. Ohne Markttrend: 50 % aller Zufallspfade haben den Stop bis "
           f"dahin ausgelöst.")
with cB:
    days_axis = np.arange(1, sim_days + 1)
    fig = go.Figure()
    for name_, mv in models.items():
        fig.add_trace(go.Scatter(x=days_axis, y=mv.curve(b_opt, sim_days) * 100, name=name_,
                                 line={"color": MODEL_COLORS[name_], "width": 3 if name_ == lead else 1.6,
                                           "dash": "dot" if not mv.is_sim else None}))
    fig.add_hline(y=50, line_dash="dash", annotation_text="50 %")
    fig.add_vline(x=horizon, line_dash="dot", annotation_text=f"{horizon} T")
    fig.update_layout(title=f"P(Auslösung) über die Zeit bei {fmt_pct(d_opt)} Abstand",
                      xaxis_title="Börsentage", yaxis_title="%", xaxis_type="log")
    plot(fig)

st.subheader("Abgleich mit dem realen 1-Jahres-Max-Drawdown")
mdd = stats.mdd_intraday.depth
mdd_log = an.pct_to_log(mdd)
st.markdown(
    f"Realer 1J-Max-Drawdown (Hoch → Tief): **{fmt_pct(mdd)}**. Der Stop-Abstand {fmt_pct(d_opt)} entspricht "
    f"**{fmt_num(d_opt / mdd)} ×** dem MDD — der Stop hätte im letzten Jahr also "
    f"{'**ausgelöst**' if d_opt < mdd else '**nicht** ausgelöst'} "
    f"(sofern er am Peak {stats.mdd_intraday.peak_date:%d.%m.%Y} aktiv gewesen wäre).")
mdd_rows = []
for name_, mv in models.items():
    mdd_rows.append({"Modell": name_,
                     "P(1J-MDD ≥ realer MDD)": fmt_pct(mv.p_mdd(mdd_log, 252), 1),
                     "P(1J-MDD ≥ Stop-Abstand)": fmt_pct(mv.p_mdd(b_opt, 252), 1)})
cA, cB = st.columns([1, 2])
cA.dataframe(pd.DataFrame(mdd_rows), hide_index=True, width="stretch")
with cB:
    fig = go.Figure()
    for name_ in (MODEL_MARKOV, MODEL_BOOT, MODEL_GBM):
        dd1 = (1 - np.exp(-sims[name_].maxdd[:, 251].astype(float))) * 100
        fig.add_trace(go.Histogram(x=dd1, name=name_, opacity=0.55, nbinsx=80, histnorm="percent",
                                   marker_color=MODEL_COLORS[name_]))
    fig.add_vline(x=mdd * 100, line_color="#c0392b", line_dash="dash", annotation_text="realer MDD")
    fig.add_vline(x=d_opt * 100, line_color="#444", line_dash="dot", annotation_text="Stop")
    fig.update_layout(barmode="overlay", title="Verteilung des simulierten 1-Jahres-Max-Drawdowns",
                      xaxis_title="Max. Drawdown (%)", yaxis_title="% der Pfade")
    plot(fig)

st.caption("Statistische Modellrechnung auf Basis historischer Kurse, keine Anlageberatung. Kurslücken, "
           "Ausführungs-Slippage und Regimewechsel außerhalb der Historie sind nicht vollständig abgebildet.")
