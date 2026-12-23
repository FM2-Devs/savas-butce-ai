"""VERİ: Ham verileri indirir ve "aylık kayıp tablosu"nu üretir.

İki kaynak kullanılır:
- Ukrayna Genelkurmayı: Rusya'nın kaybettiği teçhizat ve personel (resmî iddia, günlük toplam).
- Oryx: Ukrayna'nın fotoğrafla kanıtlanmış teçhizat kayıpları (günlük toplam).

Sonuç tablosunun her satırı: bir kalemin (ör. Rusya tank) bir aydaki kaybı.

Çalıştırma:  python -m kaynak.veri
"""
# JSON biçimindeki dosyaları okumak için
import json
# Python içinden git komutu çalıştırmak için
import subprocess
# Dosya ve klasör yollarıyla çalışmak için
from pathlib import Path

# Tablo işlemleri için (Excel tablosu gibi satır ve sütunlarla çalışır)
import pandas as pd

# Bu dosyanın bulunduğu klasörün bir üstü, yani projenin ana klasörü
PROJE_KLASORU = Path(__file__).resolve().parent.parent
# İndirilen ham verilerin duracağı klasör
HAM_VERI_KLASORU = PROJE_KLASORU / "veri" / "ham"
# Üretilen aylık kayıp tablosunun kaydedileceği dosya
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
    # Döngü iki kez çalışır: önce Genelkurmay deposu ("gs"), sonra Oryx deposu ("oryx") için
    for klasor_adi, (depo_adresi, surum), sadece_bu_klasor in (("gs", GENELKURMAY_DEPOSU, None),
                                                              ("oryx", ORYX_DEPOSU, "data/byType")):
        # Verinin indirileceği klasör, ör. veri/ham/gs
        hedef_klasor = HAM_VERI_KLASORU / klasor_adi
        # Klasör zaten varsa daha önce indirilmiş demektir
        if hedef_klasor.exists():
            # Bu depoyu atla, sıradakine geç
            continue
        # Depoyu indiren git komutunu hazırla ("-q" = ekrana ayrıntı yazma)
        komut = ["git", "clone", "-q", depo_adresi, str(hedef_klasor)]
        if sadece_bu_klasor:  # Oryx deposu büyük: yalnızca gereken klasör indirilir
            # Bütün dosyaların birden inmesini engelleyen iki seçeneği komuta ekle
            komut[2:2] = ["--filter=blob:none", "--sparse"]
        # Hazırlanan komutu çalıştır; hata olursa program dursun (check=True)
        subprocess.run(komut, check=True)
        # Oryx için: yalnızca istenen klasörün dosyalarını getir
        if sadece_bu_klasor:
            subprocess.run(["git", "-C", str(hedef_klasor), "sparse-checkout", "set", sadece_bu_klasor], check=True)
        # Verinin sabitlediğimiz sürümüne geç: veri sonradan değişse bile bizde aynı kalır
        subprocess.run(["git", "-C", str(hedef_klasor), "checkout", "-q", surum], check=True)


def ay_sonu_tarihleri():
    """İlk aydan bir önceki aydan son aya kadar her ayın son günü (ör. 2022-02-28, 2022-03-31, ...)."""
    # İlk aydan 1 ay geri git: ilk ayın kaybını bulmak için önceki ayın toplamı da gerekir
    bir_onceki_ay = pd.Period(ILK_AY, "M") - 1
    # Aradaki bütün ayları sırala, her birini o ayın son gününe çevir, saat bilgisini at
    return pd.period_range(bir_onceki_ay, SON_AY, freq="M").to_timestamp(how="end").normalize()


def toplamdan_aylik_kayba(gunluk_toplam_kayip):
    """Günlük "o güne kadarki toplam kayıp" tablosunu aylık kayba çevirir.

    Aylık kayıp = bu ayın son günündeki toplam - geçen ayın son günündeki toplam.
    O gün kayıt yoksa en fazla 3 gün önceki son kayıt kullanılır. Eksi çıkan aylar 0 yapılır.
    """
    # Günleri eskiden yeniye sırala
    gunluk_toplam_kayip = gunluk_toplam_kayip.sort_index()
    # Her ay sonu için tek bir değer içeren tablo kur
    ay_sonu_toplami = pd.DataFrame({
        # Ayın son gününe ve ondan önceki 3 güne bak, oradaki en son kaydı al (iloc[-1] = sonuncu)
        ay_sonu: gunluk_toplam_kayip.loc[ay_sonu - pd.Timedelta(days=3):ay_sonu].iloc[-1]
        # Bunu bütün aylar için yap; ".T" tabloyu çevirir: satırlar ay, sütunlar kalem olur
        for ay_sonu in ay_sonu_tarihleri()}).T
    # diff(): her satırdan bir önceki satırı çıkarır = o ayın kaybı
    # iloc[1:]: ilk satırı at (öncesi olmadığı için farkı yok);  clip(lower=0): eksi değerleri 0 yap
    aylik_kayip = ay_sonu_toplami.diff().iloc[1:].clip(lower=0)
    # Satır adlarını tam tarihten yalnızca yıl-ay biçimine çevir
    aylik_kayip.index = aylik_kayip.index.to_period("M").astype(str)   # tarih -> "2024-03" biçimi
    # Hazır aylık kayıp tablosunu geri ver
    return aylik_kayip


def rusya_aylik_kayiplari():
    """Rusya'nın aylık kayıpları (Genelkurmay iddiası). Satır = ay, sütun = kalem."""
    # Genelkurmay dosyalarının bulunduğu klasör
    klasor = HAM_VERI_KLASORU / "gs" / "data"
    # Teçhizat kayıplarını (tank, top, uçak...) JSON dosyasından oku, tabloya çevir
    ekipman = pd.DataFrame(json.loads((klasor / "russia_losses_equipment.json").read_text()))
    # Personel kayıplarını oku; yalnızca tarih ve personel sütunlarını al
    personel = pd.DataFrame(json.loads((klasor / "russia_losses_personnel.json").read_text()))[["date", "personnel"]]
    # İki tabloyu tarihe göre yan yana birleştir
    gunluk = ekipman.merge(personel, on="date", how="left")
    # Yazı hâlindeki tarihi gerçek tarihe çevir
    gunluk["date"] = pd.to_datetime(gunluk["date"])
    # Tarihi satır adı yap: artık satırları tarihle seçebiliriz
    gunluk = gunluk.set_index("date")

    # İlk aylarda araçlar iki ayrı alanda tutuluyordu: o günlerde ikisinin toplamı kullanılır.
    # Eski iki sütunu topla (min_count=1: ikisi de boşsa 0 değil, boş bırak)
    eski_arac_toplami = gunluk[["military auto", "fuel tank"]].sum(axis=1, min_count=1)
    # Yeni sütunun boş olduğu günleri bu eski toplamla doldur
    gunluk["vehicles and fuel tanks"] = gunluk["vehicles and fuel tanks"].fillna(eski_arac_toplami)

    # Aynı kaleme giden alanlar toplanır (ör. gemi + denizaltı = deniz).
    # Her sütunu bizim bir kalemimiz olan yeni tablo kur
    kalem_bazinda_toplam = pd.DataFrame({
        # Bu kaleme ait bütün Genelkurmay sütunlarını seç
        kalem: gunluk[[alan for alan, alanin_kalemi in GENELKURMAY_KALEMLERI.items() if alanin_kalemi == kalem and alan in gunluk]]
        # Seçilen sütunları yan yana topla
        .sum(axis=1, min_count=1)
        # Bunu her kalem için bir kez yap (dict.fromkeys tekrar eden adları teke indirir)
        for kalem in dict.fromkeys(GENELKURMAY_KALEMLERI.values())})
    # ffill(): boş günleri bir önceki günün değeriyle doldur; sonra günlük toplamı aylık kayba çevir
    aylik_kayip = toplamdan_aylik_kayba(kalem_bazinda_toplam.ffill())

    # Genelkurmay sonradan bazı sayıları düzeltmiş: düzeltme o aydan düşülür.
    # Düzeltme dosyasını oku
    duzeltmeler = pd.DataFrame(json.loads((klasor / "russia_losses_equipment_correction.json").read_text()))
    # Her düzeltmenin hangi aya ait olduğunu bul
    duzeltmeler["ay"] = pd.to_datetime(duzeltmeler["date"]).dt.to_period("M").astype(str)
    # Her Genelkurmay alanını sırayla kontrol et
    for alan, kalem in GENELKURMAY_KALEMLERI.items():
        # Bu alan için düzeltme var mı?
        if alan in duzeltmeler:
            # Düzeltmeleri ay ay topla ve her ayı tek tek işle
            for ay, duzeltme_miktari in duzeltmeler.groupby("ay")[alan].sum().items():
                # Yalnızca bizim tablomuzda olan aylar
                if ay in aylik_kayip.index:
                    # O ayın kaybından düzeltmeyi çıkar; sonuç eksi olursa 0 yaz
                    aylik_kayip.loc[ay, kalem] = max(aylik_kayip.loc[ay, kalem] - duzeltme_miktari, 0)
    # Rusya'nın aylık kayıp tablosunu geri ver
    return aylik_kayip


def ukrayna_aylik_kayiplari():
    """Ukrayna'nın aylık kayıpları (Oryx). Her günün dosyasından kalem toplamları alınır."""
    # Her günün toplamlarını biriktireceğimiz boş sözlük (tarih -> kalem toplamları)
    gunluk_toplamlar = {}
    # Oryx klasöründeki her günün CSV dosyasını sırayla aç
    for gun_dosyasi in sorted((HAM_VERI_KLASORU / "oryx" / "data" / "byType").glob("*.csv")):
        # O günün dosyasını oku
        satirlar = pd.read_csv(gun_dosyasi)
        # Yalnızca Ukrayna'ya ait satırları tut
        satirlar = satirlar[satirlar["country"] == "Ukraine"]
        # Teçhizat adını küçük harfe çevir ve fazla boşlukları temizle ki listemizle eşleşsin
        tur_adi = satirlar["equipment_type"].astype(str).str.lower().str.split().str.join(" ")
        # Teçhizat adını bizim kalem adımıza çevir; listemizde olmayanları (boş kalanları) at
        satirlar = satirlar.assign(kalem=tur_adi.map(ORYX_KALEMLERI)).dropna(subset=["kalem"])
        # Aynı kalemdeki sayıları topla ve o günün tarihiyle sakla (tarih, dosyanın adından alınır)
        gunluk_toplamlar[pd.Timestamp(gun_dosyasi.stem)] = satirlar.groupby("kalem")["type_total"].sum()
    # Günleri satır yap (.T), boşları 0 say, aylık kayba çevirip geri ver
    return toplamdan_aylik_kayba(pd.DataFrame(gunluk_toplamlar).T.fillna(0))


def aylik_kayip_tablosu_olustur():
    """İki kaynağı tek tabloda birleştirir. Sütunlar: seri, kaynak, taraf, kalem, ay, deger.
    Seri adı "kaynak:taraf:kalem" biçimindedir, ör. "gs:RU:tank" veya "oryx:UA:zirhli"."""
    # Rusya ve Ukrayna tablolarını koyacağımız boş liste
    parcalar = []
    # Döngü iki kez çalışır: önce Rusya (Genelkurmay), sonra Ukrayna (Oryx)
    for kaynak, taraf, aylik_kayip in (("gs", "RU", rusya_aylik_kayiplari()), ("oryx", "UA", ukrayna_aylik_kayiplari())):
        # melt(): "her kalem bir sütun" biçimini "her satırda bir ay ve bir kalem" biçimine çevirir
        uzun_bicim = aylik_kayip.rename_axis("ay").reset_index().melt(id_vars="ay", var_name="kalem", value_name="deger")
        # Her satıra verinin kaynağını ve hangi tarafa ait olduğunu yaz
        uzun_bicim["kaynak"], uzun_bicim["taraf"] = kaynak, taraf
        # Hazırlanan parçayı listeye ekle
        parcalar.append(uzun_bicim)
    # İki tarafın tablosunu alt alta birleştir
    tablo = pd.concat(parcalar)
    # Seri adını oluştur, ör. "gs" + ":" + "RU" + ":" + "tank"
    tablo["seri"] = tablo["kaynak"] + ":" + tablo["taraf"] + ":" + tablo["kalem"]
    # Değeri boş olan satırları at
    tablo = tablo.dropna(subset=["deger"])

    # Her seri, ilk kez kayıp görülen aydan başlar (öncesi "henüz sayılmıyordu" demektir).
    # Her serinin, kaybı 0'dan büyük olan ilk ayını bul
    ilk_kayip_ayi = tablo[tablo["deger"] > 0].groupby("seri")["ay"].min()
    # O aydan önceki satırları at
    tablo = tablo[tablo["ay"] >= tablo["seri"].map(ilk_kayip_ayi)]
    # Sütunları düzenle, seri ve aya göre sırala, satırları 0'dan yeniden numarala
    return tablo[["seri", "kaynak", "taraf", "kalem", "ay", "deger"]].sort_values(["seri", "ay"]).reset_index(drop=True)


def aylik_kayip_tablosunu_oku():
    """Daha önce üretilip kaydedilmiş aylık kayıp tablosunu okur."""
    # Kaydedilmiş CSV dosyasını tablo olarak geri ver
    return pd.read_csv(AYLIK_TABLO_DOSYASI)


# Bu bölüm yalnızca dosya doğrudan çalıştırılınca çalışır (python -m kaynak.veri)
if __name__ == "__main__":
    # 1) Ham verileri indir
    ham_verileri_indir()
    # 2) Aylık kayıp tablosunu üret
    tablo = aylik_kayip_tablosu_olustur()
    # 3) Kayıt klasörü yoksa oluştur
    AYLIK_TABLO_DOSYASI.parent.mkdir(parents=True, exist_ok=True)
    # 4) Tabloyu CSV dosyası olarak kaydet
    tablo.to_csv(AYLIK_TABLO_DOSYASI, index=False)
    # 5) Kaç satır ve kaç seri üretildiğini ekrana yaz
    print(f"{AYLIK_TABLO_DOSYASI.relative_to(PROJE_KLASORU)}: {len(tablo)} satır, {tablo['seri'].nunique()} seri, "
          f"{tablo['ay'].min()} - {tablo['ay'].max()}")
