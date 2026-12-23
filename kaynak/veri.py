"""VERİ: Ham verileri indirir ve "aylık kayıp tablosu"nu üretir.

İki kaynak kullanılır:
- Ukrayna Genelkurmayı: Rusya'nın kaybettiği teçhizat ve personel (resmî iddia, günlük toplam).
- Oryx: Ukrayna'nın fotoğrafla kanıtlanmış teçhizat kayıpları (günlük toplam).

Sonuç tablosunun her satırı: bir kalemin (ör. Rusya tank) bir aydaki kaybı.

Çalıştırma:  python -m kaynak.veri
"""
import json
import subprocess
from pathlib import Path

import pandas as pd

PROJE_KLASORU = Path(__file__).resolve().parent.parent
HAM_VERI_KLASORU = PROJE_KLASORU / "veri" / "ham"
AYLIK_TABLO_DOSYASI = PROJE_KLASORU / "veri" / "islenmis" / "aylik_panel.csv"

ILK_AY = "2022-03"   # tablonun ilk ayı
SON_AY = "2026-10"   # tablonun son ayı

# (depo adresi, sabit sürüm): her indirmede aynı veri gelsin diye sürüm sabitlenir.
GENELKURMAY_DEPOSU = ("https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset",
                      "470f2f77a4369c0e41120977bf853d931e7b1303")
ORYX_DEPOSU = ("https://github.com/leedrake5/russia-ukraine", "0156a54741dc097452d2a3037fe05705e3903a85")

# Genelkurmay dosyasındaki alan adı  ->  bizim kalem adımız
GENELKURMAY_KALEMLERI = {
    "personnel": "personel", "tank": "tank", "APC": "zirhli", "field artillery": "topcu", "MRL": "roketatar",
    "anti-aircraft warfare": "hava_savunma", "aircraft": "ucak", "helicopter": "helikopter", "drone": "iha",
    "cruise missiles": "seyir_fuzesi", "naval ship": "deniz", "submarines": "deniz",
    "vehicles and fuel tanks": "arac", "special equipment": "ozel",
}

# Oryx dosyasındaki teçhizat türü (küçük harf)  ->  bizim kalem adımız.
# Listede olmayan türler (İHA'lar, toplam satırları) kullanılmaz.
ORYX_KALEMLERI = {
    "tanks": "tank",
    "armoured fighting vehicles": "zirhli", "infantry fighting vehicles": "zirhli",
    "armoured personnel carriers": "zirhli", "mine-resistant ambush protected": "zirhli",
    "infantry mobility vehicles": "zirhli", "self-propelled anti-tank missile systems": "zirhli",
    "towed artillery": "topcu", "self-propelled artillery": "topcu", "artillery": "topcu",
    "heavy mortars": "topcu", "mortars": "topcu",
    "multiple rocket launchers": "roketatar", "rocket and missile artillery": "roketatar",
    "surface-to-air missile systems": "hava_savunma", "self-propelled anti-aircraft guns": "hava_savunma",
    "anti-aircraft guns": "hava_savunma", "man-portable air defence systems": "hava_savunma",
    "aircraft": "ucak", "helicopters": "helikopter",
    "naval ships": "deniz", "naval ships and submarines": "deniz",
    "trucks, vehicles and jeeps": "arac", "trucks, vehicles, and jeeps": "arac",
    "trucks, vehicles, jeeps, and trains": "arac", "trucks and similar vehicles": "arac", "logistics trains": "arac",
    "engineering vehicles": "ozel", "engineering vehicles and equipment": "ozel",
    "command posts and communications stations": "ozel", "communications station": "ozel",
    "communications stations": "ozel", "communications vehicles": "ozel", "radars": "ozel",
    "radars and communications equipment": "ozel", "jammers and deception systems": "ozel",
    "artillery support vehicles and equipment": "ozel",
    "artillery and missile support vehicles and equipment": "ozel", "anti-tank guided missiles": "ozel",
}


def ham_verileri_indir():
    """İki veri deposunu sabit sürümleriyle veri/ham klasörüne indirir. Daha önce indirildiyse atlar."""
    for klasor_adi, (depo_adresi, surum), sadece_bu_klasor in (("gs", GENELKURMAY_DEPOSU, None),
                                                              ("oryx", ORYX_DEPOSU, "data/byType")):
        hedef_klasor = HAM_VERI_KLASORU / klasor_adi
        if hedef_klasor.exists():
            continue
        komut = ["git", "clone", "-q", depo_adresi, str(hedef_klasor)]
        if sadece_bu_klasor:  # Oryx deposu büyük: yalnızca gereken klasör indirilir
            komut[2:2] = ["--filter=blob:none", "--sparse"]
        subprocess.run(komut, check=True)
        if sadece_bu_klasor:
            subprocess.run(["git", "-C", str(hedef_klasor), "sparse-checkout", "set", sadece_bu_klasor], check=True)
        subprocess.run(["git", "-C", str(hedef_klasor), "checkout", "-q", surum], check=True)


def ay_sonu_tarihleri():
    """İlk aydan bir önceki aydan son aya kadar her ayın son günü (ör. 2022-02-28, 2022-03-31, ...)."""
    bir_onceki_ay = pd.Period(ILK_AY, "M") - 1
    return pd.period_range(bir_onceki_ay, SON_AY, freq="M").to_timestamp(how="end").normalize()


def toplamdan_aylik_kayba(gunluk_toplam_kayip):
    """Günlük "o güne kadarki toplam kayıp" tablosunu aylık kayba çevirir.

    Aylık kayıp = bu ayın son günündeki toplam - geçen ayın son günündeki toplam.
    O gün kayıt yoksa en fazla 3 gün önceki son kayıt kullanılır. Eksi çıkan aylar 0 yapılır.
    """
    gunluk_toplam_kayip = gunluk_toplam_kayip.sort_index()
    ay_sonu_toplami = pd.DataFrame({
        ay_sonu: gunluk_toplam_kayip.loc[ay_sonu - pd.Timedelta(days=3):ay_sonu].iloc[-1]
        for ay_sonu in ay_sonu_tarihleri()}).T
    aylik_kayip = ay_sonu_toplami.diff().iloc[1:].clip(lower=0)
    aylik_kayip.index = aylik_kayip.index.to_period("M").astype(str)   # tarih -> "2024-03" biçimi
    return aylik_kayip


def rusya_aylik_kayiplari():
    """Rusya'nın aylık kayıpları (Genelkurmay iddiası). Satır = ay, sütun = kalem."""
    klasor = HAM_VERI_KLASORU / "gs" / "data"
    ekipman = pd.DataFrame(json.loads((klasor / "russia_losses_equipment.json").read_text()))
    personel = pd.DataFrame(json.loads((klasor / "russia_losses_personnel.json").read_text()))[["date", "personnel"]]
    gunluk = ekipman.merge(personel, on="date", how="left")
    gunluk["date"] = pd.to_datetime(gunluk["date"])
    gunluk = gunluk.set_index("date")

    # İlk aylarda araçlar iki ayrı alanda tutuluyordu: o günlerde ikisinin toplamı kullanılır.
    eski_arac_toplami = gunluk[["military auto", "fuel tank"]].sum(axis=1, min_count=1)
    gunluk["vehicles and fuel tanks"] = gunluk["vehicles and fuel tanks"].fillna(eski_arac_toplami)

    # Aynı kaleme giden alanlar toplanır (ör. gemi + denizaltı = deniz).
    kalem_bazinda_toplam = pd.DataFrame({
        kalem: gunluk[[alan for alan, alanin_kalemi in GENELKURMAY_KALEMLERI.items() if alanin_kalemi == kalem and alan in gunluk]]
        .sum(axis=1, min_count=1)
        for kalem in dict.fromkeys(GENELKURMAY_KALEMLERI.values())})
    aylik_kayip = toplamdan_aylik_kayba(kalem_bazinda_toplam.ffill())

    # Genelkurmay sonradan bazı sayıları düzeltmiş: düzeltme o aydan düşülür.
    duzeltmeler = pd.DataFrame(json.loads((klasor / "russia_losses_equipment_correction.json").read_text()))
    duzeltmeler["ay"] = pd.to_datetime(duzeltmeler["date"]).dt.to_period("M").astype(str)
    for alan, kalem in GENELKURMAY_KALEMLERI.items():
        if alan in duzeltmeler:
            for ay, duzeltme_miktari in duzeltmeler.groupby("ay")[alan].sum().items():
                if ay in aylik_kayip.index:
                    aylik_kayip.loc[ay, kalem] = max(aylik_kayip.loc[ay, kalem] - duzeltme_miktari, 0)
    return aylik_kayip


def ukrayna_aylik_kayiplari():
    """Ukrayna'nın aylık kayıpları (Oryx). Her günün dosyasından kalem toplamları alınır."""
    gunluk_toplamlar = {}
    for gun_dosyasi in sorted((HAM_VERI_KLASORU / "oryx" / "data" / "byType").glob("*.csv")):
        satirlar = pd.read_csv(gun_dosyasi)
        satirlar = satirlar[satirlar["country"] == "Ukraine"]
        tur_adi = satirlar["equipment_type"].astype(str).str.lower().str.split().str.join(" ")
        satirlar = satirlar.assign(kalem=tur_adi.map(ORYX_KALEMLERI)).dropna(subset=["kalem"])
        gunluk_toplamlar[pd.Timestamp(gun_dosyasi.stem)] = satirlar.groupby("kalem")["type_total"].sum()
    return toplamdan_aylik_kayba(pd.DataFrame(gunluk_toplamlar).T.fillna(0))


def aylik_kayip_tablosu_olustur():
    """İki kaynağı tek tabloda birleştirir. Sütunlar: seri, kaynak, taraf, kalem, ay, deger.
    Seri adı "kaynak:taraf:kalem" biçimindedir, ör. "gs:RU:tank" veya "oryx:UA:zirhli"."""
    parcalar = []
    for kaynak, taraf, aylik_kayip in (("gs", "RU", rusya_aylik_kayiplari()), ("oryx", "UA", ukrayna_aylik_kayiplari())):
        uzun_bicim = aylik_kayip.rename_axis("ay").reset_index().melt(id_vars="ay", var_name="kalem", value_name="deger")
        uzun_bicim["kaynak"], uzun_bicim["taraf"] = kaynak, taraf
        parcalar.append(uzun_bicim)
    tablo = pd.concat(parcalar)
    tablo["seri"] = tablo["kaynak"] + ":" + tablo["taraf"] + ":" + tablo["kalem"]
    tablo = tablo.dropna(subset=["deger"])

    # Her seri, ilk kez kayıp görülen aydan başlar (öncesi "henüz sayılmıyordu" demektir).
    ilk_kayip_ayi = tablo[tablo["deger"] > 0].groupby("seri")["ay"].min()
    tablo = tablo[tablo["ay"] >= tablo["seri"].map(ilk_kayip_ayi)]
    return tablo[["seri", "kaynak", "taraf", "kalem", "ay", "deger"]].sort_values(["seri", "ay"]).reset_index(drop=True)


def aylik_kayip_tablosunu_oku():
    """Daha önce üretilip kaydedilmiş aylık kayıp tablosunu okur."""
    return pd.read_csv(AYLIK_TABLO_DOSYASI)


if __name__ == "__main__":
    ham_verileri_indir()
    tablo = aylik_kayip_tablosu_olustur()
    AYLIK_TABLO_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    tablo.to_csv(AYLIK_TABLO_DOSYASI, index=False)
    print(f"{AYLIK_TABLO_DOSYASI.relative_to(PROJE_KLASORU)}: {len(tablo)} satır, {tablo['seri'].nunique()} seri, "
          f"{tablo['ay'].min()} - {tablo['ay'].max()}")
