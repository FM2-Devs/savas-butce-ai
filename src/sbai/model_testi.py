"""SPEC §9.4–9.5 (rev. 6) — rolling-origin backtest over the last 12 months and model comparison.

All candidate models are run on all eligible series for the origins T = end_month - test_window_months ..
end_month - 1 and every horizon h with T + h <= end_month; each forecast uses only data <= T (LightGBM is trained on
rows with t + h <= T). There is no per-series model selection and there are no prediction intervals: the backtest
only COMPARES the models. The final forecast always uses `forecast.final_model` (LightGBM).

`python -I -m sbai backtest` writes outputs/model_testi_tahminleri.csv, model_testi_hatalari.csv and model_karsilastirmasi.csv.
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass

import numpy as np
import pandas as pd

from sbai.ayarlar import Settings
from sbai.model_girdileri import Panel, all_categories, feature_table, load_panel
from sbai.tahmin_modelleri import CANDIDATES, candidate_forecasts, lgbm_forecasts
from sbai.yardimci import (SbaiError, config_files, file_hashes, log, month_add, month_diff, month_range,
                        verify_inputs, write_csv, write_step_meta)

PRED_COLUMNS = ["series_id", "origin", "h", "target_month", "model", "pred", "actual", "scale", "flags"]
METRIC_COLUMNS = ["series_id", "group", "h", "model", "n", "mae", "rmse", "mase", "smape", "mean_log_error"]
COMPARISON_COLUMNS = ["scope", "key", "model", "n_points", "n_cells", "mase_mean", "mase_median", "wins",
                      "win_share", "beats_naive_share", "rank"]
SCOPES = ("overall", "horizon", "group", "category")
TIE_TOL = 1e-12


@dataclass(frozen=True)
class ForecastConfig:
    horizons: list[int]
    report_windows: list[int]
    min_history: int
    candidates: list[str]      # also the tie-break order of the comparison (simpler model first)
    final_model: str
    test_window: int
    lgbm_params: dict


def forecast_config(settings: Settings) -> ForecastConfig:
    fc = settings.cfg["forecast"]
    try:
        horizons = [int(h) for h in fc["horizons"]]
        cfg = ForecastConfig(
            horizons=horizons, report_windows=[int(w) for w in fc["report_windows"]],
            min_history=int(fc["min_history_months"]), candidates=list(fc["candidates"]),
            final_model=str(fc["final_model"]), test_window=int(fc["test_window_months"]),
            lgbm_params=dict(fc["lgbm"]))
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise SbaiError(f"Config: invalid forecast section: {exc}") from exc
    if horizons != list(range(1, max(horizons) + 1)):
        raise SbaiError(f"Config: forecast.horizons must be 1..H, got {horizons}")
    unknown = set(cfg.candidates) - set(CANDIDATES)
    if unknown or len(set(cfg.candidates)) != len(cfg.candidates):
        raise SbaiError(f"Config: forecast.candidates has unknown or duplicate models {sorted(unknown)}")
    if "naive" not in cfg.candidates:
        raise SbaiError("Config: forecast.candidates must contain 'naive' (the comparison baseline)")
    if cfg.final_model != "lgbm" or cfg.final_model not in cfg.candidates:
        raise SbaiError(f"Config: forecast.final_model must be 'lgbm' (and one of the candidates), "
                        f"got {cfg.final_model!r}")
    if any(w < 1 or w > max(horizons) for w in cfg.report_windows):
        raise SbaiError(f"Config: forecast.report_windows {cfg.report_windows} must lie in 1..{max(horizons)}")
    if cfg.test_window < 1:
        raise SbaiError("Config: forecast.test_window_months must be >= 1")
    return cfg


def mase_scale(y_hist: np.ndarray) -> float:
    """Mean |y_t - y_{t-1}| over the months <= origin; 1.0 if that is 0."""
    d = np.abs(np.diff(y_hist))
    sc = float(np.mean(d)) if len(d) else 0.0
    return sc if sc > 0 else 1.0


def origins_for(cfg: ForecastConfig, end_month: str) -> list[str]:
    """Backtest origins: the last `test_window_months` months before end_month (T = end - 12 .. end - 1)."""
    return month_range(month_add(end_month, -cfg.test_window), month_add(end_month, -1))


# ---------------------------------------------------------------------------
# Backtest predictions
# ---------------------------------------------------------------------------

def backtest_predictions(panel: Panel, cfg: ForecastConfig, categories: list[str]) -> tuple[pd.DataFrame, dict]:
    end_month = panel.end_month
    origins = origins_for(cfg, end_month)
    ft = {h: feature_table(panel, h, categories) for h in cfg.horizons}
    rows = []
    n_fits = 0
    for T in origins:
        hs = [h for h in cfg.horizons if month_add(T, h) <= end_month]
        active = [sid for sid in panel.eligible_sids()
                  if month_diff(T, panel.series[sid].start) + 1 >= cfg.min_history]
        if not hs or not active:
            continue
        lg = {h: lgbm_forecasts(ft[h], T, active, cfg.lgbm_params) for h in hs}   # trained on rows t + h <= T
        n_fits += len(hs)
        for sid in active:
            s = panel.series[sid]
            cands = candidate_forecasts(s, T, hs, {h: lg[h][sid] for h in hs})
            scale = mase_scale(s.hist(T))
            for h in hs:
                tm = month_add(T, h)
                actual = s.value(tm)
                for model in cfg.candidates:
                    pred, flags = cands[h][model]
                    rows.append((sid, T, h, tm, model, pred, actual, scale, flags))
        log.info("backtest origin %s: %d series, horizons %s", T, len(active), hs)
    preds = pd.DataFrame(rows, columns=PRED_COLUMNS)
    if preds.empty:
        raise SbaiError("Backtest: no predictions (panel too short?)")
    if preds.duplicated(["series_id", "origin", "h", "model"]).any():
        raise SbaiError("Backtest: duplicate (series, origin, h, model) rows")
    if preds[["pred", "actual", "scale"]].isna().any().any():
        raise SbaiError("Backtest: missing prediction/actual/scale values")
    info = {"origins": [origins[0], origins[-1]], "n_origins": len(origins), "end_month": end_month,
            "n_lgbm_fits": n_fits}
    return preds, info


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def _model_order(cfg: ForecastConfig) -> dict[str, int]:
    return {m: i for i, m in enumerate(cfg.candidates)}


def compute_metrics(preds: pd.DataFrame, panel: Panel, cfg: ForecastConfig) -> pd.DataFrame:
    """Metrics per (series, h, model) over all backtest points (= the last 12 months)."""
    df = preds.copy()
    err = df["actual"] - df["pred"]
    df["ae"] = err.abs()
    df["se"] = err ** 2
    df["ase"] = df["ae"] / df["scale"]
    denom = df["actual"].abs() + df["pred"].abs()
    df["sape"] = np.where(denom == 0, 0.0, 2.0 * df["ae"] / denom.where(denom != 0, 1.0))
    df["le"] = np.log1p(df["actual"]) - np.log1p(df["pred"])
    m = (df.groupby(["series_id", "h", "model"], sort=False)
         .agg(n=("ae", "size"), mae=("ae", "mean"), mse=("se", "mean"), mase=("ase", "mean"),
              smape=("sape", "mean"), mean_log_error=("le", "mean"))
         .reset_index())
    m["rmse"] = np.sqrt(m.pop("mse"))
    m["group"] = m["series_id"].map(lambda s: panel.series[s].group)
    m = m.assign(_mo=m["model"].map(_model_order(cfg)))
    m = m.sort_values(["series_id", "h", "_mo"], kind="mergesort").drop(columns=["_mo"])
    return m[METRIC_COLUMNS].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Model comparison
# ---------------------------------------------------------------------------

def cell_winners(metrics: pd.DataFrame, cfg: ForecastConfig) -> dict[tuple[str, int], str]:
    """Winner of each cell (series, h): lowest MASE; ties (within TIE_TOL) -> the simpler model (candidate order)."""
    out = {}
    for (sid, h), g in metrics.groupby(["series_id", "h"], sort=True):
        best = float(g["mase"].min())
        tied = [m for m, v in zip(g["model"], g["mase"]) if float(v) - best < TIE_TOL]
        out[(sid, int(h))] = min(tied, key=cfg.candidates.index)
    return out


def model_comparison(metrics: pd.DataFrame, cfg: ForecastConfig) -> pd.DataFrame:
    """One row per (scope, key, model): mean/median MASE over the cells (series, h), wins, beats-naive share, rank."""
    winners = cell_winners(metrics, cfg)
    m = metrics.copy()
    m["h"] = m["h"].astype(int)
    m["category"] = m["series_id"].str.split(":").str[2]
    m["win"] = [winners[(s, h)] == mod for s, h, mod in zip(m["series_id"], m["h"], m["model"])]
    naive = m[m["model"] == "naive"].set_index(["series_id", "h"])["mase"]
    m["beats_naive"] = m["mase"].to_numpy(float) < naive.loc[list(zip(m["series_id"], m["h"]))].to_numpy(float)
    order = _model_order(cfg)
    keys = {"overall": None, "horizon": "h", "group": "group", "category": "category"}
    frames = []
    for scope in SCOPES:
        col = keys[scope]
        parts = [("all", m)] if col is None else [(str(k), g) for k, g in m.groupby(col, sort=True)]
        for key, g in parts:
            rows = []
            n_cells = g[["series_id", "h"]].drop_duplicates().shape[0]
            for model, gm in g.groupby("model", sort=False):
                wins = int(gm["win"].sum())
                rows.append({"scope": scope, "key": key, "model": model, "n_points": int(gm["n"].sum()),
                             "n_cells": int(len(gm)), "mase_mean": float(gm["mase"].mean()),
                             "mase_median": float(gm["mase"].median()), "wins": wins,
                             "win_share": wins / n_cells if n_cells else float("nan"),
                             "beats_naive_share": (float(gm["beats_naive"].mean()) if model != "naive"
                                                   else float("nan"))})
            t = pd.DataFrame(rows)
            t = t.assign(_mo=t["model"].map(order)).sort_values(["mase_mean", "_mo"], kind="mergesort")
            t["rank"] = np.arange(1, len(t) + 1)
            frames.append(t.drop(columns="_mo"))
    out = pd.concat(frames, ignore_index=True)
    return out[COMPARISON_COLUMNS]


def run_backtest(settings: Settings) -> dict:
    t0 = time.perf_counter()
    cfg = forecast_config(settings)
    inputs = verify_inputs(settings, "backtest", [settings.path("processed") / "aylik_kayip_paneli.csv"],
                           config=config_files(settings))
    panel = load_panel(settings)
    preds, info = backtest_predictions(panel, cfg, all_categories(settings))
    metrics = compute_metrics(preds, panel, cfg)
    comp = model_comparison(metrics, cfg)
    out = settings.path("outputs")
    files = ("model_testi_tahminleri.csv", "model_testi_hatalari.csv", "model_karsilastirmasi.csv")
    write_csv(preds, out / files[0])
    write_csv(metrics, out / files[1])
    write_csv(comp, out / files[2])
    write_step_meta(settings, "backtest", inputs, file_hashes(settings, [out / f for f in files]))
    runtime = time.perf_counter() - t0
    ets_rows = preds[preds["model"] == "ets"]
    ets_fb = Counter(f for f in ets_rows["flags"] if f)
    log.info("backtest: origins %s..%s (%d, the last %d months), %d prediction rows, %d LightGBM fits, runtime %.1f s",
             info["origins"][0], info["origins"][1], info["n_origins"], cfg.test_window, len(preds),
             info["n_lgbm_fits"], runtime)
    log.info("ETS fallbacks: %d of %d backtest points %s", sum(ets_fb.values()), len(ets_rows), dict(ets_fb))
    log.info("model comparison (overall, %d cells = series x h): rank model mase_mean mase_median wins beats_naive",
             int(comp.loc[comp["scope"] == "overall", "n_cells"].max()))
    for r in comp[comp["scope"] == "overall"].itertuples(index=False):
        log.info("  %d. %-8s %.3f  %.3f  %3d  %s", r.rank, r.model, r.mase_mean, r.mase_median, r.wins,
                 "—" if r.model == "naive" else f"{r.beats_naive_share:.1%}")
    return {**info, "runtime_s": runtime, "n_rows": len(preds), "comparison": comp}
