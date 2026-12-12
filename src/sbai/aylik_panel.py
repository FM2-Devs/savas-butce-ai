"""SPEC §8 — `build`: GS + Oryx ingestion -> monthly panel, partial month and quality report."""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from sbai import genelkurmay_okuma, oryx_okuma
from sbai.ayarlar import Settings
from sbai.veri_indirme import gs_files, oryx_csv_files
from sbai.yardimci import (MANIFEST_REL, SbaiError, config_files, file_hashes, log, month_add, month_diff, month_range,
                        parse_month, rel_path, sha256_file, utc_now_iso, write_csv, write_json, write_text)

PANEL_COLUMNS = ["series_id", "source", "side", "category", "month", "value", "raw_value", "eligible"]
MONTHLY_COMMON_COLUMNS = ["source", "side", "category", "month", "value", "raw_value"]
GS_MONTHLY_COLUMNS = MONTHLY_COMMON_COLUMNS + ["corrections_applied"]
ORYX_MONTHLY_COLUMNS = MONTHLY_COMMON_COLUMNS
PARTIAL_COLUMNS = ["series_id", "source", "side", "category", "month", "flow_so_far", "days_covered", "last_date"]


def series_id(source: str, side: str, category: str) -> str:
    return f"{source}:{side}:{category}"


# ---------------------------------------------------------------------------
# Provenance check: the raw files on disk must be exactly the ones recorded in MANIFEST.json
# ---------------------------------------------------------------------------

def verify_manifest(settings: Settings) -> dict:
    mp = settings.manifest_path
    if not mp.is_file():
        raise SbaiError(f"{mp} not found. Run `python -I -m sbai fetch` first.")
    try:
        manifest = json.loads(mp.read_text(encoding="utf-8"))
        by_id = {s["id"]: s for s in manifest["sources"]}
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise SbaiError(f"{mp} is malformed: {exc}") from exc
    for key in ("gs", "oryx"):
        sid = settings.source(key)["id"]
        if sid not in by_id:
            raise SbaiError(f"{mp} has no entry for source {sid!r}. Re-run `python -I -m sbai fetch`.")
        listed = {f["path"]: f for f in by_id[sid]["files"]}
        on_disk = gs_files(settings) if key == "gs" else oryx_csv_files(settings)
        disk_rel = {p.relative_to(settings.root).as_posix() for p in on_disk if p.is_file()}
        if disk_rel != set(listed):
            extra, missing = sorted(disk_rel - set(listed)), sorted(set(listed) - disk_rel)
            raise SbaiError(f"[{sid}] raw files differ from MANIFEST.json (on disk only: {extra[:5]}, "
                            f"listed only: {missing[:5]}). Re-run `python -I -m sbai fetch`.")
        for rel, f in listed.items():
            if sha256_file(settings.root / rel) != f["sha256"]:
                raise SbaiError(f"[{sid}] sha256 mismatch for {rel} (file changed since fetch)")
        log.info("[%s] %d raw files verified against MANIFEST.json (commit %s)", sid, len(listed),
                 by_id[sid].get("commit_sha"))
    return manifest


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------

def resolve_end_month(settings: Settings, gs_last: str, oryx_last: str) -> str:
    auto = min(gs_last, oryx_last)
    setting = settings.cfg["panel"]["end_month"]
    if setting == "auto":
        return auto
    parse_month(setting)
    if setting > auto:
        raise SbaiError(f"panel.end_month={setting} is later than the last complete month common to all "
                        f"sources ({auto})")
    return setting


def combine_monthly(gs_m: pd.DataFrame, ox_m: pd.DataFrame) -> pd.DataFrame:
    """All ingested monthly rows (natural series ranges, before start overrides) with their series_id."""
    df = pd.concat([gs_m[MONTHLY_COMMON_COLUMNS], ox_m[MONTHLY_COMMON_COLUMNS]], ignore_index=True)
    df.insert(0, "series_id", [series_id(a, b, c) for a, b, c in zip(df["source"], df["side"], df["category"])])
    return df.sort_values(["series_id", "month"], kind="mergesort").reset_index(drop=True)


def apply_start_overrides(df: pd.DataFrame, overrides: dict[str, str], end_month: str
                          ) -> tuple[pd.DataFrame, list[dict]]:
    """SPEC §8 rev. 2: drop the months before panel.series_start_overrides[series_id] (logged, never silent)."""
    log_rows = []
    drop_idx = []
    for sid, first_keep in sorted(overrides.items()):
        g = df[df["series_id"] == sid]
        if g.empty:
            raise SbaiError(f"panel.series_start_overrides: series {sid!r} is not in the panel")
        natural = g["month"].min()
        if first_keep < natural:
            raise SbaiError(f"panel.series_start_overrides: {sid} override {first_keep} is before the first "
                            f"available month {natural}")
        if first_keep > end_month:
            raise SbaiError(f"panel.series_start_overrides: {sid} override {first_keep} is after end_month {end_month}")
        dropped = g[g["month"] < first_keep]
        drop_idx.extend(dropped.index.tolist())
        log_rows.append({"series_id": sid, "natural_start": natural, "override_start": first_keep,
                         "n_dropped_months": int(len(dropped)),
                         "dropped": [{"month": m, "value": float(v), "raw_value": float(r)}
                                     for m, v, r in dropped[["month", "value", "raw_value"]].itertuples(index=False)]})
        log.info("series start override %s: %s -> %s (%d months dropped)", sid, natural, first_keep, len(dropped))
    return df.drop(index=drop_idx).reset_index(drop=True), log_rows


def build_panel(all_monthly: pd.DataFrame, start_month: str, end_month: str, min_history: int,
                overrides: dict[str, str]) -> tuple[pd.DataFrame, list[dict]]:
    df, override_log = apply_start_overrides(all_monthly, overrides, end_month)
    problems = []
    n_months = {}
    for sid, g in df.groupby("series_id", sort=True):
        months = g["month"].tolist()
        expected = month_range(months[0], end_month)
        if months != expected:
            problems.append(f"{sid}: months not contiguous {months[0]}..{end_month} "
                            f"(missing {sorted(set(expected) - set(months))[:6]}, extra {sorted(set(months) - set(expected))[:6]})")
        if months[0] < start_month:
            problems.append(f"{sid}: starts {months[0]} before start_month {start_month}")
        bad = g[g["value"].isna() | g["raw_value"].isna()]
        if len(bad):
            problems.append(f"{sid}: NaN inside the series range in month(s) {bad['month'].tolist()}")
        if (g["value"] < 0).any():
            problems.append(f"{sid}: negative value(s)")
        n_months[sid] = len(g)
    if problems:
        raise SbaiError("Panel integrity check failed:\n  " + "\n  ".join(problems))
    df["eligible"] = df["series_id"].map(lambda s: n_months[s] >= min_history).astype(bool)
    return df[PANEL_COLUMNS], override_log


def series_summary(panel: pd.DataFrame) -> list[dict]:
    out = []
    for sid, g in panel.groupby("series_id", sort=True):
        out.append({"series_id": sid, "source": g["source"].iat[0], "side": g["side"].iat[0],
                    "category": g["category"].iat[0], "start": g["month"].iat[0], "end": g["month"].iat[-1],
                    "n_months": int(len(g)), "eligible": bool(g["eligible"].iat[0]),
                    "n_clipped": int((g["raw_value"] < 0).sum()), "total": float(g["value"].sum()),
                    "total_raw": float(g["raw_value"].sum())})
    return out


def level_shift(panel: pd.DataFrame, end_month: str) -> list[dict]:
    """ratio = mean(last 6 months) / mean(the same 6 calendar months one year earlier); NaN if undefined."""
    last6 = month_range(month_add(end_month, -5), end_month)
    prev6 = [month_add(m, -12) for m in last6]
    out = []
    for sid, g in panel.groupby("series_id", sort=True):
        v = dict(zip(g["month"], g["value"]))
        a = [v[m] for m in last6 if m in v]
        b = [v[m] for m in prev6 if m in v]
        mean_a = float(np.mean(a)) if len(a) == 6 else math.nan
        mean_b = float(np.mean(b)) if len(b) == 6 else math.nan
        ratio = mean_a / mean_b if (math.isfinite(mean_a) and math.isfinite(mean_b) and mean_b != 0) else math.nan
        out.append({"series_id": sid, "last6_months": f"{last6[0]}..{last6[-1]}",
                    "prev_year_months": f"{prev6[0]}..{prev6[-1]}", "mean_last6": mean_a,
                    "mean_prev_year": mean_b, "ratio": ratio})
    return out


# ---------------------------------------------------------------------------
# Quality report
# ---------------------------------------------------------------------------

def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        if not math.isfinite(v):
            return "NaN"
        return f"{v:.0f}" if v.is_integer() else f"{v:.3f}"
    return str(v)


def _md_table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "_none_\n"
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(_fmt(r.get(c)).replace("|", "\\|") for c in cols) + " |")
    return "\n".join(lines) + "\n"


def render_quality_md(q: dict) -> str:
    s = []
    s.append("# Data quality report\n")
    s.append(f"Generated (UTC): {q['generated_at_utc']}  \n"
             f"Panel months: {q['start_month']} .. {q['end_month']} (end_month setting: {q['end_month_setting']}; "
             f"last complete month GS = {q['last_complete_month_by_source']['gs']}, "
             f"Oryx = {q['last_complete_month_by_source']['oryx']})  \n"
             f"Series: {q['n_series']} ({q['n_eligible']} eligible with >= {q['min_history_months']} months; "
             f"ineligible: {', '.join(q['ineligible_series']) or 'none'})\n")
    s.append("## Sources\n")
    rows = []
    for sid, m in q["manifest"].items():
        rows.append({"source": sid, "commit": m["commit_sha"], "commit_date": m["commit_date_iso"],
                     "fetch_mode": m["fetch_mode"], "files": m["n_files"]})
    s.append(_md_table(rows, ["source", "commit", "commit_date", "fetch_mode", "files"]))
    s.append("\n### GS (General Staff claims)\n")
    rows = [{"file": fn, **{k: v for k, v in info.items() if k != "missing_dates"},
             "missing_dates": ", ".join(info["missing_dates"]) or "none"}
            for fn, info in q["sources"]["gs"]["files"].items()]
    s.append(_md_table(rows, ["file", "first_date", "last_date", "n_records", "missing_dates"]))
    s.append("\nFields deliberately ignored (`mappings.gs_ignored_fields`; any other unused field makes the build "
             "raise):\n\n")
    rows = [{"file": fn, "field": k, **e, "value_types": ",".join(e["value_types"])}
            for fn, inv in q["sources"]["gs"]["ignored_fields"].items() for k, e in inv.items()]
    s.append(_md_table(rows, ["file", "field", "n_records", "first_date", "last_date", "value_types"]))
    ox = q["sources"]["oryx"]
    s.append("\n### Oryx (visually confirmed, leedrake5 byType snapshots)\n")
    s.append(f"Files: {ox['n_files']} ({ox['first_date']} .. {ox['last_date']}); rows read: {ox['n_rows']}; "
             f"rows kept: {ox['n_kept_rows']}; missing dates: {', '.join(ox['missing_dates']) or 'none'}\n")
    os_ = q["oryx_sides"]
    s.append(f"\nOryx sides in the panel (`panel.oryx_sides`, rev. 9): {', '.join(os_['kept'])}; dropped: "
             f"{', '.join(os_['dropped']) or 'none'}. Oryx is used only for own-side losses; the enemy's losses come "
             f"from GS only. Daily flows and taxonomy events below are computed for all sides of the raw files "
             f"(raw-data verification).\n")
    s.append("\n## Series (panel, after series start overrides)\n")
    s.append(_md_table(q["series"], ["series_id", "start", "end", "n_months", "eligible", "n_clipped", "total"]))
    so = q["series_start_overrides"]
    s.append(f"\n## Series start overrides (`panel.series_start_overrides`): {len(so)}\n\n"
             "Months before the override start are dropped from the panel and from everything downstream.\n\n")
    s.append(_md_table([{**r, "dropped_months": ", ".join(f"{d['month']}:{_fmt(d['value'])}" for d in r["dropped"])}
                        for r in so],
                       ["series_id", "natural_start", "override_start", "n_dropped_months", "dropped_months"]))
    n_in = sum(1 for c in q["clipped_months"] if c["in_panel"])
    s.append(f"\n## Clipped months (raw_value < 0 set to 0): {len(q['clipped_months'])} "
             f"({n_in} inside the panel, {len(q['clipped_months']) - n_in} in months dropped by an override)\n\n")
    s.append(_md_table(q["clipped_months"], ["series_id", "month", "raw_value", "in_panel"]))
    te = q["taxonomy_events"]
    s.append(f"\n## Oryx taxonomy events: {te['count']}\n\n")
    s.append("Per (side, category):\n\n")
    s.append(_md_table([{"series": k, "events": v} for k, v in te["by_side_category"].items()], ["series", "events"]))
    s.append(f"\nRule (SPEC §17.3): `d_cont` = change over the continuing type names, `d_rename` = change over verified "
             f"pure renames (`mappings.oryx_renames`), `d` = d_cont + d_rename (or the category-sum change `d_sum` when "
             f"the category's names did not change); on side-level taxonomy-change days (the side's set of valid names "
             f"changed, incl. lists mapped to null) `flow` = max(d, 0) for every category of that side. "
             f"{te['n_side_level_change']} of the {te['count']} event rows fall on side-level change days; "
             f"{te['n_floored']} were floored.\n\n")
    s.append(_md_table(te["rows"], ["side", "category", "date", "side_level_change", "d_sum", "d_cont", "d_rename", "d",
                                    "flow", "new_types", "gone_types"]))
    du = q["duplicates"]
    s.append(f"\n## Oryx duplicates (same country + name in one file; max kept): {du['count_groups']} groups, "
             f"{du['count_extra_rows']} extra rows\n\n")
    s.append(_md_table([{**r, "values": ",".join(str(x) for x in r["values"])} for r in du["rows"]],
                       ["date", "country", "name", "n_rows", "values", "kept"]))
    sk = q["skipped"]
    s.append("\n## Oryx skipped rows\n\n")
    rows = [{"reason": "empty name", "name": "", "rows": sk["empty"]},
            {"reason": "name starts with 'losses'", "name": f"({sk['losses_prefix_distinct_names']} distinct names)",
             "rows": sk["losses_prefix"]}]
    rows += [{"reason": "known garbage", "name": n, "rows": c} for n, c in sk["known_garbage"].items()]
    rows += [{"reason": "mapped to null", "name": n, "rows": c} for n, c in sk["mapped_null"].items()]
    s.append(_md_table(rows, ["reason", "name", "rows"]))
    s.append("\n## GS corrections applied (subtracted from monthly flows)\n\n")
    rows = [{"category": c, **{k: v for k, v in e.items() if k != "not_applied_in_panel"},
             "not_applied_in_panel": ", ".join(f"{x['date']}:{_fmt(x['delta'])}" for x in e["not_applied_in_panel"])}
            for c, e in q["corrections_applied"].items()]
    s.append(_md_table(rows, ["category", "n_correction_deltas", "n_applied", "n_nonzero_applied", "sum_applied",
                              "not_applied_in_panel"]))
    s.append("\n## Level shift (informational)\n\n"
             "ratio = mean(last 6 months) / mean(the same 6 calendar months one year earlier); NaN if undefined.\n\n")
    s.append(_md_table(q["level_shift"], ["series_id", "last6_months", "prev_year_months", "mean_last6",
                                         "mean_prev_year", "ratio"]))
    pmr = q["partial_month"]
    s.append(f"\n## Partial month {pmr['month']} (sanity check only; never used for training or evaluation)\n\n")
    s.append(_md_table(pmr["rows"], ["series_id", "flow_so_far", "days_covered", "last_date"]))
    return "".join(s)


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def _tmp_dir(final: Path) -> Path:
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{final.name}.tmp-", dir=final.parent))
    tmp.chmod(0o755)   # mkdtemp creates 0700; keep the usual permissions for the swapped-in directory
    return tmp


def _swap_dirs(pairs: list[tuple[Path, Path]]) -> None:
    """Replace each final dir by its fully written temp dir; old versions are removed only after all swaps."""
    olds: list[tuple[Path, Path]] = []
    done: list[tuple[Path, Path]] = []
    try:
        for tmp, final in pairs:
            if final.exists():
                old = final.with_name(f".{final.name}.old-{os.getpid()}")
                final.rename(old)
                olds.append((old, final))
            tmp.rename(final)
            done.append((tmp, final))
    except OSError as exc:
        for tmp, final in reversed(done):           # roll back: put the old outputs back
            final.rename(tmp)
        for old, final in olds:
            if not final.exists():
                old.rename(final)
        raise SbaiError(f"build: could not replace the output directories atomically: {exc}") from exc
    for old, _ in olds:
        shutil.rmtree(old)


def run_build(settings: Settings) -> dict:
    """SPEC §8 + §17.6: everything is computed and validated first, written into temporary directories and swapped
    in only at the end, so a failed build leaves the previous outputs intact."""
    manifest = verify_manifest(settings)
    pcfg = settings.cfg["panel"]
    start_month, tol = pcfg["start_month"], pcfg["month_end_tolerance_days"]
    min_hist = settings.cfg["forecast"]["min_history_months"]
    interim, processed = settings.path("interim"), settings.path("processed")

    gs = genelkurmay_okuma.load_gs(settings)
    od = oryx_okuma.load_oryx(settings)
    gs_last = genelkurmay_okuma.gs_last_complete_month(gs, tol)
    oryx_last = oryx_okuma.last_complete_month(od)
    end_month = resolve_end_month(settings, gs_last, oryx_last)
    if month_diff(end_month, start_month) < 0:
        raise SbaiError(f"end_month {end_month} is before start_month {start_month}")
    oryx_okuma.check_month_end_files(od, start_month, end_month)
    log.info("last complete month: GS %s, Oryx %s -> end_month %s", gs_last, oryx_last, end_month)

    # --- GS
    gs_m = genelkurmay_okuma.gs_monthly(gs, start_month, end_month, tol)
    gs_daily = genelkurmay_okuma.gs_daily_cumulative(gs)

    # --- Oryx
    flows, events = oryx_okuma.daily_flows(od, settings.mappings.get("oryx_renames") or {})
    ox_all = oryx_okuma.oryx_monthly(od, flows, start_month, end_month)
    # rev. 9: Oryx only for the own side(s) (panel.oryx_sides); the enemy's losses come from GS only. Daily flows
    # and taxonomy events stay computed for both sides of the raw files (raw-data verification).
    oryx_sides = settings.oryx_sides
    ox_m = ox_all[ox_all["side"].isin(oryx_sides)].reset_index(drop=True)
    missing_sides = sorted(set(oryx_sides) - set(ox_all["side"]))
    if missing_sides:
        raise SbaiError(f"panel.oryx_sides {missing_sides}: no Oryx monthly series for these sides in the raw data")
    dropped_sides = sorted(set(ox_all["side"]) - set(oryx_sides))
    log.info("Oryx monthly series kept for sides %s; dropped sides %s (daily flows / taxonomy events are still "
             "computed for all sides for raw-data verification)", oryx_sides, dropped_sides)
    log.info("Oryx: %d taxonomy events (%d on side-level change days)", len(events),
             int(events["side_level_change"].sum()) if len(events) else 0)

    # --- Panel (validated)
    all_monthly = combine_monthly(gs_m, ox_m)
    panel, override_log = build_panel(all_monthly, start_month, end_month, min_hist,
                                      settings.series_start_overrides)
    in_panel = set(panel["series_id"])
    panel_keys = set(zip(panel["series_id"], panel["month"]))

    # --- Partial month (sanity check only)
    partial = [{"series_id": series_id("gs", "RU", r["category"]), "source": "gs", "side": "RU", **r}
               for r in genelkurmay_okuma.gs_partial_month(gs, end_month, tol)]
    partial += [{"series_id": series_id("oryx", r["side"], r["category"]), "source": "oryx", **r}
                for r in oryx_okuma.oryx_partial_month(od, flows, end_month)]
    partial = [r for r in partial if r["series_id"] in in_panel]
    partial_df = (pd.DataFrame(partial).reindex(columns=PARTIAL_COLUMNS)
                  .sort_values("series_id", kind="mergesort").reset_index(drop=True))

    # --- Quality report
    summary = series_summary(panel)
    # clipped months of the ingested monthly series (natural ranges); in_panel = False if an override dropped it
    clipped = [{"series_id": sid, "month": m, "raw_value": float(rv), "in_panel": (sid, m) in panel_keys}
               for sid, m, rv in all_monthly.loc[all_monthly["raw_value"] < 0, ["series_id", "month", "raw_value"]]
               .itertuples(index=False)]
    for c in clipped:
        log.info("clipped %s %s: raw_value %g -> value 0%s", c["series_id"], c["month"], c["raw_value"],
                 "" if c["in_panel"] else " (month dropped by a series start override)")
    ev_rows = events.to_dict(orient="records")
    by_sc = events.groupby(["side", "category"]).size() if len(events) else pd.Series(dtype=int)
    skipped = {"empty": int(sum(od.skipped["empty"].values())),
               "losses_prefix": int(sum(od.skipped["losses_prefix"].values())),
               "losses_prefix_distinct_names": len(od.skipped["losses_prefix"]),
               "known_garbage": od.skipped["known_garbage"], "mapped_null": od.skipped["mapped_null"]}
    q = {
        "generated_at_utc": utc_now_iso(),
        "start_month": start_month,
        "end_month": end_month,
        "end_month_setting": pcfg["end_month"],
        "month_end_tolerance_days": tol,
        "min_history_months": min_hist,
        "last_complete_month_by_source": {"gs": gs_last, "oryx": oryx_last},
        "oryx_sides": {"kept": list(oryx_sides), "dropped": dropped_sides,
                       "note": "rev. 9: Oryx monthly series only for panel.oryx_sides (own side); enemy losses come "
                               "from GS only. Daily flows and taxonomy events are computed for all sides of the raw "
                               "Oryx files (raw-data verification)."},
        "manifest": {s["id"]: {"repo_url": s["repo_url"], "commit_sha": s["commit_sha"],
                               "commit_date_iso": s["commit_date_iso"], "fetched_at_utc": s["fetched_at_utc"],
                               "fetch_mode": s["fetch_mode"], "n_files": len(s["files"])}
                     for s in manifest["sources"]},
        "sources": {
            "gs": {"files": genelkurmay_okuma.gs_source_info(gs), "ignored_fields": gs.ignored_fields,
                   "n_correction_field_deltas": len(gs.corrections)},
            "oryx": oryx_okuma.oryx_source_info(od),
        },
        "n_series": len(summary),
        "n_eligible": sum(1 for r in summary if r["eligible"]),
        "ineligible_series": [r["series_id"] for r in summary if not r["eligible"]],
        "series": summary,
        "series_start_overrides": override_log,
        "clipped_months": clipped,
        "taxonomy_events": {"count": int(len(events)),
                            "n_side_level_change": int(events["side_level_change"].sum()) if len(events) else 0,
                            "n_floored": int((events["flow"] != events["d"]).sum()) if len(events) else 0,
                            "by_side_category": {f"{a}:{b}": int(n) for (a, b), n in by_sc.items()},
                            "rows": ev_rows},
        "duplicates": {"count_groups": len(od.duplicates),
                       "count_extra_rows": int(sum(r["n_rows"] - 1 for r in od.duplicates)),
                       "rows": od.duplicates},
        "skipped": skipped,
        "corrections_applied": genelkurmay_okuma.gs_corrections_summary(gs, gs_m),
        "level_shift": level_shift(panel, end_month),
        "partial_month": {"month": month_add(end_month, 1), "rows": partial_df.to_dict(orient="records")},
    }
    md = render_quality_md(q)

    # --- write everything into temporary directories, then swap them in (atomic build)
    tmp_i, tmp_p = _tmp_dir(interim), _tmp_dir(processed)
    try:
        write_csv(gs_daily, tmp_i / "rusya_gunluk_kumulatif_gs.csv")
        write_csv(gs_m[GS_MONTHLY_COLUMNS], tmp_i / "rusya_aylik_kayip_gs.csv")
        write_csv(flows, tmp_i / "oryx_gunluk_kayip_akisi.csv")
        write_csv(ox_m[ORYX_MONTHLY_COLUMNS], tmp_i / "ukrayna_aylik_kayip_oryx.csv")
        write_csv(events, tmp_i / "oryx_sinif_degisiklikleri.csv")
        write_csv(panel, tmp_p / "aylik_kayip_paneli.csv")
        write_csv(partial_df, tmp_p / "yarim_ay_kontrolu.csv")
        write_json(q, tmp_p / "veri_kalite_raporu.json")
        write_text(md, tmp_p / "veri_kalite_raporu.md")
        outputs = {rel_path(settings, final / f.name): sha256_file(f)
                   for tmp, final in ((tmp_i, interim), (tmp_p, processed)) for f in sorted(tmp.iterdir())}
        manifest_sha = sha256_file(settings.manifest_path)
        # SPEC §18.3: build also records the config files it read (config file + eslestirmeler.yaml)
        inputs = {MANIFEST_REL: manifest_sha, **file_hashes(settings, config_files(settings))}
        meta = {"step": "build", "manifest_sha256": manifest_sha,
                "panel_sha256": sha256_file(tmp_p / "aylik_kayip_paneli.csv"), "built_at_utc": utc_now_iso(),
                "inputs": dict(sorted(inputs.items())), "outputs": dict(sorted(outputs.items()))}
        write_json(meta, tmp_p / "build_meta.json")
        _swap_dirs([(tmp_i, interim), (tmp_p, processed)])
    except BaseException:
        for t in (tmp_i, tmp_p):
            if t.exists():
                shutil.rmtree(t)
        raise
    log.info("build outputs swapped in atomically: %s, %s (build_meta.json written)", interim, processed)
    log.info("panel: %d series (%d eligible), months %s..%s, %d rows, %d clipped months (%d in the panel), "
             "%d taxonomy events, %d series start overrides", q["n_series"], q["n_eligible"], start_month,
             end_month, len(panel), len(clipped), sum(1 for c in clipped if c["in_panel"]), len(events),
             len(override_log))
    return q
