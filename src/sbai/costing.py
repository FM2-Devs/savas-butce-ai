"""SPEC §10 — costing: forecast units -> money (USD millions) with the documented unit costs.

Writes outputs/enemy_spending_forecast.csv, outputs/own_loss_forecast.csv, outputs/backtest_value.csv and
outputs/backtest_value_summary.csv (MAPE per h and window). Unpriced categories get NaN money and are excluded
from every money total (flagged).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from sbai.backtest import WINDOWS, forecast_config, selection_end_for, window_of
from sbai.config import Settings
from sbai.utils import SbaiError, log, write_csv

UNIT_COST_COLUMNS = ["category", "unit_cost_usd_m", "priced", "applies_to", "source_title", "source_url",
                     "source_date", "derivation", "notes"]
VALUE_COLUMNS = ["source", "side", "window", "category", "series_id", "units_p10", "units_p50", "units_p90",
                 "unit_cost_usd_m", "value_p10", "value_p50", "value_p90", "value_p50_low", "value_p50_high",
                 "priced", "eligible", "flags"]
BACKTEST_VALUE_COLUMNS = ["origin", "h", "target_month", "window", "n_series", "actual_usd_m", "pred_selected_usd_m",
                          "pred_naive_usd_m", "ape_selected", "ape_naive"]
TOTAL = "TOTAL"


def load_unit_costs(settings: Settings) -> pd.DataFrame:
    path = settings.path("unit_costs")
    if not path.is_file():
        raise SbaiError(f"unit cost file not found: {path}")
    uc = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [c for c in UNIT_COST_COLUMNS if c not in uc.columns]
    if missing:
        raise SbaiError(f"{path}: missing columns {missing}")
    if uc["category"].duplicated().any():
        raise SbaiError(f"{path}: duplicate categories {uc.loc[uc['category'].duplicated(), 'category'].tolist()}")
    priced = uc["priced"].str.strip().str.lower().map({"true": True, "false": False})
    if priced.isna().any():
        raise SbaiError(f"{path}: 'priced' must be true/false")
    costs = []
    for cat, p, raw in zip(uc["category"], priced, uc["unit_cost_usd_m"].str.strip()):
        if p:
            try:
                v = float(raw)
            except ValueError as exc:
                raise SbaiError(f"{path}: priced category {cat!r} has no numeric unit cost ({raw!r})") from exc
            if not math.isfinite(v) or v <= 0:
                raise SbaiError(f"{path}: priced category {cat!r} has an invalid unit cost {v}")
            costs.append(v)
        else:
            if raw:
                raise SbaiError(f"{path}: unpriced category {cat!r} must not have a unit cost ({raw!r})")
            costs.append(math.nan)
    out = uc.copy()
    out["priced"] = priced.astype(bool)
    out["unit_cost_usd_m"] = costs
    out["sides"] = out["applies_to"].map(lambda s: {x.strip() for x in s.split(";") if x.strip()})
    return out.set_index("category")


def unit_cost(uc: pd.DataFrame, category: str, side: str) -> tuple[float, bool]:
    if category not in uc.index:
        raise SbaiError(f"unit_costs.csv has no row for category {category!r}")
    r = uc.loc[category]
    if bool(r["priced"]) and side not in r["sides"]:
        raise SbaiError(f"unit_costs.csv: category {category!r} is priced but does not apply to side {side!r} "
                        f"(applies_to={r['applies_to']!r})")
    return float(r["unit_cost_usd_m"]), bool(r["priced"])


def load_windows(settings: Settings) -> pd.DataFrame:
    p = settings.path("outputs") / "forecasts_windows.csv"
    if not p.is_file():
        raise SbaiError(f"{p} not found. Run `python -I -m sbai forecast` first.")
    w = pd.read_csv(p, dtype={"series_id": str, "origin": str}, keep_default_na=False, na_values=[""])
    w["eligible"] = w["eligible"].astype(str).str.lower().map({"true": True, "false": False})
    if w["eligible"].isna().any():
        raise SbaiError(f"{p}: invalid 'eligible' values")
    return w


def load_monthly_forecasts(settings: Settings) -> pd.DataFrame:
    p = settings.path("outputs") / "forecasts_monthly.csv"
    if not p.is_file():
        raise SbaiError(f"{p} not found. Run `python -I -m sbai forecast` first.")
    return pd.read_csv(p, dtype={"series_id": str, "origin": str, "target_month": str}, keep_default_na=False,
                       na_values=[""])


def value_table(windows: pd.DataFrame, uc: pd.DataFrame, multipliers: tuple[float, float],
                selectors: list[tuple[str, str]]) -> pd.DataFrame:
    """Money rows for the window forecasts of the given (source, side) pairs, plus one TOTAL row per (source, W)."""
    lo_m, hi_m = multipliers
    rows = []
    for source, side in selectors:
        sub = windows[(windows["source"] == source) & (windows["side"] == side)]
        if sub.empty:
            raise SbaiError(f"forecasts_windows.csv has no rows for {source}:{side}")
        for W, g in sub.groupby("window", sort=True):
            cat_rows = []
            for r in g.sort_values("category").itertuples(index=False):
                cost, priced = unit_cost(uc, r.category, side)
                v = {q: (getattr(r, f"units_{q}") * cost if priced else math.nan) for q in ("p10", "p50", "p90")}
                flags = [] if priced else ["unpriced"]
                if priced and not r.eligible:
                    flags.append("insufficient_history")
                cat_rows.append({"source": source, "side": side, "window": int(W), "category": r.category,
                                 "series_id": r.series_id, "units_p10": r.units_p10, "units_p50": r.units_p50,
                                 "units_p90": r.units_p90, "unit_cost_usd_m": cost,
                                 "value_p10": v["p10"], "value_p50": v["p50"], "value_p90": v["p90"],
                                 "value_p50_low": v["p50"] * lo_m, "value_p50_high": v["p50"] * hi_m,
                                 "priced": priced, "eligible": bool(r.eligible), "flags": ";".join(flags)})
            priced_rows = [c for c in cat_rows if c["priced"]]
            unpriced = [c["category"] for c in cat_rows if not c["priced"]]
            tot = {k: float(np.sum([c[k] for c in priced_rows])) if priced_rows else math.nan   # NaN propagates
                   for k in ("value_p10", "value_p50", "value_p90", "value_p50_low", "value_p50_high")}
            tflags = ["sum_of_priced_rows", "comonotone_sum"]
            if unpriced:
                tflags.append("excludes_unpriced=" + "|".join(unpriced))
            cat_rows.append({"source": source, "side": side, "window": int(W), "category": TOTAL,
                             "series_id": f"{source}:{side}:{TOTAL}", "units_p10": math.nan, "units_p50": math.nan,
                             "units_p90": math.nan, "unit_cost_usd_m": math.nan, **tot, "priced": True,
                             "eligible": all(c["eligible"] for c in priced_rows), "flags": ";".join(tflags)})
            rows.extend(cat_rows)
    return pd.DataFrame(rows, columns=VALUE_COLUMNS)


def backtest_value(settings: Settings, uc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monetised GS (enemy) total per backtest (origin, h): selected models vs naive."""
    out = settings.path("outputs")
    pp, sp = out / "backtest_predictions.csv", out / "model_selection.csv"
    for p in (pp, sp):
        if not p.is_file():
            raise SbaiError(f"{p} not found. Run `python -I -m sbai backtest` first.")
    preds = pd.read_csv(pp, dtype={"origin": str, "target_month": str}, keep_default_na=False, na_values=[""])
    sel = pd.read_csv(sp, keep_default_na=False, na_values=[""])
    chosen = {(r.series_id, int(r.h)): r.selected_model for r in sel.itertuples(index=False)}
    panel = pd.read_csv(settings.path("processed") / "monthly_panel.csv", dtype={"month": str})
    gs_sids = sorted(s for s in panel["series_id"].unique() if s.startswith("gs:RU:"))
    priced = {}
    for sid in gs_sids:
        cost, is_priced = unit_cost(uc, sid.split(":")[2], "RU")
        if is_priced:
            priced[sid] = cost
    cfg = forecast_config(settings)
    S = selection_end_for(cfg, panel["month"].max())
    g = preds[preds["series_id"].isin(priced)]
    rows = []
    for (origin, h), gg in g.groupby(["origin", "h"], sort=True):
        h = int(h)
        have = set(gg["series_id"])
        if have != set(priced):
            continue   # not all priced gs:RU series have a prediction at this (origin, h)
        naive = gg[gg["model"] == "naive"].set_index("series_id")
        sel_pred = {sid: gg[(gg["series_id"] == sid) & (gg["model"] == chosen[(sid, h)])] for sid in priced}
        if any(len(v) != 1 for v in sel_pred.values()) or len(naive) != len(priced):
            raise SbaiError(f"backtest_value: inconsistent predictions at origin {origin} h={h}")
        actual = sum(float(naive.loc[sid, "actual"]) * c for sid, c in priced.items())
        p_sel = sum(float(sel_pred[sid]["pred"].iat[0]) * c for sid, c in priced.items())
        p_naive = sum(float(naive.loc[sid, "pred"]) * c for sid, c in priced.items())
        tm = gg["target_month"].iat[0]
        rows.append({"origin": origin, "h": h, "target_month": tm,
                     "window": window_of(origin, tm, S), "n_series": len(priced),
                     "actual_usd_m": actual, "pred_selected_usd_m": p_sel, "pred_naive_usd_m": p_naive,
                     "ape_selected": abs(p_sel - actual) / actual if actual > 0 else math.nan,
                     "ape_naive": abs(p_naive - actual) / actual if actual > 0 else math.nan})
    bv = pd.DataFrame(rows, columns=BACKTEST_VALUE_COLUMNS)
    if bv.empty:
        raise SbaiError("backtest_value: no backtest (origin, h) has predictions for all priced gs:RU series")
    # SPEC §18.1: 'excluded' points (origin < S < target) stay in backtest_value.csv but not in the summary
    summ = (bv[bv["window"].isin(WINDOWS)].groupby(["window", "h"], sort=True)
            .agg(n_points=("ape_selected", "size"), mape_selected=("ape_selected", "mean"),
                 mape_naive=("ape_naive", "mean")).reset_index())
    summ = (summ.assign(_w=summ["window"].map({"test": 0, "selection": 1}))
            .sort_values(["_w", "h"], kind="mergesort").drop(columns="_w").reset_index(drop=True))
    return bv, summ


def run_costing(settings: Settings) -> dict:
    uc = load_unit_costs(settings)
    windows = load_windows(settings)
    mult = tuple(float(x) for x in settings.cfg["costing"]["sensitivity_multipliers"])
    if len(mult) != 2:
        raise SbaiError("Config: costing.sensitivity_multipliers must have two values (low, high)")
    enemy, own = settings.cfg["project"]["enemy_side"], settings.cfg["project"]["own_side"]
    enemy_tab = value_table(windows, uc, mult, [("gs", enemy), ("oryx", enemy)])
    own_tab = value_table(windows, uc, mult, [("oryx", own)])
    bv, bv_summary = backtest_value(settings, uc)
    out = settings.path("outputs")
    write_csv(enemy_tab, out / "enemy_spending_forecast.csv")
    write_csv(own_tab, out / "own_loss_forecast.csv")
    write_csv(bv, out / "backtest_value.csv")
    write_csv(bv_summary, out / "backtest_value_summary.csv")
    for r in enemy_tab[enemy_tab["category"] == TOTAL].itertuples(index=False):
        log.info("enemy value %s W=%d: P50 %.1f USD m [P10 %.1f, P90 %.1f]", r.source, r.window, r.value_p50,
                 r.value_p10, r.value_p90)
    for r in bv_summary[bv_summary["window"] == "test"].itertuples(index=False):
        log.info("backtest value MAPE (test) h=%d: selected %.3f, naive %.3f (%d points)", r.h, r.mape_selected,
                 r.mape_naive, r.n_points)
    return {"enemy": enemy_tab, "own": own_tab, "backtest_value": bv, "backtest_value_summary": bv_summary}
