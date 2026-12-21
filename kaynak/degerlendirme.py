"""Değerlendirme: geriye dönük test, hata ölçüleri ve hiperparametre seçimi.

Zaman çizelgesi (hiçbir aşamada test ayları öğrenmeye karışmaz):
- Ayar seçimi (doğrulama): 2024-05 ... 2025-09 arasındaki tahmin anları, hedefi en geç 2025-10 olan tahminler.
- Test: 2025-10 ... 2026-09 arasındaki 12 tahmin anı, 1-5 ay sonrası, hedefi en geç 2026-10.
Her tahmin anında (T) model yalnızca T'ye kadar bilinen verilerle yeniden eğitilir.

Ana ölçü - dolar hatası: tahmin edilen kayıpların dolar değeri gerçekte ne kadar sapmış?
  sum(|tahmin - gerçek| x birim fiyat) / sum(gerçek x birim fiyat)   (her tahmin anı ve ufuk için, sonra ortalama)
İkinci ölçü - seri hatası: her serinin kendi yüzde hatası, seriler arası medyan.

Çalıştırma:  python -m kaynak.degerlendirme
"""
import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from kaynak.butce import fiyatlar
from kaynak.modeller import IZGARALAR, MODEL_ADLARI, ets_tahmin, ml_tahmin
from kaynak.ozellikler import egitim_satirlari, geri_cevir, ozellik_tablosu, tahmin_satirlari
from kaynak.veri import panel_oku

KOK = Path(__file__).resolve().parent.parent
SONUC = KOK / "sonuclar"
UFUKLAR = [1, 2, 3, 4, 5]
EN_AZ_GECMIS = 24                                    # bir seri en az 24 aylık geçmişi varsa tahmin edilir
DOGRULAMA = dict(anlar=[str(p) for p in pd.period_range("2024-05", "2025-09", freq="2M")], son="2025-10")
TEST = dict(anlar=[str(p) for p in pd.period_range("2025-10", "2026-09", freq="M")], son="2026-10")


def tablolar(panel):
    return {h: ozellik_tablosu(panel, h) for h in UFUKLAR}


def geriye_donuk(panel, tablo, model, ayar, donem):
    """Her tahmin anı T ve ufuk h için tahmin üretir. Döner: seri, kalem, taraf, T, h, hedef_ay, tahmin, gercek."""
    seriler = panel.groupby("seri")["ay"].min()
    genis = panel.pivot(index="ay", columns="seri", values="deger")
    satirlar = []
    for T in donem["anlar"]:
        uygun = [s for s, ilk in seriler.items() if (pd.Period(T, "M") - pd.Period(ilk, "M")).n + 1 >= EN_AZ_GECMIS]
        hs = [h for h in UFUKLAR if str(pd.Period(T, "M") + h) <= donem["son"]]
        if model == "ets":
            for s in uygun:
                gecmis = genis[s].loc[:T].dropna().to_numpy(float)
                for h, v in ets_tahmin(gecmis, hs, **ayar).items():
                    satirlar.append((s, T, h, v))
            continue
        for h in hs:
            t = tablo[h]
            egitim, hedef = egitim_satirlari(t, T), tahmin_satirlari(t, T, uygun)
            tah = geri_cevir(ml_tahmin(model, ayar, egitim, hedef), hedef["taban"].to_numpy())
            satirlar += list(zip(hedef["seri"], [T] * len(hedef), [h] * len(hedef), tah))
    s = pd.DataFrame(satirlar, columns=["seri", "T", "h", "tahmin"])
    s["hedef_ay"] = [str(pd.Period(T, "M") + h) for T, h in zip(s["T"], s["h"])]
    s["gercek"] = [genis[k].get(a, np.nan) for a, k in zip(s["hedef_ay"], s["seri"])]
    s[["kaynak", "taraf", "kalem"]] = s["seri"].str.split(":", expand=True)
    return s


def dolar_hatasi(s):
    """Her (T, h) için dolar ağırlıklı yüzde hata; döner: ortalama ve ufuk bazında tablo."""
    f = s["kalem"].map(fiyatlar())
    d = s.assign(hata=(s["tahmin"] - s["gercek"]).abs() * f, toplam=s["gercek"] * f).dropna(subset=["hata"])
    g = d.groupby(["T", "h"])[["hata", "toplam"]].sum()
    g["oran"] = g["hata"] / g["toplam"]
    return g["oran"].mean(), g.groupby("h")["oran"].mean()


def seri_hatasi(s):
    """Her serinin yüzde hatası: sum|tahmin-gerçek| / sum gerçek. Döner: seri bazında tablo."""
    g = s.assign(m=(s["tahmin"] - s["gercek"]).abs()).groupby("seri")[["m", "gercek"]].sum()
    return (g["m"] / g["gercek"].replace(0, np.nan)).rename("yuzde_hata")


def ayar_sec(panel, tablo, model):
    """Izgaradaki her ayarı doğrulama döneminde dener; dolar hatası en düşük olanı seçer."""
    izgara = IZGARALAR[model]
    adaylar = [dict(zip(izgara, d)) for d in itertools.product(*izgara.values())]
    hatalar = [dolar_hatasi(geriye_donuk(panel, tablo, model, a, DOGRULAMA))[0] for a in adaylar]
    en_iyi = adaylar[int(np.argmin(hatalar))]
    tablo_ayar = pd.DataFrame(adaylar).assign(dogrulama_hatasi=hatalar).sort_values("dogrulama_hatasi")
    return en_iyi, tablo_ayar.reset_index(drop=True)


def calistir():
    """Tüm modeller: ayar seçimi -> test. Sonuçlar sonuclar/ altına yazılır."""
    (SONUC / "ayar").mkdir(parents=True, exist_ok=True)
    panel = panel_oku()
    tablo = tablolar(panel)
    ozet, tahminler = [], []
    for model in MODEL_ADLARI:
        t0 = time.time()
        ayar, izgara_sonucu = ayar_sec(panel, tablo, model)
        izgara_sonucu.to_csv(SONUC / "ayar" / f"{model}.csv", index=False)
        test = geriye_donuk(panel, tablo, model, ayar, TEST)
        hata, ufuk_hata = dolar_hatasi(test)
        tahminler.append(test.assign(model=model))
        ozet.append({"model": model, "ad": MODEL_ADLARI[model], "secilen_ayar": str(ayar),
                     "denenen_ayar": len(izgara_sonucu), "dogrulama_hatasi": izgara_sonucu["dogrulama_hatasi"].min(),
                     "test_dolar_hatasi": hata, "test_seri_hatasi_medyan": seri_hatasi(test).median(),
                     **{f"ufuk_{h}": v for h, v in ufuk_hata.items()}, "sure_sn": round(time.time() - t0, 1)})
        print(f"{MODEL_ADLARI[model]:18s} ayar={ayar}  test dolar hatası=%{hata * 100:.1f}")
    pd.DataFrame(ozet).to_csv(SONUC / "model_karsilastirma.csv", index=False)
    pd.concat(tahminler).to_csv(SONUC / "test_tahminleri.csv", index=False)


if __name__ == "__main__":
    calistir()
