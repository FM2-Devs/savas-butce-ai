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
import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from kaynak.butce import birim_fiyatlari_oku
from kaynak.modeller import (HIPERPARAMETRE_IZGARALARI, MODEL_ADLARI, ets_ile_tahmin_et,
                             makine_ogrenmesi_ile_tahmin_et)
from kaynak.ozellikler import (egitim_tablosu_olustur, egitimde_kullanilabilecek_satirlar, log_orani_adede_cevir,
                               tahmin_edilecek_satirlar)
from kaynak.veri import aylik_kayip_tablosunu_oku

PROJE_KLASORU = Path(__file__).resolve().parent.parent
SONUC_KLASORU = PROJE_KLASORU / "sonuclar"
UFUKLAR = [1, 2, 3, 4, 5]          # kaç ay sonrası tahmin ediliyor
EN_AZ_GECMIS_AY = 24               # bir serinin en az 24 aylık geçmişi varsa tahmin edilir

AYAR_SECIM_DONEMI = {"tahmin_aylari": [str(ay) for ay in pd.period_range("2024-05", "2025-09", freq="2M")],
                     "son_hedef_ayi": "2025-10"}
TEST_DONEMI = {"tahmin_aylari": [str(ay) for ay in pd.period_range("2025-10", "2026-09", freq="M")],
               "son_hedef_ayi": "2026-10"}


def her_ufuk_icin_egitim_tablosu(aylik_tablo):
    """1, 2, 3, 4 ve 5 ay sonrası için ayrı ayrı eğitim tablosu kurar. Döner: {ufuk: tablo}."""
    return {ufuk: egitim_tablosu_olustur(aylik_tablo, ufuk) for ufuk in UFUKLAR}


def gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem):
    """Dönemdeki her tahmin ayı ve her ufuk için tahmin üretir, gerçek değerle yan yana koyar.
    Döner sütunlar: seri, tahmin_ayi, ufuk, tahmin, hedef_ay, gercek, kaynak, taraf, kalem."""
    serinin_ilk_ayi = aylik_tablo.groupby("seri")["ay"].min()
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    sonuclar = []
    for tahmin_ayi in donem["tahmin_aylari"]:
        # Yalnızca yeterince uzun geçmişi olan seriler tahmin edilir
        tahmin_edilecek_seriler = [seri for seri, ilk_ay in serinin_ilk_ayi.items()
                                   if (pd.Period(tahmin_ayi, "M") - pd.Period(ilk_ay, "M")).n + 1 >= EN_AZ_GECMIS_AY]
        # Hedef ayı dönemin son ayını geçmeyen ufuklar
        ufuklar = [ufuk for ufuk in UFUKLAR if str(pd.Period(tahmin_ayi, "M") + ufuk) <= donem["son_hedef_ayi"]]

        if model_adi == "ets":
            # ETS: her seri kendi geçmişiyle ayrı ayrı tahmin edilir
            for seri in tahmin_edilecek_seriler:
                gecmis_kayiplar = genis_tablo[seri].loc[:tahmin_ayi].dropna().to_numpy(float)
                for ufuk, tahmin in ets_ile_tahmin_et(gecmis_kayiplar, ufuklar, **ayarlar).items():
                    sonuclar.append((seri, tahmin_ayi, ufuk, tahmin))
            continue

        # Makine öğrenmesi: her ufuk için model, tahmin ayına kadar bilinen satırlarla yeniden eğitilir
        for ufuk in ufuklar:
            tablo = egitim_tablolari[ufuk]
            egitim_satirlari = egitimde_kullanilabilecek_satirlar(tablo, tahmin_ayi)
            tahmin_satirlari = tahmin_edilecek_satirlar(tablo, tahmin_ayi, tahmin_edilecek_seriler)
            tahmin_log_oran = makine_ogrenmesi_ile_tahmin_et(model_adi, ayarlar, egitim_satirlari, tahmin_satirlari)
            tahmin_adet = log_orani_adede_cevir(tahmin_log_oran, tahmin_satirlari["son3_ortalama"].to_numpy())
            sonuclar += [(seri, tahmin_ayi, ufuk, adet) for seri, adet in zip(tahmin_satirlari["seri"], tahmin_adet)]

    sonuc_tablosu = pd.DataFrame(sonuclar, columns=["seri", "tahmin_ayi", "ufuk", "tahmin"])
    sonuc_tablosu["hedef_ay"] = [str(pd.Period(ay, "M") + ufuk) for ay, ufuk in zip(sonuc_tablosu["tahmin_ayi"], sonuc_tablosu["ufuk"])]
    sonuc_tablosu["gercek"] = [genis_tablo[seri].get(ay, np.nan) for ay, seri in zip(sonuc_tablosu["hedef_ay"], sonuc_tablosu["seri"])]
    sonuc_tablosu[["kaynak", "taraf", "kalem"]] = sonuc_tablosu["seri"].str.split(":", expand=True)
    return sonuc_tablosu


def dolar_hatasi_hesapla(sonuc_tablosu):
    """Dolar hatası: her (tahmin ayı, ufuk) için ayrı hesaplanır, sonra ortalaması alınır.
    Döner: (genel ortalama, ufuk bazında ortalama)."""
    birim_fiyat = sonuc_tablosu["kalem"].map(birim_fiyatlari_oku())
    tablo = sonuc_tablosu.assign(
        hata_dolar=(sonuc_tablosu["tahmin"] - sonuc_tablosu["gercek"]).abs() * birim_fiyat,
        gercek_dolar=sonuc_tablosu["gercek"] * birim_fiyat).dropna(subset=["hata_dolar"])
    her_tahmin_icin = tablo.groupby(["tahmin_ayi", "ufuk"])[["hata_dolar", "gercek_dolar"]].sum()
    her_tahmin_icin["oran"] = her_tahmin_icin["hata_dolar"] / her_tahmin_icin["gercek_dolar"]
    return her_tahmin_icin["oran"].mean(), her_tahmin_icin.groupby("ufuk")["oran"].mean()


def seri_bazinda_yuzde_hata(sonuc_tablosu):
    """Her serinin kendi yüzde hatası: toplam |tahmin - gerçek| / toplam gerçek."""
    tablo = sonuc_tablosu.assign(mutlak_hata=(sonuc_tablosu["tahmin"] - sonuc_tablosu["gercek"]).abs())
    toplamlar = tablo.groupby("seri")[["mutlak_hata", "gercek"]].sum()
    return (toplamlar["mutlak_hata"] / toplamlar["gercek"].replace(0, np.nan)).rename("yuzde_hata")


def en_iyi_ayari_sec(aylik_tablo, egitim_tablolari, model_adi):
    """Izgaradaki her ayar kombinasyonunu ayar seçimi döneminde test eder, dolar hatası en düşük olanı seçer.
    Döner: (en iyi ayar, tüm denemelerin tablosu)."""
    izgara = HIPERPARAMETRE_IZGARALARI[model_adi]
    aday_ayarlar = [dict(zip(izgara, degerler)) for degerler in itertools.product(*izgara.values())]
    hatalar = [dolar_hatasi_hesapla(gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayar, AYAR_SECIM_DONEMI))[0]
               for ayar in aday_ayarlar]
    en_iyi_ayar = aday_ayarlar[int(np.argmin(hatalar))]
    deneme_tablosu = pd.DataFrame(aday_ayarlar).assign(dogrulama_hatasi=hatalar).sort_values("dogrulama_hatasi")
    return en_iyi_ayar, deneme_tablosu.reset_index(drop=True)


def tum_modelleri_degerlendir():
    """Her model için: ayar seçimi -> test. Sonuçlar sonuclar/ klasörüne yazılır."""
    (SONUC_KLASORU / "ayar").mkdir(parents=True, exist_ok=True)
    aylik_tablo = aylik_kayip_tablosunu_oku()
    egitim_tablolari = her_ufuk_icin_egitim_tablosu(aylik_tablo)
    ozet, tum_tahminler = [], []
    for model_adi in MODEL_ADLARI:
        baslangic = time.time()
        en_iyi_ayar, deneme_tablosu = en_iyi_ayari_sec(aylik_tablo, egitim_tablolari, model_adi)
        deneme_tablosu.to_csv(SONUC_KLASORU / "ayar" / f"{model_adi}.csv", index=False)
        test_sonucu = gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, en_iyi_ayar, TEST_DONEMI)
        test_hatasi, ufuk_hatalari = dolar_hatasi_hesapla(test_sonucu)
        tum_tahminler.append(test_sonucu.assign(model=model_adi))
        ozet.append({"model": model_adi, "ad": MODEL_ADLARI[model_adi], "secilen_ayar": str(en_iyi_ayar),
                     "denenen_ayar": len(deneme_tablosu), "dogrulama_hatasi": deneme_tablosu["dogrulama_hatasi"].min(),
                     "test_dolar_hatasi": test_hatasi,
                     "test_seri_hatasi_medyan": seri_bazinda_yuzde_hata(test_sonucu).median(),
                     **{f"ufuk_{ufuk}": hata for ufuk, hata in ufuk_hatalari.items()},
                     "sure_sn": round(time.time() - baslangic, 1)})
        print(f"{MODEL_ADLARI[model_adi]:18s} ayar={en_iyi_ayar}  test dolar hatası=%{test_hatasi * 100:.1f}")
    pd.DataFrame(ozet).to_csv(SONUC_KLASORU / "model_karsilastirma.csv", index=False)
    pd.concat(tum_tahminler).to_csv(SONUC_KLASORU / "test_tahminleri.csv", index=False)


if __name__ == "__main__":
    tum_modelleri_degerlendir()
