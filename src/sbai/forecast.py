"""SPEC §9.7 — final forecast from origin = end_month for h = 1..5, with production split-conformal intervals.

`python -I -m sbai forecast` reads data/processed/monthly_panel.csv and outputs/model_selection.csv (from
`backtest`) and writes outputs/forecasts_monthly.csv and outputs/forecasts_windows.csv.
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pandas as pd

from sbai.backtest import forecast_config
from sbai.config import Settings
from sbai.features import all_categories, feature_table, load_panel, ma3_at
from sbai.models import candidate_forecasts, lgbm_forecasts
from sbai.utils import (SbaiError, config_files, file_hashes, log, month_add, verify_inputs, write_csv,
                        write_step_meta)

MONTHLY_COLUMNS = ["series_id", "source", "side", "category", "origin", "h", "target_month", "model",
                   "p10", "p50", "p90", "eligible", "flags"]
WINDOW_COLUMNS = ["series_id", "source", "side", "category", "origin", "window", "units_p10", "units_p50",
                  "units_p90", "eligible"]


def _read_selection(settings: Settings, eligible: list[str], horizons: list[int], end_month: str) -> pd.DataFrame:
    out = settings.path("outputs")
    sel_path, pred_path = out / "model_selection.csv", out / "backtest_predictions.csv"
    for p in (sel_path, pred_path):
        if not p.is_file():
            raise SbaiError(f"{p} not found. Run `python -I -m sbai backtest` first.")
    last_target = pd.read_csv(pred_path, usecols=["target_month"], dtype={"target_month": str})["target_month"].max()
    if last_target != end_month:
        raise SbaiError(f"backtest outputs end at {last_target} but the panel ends at {end_month}: they are stale; "
                        f"re-run `python -I -m sbai backtest`")
    sel = pd.read_csv(sel_path, dtype={"series_id": str, "selected_model": str, "basis_prod": str},
                      keep_default_na=False, na_values=[""])
    if "basis_prod" not in sel.columns:
        raise SbaiError(f"{sel_path} has no basis_prod column (written by an older version); re-run backtest")
    keys = set(zip(sel["series_id"], sel["h"].astype(int)))
    want = {(s, h) for s in eligible for h in horizons}
    if keys != want or len(sel) != len(want):
        raise SbaiError("model_selection.csv does not cover exactly the eligible series x horizons of the panel; "
                        "re-run `python -I -m sbai backtest`")
    return sel.set_index(["series_id", "h"])


def run_forecast(settings: Settings) -> dict:
    cfg = forecast_config(settings)
    out = settings.path("outputs")
    inputs = verify_inputs(settings, "forecast", [settings.path("processed") / "monthly_panel.csv",
                                                  out / "model_selection.csv", out / "backtest_predictions.csv"],
                           config=config_files(settings))
    panel = load_panel(settings)
    origin = panel.end_month
    H = cfg.horizons
    eligible = panel.eligible_sids()
    sel = _read_selection(settings, eligible, H, origin)
    cats = all_categories(settings)
    ft = {h: feature_table(panel, h, cats) for h in H}
    lg = {h: lgbm_forecasts(ft[h], origin, eligible, cfg.lgbm_params) for h in H} if eligible else {}

    rows = []
    ets_fallbacks = Counter()
    for sid in panel.sids():
        s = panel.series[sid]
        base = {"series_id": sid, "source": s.source, "side": s.side, "category": s.category, "origin": origin,
                "eligible": s.eligible}
        if not s.eligible:
            p50 = ma3_at(s.hist(origin))
            for h in H:
                rows.append({**base, "h": h, "target_month": month_add(origin, h), "model": "ma3_fallback",
                             "p10": math.nan, "p50": p50, "p90": math.nan, "flags": "insufficient_history"})
            continue
        cands = candidate_forecasts(s, origin, H, {h: lg[h][sid] for h in H})
        for h in H:
            r = sel.loc[(sid, h)]
            model = r["selected_model"]
            if model not in cands[h]:
                raise SbaiError(f"model_selection.csv: unknown model {model!r} for {sid} h={h}")
            p50, flag = cands[h][model]
            flags = [flag] if flag else []
            if cands[h]["ets"][1]:
                ets_fallbacks[cands[h]["ets"][1]] += 1
            q_lo, q_hi = float(r["q_lo"]), float(r["q_hi"])
            if r["basis_prod"] in ("own", "group") and math.isfinite(q_lo) and math.isfinite(q_hi):
                p10 = max(0.0, float(np.expm1(np.log1p(p50) + q_lo)))
                p90 = float(np.expm1(np.log1p(p50) + q_hi))
                if r["basis_prod"] == "group":
                    flags.append("interval_group")
            elif r["basis_prod"] == "none":
                p10 = p90 = math.nan
                flags.append("no_interval")
            else:
                raise SbaiError(f"model_selection.csv: invalid interval for {sid} h={h} "
                                f"(basis {r['basis_prod']!r}, q {q_lo}, {q_hi})")
            rows.append({**base, "h": h, "target_month": month_add(origin, h), "model": model,
                         "p10": p10, "p50": p50, "p90": p90, "flags": ";".join(flags)})
    monthly = pd.DataFrame(rows, columns=MONTHLY_COLUMNS)

    wrows = []
    for sid, g in monthly.groupby("series_id", sort=True):
        g = g.sort_values("h")
        for W in cfg.report_windows:
            sub = g[g["h"] <= W]
            if len(sub) != W:
                raise SbaiError(f"{sid}: window {W} needs horizons 1..{W}")
            wrows.append({"series_id": sid, "source": sub["source"].iat[0], "side": sub["side"].iat[0],
                          "category": sub["category"].iat[0], "origin": origin, "window": W,
                          # comonotone sums; NaN propagates (no interval -> no window interval)
                          "units_p10": float(np.sum(sub["p10"].to_numpy(float))),
                          "units_p50": float(np.sum(sub["p50"].to_numpy(float))),
                          "units_p90": float(np.sum(sub["p90"].to_numpy(float))),
                          "eligible": bool(sub["eligible"].iat[0])})
    windows = pd.DataFrame(wrows, columns=WINDOW_COLUMNS)

    write_csv(monthly, out / "forecasts_monthly.csv")
    write_csv(windows, out / "forecasts_windows.csv")
    write_step_meta(settings, "forecast", inputs,
                    file_hashes(settings, [out / "forecasts_monthly.csv", out / "forecasts_windows.csv"]))
    log.info("forecast: origin %s, %d series (%d eligible), horizons %s; ETS fallbacks at the final origin: %s",
             origin, len(panel.sids()), len(eligible), H, dict(ets_fallbacks) or 0)
    log.info("final selected-model frequency: %s",
             dict(Counter(monthly.loc[monthly["eligible"], "model"])))
    return {"origin": origin, "n_rows": len(monthly), "ets_fallbacks": dict(ets_fallbacks)}
