"""SPEC §7 — Oryx ingestion (leedrake5/russia-ukraine data/byType daily snapshots, both sides).

Each file data/byType/YYYY-MM-DD.csv is one cumulative snapshot; the filename date is authoritative.
Daily flows are differences of consecutive snapshots per (side, canonical category). On days where the
set of raw type names of a category changes (taxonomy change) only the continuing names are differenced.
"""

from __future__ import annotations

import csv
import math
import re
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from sbai.ayarlar import Settings, normalize_oryx_name
from sbai.veri_indirme import oryx_csv_files
from sbai.yardimci import SbaiError, log, month_add, month_end_date, month_of, month_range, month_start_date

REQUIRED_COLUMNS = ("country", "equipment_type", "type_total")
_FILE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})\.csv")
_TOTAL_RE = re.compile(r"(\d+)(?:\.0+)?")
NAME_SEP = "|"   # separator for new_types / gone_types in the events CSV


@dataclass
class OryxData:
    dates: list[date]
    # per file index: (side, category) -> {normalised raw name: type_total}
    snapshots: list[dict[tuple[str, str], dict[str, int]]]
    pairs: list[tuple[str, str]]                       # (side, category) present on at least one day
    # per file index: side -> all valid normalised names of that side (mapped incl. null; SPEC §17.3 names_t(s))
    side_names: list[dict[str, frozenset]] = field(default_factory=list)
    gaps: list[dict] = field(default_factory=list)     # {after, before, missing_days}
    n_rows: int = 0
    n_kept_rows: int = 0
    skipped: dict = field(default_factory=dict)        # reason -> {name: count}
    duplicates: list[dict] = field(default_factory=list)


def _parse_total(s: str, where: str) -> int:
    t = s.strip()
    m = _TOTAL_RE.fullmatch(t)
    if not m:
        raise SbaiError(f"{where}: type_total {s!r} is not an integer (accepted forms: '12' or '12.0')")
    return int(m.group(1))


def _try_total(s: str | None) -> int | None:
    if s is None:
        return None
    m = _TOTAL_RE.fullmatch(s.strip())
    return int(m.group(1)) if m else None


def _file_date(p: Path) -> date:
    m = _FILE_RE.fullmatch(p.name)
    if not m:
        raise SbaiError(f"Oryx file name {p.name!r} is not YYYY-MM-DD.csv")
    try:
        return date.fromisoformat(m.group(1))
    except ValueError as exc:
        raise SbaiError(f"Oryx file name {p.name!r} is not a valid date") from exc


def load_oryx(settings: Settings) -> OryxData:
    files = oryx_csv_files(settings)
    if not files:
        raise SbaiError(f"No Oryx CSV files under {settings.raw_dir('oryx')} (run `python -I -m sbai fetch`)")
    dated = sorted(((_file_date(p), p) for p in files), key=lambda x: x[0])
    for i in range(1, len(dated)):
        if dated[i][0] == dated[i - 1][0]:
            raise SbaiError(f"Two Oryx files for the same date {dated[i][0]}")

    m = settings.mappings
    oryx_types: dict = m["oryx_types"]
    garbage = set(m["oryx_known_garbage"])
    c2s: dict = m["oryx_country_to_side"]

    skipped: dict[str, dict[str, int]] = {"empty": defaultdict(int), "losses_prefix": defaultdict(int),
                                          "known_garbage": defaultdict(int), "mapped_null": defaultdict(int)}
    unknown: dict[tuple[str, str], dict] = {}
    duplicates: list[dict] = []
    snapshots: list[dict[tuple[str, str], dict[str, int]]] = []
    side_names: list[dict[str, frozenset]] = []
    n_rows = n_kept = 0

    for d, path in dated:
        per_key: dict[tuple[str, str], int] = {}
        dup_vals: dict[tuple[str, str], list[int]] = {}
        names_today: dict[str, set] = defaultdict(set)
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            cols = reader.fieldnames or []
            miss = [c for c in REQUIRED_COLUMNS if c not in cols]
            if miss:
                raise SbaiError(f"{path.name}: required column(s) {miss} missing (columns: {cols})")
            for lineno, row in enumerate(reader, start=2):
                n_rows += 1
                where = f"{path.name} record {lineno - 1}"
                country, raw_name, raw_total = row["country"], row["equipment_type"], row["type_total"]
                if country is None or raw_name is None or raw_total is None:
                    raise SbaiError(f"{where}: short row {row!r}")
                if country not in c2s:
                    raise SbaiError(f"{where}: unknown country {country!r} (not in mappings.oryx_country_to_side)")
                name = normalize_oryx_name(raw_name)
                if name == "":
                    skipped["empty"][name] += 1
                    continue
                if name.startswith("losses"):
                    skipped["losses_prefix"][name] += 1
                    continue
                if name in garbage:
                    skipped["known_garbage"][name] += 1
                    continue
                if name in oryx_types and oryx_types[name] is None:
                    skipped["mapped_null"][name] += 1
                    names_today[c2s[country]].add(name)
                    continue
                if name not in oryx_types:
                    u = unknown.setdefault((country, name), {"country": country, "name": name, "first_date": d,
                                                             "last_date": d, "days": set(), "max_total": None})
                    u["last_date"] = d
                    u["days"].add(d)
                    t = _try_total(raw_total)
                    if t is not None and (u["max_total"] is None or t > u["max_total"]):
                        u["max_total"] = t
                    continue
                total = _parse_total(raw_total, where)
                names_today[c2s[country]].add(name)
                key = (country, name)
                if key in per_key:
                    dup_vals.setdefault(key, [per_key[key]]).append(total)
                    per_key[key] = max(per_key[key], total)
                else:
                    per_key[key] = total
                n_kept += 1
        for (country, name), vals in dup_vals.items():
            duplicates.append({"date": d.isoformat(), "country": country, "name": name, "n_rows": len(vals),
                               "values": vals, "kept": max(vals)})
        snap: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
        for (country, name), total in per_key.items():
            side, cat = c2s[country], oryx_types[name]
            if name in snap[(side, cat)]:
                raise SbaiError(f"{path.name}: name {name!r} occurs for two countries mapped to side {side}")
            snap[(side, cat)][name] = total
        snapshots.append(dict(snap))
        side_names.append({sd: frozenset(v) for sd, v in names_today.items()})

    if unknown:
        lines = [f"  country={u['country']!r} name={u['name']!r} first={u['first_date']} last={u['last_date']} "
                 f"n_days={len(u['days'])} max_total={u['max_total']}"
                 for u in sorted(unknown.values(), key=lambda x: (x["country"], x["name"]))]
        raise SbaiError(f"Oryx: {len(unknown)} unknown equipment type name(s) (not in mappings.oryx_types, "
                        "oryx_known_garbage, empty or 'losses*'):\n" + "\n".join(lines))

    dates = [d for d, _ in dated]
    gaps = []
    for i in range(1, len(dates)):
        delta = (dates[i] - dates[i - 1]).days
        if delta != 1:
            missing = [(dates[i - 1] + timedelta(days=k)).isoformat() for k in range(1, delta)]
            gaps.append({"after": dates[i - 1].isoformat(), "before": dates[i].isoformat(), "missing_days": missing})
            log.warning("Oryx: gap of %d missing day(s) between %s and %s; the next diff spans the gap",
                        delta - 1, dates[i - 1], dates[i])
    pairs = sorted({k for snap in snapshots for k in snap})
    log.info("Oryx: %d files %s..%s, %d rows (%d kept), %d duplicate groups, %d gaps, %d (side, category) pairs",
             len(dates), dates[0], dates[-1], n_rows, n_kept, len(duplicates), len(gaps), len(pairs))
    return OryxData(dates=dates, snapshots=snapshots, pairs=pairs, side_names=side_names, gaps=gaps,
                    n_rows=n_rows, n_kept_rows=n_kept,
                    skipped={k: dict(sorted(v.items())) for k, v in skipped.items()}, duplicates=duplicates)


# ---------------------------------------------------------------------------
# Daily flows with the taxonomy-change rule
# ---------------------------------------------------------------------------

EVENT_COLUMNS = ["side", "category", "date", "side_level_change", "d_sum", "d_cont", "d_rename", "d", "flow",
                 "new_types", "gone_types"]


def daily_flows(od: OryxData, renames: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Flow for every (side, category) pair and every file date from the 2nd file on, plus event rows (SPEC §17.3).

    d = change of the category sum if its set of type names is unchanged; otherwise the change over the continuing
    names plus, for each verified pure rename (mappings.oryx_renames, old gone / new appeared the same day),
    total_new(t) - total_old(t-1). On a side-level taxonomy-change day (the side's set of valid names, incl. lists
    mapped to null, differs from the previous file) flow = max(d, 0) for every category of that side, else flow = d.
    """
    flows, events = [], []
    for side, cat in od.pairs:
        for t in range(1, len(od.dates)):
            prev = od.snapshots[t - 1].get((side, cat), {})
            cur = od.snapshots[t].get((side, cat), {})
            side_change = od.side_names[t].get(side, frozenset()) != od.side_names[t - 1].get(side, frozenset())
            d_sum = sum(cur.values()) - sum(prev.values())
            tp, tc = set(prev), set(cur)
            types_changed = tc != tp
            if not types_changed:
                d_cont, d_rename, d = d_sum, 0, d_sum
            else:
                d_cont = sum(cur[r] - prev[r] for r in tc & tp)
                pairs = [(old, renames[old]) for old in sorted(tp - tc) if renames.get(old) in tc - tp]
                d_rename = sum(cur[new] - prev[old] for old, new in pairs)
                d = d_cont + d_rename
            flow = max(d, 0) if side_change else d
            if types_changed or flow != d:
                events.append({"side": side, "category": cat, "date": od.dates[t].isoformat(),
                               "side_level_change": side_change, "d_sum": d_sum, "d_cont": d_cont,
                               "d_rename": d_rename, "d": d, "flow": flow,
                               "new_types": NAME_SEP.join(sorted(tc - tp)),
                               "gone_types": NAME_SEP.join(sorted(tp - tc))})
            flows.append({"side": side, "category": cat, "date": od.dates[t].isoformat(), "flow": flow})
    fdf = pd.DataFrame(flows, columns=["side", "category", "date", "flow"])
    edf = pd.DataFrame(events, columns=EVENT_COLUMNS)
    return fdf, edf


def check_month_end_files(od: OryxData, start_month: str, end_month: str) -> None:
    """SPEC §17.4: a file must exist for month_end(M) for every M in [start_month - 1, end_month]."""
    have = set(od.dates)
    missing = [m for m in month_range(month_add(start_month, -1), end_month) if month_end_date(m) not in have]
    if missing:
        raise SbaiError("Oryx: no snapshot file for the month end of " + ", ".join(
            f"{m} ({month_end_date(m)})" for m in missing))


def last_complete_month(od: OryxData) -> str:
    """Latest month M with a file dated month_end(M)."""
    have = set(od.dates)
    m = month_of(od.dates[-1])
    first = month_of(od.dates[0])
    while m >= first:
        if month_end_date(m) in have:
            return m
        m = month_add(m, -1)
    raise SbaiError("Oryx: no month has a file for its month end")


def series_start(od: OryxData, side: str, cat: str, start_month: str, end_month: str) -> str | None:
    """First month M >= start_month with >= 1 raw type of (side, cat) present on the day before M's first day.

    If there is no file for that day (gap), the latest earlier snapshot is the state on that day (logged).
    """
    for m in month_range(start_month, end_month):
        day_before = month_start_date(m) - timedelta(days=1)
        i = bisect_right(od.dates, day_before) - 1
        if i < 0:
            continue
        if od.dates[i] != day_before:
            log.warning("Oryx: no file for %s; using the snapshot of %s for the series-start rule",
                        day_before, od.dates[i])
        if od.snapshots[i].get((side, cat)):
            return m
    return None


def oryx_monthly(od: OryxData, flows: pd.DataFrame, start_month: str, end_month: str) -> pd.DataFrame:
    months_with_files = {month_of(d) for d in od.dates}
    fl = flows.assign(month=flows["date"].str.slice(0, 7))
    sums = fl.groupby(["side", "category", "month"], sort=True)["flow"].sum()
    rows = []
    for side, cat in od.pairs:
        start = series_start(od, side, cat, start_month, end_month)
        if start is None:
            log.warning("Oryx %s %s: no series start in %s..%s; not part of the panel", side, cat,
                        start_month, end_month)
            continue
        for m in month_range(start, end_month):
            if m not in months_with_files:
                raise SbaiError(f"Oryx {side} {cat}: no snapshot file at all in month {m} (inside the series range)")
            raw = float(sums.get((side, cat, m), 0))
            rows.append({"source": "oryx", "side": side, "category": cat, "month": m,
                         "value": max(raw, 0.0), "raw_value": raw})
    return pd.DataFrame(rows, columns=["source", "side", "category", "month", "value", "raw_value"])


def oryx_partial_month(od: OryxData, flows: pd.DataFrame, end_month: str) -> list[dict]:
    pm = month_add(end_month, 1)
    in_pm = [d for d in od.dates if month_of(d) == pm]
    fl = flows[flows["date"].str.slice(0, 7) == pm]
    sums = fl.groupby(["side", "category"])["flow"].sum()
    rows = []
    for side, cat in od.pairs:
        if not in_pm:
            rows.append({"side": side, "category": cat, "month": pm, "flow_so_far": math.nan,
                         "days_covered": 0, "last_date": None})
            continue
        rows.append({"side": side, "category": cat, "month": pm,
                     "flow_so_far": float(sums.get((side, cat), 0)),
                     "days_covered": (in_pm[-1] - month_end_date(end_month)).days,
                     "last_date": in_pm[-1].isoformat()})
    return rows


def oryx_source_info(od: OryxData) -> dict:
    missing = [d for g in od.gaps for d in g["missing_days"]]
    return {"first_date": od.dates[0].isoformat(), "last_date": od.dates[-1].isoformat(),
            "n_files": len(od.dates), "n_rows": od.n_rows, "n_kept_rows": od.n_kept_rows,
            "missing_dates": missing, "gaps": od.gaps}
