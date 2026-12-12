"""Shared fixtures. Tests use ONLY the real fetched data (data/raw) and the build outputs derived from it.

The recomputations in these tests are deliberately independent of the sbai package (they re-read the raw
files with json/csv and re-implement the SPEC rules) so that they can catch bugs in the pipeline.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TOTAL_RE = re.compile(r"\d+(?:\.0+)?")   # SPEC §7: type_total "12" or "12.0"


# ---------------------------------------------------------------------------
# Month helpers (pure Python, independent of sbai.yardimci)
# ---------------------------------------------------------------------------

def madd(m: str, k: int) -> str:
    i = int(m[:4]) * 12 + int(m[5:7]) - 1 + k
    return f"{i // 12:04d}-{i % 12 + 1:02d}"


def mrange(first: str, last: str) -> list[str]:
    out, m = [], first
    while m <= last:
        out.append(m)
        m = madd(m, 1)
    return out


def mend(m: str) -> date:
    return date.fromisoformat(madd(m, 1) + "-01") - timedelta(days=1)


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def cfg() -> dict:
    return yaml.safe_load((ROOT / "config" / "default.yaml").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def mappings(cfg) -> dict:
    return yaml.safe_load((ROOT / cfg["paths"]["mappings"]).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def raw_dir(cfg) -> Path:
    raw = ROOT / cfg["paths"]["raw"]
    if not raw.is_dir():
        pytest.skip(f"{raw} is missing: run `python -I -m sbai fetch` first (tests use real data only)")
    return raw


@pytest.fixture(scope="session")
def manifest(raw_dir) -> dict:
    p = raw_dir / "MANIFEST.json"
    if not p.is_file():
        pytest.fail(f"{p} is missing although {raw_dir} exists: re-run `python -I -m sbai fetch`")
    return json.loads(p.read_text(encoding="utf-8"))


def require(path: Path) -> Path:
    if not path.is_file():
        pytest.fail(f"{path} is missing: run the pipeline first (`python -I -m sbai all`, or the step that "
                    f"writes this file: build for data/, backtest/forecast/plan/report for outputs/)")
    return path


@pytest.fixture(scope="session")
def need():
    """need(path) -> path, failing with a clear message if a build output is missing."""
    return require


@pytest.fixture(scope="session")
def interim(cfg, raw_dir) -> Path:
    return ROOT / cfg["paths"]["interim"]


@pytest.fixture(scope="session")
def processed(cfg, raw_dir) -> Path:
    return ROOT / cfg["paths"]["processed"]


@pytest.fixture(scope="session")
def outputs(cfg, raw_dir) -> Path:
    return ROOT / cfg["paths"]["outputs"]


# Final forecasts: one file per side (rusya = gs:RU:*, ukrayna = oryx:UA:*), Rusya first
FORECAST_SIDE_FILES = {"windows": {"RU": "rusya_kayip_tahmini.csv", "UA": "ukrayna_kayip_tahmini.csv"},
                       "monthly": {"RU": "rusya_kayip_tahmini_aylik.csv", "UA": "ukrayna_kayip_tahmini_aylik.csv"}}


def read_side_forecasts(outputs: Path, kind: str, **kw) -> pd.DataFrame:
    """Both per-side forecast files of one kind, concatenated; each file must hold exactly its own side's rows."""
    frames = []
    for side, name in FORECAST_SIDE_FILES[kind].items():
        df = pd.read_csv(require(outputs / name), **kw)
        assert len(df) and set(df["side"]) == {side}, f"{name} must contain only side {side} rows"
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


@pytest.fixture(scope="session")
def side_forecasts(outputs):
    """side_forecasts(kind, **read_csv_kw): both per-side forecast files of kind 'windows' or 'monthly'."""
    return lambda kind, **kw: read_side_forecasts(outputs, kind, **kw)


@pytest.fixture(scope="session")
def quality(processed) -> dict:
    return json.loads(require(processed / "veri_kalite_raporu.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def gs_data_dir(cfg, raw_dir) -> Path:
    return raw_dir / cfg["sources"]["gs"]["id"] / "data"


@pytest.fixture(scope="session")
def oryx_files(cfg, raw_dir) -> list[Path]:
    d = raw_dir / cfg["sources"]["oryx"]["id"] / cfg["sources"]["oryx"]["sparse_path"].strip("/")
    files = sorted(d.glob("*.csv"))
    if not files:
        pytest.fail(f"No Oryx CSV files in {d}: re-run `python -I -m sbai fetch`")
    return files


@pytest.fixture(scope="session")
def oryx_rows(oryx_files) -> list[tuple[str, str, str, str]]:
    """Every row of every Oryx file as (file date, country, raw equipment_type, raw type_total) strings."""
    rows = []
    for p in oryx_files:
        with open(p, newline="", encoding="utf-8-sig") as fh:
            reader = csv.reader(fh)
            header = next(reader)
            ic, ie, it = header.index("country"), header.index("equipment_type"), header.index("type_total")
            for r in reader:
                rows.append((p.stem, r[ic], r[ie], r[it]))
    return rows


@pytest.fixture(scope="session")
def norm_name():
    """Independent re-implementation of the SPEC §7 name normalisation."""
    return lambda s: " ".join(s.lower().split())


# ---------------------------------------------------------------------------
# Independent recomputations from the raw files (shared by T4, T5)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def end_month_raw(cfg, mappings, gs_data_dir, oryx_files) -> str:
    """SPEC §8 end_month = min over sources of the last complete month, recomputed from the raw files.
    GS: latest M with a record within tolerance of month_end(M) (per file, min over files);
    Oryx: latest M with a file dated month_end(M)."""
    tol = cfg["panel"]["month_end_tolerance_days"]

    def gs_last(dates: list[str]) -> str:
        have, m = set(dates), max(dates)[:7]
        while m >= min(dates)[:7]:
            end = mend(m)
            if any((end - timedelta(days=k)).isoformat() in have for k in range(tol + 1)):
                return m
            m = madd(m, -1)
        raise AssertionError("no complete GS month")

    gs = min(gs_last([r["date"] for r in json.loads((gs_data_dir / fn).read_text(encoding="utf-8"))])
             for fn in sorted({s["file"] for s in mappings["gs_fields"].values()}))
    stems = {p.stem for p in oryx_files}
    oryx = max(m for m in mrange(min(stems)[:7], max(stems)[:7]) if mend(m).isoformat() in stems)
    return min(gs, oryx)


@pytest.fixture(scope="session")
def gs_indep(cfg, mappings, gs_data_dir, end_month_raw) -> dict[str, list[tuple[str, float]]]:
    """SPEC §6 recomputed in pure Python from the raw JSON: category -> [(month, raw_value)] from the first month
    with both month-end cumulatives defined to end_month (a later NaN is kept as None)."""
    tol = cfg["panel"]["month_end_tolerance_days"]
    recs = {fn: {date.fromisoformat(r["date"]): r for r in json.loads((gs_data_dir / fn).read_text(encoding="utf-8"))}
            for fn in sorted({s["file"] for s in mappings["gs_fields"].values()})}
    corr = json.loads((gs_data_dir / "russia_losses_equipment_correction.json").read_text(encoding="utf-8"))

    def value(rec: dict, spec: dict) -> float | None:
        def present(fields):
            return all(rec.get(f) is not None for f in fields)
        if present(spec["primary"]):
            v = float(sum(rec[f] for f in spec["primary"]))
        elif spec.get("fallback") and present(spec["fallback"]):
            v = float(sum(rec[f] for f in spec["fallback"]))
        else:
            return None
        return v + sum(rec[f] for f in spec.get("add_if_present", []) if rec.get(f) is not None)

    def cum_end(by_date: dict, m: str):
        end = mend(m)
        cands = [d for d in by_date if end - timedelta(days=tol) <= d <= end]
        return (max(cands), by_date[max(cands)]) if cands else (None, None)

    out = {}
    for cat, spec in mappings["gs_fields"].items():
        by_date = {d: value(r, spec) for d, r in recs[spec["file"]].items()}
        fields = [f for f, c in mappings["gs_correction_fields"].items() if c == cat]
        deltas = [(date.fromisoformat(r["date"]), float(r[f])) for r in corr for f in fields if r.get(f) is not None]
        rows = []
        for m in mrange(cfg["panel"]["start_month"], end_month_raw):
            d0, c0 = cum_end(by_date, madd(m, -1))
            d1, c1 = cum_end(by_date, m)
            if c0 is None or c1 is None:
                rows.append((m, None))
                continue
            rows.append((m, c1 - c0 - sum(x for cd, x in deltas if d0 < cd <= d1)))
        first = next(i for i, (_, raw) in enumerate(rows) if raw is not None)
        out[cat] = rows[first:]
    return out


@pytest.fixture(scope="session")
def oryx_indep(cfg, mappings, oryx_rows, norm_name, end_month_raw) -> dict:
    """SPEC §7 + §17.3 (rev. 4) recomputed from the raw byType rows:
    dates, pairs, daily flows and event rows per (side, category), monthly raw values over the natural series range,
    and the duplicate groups {(date, country, name): [type_total in file order]}."""
    types, garbage = mappings["oryx_types"], set(mappings["oryx_known_garbage"])
    c2s, renames = mappings["oryx_country_to_side"], mappings.get("oryx_renames") or {}
    dates = sorted({d for d, *_ in oryx_rows})
    side_names = {d: defaultdict(set) for d in dates}      # names_t(s): mapped names incl. null
    by_key = defaultdict(list)                              # (date, country, name) -> totals (file order)
    for d, country, raw_name, raw_total in oryx_rows:
        n = norm_name(raw_name)
        if n == "" or n.startswith("losses") or n in garbage:
            continue
        assert n in types, f"unmapped Oryx name {n!r} ({d})"
        side_names[d][c2s[country]].add(n)
        if types[n] is None:
            continue
        t = raw_total.strip()
        assert TOTAL_RE.fullmatch(t), f"{d} {country} {n!r}: type_total {raw_total!r} is not an integer"
        by_key[(d, country, n)].append(int(t.split(".")[0]))
    totals = {d: defaultdict(dict) for d in dates}          # (side, category) -> {name: max total}
    for (d, country, n), vals in by_key.items():
        totals[d][(c2s[country], types[n])][n] = max(vals)
    pairs = sorted({k for d in dates for k in totals[d]})

    flows = {p: {} for p in pairs}
    events = {p: {} for p in pairs}
    d_sums = {p: {} for p in pairs}
    for t0, t1 in zip(dates, dates[1:]):
        for side, cat in pairs:
            prev, cur = totals[t0].get((side, cat), {}), totals[t1].get((side, cat), {})
            side_change = side_names[t1].get(side, set()) != side_names[t0].get(side, set())
            d_sum = sum(cur.values()) - sum(prev.values())
            d_sums[(side, cat)][t1] = d_sum
            new, gone = set(cur) - set(prev), set(prev) - set(cur)
            if not new and not gone:
                d_cont, d_rename, d = d_sum, 0, d_sum
            else:
                d_cont = sum(cur[r] - prev[r] for r in set(cur) & set(prev))
                d_rename = sum(cur[renames[o]] - prev[o] for o in gone if renames.get(o) in new)
                d = d_cont + d_rename
            flow = max(d, 0) if side_change else d
            flows[(side, cat)][t1] = flow
            if new or gone or flow != d:
                events[(side, cat)][t1] = {"side_level_change": side_change, "d_sum": d_sum, "d_cont": d_cont,
                                           "d_rename": d_rename, "d": d, "flow": flow, "new_types": sorted(new),
                                           "gone_types": sorted(gone)}

    have = set(dates)
    missing = [m for m in mrange(madd(cfg["panel"]["start_month"], -1), end_month_raw) if mend(m).isoformat() not in have]
    assert not missing, f"no Oryx file for the month end of {missing} (SPEC §17.4)"
    monthly = {}
    for p in pairs:
        by_month = defaultdict(int)
        for d, f in flows[p].items():
            by_month[d[:7]] += f
        start = None
        for m in mrange(cfg["panel"]["start_month"], end_month_raw):
            if totals[mend(madd(m, -1)).isoformat()].get(p):   # >= 1 raw type on the day before M's first day
                start = m
                break
        if start is not None:
            monthly[p] = [(m, by_month[m]) for m in mrange(start, end_month_raw)]
    return {"dates": dates, "pairs": pairs, "flows": flows, "events": events, "d_sum": d_sums, "monthly": monthly,
            "duplicates": {k: v for k, v in by_key.items() if len(v) > 1}}
