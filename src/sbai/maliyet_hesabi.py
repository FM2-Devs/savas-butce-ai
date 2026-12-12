"""SPEC §10 — costing: forecast units -> money (USD millions) with the documented unit costs.

Writes outputs/rusya_kayip_degeri.csv, outputs/ukrayna_kayip_degeri.csv, outputs/model_testi_dolar_degeri.csv and
outputs/model_testi_dolar_ozeti.csv (MAPE per h: final model LightGBM vs naive). Unpriced categories get NaN money and are excluded
from every money total (flagged).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from sbai.model_testi import forecast_config
from sbai.ayarlar import Settings
from sbai.yardimci import SbaiError, log, read_forecasts, write_csv

UNIT_COST_COLUMNS = ["category", "unit_cost_usd_m", "priced", "applies_to", "source_title", "source_url",
                     "source_date", "derivation", "notes"]
VALUE_COLUMNS = ["source", "side", "window", "category", "series_id", "units", "unit_cost_usd_m", "value_usd_m",
                 "value_low_usd_m", "value_high_usd_m", "priced", "eligible", "flags"]
BACKTEST_VALUE_COLUMNS = ["origin", "h", "target_month", "n_series", "actual_usd_m", "pred_lgbm_usd_m",
                          "pred_naive_usd_m", "ape_lgbm", "ape_naive"]
VALUE_SUM_COLUMNS = ("value_usd_m", "value_low_usd_m", "value_high_usd_m")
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
        raise SbaiError(f"birim_fiyatlar.csv has no row for category {category!r}")
    r = uc.loc[category]
    if bool(r["priced"]) and side not in r["sides"]:
        raise SbaiError(f"birim_fiyatlar.csv: category {category!r} is priced but does not apply to side {side!r} "
                        f"(applies_to={r['applies_to']!r})")
    return float(r["unit_cost_usd_m"]), bool(r["priced"])


def load_windows(settings: Settings) -> pd.DataFrame:
    """rusya_kayip_tahmini.csv + ukrayna_kayip_tahmini.csv (1/3/5-month window totals), concatenated."""
    w = read_forecasts(settings, "windows", dtype={"series_id": str, "origin": str}, keep_default_na=False,
                       na_values=[""])
    w["eligible"] = w["eligible"].astype(str).str.lower().map({"true": True, "false": False})
    if w["eligible"].isna().any():
        raise SbaiError("rusya/ukrayna_kayip_tahmini.csv: invalid 'eligible' values")
    return w


def load_monthly_forecasts(settings: Settings) -> pd.DataFrame:
    """rusya_kayip_tahmini_aylik.csv + ukrayna_kayip_tahmini_aylik.csv (h = 1..5), concatenated."""
    return read_forecasts(settings, "monthly", dtype={"series_id": str, "origin": str, "target_month": str},
                          keep_default_na=False, na_values=[""])


def value_table(windows: pd.DataFrame, uc: pd.DataFrame, multipliers: tuple[float, float],
                selectors: list[tuple[str, str]]) -> pd.DataFrame:
    """Money rows for the window forecasts of the given (source, side) pairs, plus one TOTAL row per (source, W)."""
    lo_m, hi_m = multipliers
    rows = []
    for source, side in selectors:
        sub = windows[(windows["source"] == source) & (windows["side"] == side)]
        if sub.empty:
            raise SbaiError(f"the window forecasts (rusya/ukrayna_kayip_tahmini.csv) have no rows for {source}:{side}")
        for W, g in sub.groupby("window", sort=True):
            cat_rows = []
            for r in g.sort_values("category").itertuples(index=False):
                cost, priced = unit_cost(uc, r.category, side)
                v = r.units * cost if priced else math.nan
                flags = [] if priced else ["unpriced"]
                if priced and not r.eligible:
                    flags.append("insufficient_history")
                cat_rows.append({"source": source, "side": side, "window": int(W), "category": r.category,
                                 "series_id": r.series_id, "units": r.units, "unit_cost_usd_m": cost,
                                 "value_usd_m": v, "value_low_usd_m": v * lo_m, "value_high_usd_m": v * hi_m,
                                 "priced": priced, "eligible": bool(r.eligible), "flags": ";".join(flags)})
            priced_rows = [c for c in cat_rows if c["priced"]]
            unpriced = [c["category"] for c in cat_rows if not c["priced"]]
            tot = {k: float(np.sum([c[k] for c in priced_rows])) if priced_rows else math.nan   # NaN propagates
                   for k in VALUE_SUM_COLUMNS}
            tflags = ["sum_of_priced_rows"]
            if unpriced:
                tflags.append("excludes_unpriced=" + "|".join(unpriced))
            cat_rows.append({"source": source, "side": side, "window": int(W), "category": TOTAL,
                             "series_id": f"{source}:{side}:{TOTAL}", "units": math.nan, "unit_cost_usd_m": math.nan, **tot, "priced": True,
                             "eligible": all(c["eligible"] for c in priced_rows), "flags": ";".join(tflags)})
            rows.extend(cat_rows)
    return pd.DataFrame(rows, columns=VALUE_COLUMNS)


def backtest_value(settings: Settings, uc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monetised GS (enemy) total per backtest (origin, h): the final model (LightGBM) vs naive."""
    final = forecast_config(settings).final_model
    pp = settings.path("outputs") / "model_testi_tahminleri.csv"
    if not pp.is_file():
        raise SbaiError(f"{pp} not found. Run `python -I -m sbai backtest` first.")
    preds = pd.read_csv(pp, dtype={"origin": str, "target_month": str}, keep_default_na=False, na_values=[""])
    panel = pd.read_csv(settings.path("processed") / "aylik_kayip_paneli.csv", dtype={"month": str})
    gs_sids = sorted(s for s in panel["series_id"].unique() if s.startswith("gs:RU:"))
    priced = {}
    for sid in gs_sids:
        cost, is_priced = unit_cost(uc, sid.split(":")[2], "RU")
        if is_priced:
            priced[sid] = cost
    g = preds[preds["series_id"].isin(priced) & preds["model"].isin([final, "naive"])]
    rows = []
    for (origin, h), gg in g.groupby(["origin", "h"], sort=True):
        if set(gg["series_id"]) != set(priced):
            continue   # not all priced gs:RU series have a prediction at this (origin, h)
        naive = gg[gg["model"] == "naive"].set_index("series_id")
        fin = gg[gg["model"] == final].set_index("series_id")
        if len(naive) != len(priced) or len(fin) != len(priced):
            raise SbaiError(f"backtest_value: inconsistent predictions at origin {origin} h={h}")
        actual = sum(float(naive.loc[sid, "actual"]) * c for sid, c in priced.items())
        p_fin = sum(float(fin.loc[sid, "pred"]) * c for sid, c in priced.items())
        p_naive = sum(float(naive.loc[sid, "pred"]) * c for sid, c in priced.items())
        rows.append({"origin": origin, "h": int(h), "target_month": gg["target_month"].iat[0],
                     "n_series": len(priced), "actual_usd_m": actual, "pred_lgbm_usd_m": p_fin,
                     "pred_naive_usd_m": p_naive,
                     "ape_lgbm": abs(p_fin - actual) / actual if actual > 0 else math.nan,
                     "ape_naive": abs(p_naive - actual) / actual if actual > 0 else math.nan})
    bv = pd.DataFrame(rows, columns=BACKTEST_VALUE_COLUMNS)
    if bv.empty:
        raise SbaiError("backtest_value: no backtest (origin, h) has predictions for all priced gs:RU series")
    summ = (bv.groupby("h", sort=True)
            .agg(n_points=("ape_lgbm", "size"), mape_lgbm=("ape_lgbm", "mean"), mape_naive=("ape_naive", "mean"))
            .reset_index())
    return bv, summ


def run_costing(settings: Settings) -> dict:
    uc = load_unit_costs(settings)
    windows = load_windows(settings)
    mult = tuple(float(x) for x in settings.cfg["costing"]["sensitivity_multipliers"])
    if len(mult) != 2:
        raise SbaiError("Config: costing.sensitivity_multipliers must have two values (low, high)")
    enemy, own = settings.cfg["project"]["enemy_side"], settings.cfg["project"]["own_side"]
    # rev. 9: the enemy value comes ONLY from GS (gs:RU:*); Oryx is used only for own-side losses
    enemy_tab = value_table(windows, uc, mult, [("gs", enemy)])
    own_tab = value_table(windows, uc, mult, [("oryx", own)])
    bv, bv_summary = backtest_value(settings, uc)
    out = settings.path("outputs")
    write_csv(enemy_tab, out / "rusya_kayip_degeri.csv")
    write_csv(own_tab, out / "ukrayna_kayip_degeri.csv")
    write_csv(bv, out / "model_testi_dolar_degeri.csv")
    write_csv(bv_summary, out / "model_testi_dolar_ozeti.csv")
    for r in enemy_tab[enemy_tab["category"] == TOTAL].itertuples(index=False):
        log.info("enemy value %s W=%d: %.1f USD m (unit cost low/high: %.1f / %.1f)", r.source, r.window,
                 r.value_usd_m, r.value_low_usd_m, r.value_high_usd_m)
    for r in bv_summary.itertuples(index=False):
        log.info("backtest value MAPE h=%d: lgbm %.3f, naive %.3f (%d points)", r.h, r.mape_lgbm, r.mape_naive,
                 r.n_points)
    return {"enemy": enemy_tab, "own": own_tab, "backtest_value": bv, "backtest_value_summary": bv_summary}
