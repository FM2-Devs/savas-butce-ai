"""T2 — GS monthly reconciliation, recomputed independently from the raw JSON:
raw_value(M) = cum_end(M) - cum_end(M-1) - corrections(M) for every series/month."""

import json
import math

import numpy as np
import pandas as pd


def _frame(path):
    recs = json.loads(path.read_text(encoding="utf-8"))
    df = pd.DataFrame(recs)
    df.index = pd.to_datetime(df["date"], format="%Y-%m-%d")
    assert df.index.is_unique and df.index.is_monotonic_increasing
    return df


def _category_daily(df, spec):
    def present(cols):
        return pd.concat([df[c].notna() if c in df.columns else pd.Series(False, index=df.index)
                          for c in cols], axis=1).all(axis=1)

    def total(cols):
        return sum(df[c].astype(float) for c in cols)

    val = pd.Series(np.nan, index=df.index)
    p_ok = present(spec["primary"])
    val[p_ok] = total(spec["primary"])[p_ok]
    if spec.get("fallback"):
        f_ok = ~p_ok & present(spec["fallback"])
        val[f_ok] = total(spec["fallback"])[f_ok]
    for c in spec.get("add_if_present", []):
        if c in df.columns:
            val = val + df[c].astype(float).fillna(0.0)
    return val


def _cum_end(series, month, tol):
    end = pd.Period(month, freq="M").end_time.normalize()
    win = series[(series.index >= end - pd.Timedelta(days=tol)) & (series.index <= end)]
    if win.empty:
        return None, math.nan
    d = win.index.max()
    return d, float(series.loc[d])


def test_t2_gs_monthly_reconciliation(cfg, mappings, gs_data_dir, interim, quality, need):
    tol = cfg["panel"]["month_end_tolerance_days"]
    start = cfg["panel"]["start_month"]
    end_month = quality["end_month"]
    gm = pd.read_csv(need(interim / "rusya_aylik_kayip_gs.csv"), dtype={"month": str})
    assert (gm["source"] == "gs").all() and (gm["side"] == "RU").all()
    assert list(gm.columns) == ["source", "side", "category", "month", "value", "raw_value", "corrections_applied"]

    frames = {fn: _frame(gs_data_dir / fn) for fn in {s["file"] for s in mappings["gs_fields"].values()}}
    corr = _frame(gs_data_dir / "russia_losses_equipment_correction.json")
    unknown_corr = set(corr.columns) - {"date", "day"} - set(mappings["gs_correction_fields"])
    assert not unknown_corr, f"unmapped correction fields: {unknown_corr}"

    months = [str(p) for p in pd.period_range(start, end_month, freq="M")]
    checked = 0
    for cat, spec in mappings["gs_fields"].items():
        daily = _category_daily(frames[spec["file"]], spec)
        fields = [f for f, c in mappings["gs_correction_fields"].items() if c == cat and f in corr.columns]
        cdelta = corr[fields].astype(float).fillna(0.0).sum(axis=1) if fields else pd.Series(0.0, index=corr.index)
        expected = []
        for m in months:
            prev = str(pd.Period(m, freq="M") - 1)
            d0, c0 = _cum_end(daily, prev, tol)
            d1, c1 = _cum_end(daily, m, tol)
            if d0 is None or d1 is None:
                expected.append((m, math.nan, math.nan))
                continue
            cs = float(cdelta[(cdelta.index > d0) & (cdelta.index <= d1)].sum())
            expected.append((m, c1 - c0 - cs, cs))
        first = next(i for i, e in enumerate(expected) if not math.isnan(e[1]))
        expected = expected[first:]
        got = gm[gm["category"] == cat].reset_index(drop=True)
        assert got["month"].tolist() == [e[0] for e in expected], f"{cat}: month rows differ"
        for (m, raw, cs), (_, row) in zip(expected, got.iterrows()):
            assert not math.isnan(raw), f"{cat} {m}: NaN inside the series range"
            # SPEC §18.4: float tolerances (values are integer counts, so any real difference is >= 1)
            assert math.isclose(row["raw_value"], raw, rel_tol=1e-12, abs_tol=1e-9), \
                f"{cat} {m}: raw_value {row['raw_value']} != recomputed {raw}"
            assert math.isclose(row["corrections_applied"], cs, rel_tol=1e-12, abs_tol=1e-9), \
                f"{cat} {m}: corrections {row['corrections_applied']} != {cs}"
            assert math.isclose(row["value"], max(raw, 0.0), rel_tol=1e-12, abs_tol=1e-9), \
                f"{cat} {m}: value is not max(raw_value, 0)"
            checked += 1
    assert checked == len(gm)
