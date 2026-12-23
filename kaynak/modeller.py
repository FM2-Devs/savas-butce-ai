"""MODELLER: Kullanılan dört tahmin modeli ve denenecek ayarları.

- ETS: Klasik istatistik yöntemi. Her seriyi yalnızca kendi geçmişine bakarak tahmin eder.
- Ridge, Random Forest, LightGBM: Makine öğrenmesi. Eğitim tablosundaki 19 girdiden hedefi öğrenir.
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

from kaynak.ozellikler import GIRDI_SUTUNLARI

RASTGELELIK_TOHUMU = 42   # aynı tohum = her çalıştırmada aynı sonuç

MODEL_ADLARI = {"ets": "ETS (istatistik)", "ridge": "Ridge regresyon", "rf": "Random Forest", "lgbm": "LightGBM"}

# Her model için denenecek ayar değerleri. Tüm kombinasyonlar denenir, en iyisi seçilir (kaynak/degerlendirme.py).
HIPERPARAMETRE_IZGARALARI = {
    "ets": {"sonumlu": [True, False],                 # eğilim zamanla yavaşlasın mı?
            "log_olcek": [True, False]},              # sayılar log ölçeğinde mi işlensin?
    "ridge": {"alpha": [0.1, 1, 10, 100]},            # büyük katsayılara verilen ceza
    "rf": {"max_depth": [4, 8, None],                 # ağacın en fazla kaç kat derinleşeceği
           "min_samples_leaf": [5, 20],               # bir yaprakta en az kaç satır olacağı
           "max_features": [0.5, 1.0]},               # her bölmede girdilerin ne kadarına bakılacağı
    "lgbm": {"n_estimators": [100, 400],              # kaç ağaç kurulacağı
             "learning_rate": [0.03, 0.1],            # her ağacın düzeltmesinin ne kadarının ekleneceği
             "num_leaves": [7, 15, 31],               # bir ağaçta en fazla kaç yaprak olacağı
             "min_child_samples": [10, 20, 40]},      # bir yaprakta en az kaç satır olacağı
}


def makine_ogrenmesi_modeli_kur(model_adi, ayarlar):
    """Adı ve ayarları verilen makine öğrenmesi modelini kurar (henüz eğitilmemiş hâlde).
    Ridge ve Random Forest'ta eksik girdiler (ör. 12 aylık geçmişi olmayan ilk aylar) medyanla doldurulur;
    LightGBM eksik değerlerle kendisi başa çıkar."""
    if model_adi == "ridge":
        # Doğrusal modelde kalem kodu bir sayı gibi kullanılamaz: her kalem için ayrı 0/1 sütunu açılır.
        sayisal_girdiler = [girdi for girdi in GIRDI_SUTUNLARI if girdi != "kalem_kodu"]
        girdi_hazirligi = ColumnTransformer([
            ("sayi", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), sayisal_girdiler),
            ("kalem", OneHotEncoder(handle_unknown="ignore"), ["kalem_kodu"])])
        return make_pipeline(girdi_hazirligi, Ridge(alpha=ayarlar["alpha"]))
    if model_adi == "rf":
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(n_estimators=300, random_state=RASTGELELIK_TOHUMU, n_jobs=2, **ayarlar))
    if model_adi == "lgbm":
        # Medyan hedefi (L1): aşırı aylar modeli kendine çekmesin. Her ağaç verinin ve girdilerin %80'ini görür.
        return LGBMRegressor(objective="regression_l1", subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                             random_state=RASTGELELIK_TOHUMU, n_jobs=2, verbose=-1, deterministic=True,
                             force_row_wise=True, **ayarlar)
    raise ValueError(f"Bilinmeyen model: {model_adi}")


def makine_ogrenmesi_ile_tahmin_et(model_adi, ayarlar, egitim_satirlari, tahmin_satirlari):
    """Modeli eğitim satırlarıyla eğitir, tahmin satırları için hedefi (log oran) tahmin eder."""
    model = makine_ogrenmesi_modeli_kur(model_adi, ayarlar)
    model.fit(egitim_satirlari[GIRDI_SUTUNLARI], egitim_satirlari["hedef"])
    return model.predict(tahmin_satirlari[GIRDI_SUTUNLARI])


def ets_ile_tahmin_et(gecmis_kayiplar, ufuklar, sonumlu=True, log_olcek=True):
    """Tek bir serinin geçmiş aylık kayıplarından 1..5 ay sonrasını tahmin eder (adet olarak).
    Döner: {kaç ay sonrası: tahmin}. Model kurulamazsa veya uçuk sonuç verirse son 3 ayın ortalaması kullanılır."""
    yedek_tahmin = float(np.mean(gecmis_kayiplar[-3:]))
    seri = np.log1p(gecmis_kayiplar) if log_olcek else gecmis_kayiplar.astype(float)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # Toplamsal eğilimli üstel düzleştirme: seviye ve eğilim katsayılarını kendisi bulur.
            model = ExponentialSmoothing(seri, trend="add", damped_trend=sonumlu,
                                         initialization_method="estimated").fit()
            ileri_tahminler = model.forecast(max(ufuklar))
    except Exception:
        return {ufuk: yedek_tahmin for ufuk in ufuklar}
    sonuc = {}
    for ufuk in ufuklar:
        tahmin = float(np.expm1(ileri_tahminler[ufuk - 1]) if log_olcek else ileri_tahminler[ufuk - 1])
        ucuk_mu = not np.isfinite(tahmin) or tahmin > 10 * gecmis_kayiplar.max()
        sonuc[ufuk] = yedek_tahmin if ucuk_mu else max(tahmin, 0.0)
    return sonuc
