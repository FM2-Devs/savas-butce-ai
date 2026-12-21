"""Bütçe: tahmin edilen kayıp adetlerini dolara çevirir ve Ukrayna'nın bütçe ihtiyacını hesaplar.

İhtiyaç = yerine koyma + tehdit karşılığı
- Yerine koyma: Ukrayna'nın tahmini kayıp değeri, bizim bütçe kalemlerimize dağıtılır.
- Tehdit karşılığı: Rusya'nın tahmini kayıp değeri x eşleştirme payı x kappa.
- kappa = Ukrayna askerî harcaması / Rusya askerî harcaması (SIPRI 2025).
Eşleştirme tabloları ve kappa varsayımdır; yapay zekâ bunları öğrenmez.
"""
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
AYARLAR = KOK / "ayarlar"

# Fiyat dosyasındaki İngilizce kalem adı -> bizim kalem adımız
FIYAT_ADI = {"tank": "tank", "afv": "zirhli", "artillery": "topcu", "mrl": "roketatar",
             "air_defense": "hava_savunma", "aircraft": "ucak", "helicopter": "helikopter", "uav": "iha",
             "cruise_missile": "seyir_fuzesi", "naval": "deniz", "vehicles": "arac", "personnel": "personel"}

BUTCE_KALEMLERI = {"personel": "Personel", "zirhli": "Zırhlı / tanksavar", "atis": "Topçu ve roket",
                   "hava_savunma": "Hava savunma", "iha_eh": "İHA / elektronik harp",
                   "hava_araci": "Uçak-helikopter", "lojistik": "Lojistik", "deniz": "Deniz"}

# Ukrayna'nın kaybettiği kalem -> hangi bütçe kalemiyle yerine konur
YERINE_KOYMA = {"tank": "zirhli", "zirhli": "zirhli", "topcu": "atis", "roketatar": "atis",
                "hava_savunma": "hava_savunma", "ucak": "hava_araci", "helikopter": "hava_araci",
                "iha": "iha_eh", "deniz": "deniz", "arac": "lojistik"}

# Rusya'nın kaybettiği kalem -> bizim hangi kalemimiz karşılık verir (paylar toplamı 1)
TEHDIT = {"personel": {"personel": 1.0}, "tank": {"zirhli": 1.0}, "zirhli": {"zirhli": 1.0},
          "topcu": {"atis": 1.0}, "roketatar": {"atis": 1.0},
          "hava_savunma": {"hava_araci": 0.5, "iha_eh": 0.5}, "ucak": {"hava_savunma": 1.0},
          "helikopter": {"hava_savunma": 1.0}, "seyir_fuzesi": {"hava_savunma": 1.0},
          "iha": {"hava_savunma": 0.5, "iha_eh": 0.5}, "deniz": {"deniz": 1.0},
          "arac": {"iha_eh": 0.5, "atis": 0.5}}


def fiyatlar():
    """Kalem başına ortalama birim fiyat (milyon $). Fiyatı bilinmeyen kalemler (özel teçhizat) yoktur."""
    f = pd.read_csv(AYARLAR / "birim_fiyatlar.csv")
    f = f[f["priced"].astype(str).str.lower() == "true"]
    return {FIYAT_ADI[k]: float(v) for k, v in zip(f["category"], f["unit_cost_usd_m"]) if k in FIYAT_ADI}


def kappa():
    b = pd.read_csv(AYARLAR / "resmi_butceler.csv")
    s = b[(b["measure"] == "sipri_milex") & (b["period"].astype(str) == "2025")].set_index("country")["value"]
    return float(s["UKR"]) / float(s["RUS"])


def butce_ihtiyaci(tahmin):
    """tahmin: seri, kalem, taraf, pencere (1/3/5 ay), adet. Döner: pencere x bütçe kalemi tablosu."""
    fiyat, k = fiyatlar(), kappa()
    t = tahmin.copy()
    t["deger"] = t["adet"] * t["kalem"].map(fiyat)
    t = t.dropna(subset=["deger"])
    satirlar = []
    for pencere, g in t.groupby("pencere"):
        ihtiyac = {b: {"yerine_koyma": 0.0, "tehdit": 0.0} for b in BUTCE_KALEMLERI}
        for _, r in g.iterrows():
            if r["taraf"] == "UA" and r["kalem"] in YERINE_KOYMA:
                ihtiyac[YERINE_KOYMA[r["kalem"]]]["yerine_koyma"] += r["deger"]
            if r["taraf"] == "RU":
                for b, pay in TEHDIT.get(r["kalem"], {}).items():
                    ihtiyac[b]["tehdit"] += k * pay * r["deger"]
        for b, d in ihtiyac.items():
            satirlar.append({"pencere": pencere, "butce_kalemi": b, "ad": BUTCE_KALEMLERI[b], **d,
                             "ihtiyac": d["yerine_koyma"] + d["tehdit"]})
    return pd.DataFrame(satirlar), k
