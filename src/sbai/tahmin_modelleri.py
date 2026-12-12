"""SPEC §9.2–9.3 — forecast candidates: naive, ma3, snaive12, ets, lgbm (global direct model), ens.

All candidates for origin T use only the history y_{start..T} (and, for lgbm, training rows with t + h <= T).
"""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd

from sbai.model_girdileri import FEATURE_COLUMNS, Series, lgbm_training_rows, ma3_at
from sbai.yardimci import SbaiError, month_add

CANDIDATES = ("naive", "ma3", "snaive12", "ets", "lgbm", "ens")


def naive_forecast(y_hist: np.ndarray) -> float:
    return float(y_hist[-1])


def snaive12_forecast(s: Series, T: str, h: int, y_hist: np.ndarray) -> tuple[float, str]:
    """y_{T+h-12} if that month is >= the series start, else naive (flag snaive_fallback)."""
    m = month_add(T, h - 12)
    if m >= s.start:
        return s.value(m), ""
    return naive_forecast(y_hist), "snaive_fallback"


def ets_forecasts(y_hist: np.ndarray, horizons: list[int]) -> dict[int, tuple[float, str]]:
    """Damped additive-trend ETS on log1p(y); expm1 and clip at 0. Falls back to ma3 if the fit raises,
    the h-step result is non-finite, or it exceeds 10 x max(history)."""
    fallback = ma3_at(y_hist)
    cap = 10.0 * float(np.max(y_hist))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from statsmodels.tsa.holtwinters import ExponentialSmoothing
            fit = ExponentialSmoothing(np.log1p(y_hist.astype(float)), trend="add", damped_trend=True,
                                       seasonal=None, initialization_method="estimated").fit(optimized=True)
            fc = np.asarray(fit.forecast(max(horizons)), dtype=float)
    except Exception:  # SPEC: "if the fit raises" -> ma3
        return {h: (fallback, "ets_fallback:fit_error") for h in horizons}
    out = {}
    with np.errstate(over="ignore", invalid="ignore"):
        for h in horizons:
            v = float(np.expm1(fc[h - 1])) if h - 1 < len(fc) else math.nan
            if not math.isfinite(v):
                out[h] = (fallback, "ets_fallback:non_finite")
                continue
            v = max(v, 0.0)
            if v > cap:
                out[h] = (fallback, "ets_fallback:too_large")
            else:
                out[h] = (v, "")
    return out


def lgbm_forecasts(ft_h: pd.DataFrame, T: str, sids: list[str], params: dict) -> dict[str, float]:
    """Train the direct model for (origin T, horizon h) on rows with t + h <= T and predict y_{T+h} for sids."""
    import lightgbm

    tr = lgbm_training_rows(ft_h, T)
    if tr.empty:
        raise SbaiError(f"LightGBM: no training rows for origin {T}")
    z = np.log1p(tr["y_target"].to_numpy(float)) - np.log1p(tr["ma3"].to_numpy(float))
    model = lightgbm.LGBMRegressor(**params)
    model.fit(tr[FEATURE_COLUMNS], z)
    pr = ft_h[(ft_h["month"] == T) & ft_h["series_id"].isin(sids)]
    if sorted(pr["series_id"]) != sorted(sids):
        raise SbaiError(f"LightGBM: prediction rows missing at origin {T}")
    zhat = model.predict(pr[FEATURE_COLUMNS])
    yhat = np.clip(np.expm1(zhat + np.log1p(pr["ma3"].to_numpy(float))), 0.0, None)
    if not np.all(np.isfinite(yhat)):
        raise SbaiError(f"LightGBM: non-finite prediction at origin {T}")
    return dict(zip(pr["series_id"], (float(v) for v in yhat)))


def candidate_forecasts(s: Series, T: str, horizons: list[int], lgbm_pred: dict[int, float]
                        ) -> dict[int, dict[str, tuple[float, str]]]:
    """All candidates for series s at origin T: {h: {model: (pred, flags)}}."""
    y_hist = s.hist(T)
    naive = naive_forecast(y_hist)
    ma3 = ma3_at(y_hist)
    ets = ets_forecasts(y_hist, horizons)
    out = {}
    for h in horizons:
        sn, sn_flag = snaive12_forecast(s, T, h, y_hist)
        e, e_flag = ets[h]
        lg = lgbm_pred[h]
        out[h] = {"naive": (naive, ""), "ma3": (ma3, ""), "snaive12": (sn, sn_flag), "ets": (e, e_flag),
                  "lgbm": (lg, ""), "ens": ((e + lg + ma3) / 3.0, e_flag)}
        for m, (v, _) in out[h].items():
            if not math.isfinite(v) or v < 0:
                raise SbaiError(f"{s.sid} origin {T} h={h}: invalid {m} forecast {v}")
    return out
