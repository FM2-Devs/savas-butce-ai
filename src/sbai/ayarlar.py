"""Configuration loading and validation (config/default.yaml + config/reference/eslestirmeler.yaml).

Both files are read-only inputs owned by the orchestrator; this module never writes them.
Paths in the configuration are relative to the project root (= the working directory the CLI is
started from, unless a root is given explicitly).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from sbai.yardimci import SbaiError, parse_month

DEFAULT_CONFIG = "config/default.yaml"

_WS_RE = re.compile(r"\s+")


def normalize_oryx_name(name: str) -> str:
    """SPEC §7: lowercase, collapse whitespace runs (incl. newlines) to one space, strip."""
    return _WS_RE.sub(" ", name.lower()).strip()


@dataclass(frozen=True)
class Settings:
    root: Path
    config_path: Path
    cfg: dict
    mappings: dict

    def path(self, key: str) -> Path:
        try:
            rel = self.cfg["paths"][key]
        except KeyError as exc:
            raise SbaiError(f"Config: paths.{key} is not defined") from exc
        return (self.root / rel).resolve()

    def source(self, key: str) -> dict:
        try:
            return self.cfg["sources"][key]
        except KeyError as exc:
            raise SbaiError(f"Config: sources.{key} is not defined") from exc

    def raw_dir(self, key: str) -> Path:
        return self.path("raw") / self.source(key)["id"]

    @property
    def manifest_path(self) -> Path:
        return self.path("raw") / "MANIFEST.json"

    @property
    def series_start_overrides(self) -> dict[str, str]:
        return dict(self.cfg["panel"].get("series_start_overrides") or {})

    @property
    def oryx_sides(self) -> list[str]:
        """rev. 9: the Oryx sides that become monthly series (own side only; the enemy comes from GS)."""
        return list(self.cfg["panel"]["oryx_sides"])

    @property
    def gs_categories(self) -> list[str]:
        return list(self.mappings["gs_fields"].keys())

    @property
    def oryx_categories(self) -> list[str]:
        cats = {v for v in self.mappings["oryx_types"].values() if v is not None}
        return sorted(cats)


def _need(d: Any, key: str, where: str) -> Any:
    if not isinstance(d, dict) or key not in d:
        raise SbaiError(f"Config: missing key '{key}' in {where}")
    return d[key]


def _str_list(v: Any, where: str, allow_empty: bool = False) -> list[str]:
    if not isinstance(v, list) or (not v and not allow_empty) or not all(isinstance(x, str) and x for x in v):
        raise SbaiError(f"Config: {where} must be a {'possibly empty ' if allow_empty else 'non-empty '}list of strings, got {v!r}")
    return v


def _validate_cfg(cfg: dict) -> None:
    if not isinstance(cfg, dict):
        raise SbaiError("Config: top level must be a mapping")
    paths = _need(cfg, "paths", "config")
    for k in ("raw", "interim", "processed", "outputs", "figures", "reference", "mappings"):
        _need(paths, k, "paths")
    sources = _need(cfg, "sources", "config")
    for key in ("gs", "oryx"):
        src = _need(sources, key, "sources")
        for k in ("id", "repo_url", "pinned_commit"):
            v = _need(src, k, f"sources.{key}")
            if not isinstance(v, str) or not v:
                raise SbaiError(f"Config: sources.{key}.{k} must be a non-empty string")
        if not re.fullmatch(r"[0-9a-f]{40}", src["pinned_commit"]):
            raise SbaiError(f"Config: sources.{key}.pinned_commit must be 40 lowercase hex chars")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", src["id"]):
            raise SbaiError(f"Config: sources.{key}.id {src['id']!r} is not a safe directory name")
    _str_list(_need(sources["gs"], "files", "sources.gs"), "sources.gs.files")
    _need(sources["oryx"], "sparse_path", "sources.oryx")
    mef = _need(sources["oryx"], "min_expected_files", "sources.oryx")
    if not isinstance(mef, int) or isinstance(mef, bool) or mef < 1:
        raise SbaiError("Config: sources.oryx.min_expected_files must be a positive integer")
    panel = _need(cfg, "panel", "config")
    parse_month(_need(panel, "start_month", "panel"))
    end = _need(panel, "end_month", "panel")
    if end != "auto":
        parse_month(end)
    tol = _need(panel, "month_end_tolerance_days", "panel")
    if not isinstance(tol, int) or isinstance(tol, bool) or tol < 0:
        raise SbaiError("Config: panel.month_end_tolerance_days must be a non-negative integer")
    sides = _need(panel, "oryx_sides", "panel")
    _str_list(sides, "panel.oryx_sides")
    if len(set(sides)) != len(sides):
        raise SbaiError(f"Config: panel.oryx_sides has duplicates: {sides!r}")
    overrides = panel.get("series_start_overrides") or {}
    if not isinstance(overrides, dict):
        raise SbaiError("Config: panel.series_start_overrides must be a mapping series_id -> 'YYYY-MM'")
    for sid, m in overrides.items():
        if not isinstance(sid, str) or len(sid.split(":")) != 3 or not all(sid.split(":")):
            raise SbaiError(f"Config: panel.series_start_overrides key {sid!r} is not a 'source:side:category' id")
        parse_month(m)
    fc = _need(cfg, "forecast", "config")
    mh = _need(fc, "min_history_months", "forecast")
    if not isinstance(mh, int) or isinstance(mh, bool) or mh < 1:
        raise SbaiError("Config: forecast.min_history_months must be a positive integer")


def _validate_mappings(m: dict, cfg: dict) -> None:
    if not isinstance(m, dict):
        raise SbaiError("Mappings: top level must be a mapping")
    gs_file_names = {Path(f).name for f in cfg["sources"]["gs"]["files"]}
    gs_fields = _need(m, "gs_fields", "mappings")
    if not isinstance(gs_fields, dict) or not gs_fields:
        raise SbaiError("Mappings: gs_fields must be a non-empty mapping")
    for cat, spec in gs_fields.items():
        where = f"mappings.gs_fields.{cat}"
        if not isinstance(spec, dict):
            raise SbaiError(f"{where} must be a mapping")
        unknown = set(spec) - {"file", "primary", "fallback", "add_if_present"}
        if unknown:
            raise SbaiError(f"{where}: unknown keys {sorted(unknown)}")
        f = _need(spec, "file", where)
        if f not in gs_file_names:
            raise SbaiError(f"{where}.file {f!r} is not one of the configured GS files {sorted(gs_file_names)}")
        _str_list(_need(spec, "primary", where), f"{where}.primary")
        if "fallback" in spec:
            _str_list(spec["fallback"], f"{where}.fallback")
        if "add_if_present" in spec:
            _str_list(spec["add_if_present"], f"{where}.add_if_present")
    corr = _need(m, "gs_correction_fields", "mappings")
    if not isinstance(corr, dict):
        raise SbaiError("Mappings: gs_correction_fields must be a mapping")
    for k, v in corr.items():
        if v not in gs_fields:
            raise SbaiError(f"Mappings: gs_correction_fields[{k!r}] -> {v!r} is not a gs_fields category")
    oryx_types = _need(m, "oryx_types", "mappings")
    if not isinstance(oryx_types, dict) or not oryx_types:
        raise SbaiError("Mappings: oryx_types must be a non-empty mapping")
    for k, v in oryx_types.items():
        if not isinstance(k, str) or normalize_oryx_name(k) != k or not k:
            raise SbaiError(f"Mappings: oryx_types key {k!r} is not a normalised name")
        if v is not None and (not isinstance(v, str) or not v):
            raise SbaiError(f"Mappings: oryx_types[{k!r}] must be a category name or null")
    garbage = _need(m, "oryx_known_garbage", "mappings")
    _str_list(garbage, "mappings.oryx_known_garbage", allow_empty=True)
    for g in garbage:
        if normalize_oryx_name(g) != g:
            raise SbaiError(f"Mappings: oryx_known_garbage entry {g!r} is not a normalised name")
    c2s = _need(m, "oryx_country_to_side", "mappings")
    if not isinstance(c2s, dict) or not c2s or not all(isinstance(k, str) and isinstance(v, str) for k, v in c2s.items()):
        raise SbaiError("Mappings: oryx_country_to_side must be a non-empty str->str mapping")
    unknown_sides = set(cfg["panel"]["oryx_sides"]) - set(c2s.values())
    if unknown_sides:
        raise SbaiError(f"Config: panel.oryx_sides {sorted(unknown_sides)} are not sides of "
                        f"mappings.oryx_country_to_side ({sorted(set(c2s.values()))})")
    # rev. 4 keys
    ignored = m.get("gs_ignored_fields") or []
    _str_list(ignored, "mappings.gs_ignored_fields", allow_empty=True)
    used = {f for spec in gs_fields.values()
            for f in spec["primary"] + (spec.get("fallback") or []) + (spec.get("add_if_present") or [])}
    clash = (set(ignored) & used) | (set(ignored) & set(corr)) | ({"date"} & set(ignored))
    if clash:
        raise SbaiError(f"Mappings: gs_ignored_fields lists fields that are used: {sorted(clash)}")
    renames = m.get("oryx_renames") or {}
    if not isinstance(renames, dict):
        raise SbaiError("Mappings: oryx_renames must be a mapping old name -> new name")
    for old, new in renames.items():
        if old == new or old not in oryx_types or new not in oryx_types:
            raise SbaiError(f"Mappings: oryx_renames {old!r} -> {new!r}: both names must be distinct oryx_types keys")
        if oryx_types[old] is None or oryx_types[old] != oryx_types[new]:
            raise SbaiError(f"Mappings: oryx_renames {old!r} -> {new!r} must stay within one (non-null) category")


def load_settings(config_path: str | Path = DEFAULT_CONFIG, root: str | Path | None = None) -> Settings:
    root_p = Path(root).resolve() if root is not None else Path.cwd().resolve()
    cp = Path(config_path)
    if not cp.is_absolute():
        cp = root_p / cp
    if not cp.is_file():
        raise SbaiError(f"Config file not found: {cp} (run from the project root or pass --config)")
    cfg = yaml.safe_load(cp.read_text(encoding="utf-8"))
    _validate_cfg(cfg)
    mp = (root_p / cfg["paths"]["mappings"]).resolve()
    if not mp.is_file():
        raise SbaiError(f"Mappings file not found: {mp}")
    mappings = yaml.safe_load(mp.read_text(encoding="utf-8"))
    _validate_mappings(mappings, cfg)
    return Settings(root=root_p, config_path=cp.resolve(), cfg=cfg, mappings=mappings)
