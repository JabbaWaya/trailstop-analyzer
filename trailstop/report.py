"""Einheitliche Modellschnittstelle und Tabellen für die Analyseausgabe."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import analytic as an
from .engine import StopResult
from .stats import Drawdown

MODEL_MARKOV = "Markov-Kette"
MODEL_BOOT = "Block-Bootstrap"
MODEL_GBM = "GBM-Monte-Carlo"
MODEL_LEVY = "Formel: nachlaufend (Lévy)"
SIM_MODELS = [MODEL_MARKOV, MODEL_BOOT, MODEL_GBM]
ALL_MODELS = SIM_MODELS + [MODEL_LEVY]
DEFAULT_LEAD_MODEL = MODEL_GBM

MODEL_COLORS = {
    MODEL_MARKOV: "#2a6fdb",
    MODEL_BOOT: "#e07a1f",
    MODEL_GBM: "#2e9e6a",
    MODEL_LEVY: "#8a5cc2",
}


class ModelView:
    """Gleiche Methoden für Simulation und Formel (Abstände immer als Log-Abstand b)."""

    def __init__(self, name: str, sim: StopResult | None = None, sig_day: float | None = None):
        """Erzeugt eine einheitliche Sicht auf Simulations- oder Formelmodell."""
        if sim is None and name != MODEL_LEVY:
            raise ValueError(f"Unsupported analytic trailing-stop model: {name}")
        if sim is None and sig_day is None:
            raise ValueError("sig_day is required for the analytical trailing-stop model")
        self.name, self.sim, self.sig_day = name, sim, sig_day

    @property
    def is_sim(self) -> bool:
        """Ob das Modell auf simulierten Pfaden beruht."""
        return self.sim is not None

    def stop(self, confidence: float, horizon: int) -> float:
        """Log-Abstand, der zum Sicherheitsniveau im gegebenen Horizont passt."""
        if self.sim is not None:
            return self.sim.stop_for_confidence(confidence, horizon)
        return an.b_trailing(confidence, self.sig_day, horizon)

    def p(self, b: float, days: int) -> float:
        """Auslösewahrscheinlichkeit für Log-Abstand `b` nach `days` Tagen."""
        if self.sim is not None:
            return self.sim.p_trigger(b, days)
        return an.p_trailing(b, self.sig_day, days)

    def curve(self, b: float, days: int) -> np.ndarray:
        """Auslösewahrscheinlichkeit für Tage 1 bis `days`."""
        if self.sim is not None:
            return self.sim.trigger_curve(b)[:days]
        return np.array([self.p(b, t) for t in range(1, days + 1)])

    def halflife(self, b: float) -> float:
        """Zeit bis zu 50 % Auslösewahrscheinlichkeit in Handelstagen."""
        if self.sim is not None:
            return self.sim.halflife(b)
        return an.halflife_trailing(b, self.sig_day)

    def p_mdd(self, depth_log: float, days: int) -> float:
        """Wahrscheinlichkeit eines Max-Drawdowns mindestens `depth_log`."""
        if self.sim is not None:
            return self.sim.p_maxdd_at_least(depth_log, days)
        return self.p(depth_log, days)


def fmt_pct(x: float, digits: int = 2) -> str:
    """Formatiert einen Anteil als deutsche Prozentangabe."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x * 100:,.{digits}f} %".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_num(x: float, digits: int = 2) -> str:
    """Formatiert eine Zahl mit deutschem Tausender- und Dezimalzeichen."""
    return f"{x:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_days(x: float, limit: int | None = None) -> str:
    """Formatiert Handelstage; unendlich wird als Grenze oder ∞ angezeigt."""
    if math.isinf(x):
        return f"> {limit}" if limit else "∞"
    return fmt_num(x, 1) if x != int(x) else f"{int(x)}"


def drawdown_table(drawdowns: list[Drawdown]) -> pd.DataFrame:
    """Create the display table for the same episodes highlighted in the chart."""
    return pd.DataFrame(
        [
            {
                "Nr.": rank,
                "Hochdatum": drawdown.peak_date,
                "Tiefdatum": drawdown.trough_date,
                "Dauer (Handelstage)": drawdown.duration_days,
                "Rückgang": drawdown.depth,
            }
            for rank, drawdown in enumerate(drawdowns, start=1)
        ],
        columns=[
            "Nr.",
            "Hochdatum",
            "Tiefdatum",
            "Dauer (Handelstage)",
            "Rückgang",
        ],
    )


def distance_grid(
    models: dict[str, ModelView],
    confidence: float,
    horizon: int,
) -> list[float]:
    """Whole-percentage distances covering every model recommendation."""
    if not models:
        raise ValueError("at least one model is required")

    recommendations = [
        an.log_to_pct(model.stop(confidence, horizon))
        for model in models.values()
    ]
    first = math.floor(min(recommendations) * 100)
    last = math.ceil(max(recommendations) * 100)
    missing = max(0, 5 - (last - first + 1))
    below = min(first, missing // 2)
    first -= below
    last += missing - below
    return [distance / 100 for distance in range(first, last + 1)]


def model_recommendations(
    models: dict[str, ModelView],
    confidence: float,
    horizon: int,
    price: float,
) -> pd.DataFrame:
    """Recommended stop distance and lead horizon probability for each model."""
    records = []
    for name, model in models.items():
        log_distance = model.stop(confidence, horizon)
        distance = an.log_to_pct(log_distance)
        records.append({
            "Modell": name,
            "Trailing-Abstand": distance,
            "Stop-Kurs": price * (1 - distance),
            f"P(Auslösung ≤ {horizon} T)": model.p(log_distance, horizon),
            "Halbwertszeit (Börsentage)": model.halflife(log_distance),
        })
    return pd.DataFrame(records)


def lead_summary(
    model: ModelView,
    confidence: float,
    horizon: int,
    price: float,
) -> dict[str, float]:
    """Rohwerte der Leitmodell-Empfehlung für eine Übersichtszeile."""
    log_distance = model.stop(confidence, horizon)
    distance = an.log_to_pct(log_distance)
    return {
        "Trailing-Abstand": distance,
        "Stop-Kurs": price * (1 - distance),
        f"P(Auslösung ≤ {horizon} T)": model.p(log_distance, horizon),
        "Halbwertszeit (Börsentage)": model.halflife(log_distance),
    }


def tldr_distance_table(
    models: dict[str, ModelView],
    lead: str,
    confidence: float,
    horizon: int,
    price: float,
) -> pd.DataFrame:
    """Trigger probabilities for a whole-percent grid using the lead model."""
    model = models[lead]
    records = []
    horizons = (
        ("P(Auslösung ≤ 10 T)", 10),
        ("P(Auslösung ≤ 1 Monat)", 21),
        ("P(Auslösung ≤ 3 Monate)", 63),
        ("P(Auslösung ≤ 6 Monate)", 126),
    )
    for distance in distance_grid(models, confidence, horizon):
        log_distance = an.pct_to_log(distance)
        record = {
            "Trailing-Abstand": distance,
            "Stop-Kurs": price * (1 - distance),
        }
        for label, days in horizons:
            record[label] = model.p(log_distance, days)
        record["Halbwertszeit (Börsentage)"] = model.halflife(log_distance)
        records.append(record)
    return pd.DataFrame(records)
