"""T7 — backtest design (SPEC §9.4, rev. 6): origins are exactly the last `test_window_months` months
(end_month - 12 .. end_month - 1), horizons with T + h <= end_month (12/11/10/9/8 points per series for h = 1..5),
every candidate model on every eligible series, no duplicate rows, no selection/interval outputs; no leakage: the
predictions of an origin recomputed from the panel TRUNCATED at that origin are identical; no calendar features in
LightGBM; model_karsilastirmasi.csv is consistent with model_testi_hatalari.csv (independent pandas recomputation)."""

import math

import numpy as np
import pandas as pd
import pytest

from sbai.model_testi import forecast_config, mase_scale
from sbai.ayarlar import load_settings
from sbai.model_girdileri import FEATURE_COLUMNS, Panel, all_categories, feature_table
from sbai.tahmin_modelleri import candidate_forecasts, lgbm_forecasts

RT = {"float_precision": "round_trip", "keep_default_na": False, "na_values": [""]}
SIMPLE_FIRST = ["naive", "ets", "lgbm"]


def _add(m: str, k: int) -> str:
    return str(pd.Period(m, freq="M") + k)


@pytest.fixture(scope="module")
def preds(outputs, need):
    p = pd.read_csv(need(outputs / "model_testi_tahminleri.csv"), dtype={"origin": str, "target_month": str,
                                                                       "flags": str}, **RT)
    p["flags"] = p["flags"].fillna("")
    return p


def test_t7_backtest_origins_are_the_last_12_months(cfg, processed, outputs, need, preds):
    panel = pd.read_csv(need(processed / "aylik_kayip_paneli.csv"), dtype={"month": str}, float_precision="round_trip")
    end_month = panel["month"].max()
    fc = cfg["forecast"]
    assert list(preds.columns) == ["series_id", "origin", "h", "target_month", "model", "pred", "actual", "scale",
                                   "flags"]
    assert fc["test_window_months"] == 12 and fc["final_model"] == "lgbm"
    for k in ("tie_break_order", "min_selection_points", "interval_quantiles", "min_residuals_for_series_interval",
              "conformal_window"):
        assert k not in fc, f"removed config key forecast.{k} is still present"
    assert "scenarios" not in cfg["planner"]
    for f in ("model_selection.csv", "backtest_intervals.csv"):
        assert not (outputs / f).exists(), f"{f} must no longer be written"

    origins = [_add(end_month, -k) for k in range(fc["test_window_months"], 0, -1)]
    assert sorted(preds["origin"].unique()) == origins
    assert (preds["target_month"] == [_add(o, h) for o, h in zip(preds["origin"], preds["h"])]).all()
    assert (preds["target_month"] <= end_month).all()
    assert set(preds["h"]) == set(fc["horizons"])
    # every (origin, h) with T + h <= end_month is present
    want_oh = {(o, int(h)) for o in origins for h in fc["horizons"] if _add(o, int(h)) <= end_month}
    assert set(zip(preds["origin"], preds["h"].astype(int))) == want_oh
    assert not preds.duplicated(["series_id", "origin", "h", "model"]).any()

    # every eligible series gets every candidate at every (origin, h): 12, 11, 10, 9, 8 points for h = 1..5
    eligible = sorted(panel.loc[panel["eligible"].astype(str) == "True", "series_id"].unique())
    assert sorted(preds["series_id"].unique()) == eligible
    n_models = preds.groupby(["series_id", "origin", "h"])["model"].agg(lambda s: tuple(sorted(s)))
    assert (n_models == tuple(sorted(fc["candidates"]))).all()
    one = preds[preds["model"] == "naive"]
    for h, g in one.groupby("h"):
        assert set(g.groupby("series_id").size()) == {fc["test_window_months"] - (int(h) - 1)}

    # actuals are the panel values of the target months
    vals = panel.set_index(["series_id", "month"])["value"]
    assert np.allclose(preds["actual"].to_numpy(float),
                       vals.loc[list(zip(preds["series_id"], preds["target_month"]))].to_numpy(float), rtol=0, atol=1e-9)
    metrics = pd.read_csv(need(outputs / "model_testi_hatalari.csv"))
    assert list(metrics.columns) == ["series_id", "group", "h", "model", "n", "mae", "rmse", "mase", "smape",
                                     "mean_log_error"]


@pytest.mark.parametrize("which", [0, -1])
def test_t7_no_leakage_truncated_panel(which, root, processed, need, preds):
    """The predictions of origin T (first / last backtest origin) recomputed from the panel truncated at T equal the
    backtest file: nothing after T is used (LightGBM included)."""
    settings = load_settings(root=root)
    cfg = forecast_config(settings)
    panel = Panel.from_csv(need(processed / "aylik_kayip_paneli.csv"))
    T = sorted(preds["origin"].unique())[which]
    trunc = panel.truncate(T)
    assert max(s.end for s in trunc.series.values()) == T
    sub = preds[preds["origin"] == T]
    hs = sorted(int(h) for h in sub["h"].unique())
    sids = sorted(sub["series_id"].unique())
    cats = all_categories(settings)
    lg = {h: lgbm_forecasts(feature_table(trunc, h, cats), T, sids, cfg.lgbm_params) for h in hs}
    got = sub.set_index(["series_id", "h", "model"])
    for sid in sids:
        s = trunc.series[sid]
        cands = candidate_forecasts(s, T, hs, {h: lg[h][sid] for h in hs})
        assert math.isclose(got.loc[(sid, hs[0], "naive"), "scale"], mase_scale(s.hist(T)), rel_tol=1e-12)
        for h in hs:
            for model in cfg.candidates:
                pred, flags = cands[h][model]
                r = got.loc[(sid, h, model)]
                assert math.isclose(r["pred"], pred, rel_tol=1e-9, abs_tol=1e-9), f"{sid} T={T} h={h} {model}"
                assert r["flags"] == flags


def test_t7_no_calendar_features():
    calendar_words = ("month", "sin", "cos", "year", "season", "quarter", "week", "day", "calendar", "moy")
    bad = [c for c in FEATURE_COLUMNS if any(w in c.lower() for w in calendar_words)]
    assert not bad, f"calendar features in the LightGBM feature list: {bad}"


def test_t7_model_comparison_consistent_with_metrics(cfg, outputs, need):
    metrics = pd.read_csv(need(outputs / "model_testi_hatalari.csv"), **RT)
    comp = pd.read_csv(need(outputs / "model_karsilastirmasi.csv"), dtype={"key": str}, **RT)
    assert list(comp.columns) == ["scope", "key", "model", "n_points", "n_cells", "mase_mean", "mase_median", "wins",
                                  "win_share", "beats_naive_share", "rank"]
    models = list(cfg["forecast"]["candidates"])
    assert models == SIMPLE_FIRST
    m = metrics.copy()
    m["category"] = m["series_id"].str.split(":").str[2]
    m["h"] = m["h"].astype(str)
    # winner per cell (series, h): lowest MASE, ties -> simpler model
    winner = {}
    for (sid, h), g in m.groupby(["series_id", "h"]):
        best = g["mase"].min()
        winner[(sid, h)] = min((x for x, v in zip(g["model"], g["mase"]) if v - best < 1e-12), key=models.index)
    naive = m[m["model"] == "naive"].set_index(["series_id", "h"])["mase"]
    scopes = {"overall": None, "horizon": "h", "group": "group", "category": "category"}
    assert set(comp["scope"]) == set(scopes)
    n_rows = 0
    for scope, col in scopes.items():
        keys = ["all"] if col is None else sorted(m[col].unique())
        assert sorted(comp.loc[comp["scope"] == scope, "key"].unique()) == sorted(keys)
        for k in keys:
            g = m if col is None else m[m[col] == k]
            c = comp[(comp["scope"] == scope) & (comp["key"] == k)].set_index("model")
            cells = set(zip(g["series_id"], g["h"]))
            assert sorted(c.index) == sorted(models)
            assert sorted(c["rank"]) == list(range(1, len(models) + 1))
            # rank 1 = lowest mean MASE; ranks follow the mean MASE
            assert list(c.sort_values("rank")["mase_mean"]) == sorted(c["mase_mean"])
            assert int(c["wins"].sum()) == len(cells), f"{scope}/{k}: wins do not add up to the number of cells"
            for model in models:
                gm = g[g["model"] == model]
                r = c.loc[model]
                n_rows += 1
                assert int(r["n_cells"]) == len(gm) == len(cells)
                assert int(r["n_points"]) == int(gm["n"].sum())
                assert math.isclose(r["mase_mean"], gm["mase"].mean(), rel_tol=1e-12)
                assert math.isclose(r["mase_median"], gm["mase"].median(), rel_tol=1e-12)
                wins = sum(winner[(s, h)] == model for s, h in zip(gm["series_id"], gm["h"]))
                assert int(r["wins"]) == wins and math.isclose(r["win_share"], wins / len(cells), rel_tol=1e-12)
                if model == "naive":
                    assert math.isnan(r["beats_naive_share"])
                else:
                    share = np.mean([v < naive[(s, h)] for s, h, v in zip(gm["series_id"], gm["h"], gm["mase"])])
                    assert math.isclose(r["beats_naive_share"], share, rel_tol=1e-12, abs_tol=1e-12)
    assert n_rows == len(comp)
