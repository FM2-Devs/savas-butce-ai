"""SPEC §6 — General Staff (GS) ingestion: daily cumulative claims -> monthly flows.

Inputs (data/raw/gs_petroivaniuk/data/): russia_losses_equipment.json, russia_losses_personnel.json
(lists of daily cumulative records keyed by 'date') and russia_losses_equipment_correction.json
(dated correction deltas). Nothing is imputed: an undefined value stays NaN.
"""

from __future__ import annotations

import json
import math
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from sbai.ayarlar import Settings
from sbai.yardimci import (SbaiError, log, month_add, month_end_date, month_of, month_range,
                        month_start_date)

NAN = float("nan")
DATE_KEY = "date"


@dataclass
class GsData:
    categories: list[str]
    file_dates: dict[str, list[date]]            # file name -> sorted unique record dates
    cat_file: dict[str, str]                     # category -> file name
    values: dict[str, dict[date, float]]         # category -> record date -> cumulative (NaN = undefined)
    corrections: list[dict]                      # one row per (date, field): date, field, category, delta
    ignored_fields: dict[str, dict[str, dict]] = field(default_factory=dict)   # mappings.gs_ignored_fields seen

    def corr_for(self, category: str) -> list[tuple[date, float]]:
        return [(c["date"], c["delta"]) for c in self.corrections if c["category"] == category]


# ---------------------------------------------------------------------------
# Loading / validation
# ---------------------------------------------------------------------------

def _parse_date(v: object, where: str) -> date:
    if not isinstance(v, str):
        raise SbaiError(f"{where}: 'date' must be an ISO date string, got {v!r}")
    try:
        return date.fromisoformat(v)
    except ValueError as exc:
        raise SbaiError(f"{where}: 'date' {v!r} is not an ISO date") from exc


def _num(v: object, where: str) -> float | None:
    """A loss value must be a number or absent (None/missing)."""
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SbaiError(f"{where}: value {v!r} is not a number")
    f = float(v)
    if not math.isfinite(f):
        raise SbaiError(f"{where}: value {v!r} is not finite")
    return f


def load_records(path: Path) -> tuple[list[date], list[dict]]:
    if not path.is_file():
        raise SbaiError(f"GS file missing: {path} (run `python -I -m sbai fetch`)")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SbaiError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise SbaiError(f"{path}: expected a non-empty JSON list of records")
    dates: list[date] = []
    for i, rec in enumerate(data):
        if not isinstance(rec, dict) or "date" not in rec:
            raise SbaiError(f"{path.name}[{i}]: record is not an object with a 'date' key")
        dates.append(_parse_date(rec["date"], f"{path.name}[{i}]"))
    for i in range(1, len(dates)):
        if dates[i] == dates[i - 1]:
            raise SbaiError(f"{path.name}: duplicate date {dates[i]}")
        if dates[i] < dates[i - 1]:
            raise SbaiError(f"{path.name}: dates not sorted ({dates[i - 1]} then {dates[i]})")
    return dates, data


def _field_inventory(records: list[dict], used: set[str]) -> dict[str, dict]:
    """Every field of the records other than 'date' and the `used` fields: n_records, first/last date, value types."""
    inv: dict[str, dict] = {}
    for rec in records:
        for k, v in rec.items():
            if k == DATE_KEY or k in used:
                continue
            e = inv.setdefault(k, {"n_records": 0, "first_date": rec["date"], "last_date": rec["date"],
                                   "value_types": set()})
            e["n_records"] += 1
            e["last_date"] = rec["date"]
            e["value_types"].add(type(v).__name__)
    for e in inv.values():
        e["value_types"] = sorted(e["value_types"])
    return inv


def load_gs(settings: Settings) -> GsData:
    src = settings.source("gs")
    base = settings.raw_dir("gs")
    files_by_name = {Path(f).name: base / f for f in src["files"]}
    gs_fields: dict = settings.mappings["gs_fields"]
    corr_map: dict = settings.mappings["gs_correction_fields"]

    correction_name = "russia_losses_equipment_correction.json"
    data_files = sorted({spec["file"] for spec in gs_fields.values()})
    if correction_name not in files_by_name:
        raise SbaiError(f"Config: sources.gs.files must include {correction_name}")

    file_dates: dict[str, list[date]] = {}
    file_records: dict[str, list[dict]] = {}
    for fn in data_files:
        file_dates[fn], file_records[fn] = load_records(files_by_name[fn])
        log.info("GS %s: %d records %s..%s", fn, len(file_dates[fn]), file_dates[fn][0], file_dates[fn][-1])

    values: dict[str, dict[date, float]] = {}
    cat_file: dict[str, str] = {}
    used_by_file: dict[str, set[str]] = {fn: set() for fn in data_files}
    for cat, spec in gs_fields.items():
        fn = spec["file"]
        cat_file[cat] = fn
        primary, fallback, extra = spec["primary"], spec.get("fallback"), spec.get("add_if_present", [])
        used_by_file[fn].update(primary, fallback or [], extra)
        series: dict[date, float] = {}
        n_defined = 0
        for d, rec in zip(file_dates[fn], file_records[fn]):
            where = f"{fn} {d}"
            pv = [_num(rec.get(f), f"{where} field {f!r}") for f in primary]
            if all(v is not None for v in pv):
                val = sum(pv)
            elif fallback:
                fv = [_num(rec.get(f), f"{where} field {f!r}") for f in fallback]
                val = sum(fv) if all(v is not None for v in fv) else NAN
            else:
                val = NAN
            if not math.isnan(val):
                for f in extra:
                    ev = _num(rec.get(f), f"{where} field {f!r}")
                    if ev is not None:
                        val += ev
                n_defined += 1
            series[d] = val
        if n_defined == 0:
            raise SbaiError(f"GS category {cat!r}: fields {primary} (fallback {fallback}) never present in {fn}")
        values[cat] = series

    # SPEC §17.2: every field must be 'date', used by gs_fields, or listed in gs_ignored_fields
    ignored_names = set(settings.mappings.get("gs_ignored_fields") or [])
    c_dates, c_records = load_records(files_by_name[correction_name])
    inventories = {fn: _field_inventory(file_records[fn], used_by_file[fn]) for fn in data_files}
    inventories[correction_name] = _field_inventory(c_records, set(corr_map))
    unknown = [(fn, k, e) for fn, inv in inventories.items() for k, e in inv.items() if k not in ignored_names]
    if unknown:
        raise SbaiError("GS: unknown field(s) (neither used by mappings.gs_fields / gs_correction_fields nor listed "
                        "in mappings.gs_ignored_fields):\n" + "\n".join(
                            f"  {fn}: {k!r} in {e['n_records']} records {e['first_date']}..{e['last_date']} "
                            f"(types {e['value_types']})" for fn, k, e in unknown))
    ignored = {fn: inv for fn, inv in inventories.items() if inv}
    for fn, inv in ignored.items():
        for k, e in inv.items():
            log.info("GS %s: ignored field %r (%d records %s..%s, types %s)", fn, k, e["n_records"],
                     e["first_date"], e["last_date"], e["value_types"])

    # corrections: every other field is a mapped correction field with a numeric delta
    corrections: list[dict] = []
    for d, rec in zip(c_dates, c_records):
        for k, v in rec.items():
            if k == DATE_KEY or k in ignored_names:
                continue
            delta = _num(v, f"{correction_name} {d} field {k!r}")
            if delta is None:
                continue
            corrections.append({"date": d, "field": k, "category": corr_map[k], "delta": delta})
    log.info("GS corrections: %d records, %d non-null field deltas", len(c_records), len(corrections))
    return GsData(categories=list(gs_fields.keys()), file_dates=file_dates, cat_file=cat_file,
                  values=values, corrections=corrections, ignored_fields=ignored)


# ---------------------------------------------------------------------------
# Month-end cumulative and monthly flows
# ---------------------------------------------------------------------------

def month_end_record(dates: list[date], m: str, tol: int) -> date | None:
    """Latest record date d with month_end(m) - tol <= d <= month_end(m), else None."""
    end = month_end_date(m)
    i = bisect_right(dates, end) - 1
    if i >= 0 and dates[i] >= end - timedelta(days=tol):
        return dates[i]
    return None


def last_complete_month(dates: list[date], tol: int) -> str:
    """Latest month M with a record within tolerance of month_end(M)."""
    m = month_of(dates[-1])
    first = month_of(dates[0])
    while m >= first:
        if month_end_record(dates, m, tol) is not None:
            return m
        m = month_add(m, -1)
    raise SbaiError("GS: no month has a record within tolerance of its month end")


def gs_last_complete_month(gs: GsData, tol: int) -> str:
    return min(last_complete_month(ds, tol) for ds in gs.file_dates.values())


def _corr_sum(corr: list[tuple[date, float]], lo: date, hi: date) -> tuple[float, int]:
    sel = [delta for cd, delta in corr if lo < cd <= hi]
    return float(sum(sel)), len(sel)


def gs_monthly(gs: GsData, start_month: str, end_month: str, tol: int) -> pd.DataFrame:
    """Rows for every category from its first non-NaN month to end_month (NaN kept if it occurs later)."""
    rows = []
    for cat in gs.categories:
        dates = gs.file_dates[gs.cat_file[cat]]
        vals = gs.values[cat]
        corr = gs.corr_for(cat)
        cat_rows = []
        for m in month_range(start_month, end_month):
            d_prev = month_end_record(dates, month_add(m, -1), tol)
            d_cur = month_end_record(dates, m, tol)
            if d_prev is None or d_cur is None:
                raw, csum = NAN, NAN
            else:
                csum, _ = _corr_sum(corr, d_prev, d_cur)
                raw = vals[d_cur] - vals[d_prev] - csum   # NaN propagates if a cum_end is NaN
            cat_rows.append({"source": "gs", "side": "RU", "category": cat, "month": m,
                             "value": max(raw, 0.0) if not math.isnan(raw) else NAN,
                             "raw_value": raw, "corrections_applied": csum,
                             "d_prev": d_prev, "d_cur": d_cur})
        first = next((i for i, r in enumerate(cat_rows) if not math.isnan(r["raw_value"])), None)
        if first is None:
            raise SbaiError(f"GS category {cat!r}: no month in {start_month}..{end_month} has both month-end "
                            f"cumulatives defined")
        rows.extend(cat_rows[first:])
    df = pd.DataFrame(rows)
    return df


def gs_daily_cumulative(gs: GsData) -> pd.DataFrame:
    all_dates = sorted(set().union(*[set(ds) for ds in gs.file_dates.values()]))
    out = {"date": [d.isoformat() for d in all_dates]}
    for cat in gs.categories:
        vals = gs.values[cat]
        out[cat] = [vals.get(d, NAN) for d in all_dates]
    return pd.DataFrame(out)


def gs_partial_month(gs: GsData, end_month: str, tol: int) -> list[dict]:
    """Flow so far in the month after end_month: cum(last record) - cum_end(end_month) - corrections."""
    pm = month_add(end_month, 1)
    rows = []
    for cat in gs.categories:
        dates = gs.file_dates[gs.cat_file[cat]]
        vals = gs.values[cat]
        d_end = month_end_record(dates, end_month, tol)
        i = bisect_right(dates, month_end_date(pm)) - 1
        last = dates[i] if i >= 0 else None
        if d_end is None or last is None or last < month_start_date(pm) or last <= d_end:
            rows.append({"category": cat, "month": pm, "flow_so_far": NAN, "days_covered": 0,
                         "last_date": None, "corrections_applied": NAN})
            continue
        csum, _ = _corr_sum(gs.corr_for(cat), d_end, last)
        rows.append({"category": cat, "month": pm, "flow_so_far": vals[last] - vals[d_end] - csum,
                     "days_covered": (last - d_end).days, "last_date": last.isoformat(),
                     "corrections_applied": csum})
    return rows


def gs_source_info(gs: GsData) -> dict:
    info = {}
    for fn, ds in gs.file_dates.items():
        have = set(ds)
        n_days = (ds[-1] - ds[0]).days + 1
        missing = [(ds[0] + timedelta(days=k)).isoformat() for k in range(n_days)
                   if ds[0] + timedelta(days=k) not in have]
        info[fn] = {"first_date": ds[0].isoformat(), "last_date": ds[-1].isoformat(),
                    "n_records": len(ds), "missing_dates": missing}
    return info


def gs_corrections_summary(gs: GsData, monthly: pd.DataFrame) -> dict:
    """Corrections applied per category inside the panel months (from d_prev of the first series month)."""
    out = {}
    for cat in gs.categories:
        sub = monthly[monthly["category"] == cat]
        corr = gs.corr_for(cat)
        applied = []
        for _, r in sub.iterrows():
            if r["d_prev"] is None or r["d_cur"] is None or pd.isna(r["d_prev"]) or pd.isna(r["d_cur"]):
                continue
            applied += [(cd, dl) for cd, dl in corr if r["d_prev"] < cd <= r["d_cur"]]
        applied_dates = {cd for cd, _ in applied}
        not_applied = [{"date": cd.isoformat(), "delta": dl} for cd, dl in corr if cd not in applied_dates]
        out[cat] = {"n_correction_deltas": len(corr), "n_applied": len(applied),
                    "sum_applied": float(sum(dl for _, dl in applied)),
                    "n_nonzero_applied": sum(1 for _, dl in applied if dl != 0),
                    "not_applied_in_panel": not_applied}
    return out
