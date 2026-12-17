import math
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from trailstop import analytic as an
from trailstop.data import (
    _openfigi,
    is_valid_isin,
    is_valid_wkn,
    load_csv,
    resolve_identifier,
)
from trailstop.engine import evaluate
from trailstop.models import (
    Paths,
    fit_markov,
    simulate_bootstrap,
    simulate_gbm,
    simulate_markov,
)
from trailstop.report import (
    ALL_MODELS,
    DEFAULT_LEAD_MODEL,
    MODEL_LEVY,
    ModelView,
    distance_grid,
    drawdown_table,
    lead_summary,
    model_recommendations,
    tldr_distance_table,
)
from trailstop.stats import compute_base_stats, max_drawdown, top_drawdowns


def test_isin_checksum():
    assert is_valid_isin("IE00B4L5YC18")
    assert is_valid_isin("US0378331005")
    assert not is_valid_isin("IE00B4L5YC19")


def test_wkn_format():
    assert is_valid_wkn("A0Q4DC")
    assert is_valid_wkn("965515")
    assert not is_valid_wkn("A0Q4D")
    assert not is_valid_wkn("A0Q4DÇ")


def test_openfigi_uses_wkn_identifier_type():
    from unittest.mock import Mock

    response = Mock()
    response.json.return_value = [{"data": [{"ticker": "SAP", "exchCode": "GY", "name": "SAP SE"}]}]
    with patch("trailstop.data.requests.post", return_value=response) as post:
        candidates = _openfigi("A0Q4DC", "ID_WERTPAPIER")

    assert post.call_args.kwargs["json"] == [{"idType": "ID_WERTPAPIER", "idValue": "A0Q4DC"}]
    assert [candidate.symbol for candidate in candidates] == ["SAP.DE"]


def test_resolve_identifier_routes_wkn_to_openfigi():
    with (
        patch("trailstop.data._yahoo_search", return_value=[]),
        patch("trailstop.data._openfigi", return_value=[]) as openfigi,
    ):
        resolve_identifier(" a0q4dc ")

    openfigi.assert_called_once_with("A0Q4DC", "ID_WERTPAPIER")


def test_resolve_identifier_rejects_invalid_input():
    with pytest.raises(ValueError, match="gültige ISIN oder eine sechsstellige WKN"):
        resolve_identifier("ABC")


def test_reflection_z():
    assert an.z_fixed(0.95) == pytest.approx(1.95996, abs=1e-4)
    b = 1.96 * 0.01 * math.sqrt(10)
    assert an.p_fixed(b, 0.01, 10) == pytest.approx(0.05, abs=1e-3)


def test_trailing_small_prob_is_twice_fixed():
    # Für kleine Wahrscheinlichkeiten gilt P_trailing ≈ 2 * P_fixed (zwei Schranken)
    b = 3.0 * 0.01 * math.sqrt(10)
    assert an.p_trailing(b, 0.01, 10) == pytest.approx(2 * an.p_fixed(b, 0.01, 10), rel=1e-3)


def test_halflife_fixed_consistent():
    n = an.halflife_fixed(0.05, 0.01)
    assert an.p_fixed(0.05, 0.01, n) == pytest.approx(0.5, abs=1e-9)


def test_halflife_trailing_consistent():
    n = an.halflife_trailing(0.05, 0.01)
    assert an.p_trailing(0.05, 0.01, n) == pytest.approx(0.5, abs=1e-6)


def test_gbm_simulation_matches_levy_formula():
    """Fein diskretisierte driftlose BB: Simulierter Trailing-Drawdown ≈ Lévy-Formel."""
    rng = np.random.default_rng(1)
    steps_per_day, days, sig = 40, 10, 0.012
    sub = sig / math.sqrt(steps_per_day)
    n = 20000
    r = sub * rng.standard_normal((n, days * steps_per_day))
    paths = Paths(r, np.maximum(r, 0), np.minimum(r, 0))
    res = evaluate("gbm", paths, rng)
    b = an.b_trailing(0.95, sig, days)
    p_sim = res.p_trigger(b, days * steps_per_day)
    # Diskrete Beobachtung unterschätzt leicht -> Toleranz
    assert 0.035 < p_sim < 0.055


def test_gbm_bridge_daily_matches_levy():
    rng = np.random.default_rng(2)
    sig = 0.012
    res = evaluate("gbm", simulate_gbm(sig, 0.0, 30000, 10, rng), rng)
    b = an.b_trailing(0.95, sig, 10)
    assert res.p_trigger(b, 10) == pytest.approx(0.05, abs=0.015)


def test_stop_quantile_and_probability_consistent():
    rng = np.random.default_rng(3)
    res = evaluate("gbm", simulate_gbm(0.01, 0.0, 20000, 30, rng), rng)
    b = res.stop_for_confidence(0.95, 10)
    assert res.p_trigger(b, 10) == pytest.approx(0.05, abs=0.002)
    assert res.trigger_curve(b)[9] == pytest.approx(res.p_trigger(b, 10))
    hl = res.halflife(b)
    assert 10 < hl <= 30 or math.isinf(hl)


def _fake_hist(n=800, seed=0):
    rng = np.random.default_rng(seed)
    r = 0.01 * rng.standard_normal(n)
    h = r + np.abs(0.004 * rng.standard_normal(n))
    lo = r - np.abs(0.004 * rng.standard_normal(n))
    return np.column_stack([r, h, lo])


def test_bootstrap_and_markov_shapes_and_drift():
    hist = _fake_hist()
    rng = np.random.default_rng(4)
    pb = simulate_bootstrap(hist, 5, 2000, 50, rng)
    assert pb.r.shape == (2000, 50)
    assert abs(pb.r.mean()) < 1e-3
    mm = fit_markov(hist, 5)
    assert np.allclose(mm.transition.sum(axis=1), 1.0)
    pm = simulate_markov(hist, mm, 2000, 50, rng)
    assert pm.r.shape == (2000, 50)
    assert np.all(pm.h >= pm.r - 1e-12) and np.all(pm.l <= pm.r + 1e-12)


def test_max_drawdown_peak_to_trough():
    s = pd.Series([100, 120, 90, 110, 80, 130], index=pd.date_range("2024-01-01", periods=6))
    dd = max_drawdown(s, s)
    assert dd.depth == pytest.approx(1 - 80 / 120)
    assert dd.peak_price == 120 and dd.trough_price == 80
    assert dd.duration_days == 3


def test_top_drawdowns_returns_distinct_episodes_in_depth_order():
    dates = pd.bdate_range("2024-01-01", periods=9)
    close = pd.Series([100, 90, 80, 100, 95, 85, 100, 90, 100], index=dates)

    drawdowns = top_drawdowns(close)

    assert [drawdown.depth for drawdown in drawdowns] == pytest.approx([0.20, 0.15, 0.10])
    assert [drawdown.peak_date for drawdown in drawdowns] == [dates[0], dates[3], dates[6]]
    assert [drawdown.trough_date for drawdown in drawdowns] == [dates[2], dates[5], dates[7]]
    assert [drawdown.duration_days for drawdown in drawdowns] == [2, 2, 1]


def test_top_drawdowns_includes_unrecovered_episode_and_respects_limit():
    dates = pd.bdate_range("2024-01-01", periods=6)
    close = pd.Series([100, 90, 100, 80, 85, 75], index=dates)

    drawdowns = top_drawdowns(close, limit=1)

    assert len(drawdowns) == 1
    assert drawdowns[0].peak_date == dates[2]
    assert drawdowns[0].trough_date == dates[5]
    assert drawdowns[0].depth == pytest.approx(0.25)
    assert drawdowns[0].duration_days == 3


def test_top_drawdowns_returns_empty_for_series_without_declines():
    close = pd.Series([100, 101, 102], index=pd.bdate_range("2024-01-01", periods=3))

    assert top_drawdowns(close) == []


def test_drawdown_table_uses_the_same_episodes_as_the_chart_data():
    dates = pd.bdate_range("2024-01-01", periods=4)
    episodes = top_drawdowns(pd.Series([100, 90, 80, 100], index=dates))

    table = drawdown_table(episodes)

    assert table.columns.tolist() == [
        "Nr.",
        "Hochdatum",
        "Tiefdatum",
        "Dauer (Handelstage)",
        "Rückgang",
    ]
    assert table.iloc[0]["Hochdatum"] == episodes[0].peak_date
    assert table.iloc[0]["Tiefdatum"] == episodes[0].trough_date
    assert table.iloc[0]["Dauer (Handelstage)"] == episodes[0].duration_days
    assert table.iloc[0]["Rückgang"] == pytest.approx(episodes[0].depth)


def _report_models():
    return {
        "Niedrige Vola": ModelView(MODEL_LEVY, sig_day=0.005),
        "Hohe Vola": ModelView(MODEL_LEVY, sig_day=0.015),
    }


def test_trailing_stop_model_list_excludes_fixed_stop_reflection():
    assert "Formel: fester Stop (Reflexion)" not in ALL_MODELS
    assert MODEL_LEVY in ALL_MODELS


def test_model_view_rejects_fixed_stop_as_analytic_trailing_model():
    with pytest.raises(ValueError, match="Unsupported analytic trailing-stop model"):
        ModelView("Formel: fester Stop (Reflexion)", sig_day=0.01)


def test_distance_grid_covers_model_recommendations_with_five_contiguous_values():
    models = _report_models()
    confidence, horizon = 0.95, 10
    recommendations = [
        an.log_to_pct(model.stop(confidence, horizon))
        for model in models.values()
    ]

    distances = distance_grid(models, confidence, horizon)

    assert len(distances) >= 5
    assert distances == pytest.approx(
        [distances[0] + index / 100 for index in range(len(distances))]
    )
    assert distances[0] <= min(recommendations)
    assert distances[-1] >= max(recommendations)


def test_model_recommendations_include_each_model_and_stop_price():
    models = _report_models()
    confidence, horizon, price = 0.95, 10, 100.0

    table = model_recommendations(models, confidence, horizon, price)

    assert table["Modell"].tolist() == list(models)
    for _, row in table.iterrows():
        expected_distance = an.log_to_pct(models[row["Modell"]].stop(confidence, horizon))
        assert row["Trailing-Abstand"] == pytest.approx(expected_distance)
        assert row["Stop-Kurs"] == pytest.approx(price * (1 - expected_distance))


def test_tldr_distance_table_reports_lead_model_probabilities_for_all_horizons():
    models = _report_models()
    lead, confidence, horizon, price = "Niedrige Vola", 0.95, 10, 100.0

    table = tldr_distance_table(models, lead, confidence, horizon, price)

    expected_horizons = {
        "P(Auslösung ≤ 10 T)": 10,
        "P(Auslösung ≤ 1 Monat)": 21,
        "P(Auslösung ≤ 3 Monate)": 63,
        "P(Auslösung ≤ 6 Monate)": 126,
    }
    assert all(column in table for column in expected_horizons)
    distance = table["Trailing-Abstand"].iloc[0]
    log_distance = an.pct_to_log(distance)
    for column, days in expected_horizons.items():
        assert table[column].iloc[0] == pytest.approx(models[lead].p(log_distance, days))
    assert table["Halbwertszeit (Börsentage)"].iloc[0] == pytest.approx(
        models[lead].halflife(log_distance)
    )


def test_load_csv_german_format():
    csv = "Datum;Eröffnung;Hoch;Tief;Schlusskurs\n02.01.2024;1.234,50;1.240,00;1.230,00;1.238,00\n03.01.2024;1.238,00;1.250,00;1.235,00;1.245,10\n"
    df = load_csv(csv.encode("utf-8"))
    assert df["Close"].iloc[-1] == pytest.approx(1245.10)
    assert df["High"].iloc[0] == pytest.approx(1240.0)


def test_base_stats_runs():
    idx = pd.bdate_range("2021-01-01", periods=900)
    rng = np.random.default_rng(5)
    c = 100 * np.exp(np.cumsum(0.01 * rng.standard_normal(900)))
    df = pd.DataFrame({"Open": c, "High": c * 1.005, "Low": c * 0.995, "Close": c}, index=idx)
    st, _dm = compute_base_stats(df, 3)
    assert 0.1 < st.vol_annual < 0.2
    assert st.mdd_intraday.depth >= st.mdd_close.depth


def test_default_lead_model_is_gbm_monte_carlo():
    assert DEFAULT_LEAD_MODEL == "GBM-Monte-Carlo"
    assert ALL_MODELS.index(DEFAULT_LEAD_MODEL) == 2


def test_lead_summary_uses_selected_model():
    from types import SimpleNamespace

    model = SimpleNamespace(
        stop=lambda confidence, horizon: an.pct_to_log(0.10),
        p=lambda log_distance, days: 0.05,
        halflife=lambda log_distance: 42,
    )
    summary = lead_summary(model, 0.95, 10, 100.0)
    assert summary["Trailing-Abstand"] == pytest.approx(0.10)
    assert summary["Stop-Kurs"] == pytest.approx(90.0)
    assert summary["P(Auslösung ≤ 10 T)"] == pytest.approx(0.05)
    assert summary["Halbwertszeit (Börsentage)"] == 42
