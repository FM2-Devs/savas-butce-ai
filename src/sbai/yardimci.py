"""Small shared helpers: errors, month arithmetic, hashing, file output, logging."""

from __future__ import annotations

import calendar
import hashlib
import json
import logging
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

LOGGER_NAME = "sbai"
log = logging.getLogger(LOGGER_NAME)


class SbaiError(RuntimeError):
    """Raised for every data/schema/provenance problem (SPEC R7: fail loudly)."""


# ---------------------------------------------------------------------------
# Months are represented as 'YYYY-MM' strings everywhere.
# ---------------------------------------------------------------------------

def parse_month(m: str) -> tuple[int, int]:
    if not isinstance(m, str) or len(m) != 7 or m[4] != "-":
        raise SbaiError(f"Invalid month key {m!r}; expected 'YYYY-MM'")
    try:
        y, mo = int(m[:4]), int(m[5:])
    except ValueError as exc:
        raise SbaiError(f"Invalid month key {m!r}; expected 'YYYY-MM'") from exc
    if not 1 <= mo <= 12:
        raise SbaiError(f"Invalid month key {m!r}; month out of range")
    return y, mo


def month_key(y: int, mo: int) -> str:
    return f"{y:04d}-{mo:02d}"


def month_of(d: date) -> str:
    return month_key(d.year, d.month)


def month_add(m: str, k: int) -> str:
    y, mo = parse_month(m)
    idx = y * 12 + (mo - 1) + k
    return month_key(idx // 12, idx % 12 + 1)


def month_diff(a: str, b: str) -> int:
    """Number of months from b to a (a - b)."""
    ya, ma = parse_month(a)
    yb, mb = parse_month(b)
    return (ya * 12 + ma) - (yb * 12 + mb)


def month_range(first: str, last: str) -> list[str]:
    """Inclusive list of month keys first..last (empty if last < first)."""
    n = month_diff(last, first)
    return [month_add(first, k) for k in range(n + 1)] if n >= 0 else []


def month_start_date(m: str) -> date:
    y, mo = parse_month(m)
    return date(y, mo, 1)


def month_end_date(m: str) -> date:
    y, mo = parse_month(m)
    return date(y, mo, calendar.monthrange(y, mo)[1])


# ---------------------------------------------------------------------------
# Hashing / time
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _lossless(df: pd.DataFrame) -> pd.DataFrame:
    """Float columns whose finite values are all integers are written as integers (NaN -> empty); every other
    float is written with Python's shortest round-trip representation, so CSV outputs lose no precision."""
    out = df.copy()
    for c in out.columns:
        s = out[c]
        if pd.api.types.is_float_dtype(s.dtype):
            v = s.to_numpy(dtype=float)
            fin = np.isfinite(v)
            if fin.any() and not np.isinf(v).any() and np.all(np.mod(v[fin], 1) == 0) \
                    and np.all(np.abs(v[fin]) < 2 ** 53):
                out[c] = s.astype("Int64")
    return out


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _lossless(df).to_csv(path, index=False, lineterminator="\n")
    log.info("wrote %s (%d rows)", path, len(df))


def to_jsonable(obj: Any) -> Any:
    """Recursively convert numpy/pandas scalars to Python and NaN/inf to None (strict JSON)."""
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        return None if not math.isfinite(f) else f
    if obj is pd.NA or obj is pd.NaT:
        return None
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    return obj


def write_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(to_jsonable(obj), indent=2, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")
    log.info("wrote %s", path)


def write_text(text: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    log.info("wrote %s", path)


def require_files(paths: Iterable[Path], hint: str) -> None:
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        raise SbaiError("Required input file(s) missing: " + ", ".join(missing) + f". {hint}")


# ---------------------------------------------------------------------------
# Hash chain between steps (SPEC §17.6): manifest -> build -> backtest -> forecast -> plan -> report
# ---------------------------------------------------------------------------

MANIFEST_REL = "data/raw/MANIFEST.json"

# Final loss forecasts are written as one file per side (Rusya = enemy, GS; Ukrayna = own side, Oryx):
#   <side>_kayip_tahmini.csv       1/3/5-month window totals (used by costing)
#   <side>_kayip_tahmini_aylik.csv month-by-month forecasts (h = 1..5)
SIDE_FILE_PREFIX = {"RU": "rusya", "UA": "ukrayna"}
FORECAST_KINDS = {"windows": "_kayip_tahmini.csv", "monthly": "_kayip_tahmini_aylik.csv"}


def forecast_file(settings, side: str, kind: str) -> Path:
    """outputs/<rusya|ukrayna>_kayip_tahmini[_aylik].csv for one side; kind = 'windows' or 'monthly'."""
    if side not in SIDE_FILE_PREFIX:
        raise SbaiError(f"no forecast file name for side {side!r} (known: {sorted(SIDE_FILE_PREFIX)})")
    return settings.path("outputs") / f"{SIDE_FILE_PREFIX[side]}{FORECAST_KINDS[kind]}"


def forecast_files(settings, kind: str) -> list[Path]:
    """Both per-side forecast files of one kind, Rusya first (= series_id order gs:RU:* < oryx:UA:*)."""
    return [forecast_file(settings, side, kind) for side in SIDE_FILE_PREFIX]


def read_forecasts(settings, kind: str, **read_kw) -> pd.DataFrame:
    """The per-side forecast files of one kind, concatenated (same rows and order as one combined table)."""
    frames = []
    for p in forecast_files(settings, kind):
        if not p.is_file():
            raise SbaiError(f"{p} not found. Run `python -I -m sbai forecast` first.")
        frames.append(pd.read_csv(p, **read_kw))
    return pd.concat(frames, ignore_index=True)

STEP_ORDER = ["build", "backtest", "forecast", "plan", "report"]


def meta_file(settings, step: str) -> Path:
    if step == "build":
        return settings.path("processed") / "build_meta.json"
    return settings.path("outputs") / f"{step}_meta.json"


def rel_path(settings, p: Path) -> str:
    """Path relative to the project root (absolute POSIX path for a file outside it, e.g. a --config elsewhere)."""
    p = Path(p).resolve()
    try:
        return p.relative_to(settings.root).as_posix()
    except ValueError:
        return p.as_posix()


REFERENCE_KEYS = ("unit_costs", "official_budgets", "minfin_totals")


def config_files(settings, *reference_keys: str) -> list[Path]:
    """SPEC §18.3: the configuration/reference files a step reads. Every step parses the config file and
    config/reference/eslestirmeler.yaml (load_settings); `reference_keys` (paths keys in REFERENCE_KEYS) adds the other
    reference files the step reads."""
    unknown = set(reference_keys) - set(REFERENCE_KEYS)
    if unknown:
        raise SbaiError(f"unknown reference file keys {sorted(unknown)}")
    return [settings.config_path, settings.path("mappings"), *(settings.path(k) for k in reference_keys)]


def _root_rels(settings) -> set[str]:
    """Files no pipeline step produces: MANIFEST.json (written by fetch) and the configuration/reference files."""
    return {MANIFEST_REL} | {rel_path(settings, p) for p in config_files(settings, *REFERENCE_KEYS)}


def file_hashes(settings, paths) -> dict[str, str]:
    out = {}
    for p in paths:
        p = Path(p)
        if not p.is_file():
            raise SbaiError(f"cannot hash missing file {p}")
        out[rel_path(settings, p)] = sha256_file(p)
    return dict(sorted(out.items()))


def write_step_meta(settings, step: str, inputs: dict[str, str], outputs: dict[str, str], **extra) -> None:
    meta = {"step": step, "created_at_utc": utc_now_iso(), **extra, "inputs": dict(sorted(inputs.items())),
            "outputs": dict(sorted(outputs.items()))}
    write_json(meta, meta_file(settings, step))


def _load_metas(settings) -> dict[str, dict]:
    metas = {}
    for step in STEP_ORDER:
        p = meta_file(settings, step)
        if p.is_file():
            try:
                metas[step] = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise SbaiError(f"stale outputs: {p} is unreadable ({exc}); re-run `{step}`") from exc
    return metas


def verify_inputs(settings, step: str, consumed: list[Path], config: list[Path] = ()) -> dict[str, str]:
    """SPEC §17.6 + §18.3 hash chain. (1) Every consumed file (and, transitively, every input of its producers) must
    equal what its producing step wrote; (2) every producing step in that chain must have been run on the current
    versions of ALL its recorded inputs, including the config/reference files it read — otherwise the earliest stale
    step (pipeline order) is named. Returns {relpath: sha256} of the consumed files and of the config/reference files
    this step reads (`config`), i.e. what the step records as its inputs."""
    metas = _load_metas(settings)
    produced = {rel: (s, sha) for s, m in metas.items() for rel, sha in m.get("outputs", {}).items()}
    roots = _root_rels(settings)
    cache: dict[str, str] = {}

    def current(rel: str) -> str:
        if rel not in cache:
            p = Path(rel) if Path(rel).is_absolute() else settings.root / rel
            if not p.is_file():
                raise SbaiError(f"{p} not found (needed by `{step}`); run the earlier steps first")
            cache[rel] = sha256_file(p)
        return cache[rel]

    # (1) data files against their producers' records; collect the producing steps
    chain: set[str] = set()
    stack = [rel_path(settings, p) for p in consumed][::-1]
    while stack:
        rel = stack.pop()
        current(rel)
        if rel in roots:
            continue
        if rel not in produced:
            raise SbaiError(f"stale outputs: no producer record for {rel}; re-run the step that writes it")
        pstep, psha = produced[rel]
        if current(rel) != psha:
            raise SbaiError(f"stale outputs: {rel} differs from what `{pstep}` wrote; re-run `{pstep}`")
        if pstep not in chain:
            chain.add(pstep)
            stack.extend(sorted(metas[pstep].get("inputs", {}), reverse=True))
    # (2) every producer ran on the current versions of its inputs (data and config/reference files)
    for pstep in STEP_ORDER:
        if pstep not in chain:
            continue
        for in_rel, in_sha in sorted(metas[pstep].get("inputs", {}).items()):
            if current(in_rel) != in_sha:
                later = [s for s in STEP_ORDER if s in chain and s != pstep
                         and metas[s].get("inputs", {}).get(in_rel, current(in_rel)) != current(in_rel)]
                also = f" (so were {', '.join(f'`{s}`' for s in later)})" if later else ""
                raise SbaiError(f"stale outputs: `{pstep}` was run on an older {in_rel}{also}; re-run `{pstep}`"
                                + (" and the later steps" if later else ""))
    out = {rel_path(settings, p): current(rel_path(settings, p)) for p in list(consumed) + list(config)}
    return dict(sorted(out.items()))


# ---------------------------------------------------------------------------
# Logging: stdout + outputs/run.log
# ---------------------------------------------------------------------------

def setup_logging(log_file: Path | None) -> None:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    logger.propagate = False
