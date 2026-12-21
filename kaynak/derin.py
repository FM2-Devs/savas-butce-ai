"""Derin öğrenme deneyi: küçük veride sinir ağları neden zayıf kalır?

İki model (Keras):
- MLP (çok katmanlı yapay sinir ağı): ağaç modelleriyle aynı 19 girdiyi kullanır.
- LSTM (tekrarlayan sinir ağı): her serinin son 12 ayını bir dizi olarak okur.
Her ikisi de 1-5 ay sonrasını tek seferde (5 çıkış) tahmin eder. Hedef ağaç modelleriyle aynıdır.

Üç deney:
1) Ayar seçimi + test: ağaç modelleriyle aynı dönemler, aynı dolar hatası.
2) Tohum deneyi: aynı ayarla 3 farklı başlangıç tohumu - sonuç ne kadar oynuyor?
3) Öğrenme eğrisi: eğitime 12, 24, 36 ay ve tüm geçmiş verilince hata nasıl değişiyor?

Çalıştırma:  python -m kaynak.derin
"""
import ast
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras

from kaynak.degerlendirme import DOGRULAMA, EN_AZ_GECMIS, SONUC, TEST, UFUKLAR, dolar_hatasi, geriye_donuk, tablolar
from kaynak.modeller import TOHUM
from kaynak.ozellikler import GIRDILER, geri_cevir
from kaynak.veri import panel_oku

tf.config.threading.set_inter_op_parallelism_threads(2)
tf.config.threading.set_intra_op_parallelism_threads(2)

DIZI = 12                                             # LSTM'in okuduğu geçmiş ay sayısı
IZGARA = {"mlp": [{"katmanlar": (32, 16), "dropout": 0.0}, {"katmanlar": (64, 32), "dropout": 0.2},
                  {"katmanlar": (128, 64, 32), "dropout": 0.2}],
          "lstm": [{"birim": 8, "dropout": 0.0}, {"birim": 16, "dropout": 0.2}, {"birim": 32, "dropout": 0.2}]}


def birlesik_tablo(tablo):
    """Beş ufkun hedeflerini tek tabloda yan yana koyar (hedef_1 ... hedef_5)."""
    t = tablo[1].drop(columns=["hedef", "gercek", "hedef_ay"]).copy()
    for h in UFUKLAR:
        t[f"hedef_{h}"] = tablo[h]["hedef"].to_numpy()
    return t


def diziler(panel, t):
    """Her satır için son 12 ayın log değerleri (taban oranına göre), eksik aylar 0 + maske."""
    genis = panel.pivot(index="ay", columns="seri", values="deger")
    X = np.zeros((len(t), DIZI, 2), dtype="float32")
    for i, (seri, ay, taban) in enumerate(zip(t["seri"], t["ay"], t["taban"])):
        g = genis[seri].loc[:ay].dropna().to_numpy()[-DIZI:]
        X[i, DIZI - len(g):, 0] = np.log1p(g) - np.log1p(taban)
        X[i, DIZI - len(g):, 1] = 1.0
    return X


def statik(t, kalem_sayisi):
    return np.column_stack([np.eye(kalem_sayisi)[t["kalem_kodu"].astype(int)], t["taraf"]]).astype("float32")


def maskeli_mae(y, p):
    """Hedefi bilinmeyen ufuklar (NaN) kayba katılmaz."""
    m = tf.math.logical_not(tf.math.is_nan(y))
    return tf.reduce_mean(tf.abs(tf.boolean_mask(y, m) - tf.boolean_mask(p, m)))


def model_kur(tur, ayar, girdi_boyutu, kalem_sayisi):
    if tur == "mlp":
        x = girdi = keras.Input((girdi_boyutu,))
        for n in ayar["katmanlar"]:
            x = keras.layers.Dropout(ayar["dropout"])(keras.layers.Dense(n, activation="relu")(x))
        girdiler = girdi
    else:
        dizi, sabit = keras.Input((DIZI, 2)), keras.Input((kalem_sayisi + 1,))
        x = keras.layers.LSTM(ayar["birim"], dropout=ayar["dropout"])(dizi)
        x = keras.layers.Dense(16, activation="relu")(keras.layers.Concatenate()([x, sabit]))
        girdiler = [dizi, sabit]
    model = keras.Model(girdiler, keras.layers.Dense(len(UFUKLAR))(x))
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss=maskeli_mae)
    return model


class SinirAgi:
    """Bir tahmin anında eğitilip 5 ufku birden tahmin eden ağ (MLP ya da LSTM)."""

    def __init__(self, tur, ayar, panel, tablo, tohum=TOHUM):
        self.tur, self.ayar, self.tohum = tur, ayar, tohum
        self.t = birlesik_tablo(tablo)
        self.kalem_sayisi = int(self.t["kalem_kodu"].max()) + 1
        self.X_dizi = diziler(panel, self.t) if tur == "lstm" else None

    def girdi(self, idx, ort=None, ss=None):
        """Ağın girdisi. MLP: ölçeklenmiş sayısal girdiler + kalem/taraf; LSTM: dizi + kalem/taraf.
        Ölçekleme (ort, ss) yalnızca eğitim satırlarından hesaplanır."""
        t = self.t.loc[idx]
        if self.tur == "lstm":
            return [self.X_dizi[idx], statik(t, self.kalem_sayisi)], ort, ss
        x = t[[g for g in GIRDILER if g not in ("kalem_kodu", "taraf")]].to_numpy("float32")
        if ort is None:
            ort, ss = np.nanmedian(x, 0), np.nanstd(x, 0) + 1e-6
        x = (np.where(np.isnan(x), ort, x) - ort) / ss
        return np.column_stack([x, statik(t, self.kalem_sayisi)]), ort, ss

    def egit_tahmin(self, T, seriler, gecmis_ay=None):
        t = self.t
        bilinen = np.column_stack([[str(pd.Period(a, "M") + h) <= T for a in t["ay"]] for h in UFUKLAR])
        Y = np.where(bilinen, t[[f"hedef_{h}" for h in UFUKLAR]].to_numpy(), np.nan).astype("float32")
        secim = (t["sira"] >= 2) & bilinen[:, 0] & ~np.isnan(Y[:, 0])
        if gecmis_ay:                                  # öğrenme eğrisi: yalnızca son N ayın satırları
            secim &= t["ay"] > str(pd.Period(T, "M") - gecmis_ay - 1)
        egitim = np.flatnonzero(secim.to_numpy())
        # Erken durdurma için en son 6 ayın satırları ayrılır (tüm serilerden), ağ geri kalanıyla eğitilir.
        sinir = str(pd.Period(T, "M") - 6)
        dogrulama = egitim[t["ay"].to_numpy()[egitim] > sinir]
        egitim = egitim[t["ay"].to_numpy()[egitim] <= sinir]
        hedef = np.flatnonzero(((t["ay"] == T) & t["seri"].isin(seriler)).to_numpy())
        Xe, ort, ss = self.girdi(egitim)
        Xd, _, _ = self.girdi(dogrulama, ort, ss)
        Xt, _, _ = self.girdi(hedef, ort, ss)
        keras.utils.set_random_seed(self.tohum)
        model = model_kur(self.tur, self.ayar, None if self.tur == "lstm" else Xe.shape[1], self.kalem_sayisi)
        dur = keras.callbacks.EarlyStopping(patience=15, restore_best_weights=True)
        model.fit(Xe, Y[egitim], validation_data=(Xd, Y[dogrulama]), epochs=200, batch_size=64, verbose=0, callbacks=[dur])
        self.egitim_satiri = len(egitim)
        self.parametre = model.count_params()
        p = model.predict(Xt, verbose=0)
        return self.t.loc[hedef, ["seri", "taban"]].reset_index(drop=True), p


def geriye_donuk_ag(panel, ag, donem, gecmis_ay=None):
    seriler = panel.groupby("seri")["ay"].min()
    satirlar = []
    for T in donem["anlar"]:
        uygun = [s for s, ilk in seriler.items() if (pd.Period(T, "M") - pd.Period(ilk, "M")).n + 1 >= EN_AZ_GECMIS]
        bilgi, p = ag.egit_tahmin(T, uygun, gecmis_ay)
        for j, h in enumerate(UFUKLAR):
            if str(pd.Period(T, "M") + h) <= donem["son"]:
                tah = geri_cevir(p[:, j], bilgi["taban"].to_numpy())
                satirlar += [(s, T, h, v) for s, v in zip(bilgi["seri"], tah)]
    s = pd.DataFrame(satirlar, columns=["seri", "T", "h", "tahmin"])
    genis = panel.pivot(index="ay", columns="seri", values="deger")
    s["hedef_ay"] = [str(pd.Period(T, "M") + h) for T, h in zip(s["T"], s["h"])]
    s["gercek"] = [genis[k].get(a, np.nan) for a, k in zip(s["hedef_ay"], s["seri"])]
    s[["kaynak", "taraf", "kalem"]] = s["seri"].str.split(":", expand=True)
    return s


def calistir():
    panel = panel_oku()
    tablo = tablolar(panel)
    (SONUC / "derin").mkdir(parents=True, exist_ok=True)
    ozet, tohumlar, ayar_satirlari = [], [], []
    for tur in ("mlp", "lstm"):
        hatalar = []
        for ayar in IZGARA[tur]:
            ag = SinirAgi(tur, ayar, panel, tablo)
            h = dolar_hatasi(geriye_donuk_ag(panel, ag, DOGRULAMA))[0]
            hatalar.append(h)
            ayar_satirlari.append({"model": tur, "ayar": str(ayar), "parametre": ag.parametre, "dogrulama_hatasi": h})
            print(tur, ayar, f"doğrulama %{h * 100:.1f}", flush=True)
        ayar = IZGARA[tur][int(np.argmin(hatalar))]
        for tohum in (TOHUM, 7, 123):
            ag = SinirAgi(tur, ayar, panel, tablo, tohum)
            test = geriye_donuk_ag(panel, ag, TEST)
            h, ufuk = dolar_hatasi(test)
            tohumlar.append({"model": tur, "tohum": tohum, "test_dolar_hatasi": h})
            if tohum == TOHUM:
                test.assign(model=tur).to_csv(SONUC / "derin" / f"{tur}_test_tahminleri.csv", index=False)
                ozet.append({"model": tur, "secilen_ayar": str(ayar), "parametre": ag.parametre,
                             "egitim_satiri": ag.egitim_satiri, "test_dolar_hatasi": h,
                             **{f"ufuk_{k}": v for k, v in ufuk.items()}})
            print(tur, "tohum", tohum, f"test %{h * 100:.1f}", flush=True)
    pd.DataFrame(ayar_satirlari).to_csv(SONUC / "derin" / "ayar.csv", index=False)
    pd.DataFrame(ozet).to_csv(SONUC / "derin" / "ozet.csv", index=False)
    pd.DataFrame(tohumlar).to_csv(SONUC / "derin" / "tohum.csv", index=False)
    ogrenme_egrisi(panel, tablo, ozet)


def ogrenme_egrisi(panel, tablo, ozet):
    """Eğitim verisi 12/24/36 ay ve tüm geçmiş olduğunda test hatası (4 tahmin anı, hız için).
    Ağaç modellerinin seçilen ayarları için önce python -m kaynak.degerlendirme çalışmış olmalı."""
    secilen = pd.read_csv(SONUC / "model_karsilastirma.csv").set_index("model")["secilen_ayar"].map(ast.literal_eval)
    donem = dict(anlar=["2025-10", "2026-01", "2026-04", "2026-07"], son=TEST["son"])
    satirlar = []
    for gecmis in (12, 24, 36, None):
        for model in ("lgbm", "rf"):
            s = geriye_donuk_kisitli(panel, tablo, model, secilen[model], donem, gecmis)
            satirlar.append({"model": model, "gecmis_ay": gecmis or "tümü", "test_dolar_hatasi": dolar_hatasi(s)[0]})
        for o in ozet:
            ag = SinirAgi(o["model"], ast.literal_eval(o["secilen_ayar"]), panel, tablo)
            s = geriye_donuk_ag(panel, ag, donem, gecmis)
            satirlar.append({"model": o["model"], "gecmis_ay": gecmis or "tümü", "test_dolar_hatasi": dolar_hatasi(s)[0]})
        print("öğrenme eğrisi", gecmis, flush=True)
    pd.DataFrame(satirlar).to_csv(SONUC / "derin" / "ogrenme_egrisi.csv", index=False)


def geriye_donuk_kisitli(panel, tablo, model, ayar, donem, gecmis_ay):
    """Ağaç modelleri için: eğitimde yalnızca son N ayın satırları."""
    if not gecmis_ay:
        return geriye_donuk(panel, tablo, model, ayar, donem)
    parcalar = []
    for T in donem["anlar"]:
        alt = {h: v[v["ay"] > str(pd.Period(T, "M") - gecmis_ay - 1)] for h, v in tablo.items()}
        parcalar.append(geriye_donuk(panel, alt, model, ayar, dict(anlar=[T], son=donem["son"])))
    return pd.concat(parcalar, ignore_index=True)


if __name__ == "__main__":
    calistir()
