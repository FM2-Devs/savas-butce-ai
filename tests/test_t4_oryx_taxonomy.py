"""T4 — Oryx daily flow rule (SPEC §17.3, rev. 4), recomputed independently from the raw byType rows (fixture
`oryx_indep` in conftest.py) for ALL (side, category) pairs of the raw files (20, both sides): the daily flows and
the taxonomy-event rows equal the ingest output; the monthly aggregation equals it for the sides in
`panel.oryx_sides` (rev. 9: own side only), and the other sides have no monthly rows; on non-event days the flow equals d_sum; on event days it equals
max(d, 0) on side-level taxonomy-change days and d otherwise. Also the duplicate rule (SPEC §7): every duplicate
(country, name) group inside one file keeps the max type_total, and the counts equal the quality report."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[1]
_CFG = yaml.safe_load((_ROOT / "config" / "default.yaml").read_text(encoding="utf-8"))
_MAP = yaml.safe_load((_ROOT / _CFG["paths"]["mappings"]).read_text(encoding="utf-8"))
SIDES = sorted(set(_MAP["oryx_country_to_side"].values()))
CATEGORIES = sorted({c for c in _MAP["oryx_types"].values() if c is not None})
PAIRS = [(s, c) for s in SIDES for c in CATEGORIES]
ORYX_SIDES = list(_CFG["panel"]["oryx_sides"])   # rev. 9: sides that become monthly series (own side)
EVENT_COLUMNS = ["side", "category", "date", "side_level_change", "d_sum", "d_cont", "d_rename", "d", "flow",
                 "new_types", "gone_types"]


@pytest.fixture(scope="module")
def flows_csv(interim, need):
    return pd.read_csv(need(interim / "oryx_gunluk_kayip_akisi.csv"), dtype={"date": str})


@pytest.fixture(scope="module")
def events_csv(interim, need):
    return pd.read_csv(need(interim / "oryx_sinif_degisiklikleri.csv"), dtype={"date": str}, keep_default_na=False)


@pytest.fixture(scope="module")
def monthly_csv(interim, need):
    return pd.read_csv(need(interim / "ukrayna_aylik_kayip_oryx.csv"), dtype={"month": str})


def _split(s):
    return sorted(s.split("|")) if isinstance(s, str) and s else []


def _int(v) -> int:
    """A parsed count as int: it must be integral within 1e-9 (no truncation of e.g. 2.9999 to 2; SPEC §18.4)."""
    f = float(v)
    assert abs(f - round(f)) <= 1e-9, f"non-integer count {v!r}"
    return int(round(f))


def test_t4_all_pairs_and_event_counts(oryx_indep, flows_csv, events_csv, quality):
    assert len(PAIRS) == 20   # rev. 8: oryx RU/UA uav excluded
    assert oryx_indep["pairs"] == PAIRS, "the raw data does not contain exactly the 20 (side, category) pairs"
    assert sorted(set(zip(flows_csv["side"], flows_csv["category"]))) == PAIRS
    assert list(events_csv.columns) == EVENT_COLUMNS
    n_events = sum(len(v) for v in oryx_indep["events"].values())
    te = quality["taxonomy_events"]
    assert len(events_csv) == n_events == te["count"]
    assert te["n_floored"] == sum(1 for v in oryx_indep["events"].values() for e in v.values() if e["flow"] != e["d"])
    assert te["n_side_level_change"] == sum(1 for v in oryx_indep["events"].values() for e in v.values()
                                            if e["side_level_change"])
    # every flow row is a (pair, date) for the 2nd file on
    assert len(flows_csv) == len(PAIRS) * (len(oryx_indep["dates"]) - 1)


@pytest.mark.parametrize("side,cat", PAIRS, ids=[f"{s}-{c}" for s, c in PAIRS])
def test_t4_daily_flows_and_events(side, cat, oryx_indep, flows_csv, events_csv):
    want_flows = oryx_indep["flows"][(side, cat)]
    want_events = oryx_indep["events"][(side, cat)]
    got = flows_csv[(flows_csv["side"] == side) & (flows_csv["category"] == cat)]
    got_flows = dict(zip(got["date"], (_int(v) for v in got["flow"])))
    assert len(got_flows) == len(got), f"{side} {cat}: duplicate dates in oryx_gunluk_kayip_akisi.csv"
    bad = sorted(d for d in set(want_flows) | set(got_flows) if want_flows.get(d) != got_flows.get(d))
    assert not bad, (f"{side} {cat}: daily flows differ from the independent recomputation on {len(bad)} day(s), "
                     f"e.g. {[(d, got_flows.get(d), want_flows.get(d)) for d in bad[:5]]}")

    gev = events_csv[(events_csv["side"] == side) & (events_csv["category"] == cat)]
    got_events = {r.date: {"side_level_change": str(r.side_level_change) == "True", "d_sum": _int(r.d_sum),
                           "d_cont": _int(r.d_cont), "d_rename": _int(r.d_rename), "d": _int(r.d),
                           "flow": _int(r.flow), "new_types": _split(r.new_types), "gone_types": _split(r.gone_types)}
                  for r in gev.itertuples(index=False)}
    assert len(got_events) == len(gev), f"{side} {cat}: duplicate event dates"
    assert got_events == want_events, f"{side} {cat}: taxonomy events differ from the independent recomputation"

    d_sum = oryx_indep["d_sum"][(side, cat)]
    for d, f in got_flows.items():
        e = got_events.get(d)
        if e is None:   # category types unchanged and no floor applied: the plain category-sum change
            assert f == d_sum[d], f"{side} {cat} {d}: non-event flow {f} != d_sum {d_sum[d]}"
        else:
            assert f == e["flow"], f"{side} {cat} {d}: events CSV flow differs from the daily flow"
            assert e["d_sum"] == d_sum[d]
            assert f == (max(e["d"], 0) if e["side_level_change"] else e["d"]), f"{side} {cat} {d}: rule violated"
            if not e["new_types"] and not e["gone_types"]:
                assert e["d"] == e["d_sum"], f"{side} {cat} {d}: unchanged types but d != d_sum"
            else:
                assert e["d"] == e["d_cont"] + e["d_rename"]


@pytest.mark.parametrize("side,cat", PAIRS, ids=[f"{s}-{c}" for s, c in PAIRS])
def test_t4_monthly_aggregation_and_start(side, cat, oryx_indep, monthly_csv):
    """ukrayna_aylik_kayip_oryx.csv (natural series ranges, before panel overrides) = monthly sums of the daily flows, from the
    first month with >= 1 raw type on the day before its first day; value = max(raw_value, 0)."""
    want = oryx_indep["monthly"].get((side, cat))
    assert want is not None, f"{side} {cat}: no series start in the raw data"
    got = monthly_csv[(monthly_csv["side"] == side) & (monthly_csv["category"] == cat)].reset_index(drop=True)
    if side not in ORYX_SIDES:
        assert got.empty, f"{side} {cat}: side not in panel.oryx_sides but has monthly rows"
        return
    assert (got["source"] == "oryx").all()
    assert got["month"].tolist() == [m for m, _ in want], f"{side} {cat}: months differ"
    assert np.allclose(got["raw_value"].to_numpy(float), [raw for _, raw in want], rtol=0, atol=1e-9), \
        f"{side} {cat}: raw_value differs"
    assert np.allclose(got["value"].to_numpy(float), [max(raw, 0) for _, raw in want], rtol=0, atol=1e-9), \
        f"{side} {cat}: value != max(raw_value, 0)"


def test_t4_monthly_only_oryx_sides(monthly_csv, quality):
    """rev. 9: ukrayna_aylik_kayip_oryx.csv holds only the sides in panel.oryx_sides (UA); the quality report says so."""
    assert ORYX_SIDES == ["UA"]
    assert sorted(monthly_csv["side"].unique()) == ORYX_SIDES
    assert quality["oryx_sides"]["kept"] == ORYX_SIDES
    assert quality["oryx_sides"]["dropped"] == sorted(set(SIDES) - set(ORYX_SIDES)) == ["RU"]


def test_t4_duplicate_rule(oryx_indep, quality):
    """Every duplicate (country, name) group inside one file keeps the max type_total; counts equal the quality
    report. (The max is also what the flow recomputation above uses, so the daily flows confirm it was applied.)"""
    dup = oryx_indep["duplicates"]
    q = quality["duplicates"]
    assert q["count_groups"] == len(dup)
    assert q["count_extra_rows"] == sum(len(v) - 1 for v in dup.values())
    got = {(r["date"], r["country"], r["name"]): r for r in q["rows"]}
    assert set(got) == set(dup), "duplicate groups differ from the independent recomputation"
    for k, vals in dup.items():
        r = got[k]
        assert r["values"] == vals and r["n_rows"] == len(vals), f"{k}: reported values differ"
        assert r["kept"] == max(vals), f"{k}: kept {r['kept']} is not the max of {vals}"
    # the rule matters on the real data: some groups have different values (so max != first/last)
    assert any(len(set(v)) > 1 for v in dup.values())
