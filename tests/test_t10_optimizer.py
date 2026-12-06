"""T10 — optimizer (SPEC §12, §18.2, §18.4) on the REAL planner output (outputs/budget_need.csv).

W = 3, every sweep fraction: sum x <= B; x >= 0; floors met or status floors_relaxed; fraction >= 1 -> total
shortfall <= 1e-6 x total need; objective non-increasing in B; coverage <= cap + 1e-9. Every allocation (all runs in
allocations_summary.csv and every budget_sweep.csv row) equals an independently computed exact optimum: the problem
is separable convex piecewise-linear, so a greedy allocation by marginal value per USD (c_j * p_k per shortfall band
from the deepest band up, then eps * c_j for surplus up to the cap; floors first) is exact. §18.2: no value with
0 < |v| < 1e-9; shadow value NaN when the floors were relaxed. The greedy reads config/default.yaml directly and does
not use sbai's optimizer code."""

import math

import numpy as np
import pandas as pd
import pytest

from sbai.config import load_settings
from sbai.optimizer import need_for, optimizer_config, solve

W = 3
RT = {"float_precision": "round_trip"}


@pytest.fixture(scope="module")
def ocfg_raw(cfg):
    o = cfg["optimizer"]
    return {"widths": [float(x) for x in o["band_widths"]], "penalties": [float(x) for x in o["band_penalties"]],
            "beta": float(o["beta"]), "floors": {k: float(v) for k, v in (o.get("floors") or {}).items()},
            "cap": float(o["cap_multiplier"]), "eps": float(o["surplus_epsilon"]),
            "sweep": [float(f) for f in o["sweep_fractions"]]}


@pytest.fixture(scope="module")
def need_all(outputs, need):
    return pd.read_csv(need(outputs / "budget_need.csv"), dtype={"category_id": str, "name_tr": str}, **RT)


@pytest.fixture(scope="module")
def setup(root, need_all):
    settings = load_settings(root=root)
    return optimizer_config(settings), need_for(need_all, W)


# ---------------------------------------------------------------------------
# Independent exact optimum (greedy by marginal value per USD)
# ---------------------------------------------------------------------------

def greedy(rows: pd.DataFrame, B: float, o: dict) -> dict:
    ids = rows["category_id"].tolist()
    need = rows["need_usd_m"].to_numpy(float)
    threat = rows["threat_usd_m"].to_numpy(float)
    active = need > 1e-9
    tsum = threat.sum()
    share = threat / tsum if tsum > 0 else np.zeros_like(threat)
    mean_t = share[active].mean() if active.any() else 0.0
    c = np.where(active, (1 - o["beta"]) + o["beta"] * share / mean_t if mean_t > 0 else 1.0, 0.0)
    f = np.array([o["floors"].get(j, 0.0) for j in ids])
    floor_need = float((f * need)[active].sum())
    phi = B / floor_need if floor_need > B else 1.0
    x = np.where(active, phi * f * need, 0.0)
    left = B - x.sum()
    segs = []        # (marginal value per USD, category index, coverage interval lo, hi)
    for i in np.flatnonzero(active):
        hi = 1.0
        for w, p in zip(o["widths"], o["penalties"]):      # band 1 = closest to the need (cheapest shortfall)
            segs.append((p * c[i], i, (hi - w) * need[i], hi * need[i]))
            hi -= w
        segs.append((o["eps"] * c[i], i, need[i], o["cap"] * need[i]))
    segs.sort(key=lambda s: -s[0])
    last_value = None
    for v, i, lo, hi in segs:
        if left <= 0:
            break
        assert x[i] >= lo - 1e-9 * max(1.0, need[i]) or x[i] >= hi, "greedy filled a segment out of order"
        room = hi - max(lo, x[i])
        if room <= 0:
            continue
        add = min(room, left)
        x[i] = max(lo, x[i]) + add
        left -= add
        last_value = v
    # objective: shortfall bands filled from band 1 (closest to need) downwards, surplus rewarded with eps
    obj = 0.0
    for i in np.flatnonzero(active):
        s = max(need[i] - x[i], 0.0)
        for w, p in zip(o["widths"], o["penalties"]):
            part = min(s, w * need[i])
            obj += c[i] * p * part
            s -= part
        obj -= o["eps"] * c[i] * max(x[i] - need[i], 0.0)
    # categories whose marginal value equals the last partly used one (ties -> the optimum is not unique)
    tied = set()
    if last_value is not None:
        tied = {i for v, i, _, _ in segs if math.isclose(v, last_value, rel_tol=1e-12)}
    return {"x": x, "objective": obj, "phi": phi, "status": "floors_relaxed" if floor_need > B else "optimal",
            "tied": tied if len(tied) > 1 else set()}


def assert_matches_greedy(x_got: np.ndarray, obj_got: float, rows: pd.DataFrame, B: float, o: dict, where: str):
    g = greedy(rows, B, o)
    tol = 1e-6 * max(1.0, B)
    free = sorted(g["tied"])
    for i in range(len(x_got)):
        if i not in free:
            assert abs(x_got[i] - g["x"][i]) <= tol, \
                f"{where}: {rows['category_id'].iat[i]} allocation {x_got[i]} != exact optimum {g['x'][i]}"
    if free:   # with tied marginal values only the sum over the tied categories is determined
        assert abs(x_got[free].sum() - g["x"][free].sum()) <= tol
    assert abs(obj_got - g["objective"]) <= tol, f"{where}: objective {obj_got} != exact optimum {g['objective']}"
    return g


# ---------------------------------------------------------------------------
# Constraint checks
# ---------------------------------------------------------------------------

def _check_solution(alloc: pd.DataFrame, summ: dict, B: float, ocfg, where: str) -> None:
    x = alloc["allocation_usd_m"].to_numpy(float)
    needv = alloc["need_usd_m"].to_numpy(float)
    assert x.sum() <= B * (1 + 1e-9) + 1e-9, f"{where}: sum x {x.sum()} > B {B}"
    assert (x >= 0).all(), f"{where}: negative allocation {x.min()}"
    s, u = alloc["shortfall_usd_m"].to_numpy(float), alloc["surplus_usd_m"].to_numpy(float)
    for name, v in (("allocation", x), ("shortfall", s), ("surplus", u)):   # SPEC §18.2: tiny values are exactly 0
        assert not ((v != 0) & (np.abs(v) < 1e-9)).any(), f"{where}: {name} has |value| < 1e-9 that is not 0"
    active = (alloc["status"] == "active").to_numpy()
    assert (active == (needv > 1e-9)).all()
    assert (np.abs(x[~active]) <= 1e-12).all()
    cov = alloc["coverage"].to_numpy(float)[active]
    assert (cov <= ocfg.cap + 1e-9).all(), f"{where}: coverage above the cap"
    # LP identity x + shortfall - surplus = need, and band/cap limits
    assert np.allclose((x + s - u)[active], needv[active], rtol=1e-9, atol=1e-6)
    assert (s >= 0).all() and (s <= needv + 1e-6).all() and (u >= 0).all()
    assert (u <= (ocfg.cap - 1) * needv + 1e-6).all()
    # floors met, or status floors_relaxed with phi = B / sum(f_j need_j) and an undefined shadow value (§18.2)
    floor = np.array([ocfg.floors.get(j, 0.0) for j in alloc["category_id"]])
    floor_need = float((floor * needv)[active].sum())
    if summ["status"] == "floors_relaxed":
        assert floor_need > B and math.isclose(summ["phi"], B / floor_need, rel_tol=1e-12)
        assert (x[active] >= summ["phi"] * floor[active] * needv[active] * (1 - 1e-9) - 1e-9).all()
        assert math.isnan(float(summ["shadow_value_per_usd_m"])), f"{where}: shadow must be NaN (floors relaxed)"
    else:
        assert summ["status"] == "optimal" and math.isclose(summ["phi"], 1.0, rel_tol=0, abs_tol=1e-12)
        assert (x[active] >= floor[active] * needv[active] * (1 - 1e-9) - 1e-9).all(), f"{where}: floor violated"
        assert float(summ["shadow_value_per_usd_m"]) >= 0


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_t10_sweep_w3(setup, ocfg_raw, outputs, need):
    ocfg, rows = setup
    total = float(rows["need_usd_m"].sum())
    sweep = pd.read_csv(need(outputs / "budget_sweep.csv"), **RT)
    assert "scenario" not in sweep.columns
    sw = sweep[sweep["window"] == W].reset_index(drop=True)
    assert np.allclose(sorted(sw["fraction"]), sorted(ocfg_raw["sweep"]), rtol=0, atol=1e-12)
    prev_obj = math.inf
    for f in sorted(ocfg_raw["sweep"]):
        B = f * total
        res = solve(rows, B, ocfg)
        alloc, summ = res["allocation"], res["summary"]
        _check_solution(alloc, summ, B, ocfg, f"fraction {f}")
        assert_matches_greedy(alloc["allocation_usd_m"].to_numpy(float), summ["objective"], rows, B, ocfg_raw,
                              f"solve fraction {f}")
        if f >= 1:
            assert summ["total_shortfall_usd_m"] <= 1e-6 * total, f"fraction {f}: shortfall with B >= need"
        assert summ["objective"] <= prev_obj + 1e-9 * max(1.0, abs(prev_obj)), f"fraction {f}: objective increased"
        prev_obj = summ["objective"]
        # the written sweep row is this solution
        r = sw.loc[(sw["fraction"] - f).abs() < 1e-12].iloc[0]
        assert math.isclose(r["budget_usd_m"], B, rel_tol=1e-12)
        assert math.isclose(r["total_shortfall_usd_m"], summ["total_shortfall_usd_m"], rel_tol=1e-9, abs_tol=1e-6)
        assert math.isclose(r["objective"], summ["objective"], rel_tol=1e-9, abs_tol=1e-6)
        for j, c in zip(alloc["category_id"], alloc["coverage"]):
            assert (math.isnan(c) and math.isnan(r[f"coverage_{j}"])) or \
                math.isclose(r[f"coverage_{j}"], c, rel_tol=1e-9, abs_tol=1e-9)


def test_t10_every_sweep_row_is_the_exact_optimum(ocfg_raw, need_all, outputs, need):
    """All windows x fractions in budget_sweep.csv (allocation = coverage x need) vs the greedy optimum."""
    sweep = pd.read_csv(need(outputs / "budget_sweep.csv"), **RT)
    assert "scenario" not in need_all.columns
    assert len(sweep) == need_all["window"].nunique() * len(ocfg_raw["sweep"])
    for r in sweep.itertuples(index=False):
        rows = need_all[need_all["window"] == r.window].reset_index(drop=True)
        assert math.isclose(r.budget_usd_m, r.fraction * rows["need_usd_m"].sum(), rel_tol=1e-12)
        x = np.array([0.0 if math.isnan(getattr(r, f"coverage_{j}")) else getattr(r, f"coverage_{j}") * n
                      for j, n in zip(rows["category_id"], rows["need_usd_m"])])
        assert_matches_greedy(x, r.objective, rows, r.budget_usd_m, ocfg_raw,
                              f"sweep W={r.window} f={r.fraction}")


def test_t10_written_allocations(setup, ocfg_raw, need_all, outputs, need):
    """Every allocation in allocations_summary.csv (examples + user budgets) satisfies the constraints and equals
    the exact optimum."""
    ocfg, _ = setup
    summ = pd.read_csv(need(outputs / "allocations_summary.csv"), dtype={"status": str}, **RT)
    assert "scenario" not in summ.columns
    assert not summ.duplicated(["window", "budget_usd_m"]).any()
    # the report's example (W = 3, 0.8 x need) exists
    total3 = need_all.loc[need_all["window"] == 3, "need_usd_m"].sum()
    assert any(r.window == 3 and math.isclose(r.budget_usd_m, 0.8 * total3, rel_tol=1e-9) for r in summ.itertuples())
    for r in summ.itertuples(index=False):
        alloc = pd.read_csv(need(outputs / f"allocation_W{r.window}_B{round(r.budget_usd_m)}.csv"),
                            keep_default_na=False, na_values=[""], **RT)
        g = need_all[need_all["window"] == r.window].reset_index(drop=True)
        assert np.allclose(alloc["need_usd_m"], g["need_usd_m"], rtol=1e-12, atol=0)
        where = f"W={r.window} B={r.budget_usd_m}"
        _check_solution(alloc, r._asdict(), float(r.budget_usd_m), ocfg, where)
        gr = assert_matches_greedy(alloc["allocation_usd_m"].to_numpy(float), r.objective, g, r.budget_usd_m,
                                   ocfg_raw, where)
        assert gr["status"] == r.status
        assert math.isclose(r.allocated_usd_m, alloc["allocation_usd_m"].sum(), rel_tol=1e-12, abs_tol=1e-9)
        assert math.isclose(r.unallocated_usd_m, r.budget_usd_m - r.allocated_usd_m, rel_tol=1e-9, abs_tol=1e-6)
        assert math.isclose(r.total_need_usd_m, g["need_usd_m"].sum(), rel_tol=1e-12)


@pytest.mark.parametrize("scale", [0.0, 0.5])
def test_t10_floors_relaxed(setup, ocfg_raw, scale):
    """B below the floor total (W = 3, real need): status floors_relaxed, phi = B / floor total, the floors are
    scaled and nothing else is funded, the shadow value is NaN (§18.2), and the result is the exact optimum."""
    ocfg, rows = setup
    needv = rows["need_usd_m"].to_numpy(float)
    floor = np.array([ocfg_raw["floors"].get(j, 0.0) for j in rows["category_id"]])
    B = scale * float((floor * needv)[needv > 1e-9].sum())
    res = solve(rows, B, ocfg)
    alloc, summ = res["allocation"], res["summary"]
    assert summ["status"] == "floors_relaxed"
    _check_solution(alloc, summ, B, ocfg, f"floors_relaxed B={B}")
    assert np.allclose(alloc["allocation_usd_m"], summ["phi"] * floor * needv, rtol=1e-9, atol=1e-9)
    assert_matches_greedy(alloc["allocation_usd_m"].to_numpy(float), summ["objective"], rows, B, ocfg_raw,
                          f"floors_relaxed B={B}")
