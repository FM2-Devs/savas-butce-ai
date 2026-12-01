"""SPEC §11 — budget planner: own need = replacement of own forecast losses + kappa x mapped enemy value.

`python -I -m sbai plan [--window W] [--scenario s]` first runs the costing (§10), then writes
outputs/budget_need.csv (all windows x scenarios) and outputs/planner_context.json. --window/--scenario only
choose which (W, s) is printed as a summary.
"""

from __future__ import annotations

import math

import pandas as pd

from sbai.config import Settings
from sbai.costing import TOTAL, run_costing
from sbai.utils import (SbaiError, config_files, file_hashes, log, month_add, verify_inputs, write_csv, write_json,
                        write_step_meta)

NEED_COLUMNS = ["window", "scenario", "category_id", "name_tr", "replacement_usd_m", "threat_usd_m", "need_usd_m",
                "share", "kappa", "enemy_source"]
SCENARIOS = ("p10", "p50", "p90")


def load_official_budgets(settings: Settings) -> pd.DataFrame:
    p = settings.path("official_budgets")
    if not p.is_file():
        raise SbaiError(f"official budget file not found: {p}")
    ob = pd.read_csv(p, dtype=str, keep_default_na=False)
    for c in ("country", "period", "measure", "value", "unit", "status", "source_title", "source_url"):
        if c not in ob.columns:
            raise SbaiError(f"{p}: missing column {c!r}")
    try:
        ob["value_num"] = ob["value"].astype(float)
    except ValueError as exc:
        raise SbaiError(f"{p}: non-numeric value: {exc}") from exc
    return ob


def official_row(ob: pd.DataFrame, country: str, measure: str, period: str | None, unit: str) -> pd.Series:
    sel = ob[(ob["country"] == country) & (ob["measure"] == measure)]
    if period is not None:
        sel = sel[sel["period"] == period]
    if len(sel) != 1:
        raise SbaiError(f"official_budgets.csv: expected exactly one row for {country}/{measure}/{period}, "
                        f"found {len(sel)}")
    r = sel.iloc[0]
    if r["unit"] != unit:
        raise SbaiError(f"official_budgets.csv: {country}/{measure}/{period} has unit {r['unit']!r}, expected {unit!r}")
    return r


def compute_kappa(settings: Settings, ob: pd.DataFrame) -> tuple[float, dict]:
    pc = settings.cfg["planner"]
    k = pc["kappa"]
    if k == "auto":
        year = str(pc["kappa_year"])
        ukr = official_row(ob, "UKR", "sipri_milex", year, "billion USD (current)")
        rus = official_row(ob, "RUS", "sipri_milex", year, "billion USD (current)")
        kappa = ukr["value_num"] / rus["value_num"]
        info = {"mode": "auto", "year": year, "ukr_sipri_milex_bn_usd": ukr["value_num"],
                "rus_sipri_milex_bn_usd": rus["value_num"], "source": ukr["source_title"], "url": ukr["source_url"]}
    else:
        try:
            kappa = float(k)
        except (TypeError, ValueError) as exc:
            raise SbaiError(f"Config: planner.kappa must be 'auto' or a number, got {k!r}") from exc
        info = {"mode": "config"}
    if not math.isfinite(kappa) or kappa <= 0:
        raise SbaiError(f"kappa must be a positive number, got {kappa}")
    return kappa, {"kappa": kappa, **info}


def budget_maps(settings: Settings) -> tuple[list[str], dict[str, str], dict[str, str], dict[str, dict[str, float]]]:
    m = settings.mappings
    cats = m.get("own_budget_categories")
    if not isinstance(cats, list) or not cats:
        raise SbaiError("mappings.own_budget_categories must be a non-empty list")
    ids = [c["id"] for c in cats]
    if len(set(ids)) != len(ids):
        raise SbaiError("mappings.own_budget_categories has duplicate ids")
    names = {c["id"]: c["name_tr"] for c in cats}
    repl = dict(m.get("replacement_map") or {})
    for c, j in repl.items():
        if j not in names:
            raise SbaiError(f"mappings.replacement_map[{c!r}] -> unknown own category {j!r}")
    threat = {}
    for c, row in (m.get("threat_map") or {}).items():
        if not isinstance(row, dict) or not row:
            raise SbaiError(f"mappings.threat_map[{c!r}] must be a non-empty mapping")
        for j, w in row.items():
            if j not in names:
                raise SbaiError(f"mappings.threat_map[{c!r}] -> unknown own category {j!r}")
            if not isinstance(w, (int, float)) or w < 0:
                raise SbaiError(f"mappings.threat_map[{c!r}][{j!r}] must be a non-negative number")
        if abs(sum(row.values()) - 1.0) > 1e-9:
            raise SbaiError(f"mappings.threat_map[{c!r}] shares sum to {sum(row.values())}, not 1")
        threat[c] = {j: float(w) for j, w in row.items()}
    return ids, names, repl, threat


def _category_values(tab: pd.DataFrame, source: str, side: str, W: int, col: str) -> dict[str, float]:
    sub = tab[(tab["source"] == source) & (tab["side"] == side) & (tab["window"] == W)
              & (tab["category"] != TOTAL) & tab["priced"]]
    vals = dict(zip(sub["category"], sub[col].astype(float)))
    bad = [c for c, v in vals.items() if not math.isfinite(v)]
    if bad:
        raise SbaiError(f"planner: missing {col} for priced {source}:{side} categories {bad} (window {W})")
    return vals


def compute_need(settings: Settings, enemy_tab: pd.DataFrame, own_tab: pd.DataFrame, kappa: float) -> pd.DataFrame:
    pc = settings.cfg["planner"]
    enemy_source, own_source = pc["enemy_source"], pc["own_source"]
    if enemy_source not in ("gs", "oryx"):
        raise SbaiError(f"Config: planner.enemy_source must be gs or oryx, got {enemy_source!r}")
    if own_source != "oryx":
        raise SbaiError(f"Config: planner.own_source must be oryx (the only source with own losses), got {own_source!r}")
    scenarios = list(pc["scenarios"])
    if not scenarios or any(s not in SCENARIOS for s in scenarios):
        raise SbaiError(f"Config: planner.scenarios must be a subset of {SCENARIOS}, got {scenarios}")
    enemy, own = settings.cfg["project"]["enemy_side"], settings.cfg["project"]["own_side"]
    ids, names, repl, threat = budget_maps(settings)
    rows = []
    for W in settings.cfg["forecast"]["report_windows"]:
        for s in scenarios:
            col = f"value_{s}"
            ev = _category_values(enemy_tab, enemy_source, enemy, int(W), col)
            ov = _category_values(own_tab, own_source, own, int(W), col)
            replacement = {j: 0.0 for j in ids}
            for c, v in ov.items():
                if c not in repl:
                    raise SbaiError(f"planner: own priced category {c!r} has no replacement_map entry")
                replacement[repl[c]] += v
            mapped = {j: 0.0 for j in ids}
            for c, v in ev.items():
                if c not in threat:
                    raise SbaiError(f"planner: enemy priced category {c!r} has no threat_map entry")
                for j, w in threat[c].items():
                    mapped[j] += w * v
            threat_j = {j: kappa * mapped[j] for j in ids}
            need = {j: replacement[j] + threat_j[j] for j in ids}
            total = sum(need.values())
            for j in ids:
                rows.append({"window": int(W), "scenario": s, "category_id": j, "name_tr": names[j],
                             "replacement_usd_m": replacement[j], "threat_usd_m": threat_j[j], "need_usd_m": need[j],
                             "share": need[j] / total if total > 0 else math.nan, "kappa": kappa,
                             "enemy_source": enemy_source})
    return pd.DataFrame(rows, columns=NEED_COLUMNS)


def planner_context(settings: Settings, ob: pd.DataFrame, enemy_tab: pd.DataFrame, need: pd.DataFrame,
                    origin: str, kappa_info: dict) -> dict:
    windows = [int(w) for w in settings.cfg["forecast"]["report_windows"]]
    enemy_source = settings.cfg["planner"]["enemy_source"]
    enemy = settings.cfg["project"]["enemy_side"]
    fx = official_row(ob, "FX", "rub_per_usd", None, "RUB per USD")
    rub_per_usd = fx["value_num"]
    months = [month_add(origin, h) for h in range(1, max(windows) + 1)]
    enemy_months = []
    for tm in months:
        r = official_row(ob, "RUS", "national_defence", tm[:4], "billion RUB")
        enemy_months.append({"target_month": tm, "year": tm[:4], "annual_bn_rub": r["value_num"],
                             "status": r["status"], "source": r["source_title"], "url": r["source_url"],
                             "monthly_usd_m": r["value_num"] * 1000.0 / 12.0 / rub_per_usd})
    own_year = "2026"
    own_row = official_row(ob, "UKR", "defence_security_usd", own_year, "billion USD")
    own_monthly = own_row["value_num"] * 1000.0 / 12.0
    own_months = [{"target_month": tm, "year_used": own_year, "proxy": tm[:4] != own_year,
                   "monthly_usd_m": own_monthly} for tm in months]
    tot = enemy_tab[(enemy_tab["source"] == enemy_source) & (enemy_tab["side"] == enemy)
                    & (enemy_tab["category"] == TOTAL)].set_index("window")
    enemy_windows, own_windows = [], []
    for W in windows:
        off = sum(m["monthly_usd_m"] for m in enemy_months[:W])
        fv = float(tot.loc[W, "value_p50"])
        enemy_windows.append({"window": W, "months": months[:W], "official_budget_usd_m": off,
                              "forecast_enemy_value_p50_usd_m": fv, "ratio_forecast_to_official": fv / off,
                              "statuses": sorted({m["status"] for m in enemy_months[:W]})})
        own_off = own_monthly * W
        npl = float(need[(need["window"] == W) & (need["scenario"] == "p50")]["need_usd_m"].sum())
        own_windows.append({"window": W, "months": months[:W], "official_budget_usd_m": own_off,
                            "need_p50_usd_m": npl, "ratio_need_p50_to_official": npl / own_off,
                            "months_using_2026_proxy": [m["target_month"] for m in own_months[:W] if m["proxy"]]})
    return {
        "note": "Plausibility context only; not used by the planner or optimizer.",
        "origin": origin, "target_months": months, "kappa": kappa_info,
        "fx": {"rub_per_usd": rub_per_usd, "period": fx["period"], "status": fx["status"],
               "source": fx["source_title"], "url": fx["source_url"], "notes": fx.get("notes", "")},
        "enemy_official_budget": {"country": "RUS", "measure": "national_defence", "enemy_source": enemy_source,
                                  "per_month": enemy_months, "per_window": enemy_windows},
        "own_official_budget": {"country": "UKR", "measure": "defence_security_usd", "year": own_year,
                                "annual_bn_usd": own_row["value_num"], "status": own_row["status"],
                                "source": own_row["source_title"], "url": own_row["source_url"],
                                "monthly_usd_m": own_monthly,
                                "proxy_note": "2026 budget used as proxy for 2027 months (flagged)",
                                "per_month": own_months, "per_window": own_windows},
    }


def run_plan(settings: Settings, window: int | None = None, scenario: str | None = None) -> dict:
    out = settings.path("outputs")
    # SPEC §18.3: the config/reference files plan reads (incl. unit costs, official budgets, threat_map) are
    # recorded and chained like its data inputs
    inputs = verify_inputs(settings, "plan", [out / "forecasts_windows.csv", out / "backtest_predictions.csv",
                                              out / "model_selection.csv",
                                              settings.path("processed") / "monthly_panel.csv"],
                           config=config_files(settings, "unit_costs", "official_budgets"))
    costing = run_costing(settings)
    ob = load_official_budgets(settings)
    kappa, kappa_info = compute_kappa(settings, ob)
    need = compute_need(settings, costing["enemy"], costing["own"], kappa)
    origin = str(pd.read_csv(settings.path("outputs") / "forecasts_windows.csv", dtype={"origin": str})["origin"]
                 .iloc[0])
    ctx = planner_context(settings, ob, costing["enemy"], need, origin, kappa_info)
    write_csv(need, out / "budget_need.csv")
    write_json(ctx, out / "planner_context.json")
    write_step_meta(settings, "plan", inputs, file_hashes(settings, [
        out / f for f in ("enemy_spending_forecast.csv", "own_loss_forecast.csv", "backtest_value.csv",
                          "backtest_value_summary.csv", "budget_need.csv", "planner_context.json")]))
    log.info("kappa = %.6f (%s)", kappa, kappa_info.get("mode"))
    show = need
    if window is not None:
        show = show[show["window"] == window]
    if scenario is not None:
        show = show[show["scenario"] == scenario]
    if show.empty:
        raise SbaiError(f"plan: no budget need rows for window={window} scenario={scenario}")
    for (W, s), g in show.groupby(["window", "scenario"], sort=True):
        log.info("need W=%d %s: total %.1f USD m (replacement %.1f, threat %.1f)", W, s, g["need_usd_m"].sum(),
                 g["replacement_usd_m"].sum(), g["threat_usd_m"].sum())
    return {"need": need, "context": ctx, "kappa": kappa, **costing}
