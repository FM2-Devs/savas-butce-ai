"""DEĞERLENDİRME: Modelleri geçmişe dönük test eder, hatayı ölçer ve en iyi ayarları seçer.

Nasıl test ediliyor?
  Geçmişte bir "tahmin ayı" seçilir (ör. 2025-10). Model yalnızca o aya kadar bilinen verilerle eğitilir
  ve 1, 2, 3, 4, 5 ay sonrasını tahmin eder. Sonra tahmin gerçekleşen değerle karşılaştırılır.

İki dönem kullanılır:
  - Ayar seçimi dönemi: 2024-05 ... 2025-09 (iki ayda bir), hedefi en geç 2025-10 olan tahminler.
    Bu dönemdeki hata, tablolarda "dogrulama_hatasi" sütunudur.
  - Test dönemi: 2025-10 ... 2026-09 (her ay), hedefi en geç 2026-10 olan tahminler.
Test ayları ayar seçimine hiç karışmaz. Test sırasında model her ay, o aya kadar gerçekleşmiş
verilerle (önceki test ayları dahil) yeniden eğitilir; gerçek hayatta da böyle olurdu.

Hata ölçüsü (dolar hatası): tahmin edilen kayıpların dolar değeri, gerçekleşenden yüzde kaç sapmış?
  toplam(|tahmin - gerçek| x birim fiyat) / toplam(gerçek x birim fiyat)

Çalıştırma:  python -m kaynak.degerlendirme
"""
# Ayarların bütün kombinasyonlarını üretmek için
import itertools
# Çalışma süresini ölçmek için
import time
# Dosya yolları için
from pathlib import Path

# Matematik işlemleri için
import numpy as np
# Tablo işlemleri için
import pandas as pd

# Projenin diğer dosyalarından kullanılan fonksiyonlar
from kaynak.butce import birim_fiyatlari_oku
from kaynak.modeller import (HIPERPARAMETRE_IZGARALARI, MODEL_ADLARI, ets_ile_tahmin_et,
                             makine_ogrenmesi_ile_tahmin_et)
from kaynak.ozellikler import (egitim_tablosu_olustur, egitimde_kullanilabilecek_satirlar, log_orani_adede_cevir,
                               tahmin_edilecek_satirlar)
from kaynak.veri import aylik_kayip_tablosunu_oku

# Projenin ana klasörü
PROJE_KLASORU = Path(__file__).resolve().parent.parent
# Sonuç tablolarının kaydedileceği klasör
SONUC_KLASORU = PROJE_KLASORU / "sonuclar"
UFUKLAR = [1, 2, 3, 4, 5]          # kaç ay sonrası tahmin ediliyor
EN_AZ_GECMIS_AY = 24               # bir serinin en az 24 aylık geçmişi varsa tahmin edilir

# Ayarların denendiği dönem ("2M" = iki ayda bir)
AYAR_SECIM_DONEMI = {"tahmin_aylari": [str(ay) for ay in pd.period_range("2024-05", "2025-09", freq="2M")],
                     "son_hedef_ayi": "2025-10"}
# Modellerin yarıştığı dönem ("M" = her ay)
TEST_DONEMI = {"tahmin_aylari": [str(ay) for ay in pd.period_range("2025-10", "2026-09", freq="M")],
               "son_hedef_ayi": "2026-10"}


def her_ufuk_icin_egitim_tablosu(aylik_tablo):
    """1, 2, 3, 4 ve 5 ay sonrası için ayrı ayrı eğitim tablosu kurar. Döner: {ufuk: tablo}."""
    # Her ufuk için ayrı tablo kur, çünkü hedef (kaç ay sonrası) her birinde farklı
    return {ufuk: egitim_tablosu_olustur(aylik_tablo, ufuk) for ufuk in UFUKLAR}


def gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem):
    """Dönemdeki her tahmin ayı ve her ufuk için tahmin üretir, gerçek değerle yan yana koyar.
    Döner sütunlar: seri, tahmin_ayi, ufuk, tahmin, hedef_ay, gercek, kaynak, taraf, kalem."""
    # Her serinin veride göründüğü ilk ay
    serinin_ilk_ayi = aylik_tablo.groupby("seri")["ay"].min()
    # Satırlar ay, sütunlar seri olacak biçime getir (gerçek değerleri kolayca bulmak için)
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    # Bütün tahminleri biriktireceğimiz boş liste
    sonuclar = []
    # Dönemdeki her ay için "bugün bu ay olsaydı" diye düşünüp tahmin yap
    for tahmin_ayi in donem["tahmin_aylari"]:
        # Yalnızca yeterince uzun geçmişi olan seriler tahmin edilir
        # Seri listesini hazırla
        tahmin_edilecek_seriler = [seri for seri, ilk_ay in serinin_ilk_ayi.items()
                                   # İlk ay ve tahmin ayı dahil en az 24 aylık veri olmalı (+ 1: ilk ayı da saymak için)
                                   if (pd.Period(tahmin_ayi, "M") - pd.Period(ilk_ay, "M")).n + 1 >= EN_AZ_GECMIS_AY]
        # Hedef ayı dönemin son ayını geçmeyen ufuklar
        # Dönemin dışına taşan ufukları çıkar
        ufuklar = [ufuk for ufuk in UFUKLAR if str(pd.Period(tahmin_ayi, "M") + ufuk) <= donem["son_hedef_ayi"]]

        if model_adi == "ets":
            # ETS: her seri kendi geçmişiyle ayrı ayrı tahmin edilir
            # Serileri tek tek gez
            for seri in tahmin_edilecek_seriler:
                # Serinin yalnızca tahmin ayına kadarki değerlerini al (sonrası modele gösterilmez)
                gecmis_kayiplar = genis_tablo[seri].loc[:tahmin_ayi].dropna().to_numpy(float)
                # ETS ile 1-5 ay sonrasını tahmin et, her ufkun sonucunu tek tek al
                for ufuk, tahmin in ets_ile_tahmin_et(gecmis_kayiplar, ufuklar, **ayarlar).items():
                    # Sonucu listeye ekle: hangi seri, hangi ay, kaç ay sonrası, tahmin
                    sonuclar.append((seri, tahmin_ayi, ufuk, tahmin))
            # ETS bitti: aşağıdaki makine öğrenmesi bölümünü atla, sonraki tahmin ayına geç
            continue

        # Makine öğrenmesi: her ufuk için model, tahmin ayına kadar bilinen satırlarla yeniden eğitilir
        # Her ufuk için ayrı bir model eğitilir
        for ufuk in ufuklar:
            # Bu ufkun eğitim tablosunu al
            tablo = egitim_tablolari[ufuk]
            # Modelin öğreneceği satırlar: cevabı tahmin ayına kadar belli olmuş olanlar
            egitim_satirlari = egitimde_kullanilabilecek_satirlar(tablo, tahmin_ayi)
            # Tahmin edilecek satırlar: tahmin ayının kendisi
            tahmin_satirlari = tahmin_edilecek_satirlar(tablo, tahmin_ayi, tahmin_edilecek_seriler)
            # Modeli eğit ve tahmin yaptır (sonuç log oran olarak gelir)
            tahmin_log_oran = makine_ogrenmesi_ile_tahmin_et(model_adi, ayarlar, egitim_satirlari, tahmin_satirlari)
            # Log oranı kayıp adedine çevir
            tahmin_adet = log_orani_adede_cevir(tahmin_log_oran, tahmin_satirlari["son3_ortalama"].to_numpy())
            # Bütün serilerin tahminlerini listeye ekle
            sonuclar += [(seri, tahmin_ayi, ufuk, adet) for seri, adet in zip(tahmin_satirlari["seri"], tahmin_adet)]

    # Listeyi tabloya çevir
    sonuc_tablosu = pd.DataFrame(sonuclar, columns=["seri", "tahmin_ayi", "ufuk", "tahmin"])
    # Tahmin edilen ay = tahmin ayı + ufuk
    sonuc_tablosu["hedef_ay"] = [str(pd.Period(ay, "M") + ufuk) for ay, ufuk in zip(sonuc_tablosu["tahmin_ayi"], sonuc_tablosu["ufuk"])]
    # O ayda gerçekleşen kaybı bul, tahminin yanına yaz (henüz yaşanmadıysa boş kalır)
    sonuc_tablosu["gercek"] = [genis_tablo[seri].get(ay, np.nan) for ay, seri in zip(sonuc_tablosu["hedef_ay"], sonuc_tablosu["seri"])]
    # Seri adını ":" işaretinden bölüp üç ayrı sütun yap
    sonuc_tablosu[["kaynak", "taraf", "kalem"]] = sonuc_tablosu["seri"].str.split(":", expand=True)
    # Tahmin ile gerçeğin yan yana durduğu tabloyu geri ver
    return sonuc_tablosu


def dolar_hatasi_hesapla(sonuc_tablosu):
    """Dolar hatası: her (tahmin ayı, ufuk) için ayrı hesaplanır, sonra ortalaması alınır.
    Döner: (genel ortalama, ufuk bazında ortalama)."""
    # Her satırın kalemine karşılık gelen birim fiyatı bul (milyon $)
    birim_fiyat = sonuc_tablosu["kalem"].map(birim_fiyatlari_oku())
    # İki yeni sütun ekle
    tablo = sonuc_tablosu.assign(
        # Dolar olarak hata = |tahmin - gerçek| x birim fiyat (abs(): eksi işaretini kaldırır)
        hata_dolar=(sonuc_tablosu["tahmin"] - sonuc_tablosu["gercek"]).abs() * birim_fiyat,
        # Dolar olarak gerçek kayıp; fiyatı bilinmeyen kalemler (boş kalanlar) atılır
        gercek_dolar=sonuc_tablosu["gercek"] * birim_fiyat).dropna(subset=["hata_dolar"])
    # Aynı tahmin ayı ve ufuktaki bütün serileri topla
    her_tahmin_icin = tablo.groupby(["tahmin_ayi", "ufuk"])[["hata_dolar", "gercek_dolar"]].sum()
    # Hata oranı = toplam hata / toplam gerçek kayıp (0,338 = %33,8)
    her_tahmin_icin["oran"] = her_tahmin_icin["hata_dolar"] / her_tahmin_icin["gercek_dolar"]
    # Bütün oranların ortalamasını ve ayrıca ufuk ufuk ortalamasını geri ver
    return her_tahmin_icin["oran"].mean(), her_tahmin_icin.groupby("ufuk")["oran"].mean()


def seri_bazinda_yuzde_hata(sonuc_tablosu):
    """Her serinin kendi yüzde hatası: toplam |tahmin - gerçek| / toplam gerçek."""
    # Her satır için |tahmin - gerçek| hesapla
    tablo = sonuc_tablosu.assign(mutlak_hata=(sonuc_tablosu["tahmin"] - sonuc_tablosu["gercek"]).abs())
    # Hataları ve gerçek değerleri seri seri topla
    toplamlar = tablo.groupby("seri")[["mutlak_hata", "gercek"]].sum()
    # Hata toplamını gerçek toplamına böl (gerçek 0 ise boş bırak, 0'a bölünmez)
    return (toplamlar["mutlak_hata"] / toplamlar["gercek"].replace(0, np.nan)).rename("yuzde_hata")


def en_iyi_ayari_sec(aylik_tablo, egitim_tablolari, model_adi):
    """Izgaradaki her ayar kombinasyonunu ayar seçimi döneminde test eder, dolar hatası en düşük olanı seçer.
    Döner: (en iyi ayar, tüm denemelerin tablosu)."""
    # Bu modelin denenecek ayar değerleri
    izgara = HIPERPARAMETRE_IZGARALARI[model_adi]
    # itertools.product: bütün kombinasyonları üretir (LightGBM için 2 x 2 x 3 x 3 = 36)
    aday_ayarlar = [dict(zip(izgara, degerler)) for degerler in itertools.product(*izgara.values())]
    # Her kombinasyonla ayar seçimi döneminde test yap, dolar hatasını al ([0] = genel ortalama)
    hatalar = [dolar_hatasi_hesapla(gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayar, AYAR_SECIM_DONEMI))[0]
               for ayar in aday_ayarlar]
    # argmin: en küçük hatanın kaçıncı sırada olduğunu verir; o sıradaki ayarı seç
    en_iyi_ayar = aday_ayarlar[int(np.argmin(hatalar))]
    # Bütün denemeleri hatalarıyla tabloya yaz, en iyiden en kötüye sırala
    deneme_tablosu = pd.DataFrame(aday_ayarlar).assign(dogrulama_hatasi=hatalar).sort_values("dogrulama_hatasi")
    # Seçilen ayarı ve deneme tablosunu geri ver
    return en_iyi_ayar, deneme_tablosu.reset_index(drop=True)


def tum_modelleri_degerlendir():
    """Her model için: ayar seçimi -> test. Sonuçlar sonuclar/ klasörüne yazılır."""
    # Kayıt klasörü yoksa oluştur
    (SONUC_KLASORU / "ayar").mkdir(parents=True, exist_ok=True)
    # Aylık kayıp tablosunu oku
    aylik_tablo = aylik_kayip_tablosunu_oku()
    # 1-5 ay sonrası için eğitim tablolarını kur
    egitim_tablolari = her_ufuk_icin_egitim_tablosu(aylik_tablo)
    # Özet satırları ve bütün tahminler için iki boş liste
    ozet, tum_tahminler = [], []
    # Dört modeli sırayla işle: ETS, Ridge, Random Forest, LightGBM
    for model_adi in MODEL_ADLARI:
        # Süreyi ölçmek için başlangıç anını kaydet
        baslangic = time.time()
        # 1) Bu model için en iyi ayarı seç
        en_iyi_ayar, deneme_tablosu = en_iyi_ayari_sec(aylik_tablo, egitim_tablolari, model_adi)
        # Bütün denemeleri dosyaya kaydet
        deneme_tablosu.to_csv(SONUC_KLASORU / "ayar" / f"{model_adi}.csv", index=False)
        # 2) Seçilen ayarla test döneminde tahmin yap
        test_sonucu = gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, en_iyi_ayar, TEST_DONEMI)
        # 3) Test hatasını hesapla
        test_hatasi, ufuk_hatalari = dolar_hatasi_hesapla(test_sonucu)
        # Tahminleri model adıyla birlikte sakla
        tum_tahminler.append(test_sonucu.assign(model=model_adi))
        # Bu modelin özet satırı: adı, seçilen ayarı, hataları ve süresi
        ozet.append({"model": model_adi, "ad": MODEL_ADLARI[model_adi], "secilen_ayar": str(en_iyi_ayar),
                     "denenen_ayar": len(deneme_tablosu), "dogrulama_hatasi": deneme_tablosu["dogrulama_hatasi"].min(),
                     "test_dolar_hatasi": test_hatasi,
                     "test_seri_hatasi_medyan": seri_bazinda_yuzde_hata(test_sonucu).median(),
                     **{f"ufuk_{ufuk}": hata for ufuk, hata in ufuk_hatalari.items()},
                     "sure_sn": round(time.time() - baslangic, 1)})
        # Sonucu ekrana yaz
        print(f"{MODEL_ADLARI[model_adi]:18s} ayar={en_iyi_ayar}  test dolar hatası=%{test_hatasi * 100:.1f}")
    # Model karşılaştırma tablosunu kaydet (sitedeki Kıyas grafiği buradan okunur)
    pd.DataFrame(ozet).to_csv(SONUC_KLASORU / "model_karsilastirma.csv", index=False)
    # Bütün test tahminlerini tek dosyaya kaydet
    pd.concat(tum_tahminler).to_csv(SONUC_KLASORU / "test_tahminleri.csv", index=False)


# Bu bölüm yalnızca dosya doğrudan çalıştırılınca çalışır
if __name__ == "__main__":
    tum_modelleri_degerlendir()
