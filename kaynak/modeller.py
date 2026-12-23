"""MODELLER: Kullanılan dört tahmin modeli ve denenecek ayarları.

- ETS: Klasik istatistik yöntemi. Her seriyi yalnızca kendi geçmişine bakarak tahmin eder.
- Ridge, Random Forest, LightGBM: Makine öğrenmesi. Eğitim tablosundaki 19 girdiden hedefi öğrenir.
"""
# Kütüphanelerin uyarı mesajlarını susturmak için
import warnings

# Matematik işlemleri için
import numpy as np
# LightGBM modeli
from lightgbm import LGBMRegressor
# Farklı sütunlara farklı hazırlık uygulamak için
from sklearn.compose import ColumnTransformer
# Random Forest modeli
from sklearn.ensemble import RandomForestRegressor
# Boş değerleri doldurmak için
from sklearn.impute import SimpleImputer
# Ridge regresyon modeli
from sklearn.linear_model import Ridge
# Hazırlık adımlarını ve modeli tek zincirde birleştirmek için
from sklearn.pipeline import make_pipeline
# Kategoriyi 0/1 sütunlarına çevirmek ve sayıları aynı ölçeğe getirmek için
from sklearn.preprocessing import OneHotEncoder, StandardScaler
# ETS (üstel düzleştirme) modeli
from statsmodels.tsa.holtwinters import ExponentialSmoothing

# Modele verilecek 19 girdi sütununun adları
from kaynak.ozellikler import GIRDI_SUTUNLARI

RASTGELELIK_TOHUMU = 42   # aynı tohum = her çalıştırmada aynı sonuç

# Modellerin koddaki kısa adı ve ekranda görünen adı
MODEL_ADLARI = {"ets": "ETS (istatistik)", "ridge": "Ridge regresyon", "rf": "Random Forest", "lgbm": "LightGBM"}

# Her model için denenecek ayar değerleri. Tüm kombinasyonlar denenir, en iyisi seçilir (kaynak/degerlendirme.py).
HIPERPARAMETRE_IZGARALARI = {
    "ets": {"sonumlu": [True, False],                 # eğilim zamanla yavaşlasın mı?
            "log_olcek": [True, False]},              # sayılar log ölçeğinde mi işlensin?
    "ridge": {"alpha": [0.1, 1, 10, 100]},            # büyük katsayılara verilen ceza
    "rf": {"max_depth": [4, 8, None],                 # ağacın en fazla kaç kat derinleşeceği (None = sınır yok)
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
    # --- RIDGE REGRESYON: her girdiye bir katsayı öğrenen doğrusal model ---
    if model_adi == "ridge":
        # Doğrusal modelde kalem kodu bir sayı gibi kullanılamaz: her kalem için ayrı 0/1 sütunu açılır.
        # Kalem kodu dışındaki bütün girdileri sayısal girdi olarak al
        sayisal_girdiler = [girdi for girdi in GIRDI_SUTUNLARI if girdi != "kalem_kodu"]
        # İki grup sütuna ayrı ayrı hazırlık uygula
        girdi_hazirligi = ColumnTransformer([
            # Sayılar: boşları medyanla doldur, sonra hepsini aynı ölçeğe getir (ortalama 0, standart sapma 1)
            ("sayi", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), sayisal_girdiler),
            # Kalem: her kalem için ayrı 0/1 sütunu aç (bilinmeyen kalem gelirse hata verme, hepsini 0 yap)
            ("kalem", OneHotEncoder(handle_unknown="ignore"), ["kalem_kodu"])])
        # Önce hazırlık, sonra Ridge. alpha büyüdükçe katsayılar daha çok küçültülür (ezberi azaltır)
        return make_pipeline(girdi_hazirligi, Ridge(alpha=ayarlar["alpha"]))
    # --- RANDOM FOREST: birbirinden bağımsız ağaçların ortalaması ---
    if model_adi == "rf":
        # Önce boş değerleri medyanla doldur
        return make_pipeline(SimpleImputer(strategy="median"),
                             # 300 ağaç kur; n_jobs=2: iki işlemciyle çalış; **ayarlar: ızgaradan gelen ayarları buraya ekle
                             RandomForestRegressor(n_estimators=300, random_state=RASTGELELIK_TOHUMU, n_jobs=2, **ayarlar))
    # --- LIGHTGBM: sırayla kurulan, her biri öncekilerin hatasını düzelten ağaçlar ---
    if model_adi == "lgbm":
        # Medyan hedefi (L1): aşırı aylar modeli kendine çekmesin. Her ağaç verinin ve girdilerin %80'ini görür.
        # regression_l1: mutlak hatayı azalt;  subsample=0.8: satırların %80'i;  colsample_bytree=0.8: girdilerin %80'i
        return LGBMRegressor(objective="regression_l1", subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                             # Sabit tohum ve deterministic=True: her çalıştırmada aynı sonuç;  verbose=-1: ekrana yazı yazma
                             random_state=RASTGELELIK_TOHUMU, n_jobs=2, verbose=-1, deterministic=True,
                             # **ayarlar: ağaç sayısı, öğrenme hızı, yaprak sayısı ve yaprakta en az örnek ızgaradan gelir
                             force_row_wise=True, **ayarlar)
    # Buraya gelindiyse model adı yanlış yazılmıştır: hata ver
    raise ValueError(f"Bilinmeyen model: {model_adi}")


def makine_ogrenmesi_ile_tahmin_et(model_adi, ayarlar, egitim_satirlari, tahmin_satirlari):
    """Modeli eğitim satırlarıyla eğitir, tahmin satırları için hedefi (log oran) tahmin eder."""
    # 1) Modeli istenen ayarlarla kur
    model = makine_ogrenmesi_modeli_kur(model_adi, ayarlar)
    # 2) Eğit: girdilere bakıp hedefi bulmayı öğrensin
    model.fit(egitim_satirlari[GIRDI_SUTUNLARI], egitim_satirlari["hedef"])
    # 3) Yeni satırlar için tahmin yaptır ve sonucu geri ver
    return model.predict(tahmin_satirlari[GIRDI_SUTUNLARI])


def ets_ile_tahmin_et(gecmis_kayiplar, ufuklar, sonumlu=True, log_olcek=True):
    """Tek bir serinin geçmiş aylık kayıplarından 1..5 ay sonrasını tahmin eder (adet olarak).
    Döner: {kaç ay sonrası: tahmin}. Model kurulamazsa veya uçuk sonuç verirse son 3 ayın ortalaması kullanılır."""
    # Bir sorun çıkarsa kullanılacak tahmin: son 3 ayın ortalaması
    yedek_tahmin = float(np.mean(gecmis_kayiplar[-3:]))
    # Ayar açıksa sayıları log ölçeğine çevir, kapalıysa olduğu gibi kullan
    seri = np.log1p(gecmis_kayiplar) if log_olcek else gecmis_kayiplar.astype(float)
    # Model kurulurken hata çıkarsa program durmasın, aşağıdaki "except" bölümüne geçsin
    try:
        # Kütüphanenin uyarı mesajlarını ekrana yazdırma
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            # Toplamsal eğilimli üstel düzleştirme: seviye ve eğilim katsayılarını kendisi bulur.
            # trend="add": eğilim toplanarak eklenir;  damped_trend: eğilim ileriye gittikçe yavaşlasın mı?
            model = ExponentialSmoothing(seri, trend="add", damped_trend=sonumlu,
                                         # Başlangıç seviyesi ve eğilimi de veriden bulunur;  fit(): modeli bu seriye uydurur
                                         initialization_method="estimated").fit()
            # En uzak ufka kadar (ör. 5 ay) ileriyi tahmin et
            ileri_tahminler = model.forecast(max(ufuklar))
    # Model kurulamadıysa...
    except Exception:
        # ...bütün ufuklar için yedek tahmini geri ver
        return {ufuk: yedek_tahmin for ufuk in ufuklar}
    # Sonuçları koyacağımız boş sözlük (kaç ay sonrası -> tahmin)
    sonuc = {}
    # Her ufku (1, 2, 3, 4, 5 ay) tek tek işle
    for ufuk in ufuklar:
        # O ayın tahminini al (liste 0'dan başladığı için ufuk - 1); log kullanıldıysa adede geri çevir
        tahmin = float(np.expm1(ileri_tahminler[ufuk - 1]) if log_olcek else ileri_tahminler[ufuk - 1])
        # Uçuk mu? Sayı değilse ya da geçmişteki en yüksek değerin 10 katını aşıyorsa evet
        ucuk_mu = not np.isfinite(tahmin) or tahmin > 10 * gecmis_kayiplar.max()
        # Uçuksa yedek tahmini, değilse modelin tahminini yaz (eksi olamaz)
        sonuc[ufuk] = yedek_tahmin if ucuk_mu else max(tahmin, 0.0)
    # Bütün ufukların tahminlerini geri ver
    return sonuc
