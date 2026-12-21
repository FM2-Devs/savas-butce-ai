"""Nihai tahmin: doğrulamada en iyi çıkan model, tüm veriyle eğitilip son aydan 1-5 ay ilerisini tahmin eder.
Ardından bütçe ihtiyacı hesaplanır (kaynak/butce.py).

Çalıştırma:  python -m kaynak.tahmin
"""
import ast

import pandas as pd

from kaynak.butce import butce_ihtiyaci
from kaynak.degerlendirme import SONUC, UFUKLAR, geriye_donuk, tablolar
from kaynak.veri import BITIS_AY, panel_oku


def en_iyi_model():
    """Makine öğrenmesi modelleri içinden doğrulama hatası en düşük olan seçilir.
    Test hatasına bakılmaz (test ayları seçime karışmaz). ETS yalnızca istatistik kıyas çizgisidir."""
    k = pd.read_csv(SONUC / "model_karsilastirma.csv")
    k = k[k["model"] != "ets"].sort_values("dogrulama_hatasi").iloc[0]
    return k["model"], ast.literal_eval(k["secilen_ayar"])


def calistir():
    panel = panel_oku()
    model, ayar = en_iyi_model()
    son = str(pd.Period(BITIS_AY, "M") + max(UFUKLAR))
    t = geriye_donuk(panel, tablolar(panel), model, ayar, dict(anlar=[BITIS_AY], son=son))
    pencereler = []
    for p in (1, 3, 5):                                # gelecek 1, 3 ve 5 ayın toplamı
        g = t[t["h"] <= p].groupby(["seri", "kalem", "taraf"], as_index=False)["tahmin"].sum()
        pencereler.append(g.rename(columns={"tahmin": "adet"}).assign(pencere=p))
    tahmin = pd.concat(pencereler, ignore_index=True)
    tahmin.to_csv(SONUC / "gelecek_tahmini.csv", index=False)
    ihtiyac, k = butce_ihtiyaci(tahmin)
    ihtiyac.assign(kappa=k, model=model).to_csv(SONUC / "butce_ihtiyaci.csv", index=False)
    print(f"model: {model} {ayar}, kappa={k:.4f}")
    print(ihtiyac.groupby("pencere")["ihtiyac"].sum().round(0))


if __name__ == "__main__":
    calistir()
