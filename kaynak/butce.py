"""BÜTÇE: Tahmin edilen kayıp adetlerini dolara çevirir ve Ukrayna'nın bütçe ihtiyacını hesaplar.

İhtiyaç = yerine koyma + tehdit karşılığı
- Yerine koyma: Ukrayna'nın kaybedeceği teçhizatın dolar değeri (yenisini almak için).
- Tehdit karşılığı: Rusya'nın kaybedeceği teçhizatın dolar değeri x eşleştirme payı x kappa.
- kappa = Ukrayna'nın askerî harcaması / Rusya'nın askerî harcaması (SIPRI 2025).
Eşleştirme tabloları ve kappa bizim varsayımımızdır; yapay zekâ bunları öğrenmez.
"""
from pathlib import Path

import pandas as pd

PROJE_KLASORU = Path(__file__).resolve().parent.parent
AYAR_KLASORU = PROJE_KLASORU / "ayarlar"

# Fiyat dosyasındaki İngilizce kalem adı  ->  bizim kalem adımız
FIYAT_DOSYASINDAKI_KALEM_ADLARI = {
    "tank": "tank", "afv": "zirhli", "artillery": "topcu", "mrl": "roketatar", "air_defense": "hava_savunma",
    "aircraft": "ucak", "helicopter": "helikopter", "uav": "iha", "cruise_missile": "seyir_fuzesi",
    "naval": "deniz", "vehicles": "arac", "personnel": "personel"}

# Bütçe kalemleri (kısa ad  ->  ekranda görünen ad)
BUTCE_KALEMLERI = {"personel": "Personel", "zirhli": "Zırhlı / tanksavar", "atis": "Topçu ve roket",
                   "hava_savunma": "Hava savunma", "iha_eh": "İHA / elektronik harp",
                   "hava_araci": "Uçak-helikopter", "lojistik": "Lojistik", "deniz": "Deniz"}

# Ukrayna'nın kaybettiği kalem  ->  hangi bütçe kalemiyle yerine konur
YERINE_KOYMA_ESLESMESI = {"tank": "zirhli", "zirhli": "zirhli", "topcu": "atis", "roketatar": "atis",
                          "hava_savunma": "hava_savunma", "ucak": "hava_araci", "helikopter": "hava_araci",
                          "iha": "iha_eh", "deniz": "deniz", "arac": "lojistik"}

# Rusya'nın kaybettiği kalem  ->  bizim hangi bütçe kalemimiz karşılık verir (paylar toplamı 1)
TEHDIT_ESLESMESI = {"personel": {"personel": 1.0}, "tank": {"zirhli": 1.0}, "zirhli": {"zirhli": 1.0},
                    "topcu": {"atis": 1.0}, "roketatar": {"atis": 1.0},
                    "hava_savunma": {"hava_araci": 0.5, "iha_eh": 0.5}, "ucak": {"hava_savunma": 1.0},
                    "helikopter": {"hava_savunma": 1.0}, "seyir_fuzesi": {"hava_savunma": 1.0},
                    "iha": {"hava_savunma": 0.5, "iha_eh": 0.5}, "deniz": {"deniz": 1.0},
                    "arac": {"iha_eh": 0.5, "atis": 0.5}}


def birim_fiyatlari_oku():
    """Her kalemin ortalama birim fiyatı (milyon $). Döner: {kalem: fiyat}. Fiyatı bilinmeyen kalem eklenmez."""
    fiyat_tablosu = pd.read_csv(AYAR_KLASORU / "birim_fiyatlar.csv")
    fiyat_tablosu = fiyat_tablosu[fiyat_tablosu["priced"].astype(str).str.lower() == "true"]
    return {FIYAT_DOSYASINDAKI_KALEM_ADLARI[ingilizce_ad]: float(fiyat)
            for ingilizce_ad, fiyat in zip(fiyat_tablosu["category"], fiyat_tablosu["unit_cost_usd_m"])
            if ingilizce_ad in FIYAT_DOSYASINDAKI_KALEM_ADLARI}


def kappa_hesapla():
    """kappa = Ukrayna'nın askerî harcaması / Rusya'nın askerî harcaması (SIPRI, 2025)."""
    butceler = pd.read_csv(AYAR_KLASORU / "resmi_butceler.csv")
    sipri_2025 = butceler[(butceler["measure"] == "sipri_milex")
                          & (butceler["period"].astype(str) == "2025")].set_index("country")["value"]
    return float(sipri_2025["UKR"]) / float(sipri_2025["RUS"])


def butce_ihtiyacini_hesapla(kayip_tahmini):
    """kayip_tahmini sütunları: seri, kalem, taraf, pencere (gelecek 1/3/5 ay), adet.
    Döner: (her pencere ve bütçe kalemi için ihtiyaç tablosu, kappa)."""
    birim_fiyat, kappa = birim_fiyatlari_oku(), kappa_hesapla()
    tablo = kayip_tahmini.copy()
    tablo["deger"] = tablo["adet"] * tablo["kalem"].map(birim_fiyat)   # adet x birim fiyat = milyon $
    tablo = tablo.dropna(subset=["deger"])
    satirlar = []
    for pencere, pencere_tablosu in tablo.groupby("pencere"):
        ihtiyac = {kalem: {"yerine_koyma": 0.0, "tehdit": 0.0} for kalem in BUTCE_KALEMLERI}
        for _, satir in pencere_tablosu.iterrows():
            if satir["taraf"] == "UA" and satir["kalem"] in YERINE_KOYMA_ESLESMESI:
                # Ukrayna'nın kaybı: yenisini almanın maliyeti ilgili bütçe kalemine eklenir
                ihtiyac[YERINE_KOYMA_ESLESMESI[satir["kalem"]]]["yerine_koyma"] += satir["deger"]
            if satir["taraf"] == "RU":
                # Rusya'nın kaybı: eşleştirme payı ve kappa ile ilgili bütçe kalemlerine dağıtılır
                for butce_kalemi, pay in TEHDIT_ESLESMESI.get(satir["kalem"], {}).items():
                    ihtiyac[butce_kalemi]["tehdit"] += kappa * pay * satir["deger"]
        for butce_kalemi, parcalar in ihtiyac.items():
            satirlar.append({"pencere": pencere, "butce_kalemi": butce_kalemi, "ad": BUTCE_KALEMLERI[butce_kalemi],
                             **parcalar, "ihtiyac": parcalar["yerine_koyma"] + parcalar["tehdit"]})
    return pd.DataFrame(satirlar), kappa
