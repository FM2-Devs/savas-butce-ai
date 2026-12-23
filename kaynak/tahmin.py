"""TAHMİN: Seçilen modeli tüm veriyle eğitip son aydan (2026-10) 1-5 ay sonrasını tahmin eder,
ardından bütçe ihtiyacını hesaplar.

Çalıştırma:  python -m kaynak.tahmin
"""
# Dosyada yazı olarak duran ayarları Python sözlüğüne çevirmek için
import ast

# Tablo işlemleri için
import pandas as pd

# Projenin diğer dosyalarından kullanılan fonksiyonlar
from kaynak.butce import butce_ihtiyacini_hesapla
from kaynak.degerlendirme import SONUC_KLASORU, UFUKLAR, gecmise_donuk_test, her_ufuk_icin_egitim_tablosu
from kaynak.veri import SON_AY, aylik_kayip_tablosunu_oku


def kullanilacak_modeli_sec():
    """Makine öğrenmesi modelleri içinden test hatası en düşük olanı seçer (LightGBM).
    ETS yalnızca karşılaştırma içindir. Döner: (model adı, ayarlar)."""
    # Bütün modellerin hatalarının bulunduğu tabloyu oku
    karsilastirma = pd.read_csv(SONUC_KLASORU / "model_karsilastirma.csv")
    # ETS'yi çıkar, test hatasına göre küçükten büyüğe sırala, ilk satırı (en iyisini) al
    en_iyi = karsilastirma[karsilastirma["model"] != "ets"].sort_values("test_dolar_hatasi").iloc[0]
    # Model adını ve ayarlarını geri ver
    return en_iyi["model"], ast.literal_eval(en_iyi["secilen_ayar"])


def gelecegi_tahmin_et_ve_butceyi_hesapla():
    """Seçilen modelle 2026-10'dan sonraki 1-5 ayı tahmin eder, bütçe ihtiyacını hesaplar ve sonuclar/ klasörüne yazar."""
    # Aylık kayıp tablosunu oku
    aylik_tablo = aylik_kayip_tablosunu_oku()
    # Kullanılacak modeli ve ayarlarını al
    model_adi, ayarlar = kullanilacak_modeli_sec()
    # Tahmin edilecek en uzak ay: 2026-10 + 5 ay = 2027-03
    son_hedef_ayi = str(pd.Period(SON_AY, "M") + max(UFUKLAR))
    # Testteki fonksiyonun aynısı kullanılır; tek fark tahmin ayının son ay olması.
    # Hedef aylar henüz yaşanmadığı için "gercek" sütunu boş kalır.
    # Tek tahmin ayı var: verinin son ayı
    gelecek_donemi = {"tahmin_aylari": [SON_AY], "son_hedef_ayi": son_hedef_ayi}
    # Modeli bütün veriyle eğit ve 1-5 ay sonrasını tahmin et
    tahminler = gecmise_donuk_test(aylik_tablo, her_ufuk_icin_egitim_tablosu(aylik_tablo), model_adi, ayarlar, gelecek_donemi)

    # Gelecek 1, 3 ve 5 ayın toplam kaybı (her seri için)
    # Üç pencerenin sonucu için boş liste
    pencereler = []
    # Sırayla gelecek 1 ay, 3 ay ve 5 ay
    for pencere in (1, 3, 5):
        # Pencerenin içindeki ayları seç (ör. 3 için: 1, 2 ve 3 ay sonrası)
        toplam = (tahminler[tahminler["ufuk"] <= pencere]
                  # Her serinin bu aylardaki tahminlerini topla
                  .groupby(["seri", "kalem", "taraf"], as_index=False)["tahmin"].sum())
        # Sütunun adını "adet" yap, hangi pencere olduğunu yaz ve listeye ekle
        pencereler.append(toplam.rename(columns={"tahmin": "adet"}).assign(pencere=pencere))
    # Üç pencereyi alt alta birleştir
    kayip_tahmini = pd.concat(pencereler, ignore_index=True)
    # Kayıp tahminlerini kaydet
    kayip_tahmini.to_csv(SONUC_KLASORU / "gelecek_tahmini.csv", index=False)

    # Kayıp adetlerinden bütçe ihtiyacını hesapla
    ihtiyac, kappa = butce_ihtiyacini_hesapla(kayip_tahmini)
    # Bütçe tablosunu kaydet (sitedeki Bütçe grafiği buradan okunur)
    ihtiyac.assign(kappa=kappa, model=model_adi).to_csv(SONUC_KLASORU / "butce_ihtiyaci.csv", index=False)
    # Kullanılan modeli ve kappa'yı ekrana yaz
    print(f"model: {model_adi} {ayarlar}, kappa={kappa:.4f}")
    # Her pencerenin toplam ihtiyacını ekrana yaz (milyon $)
    print(ihtiyac.groupby("pencere")["ihtiyac"].sum().round(0))


# Bu bölüm yalnızca dosya doğrudan çalıştırılınca çalışır
if __name__ == "__main__":
    gelecegi_tahmin_et_ve_butceyi_hesapla()
