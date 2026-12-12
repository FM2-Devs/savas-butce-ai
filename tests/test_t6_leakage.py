"""T6 — no feature leakage: for origins {2024-02, 2025-06, end_month-1} the features at T computed from the full
panel equal those computed from the panel truncated at T (NaN-aware exact equality), and every LightGBM training
row for (T, h) has t + h <= T."""

import numpy as np
import pandas as pd
import pytest

from sbai.ayarlar import load_settings
from sbai.model_girdileri import FEATURE_COLUMNS, Panel, all_categories, feature_table, lgbm_training_rows
from sbai.yardimci import month_add


@pytest.fixture(scope="module")
def setup(root, processed, need):
    settings = load_settings(root=root)
    panel = Panel.from_csv(need(processed / "aylik_kayip_paneli.csv"))
    horizons = [int(h) for h in settings.cfg["forecast"]["horizons"]]
    return settings, panel, horizons, all_categories(settings)


def _equal(a: pd.Series, b: pd.Series) -> bool:
    if isinstance(a.dtype, pd.CategoricalDtype) or isinstance(b.dtype, pd.CategoricalDtype):
        return a.dtype == b.dtype and a.astype(str).tolist() == b.astype(str).tolist()
    return np.array_equal(a.to_numpy(float), b.to_numpy(float), equal_nan=True)


def _origins(panel):
    return ["2024-02", "2025-06", month_add(panel.end_month, -1)]


@pytest.mark.parametrize("which", [0, 1, 2])
def test_t6_features_equal_under_truncation(which, setup):
    settings, panel, horizons, cats = setup
    T = _origins(panel)[which]
    trunc = panel.truncate(T)
    assert max(s.end for s in trunc.series.values()) == T
    for h in horizons:
        full = feature_table(panel, h, cats)
        cut = feature_table(trunc, h, cats)
        a = full[full["month"] == T].set_index("series_id").sort_index()
        b = cut[cut["month"] == T].set_index("series_id").sort_index()
        assert len(a) > 0 and a.index.tolist() == b.index.tolist(), f"T={T} h={h}: series at T differ"
        for col in FEATURE_COLUMNS + ["ma3", "y"]:
            assert _equal(a[col], b[col]), f"T={T} h={h}: feature {col} differs between full and truncated panel"
        # the whole training set for (T, h) is identical too (features and targets)
        tr_full = lgbm_training_rows(full, T).set_index(["series_id", "month"]).sort_index()
        tr_cut = lgbm_training_rows(cut, T).set_index(["series_id", "month"]).sort_index()
        assert tr_full.index.tolist() == tr_cut.index.tolist()
        for col in FEATURE_COLUMNS + ["ma3", "y_target"]:
            assert _equal(tr_full[col], tr_cut[col]), f"T={T} h={h}: training column {col} differs"


@pytest.mark.parametrize("which", [0, 1, 2])
def test_t6_training_rows_respect_origin(which, setup):
    settings, panel, horizons, cats = setup
    T = _origins(panel)[which]
    for h in horizons:
        tr = lgbm_training_rows(feature_table(panel, h, cats), T)
        assert len(tr) > 0
        assert all(month_add(t, h) <= T for t in tr["month"]), f"T={T} h={h}: a training row has t + h > T"
        assert (tr["target_month"] == [month_add(t, h) for t in tr["month"]]).all()
        assert tr["eligible"].all() and (tr["pos"] >= 2).all()
        assert tr["y_target"].notna().all()
