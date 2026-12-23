"""ÖZELLİKLER: Aylık kayıp tablosundan modelin öğreneceği "eğitim tablosu"nu kurar.

Eğitim tablosunun her satırı = bir serinin bir ayı (ör. Rusya tank, 2024-03).
- Girdiler (19 sütun): o aya kadar bilinen bilgiler (geçmiş aylar, ortalamalar, değişimler...).
- Hedef: birkaç ay sonraki (ufuk) kaybın, bu satırdaki son 3 ay ortalamasına göre log oranı.
  Oran kullanıldığı için tank (ayda ~200) ile personel (ayda ~30.000) aynı modelde öğrenilebilir.
Hiçbir girdi gelecekteki bir aydan bilgi almaz.
"""
# Matematik işlemleri için (logaritma, dizi hesapları)
import numpy as np
# Tablo işlemleri için
import pandas as pd

# Modelin gördüğü girdi sütunları ve ne anlama geldikleri. Sıra önemlidir, değiştirilmemeli.
GIRDI_ACIKLAMALARI = {
    "kayip_0": "Bu ayki kayıp", "kayip_1": "1 ay önceki kayıp", "kayip_2": "2 ay önceki kayıp",
    "kayip_3": "3 ay önceki kayıp", "kayip_4": "4 ay önceki kayıp", "kayip_5": "5 ay önceki kayıp",
    "ort_3": "Son 3 ay ortalaması", "ort_6": "Son 6 ay ortalaması", "ort_12": "Son 12 ay ortalaması",
    "oynaklik_6": "Son 6 aydaki oynaklık", "degisim_1": "Son 1 aydaki değişim", "degisim_3": "Son 3 aydaki değişim",
    "sapma_6": "Bu ayın 6 aylık ortalamadan sapması",
    "kalem_kodu": "Kalem (tank, topçu, İHA...)", "taraf": "Taraf (0 = Rusya, 1 = Ukrayna)",
    "karsi_taraf": "Karşı tarafın aynı kalemdeki kaybı",
    "rus_personel": "Rusya personel kaybı", "rus_topcu": "Rusya topçu kaybı", "rus_iha": "Rusya İHA kaybı",
}
# Yalnızca sütun adlarının listesi: modele hangi sütunların verileceğini bu liste belirler
GIRDI_SUTUNLARI = list(GIRDI_ACIKLAMALARI)


def tek_serinin_girdileri(aylik_kayip):
    """Tek bir serinin aylık kayıplarından (aylara göre sıralı) geçmiş, ortalama ve değişim sütunlarını üretir.
    Girdiler log(1 + x) ölçeğindedir (büyük sıçramalar modeli bozmasın diye); son3_ortalama ise adet olarak kalır."""
    # log1p(x) = log(1 + x). "1 +" sayesinde kayıp 0 olunca da hesaplanabilir
    log_kayip = np.log1p(aylik_kayip)
    # shift(k): seriyi k ay kaydırır, yani her satıra k ay önceki değeri getirir. 0'dan 5'e kadar 6 sütun oluşur
    girdiler = pd.DataFrame({f"kayip_{kac_ay_once}": log_kayip.shift(kac_ay_once) for kac_ay_once in range(6)})
    # Aynı hesabı 3, 6 ve 12 aylık ortalama için yap
    for ay_sayisi in (3, 6, 12):
        # rolling(n).mean(): son n ayın ortalaması (en az 3 ay varsa hesaplanır), sonra log ölçeğine çevrilir
        girdiler[f"ort_{ay_sayisi}"] = np.log1p(aylik_kayip.rolling(ay_sayisi, min_periods=min(ay_sayisi, 3)).mean())
    # std: son 6 ayda değerler ortalamadan ne kadar uzaklaşmış; büyükse kayıplar inişli çıkışlı demektir
    girdiler["oynaklik_6"] = log_kayip.rolling(6, min_periods=3).std(ddof=0)
    # Bu ay eksi geçen ay: artı ise kayıp artmış, eksi ise azalmış
    girdiler["degisim_1"] = girdiler["kayip_0"] - girdiler["kayip_1"]
    # Bu ay eksi 3 ay önce: son 3 aydaki değişim
    girdiler["degisim_3"] = girdiler["kayip_0"] - girdiler["kayip_3"]
    # Bu ay eksi son 6 ay ortalaması: bu ay alışılmışın üstünde mi, altında mı?
    girdiler["sapma_6"] = girdiler["kayip_0"] - girdiler["ort_6"]
    # Hedef bu değere göre ölçülür (girdi değildir):
    # Son 3 ayın ortalama kaybı (adet olarak)
    girdiler["son3_ortalama"] = aylik_kayip.rolling(3, min_periods=1).mean()
    # Hazırlanan bütün sütunları geri ver
    return girdiler


def egitim_tablosu_olustur(aylik_tablo, kac_ay_sonrasi):
    """Tüm seriler için eğitim tablosunu kurar. kac_ay_sonrasi: tahmin ufku (1-5 ay)."""
    # Tabloyu genişlet: her seri kendi sütununda, her ay kendi satırında olsun
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger").sort_index()  # satır = ay, sütun = seri
    # Bütün kalemlerin alfabetik listesi (arac, deniz, hava_savunma...)
    kalem_listesi = sorted(aylik_tablo["kalem"].unique())
    # Her serinin tablosunu biriktireceğimiz boş liste
    seri_tablolari = []
    # 23 serinin her birini tek tek işle
    for seri_adi in genis_tablo.columns:
        # "gs:RU:tank" adını ":" işaretinden böl: taraf = RU, kalem = tank ("_" = kaynak, burada kullanılmıyor)
        _, taraf, kalem = seri_adi.split(":")
        # Bu serinin aylık kayıplarını al, boş ayları at
        aylik_kayip = genis_tablo[seri_adi].dropna()
        # Yukarıdaki fonksiyonla geçmiş, ortalama ve değişim sütunlarını hesapla
        tablo = tek_serinin_girdileri(aylik_kayip)
        # Her satıra hangi seri ve hangi ay olduğunu yaz
        tablo["seri"], tablo["ay"] = seri_adi, aylik_kayip.index
        # Satırlara 0, 1, 2... diye sıra numarası ver
        tablo["seri_icindeki_sira"] = np.arange(len(aylik_kayip))   # serinin kaçıncı ayı (0'dan başlar)
        # Kalemi listedeki sıra numarasına çevir; taraf Ukrayna ise 1, Rusya ise 0 yaz (model yazı değil sayı okur)
        tablo["kalem_kodu"], tablo["taraf"] = kalem_listesi.index(kalem), int(taraf == "UA")

        # Karşı tarafın aynı kalemi (ör. Rusya tank için Ukrayna tank)
        # Bu seri Rusya'nınsa Ukrayna'nın aynı kalemini, Ukrayna'nınsa Rusya'nınkini seç
        karsi_seri = f"oryx:UA:{kalem}" if taraf == "RU" else f"gs:RU:{kalem}"
        # Karşı serinin aynı aydaki kaybını ekle; öyle bir seri yoksa boş bırak (np.nan = boş)
        tablo["karsi_taraf"] = np.log1p(genis_tablo[karsi_seri].reindex(aylik_kayip.index)) if karsi_seri in genis_tablo else np.nan
        # Savaşın genel yoğunluğunu gösteren üç seri, her satıra ipucu olarak eklenir
        for sutun_adi, ipucu_serisi in (("rus_personel", "gs:RU:personel"), ("rus_topcu", "gs:RU:topcu"), ("rus_iha", "gs:RU:iha")):
            # İpucu serisinin aynı aydaki kaybını log ölçeğinde yeni bir sütun olarak ekle
            tablo[sutun_adi] = np.log1p(genis_tablo[ipucu_serisi].reindex(aylik_kayip.index))

        # Hedef: kac_ay_sonrasi ay sonraki gerçek kayıp ve bunun, bu satırdaki son 3 ay ortalamasına göre log oranı
        # shift(-h): seriyi ters yöne kaydırır, yani her satıra h ay SONRAKİ kaybı getirir (modelin bulması gereken cevap)
        gelecekteki_kayip = aylik_kayip.shift(-kac_ay_sonrasi)
        # Tahmin edilen ayın adı, ör. 2024-03 + 2 ay = 2024-05
        tablo["hedef_ay"] = [str(pd.Period(ay, "M") + kac_ay_sonrasi) for ay in aylik_kayip.index]
        # O ayda gerçekleşen kayıp (adet)
        tablo["gercek"] = gelecekteki_kayip.values
        # Hedef = log(gelecekteki kayıp) - log(son 3 ay ortalaması). 0 = değişmedi, artı = arttı, eksi = azaldı
        tablo["hedef"] = np.log1p(gelecekteki_kayip) - np.log1p(tablo["son3_ortalama"])
        # Bu serinin tablosunu listeye ekle
        seri_tablolari.append(tablo.reset_index(drop=True))
    # Bütün serilerin tablolarını alt alta birleştirip geri ver
    return pd.concat(seri_tablolari, ignore_index=True)


def egitimde_kullanilabilecek_satirlar(egitim_tablosu, tahmin_ayi):
    """tahmin_ayi'nda model eğitilirken kullanılabilecek satırlar: hedefi o ay veya daha önce gerçekleşmiş olanlar.
    Böylece model, tahmin anında henüz bilinmeyen hiçbir şeyi görmez.
    Her serinin ilk 2 ayı atlanır: ortalama ve değişim hesaplamak için yeterli geçmişleri yoktur."""
    # Şart 1: hedef ay, tahmin ayından sonra olmasın (geleceği görmesin)
    return egitim_tablosu[(egitim_tablosu["hedef_ay"] <= tahmin_ayi)
                          # Şart 2: serinin ilk 2 ayı olmasın
                          & (egitim_tablosu["seri_icindeki_sira"] >= 2)
                          # Şart 3: hedefi (doğru cevabı) boş olmasın
                          & egitim_tablosu["hedef"].notna()]


def tahmin_edilecek_satirlar(egitim_tablosu, tahmin_ayi, seri_listesi):
    """tahmin_ayi'ndaki satırlar: modelin bu aydan ileriyi tahmin edeceği seriler."""
    # Yalnızca tahmin ayındaki satırları ve istenen serileri seç
    return egitim_tablosu[(egitim_tablosu["ay"] == tahmin_ayi) & egitim_tablosu["seri"].isin(seri_listesi)]


def log_orani_adede_cevir(tahmin_edilen_log_oran, son3_ortalama):
    """Modelin tahmin ettiği log oranı, kayıp adedine geri çevirir (eksi çıkarsa 0)."""
    # Hesabın tersi: log(ortalama) geri eklenir, expm1 ile log'dan adede dönülür, clip ile eksi değerler 0 yapılır
    return np.clip(np.expm1(tahmin_edilen_log_oran + np.log1p(son3_ortalama)), 0, None)
