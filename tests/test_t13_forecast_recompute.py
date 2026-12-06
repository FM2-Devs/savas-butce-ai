"""T13 — independent recomputation of the forecasting stage from monthly_panel.csv (SPEC §9, rev. 6). Nothing from
sbai is imported: the rules are re-implemented here.

- every backtest row: the expected (series, origin, h, model) set with origins = the last 12 months, target month,
  actual, scale (months <= origin only), naive / ma3 / snaive12 incl. the fallback flag, ens = mean(ets, lgbm, ma3);
- the per-(series, h, model) metrics;
- every final forecast in forecasts_monthly.csv: LightGBM for every eligible series and horizon, recomputed by an
  independent LightGBM fit on an independently built feature table (SPEC §9.3); ma3 for ineligible series; and the
  window sums in forecasts_windows.csv.
"""

import math
from collections import defaultdict

import numpy as np
import pandas as pd
import pytest

RT = {"float_precision": "round_trip", "keep_default_na": False, "na_values": [""]}
GROUPS = ["gs_RU", "oryx_UA"]   # rev. 9
FEATURES = [f"lag{k}" for k in range(1, 7)] + ["ma3_l", "ma6_l", "ma12_l", "std6", "mom1", "mom3", "dev6", "category",
                                                "group", "x_gs_personnel_lag1", "x_gs_personnel_mom3",
                                                "x_gs_artillery_lag1", "x_gs_uav_lag1", "x_pair_lag1"]


def madd(m: str, k: int) -> str:
    i = int(m[:4]) * 12 + int(m[5:7]) - 1 + k
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def mdiff(a: str, b: str) -> int:
    return (int(a[:4]) * 12 + int(a[5:7])) - (int(b[:4]) * 12 + int(b[5:7]))


def close(a, b, rel=1e-12, abs_=1e-12) -> bool:
    a, b = float(a), float(b)
    return (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


# ---------------------------------------------------------------------------
# Fixtures: panel, configuration, recomputed backtest rows
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def fc(cfg):
    return cfg["forecast"]


@pytest.fixture(scope="module")
def panel(processed, need):
    pn = pd.read_csv(need(processed / "monthly_panel.csv"), dtype={"month": str, "eligible": str},
                     float_precision="round_trip")
    S = {}
    for sid, g in pn.groupby("series_id", sort=True):
        g = g.sort_values("month")
        months = g["month"].tolist()
        S[sid] = {"months": months, "y": g["value"].to_numpy(float), "pos": {m: i for i, m in enumerate(months)},
                  "start": months[0], "eligible": g["eligible"].iat[0] == "True",
                  "group": "_".join(sid.split(":")[:2]), "category": g["category"].iat[0]}
    return S, pn["month"].max()


@pytest.fixture(scope="module")
def preds(outputs, need):
    p = pd.read_csv(need(outputs / "backtest_predictions.csv"), dtype={"origin": str, "target_month": str,
                                                                       "flags": str}, **RT)
    p["flags"] = p["flags"].fillna("")     # an empty flags cell is "no flag"
    return p


def _ma3(y, j):
    return float(np.mean(y[max(0, j - 2): j + 1]))


def _scale(y, j):
    d = np.abs(np.diff(y[: j + 1]))
    sc = float(np.mean(d)) if len(d) else 0.0
    return sc if sc > 0 else 1.0


@pytest.fixture(scope="module")
def recomputed(cfg, fc, panel, preds):
    """Backtest rows with independently recomputed actual / scale (and the file's predictions)."""
    S, end = panel
    first = madd(end, -int(fc["test_window_months"]))       # origins: the last 12 months (end-12 .. end-1)
    expected = set()
    T = first
    while T <= madd(end, -1):
        for sid, s in S.items():
            if s["eligible"] and mdiff(T, s["start"]) + 1 >= int(fc["min_history_months"]):
                for h in fc["horizons"]:
                    if madd(T, h) <= end:
                        expected.update((sid, T, int(h), m) for m in fc["candidates"])
        T = madd(T, 1)
    p = preds.copy()
    p["h"] = p["h"].astype(int)
    rows = []
    for r in p.itertuples(index=False):
        s = S[r.series_id]
        j = s["pos"][r.origin]
        tm = madd(r.origin, r.h)
        rows.append((s["y"][s["pos"][tm]] if tm in s["pos"] else math.nan, _scale(s["y"], j), s["group"]))
    p["actual_x"], p["scale_x"], p["group"] = zip(*rows)
    return {"p": p, "expected": expected, "end": end}


# ---------------------------------------------------------------------------
# A. backtest rows
# ---------------------------------------------------------------------------

def test_t13_backtest_rows(recomputed, panel):
    S, end = panel
    p = recomputed["p"]
    got = set(zip(p["series_id"], p["origin"], p["h"], p["model"]))
    assert len(got) == len(p), "duplicate backtest rows"
    assert got == recomputed["expected"], (f"backtest row set differs: missing {len(recomputed['expected'] - got)}, "
                                           f"extra {len(got - recomputed['expected'])}")
    assert (p["target_month"] == [madd(o, h) for o, h in zip(p["origin"], p["h"])]).all()
    assert np.allclose(p["actual"], p["actual_x"], rtol=0, atol=1e-9), "actual != panel value of the target month"
    assert np.allclose(p["scale"], p["scale_x"], rtol=1e-12, atol=0), "scale must use the months <= origin only"
    bad = defaultdict(list)
    for r in p[p["model"].isin(["naive", "ma3", "snaive12"])].itertuples(index=False):
        s = S[r.series_id]
        j = s["pos"][r.origin]
        if r.model == "naive":
            want, flag = s["y"][j], ""
        elif r.model == "ma3":
            want, flag = _ma3(s["y"], j), ""
        else:
            m12 = madd(r.origin, r.h - 12)
            want, flag = (s["y"][s["pos"][m12]], "") if m12 >= s["start"] else (s["y"][j], "snaive_fallback")
        if not close(r.pred, want) or r.flags != flag:
            bad[r.model].append((r.series_id, r.origin, r.h, r.pred, want, r.flags))
    assert not bad, {m: v[:3] for m, v in bad.items()}
    if {"ens", "ets", "lgbm", "ma3"} <= set(p["model"]):
        wide = p.pivot_table(index=["series_id", "origin", "h"], columns="model", values="pred", aggfunc="first")
        assert np.allclose(wide["ens"], (wide["ets"] + wide["lgbm"] + wide["ma3"]) / 3.0, rtol=1e-12, atol=1e-12)
    assert (p["pred"] >= 0).all() and np.isfinite(p["pred"]).all()


# ---------------------------------------------------------------------------
# B. metrics
# ---------------------------------------------------------------------------

def test_t13_metrics(recomputed, outputs, need):
    p = recomputed["p"].copy()
    a, f = p["actual_x"].to_numpy(float), p["pred"].to_numpy(float)
    p["ae"] = np.abs(a - f)
    p["se"] = (a - f) ** 2
    p["ase"] = p["ae"] / p["scale_x"]
    den = np.abs(a) + np.abs(f)
    p["sape"] = np.where(den == 0, 0.0, 2 * p["ae"] / np.where(den == 0, 1.0, den))
    p["le"] = np.log1p(a) - np.log1p(f)
    m = (p.groupby(["series_id", "h", "model"])
         .agg(n=("ae", "size"), mae=("ae", "mean"), mse=("se", "mean"), mase=("ase", "mean"), smape=("sape", "mean"),
              mle=("le", "mean"), group=("group", "first")).reset_index())
    m["rmse"] = np.sqrt(m.pop("mse"))
    got = pd.read_csv(need(outputs / "backtest_metrics.csv"), **RT)
    mm = m.merge(got, on=["series_id", "h", "model"], how="outer", suffixes=("", "_f"), indicator=True)
    assert (mm["_merge"] == "both").all(), "metric rows differ"
    assert (mm["n"] == mm["n_f"]).all() and (mm["group"] == mm["group_f"]).all()
    for c, cf in (("mae", "mae_f"), ("rmse", "rmse_f"), ("mase", "mase_f"), ("smape", "smape_f"),
                  ("mle", "mean_log_error")):
        assert np.allclose(mm[c], mm[cf], rtol=1e-9, atol=1e-12), f"metric {c} differs"


# ---------------------------------------------------------------------------
# C. final forecasts (independent LightGBM fit for the final origin), D. window sums
# ---------------------------------------------------------------------------

def _features(S: dict, categories: list[str]) -> pd.DataFrame:
    """SPEC §9.3 feature table (all series, all months), built here without sbai."""
    base = {}
    for sid, s in S.items():
        y = s["y"]
        n, L = len(y), np.log1p(y)
        b = {f"lag{k}": np.array([L[j - k + 1] if j - k + 1 >= 0 else np.nan for j in range(n)]) for k in range(1, 7)}
        ma3 = np.array([np.mean(y[max(0, j - 2): j + 1]) for j in range(n)])
        ma6 = np.array([np.mean(y[max(0, j - 5): j + 1]) if min(j + 1, 6) >= 3 else np.nan for j in range(n)])
        ma12 = np.array([np.mean(y[max(0, j - 11): j + 1]) if min(j + 1, 12) >= 6 else np.nan for j in range(n)])
        std6 = np.array([np.std(L[max(0, j - 5): j + 1]) if min(j + 1, 6) >= 3 else np.nan for j in range(n)])
        b.update({"ma3": ma3, "ma3_l": np.log1p(ma3), "ma6_l": np.log1p(ma6), "ma12_l": np.log1p(ma12), "std6": std6})
        b["mom1"], b["mom3"], b["dev6"] = b["lag1"] - b["lag2"], b["lag1"] - b["lag4"], b["lag1"] - b["ma6_l"]
        base[sid] = b
    exo = {"x_gs_personnel_lag1": ("gs:RU:personnel", "lag1"), "x_gs_personnel_mom3": ("gs:RU:personnel", "mom3"),
           "x_gs_artillery_lag1": ("gs:RU:artillery", "lag1"), "x_gs_uav_lag1": ("gs:RU:uav", "lag1")}
    frames = []
    for sid in sorted(S):
        s, b = S[sid], base[sid]
        src, side, cat = sid.split(":")
        d = {"series_id": sid, "month": s["months"], "pos": np.arange(len(s["months"])), "eligible": s["eligible"],
             "ma3": b["ma3"], **{c: b[c] for c in FEATURES if c in b}}
        d["category"] = pd.Categorical([cat] * len(s["months"]), categories=categories)
        d["group"] = pd.Categorical([s["group"]] * len(s["months"]), categories=GROUPS)
        for name, (ref, col) in exo.items():
            r = S[ref]
            d[name] = np.array([base[ref][col][r["pos"][m]] if m in r["pos"] else np.nan for m in s["months"]])
        # rev. 9 pair rule: gs:RU:c <-> oryx:UA:c (both sides of the same fight, same category)
        pair = {("gs", "RU"): f"oryx:UA:{cat}", ("oryx", "UA"): f"gs:RU:{cat}"}[(src, side)]
        d["x_pair_lag1"] = (np.log1p(np.array([S[pair]["y"][S[pair]["pos"][m]] if m in S[pair]["pos"] else np.nan
                                               for m in s["months"]]))
                            if pair in S else np.full(len(s["months"]), np.nan))
        frames.append(pd.DataFrame(d))
    return pd.concat(frames, ignore_index=True)


def _lgbm_final(S: dict, end: str, H: int, params: dict, categories: list[str]) -> dict:
    import lightgbm
    ft = _features(S, categories)
    elig = sorted(sid for sid, s in S.items() if s["eligible"])
    out = {}
    for h in range(1, H + 1):
        tgt = [S[sid]["pos"].get(madd(m, h)) for sid, m in zip(ft["series_id"], ft["month"])]
        y_t = np.array([S[sid]["y"][j] if j is not None else np.nan for sid, j in zip(ft["series_id"], tgt)])
        tr_mask = (ft["eligible"].to_numpy(bool) & (ft["pos"].to_numpy() >= 2)
                   & np.array([madd(m, h) <= end for m in ft["month"]]))
        tr = ft[tr_mask]
        z = np.log1p(y_t[tr_mask]) - np.log1p(tr["ma3"].to_numpy(float))
        assert np.isfinite(z).all()
        model = lightgbm.LGBMRegressor(**params)
        model.fit(tr[FEATURES], z)
        pr = ft[(ft["month"] == end) & ft["series_id"].isin(elig)]
        yhat = np.clip(np.expm1(model.predict(pr[FEATURES]) + np.log1p(pr["ma3"].to_numpy(float))), 0.0, None)
        out.update({(sid, h): float(v) for sid, v in zip(pr["series_id"], yhat)})
    return out


@pytest.fixture(scope="module")
def final_x(panel, fc, mappings):
    S, end = panel
    assert fc["final_model"] == "lgbm"
    H = max(int(h) for h in fc["horizons"])
    cats = sorted(set(mappings["gs_fields"]) | {c for c in mappings["oryx_types"].values() if c is not None})
    lg = _lgbm_final(S, end, H, dict(fc["lgbm"]), cats)
    out = {}
    for sid, s in S.items():
        for h in range(1, H + 1):
            if s["eligible"]:
                out[(sid, h)] = ("lgbm", lg[(sid, h)], "")
            else:
                out[(sid, h)] = ("ma3_fallback", float(np.mean(s["y"][-3:])), "insufficient_history")
    return out


def test_t13_final_forecasts(final_x, panel, outputs, need):
    S, end = panel
    got = pd.read_csv(need(outputs / "forecasts_monthly.csv"), dtype={"origin": str, "target_month": str,
                                                                      "flags": str}, **RT)
    assert list(got.columns) == ["series_id", "source", "side", "category", "origin", "h", "target_month", "model",
                                 "units", "eligible", "flags"]
    got["flags"] = got["flags"].fillna("")
    assert set(zip(got["series_id"], got["h"].astype(int))) == set(final_x) and len(got) == len(final_x)
    assert (got["origin"] == end).all()
    assert (got["target_month"] == [madd(end, int(h)) for h in got["h"]]).all()
    bad = []
    for r in got.itertuples(index=False):
        model, units, flags = final_x[(r.series_id, int(r.h))]
        ok = (r.model == model and close(r.units, units, 1e-9, 1e-9) and r.flags == flags
              and str(r.eligible) == str(S[r.series_id]["eligible"]))
        if not ok:
            bad.append((r.series_id, int(r.h), r.model, model, r.units, units, r.flags, flags))
    assert not bad, f"{len(bad)} final forecast rows differ, e.g. {bad[:3]}"
    # ONE model for every eligible series and horizon
    assert set(got.loc[got["eligible"].astype(str) == "True", "model"]) == {"lgbm"}
    assert set(got.loc[got["eligible"].astype(str) != "True", "model"]) <= {"ma3_fallback"}


def test_t13_window_sums(final_x, fc, outputs, need):
    got = pd.read_csv(need(outputs / "forecasts_windows.csv"), **RT)
    assert list(got.columns) == ["series_id", "source", "side", "category", "origin", "window", "units", "eligible"]
    windows = [int(w) for w in fc["report_windows"]]
    assert len(got) == len({sid for sid, _ in final_x}) * len(windows)
    for r in got.itertuples(index=False):
        want = float(np.sum([final_x[(r.series_id, h)][1] for h in range(1, int(r.window) + 1)]))
        assert close(r.units, want, 1e-9, 1e-9), f"{r.series_id} W={r.window}"
