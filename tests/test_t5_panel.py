"""T5 — panel integrity: contiguous months per series, no NaN in range, values >= 0, end_month recomputed from raw
matches, gs:RU:ugv ineligible, no Oryx UAV series, only the Oryx sides of panel.oryx_sides (rev. 9: UA); and (SPEC §17.7) EVERY panel series-month (value, raw_value)
and every series start (incl. overrides) equals an independent recomputation from the raw files (GS: fixture
`gs_indep`, Oryx: fixture `oryx_indep`, both in conftest.py), with eligibility computed after the overrides."""

import math

import numpy as np
import pandas as pd
import pytest


@pytest.fixture(scope="module")
def panel(processed, need):
    return pd.read_csv(need(processed / "aylik_kayip_paneli.csv"), dtype={"month": str})


@pytest.fixture(scope="module")
def expected(cfg, gs_indep, oryx_indep, end_month_raw):
    """series_id -> [(month, raw_value)] after the series start overrides, plus the natural starts."""
    exp = {f"gs:RU:{cat}": rows for cat, rows in gs_indep.items()}
    sides = cfg["panel"]["oryx_sides"]   # rev. 9: Oryx only for the own side
    exp.update({f"oryx:{side}:{cat}": rows for (side, cat), rows in oryx_indep["monthly"].items() if side in sides})
    natural = {sid: rows[0][0] for sid, rows in exp.items()}
    for sid, first in (cfg["panel"].get("series_start_overrides") or {}).items():
        # SPEC §17.5: an override must name a known series and lie in [natural start, end_month]
        assert sid in exp, f"override for unknown series {sid}"
        assert natural[sid] <= first <= end_month_raw, f"{sid}: override {first} outside {natural[sid]}..{end_month_raw}"
        exp[sid] = [r for r in exp[sid] if r[0] >= first]
    return exp, natural


def test_t5_panel_integrity(cfg, mappings, panel, oryx_rows, norm_name, quality, end_month_raw):
    assert list(panel.columns) == ["series_id", "source", "side", "category", "month", "value", "raw_value",
                                   "eligible"]
    min_hist = cfg["forecast"]["min_history_months"]

    # end_month recomputed from the raw data
    end_month = end_month_raw
    assert quality["end_month"] == end_month
    assert panel["month"].max() == end_month

    assert panel[["value", "raw_value"]].notna().all().all(), "NaN inside a series range"
    assert (panel["value"] >= 0).all()
    assert np.allclose(panel["value"], panel["raw_value"].clip(lower=0), rtol=0, atol=1e-9)

    for sid, g in panel.groupby("series_id"):
        src, side, cat = sid.split(":")
        assert (g["source"] == src).all() and (g["side"] == side).all() and (g["category"] == cat).all()
        months = g["month"].tolist()
        expected = [str(p) for p in pd.period_range(months[0], end_month, freq="M")]
        assert months == expected, f"{sid}: months are not contiguous up to end_month"
        assert months[0] >= cfg["panel"]["start_month"]
        assert g["eligible"].nunique() == 1
        assert bool(g["eligible"].iat[0]) == (len(g) >= min_hist), f"{sid}: eligible flag inconsistent"
        assert not g.duplicated("month").any()

    ugv = panel[panel["series_id"] == "gs:RU:ugv"]
    assert len(ugv) > 0 and not ugv["eligible"].any(), "gs:RU:ugv must be ineligible"

    # series start overrides (SPEC rev. 2 §8)
    starts = panel.groupby("series_id")["month"].min()
    assert "oryx:RU:uav" not in starts and "oryx:UA:uav" not in starts, "Oryx UAV series are excluded (rev. 8)"
    overrides = cfg["panel"].get("series_start_overrides") or {}
    for sid, first in overrides.items():
        assert starts[sid] == first, f"{sid}: panel starts {starts[sid]}, override {first}"
    logged = {r["series_id"]: r for r in quality["series_start_overrides"]}
    assert set(logged) == set(overrides)
    for sid, r in logged.items():
        assert r["override_start"] == overrides[sid]
        assert r["n_dropped_months"] == len(r["dropped"])
        assert all(d["month"] < overrides[sid] for d in r["dropped"])

    # every GS category and every Oryx (side, category) found in the raw data is in the panel
    gs_ids = {f"gs:RU:{c}" for c in mappings["gs_fields"]}
    assert set(panel.loc[panel["source"] == "gs", "series_id"]) == gs_ids
    c2s, types = mappings["oryx_country_to_side"], mappings["oryx_types"]
    oryx_ids = {f"oryx:{c2s[c]}:{types[norm_name(n)]}" for _, c, n, _ in oryx_rows
                if types.get(norm_name(n)) is not None and c2s[c] in cfg["panel"]["oryx_sides"]}
    assert set(panel.loc[panel["source"] == "oryx", "series_id"]) == oryx_ids

    # rev. 9: enemy (RU) losses only from GS, own (UA) losses only from Oryx; no oryx:RU series anywhere
    assert cfg["panel"]["oryx_sides"] == [cfg["project"]["own_side"]] == ["UA"]
    assert not panel["series_id"].str.startswith("oryx:RU:").any(), "oryx:RU series must not be in the panel"
    assert set(zip(panel["source"], panel["side"])) == {("gs", "RU"), ("oryx", "UA")}


def test_t5_every_series_month_matches_raw_recomputation(cfg, panel, expected):
    exp, _ = expected
    assert set(panel["series_id"]) == set(exp), "panel series differ from the independent recomputation"
    n = 0
    for sid, g in panel.groupby("series_id", sort=True):
        rows = exp[sid]
        assert all(raw is not None for _, raw in rows), f"{sid}: NaN inside the recomputed series range"
        assert g["month"].tolist() == [m for m, _ in rows], f"{sid}: months / series start differ"
        # SPEC §18.4: tolerances on parsed floats (integer counts: any real difference is >= 1)
        bad = [(m, got_r, want_r) for (m, want_r), got_r in zip(rows, g["raw_value"].tolist())
               if not math.isclose(got_r, want_r, rel_tol=1e-12, abs_tol=1e-9)]
        assert not bad, f"{sid}: raw_value differs from the raw recomputation, e.g. {bad[:5]}"
        bad = [(m, got_v) for (m, want_r), got_v in zip(rows, g["value"].tolist())
               if not math.isclose(got_v, max(want_r, 0), rel_tol=1e-12, abs_tol=1e-9)]
        assert not bad, f"{sid}: value != max(recomputed raw_value, 0), e.g. {bad[:5]}"
        n += len(g)
    assert n == len(panel)


def test_t5_series_starts_and_eligibility_after_overrides(cfg, panel, expected, quality):
    exp, natural = expected
    min_hist = cfg["forecast"]["min_history_months"]
    overrides = cfg["panel"].get("series_start_overrides") or {}
    starts = panel.groupby("series_id")["month"].min()
    eligible = panel.groupby("series_id")["eligible"].first()
    q_series = {r["series_id"]: r for r in quality["series"]}
    for sid, rows in exp.items():
        want_start = overrides.get(sid, natural[sid])
        assert starts[sid] == want_start == rows[0][0], f"{sid}: start {starts[sid]} != {want_start}"
        # eligibility is computed AFTER the overrides (SPEC §17.5)
        assert bool(eligible[sid]) == (len(rows) >= min_hist), f"{sid}: eligibility not based on {len(rows)} months"
        q = q_series[sid]
        assert (q["start"], q["n_months"], q["eligible"]) == (want_start, len(rows), len(rows) >= min_hist)
    for sid in overrides:
        assert {r["series_id"]: r["natural_start"] for r in quality["series_start_overrides"]}[sid] == natural[sid]
    assert sorted(s for s in exp if len(exp[s]) < min_hist) == ["gs:RU:ugv"], "expected only gs:RU:ugv ineligible"
