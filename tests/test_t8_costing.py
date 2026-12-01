"""T8 — costing (SPEC §10): value = units x unit_cost for priced categories, NaN for unpriced ones (excluded from
the TOTAL rows); minfin 2026-11-24 totals / GS cumulative (latest record <= 2026-11-24) within 0.5 % of
unit_costs.csv. Everything is recomputed here from forecasts_windows.csv, the reference CSVs and the raw GS JSON."""

import csv
import json
import math
from datetime import date

import pandas as pd
import pytest

REL = 1e-12   # products of two floats read back from lossless CSVs
REL_SUM = 1e-9


@pytest.fixture(scope="module")
def unit_costs(root, cfg):
    with open(root / cfg["paths"]["unit_costs"], newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    out = {}
    for r in rows:
        priced = r["priced"].strip().lower() == "true"
        out[r["category"]] = (float(r["unit_cost_usd_m"]) if priced else None, priced,
                              {s.strip() for s in r["applies_to"].split(";")})
    return out


def _read(path):
    return pd.read_csv(path, keep_default_na=False, na_values=[""], dtype={"origin": str})


def _close(a, b, rel):
    return math.isclose(float(a), float(b), rel_tol=rel, abs_tol=1e-12)


@pytest.mark.parametrize("fname,selectors", [
    ("enemy_spending_forecast.csv", [("gs", "RU"), ("oryx", "RU")]),
    ("own_loss_forecast.csv", [("oryx", "UA")]),
])
def test_t8_value_equals_units_times_unit_cost(fname, selectors, outputs, need, unit_costs, cfg):
    tab = _read(need(outputs / fname))
    win = _read(need(outputs / "forecasts_windows.csv")).set_index(["series_id", "window"])
    mult = cfg["costing"]["sensitivity_multipliers"]
    assert sorted(set(zip(tab["source"], tab["side"]))) == sorted(selectors)
    for source, side in selectors:
        sub = tab[(tab["source"] == source) & (tab["side"] == side)]
        body = sub[sub["category"] != "TOTAL"]
        # every forecast series of this (source, side) and every report window is costed exactly once
        want = {(s, int(w)) for s, w in win.index if s.startswith(f"{source}:{side}:")}
        assert set(zip(body["series_id"], body["window"])) == want and len(body) == len(want)
        assert sorted(body["window"].unique()) == sorted(cfg["forecast"]["report_windows"])
        for r in body.itertuples(index=False):
            cost, priced, sides = unit_costs[r.category]
            w = win.loc[(r.series_id, r.window)]
            for q in ("p10", "p50", "p90"):
                assert _close(getattr(r, f"units_{q}"), w[f"units_{q}"], REL) or (
                    math.isnan(getattr(r, f"units_{q}")) and math.isnan(w[f"units_{q}"]))
            assert str(r.priced) == str(priced)
            if priced:
                assert side in sides, f"{r.category} is priced but not for side {side}"
                assert _close(r.unit_cost_usd_m, cost, REL)
                for q in ("p10", "p50", "p90"):
                    units, value = getattr(r, f"units_{q}"), getattr(r, f"value_{q}")
                    if math.isnan(units):   # e.g. no interval for an ineligible series: NaN propagates
                        assert math.isnan(value)
                    else:
                        assert _close(value, units * cost, REL), f"{r.series_id} W={r.window} {q}: value != units x cost"
                assert _close(r.value_p50_low, r.value_p50 * mult[0], REL)
                assert _close(r.value_p50_high, r.value_p50 * mult[1], REL)
            else:
                for c in ("unit_cost_usd_m", "value_p10", "value_p50", "value_p90", "value_p50_low", "value_p50_high"):
                    assert math.isnan(getattr(r, c)), f"{r.series_id}: unpriced category must have NaN {c}"
                assert "unpriced" in r.flags.split(";")
        # one TOTAL row per window = sum of the priced rows only
        for W, g in body.groupby("window"):
            t = sub[(sub["category"] == "TOTAL") & (sub["window"] == W)]
            assert len(t) == 1
            pr = g[g["priced"].astype(str) == "True"]
            for c in ("value_p10", "value_p50", "value_p90", "value_p50_low", "value_p50_high"):
                assert _close(t[c].iat[0], pr[c].sum(), REL_SUM), f"{source}:{side} W={W}: TOTAL {c}"
            unpriced = sorted(g.loc[g["priced"].astype(str) != "True", "category"])
            if unpriced:
                assert f"excludes_unpriced={'|'.join(unpriced)}" in t["flags"].iat[0]


def _gs_cumulative(mappings, gs_data_dir, cat, ref: date) -> tuple[str, float]:
    spec = mappings["gs_fields"][cat]
    recs = json.loads((gs_data_dir / spec["file"]).read_text(encoding="utf-8"))
    rec = max((r for r in recs if date.fromisoformat(r["date"]) <= ref), key=lambda r: r["date"])
    if all(rec.get(f) is not None for f in spec["primary"]):
        v = sum(rec[f] for f in spec["primary"])
    else:
        assert spec.get("fallback") and all(rec.get(f) is not None for f in spec["fallback"])
        v = sum(rec[f] for f in spec["fallback"])
    v += sum(rec[f] for f in spec.get("add_if_present", []) if rec.get(f) is not None)
    return rec["date"], float(v)


def test_t8_unit_costs_match_minfin_totals(root, cfg, mappings, gs_data_dir, unit_costs):
    with open(root / cfg["paths"]["minfin_totals"], newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["reference_date"] == "2026-11-24"]
    assert len(rows) >= 10
    ref = date(2026, 11, 24)
    for r in rows:
        cat = r["category"]
        rec_date, cum = _gs_cumulative(mappings, gs_data_dir, cat, ref)
        implied = float(r["total_cost_usd_m"]) / cum
        cost, priced, _ = unit_costs[cat]
        assert priced, f"{cat}: minfin total exists but the category is unpriced"
        assert abs(implied / cost - 1) <= 0.005, \
            f"{cat}: minfin {r['total_cost_usd_m']} / GS {cum:.0f} ({rec_date}) = {implied:.6g} vs unit_costs {cost}"
