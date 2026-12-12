"""T9 — planner (SPEC §11): for every window (single scenario, rev. 6), sum of threat = kappa x sum of the enemy's priced value
(enemy = GS only, rev. 9; rel. tol 1e-9) and sum of replacement = sum of the own priced value; additionally every category's replacement and
threat are recomputed here from eslestirmeler.yaml (replacement_map, threat_map), and kappa from resmi_butceler.csv."""

import csv
import math

import pandas as pd
import pytest

REL = 1e-9


@pytest.fixture(scope="module")
def tables(outputs, need):
    read = lambda f: pd.read_csv(need(outputs / f), keep_default_na=False, na_values=[""])  # noqa: E731
    return read("ukrayna_butce_ihtiyaci.csv"), read("rusya_kayip_degeri.csv"), read("ukrayna_kayip_degeri.csv")


@pytest.fixture(scope="module")
def kappa(root, cfg):
    year = str(cfg["planner"]["kappa_year"])
    with open(root / cfg["paths"]["official_budgets"], newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["measure"] == "sipri_milex" and r["period"] == year]
    val = {r["country"]: float(r["value"]) for r in rows}
    assert len(rows) == 2 and set(val) == {"UKR", "RUS"}
    return val["UKR"] / val["RUS"]


def _close(a, b):
    return math.isclose(float(a), float(b), rel_tol=REL, abs_tol=1e-9)


def _priced_values(tab, source, side, W, col):
    sub = tab[(tab["source"] == source) & (tab["side"] == side) & (tab["window"] == W) & (tab["category"] != "TOTAL")
              & (tab["priced"].astype(str) == "True")]
    vals = dict(zip(sub["category"], sub[col].astype(float)))
    assert vals and all(math.isfinite(v) for v in vals.values())
    return vals


def test_t9_kappa(cfg, tables, kappa):
    need, _, _ = tables
    assert cfg["planner"]["kappa"] == "auto"
    assert round(kappa, 6) == 0.442632    # SPEC §11: 84.1 / 190
    assert all(_close(k, kappa) for k in need["kappa"])


def test_t9_threat_and_replacement_sums(cfg, mappings, tables, kappa):
    need, enemy, own = tables
    # rev. 9: the enemy value always comes from GS; the enemy_source option is gone
    assert "enemy_source" not in cfg["planner"]
    enemy_source = "gs"
    assert set(enemy["source"]) == {"gs"}, "rusya_kayip_degeri.csv must contain GS rows only"
    ids = [c["id"] for c in mappings["own_budget_categories"]]
    assert list(need.columns) == ["window", "category_id", "name_tr", "replacement_usd_m", "threat_usd_m",
                                  "need_usd_m", "share", "kappa"]
    assert sorted(need["window"].unique()) == sorted(int(w) for w in cfg["forecast"]["report_windows"])
    for W, g in need.groupby("window"):
        s = "value_usd_m"
        assert g["category_id"].tolist() == ids
        ev = _priced_values(enemy, enemy_source, cfg["project"]["enemy_side"], W, s)
        ov = _priced_values(own, "oryx", cfg["project"]["own_side"], W, s)
        # SPEC T9
        assert _close(g["threat_usd_m"].sum(), kappa * sum(ev.values())), f"W={W}: sum threat != kappa x enemy"
        assert _close(g["replacement_usd_m"].sum(), sum(ov.values())), f"W={W}: sum replacement != own value"
        # per category, from the mappings
        repl = {j: sum(v for c, v in ov.items() if mappings["replacement_map"][c] == j) for j in ids}
        thr = {j: kappa * sum(w * ev[c] for c, row in mappings["threat_map"].items() if c in ev
                              for jj, w in row.items() if jj == j) for j in ids}
        assert set(ev) <= set(mappings["threat_map"]) and set(ov) <= set(mappings["replacement_map"])
        for r in g.itertuples(index=False):
            assert _close(r.replacement_usd_m, repl[r.category_id]), f"W={W} {r.category_id}: replacement"
            assert _close(r.threat_usd_m, thr[r.category_id]), f"W={W} {r.category_id}: threat"
            assert _close(r.need_usd_m, r.replacement_usd_m + r.threat_usd_m)
            assert _close(r.share, r.need_usd_m / g["need_usd_m"].sum())
        assert _close(g["share"].sum(), 1.0)
