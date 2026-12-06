"""SPEC §9.6 (rev. 6) — final forecast from origin = end_month for h = 1..5 with ONE model for every series:
LightGBM (`forecast.final_model`, global direct model per horizon). Series with too short a history
(< min_history_months, not eligible) get the ma3 fallback (model "ma3_fallback", flag insufficient_history).

`python -I -m sbai forecast` reads data/processed/monthly_panel.csv and writes outputs/forecasts_monthly.csv and
outputs/forecasts_windows.csv.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from sbai.backtest import forecast_config
from sbai.config import Settings
from sbai.features import all_categories, feature_table, load_panel, ma3_at
from sbai.models import lgbm_forecasts
from sbai.utils import (SbaiError, config_files, file_hashes, log, month_add, verify_inputs, write_csv,
                        write_step_meta)

MONTHLY_COLUMNS = ["series_id", "source", "side", "category", "origin", "h", "target_month", "model", "units",
                   "eligible", "flags"]
WINDOW_COLUMNS = ["series_id", "source", "side", "category", "origin", "window", "units", "eligible"]


def run_forecast(settings: Settings) -> dict:
    cfg = forecast_config(settings)
    out = settings.path("outputs")
    inputs = verify_inputs(settings, "forecast", [settings.path("processed") / "monthly_panel.csv"],
                           config=config_files(settings))
    panel = load_panel(settings)
    origin = panel.end_month
    H = cfg.horizons
    eligible = panel.eligible_sids()
    cats = all_categories(settings)
    lg = {}
    for h in H:   # one global direct model per horizon, trained on rows with t + h <= origin
        lg[h] = lgbm_forecasts(feature_table(panel, h, cats), origin, eligible, cfg.lgbm_params) if eligible else {}

    rows = []
    for sid in panel.sids():
        s = panel.series[sid]
        base = {"series_id": sid, "source": s.source, "side": s.side, "category": s.category, "origin": origin,
                "eligible": s.eligible}
        if not s.eligible:
            units = ma3_at(s.hist(origin))
            for h in H:
                rows.append({**base, "h": h, "target_month": month_add(origin, h), "model": "ma3_fallback",
                             "units": units, "flags": "insufficient_history"})
            continue
        for h in H:
            rows.append({**base, "h": h, "target_month": month_add(origin, h), "model": cfg.final_model,
                         "units": lg[h][sid], "flags": ""})
    monthly = pd.DataFrame(rows, columns=MONTHLY_COLUMNS)
    if not np.all(np.isfinite(monthly["units"].to_numpy(float))) or (monthly["units"] < 0).any():
        raise SbaiError("forecast: invalid (non-finite or negative) forecast values")

    wrows = []
    for sid, g in monthly.groupby("series_id", sort=True):
        g = g.sort_values("h")
        for W in cfg.report_windows:
            sub = g[g["h"] <= W]
            if len(sub) != W:
                raise SbaiError(f"{sid}: window {W} needs horizons 1..{W}")
            wrows.append({"series_id": sid, "source": sub["source"].iat[0], "side": sub["side"].iat[0],
                          "category": sub["category"].iat[0], "origin": origin, "window": W,
                          "units": float(np.sum(sub["units"].to_numpy(float))),
                          "eligible": bool(sub["eligible"].iat[0])})
    windows = pd.DataFrame(wrows, columns=WINDOW_COLUMNS)

    write_csv(monthly, out / "forecasts_monthly.csv")
    write_csv(windows, out / "forecasts_windows.csv")
    write_step_meta(settings, "forecast", inputs,
                    file_hashes(settings, [out / "forecasts_monthly.csv", out / "forecasts_windows.csv"]))
    log.info("forecast: origin %s, %d series (%d eligible), horizons %s; models used: %s", origin,
             len(panel.sids()), len(eligible), H, dict(Counter(monthly["model"])))
    return {"origin": origin, "n_rows": len(monthly)}
