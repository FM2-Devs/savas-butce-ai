"""TAHMİN: Seçilen modeli tüm veriyle eğitip son aydan (2026-10) 1-5 ay sonrasını tahmin eder,
ardından bütçe ihtiyacını hesaplar.

Çalıştırma:  python -m kaynak.tahmin
"""
import ast

import pandas as pd

from kaynak.butce import butce_ihtiyacini_hesapla
from kaynak.degerlendirme import SONUC_KLASORU, UFUKLAR, gecmise_donuk_test, her_ufuk_icin_egitim_tablosu
from kaynak.veri import SON_AY, aylik_kayip_tablosunu_oku


def kullanilacak_modeli_sec():
    """Makine öğrenmesi modelleri içinden ayar seçimi dönemindeki hatası en düşük olanı seçer.
    Test sonucuna bakılmaz. ETS yalnızca karşılaştırma içindir. Döner: (model adı, ayarlar)."""
    karsilastirma = pd.read_csv(SONUC_KLASORU / "model_karsilastirma.csv")
    en_iyi = karsilastirma[karsilastirma["model"] != "ets"].sort_values("dogrulama_hatasi").iloc[0]
    return en_iyi["model"], ast.literal_eval(en_iyi["secilen_ayar"])


def gelecegi_tahmin_et_ve_butceyi_hesapla():
    """Seçilen modelle 2026-10'dan sonraki 1-5 ayı tahmin eder, bütçe ihtiyacını hesaplar ve sonuclar/ klasörüne yazar."""
    aylik_tablo = aylik_kayip_tablosunu_oku()
    model_adi, ayarlar = kullanilacak_modeli_sec()
    son_hedef_ayi = str(pd.Period(SON_AY, "M") + max(UFUKLAR))
    # Testteki fonksiyonun aynısı kullanılır; tek fark tahmin ayının son ay olması.
    # Hedef aylar henüz yaşanmadığı için "gercek" sütunu boş kalır.
    gelecek_donemi = {"tahmin_aylari": [SON_AY], "son_hedef_ayi": son_hedef_ayi}
    tahminler = gecmise_donuk_test(aylik_tablo, her_ufuk_icin_egitim_tablosu(aylik_tablo), model_adi, ayarlar, gelecek_donemi)

    # Gelecek 1, 3 ve 5 ayın toplam kaybı (her seri için)
    pencereler = []
    for pencere in (1, 3, 5):
        toplam = (tahminler[tahminler["ufuk"] <= pencere]
                  .groupby(["seri", "kalem", "taraf"], as_index=False)["tahmin"].sum())
        pencereler.append(toplam.rename(columns={"tahmin": "adet"}).assign(pencere=pencere))
    kayip_tahmini = pd.concat(pencereler, ignore_index=True)
    kayip_tahmini.to_csv(SONUC_KLASORU / "gelecek_tahmini.csv", index=False)

    ihtiyac, kappa = butce_ihtiyacini_hesapla(kayip_tahmini)
    ihtiyac.assign(kappa=kappa, model=model_adi).to_csv(SONUC_KLASORU / "butce_ihtiyaci.csv", index=False)
    print(f"model: {model_adi} {ayarlar}, kappa={kappa:.4f}")
    print(ihtiyac.groupby("pencere")["ihtiyac"].sum().round(0))


if __name__ == "__main__":
    gelecegi_tahmin_et_ve_butceyi_hesapla()
