"""SPEC §9.1–9.3 — panel access and the LightGBM feature table.

Every feature of row (series i, month t) is computed from values of months <= t only (lags, trailing windows,
other series at t), so a feature table built from the full panel has exactly the same rows for months <= T as
one built from the panel truncated at T (checked by test T6).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from sbai.ayarlar import Settings
from sbai.yardimci import SbaiError, month_add, month_range, parse_month

PANEL_COLUMNS = ["series_id", "source", "side", "category", "month", "value", "raw_value", "eligible"]
GROUPS = ["gs_RU", "oryx_UA"]   # rev. 9: no oryx_RU (enemy losses come from GS only)
LAG_COLUMNS = [f"lag{k}" for k in range(1, 7)]
# SPEC rev. 3: no calendar features (tgt_month_sin/cos removed)
FEATURE_COLUMNS = LAG_COLUMNS + [
    "ma3_l", "ma6_l", "ma12_l", "std6", "mom1", "mom3", "dev6",
    "category", "group",
    "x_gs_personnel_lag1", "x_gs_personnel_mom3", "x_gs_artillery_lag1", "x_gs_uav_lag1", "x_pair_lag1",
]
# exogenous GS features: feature name -> (reference series, base feature of that series at t)
EXO_FEATURES = {
    "x_gs_personnel_lag1": ("gs:RU:personnel", "lag1"),
    "x_gs_personnel_mom3": ("gs:RU:personnel", "mom3"),
    "x_gs_artillery_lag1": ("gs:RU:artillery", "lag1"),
    "x_gs_uav_lag1": ("gs:RU:uav", "lag1"),
}
NAN = float("nan")


# ---------------------------------------------------------------------------
# Panel access
# ---------------------------------------------------------------------------

@dataclass
class Series:
    sid: str
    source: str
    side: str
    category: str
    months: list[str]
    y: np.ndarray
    eligible: bool
    _pos: dict[str, int] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self._pos = {m: j for j, m in enumerate(self.months)}

    @property
    def group(self) -> str:
        return f"{self.source}_{self.side}"

    @property
    def start(self) -> str:
        return self.months[0]

    @property
    def end(self) -> str:
        return self.months[-1]

    def pos(self, month: str) -> int | None:
        return self._pos.get(month)

    def value(self, month: str) -> float:
        j = self._pos.get(month)
        return float(self.y[j]) if j is not None else NAN

    def hist(self, T: str) -> np.ndarray:
        """Values of the months start..T (only data with month <= T)."""
        j = self._pos.get(T)
        if j is None:
            raise SbaiError(f"{self.sid}: origin {T} outside the series range {self.start}..{self.end}")
        return self.y[: j + 1]


class Panel:
    def __init__(self, df: pd.DataFrame):
        missing = [c for c in PANEL_COLUMNS if c not in df.columns]
        if missing:
            raise SbaiError(f"monthly panel: missing columns {missing}")
        self.series: dict[str, Series] = {}
        for sid, g in df.sort_values(["series_id", "month"], kind="mergesort").groupby("series_id", sort=True):
            months = g["month"].astype(str).tolist()
            for m in months:
                parse_month(m)
            if months != month_range(months[0], months[-1]):
                raise SbaiError(f"monthly panel: {sid} months are not contiguous")
            y = g["value"].to_numpy(dtype=float)
            if not np.all(np.isfinite(y)):
                raise SbaiError(f"monthly panel: {sid} has NaN/inf values inside its range")
            if (y < 0).any():
                raise SbaiError(f"monthly panel: {sid} has negative values")
            el = g["eligible"].astype(str).str.lower().map({"true": True, "false": False})
            if el.isna().any() or el.nunique() != 1:
                raise SbaiError(f"monthly panel: {sid} has an invalid or non-constant 'eligible' flag")
            src, side, cat = (g[c].iat[0] for c in ("source", "side", "category"))
            if sid != f"{src}:{side}:{cat}":
                raise SbaiError(f"monthly panel: series_id {sid!r} does not match source/side/category")
            self.series[sid] = Series(sid, src, side, cat, months, y, bool(el.iat[0]))
        if not self.series:
            raise SbaiError("monthly panel is empty")

    @classmethod
    def from_csv(cls, path: Path) -> "Panel":
        if not path.is_file():
            raise SbaiError(f"{path} not found. Run `python -I -m sbai build` first.")
        return cls(pd.read_csv(path, dtype={"month": str, "series_id": str, "source": str, "side": str,
                                            "category": str, "eligible": str}))

    @property
    def end_month(self) -> str:
        ends = {s.end for s in self.series.values()}
        if len(ends) != 1:
            raise SbaiError(f"monthly panel: series end in different months {sorted(ends)}")
        return ends.pop()

    def sids(self) -> list[str]:
        return sorted(self.series)

    def eligible_sids(self) -> list[str]:
        return [s for s in self.sids() if self.series[s].eligible]

    def truncate(self, T: str) -> "Panel":
        """Panel restricted to months <= T (series starting after T disappear)."""
        rows = []
        for s in self.series.values():
            for m, v in zip(s.months, s.y):
                if m <= T:
                    rows.append((s.sid, s.source, s.side, s.category, m, v, v, s.eligible))
        return Panel(pd.DataFrame(rows, columns=PANEL_COLUMNS))


def load_panel(settings: Settings) -> Panel:
    return Panel.from_csv(settings.path("processed") / "aylik_kayip_paneli.csv")


def all_categories(settings: Settings) -> list[str]:
    """Fixed sorted list of all canonical categories (from the mappings, independent of any truncation)."""
    return sorted(set(settings.gs_categories) | set(settings.oryx_categories))


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------

def ma3_at(y_hist: np.ndarray) -> float:
    """ma3 = mean of the available values among the last 3 months (>= 1 value)."""
    if len(y_hist) == 0:
        raise SbaiError("ma3 of an empty history")
    return float(np.mean(y_hist[-3:]))


def base_features(y: np.ndarray) -> dict[str, np.ndarray]:
    """Per-position features of one series; position j uses y[0..j] only."""
    n = len(y)
    L = np.log1p(y)
    out = {c: np.full(n, NAN) for c in LAG_COLUMNS}
    ma3 = np.full(n, NAN)
    ma6 = np.full(n, NAN)
    ma12 = np.full(n, NAN)
    std6 = np.full(n, NAN)
    for j in range(n):
        for k in range(1, 7):
            if j - k + 1 >= 0:
                out[f"lag{k}"][j] = L[j - k + 1]
        ma3[j] = np.mean(y[max(0, j - 2): j + 1])
        w6 = y[max(0, j - 5): j + 1]
        if len(w6) >= 3:
            ma6[j] = np.mean(w6)
            std6[j] = np.std(L[max(0, j - 5): j + 1])  # population std (ddof=0)
        w12 = y[max(0, j - 11): j + 1]
        if len(w12) >= 6:
            ma12[j] = np.mean(w12)
    out["ma3"] = ma3
    out["ma3_l"] = np.log1p(ma3)
    out["ma6_l"] = np.log1p(ma6)
    out["ma12_l"] = np.log1p(ma12)
    out["std6"] = std6
    out["mom1"] = out["lag1"] - out["lag2"]
    out["mom3"] = out["lag1"] - out["lag4"]
    out["dev6"] = out["lag1"] - out["ma6_l"]
    return out


def pair_series_id(s: Series) -> str:
    """rev. 9: the pair is the other side of the same fight in the same category: gs:RU:c <-> oryx:UA:c
    (enemy losses from GS, own losses from Oryx). A missing pair series gives a NaN feature."""
    if s.source == "gs" and s.side == "RU":
        return f"oryx:UA:{s.category}"
    if s.source == "oryx" and s.side == "UA":
        return f"gs:RU:{s.category}"
    raise SbaiError(f"{s.sid}: no pair rule for source/side {s.source}:{s.side} (expected gs:RU or oryx:UA)")


def feature_table(panel: Panel, h: int, categories: list[str]) -> pd.DataFrame:
    """One row per (series, month t) with the features for horizon h plus bookkeeping columns:
    series_id, month (t), pos (t - start), y (y_t), ma3 (raw ma3_t), eligible, target_month (t + h),
    y_target (y_{t+h} if that month is in the panel, else NaN)."""
    cat_dtype = pd.CategoricalDtype(categories)
    grp_dtype = pd.CategoricalDtype(GROUPS)
    base = {sid: base_features(s.y) for sid, s in panel.series.items()}
    for name, (ref, _) in EXO_FEATURES.items():
        if ref not in panel.series:
            raise SbaiError(f"feature {name}: reference series {ref} is not in the panel")
    frames = []
    for sid in panel.sids():
        s = panel.series[sid]
        if s.category not in categories:
            raise SbaiError(f"{sid}: category {s.category!r} not in the fixed category list")
        if s.group not in GROUPS:
            raise SbaiError(f"{sid}: group {s.group!r} not in {GROUPS}")
        n = len(s.months)
        b = base[sid]
        tgt = [month_add(m, h) for m in s.months]
        d = {"series_id": [sid] * n, "month": s.months, "pos": np.arange(n), "y": s.y.astype(float),
             "ma3": b["ma3"], "eligible": [s.eligible] * n, "target_month": tgt,
             "y_target": np.array([s.value(m) for m in tgt], dtype=float)}
        for c in LAG_COLUMNS + ["ma3_l", "ma6_l", "ma12_l", "std6", "mom1", "mom3", "dev6"]:
            d[c] = b[c]
        d["category"] = pd.Categorical([s.category] * n, dtype=cat_dtype)
        d["group"] = pd.Categorical([s.group] * n, dtype=grp_dtype)
        for name, (ref, col) in EXO_FEATURES.items():
            rs, vals = panel.series[ref], base[ref][col]
            d[name] = np.array([vals[j] if (j := rs.pos(m)) is not None else NAN for m in s.months], dtype=float)
        pair = panel.series.get(pair_series_id(s))
        if pair is None:
            d["x_pair_lag1"] = np.full(n, NAN)
        else:
            d["x_pair_lag1"] = np.log1p(np.array([pair.value(m) for m in s.months], dtype=float))
        frames.append(pd.DataFrame(d))
    ft = pd.concat(frames, ignore_index=True)
    ft["category"] = ft["category"].astype(cat_dtype)
    ft["group"] = ft["group"].astype(grp_dtype)
    return ft


def lgbm_training_rows(ft: pd.DataFrame, T: str) -> pd.DataFrame:
    """SPEC §9.3 training rows for origin T (ft built for horizon h): eligible series, t >= start + 2, t + h <= T."""
    tr = ft[ft["eligible"] & (ft["pos"] >= 2) & (ft["target_month"] <= T)]
    if tr["y_target"].isna().any():
        raise SbaiError(f"LightGBM training rows for origin {T} contain a missing target")
    return tr
