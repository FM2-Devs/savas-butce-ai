"""T13 — independent recomputation of the forecasting stage from monthly_panel.csv (SPEC §18.4). Nothing from sbai is
imported: the rules of SPEC §9 / §18.1 are re-implemented here.

- every backtest row: the expected (series, origin, h, model) set, target month, actual, window (§18.1), scale
  (months <= origin only), naive / ma3 / snaive12 incl. the fallback flag, ens = mean(ets, lgbm, ma3);
- per-(series, h, model, window) metrics and the group means;
- the model selection with the tie-break order (selection window only);
- the production quantiles (selected model's residuals, most recent `conformal_window` with target <= end_month,
  own pool if >= min residuals, else the group pool);
- every final p10/p50/p90 in forecasts_monthly.csv: p50 of naive/ma3/snaive12 directly, of ets by an independent
  statsmodels fit, of lgbm by an independent LightGBM fit on an independently built feature table (SPEC §9.3), ens as
  their mean; p10/p90 from p50 and the recomputed quantiles; and the window sums in forecasts_windows.csv.
"""

import math
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
import pytest

RT = {"float_precision": "round_trip", "keep_default_na": False, "na_values": [""]}
TIE = 1e-12
GROUPS = ["gs_RU", "oryx_RU", "oryx_UA"]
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


def _window(origin, target, S):
    return "test" if origin >= S else ("selection" if target <= S else "excluded")


@pytest.fixture(scope="module")
def recomputed(cfg, fc, panel, preds):
    """Backtest rows with independently recomputed actual / window / scale (and the file's predictions)."""
    S, end = panel
    sel_end = madd(end, -int(fc["test_window_months"]))
    first = madd(cfg["panel"]["start_month"], int(fc["min_history_months"]) - 1)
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
        rows.append((s["y"][s["pos"][tm]] if tm in s["pos"] else math.nan, _window(r.origin, tm, sel_end),
                     _scale(s["y"], j), s["group"]))
    p["actual_x"], p["window_x"], p["scale_x"], p["group"] = zip(*rows)
    return {"p": p, "expected": expected, "S": sel_end, "end": end}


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
    assert (p["window"] == p["window_x"]).all(), "window labels differ from SPEC 18.1"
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
    wide = p.pivot_table(index=["series_id", "origin", "h"], columns="model", values="pred", aggfunc="first")
    assert np.allclose(wide["ens"], (wide["ets"] + wide["lgbm"] + wide["ma3"]) / 3.0, rtol=1e-12, atol=1e-12)
    assert (p["pred"] >= 0).all() and np.isfinite(p["pred"]).all()


# ---------------------------------------------------------------------------
# B. metrics, C. selection
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def metrics_x(recomputed):
    p = recomputed["p"]
    p = p[p["window_x"] != "excluded"].copy()
    a, f = p["actual_x"].to_numpy(float), p["pred"].to_numpy(float)
    p["ae"] = np.abs(a - f)
    p["se"] = (a - f) ** 2
    p["ase"] = p["ae"] / p["scale_x"]
    den = np.abs(a) + np.abs(f)
    p["sape"] = np.where(den == 0, 0.0, 2 * p["ae"] / np.where(den == 0, 1.0, den))
    p["le"] = np.log1p(a) - np.log1p(f)
    m = (p.groupby(["series_id", "h", "model", "window_x"])
         .agg(n=("ae", "size"), mae=("ae", "mean"), mse=("se", "mean"), mase=("ase", "mean"), smape=("sape", "mean"),
              mle=("le", "mean"), group=("group", "first")).reset_index().rename(columns={"window_x": "window"}))
    m["rmse"] = np.sqrt(m.pop("mse"))
    return m


def test_t13_metrics(metrics_x, outputs, need):
    got = pd.read_csv(need(outputs / "backtest_metrics.csv"), **RT)
    mm = metrics_x.merge(got, on=["series_id", "h", "model", "window"], how="outer", suffixes=("", "_f"),
                         indicator=True)
    assert (mm["_merge"] == "both").all(), "metric rows differ (excluded points must have no metrics)"
    assert (mm["n"] == mm["n_f"]).all()
    for c, cf in (("mae", "mae_f"), ("rmse", "rmse_f"), ("mase", "mase_f"), ("smape", "smape_f"),
                  ("mle", "mean_log_error")):
        assert np.allclose(mm[c], mm[cf], rtol=1e-9, atol=1e-12), f"metric {c} differs"
    grp = pd.read_csv(need(outputs / "backtest_metrics_group.csv"), **RT)
    gx = metrics_x.groupby(["group", "h", "model", "window"]).agg(mase_mean=("mase", "mean"), n_points=("n", "sum"),
                                                                  n_series=("series_id", "nunique")).reset_index()
    gm = gx.merge(grp, on=["group", "h", "model", "window"], how="outer", suffixes=("", "_f"), indicator=True)
    assert (gm["_merge"] == "both").all()
    assert np.allclose(gm["mase_mean"], gm["mase_mean_f"], rtol=1e-9, atol=1e-12)
    assert (gm["n_points"] == gm["n_points_f"]).all() and (gm["n_series"] == gm["n_series_f"]).all()


@pytest.fixture(scope="module")
def selection_x(metrics_x, fc, panel):
    S, _ = panel
    M = {(r.series_id, int(r.h), r.model, r.window): (int(r.n), float(r.mase)) for r in metrics_x.itertuples()}
    order = list(fc["tie_break_order"])
    out = {}
    for sid, s in S.items():
        if not s["eligible"]:
            continue
        for h in fc["horizons"]:
            q = {m: M[(sid, h, m, "selection")][1] for m in fc["candidates"]
                 if (sid, h, m, "selection") in M and M[(sid, h, m, "selection")][0] >= int(fc["min_selection_points"])}
            if not q:
                out[(sid, int(h))] = "ens"
                continue
            best = min(q.values())
            out[(sid, int(h))] = min((m for m in q if q[m] - best < TIE), key=order.index)
    return out, M


def test_t13_selection(selection_x, outputs, need):
    sel, M = selection_x
    got = pd.read_csv(need(outputs / "model_selection.csv"), **RT)
    assert set(zip(got["series_id"], got["h"].astype(int))) == set(sel) and len(got) == len(sel)
    for r in got.itertuples(index=False):
        k = (r.series_id, int(r.h))
        m = sel[k]
        assert r.selected_model == m, f"{k}: selected {r.selected_model}, recomputed {m}"
        n_sel, sel_mase = M.get((*k, m, "selection"), (0, math.nan))
        n_test, test_sel = M.get((*k, m, "test"), (0, math.nan))
        naive, ma3 = M[(*k, "naive", "test")][1], M[(*k, "ma3", "test")][1]
        assert close(r.sel_mase, sel_mase, 1e-9) and close(r.test_mase_selected, test_sel, 1e-9)
        assert close(r.test_mase_naive, naive, 1e-9) and close(r.test_mase_ma3, ma3, 1e-9)
        skill = 1 - test_sel / naive if naive > 0 else math.nan     # undefined when naive is perfect
        assert close(r.skill_vs_naive, skill, 1e-9, 1e-12)
        assert int(r.n_selection_points) == n_sel and int(r.n_test_points) == n_test


# ---------------------------------------------------------------------------
# D. production quantiles
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def quantiles_x(recomputed, selection_x, fc, panel):
    sel, _ = selection_x
    S, end = panel
    p = recomputed["p"]
    chosen = p[[sel.get((s, h)) == m for s, h, m in zip(p["series_id"], p["h"], p["model"])]]
    res = defaultdict(list)       # (series, h) -> [(target, residual)] over ALL windows (§18.1: pools unchanged)
    for r in chosen.itertuples(index=False):
        res[(r.series_id, r.h)].append((r.target_month, math.log1p(r.actual_x) - math.log1p(r.pred)))
    members = defaultdict(list)
    for (sid, h), v in res.items():
        v.sort()
        members[(S[sid]["group"], h)].append(sid)
    W, n_min, (ql, qh) = int(fc["conformal_window"]), int(fc["min_residuals_for_series_interval"]), \
        fc["interval_quantiles"]

    def recent(sid, h):
        return [e for t, e in res.get((sid, h), []) if t <= end][-W:]

    out = {}
    for (sid, h) in sel:
        own = recent(sid, h)
        if len(own) >= n_min:
            q = np.quantile(own, [ql, qh])
            out[(sid, h)] = (float(q[0]), float(q[1]), "own", len(own))
            continue
        pool = [e for sj in members[(S[sid]["group"], h)] for e in recent(sj, h)]
        if len(pool) >= n_min:
            q = np.quantile(pool, [ql, qh])
            out[(sid, h)] = (float(q[0]), float(q[1]), "group", len(pool))
        else:
            out[(sid, h)] = (math.nan, math.nan, "none", len(pool))
    return out


def test_t13_production_quantiles(quantiles_x, outputs, need):
    got = pd.read_csv(need(outputs / "model_selection.csv"), dtype={"basis_prod": str}, **RT)
    for r in got.itertuples(index=False):
        lo, hi, basis, n = quantiles_x[(r.series_id, int(r.h))]
        assert r.basis_prod == basis and int(r.n_resid_prod) == n, f"{r.series_id} h={r.h}: pool differs"
        assert close(r.q_lo, lo, 0, 1e-12) and close(r.q_hi, hi, 0, 1e-12), f"{r.series_id} h={r.h}: quantiles"


# ---------------------------------------------------------------------------
# E. final forecasts (independent ETS and LightGBM fits for the final origin), F. window sums
# ---------------------------------------------------------------------------

def _ets_final(y: np.ndarray, H: int) -> dict:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    fallback, cap = float(np.mean(y[-3:])), 10.0 * float(np.max(y))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ExponentialSmoothing(np.log1p(y.astype(float)), trend="add", damped_trend=True, seasonal=None,
                                       initialization_method="estimated").fit(optimized=True)
            f = np.asarray(fit.forecast(H), dtype=float)
    except Exception:
        return {h: (fallback, "ets_fallback:fit_error") for h in range(1, H + 1)}
    out = {}
    with np.errstate(over="ignore", invalid="ignore"):
        for h in range(1, H + 1):
            v = float(np.expm1(f[h - 1]))
            if not math.isfinite(v):
                out[h] = (fallback, "ets_fallback:non_finite")
            elif max(v, 0.0) > cap:
                out[h] = (fallback, "ets_fallback:too_large")
            else:
                out[h] = (max(v, 0.0), "")
    return out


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
        pair = f"oryx:{'UA' if side == 'RU' else 'RU'}:{cat}" if src == "oryx" else f"oryx:RU:{cat}"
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
def final_x(panel, fc, mappings, selection_x, quantiles_x):
    S, end = panel
    sel, _ = selection_x
    H = max(int(h) for h in fc["horizons"])
    cats = sorted(set(mappings["gs_fields"]) | {c for c in mappings["oryx_types"].values() if c is not None})
    lg = _lgbm_final(S, end, H, dict(fc["lgbm"]), cats)
    out = {}
    for sid, s in S.items():
        y = s["y"]
        ma3 = float(np.mean(y[-3:]))
        if not s["eligible"]:
            for h in range(1, H + 1):
                out[(sid, h)] = ("ma3_fallback", math.nan, ma3, math.nan, "insufficient_history")
            continue
        ets = _ets_final(y, H)
        for h in range(1, H + 1):
            m12 = madd(end, h - 12)
            cand = {"naive": (float(y[-1]), ""), "ma3": (ma3, ""),
                    "snaive12": (float(y[s["pos"][m12]]), "") if m12 >= s["start"] else (float(y[-1]),
                                                                                        "snaive_fallback"),
                    "ets": ets[h], "lgbm": (lg[(sid, h)], ""),
                    "ens": ((ets[h][0] + lg[(sid, h)] + ma3) / 3.0, ets[h][1])}
            model = sel[(sid, h)]
            p50, flag = cand[model]
            lo, hi, basis, _ = quantiles_x[(sid, h)]
            flags = [flag] if flag else []
            if basis == "none":
                p10 = p90 = math.nan
                flags.append("no_interval")
            else:
                p10 = max(0.0, math.expm1(math.log1p(p50) + lo))
                p90 = math.expm1(math.log1p(p50) + hi)
                if basis == "group":
                    flags.append("interval_group")
            out[(sid, h)] = (model, p10, p50, p90, ";".join(flags))
    return out


def test_t13_final_forecasts(final_x, panel, fc, outputs, need):
    S, end = panel
    got = pd.read_csv(need(outputs / "forecasts_monthly.csv"), dtype={"origin": str, "target_month": str,
                                                                      "flags": str}, **RT)
    got["flags"] = got["flags"].fillna("")
    assert set(zip(got["series_id"], got["h"].astype(int))) == set(final_x) and len(got) == len(final_x)
    assert (got["origin"] == end).all()
    assert (got["target_month"] == [madd(end, int(h)) for h in got["h"]]).all()
    bad = []
    for r in got.itertuples(index=False):
        model, p10, p50, p90, flags = final_x[(r.series_id, int(r.h))]
        ok = (r.model == model and close(r.p50, p50, 1e-9, 1e-9) and close(r.p10, p10, 1e-9, 1e-9)
              and close(r.p90, p90, 1e-9, 1e-9) and r.flags == flags
              and str(r.eligible) == str(S[r.series_id]["eligible"]))
        if not ok:
            bad.append((r.series_id, int(r.h), r.model, model, r.p50, p50, r.p10, p10, r.p90, p90, r.flags, flags))
    assert not bad, f"{len(bad)} final forecast rows differ, e.g. {bad[:3]}"
    used = set(got.loc[got["eligible"].astype(str) == "True", "model"])
    assert {"lgbm", "ets"} <= used, "the final forecasts should exercise the ETS and LightGBM recomputation"


def test_t13_window_sums(final_x, fc, outputs, need):
    got = pd.read_csv(need(outputs / "forecasts_windows.csv"), **RT)
    windows = [int(w) for w in fc["report_windows"]]
    assert len(got) == len({sid for sid, _ in final_x}) * len(windows)
    for r in got.itertuples(index=False):
        rows = [final_x[(r.series_id, h)] for h in range(1, int(r.window) + 1)]
        for i, q in ((1, "p10"), (2, "p50"), (3, "p90")):
            want = float(np.sum([x[i] for x in rows]))        # comonotone sum; NaN propagates
            assert close(getattr(r, f"units_{q}"), want, 1e-9, 1e-9), f"{r.series_id} W={r.window} {q}"
