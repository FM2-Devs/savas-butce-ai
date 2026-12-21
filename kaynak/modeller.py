"""Modeller: tek bir yerde, aynı arayüzle.

Makine öğrenmesi modelleri (Ridge, Random Forest, LightGBM) özellik tablosundan log oran (hedef) öğrenir.
ETS klasik istatistik yöntemidir: her seriyi tek başına, yalnızca kendi geçmişiyle tahmin eder.
Her modelin denenen hiperparametre ızgarası IZGARALAR sözlüğündedir.
"""
import warnings

import numpy as np
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from kaynak.ozellikler import GIRDILER

TOHUM = 42

MODEL_ADLARI = {"ets": "ETS (istatistik)", "ridge": "Ridge regresyon", "rf": "Random Forest", "lgbm": "LightGBM"}

# Hiperparametre ızgaraları: eğitim döneminde hepsi denenir, en iyisi seçilir (kaynak/degerlendirme.py).
IZGARALAR = {
    "ets": {"sonumlu": [True, False], "log_olcek": [True, False]},
    "ridge": {"alpha": [0.1, 1, 10, 100]},
    "rf": {"max_depth": [4, 8, None], "min_samples_leaf": [5, 20], "max_features": [0.5, 1.0]},
    "lgbm": {"n_estimators": [100, 400], "learning_rate": [0.03, 0.1], "num_leaves": [7, 15, 31],
             "min_child_samples": [10, 20, 40]},
}


def ml_modeli(ad, p):
    """Ayarları verilen makine öğrenmesi modelini kurar (eksik değerler medyanla doldurulur)."""
    sayisal = [g for g in GIRDILER if g != "kalem_kodu"]
    if ad == "ridge":
        # Doğrusal model için kalem kodu sayı değil kategori: her kaleme ayrı bir 0/1 sütunu açılır.
        hazirlik = ColumnTransformer([
            ("sayi", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), sayisal),
            ("kalem", OneHotEncoder(handle_unknown="ignore"), ["kalem_kodu"])])
        return make_pipeline(hazirlik, Ridge(alpha=p["alpha"]))
    if ad == "rf":
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(n_estimators=300, random_state=TOHUM, n_jobs=2, **p))
    if ad == "lgbm":
        return LGBMRegressor(objective="regression_l1", subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                             random_state=TOHUM, n_jobs=2, verbose=-1, deterministic=True, force_row_wise=True, **p)
    raise ValueError(ad)


def ml_tahmin(ad, p, egitim, tahmin):
    """Eğitim satırlarıyla modeli kurar, tahmin satırları için log oran döndürür."""
    model = ml_modeli(ad, p)
    model.fit(egitim[GIRDILER], egitim["hedef"])
    return model.predict(tahmin[GIRDILER])


def ets_tahmin(gecmis, ufuklar, sonumlu=True, log_olcek=True):
    """Tek serinin geçmişinden 1..H ay sonrası tahmin (adet). Uyum bozulursa son 3 ayın ortalaması kullanılır."""
    yedek = float(np.mean(gecmis[-3:]))
    x = np.log1p(gecmis) if log_olcek else gecmis.astype(float)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            uyum = ExponentialSmoothing(x, trend="add", damped_trend=sonumlu,
                                        initialization_method="estimated").fit()
            tah = uyum.forecast(max(ufuklar))
    except Exception:
        return {h: yedek for h in ufuklar}
    sonuc = {}
    for h in ufuklar:
        v = float(np.expm1(tah[h - 1]) if log_olcek else tah[h - 1])
        sonuc[h] = yedek if not np.isfinite(v) or v > 10 * gecmis.max() else max(v, 0.0)
    return sonuc
