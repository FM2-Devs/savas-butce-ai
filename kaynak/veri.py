"""Veri: ham kaynakları indirir ve aylık kayıp tablosunu (panel) üretir.

Kaynaklar
- Ukrayna Genelkurmayı (GS): Rusya'nın kayıplarına dair günlük toplam iddialar (PetroIvaniuk veri seti).
- Oryx: fotoğrafla doğrulanmış kayıplar, günlük anlık görüntüler (leedrake5 veri seti). Yalnızca Ukrayna için.

Çalıştırma:  python -m kaynak.veri
"""
import json
import subprocess
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
HAM = KOK / "veri" / "ham"
PANEL_DOSYASI = KOK / "veri" / "islenmis" / "aylik_panel.csv"

BASLANGIC_AY, BITIS_AY = "2022-03", "2026-10"

GS_DEPO = ("https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset",
           "470f2f77a4369c0e41120977bf853d931e7b1303")
ORYX_DEPO = ("https://github.com/leedrake5/russia-ukraine", "0156a54741dc097452d2a3037fe05705e3903a85")

# GS alan adı -> bizim kalem adımız
GS_KALEMLER = {
    "personnel": "personel", "tank": "tank", "APC": "zirhli", "field artillery": "topcu", "MRL": "roketatar",
    "anti-aircraft warfare": "hava_savunma", "aircraft": "ucak", "helicopter": "helikopter", "drone": "iha",
    "cruise missiles": "seyir_fuzesi", "naval ship": "deniz", "submarines": "deniz",
    "vehicles and fuel tanks": "arac", "special equipment": "ozel",
}

# Oryx tür adı (küçük harf) -> bizim kalem adımız. Listede olmayan türler (İHA'lar, toplam satırları) kullanılmaz.
ORYX_KALEMLER = {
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


def indir():
    """İki depoyu sabit sürümüyle veri/ham altına indirir (varsa atlar)."""
    for ad, (adres, surum), seyrek in (("gs", GS_DEPO, None), ("oryx", ORYX_DEPO, "data/byType")):
        hedef = HAM / ad
        if hedef.exists():
            continue
        komut = ["git", "clone", "-q", adres, str(hedef)]
        if seyrek:
            komut[2:2] = ["--filter=blob:none", "--sparse"]
        subprocess.run(komut, check=True)
        if seyrek:
            subprocess.run(["git", "-C", str(hedef), "sparse-checkout", "set", seyrek], check=True)
        subprocess.run(["git", "-C", str(hedef), "checkout", "-q", surum], check=True)


def ay_sonlari():
    """Ay sonu tarihleri: panelin ilk ayından bir önceki aydan son aya kadar."""
    ilk = pd.Period(BASLANGIC_AY, "M") - 1
    return pd.period_range(ilk, BITIS_AY, freq="M").to_timestamp(how="end").normalize()


def aylik_akis(gunluk_toplam):
    """Günlük toplam (kümülatif) tablodan aylık yeni kayıp: ay sonu değeri - önceki ay sonu değeri.
    Ay sonuna en fazla 3 gün önceki son kayıt kullanılır. Eksiye düşen aylar 0 yapılır."""
    gunluk_toplam = gunluk_toplam.sort_index()
    ay_sonu = pd.DataFrame({t: gunluk_toplam.loc[t - pd.Timedelta(days=3):t].iloc[-1] for t in ay_sonlari()}).T
    akis = ay_sonu.diff().iloc[1:].clip(lower=0)
    akis.index = akis.index.to_period("M").astype(str)
    return akis


def genelkurmay_rusya():
    """Rusya'nın aylık kayıpları (GS iddiaları). GS'nin kendi düzeltme kayıtları ilgili aydan düşülür."""
    d = HAM / "gs" / "data"
    ekipman = pd.DataFrame(json.loads((d / "russia_losses_equipment.json").read_text()))
    personel = pd.DataFrame(json.loads((d / "russia_losses_personnel.json").read_text()))[["date", "personnel"]]
    tablo = ekipman.merge(personel, on="date", how="left")
    tablo["date"] = pd.to_datetime(tablo["date"])
    tablo = tablo.set_index("date")
    # İlk aylarda araçlar iki ayrı alanda tutuluyordu; o günlerde bu ikisinin toplamı kullanılır.
    eski = tablo[["military auto", "fuel tank"]].sum(axis=1, min_count=1)
    tablo["vehicles and fuel tanks"] = tablo["vehicles and fuel tanks"].fillna(eski)
    toplam = pd.DataFrame({k: tablo[[a for a, kk in GS_KALEMLER.items() if kk == k and a in tablo]]
                           .sum(axis=1, min_count=1) for k in dict.fromkeys(GS_KALEMLER.values())})
    akis = aylik_akis(toplam.ffill())
    duzeltme = pd.DataFrame(json.loads((d / "russia_losses_equipment_correction.json").read_text()))
    duzeltme["ay"] = pd.to_datetime(duzeltme["date"]).dt.to_period("M").astype(str)
    for alan, kalem in GS_KALEMLER.items():
        if alan in duzeltme:
            for ay, deger in duzeltme.groupby("ay")[alan].sum().items():
                if ay in akis.index:
                    akis.loc[ay, kalem] = max(akis.loc[ay, kalem] - deger, 0)
    return akis


def oryx_ukrayna():
    """Ukrayna'nın aylık kayıpları (Oryx). Her günün dosyasından kalem toplamları alınır."""
    gunler = {}
    for dosya in sorted((HAM / "oryx" / "data" / "byType").glob("*.csv")):
        t = pd.read_csv(dosya)
        t = t[t["country"] == "Ukraine"]
        tur = t["equipment_type"].astype(str).str.lower().str.split().str.join(" ")
        kalem = tur.map(ORYX_KALEMLER)
        gunler[pd.Timestamp(dosya.stem)] = t.assign(k=kalem).dropna(subset=["k"]).groupby("k")["type_total"].sum()
    return aylik_akis(pd.DataFrame(gunler).T.fillna(0))


def panel_uret():
    """İki kaynağı uzun biçimde tek tabloda birleştirir: seri, kaynak, taraf, kalem, ay, deger."""
    parcalar = []
    for kaynak, taraf, akis in (("gs", "RU", genelkurmay_rusya()), ("oryx", "UA", oryx_ukrayna())):
        uzun = akis.rename_axis("ay").reset_index().melt(id_vars="ay", var_name="kalem", value_name="deger")
        uzun["kaynak"], uzun["taraf"] = kaynak, taraf
        parcalar.append(uzun)
    panel = pd.concat(parcalar)
    panel["seri"] = panel["kaynak"] + ":" + panel["taraf"] + ":" + panel["kalem"]
    panel = panel.dropna(subset=["deger"])
    # Seri ilk kez kayıp verdiği aydan başlar (öncesi "henüz sayılmıyordu" demektir).
    ilk = panel[panel["deger"] > 0].groupby("seri")["ay"].min()
    panel = panel[panel["ay"] >= panel["seri"].map(ilk)]
    return panel[["seri", "kaynak", "taraf", "kalem", "ay", "deger"]].sort_values(["seri", "ay"]).reset_index(drop=True)


def panel_oku():
    return pd.read_csv(PANEL_DOSYASI)


if __name__ == "__main__":
    indir()
    p = panel_uret()
    PANEL_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    p.to_csv(PANEL_DOSYASI, index=False)
    print(f"{PANEL_DOSYASI.relative_to(KOK)}: {len(p)} satır, {p['seri'].nunique()} seri, {p['ay'].min()} - {p['ay'].max()}")
