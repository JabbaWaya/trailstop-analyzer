"""Gemeinsame Streamlit-Helfer für Einzelanalyse und Übersicht."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import streamlit as st

from trailstop import analytic as an
from trailstop.data import load_csv, load_yahoo, resolve_identifier
from trailstop.engine import evaluate
from trailstop.models import (
    fit_markov,
    simulate_bootstrap,
    simulate_gbm,
    simulate_markov,
)
from trailstop.report import (
    ALL_MODELS,
    DEFAULT_LEAD_MODEL,
    MODEL_BOOT,
    MODEL_GBM,
    MODEL_LEVY,
    MODEL_MARKOV,
    SIM_MODELS,
    ModelView,
)
from trailstop.stats import BaseStats, compute_base_stats, day_tuples

MIN_DAYS = 120


@dataclass(frozen=True)
class Settings:
    """Alle Analyse-Einstellungen, die beide Seiten gemeinsam nutzen."""

    confidence: float
    horizon: int
    model_years: int
    lead: str
    zero_drift: bool
    vol_basis: str
    n_paths: int
    sim_days: int
    n_states: int
    block: float
    seed: int


@dataclass(frozen=True)
class Paper:
    """Aufbereitete Kursdaten und Kennzahlen eines Wertpapiers."""

    identifier: str
    symbol: str
    name: str
    currency: str
    source: str
    df_full: pd.DataFrame
    stats: BaseStats
    df_model: pd.DataFrame
    hist: np.ndarray
    sig_day: float


@dataclass(frozen=True)
class Analysis:
    """Modellergebnisse und Leitmodell-Empfehlung für ein Wertpapier."""

    paper: Paper
    models: dict[str, ModelView]
    markov_model: object | None
    sims: dict[str, object]
    log_distance: float
    distance: float
    stop_price: float


@st.cache_data(ttl=6 * 3600, show_spinner="Wertpapier wird aufgelöst …")
def cached_resolve(identifier: str) -> list[tuple[str, str]]:
    """Liefert die gecachten Yahoo-Ticker und Namen zu einer Kennung."""
    return [(candidate.symbol, candidate.label) for candidate in resolve_identifier(identifier)]


@st.cache_data(ttl=3600, show_spinner="Kursdaten werden geladen …")
def cached_yahoo(symbol: str, years: int) -> tuple[pd.DataFrame, str, str]:
    """Liefert gecachte OHLC-Daten, Währung und Namen für ein Yahoo-Symbol."""
    return load_yahoo(symbol, years)


@st.cache_data(show_spinner=False)
def cached_csv(content: bytes) -> pd.DataFrame:
    """Liefert die gecachte, bereinigte CSV-Kursreihe."""
    return load_csv(content)


def render_settings() -> Settings:
    """Zeigt die gemeinsamen Analyse-Einstellungen in der Sidebar an."""
    with st.sidebar:
        st.header("Analyse-Einstellungen")
        confidence = st.slider(
            "Sicherheitsniveau (keine Auslösung)", 0.80, 0.995, 0.95, 0.005,
            format="%.3f", key="confidence",
        )
        horizon = st.number_input("Überwachungszeitraum (Börsentage)", 1, 60, 10, key="horizon")
        model_years = st.slider("Historie für Modelle (Jahre)", 1, 10, 3, key="model_years")
        vol_basis = st.radio(
            "Vola-Basis für Formeln und GBM", ["1 Jahr", "Modellhistorie"],
            horizontal=True, key="vol_basis",
        )
        lead = st.selectbox(
            "Leitmodell (bestimmt den empfohlenen Abstand)", ALL_MODELS,
            index=ALL_MODELS.index(DEFAULT_LEAD_MODEL), key="lead",
        )
        drift_mode = st.radio(
            "Markttrend", ["Ohne Trend (reiner Zufallspfad)", "Historischer Trend"],
            key="drift_mode",
        )
        with st.expander("Simulationseinstellungen"):
            n_paths = st.select_slider(
                "Anzahl Pfade", [2000, 5000, 10000, 20000, 40000], value=10000, key="n_paths",
            )
            sim_days = st.select_slider(
                "Simulationslänge (Börsentage)", [252, 378, 504, 756], value=504, key="sim_days",
            )
            n_states = st.slider("Markov-Zustände", 3, 9, 5, key="n_states")
            block = st.slider("Mittlere Blocklänge Bootstrap (Tage)", 1, 20, 5, key="block")
            seed = st.number_input("Zufalls-Seed", 0, 10_000, 42, key="seed")

    return Settings(
        confidence=confidence,
        horizon=int(horizon),
        model_years=model_years,
        lead=lead,
        zero_drift=drift_mode.startswith("Ohne"),
        vol_basis=vol_basis,
        n_paths=int(n_paths),
        sim_days=int(sim_days),
        n_states=int(n_states),
        block=float(block),
        seed=int(seed),
    )


def symbols_for_identifier(identifier: str) -> list[str]:
    """Gibt die Yahoo-Ticker einer Kennung in Börsenpräferenz-Reihenfolge zurück."""
    return [symbol for symbol, _ in cached_resolve(identifier)]


def load_paper(
    identifier: str,
    settings: Settings,
    *,
    symbols: list[str] | None = None,
    extra_years: int = 0,
    csv_content: bytes | None = None,
    csv_name: str = "CSV",
    csv_currency: str = "EUR",
) -> Paper:
    """Lädt Kursdaten, wählt das erste brauchbare Listing und berechnet Basis-Kennzahlen."""
    if csv_content is not None:
        df_full = cached_csv(csv_content)
        symbol, name, currency, source = "CSV", csv_name, csv_currency.upper(), "CSV"
    else:
        if not symbols:
            raise ValueError("Kein Ticker zu dieser Kennung gefunden.")
        errors: list[str] = []
        for symbol in symbols:
            try:
                df_full, currency, name = cached_yahoo(symbol, max(settings.model_years, extra_years))
                if len(df_full) >= MIN_DAYS:
                    break
                errors.append(f"{symbol}: nur {len(df_full)} Tage")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{symbol}: {exc}")
        else:
            raise ValueError("Kursdaten konnten nicht geladen werden: " + "; ".join(errors))
        source = f"Yahoo Finance ({symbol})"

    if len(df_full) < MIN_DAYS:
        raise ValueError(f"Zu wenige Kursdaten (< {MIN_DAYS} Handelstage).")

    stats, df_model = compute_base_stats(df_full, settings.model_years)
    vol = stats.vol_annual_1y if settings.vol_basis == "1 Jahr" else stats.vol_annual
    return Paper(
        identifier=identifier,
        symbol=symbol,
        name=name,
        currency=currency,
        source=source,
        df_full=df_full,
        stats=stats,
        df_model=df_model,
        hist=day_tuples(df_model),
        sig_day=an.sigma_day(vol),
    )


@st.cache_resource(max_entries=25, show_spinner="Pfade werden simuliert …")
def run_simulations(
    hist: np.ndarray,
    sig_day: float,
    mu_day: float,
    zero_drift: bool,
    n_paths: int,
    sim_days: int,
    n_states: int,
    block: float,
    seed: int,
    models: tuple[str, ...],
) -> tuple[dict[str, object], object | None]:
    """Simuliert die angeforderten Modelle mit gemeinsamen, reproduzierbaren Zufallszahlen."""
    spawned = np.random.SeedSequence(seed).spawn(len(models))
    rngs = {name: np.random.default_rng(value) for name, value in zip(models, spawned)}
    results: dict[str, object] = {}
    markov_model = None

    if MODEL_MARKOV in models:
        markov_model = fit_markov(hist, n_states)
        results[MODEL_MARKOV] = evaluate(
            MODEL_MARKOV,
            simulate_markov(hist, markov_model, n_paths, sim_days, rngs[MODEL_MARKOV], zero_drift),
            rngs[MODEL_MARKOV],
        )
    if MODEL_BOOT in models:
        results[MODEL_BOOT] = evaluate(
            MODEL_BOOT,
            simulate_bootstrap(hist, block, n_paths, sim_days, rngs[MODEL_BOOT], zero_drift),
            rngs[MODEL_BOOT],
        )
    if MODEL_GBM in models:
        results[MODEL_GBM] = evaluate(
            MODEL_GBM,
            simulate_gbm(sig_day, 0.0 if zero_drift else mu_day, n_paths, sim_days, rngs[MODEL_GBM]),
            rngs[MODEL_GBM],
        )
    return results, markov_model


def analyze_paper(paper: Paper, settings: Settings, *, models: tuple[str, ...] = ALL_MODELS) -> Analysis:
    """Baut die gewünschten Modelle und die Empfehlung des Leitmodells."""
    requested = tuple(name for name in models if name in SIM_MODELS)
    sims, markov_model = run_simulations(
        paper.hist,
        paper.sig_day,
        paper.stats.mean_log_return,
        settings.zero_drift,
        settings.n_paths,
        settings.sim_days,
        settings.n_states,
        settings.block,
        settings.seed,
        requested,
    )
    views = {name: ModelView(name, sim=sim) for name, sim in sims.items()}
    if MODEL_LEVY in models:
        views[MODEL_LEVY] = ModelView(MODEL_LEVY, sig_day=paper.sig_day)

    lead_model = views[settings.lead]
    log_distance = lead_model.stop(settings.confidence, settings.horizon)
    distance = an.log_to_pct(log_distance)
    return Analysis(
        paper=paper,
        models=views,
        markov_model=markov_model,
        sims=sims,
        log_distance=log_distance,
        distance=distance,
        stop_price=paper.stats.price * (1 - distance),
    )
