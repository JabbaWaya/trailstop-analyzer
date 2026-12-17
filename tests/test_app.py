from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from trailstop.models import Paths

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _mock_prices() -> pd.DataFrame:
    rng = np.random.default_rng(23)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=900)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.008, len(dates))))
    previous = np.r_[close[0], close[:-1]]
    return pd.DataFrame(
        {
            "Open": previous,
            "High": np.maximum(previous, close) * 1.006,
            "Low": np.minimum(previous, close) * 0.994,
            "Close": close,
        },
        index=dates,
    )


def _mock_paths(n_days: int, rng: np.random.Generator) -> Paths:
    returns = rng.normal(0, 0.008, (32, n_days))
    high = np.maximum(returns, 0) + 0.002
    low = np.minimum(returns, 0) - 0.002
    return Paths(returns, high, low)


def test_report_sections_models_and_independent_chart_history():
    prices = _mock_prices()
    candidates = [SimpleNamespace(symbol="MOCK", label="Mock listing")]
    with (
        patch("trailstop.data.resolve_identifier", return_value=candidates),
        patch(
            "trailstop.data.load_yahoo",
            return_value=(prices, "EUR", "Mock asset"),
        ) as load_prices,
        patch(
            "trailstop.models.simulate_markov",
            side_effect=lambda hist, model, n_paths, n_days, rng, zero_drift=True:
                _mock_paths(n_days, rng),
        ),
        patch(
            "trailstop.models.simulate_bootstrap",
            side_effect=lambda hist, mean_block, n_paths, n_days, rng, zero_drift=True:
                _mock_paths(n_days, rng),
        ),
        patch(
            "trailstop.models.simulate_gbm",
            side_effect=lambda sig_day, mu_day, n_paths, n_days, rng:
                _mock_paths(n_days, rng),
        ),
    ):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        assert not app.exception, app.exception
        assert app.text_input[0].label == "ISIN oder WKN"
        app.text_input[0].set_value("A0Q4DC").run()
        assert not app.exception, app.exception

        headers = [
            header.value
            for header in app.header
            if header.value.startswith(("I.", "II.", "III.", "IV."))
        ]
        assert headers == [
            "I. Marktdaten und Drawdowns",
            "II. TLDR",
            "III. Modellergebnisse",
            "IV. Gegenrechnungen & Realitätschecks",
        ]
        assert [tab.label for tab in app.tabs] == [
            "Markov-Kette",
            "Block-Bootstrap",
            "GBM-Monte-Carlo",
            "Formel: nachlaufend (Lévy)",
        ]

        model_history = next(
            widget for widget in app.slider
            if widget.label == "Historie für Modelle (Jahre)"
        )
        chart_history = next(
            widget for widget in app.select_slider
            if widget.label == "Kursdiagramm (Jahre)"
        )
        model_history.set_value(1)
        chart_history.set_value(3).run()

        assert not app.exception, app.exception
        assert model_history.value == 1
        assert chart_history.value == 3
        assert all(call.args[1] >= 3 for call in load_prices.call_args_list)
