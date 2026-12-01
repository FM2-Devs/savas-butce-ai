"""SPEC §12 — optimal allocation of a budget B across own capability categories (convex piecewise-linear LP).

`python -I -m sbai optimize --window W --budget-usd-m B [--scenario s]` reads outputs/budget_need.csv and writes
outputs/allocation_W{W}_{s}_B{round(B)}.csv plus one row of outputs/allocations_summary.csv (replacing an
earlier row for the identical (W, s, B)). The sweep writes outputs/budget_sweep.csv.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from sbai.config import Settings
from sbai.utils import (SbaiError, config_files, file_hashes, log, meta_file, verify_inputs, write_csv,
                        write_step_meta)

ALLOC_COLUMNS = ["category_id", "name_tr", "need_usd_m", "allocation_usd_m", "coverage", "shortfall_usd_m",
                 "surplus_usd_m", "criticality", "floor", "status"]
SUMMARY_COLUMNS = ["window", "scenario", "budget_usd_m", "allocated_usd_m", "unallocated_usd_m", "total_need_usd_m",
                   "total_shortfall_usd_m", "objective", "status", "phi", "shadow_value_per_usd_m"]
ACTIVE_TOL = 1e-9
ZERO_TOL = 1e-9   # SPEC §18.2: |allocation|, |shortfall|, |surplus| below this are set to exactly 0


@dataclass(frozen=True)
class OptimizerConfig:
    widths: list[float]
    penalties: list[float]
    beta: float
    floors: dict[str, float]
    cap: float
    eps: float
    example_fractions: list[float]
    sweep_fractions: list[float]


def optimizer_config(settings: Settings) -> OptimizerConfig:
    o = settings.cfg["optimizer"]
    try:
        cfg = OptimizerConfig(widths=[float(x) for x in o["band_widths"]],
                              penalties=[float(x) for x in o["band_penalties"]], beta=float(o["beta"]),
                              floors={str(k): float(v) for k, v in (o.get("floors") or {}).items()},
                              cap=float(o["cap_multiplier"]), eps=float(o["surplus_epsilon"]),
                              example_fractions=[float(x) for x in o["example_budget_fractions"]],
                              sweep_fractions=[float(x) for x in o["sweep_fractions"]])
    except (KeyError, TypeError, ValueError) as exc:
        raise SbaiError(f"Config: invalid optimizer section: {exc}") from exc
    if len(cfg.widths) != len(cfg.penalties) or not cfg.widths:
        raise SbaiError("Config: optimizer.band_widths and band_penalties must have the same non-zero length")
    if abs(sum(cfg.widths) - 1.0) > 1e-9 or any(w <= 0 for w in cfg.widths):
        raise SbaiError("Config: optimizer.band_widths must be positive and sum to 1")
    if any(b <= a for a, b in zip(cfg.penalties, cfg.penalties[1:])) or cfg.penalties[0] <= 0:
        raise SbaiError("Config: optimizer.band_penalties must be positive and increasing (convexity)")
    if not 0 <= cfg.beta <= 1 or cfg.cap < 1 or not 0 <= cfg.eps < cfg.penalties[0]:
        raise SbaiError("Config: optimizer beta must be in [0,1], cap_multiplier >= 1, 0 <= surplus_epsilon < p_1")
    if any(not 0 <= f <= 1 for f in cfg.floors.values()):
        raise SbaiError("Config: optimizer.floors must be fractions in [0, 1]")
    return cfg


def load_need(settings: Settings) -> pd.DataFrame:
    p = settings.path("outputs") / "budget_need.csv"
    if not p.is_file():
        raise SbaiError(f"{p} not found. Run `python -I -m sbai plan` first.")
    return pd.read_csv(p, dtype={"category_id": str, "name_tr": str, "scenario": str})


def need_for(need: pd.DataFrame, window: int, scenario: str) -> pd.DataFrame:
    sub = need[(need["window"] == window) & (need["scenario"] == scenario)].reset_index(drop=True)
    if sub.empty:
        raise SbaiError(f"budget_need.csv has no rows for window={window} scenario={scenario}")
    if not np.all(np.isfinite(sub["need_usd_m"])) or (sub["need_usd_m"] < 0).any():
        raise SbaiError(f"budget_need.csv: invalid need values for window={window} scenario={scenario}")
    return sub


def solve(need_rows: pd.DataFrame, budget: float, ocfg: OptimizerConfig) -> dict:
    """Solve the LP for one (W, s, B). Returns per-category rows and the summary values."""
    if not math.isfinite(budget) or budget < 0:
        raise SbaiError(f"budget must be a non-negative number, got {budget}")
    unknown_floor = set(ocfg.floors) - set(need_rows["category_id"])
    if unknown_floor:
        raise SbaiError(f"optimizer.floors refers to unknown own categories {sorted(unknown_floor)}")
    need = need_rows["need_usd_m"].to_numpy(float)
    threat = need_rows["threat_usd_m"].to_numpy(float)
    ids = need_rows["category_id"].tolist()
    active = need > ACTIVE_TOL
    idx = np.flatnonzero(active)
    n, K = len(idx), len(ocfg.widths)
    tsum = float(threat.sum())
    T = threat / tsum if tsum > 0 else np.zeros_like(threat)
    mean_T = float(T[active].mean()) if n else 0.0
    crit = np.where(active, (1 - ocfg.beta) + ocfg.beta * T / mean_T, math.nan) if mean_T > 0 \
        else np.where(active, 1.0, math.nan)
    floor = np.array([ocfg.floors.get(j, 0.0) for j in ids])
    x = np.zeros(len(ids))
    s_tot = np.zeros(len(ids))
    u = np.zeros(len(ids))
    phi, status, objective, shadow = 1.0, "optimal", 0.0, 0.0
    if n == 0:
        status = "no_need"
    else:
        nd, c, f = need[idx], crit[idx], floor[idx]
        floor_need = float((f * nd).sum())
        if floor_need > budget:
            phi = budget / floor_need
            status = "floors_relaxed"
        # variable order: x (n), s (n*K, row-major per category), u (n)
        cost = np.concatenate([np.zeros(n), np.repeat(c, K) * np.tile(ocfg.penalties, n), -ocfg.eps * c])
        A_eq = np.zeros((n, n * (K + 2)))
        for r in range(n):
            A_eq[r, r] = 1.0
            A_eq[r, n + r * K: n + (r + 1) * K] = 1.0
            A_eq[r, n + n * K + r] = -1.0
        A_ub = np.concatenate([np.ones(n), np.zeros(n * K + n)])[None, :]
        bounds = ([(phi * f[r] * nd[r], ocfg.cap * nd[r]) for r in range(n)]
                  + [(0.0, ocfg.widths[k] * nd[r]) for r in range(n) for k in range(K)]
                  + [(0.0, (ocfg.cap - 1.0) * nd[r]) for r in range(n)])
        res = linprog(cost, A_ub=A_ub, b_ub=[budget], A_eq=A_eq, b_eq=nd, bounds=bounds, method="highs")
        if res.status != 0:
            raise SbaiError(f"optimizer: linprog failed (status {res.status}): {res.message}")
        xv, sv, uv = res.x[:n], res.x[n:n + n * K].reshape(n, K), res.x[n + n * K:]
        x[idx], s_tot[idx], u[idx] = xv, sv.sum(axis=1), uv
        for arr in (x, s_tot, u):   # SPEC §18.2: solver round-off (e.g. -5.7e-14, -0.0) -> exactly 0
            arr[np.abs(arr) < ZERO_TOL] = 0.0
        objective = float(res.fun)
        dual = float(res.ineqlin.marginals[0])
        if status == "floors_relaxed":
            # SPEC §18.2: with scaled floors the budget dual is not the marginal value of the budget
            shadow = math.nan
        else:
            if -dual < -1e-9:
                raise SbaiError(f"optimizer: unexpected positive dual of the budget constraint ({dual})")
            shadow = max(-dual, 0.0)
        if x.sum() > budget * (1 + 1e-9) + 1e-9:
            raise SbaiError(f"optimizer post-check failed: allocated {x.sum()} > budget {budget}")
    rows = []
    for k, j in enumerate(ids):
        rows.append({"category_id": j, "name_tr": need_rows["name_tr"].iat[k], "need_usd_m": need[k],
                     "allocation_usd_m": x[k], "coverage": x[k] / need[k] if active[k] else math.nan,
                     "shortfall_usd_m": s_tot[k], "surplus_usd_m": u[k],
                     "criticality": crit[k], "floor": floor[k], "status": "active" if active[k] else "no_need"})
    alloc = pd.DataFrame(rows, columns=ALLOC_COLUMNS)
    summary = {"budget_usd_m": budget, "allocated_usd_m": float(x.sum()),
               "unallocated_usd_m": float(budget - x.sum()), "total_need_usd_m": float(need.sum()),
               "total_shortfall_usd_m": float(s_tot.sum()), "objective": objective, "status": status,
               "phi": phi, "shadow_value_per_usd_m": shadow}
    return {"allocation": alloc, "summary": summary}


def allocation_path(settings: Settings, window: int, scenario: str, budget: float):
    return settings.path("outputs") / f"allocation_W{window}_{scenario}_B{round(budget)}.csv"


def _append_summary(settings: Settings, row: dict) -> None:
    p = settings.path("outputs") / "allocations_summary.csv"
    new = pd.DataFrame([row], columns=SUMMARY_COLUMNS)
    if p.is_file():
        old = pd.read_csv(p, dtype={"scenario": str, "status": str})
        same = ((old["window"] == row["window"]) & (old["scenario"] == row["scenario"])
                & (np.round(old["budget_usd_m"], 6) == round(row["budget_usd_m"], 6)))
        new = pd.concat([old[~same], new], ignore_index=True)
    write_csv(new[SUMMARY_COLUMNS], p)


def _optimize_outputs(settings: Settings) -> list:
    out = settings.path("outputs")
    files = sorted(out.glob("allocation_W*_*_B*.csv"))
    files += [out / f for f in ("allocations_summary.csv", "budget_sweep.csv") if (out / f).is_file()]
    return files


def _begin(settings: Settings) -> dict[str, str]:
    """Verify budget_need.csv against `plan` (hash chain); outputs of earlier optimize runs that were made from a
    different budget_need.csv (or of unknown provenance) are removed so they cannot mix with the new ones."""
    inputs = verify_inputs(settings, "optimize", [settings.path("outputs") / "budget_need.csv"],
                           config=config_files(settings))
    mp = meta_file(settings, "optimize")
    prev = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else None
    if prev is None or prev.get("inputs") != inputs:
        stale = _optimize_outputs(settings)
        for f in stale:
            f.unlink()
        if stale:
            log.info("optimize: removed %d outputs of earlier runs made from another budget_need.csv", len(stale))
    return inputs


def _end(settings: Settings, inputs: dict[str, str]) -> None:
    write_step_meta(settings, "optimize", inputs, file_hashes(settings, _optimize_outputs(settings)))


def _optimize_one(settings: Settings, ocfg: OptimizerConfig, need: pd.DataFrame, window: int, budget: float,
                  scenario: str) -> dict:
    res = solve(need_for(need, window, scenario), float(budget), ocfg)
    write_csv(res["allocation"], allocation_path(settings, window, scenario, budget))
    row = {"window": window, "scenario": scenario, **res["summary"]}
    _append_summary(settings, row)
    s = res["summary"]
    log.info("optimize W=%d %s B=%.1f: allocated %.1f of need %.1f, shortfall %.1f, status %s, phi %.4f, "
             "shadow %.4f", window, scenario, budget, s["allocated_usd_m"], s["total_need_usd_m"],
             s["total_shortfall_usd_m"], s["status"], s["phi"], s["shadow_value_per_usd_m"])
    return res


def run_optimize(settings: Settings, window: int, budget: float, scenario: str = "p50") -> dict:
    ocfg = optimizer_config(settings)
    inputs = _begin(settings)
    res = _optimize_one(settings, ocfg, load_need(settings), window, budget, scenario)
    _end(settings, inputs)
    return res


def run_examples(settings: Settings) -> list[dict]:
    """Example budgets (example_budget_fractions x total need) for every report window and scenario."""
    ocfg = optimizer_config(settings)
    inputs = _begin(settings)
    need = load_need(settings)
    out = []
    for (W, s), g in need.groupby(["window", "scenario"], sort=True):
        total = float(g["need_usd_m"].sum())
        for f in ocfg.example_fractions:
            out.append({"window": int(W), "scenario": s, "fraction": f,
                        **_optimize_one(settings, ocfg, need, int(W), f * total, s)})
    _end(settings, inputs)
    return out


def run_sweep(settings: Settings) -> pd.DataFrame:
    ocfg = optimizer_config(settings)
    inputs = _begin(settings)
    need = load_need(settings)
    rows = []
    for W, s in need[["window", "scenario"]].drop_duplicates().sort_values(["window", "scenario"]).itertuples(
            index=False):
        g = need_for(need, int(W), s)
        total = float(g["need_usd_m"].sum())
        for f in ocfg.sweep_fractions:
            r = solve(g, f * total, ocfg)
            cov = dict(zip(r["allocation"]["category_id"], r["allocation"]["coverage"]))
            rows.append({"window": int(W), "scenario": s, "fraction": f, "budget_usd_m": f * total,
                         "total_shortfall_usd_m": r["summary"]["total_shortfall_usd_m"],
                         "objective": r["summary"]["objective"],
                         **{f"coverage_{j}": cov[j] for j in g["category_id"]},
                         "status": r["summary"]["status"]})
    sweep = pd.DataFrame(rows)
    write_csv(sweep, settings.path("outputs") / "budget_sweep.csv")
    _end(settings, inputs)
    return sweep
