"""SPEC §9.4–9.6 — rolling-origin backtest, error metrics, model selection and online rolling-window
split-conformal intervals (rev. 3).

`python -I -m sbai backtest` writes outputs/backtest_predictions.csv, backtest_metrics.csv,
backtest_metrics_group.csv, model_selection.csv and (diagnostics, one row per test point)
backtest_intervals.csv.
"""

from __future__ import annotations

import math
import time
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass

import numpy as np
import pandas as pd

from sbai.config import Settings
from sbai.features import Panel, all_categories, feature_table, load_panel
from sbai.models import CANDIDATES, candidate_forecasts, lgbm_forecasts
from sbai.utils import (SbaiError, config_files, file_hashes, log, month_add, month_diff, month_range,
                        verify_inputs, write_csv, write_step_meta)

PRED_COLUMNS = ["series_id", "origin", "h", "target_month", "model", "pred", "actual", "window", "scale", "flags"]
METRIC_COLUMNS = ["series_id", "group", "h", "model", "window", "n", "mae", "rmse", "mase", "smape", "mean_log_error"]
SELECTION_COLUMNS = ["series_id", "h", "selected_model", "sel_mase", "test_mase_selected", "test_mase_naive",
                     "test_mase_ma3", "skill_vs_naive", "test_coverage", "q_lo", "q_hi",
                     # q_lo/q_hi = PRODUCTION quantiles (origin = end_month) used by `forecast`
                     "basis_prod", "n_resid_prod",
                     # diagnostics of the online (per-test-point) intervals behind test_coverage
                     "n_selection_points", "n_test_points", "n_test_basis_own", "n_test_basis_group",
                     "n_test_no_interval", "q_lo_test_mean", "q_hi_test_mean"]
INTERVAL_COLUMNS = ["series_id", "origin", "h", "target_month", "model", "pred", "actual", "e", "q_lo", "q_hi",
                    "basis", "n_resid", "pool_n_series", "pool_max_per_series", "pool_max_target_month", "covered"]
WINDOWS = ("selection", "test")
TIE_TOL = 1e-12


@dataclass(frozen=True)
class ForecastConfig:
    horizons: list[int]
    report_windows: list[int]
    min_history: int
    candidates: list[str]
    tie_break_order: list[str]
    min_selection_points: int
    test_window: int
    q_levels: tuple[float, float]
    min_resid: int
    conformal_window: int
    lgbm_params: dict


def forecast_config(settings: Settings) -> ForecastConfig:
    fc = settings.cfg["forecast"]
    try:
        horizons = [int(h) for h in fc["horizons"]]
        cfg = ForecastConfig(
            horizons=horizons, report_windows=[int(w) for w in fc["report_windows"]],
            min_history=int(fc["min_history_months"]), candidates=list(fc["candidates"]),
            tie_break_order=list(fc["tie_break_order"]), min_selection_points=int(fc["min_selection_points"]),
            test_window=int(fc["test_window_months"]),
            q_levels=(float(fc["interval_quantiles"][0]), float(fc["interval_quantiles"][1])),
            min_resid=int(fc["min_residuals_for_series_interval"]),
            conformal_window=int(fc["conformal_window"]), lgbm_params=dict(fc["lgbm"]))
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise SbaiError(f"Config: invalid forecast section: {exc}") from exc
    if cfg.conformal_window < 1 or cfg.min_resid < 1:
        raise SbaiError("Config: forecast.conformal_window and min_residuals_for_series_interval must be >= 1")
    if horizons != list(range(1, max(horizons) + 1)):
        raise SbaiError(f"Config: forecast.horizons must be 1..H, got {horizons}")
    unknown = set(cfg.candidates) - set(CANDIDATES)
    if unknown or "ens" not in cfg.candidates:
        raise SbaiError(f"Config: forecast.candidates has unknown models {sorted(unknown)} or lacks 'ens'")
    if sorted(cfg.tie_break_order) != sorted(cfg.candidates):
        raise SbaiError("Config: forecast.tie_break_order must be a permutation of forecast.candidates")
    if any(w < 1 or w > max(horizons) for w in cfg.report_windows):
        raise SbaiError(f"Config: forecast.report_windows {cfg.report_windows} must lie in 1..{max(horizons)}")
    lo, hi = cfg.q_levels
    if not 0 < lo < hi < 1:
        raise SbaiError(f"Config: forecast.interval_quantiles {cfg.q_levels} must satisfy 0 < lo < hi < 1")
    return cfg


def mase_scale(y_hist: np.ndarray) -> float:
    """Mean |y_t - y_{t-1}| over the months <= origin; 1.0 if that is 0."""
    d = np.abs(np.diff(y_hist))
    sc = float(np.mean(d)) if len(d) else 0.0
    return sc if sc > 0 else 1.0


def origins_for(settings: Settings, cfg: ForecastConfig, end_month: str) -> list[str]:
    first = month_add(settings.cfg["panel"]["start_month"], cfg.min_history - 1)
    return month_range(first, month_add(end_month, -1))


def test_start_for(cfg: ForecastConfig, end_month: str) -> str:
    """First TARGET month of the test window (= S + 1)."""
    return month_add(end_month, -(cfg.test_window - 1))


def selection_end_for(cfg: ForecastConfig, end_month: str) -> str:
    """SPEC §18.1: S = end_month - test_window_months. Selection window = target_month <= S; test window =
    origin >= S (targets S + h); points with origin < S < target_month are excluded from both."""
    return month_add(end_month, -cfg.test_window)


def window_of(origin: str, target_month: str, S: str) -> str:
    """SPEC §18.1 window of a backtest point: 'test', 'selection' or 'excluded' (look-ahead across S)."""
    if origin >= S:
        return "test"
    if target_month <= S:
        return "selection"
    return "excluded"


# ---------------------------------------------------------------------------
# Backtest predictions
# ---------------------------------------------------------------------------

def backtest_predictions(settings: Settings, panel: Panel, cfg: ForecastConfig) -> tuple[pd.DataFrame, dict]:
    end_month = panel.end_month
    origins = origins_for(settings, cfg, end_month)
    if not origins:
        raise SbaiError("Backtest: no origins (panel too short for min_history_months)")
    S = selection_end_for(cfg, end_month)
    cats = all_categories(settings)
    ft = {h: feature_table(panel, h, cats) for h in cfg.horizons}
    rows = []
    n_fits = 0
    for T in origins:
        hs = [h for h in cfg.horizons if month_add(T, h) <= end_month]
        active = [sid for sid in panel.eligible_sids()
                  if month_diff(T, panel.series[sid].start) + 1 >= cfg.min_history]
        if not hs or not active:
            continue
        lg = {h: lgbm_forecasts(ft[h], T, active, cfg.lgbm_params) for h in hs}
        n_fits += len(hs)
        for sid in active:
            s = panel.series[sid]
            cands = candidate_forecasts(s, T, hs, {h: lg[h][sid] for h in hs})
            scale = mase_scale(s.hist(T))
            for h in hs:
                tm = month_add(T, h)
                actual = s.value(tm)
                window = window_of(T, tm, S)
                for model in cfg.candidates:
                    pred, flags = cands[h][model]
                    rows.append((sid, T, h, tm, model, pred, actual, window, scale, flags))
        log.info("backtest origin %s: %d series, horizons %s", T, len(active), hs)
    preds = pd.DataFrame(rows, columns=PRED_COLUMNS)
    if preds.duplicated(["series_id", "origin", "h", "model"]).any():
        raise SbaiError("Backtest: duplicate (series, origin, h, model) rows")
    if preds[["pred", "actual", "scale"]].isna().any().any():
        raise SbaiError("Backtest: missing prediction/actual/scale values")
    info = {"origins": [origins[0], origins[-1]], "n_origins": len(origins), "selection_end": S,
            "window_rows": {w: int(n) for w, n in preds["window"].value_counts().sort_index().items()},
            "end_month": end_month, "n_lgbm_fits": n_fits}
    return preds, info


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def _model_order(cfg: ForecastConfig) -> dict[str, int]:
    return {m: i for i, m in enumerate(cfg.candidates)}


def compute_metrics(preds: pd.DataFrame, panel: Panel, cfg: ForecastConfig) -> pd.DataFrame:
    """Metrics per (series, h, model, window) for the selection and test windows (SPEC §18.1: 'excluded' points
    are in no window and get no metrics)."""
    df = preds[preds["window"].isin(WINDOWS)].copy()
    err = df["actual"] - df["pred"]
    df["ae"] = err.abs()
    df["se"] = err ** 2
    df["ase"] = df["ae"] / df["scale"]
    denom = df["actual"].abs() + df["pred"].abs()
    df["sape"] = np.where(denom == 0, 0.0, 2.0 * df["ae"] / denom.where(denom != 0, 1.0))
    df["le"] = np.log1p(df["actual"]) - np.log1p(df["pred"])
    m = (df.groupby(["series_id", "h", "model", "window"], sort=False)
         .agg(n=("ae", "size"), mae=("ae", "mean"), mse=("se", "mean"), mase=("ase", "mean"),
              smape=("sape", "mean"), mean_log_error=("le", "mean"))
         .reset_index())
    m["rmse"] = np.sqrt(m.pop("mse"))
    m["group"] = m["series_id"].map(lambda s: panel.series[s].group)
    order = _model_order(cfg)
    m = m.assign(_mo=m["model"].map(order), _wo=m["window"].map({w: i for i, w in enumerate(WINDOWS)}))
    m = m.sort_values(["series_id", "h", "_wo", "_mo"], kind="mergesort").drop(columns=["_mo", "_wo"])
    return m[METRIC_COLUMNS].reset_index(drop=True)


def group_metrics(metrics: pd.DataFrame, cfg: ForecastConfig) -> pd.DataFrame:
    g = (metrics.groupby(["group", "h", "model", "window"], sort=False)
         .agg(n_series=("series_id", "nunique"), n_points=("n", "sum"), mase_mean=("mase", "mean"))
         .reset_index())
    order = _model_order(cfg)
    g = g.assign(_mo=g["model"].map(order), _wo=g["window"].map({w: i for i, w in enumerate(WINDOWS)}))
    return (g.sort_values(["group", "h", "_wo", "_mo"], kind="mergesort").drop(columns=["_mo", "_wo"])
            .reset_index(drop=True))


# ---------------------------------------------------------------------------
# Model selection (§9.5)
# ---------------------------------------------------------------------------

def _select(sel_stats: dict[str, tuple[int, float]], cfg: ForecastConfig) -> str:
    """Lowest mean selection MASE among candidates with >= min_selection_points; ties by tie_break_order."""
    qual = {m: mase for m, (n, mase) in sel_stats.items() if n >= cfg.min_selection_points}
    if not qual:
        return "ens"
    best = min(qual.values())
    tied = [m for m, v in qual.items() if v - best < TIE_TOL]
    return min(tied, key=cfg.tie_break_order.index)


def metric_lookup(metrics: pd.DataFrame) -> dict[tuple, tuple[int, float]]:
    return {(r.series_id, int(r.h), r.model, r.window): (int(r.n), float(r.mase))
            for r in metrics.itertuples(index=False)}


def select_models(metrics: pd.DataFrame, panel: Panel, cfg: ForecastConfig) -> dict[tuple[str, int], str]:
    M = metric_lookup(metrics)
    selected = {}
    for sid in panel.eligible_sids():
        for h in cfg.horizons:
            stats = {m: M[(sid, h, m, "selection")] for m in cfg.candidates if (sid, h, m, "selection") in M}
            selected[(sid, h)] = _select(stats, cfg)
    return selected


# ---------------------------------------------------------------------------
# Online rolling-window split-conformal intervals in log space (§9.6, rev. 3)
# ---------------------------------------------------------------------------

class ResidualPools:
    """Residuals e = log1p(actual) - log1p(pred) of the selected model per (series, h), ordered by target month."""

    def __init__(self, preds: pd.DataFrame, selected: dict[tuple[str, int], str], panel: Panel,
                 cfg: ForecastConfig):
        self.cfg = cfg
        self.panel = panel
        is_sel = np.array([selected.get((s, int(h))) == m
                           for s, h, m in zip(preds["series_id"], preds["h"], preds["model"])], dtype=bool)
        R = preds[is_sel].sort_values(["series_id", "h", "target_month"], kind="mergesort")
        # residuals computed once (one vectorised pass) and reused everywhere, so a value is bit-identical
        # wherever it appears (pools, test points)
        R = R.assign(e=np.log1p(R["actual"].to_numpy(float)) - np.log1p(R["pred"].to_numpy(float)))
        self.e_by_point = {(s, int(h), t): float(e)
                           for s, h, t, e in zip(R["series_id"], R["h"], R["target_month"], R["e"])}
        self.targets: dict[tuple[str, int], list[str]] = {}
        self.resid: dict[tuple[str, int], np.ndarray] = {}
        self.members: dict[tuple[str, int], list[str]] = {}
        for (sid, h), g in R.groupby(["series_id", "h"], sort=True):
            key = (sid, int(h))
            t = g["target_month"].tolist()
            if len(set(t)) != len(t):
                raise SbaiError(f"{sid} h={h}: duplicate target months among the selected model's residuals")
            self.targets[key] = t
            self.resid[key] = g["e"].to_numpy(float)
            self.members.setdefault((panel.series[sid].group, int(h)), []).append(sid)

    def recent(self, sid: str, h: int, T: str) -> tuple[np.ndarray, list[str]]:
        """The most recent conformal_window residuals of (sid, h) whose target_month <= T."""
        t = self.targets.get((sid, h), [])
        idx = bisect_right(t, T)
        lo = max(0, idx - self.cfg.conformal_window)
        return self.resid.get((sid, h), np.array([]))[lo:idx], t[lo:idx]

    def interval(self, sid: str, h: int, T: str) -> dict:
        """Interval issued at origin T: own pool if >= min residuals, else the group pool, else none."""
        e, t = self.recent(sid, h, T)
        if len(e) >= self.cfg.min_resid:
            q = np.quantile(e, list(self.cfg.q_levels))
            return {"q_lo": float(q[0]), "q_hi": float(q[1]), "basis": "own", "n_resid": len(e),
                    "pool_n_series": 1, "pool_max_per_series": len(e), "pool_max_target_month": max(t)}
        parts = [self.recent(sj, h, T) for sj in self.members.get((self.panel.series[sid].group, h), [])]
        parts = [p for p in parts if len(p[0])]
        n = sum(len(p[0]) for p in parts)
        meta = {"n_resid": n, "pool_n_series": len(parts),
                "pool_max_per_series": max((len(p[0]) for p in parts), default=0),
                "pool_max_target_month": max((max(p[1]) for p in parts), default="")}
        if n >= self.cfg.min_resid:
            q = np.quantile(np.concatenate([p[0] for p in parts]), list(self.cfg.q_levels))
            return {"q_lo": float(q[0]), "q_hi": float(q[1]), "basis": "group", **meta}
        return {"q_lo": math.nan, "q_hi": math.nan, "basis": "none", **meta}


def select_and_calibrate(preds: pd.DataFrame, metrics: pd.DataFrame, panel: Panel,
                         cfg: ForecastConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    """model_selection.csv rows and the per-test-point online intervals (backtest_intervals.csv)."""
    M = metric_lookup(metrics)
    selected = select_models(metrics, panel, cfg)
    pools = ResidualPools(preds, selected, panel, cfg)
    end_month = panel.end_month

    is_sel = np.array([selected.get((s, int(h))) == m
                       for s, h, m in zip(preds["series_id"], preds["h"], preds["model"])], dtype=bool)
    test = preds[is_sel & (preds["window"] == "test").to_numpy()]
    test = test.sort_values(["series_id", "h", "origin"], kind="mergesort")
    rows = []
    for r in test.itertuples(index=False):
        iv = pools.interval(r.series_id, int(r.h), r.origin)   # issued at the test point's own origin
        e = pools.e_by_point[(r.series_id, int(r.h), r.target_month)]
        covered = bool(iv["q_lo"] <= e <= iv["q_hi"]) if iv["basis"] != "none" else False
        rows.append({"series_id": r.series_id, "origin": r.origin, "h": int(r.h), "target_month": r.target_month,
                     "model": r.model, "pred": r.pred, "actual": r.actual, "e": e, **iv, "covered": covered})
    intervals = pd.DataFrame(rows, columns=INTERVAL_COLUMNS)
    by_key = {k: g for k, g in intervals.groupby(["series_id", "h"])}

    out = []
    for sid in panel.eligible_sids():
        for h in cfg.horizons:
            m_sel = selected[(sid, h)]
            n_sel, sel_mase = M.get((sid, h, m_sel, "selection"), (0, math.nan))
            n_test, test_sel = M.get((sid, h, m_sel, "test"), (0, math.nan))
            test_naive = M.get((sid, h, "naive", "test"), (0, math.nan))[1]
            test_ma3 = M.get((sid, h, "ma3", "test"), (0, math.nan))[1]
            skill = (1.0 - test_sel / test_naive
                     if math.isfinite(test_sel) and math.isfinite(test_naive) and test_naive > 0 else math.nan)
            prod = pools.interval(sid, h, end_month)
            g = by_key.get((sid, h))
            if g is not None and len(g):
                cov = float(g["covered"].mean())
                with_iv = g[g["basis"] != "none"]
                diag = {"n_test_basis_own": int((g["basis"] == "own").sum()),
                        "n_test_basis_group": int((g["basis"] == "group").sum()),
                        "n_test_no_interval": int((g["basis"] == "none").sum()),
                        "q_lo_test_mean": float(with_iv["q_lo"].mean()) if len(with_iv) else math.nan,
                        "q_hi_test_mean": float(with_iv["q_hi"].mean()) if len(with_iv) else math.nan}
            else:
                cov = math.nan
                diag = {"n_test_basis_own": 0, "n_test_basis_group": 0, "n_test_no_interval": 0,
                        "q_lo_test_mean": math.nan, "q_hi_test_mean": math.nan}
            out.append({"series_id": sid, "h": h, "selected_model": m_sel, "sel_mase": sel_mase,
                        "test_mase_selected": test_sel, "test_mase_naive": test_naive, "test_mase_ma3": test_ma3,
                        "skill_vs_naive": skill, "test_coverage": cov, "q_lo": prod["q_lo"], "q_hi": prod["q_hi"],
                        "basis_prod": prod["basis"], "n_resid_prod": prod["n_resid"],
                        "n_selection_points": n_sel, "n_test_points": n_test, **diag})
    return pd.DataFrame(out, columns=SELECTION_COLUMNS), intervals


# ---------------------------------------------------------------------------
# Summary (logged; also returned for the CLI)
# ---------------------------------------------------------------------------

def summarize(preds: pd.DataFrame, sel: pd.DataFrame, intervals: pd.DataFrame, panel: Panel) -> dict:
    s = sel.copy()
    s["group"] = s["series_id"].map(lambda x: panel.series[x].group)
    by_gh = (s.groupby(["group", "h"])[["test_mase_selected", "test_mase_naive", "test_mase_ma3", "skill_vs_naive",
                                        "test_coverage"]].mean().reset_index())
    iv = intervals.assign(group=intervals["series_id"].map(lambda x: panel.series[x].group))
    cov_points = iv.groupby("h")["covered"].agg(["mean", "size"])
    cov_group = iv.groupby(["group", "h"])["covered"].mean().unstack()
    ets_rows = preds[preds["model"] == "ets"]
    fallback_reasons = Counter(f for f in ets_rows["flags"] if f)
    return {"by_group_h": by_gh, "coverage_points_by_h": cov_points, "coverage_by_group_h": cov_group,
            "selected_frequency": Counter(sel["selected_model"]),
            "test_interval_basis": dict(Counter(intervals["basis"])),
            "ets_fallbacks": int(sum(fallback_reasons.values())), "ets_points": int(len(ets_rows)),
            "ets_fallback_reasons": dict(fallback_reasons)}


def run_backtest(settings: Settings) -> dict:
    t0 = time.perf_counter()
    cfg = forecast_config(settings)
    inputs = verify_inputs(settings, "backtest", [settings.path("processed") / "monthly_panel.csv"],
                           config=config_files(settings))
    panel = load_panel(settings)
    preds, info = backtest_predictions(settings, panel, cfg)
    metrics = compute_metrics(preds, panel, cfg)
    gmetrics = group_metrics(metrics, cfg)
    sel, intervals = select_and_calibrate(preds, metrics, panel, cfg)
    out = settings.path("outputs")
    write_csv(preds, out / "backtest_predictions.csv")
    write_csv(metrics, out / "backtest_metrics.csv")
    write_csv(gmetrics, out / "backtest_metrics_group.csv")
    write_csv(sel, out / "model_selection.csv")
    write_csv(intervals, out / "backtest_intervals.csv")
    write_step_meta(settings, "backtest", inputs, file_hashes(settings, [
        out / f for f in ("backtest_predictions.csv", "backtest_metrics.csv", "backtest_metrics_group.csv",
                          "model_selection.csv", "backtest_intervals.csv")]))
    summ = summarize(preds, sel, intervals, panel)
    runtime = time.perf_counter() - t0
    log.info("backtest: origins %s..%s (%d), S = %s (selection: target <= S; test: origin >= S; excluded: "
             "origin < S < target), rows per window %s, %d prediction rows, %d LightGBM fits, runtime %.1f s",
             info["origins"][0], info["origins"][1], info["n_origins"], info["selection_end"], info["window_rows"],
             len(preds), info["n_lgbm_fits"], runtime)
    log.info("ETS fallbacks: %d of %d backtest points %s", summ["ets_fallbacks"], summ["ets_points"],
             summ["ets_fallback_reasons"])
    log.info("selected-model frequency (series x h): %s", dict(summ["selected_frequency"]))
    log.info("online test intervals by basis: %s; production basis: %s", summ["test_interval_basis"],
             dict(Counter(sel["basis_prod"])))
    for r in summ["by_group_h"].itertuples(index=False):
        log.info("test MASE %-8s h=%d: selected %.3f | naive %.3f | ma3 %.3f | skill %.3f | coverage %.3f",
                 r.group, r.h, r.test_mase_selected, r.test_mase_naive, r.test_mase_ma3, r.skill_vs_naive,
                 r.test_coverage)
    for h, r in summ["coverage_points_by_h"].iterrows():
        log.info("test interval coverage h=%d: %.3f over %d points", h, r["mean"], r["size"])
    return {**info, "runtime_s": runtime, "n_rows": len(preds), "summary": summ}

