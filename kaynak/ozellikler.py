"""Özellikler: aylık panelden modelin öğreneceği tabloyu kurar.

Her satır = bir serinin bir ayı (örnek: Rusya tank, 2024-03).
Girdiler yalnızca o aya kadarki bilgiden hesaplanır (gelecek bilgisi sızmaz).
Hedef = h ay sonraki kaybın, son 3 ayın ortalamasına göre log oranı.
Böylece tank (ayda ~200) ile personel (ayda ~30.000) aynı modelde öğrenilebilir.
"""
import numpy as np
import pandas as pd

# Girdi sütunları ve Türkçe açıklamaları (sunum ve defterler bu sözlüğü kullanır)
OZELLIKLER = {
    "kayip_0": "Bu ayki kayıp", "kayip_1": "1 ay önceki kayıp", "kayip_2": "2 ay önceki kayıp",
    "kayip_3": "3 ay önceki kayıp", "kayip_4": "4 ay önceki kayıp", "kayip_5": "5 ay önceki kayıp",
    "ort_3": "Son 3 ay ortalaması", "ort_6": "Son 6 ay ortalaması", "ort_12": "Son 12 ay ortalaması",
    "oynaklik_6": "Son 6 aydaki oynaklık", "degisim_1": "Son 1 aydaki değişim", "degisim_3": "Son 3 aydaki değişim",
    "sapma_6": "Son ayın 6 aylık ortalamadan sapması",
    "kalem_kodu": "Kalem (tank, topçu, İHA...)", "taraf": "Taraf (0 = Rusya, 1 = Ukrayna)",
    "karsi_taraf": "Karşı tarafın aynı kalemdeki kaybı",
    "rus_personel": "Rusya personel kaybı", "rus_topcu": "Rusya topçu kaybı", "rus_iha": "Rusya İHA kaybı",
}
GIRDILER = list(OZELLIKLER)


def seri_ozellikleri(deger):
    """Tek bir serinin değerlerinden (aylara göre sıralı) geçmiş ay, ortalama ve değişim sütunları."""
    log = np.log1p(deger)
    o = pd.DataFrame({f"kayip_{k}": log.shift(k) for k in range(6)})
    for n in (3, 6, 12):
        o[f"ort_{n}"] = np.log1p(deger.rolling(n, min_periods=min(n, 3)).mean())
    o["oynaklik_6"] = log.rolling(6, min_periods=3).std(ddof=0)
    o["degisim_1"] = o["kayip_0"] - o["kayip_1"]
    o["degisim_3"] = o["kayip_0"] - o["kayip_3"]
    o["sapma_6"] = o["kayip_0"] - o["ort_6"]
    o["taban"] = deger.rolling(3, min_periods=1).mean()     # hedefin ölçüldüğü taban: son 3 ay ortalaması
    return o


def ozellik_tablosu(panel, ufuk):
    """Tüm seriler için özellik tablosu. ufuk = kaç ay sonrasını tahmin ediyoruz (1-5)."""
    genis = panel.pivot(index="ay", columns="seri", values="deger").sort_index()
    kalemler = sorted(panel["kalem"].unique())
    parcalar = []
    for seri in genis.columns:
        _, taraf, kalem = seri.split(":")
        deger = genis[seri].dropna()
        t = seri_ozellikleri(deger)
        t["seri"], t["ay"], t["sira"] = seri, deger.index, np.arange(len(deger))
        t["kalem_kodu"], t["taraf"] = kalemler.index(kalem), int(taraf == "UA")
        karsi = f"oryx:UA:{kalem}" if taraf == "RU" else f"gs:RU:{kalem}"
        t["karsi_taraf"] = np.log1p(genis[karsi].reindex(deger.index)) if karsi in genis else np.nan
        for ad, kaynak_seri in (("rus_personel", "gs:RU:personel"), ("rus_topcu", "gs:RU:topcu"),
                                ("rus_iha", "gs:RU:iha")):
            t[ad] = np.log1p(genis[kaynak_seri].reindex(deger.index))
        gelecek = deger.shift(-ufuk)
        t["hedef_ay"] = [str(pd.Period(a, "M") + ufuk) for a in deger.index]
        t["gercek"] = gelecek.values
        t["hedef"] = np.log1p(gelecek) - np.log1p(t["taban"])
        parcalar.append(t.reset_index(drop=True))
    return pd.concat(parcalar, ignore_index=True)


def egitim_satirlari(tablo, T):
    """T ayında tahmin yapılırken kullanılabilecek eğitim satırları: hedefi T'de veya önce bilinenler."""
    return tablo[(tablo["hedef_ay"] <= T) & (tablo["sira"] >= 2) & tablo["hedef"].notna()]


def tahmin_satirlari(tablo, T, seriler):
    """T ayındaki satırlar: modelin tahmin edeceği seriler için girdiler."""
    return tablo[(tablo["ay"] == T) & tablo["seri"].isin(seriler)]


def geri_cevir(log_oran, taban):
    """Modelin log oran tahminini adet tahminine çevirir."""
    return np.clip(np.expm1(log_oran + np.log1p(taban)), 0, None)
