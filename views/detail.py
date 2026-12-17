"""Seite: vollständige Analyse eines einzelnen Wertpapiers."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from trailstop import analytic as an
from trailstop.data import is_valid_isin, is_valid_wkn
from trailstop.report import (
    ALL_MODELS,
    MODEL_BOOT,
    MODEL_COLORS,
    MODEL_GBM,
    MODEL_LEVY,
    MODEL_MARKOV,
    drawdown_table,
    fmt_days,
    fmt_num,
    fmt_pct,
    model_recommendations,
    tldr_distance_table,
)
from trailstop.stats import top_drawdowns
from views.common import analyze_paper, cached_resolve, load_paper, render_settings


def plot(fig: go.Figure, height: int = 380) -> None:
    """Zeigt eine Plotly-Figur in der üblichen Breite und mit einheitlichem Layout."""
    fig.update_layout(height=height, margin={"l": 10, "r": 10, "t": 50, "b": 10},
                      legend={"orientation": "h", "yanchor": "top", "y": -0.18, "x": 0})
    st.plotly_chart(fig, width="stretch")


def render_detail() -> None:
    """Zeigt die vier Berichtsabschnitte für die gewählte Kennung oder CSV-Datei."""
    query_id = st.query_params.get("id")
    if query_id:
        st.session_state["identifier"] = str(query_id)
        st.query_params.pop("id", None)

    with st.sidebar:
        st.header("Wertpapier")
        identifier = st.text_input(
            "ISIN oder WKN", value="IE00B4L5YC18", key="identifier",
        ).strip().upper()
        upload = st.file_uploader(
            "…oder Kurs-CSV hochladen (Datum, Open, High, Low, Close)",
            type=["csv", "txt"], key="csv_upload",
        )
        csv_currency = "EUR"
        symbols: list[str] = []
        if upload is None:
            if not (is_valid_isin(identifier) or is_valid_wkn(identifier)):
                st.error("Ungültige ISIN (Format/Prüfziffer) oder WKN (6 alphanumerische Zeichen).")
                st.stop()
            candidates = cached_resolve(identifier)
            manual = st.text_input(
                "Ticker manuell (optional, Yahoo-Format, z. B. EUNM.DE)", value="", key="manual_ticker",
            ).strip()
            if manual:
                symbols = [manual]
            elif candidates:
                labels = [label for _, label in candidates]
                choice = st.selectbox("Börsenplatz / Ticker", labels, key="venue")
                index = labels.index(choice)
                symbols = [symbol for symbol, _ in candidates[index:]] + [
                    symbol for symbol, _ in candidates[:index]
                ]
            else:
                st.error("Kein Ticker zu dieser Kennung gefunden – bitte Ticker manuell eingeben oder CSV hochladen.")
                st.stop()
        else:
            csv_currency = st.text_input("Währung der CSV", "EUR", key="csv_currency").upper()

    settings = render_settings()
    chart_years = st.sidebar.select_slider(
        "Kursdiagramm (Jahre)", options=[1, 2, 3], value=1, key="chart_years",
    )

    try:
        paper = load_paper(
            identifier,
            settings,
            symbols=symbols,
            extra_years=chart_years,
            csv_content=upload.getvalue() if upload is not None else None,
            csv_name=upload.name if upload is not None else "CSV",
            csv_currency=csv_currency,
        )
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    analysis = analyze_paper(paper, settings)
    if symbols and paper.symbol != symbols[0]:
        st.warning(f"{symbols[0]} lieferte keine verwertbaren Daten – verwende {paper.symbol}.")

    stats = paper.stats
    df_full = paper.df_full
    sims = analysis.sims
    models = analysis.models
    markov_model = analysis.markov_model
    lead = settings.lead
    confidence = settings.confidence
    horizon = settings.horizon
    sim_days = settings.sim_days
    n_states = settings.n_states
    P0 = stats.price
    b_opt = analysis.log_distance
    d_opt = analysis.distance
    stop_price = analysis.stop_price
    alpha = 1 - confidence
    cur = "€" if paper.currency in ("EUR", "") else paper.currency

    # ------------------------------------------------------------------ Kopf
    st.title("Trailing-Stop-Risikoanalyse")
    identifier_label = (
        f"{'ISIN' if is_valid_isin(identifier) else 'WKN'} {identifier}"
        if upload is None else "ISIN –"
    )
    st.caption(
        f"{paper.name} · {identifier_label} · Quelle: {paper.source} · "
        f"Stand {stats.date:%d.%m.%Y} · Modellhistorie ab {stats.history_start:%d.%m.%Y} ({stats.n_days} Tage)"
    )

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
    m[2].metric(f"Jahres-Vola ({settings.model_years} J.)", fmt_pct(stats.vol_annual))
    m[3].metric("52-Wochen-Hoch", f"{fmt_num(stats.high_52w)} {cur}",
                help=f"Tageshoch am {stats.high_52w_date:%d.%m.%Y}")
    m[4].metric("52-Wochen-Tief", f"{fmt_num(stats.low_52w)} {cur}",
                help=f"Tagestief am {stats.low_52w_date:%d.%m.%Y}")
    m[5].metric("Max. Drawdown 1 J.", fmt_pct(-stats.mdd_close.depth),
                help=f"Schlusskurse: Peak {stats.mdd_close.peak_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.peak_price)}) "
                     f"→ Tief {stats.mdd_close.trough_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.trough_price)})")

    st.markdown(
        f"- **Max. Drawdown (Schlusskurse):** {fmt_pct(stats.mdd_close.depth)} — Peak "
        f"{stats.mdd_close.peak_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.peak_price)} {cur}) → Tief "
        f"{stats.mdd_close.trough_date:%d.%m.%Y} ({fmt_num(stats.mdd_close.trough_price)} {cur})\n"
        f"- **Max. Drawdown (Tageshoch → Tagestief, maßgeblich für Stops):** {fmt_pct(stats.mdd_intraday.depth)} — "
        f"{stats.mdd_intraday.peak_date:%d.%m.%Y} → {stats.mdd_intraday.trough_date:%d.%m.%Y}\n"
        f"- Abstand zum 52W-Hoch: {fmt_pct(P0 / stats.high_52w - 1)}, "
        f"zum 52W-Tief: {fmt_pct(P0 / stats.low_52w - 1)}"
    )

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["High"],
                             line={"width": 0}, showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["Low"], fill="tonexty",
                             line={"width": 0}, fillcolor="rgba(42,111,219,0.18)", name="Tagesspanne"))
    fig.add_trace(go.Scatter(x=chart_history.index, y=chart_history["Close"], name="Schlusskurs",
                             line={"color": "#2a6fdb", "width": 2}))
    drawdown_colors = ["#c0392b", "#e07a1f", "#2e9e6a", "#8a5cc2", "#2a6fdb"]
    for rank, drawdown in enumerate(drawdowns):
        episode = chart_history.loc[drawdown.peak_date:drawdown.trough_date, "Close"]
        fig.add_trace(go.Scatter(
            x=episode.index, y=episode, mode="lines+markers",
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
    fig.update_layout(xaxis_title="Trailing-Abstand (%)", yaxis_title="P(Auslösung) %", yaxis_range=[0, 100])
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
                f"P(Auslösung ≤ {horizon} T)", fmt_pct(model.p(model_log_distance, horizon), 1),
            )
            model_columns[2].metric(
                "Halbwertszeit", f"{fmt_days(model.halflife(model_log_distance), sim_days)} Handelstage",
            )
            st.markdown(descriptions[model_name])

            if model.is_sim:
                drawdown_distribution = (1 - np.exp(-sims[model_name].maxdd[:, 251].astype(float))) * 100
                fig = go.Figure(go.Histogram(
                    x=drawdown_distribution, nbinsx=80, histnorm="percent",
                    marker_color=MODEL_COLORS[model_name],
                ))
                fig.update_layout(
                    title="Verteilung des maximalen Drawdowns in einem Jahr",
                    xaxis_title="Maximaler Drawdown (%)", yaxis_title="% der Pfade",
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
                    z=markov_model.transition, x=markov_model.labels, y=markov_model.labels,
                    colorscale="Blues", text=np.round(markov_model.transition, 2),
                    texttemplate="%{text}", colorbar={"title": "P"},
                ))
                fig.update_layout(
                    title="Übergangsmatrix (Zeile = heute, Spalte = nächster Handelstag)",
                    yaxis_autorange="reversed",
                )
                plot(fig, 420)

            if model_name == MODEL_LEVY:
                days_axis = np.arange(1, sim_days + 1)
                fig = go.Figure(go.Scatter(
                    x=days_axis, y=model.curve(model_log_distance, sim_days) * 100,
                    name=MODEL_LEVY, line={"color": MODEL_COLORS[MODEL_LEVY], "width": 2},
                ))
                fig.add_hline(y=50, line_dash="dash", annotation_text="50 %")
                fig.update_layout(
                    title=f"Auslösewahrscheinlichkeit über die Zeit bei {fmt_pct(model_distance)} Abstand",
                    xaxis_title="Börsentage", yaxis_title="Auslösewahrscheinlichkeit (%)",
                )
                plot(fig)

    # ================================================================== IV
    st.header("IV. Gegenrechnungen & Realitätschecks")
    st.subheader("Halbwertszeit")
    hl_rows = [{"Modell": name_, "Halbwertszeit (Börsentage)": fmt_days(mv.halflife(b_opt), sim_days)}
               for name_, mv in models.items()]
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
        f"(sofern er am Peak {stats.mdd_intraday.peak_date:%d.%m.%Y} aktiv gewesen wäre)."
    )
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
