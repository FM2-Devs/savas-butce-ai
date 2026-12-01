"""T7 — backtest windows (SPEC §18.1, rev. 5): S = end_month - 12; selection = target <= S, test = origin >= S,
excluded = origin < S < target (no metrics); 12/11/10/9/8 test points per series for h = 1..5; no duplicate
(series, origin, h, model); (rev. 3) every test point's interval pool contains only residuals with target_month <=
that point's origin and at most conformal_window per series; no calendar features in LightGBM."""

import numpy as np
import pandas as pd

from sbai.features import FEATURE_COLUMNS


def _add(m: str, k: int) -> str:
    return str(pd.Period(m, freq="M") + k)


def test_t7_backtest_windows(cfg, processed, outputs, need):
    panel = pd.read_csv(need(processed / "monthly_panel.csv"), dtype={"month": str}, float_precision="round_trip")
    end_month = panel["month"].max()
    preds = pd.read_csv(need(outputs / "backtest_predictions.csv"), dtype={"origin": str, "target_month": str},
                        keep_default_na=False, na_values=[""], float_precision="round_trip")
    assert list(preds.columns) == ["series_id", "origin", "h", "target_month", "model", "pred", "actual", "window",
                                   "scale", "flags"]
    assert cfg["forecast"]["test_window_months"] == 12
    # SPEC §18.1: S = end_month - test_window_months; selection: target <= S; test: origin >= S;
    # excluded: origin < S < target (no look-ahead from the selection window into the test evaluation)
    S = _add(end_month, -cfg["forecast"]["test_window_months"])
    if end_month == "2026-10":
        assert S == "2025-10"
    assert set(preds["window"]) == {"selection", "test", "excluded"}
    want = np.where(preds["origin"] >= S, "test", np.where(preds["target_month"] <= S, "selection", "excluded"))
    assert (preds["window"].to_numpy() == want).all(), "window labels do not follow SPEC 18.1"
    sel, test = preds[preds["window"] == "selection"], preds[preds["window"] == "test"]
    exc = preds[preds["window"] == "excluded"]
    assert (sel["target_month"] <= S).all() and (test["origin"] >= S).all()
    assert ((exc["origin"] < S) & (exc["target_month"] > S)).all() and len(exc) > 0
    assert (test["target_month"] > S).all()
    # test points per series: 12, 11, 10, 9, 8 for h = 1..5 (every eligible series is active from S on)
    one = test[test["model"] == cfg["forecast"]["candidates"][0]]
    for h, g in one.groupby("h"):
        assert set(g.groupby("series_id").size()) == {cfg["forecast"]["test_window_months"] - (int(h) - 1)}, \
            f"h={h}: test points per series differ from {cfg['forecast']['test_window_months'] - (int(h) - 1)}"
    # excluded points get no metrics; metrics exist only for the selection and test windows
    metrics = pd.read_csv(need(outputs / "backtest_metrics.csv"))
    assert set(metrics["window"]) == {"selection", "test"}
    assert not preds.duplicated(["series_id", "origin", "h", "model"]).any()

    # origins / horizons / targets as specified
    min_hist = cfg["forecast"]["min_history_months"]
    first_origin = _add(cfg["panel"]["start_month"], min_hist - 1)
    assert preds["origin"].min() == first_origin and preds["origin"].max() == _add(end_month, -1)
    assert (preds["target_month"] == [_add(o, h) for o, h in zip(preds["origin"], preds["h"])]).all()
    assert (preds["target_month"] <= end_month).all()
    assert set(preds["h"]) == set(cfg["forecast"]["horizons"])

    # every (series, origin, h) has every candidate; only eligible series with >= min_history months at the origin
    n_models = preds.groupby(["series_id", "origin", "h"])["model"].agg(lambda s: tuple(sorted(s)))
    assert (n_models == tuple(sorted(cfg["forecast"]["candidates"]))).all()
    starts = panel.groupby("series_id")["month"].min()
    eligible = panel.groupby("series_id")["eligible"].first()
    for sid, o in preds[["series_id", "origin"]].drop_duplicates().itertuples(index=False):
        assert bool(eligible[sid]), f"{sid} is not eligible but was backtested"
        n_hist = (pd.Period(o, freq="M") - pd.Period(starts[sid], freq="M")).n + 1
        assert n_hist >= min_hist, f"{sid} origin {o}: only {n_hist} months of history"

    # actuals are the panel values of the target months
    vals = panel.set_index(["series_id", "month"])["value"]
    assert np.allclose(preds["actual"].to_numpy(float),
                       vals.loc[list(zip(preds["series_id"], preds["target_month"]))].to_numpy(float), rtol=0, atol=1e-9)


def test_t7_no_calendar_features():
    calendar_words = ("month", "sin", "cos", "year", "season", "quarter", "week", "day", "calendar", "moy")
    bad = [c for c in FEATURE_COLUMNS if any(w in c.lower() for w in calendar_words)]
    assert not bad, f"calendar features in the LightGBM feature list: {bad}"


def _recent(resid: dict, sid: str, h: int, T: str, window: int):
    """Independent re-implementation of R(T): the most recent `window` residuals with target_month <= T."""
    sub = [(t, e) for t, e in resid.get((sid, h), []) if t <= T]
    return sub[-window:]


def test_t7_online_conformal_pools(cfg, outputs, need):
    window = cfg["forecast"]["conformal_window"]
    min_n = cfg["forecast"]["min_residuals_for_series_interval"]
    levels = cfg["forecast"]["interval_quantiles"]
    # round_trip parsing: the CSVs are written losslessly, so the parsed floats are the pipeline's floats (the
    # 'covered' boundary check below then compares identical values)
    preds = pd.read_csv(need(outputs / "backtest_predictions.csv"), dtype={"origin": str, "target_month": str},
                        keep_default_na=False, na_values=[""], float_precision="round_trip")
    sel = pd.read_csv(need(outputs / "model_selection.csv"), keep_default_na=False, na_values=[""],
                      float_precision="round_trip")
    iv = pd.read_csv(need(outputs / "backtest_intervals.csv"),
                     dtype={"origin": str, "target_month": str, "pool_max_target_month": str},
                     keep_default_na=False, na_values=[""], float_precision="round_trip")
    chosen = {(r.series_id, int(r.h)): r.selected_model for r in sel.itertuples(index=False)}
    p = preds[[chosen.get((s, int(h))) == m for s, h, m in zip(preds["series_id"], preds["h"], preds["model"])]]
    p = p.sort_values(["series_id", "h", "target_month"])
    resid = {}
    for r in p.itertuples(index=False):
        resid.setdefault((r.series_id, int(r.h)), []).append(
            (r.target_month, float(np.log1p(r.actual) - np.log1p(r.pred))))
    group = lambda s: "_".join(s.split(":")[:2])
    members = {}
    for sid, h in resid:
        members.setdefault((group(sid), h), []).append(sid)

    # one interval row per test point of the selected model
    tp = p[p["window"] == "test"]
    assert len(iv) == len(tp) and set(zip(iv["series_id"], iv["origin"], iv["h"])) == \
        set(zip(tp["series_id"], tp["origin"], tp["h"]))
    for r in iv.itertuples(index=False):
        if r.n_resid > 0:
            assert r.pool_max_target_month <= r.origin, f"{r.series_id} {r.origin} h={r.h}: look-ahead in the pool"
        assert r.pool_max_per_series <= window
        own = _recent(resid, r.series_id, int(r.h), r.origin, window)
        assert all(t <= r.origin for t, _ in own) and len(own) <= window
        if len(own) >= min_n:
            pool, basis = [e for _, e in own], "own"
        else:
            parts = [_recent(resid, sj, int(r.h), r.origin, window) for sj in members[(group(r.series_id), int(r.h))]]
            assert all(t <= r.origin for part in parts for t, _ in part)
            assert all(len(part) <= window for part in parts)
            pool = [e for part in parts for _, e in part]
            basis = "group" if len(pool) >= min_n else "none"
        assert r.basis == basis and r.n_resid == len(pool), f"{r.series_id} {r.origin} h={r.h}: pool differs"
        # residuals recomputed here may differ from the pipeline's in the last bit (numpy scalar vs SIMD log1p),
        # so values are compared with a 1e-12 tolerance; the pool membership above is checked exactly
        assert abs(r.e - (np.log1p(r.actual) - np.log1p(r.pred))) < 1e-12
        if basis != "none":
            q = np.quantile(pool, levels)
            assert abs(r.q_lo - q[0]) < 1e-12 and abs(r.q_hi - q[1]) < 1e-12, \
                f"{r.series_id} {r.origin} h={r.h}: quantiles differ"
            assert bool(r.covered) == bool(r.q_lo <= r.e <= r.q_hi)
        else:
            assert not r.covered
    # test_coverage = share of covered test points; production = most recent residuals at T = end_month
    cov = iv.groupby(["series_id", "h"])["covered"].mean()
    end_month = preds["target_month"].max()
    for r in sel.itertuples(index=False):
        assert abs(r.test_coverage - cov[(r.series_id, r.h)]) < 1e-12
        own = _recent(resid, r.series_id, int(r.h), end_month, window)
        if len(own) >= min_n:
            q = np.quantile([e for _, e in own], levels)
            assert r.basis_prod == "own" and r.n_resid_prod == len(own)
            assert abs(r.q_lo - q[0]) < 1e-12 and abs(r.q_hi - q[1]) < 1e-12
        else:
            assert r.basis_prod in ("group", "none")
