"""DERİN ÖĞRENME DENEYİ: Bu kadar küçük veride sinir ağları ağaç modellerine göre nasıl çalışıyor?

İki sinir ağı (Keras ile):
- MLP (çok katmanlı sinir ağı): ağaç modelleriyle aynı girdileri kullanır.
- LSTM (tekrarlayan sinir ağı): her serinin son 12 ayını sırayla okur.
İkisi de 1-5 ay sonrasını tek seferde (5 çıkışla) tahmin eder. Hedef, ağaç modelleriyle aynıdır.

Üç deney yapılır:
1) Ayar seçimi + test: ağaç modelleriyle aynı dönemler ve aynı dolar hatası.
2) Tohum deneyi: aynı ayarla 3 farklı rastgele başlangıç; sonuç ne kadar değişiyor?
3) Öğrenme eğrisi: eğitime yalnızca son 12, 24, 36 ay ya da tüm geçmiş verilince hata nasıl değişiyor?

Çalıştırma:  python -m kaynak.derin   (önce python -m kaynak.degerlendirme çalışmış olmalı)
"""
import ast
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")   # TensorFlow'un uzun uyarılarını gizler
import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras

from kaynak.degerlendirme import (AYAR_SECIM_DONEMI, EN_AZ_GECMIS_AY, SONUC_KLASORU, TEST_DONEMI, UFUKLAR,
                                  dolar_hatasi_hesapla, gecmise_donuk_test, her_ufuk_icin_egitim_tablosu)
from kaynak.modeller import RASTGELELIK_TOHUMU
from kaynak.ozellikler import GIRDI_SUTUNLARI, log_orani_adede_cevir
from kaynak.veri import aylik_kayip_tablosunu_oku

tf.config.threading.set_inter_op_parallelism_threads(2)
tf.config.threading.set_intra_op_parallelism_threads(2)

LSTM_AY_SAYISI = 12   # LSTM'in her satırda geriye doğru okuduğu ay sayısı

# Denenecek ağ mimarileri
SINIR_AGI_IZGARALARI = {
    "mlp": [{"katmanlar": (32, 16), "dropout": 0.0},          # katmanlar: her katmandaki nöron sayısı
            {"katmanlar": (64, 32), "dropout": 0.2},          # dropout: eğitimde rastgele kapatılan nöron oranı
            {"katmanlar": (128, 64, 32), "dropout": 0.2}],
    "lstm": [{"birim": 8, "dropout": 0.0},                    # birim: LSTM katmanının hafıza büyüklüğü
             {"birim": 16, "dropout": 0.2},
             {"birim": 32, "dropout": 0.2}],
}


def bes_ufku_yan_yana_koy(egitim_tablolari):
    """Her ufkun hedefini tek tabloda yan yana koyar: hedef_1 ... hedef_5 (ağ 5 çıkışı birden öğrenir)."""
    tablo = egitim_tablolari[1].drop(columns=["hedef", "gercek", "hedef_ay"]).copy()
    for ufuk in UFUKLAR:
        tablo[f"hedef_{ufuk}"] = egitim_tablolari[ufuk]["hedef"].to_numpy()
    return tablo


def lstm_dizilerini_hazirla(aylik_tablo, tablo):
    """Her satır için son 12 ayın log kayıpları (son 3 ay ortalamasına göre). Eksik aylar 0 ve işaretli.
    Döner: [satır sayısı, 12 ay, 2] boyutunda dizi (değer, "bu ay var mı" işareti)."""
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    diziler = np.zeros((len(tablo), LSTM_AY_SAYISI, 2), dtype="float32")
    for satir_no, (seri, ay, son3_ortalama) in enumerate(zip(tablo["seri"], tablo["ay"], tablo["son3_ortalama"])):
        son_aylar = genis_tablo[seri].loc[:ay].dropna().to_numpy()[-LSTM_AY_SAYISI:]
        diziler[satir_no, LSTM_AY_SAYISI - len(son_aylar):, 0] = np.log1p(son_aylar) - np.log1p(son3_ortalama)
        diziler[satir_no, LSTM_AY_SAYISI - len(son_aylar):, 1] = 1.0
    return diziler


def kalem_ve_taraf_sutunlari(tablo, kalem_sayisi):
    """Kalem için 0/1 sütunları (her kaleme bir sütun) ve taraf sütunu."""
    kalem_sutunlari = np.eye(kalem_sayisi)[tablo["kalem_kodu"].astype(int)]
    return np.column_stack([kalem_sutunlari, tablo["taraf"]]).astype("float32")


def bilinmeyenleri_atlayan_hata(gercek, tahmin):
    """Ortalama mutlak hata; hedefi henüz bilinmeyen ufuklar (NaN) hesaba katılmaz."""
    bilinen = tf.math.logical_not(tf.math.is_nan(gercek))
    return tf.reduce_mean(tf.abs(tf.boolean_mask(gercek, bilinen) - tf.boolean_mask(tahmin, bilinen)))


def sinir_agi_kur(ag_turu, ayar, girdi_sayisi, kalem_sayisi):
    """MLP ya da LSTM ağını kurar. Çıkış katmanı 5 sayı verir: 1-5 ay sonrası için birer tahmin."""
    if ag_turu == "mlp":
        katman = girdi_katmani = keras.Input((girdi_sayisi,))
        for noron_sayisi in ayar["katmanlar"]:
            # Not: katmanların kurulma sırası rastgele başlangıç ağırlıklarını etkiler (sonuçlar bu sırayla üretildi).
            dropout_katmani = keras.layers.Dropout(ayar["dropout"])
            tam_bagli_katman = keras.layers.Dense(noron_sayisi, activation="relu")
            katman = dropout_katmani(tam_bagli_katman(katman))
        girdiler = girdi_katmani
    else:
        dizi_girdisi = keras.Input((LSTM_AY_SAYISI, 2))
        kalem_taraf_girdisi = keras.Input((kalem_sayisi + 1,))
        katman = keras.layers.LSTM(ayar["birim"], dropout=ayar["dropout"])(dizi_girdisi)       # 12 ayı sırayla okur
        katman = keras.layers.Concatenate()([katman, kalem_taraf_girdisi])                     # kalem/taraf bilgisi eklenir
        katman = keras.layers.Dense(16, activation="relu")(katman)
        girdiler = [dizi_girdisi, kalem_taraf_girdisi]
    model = keras.Model(girdiler, keras.layers.Dense(len(UFUKLAR))(katman))
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss=bilinmeyenleri_atlayan_hata)
    return model


class SinirAgiTahmincisi:
    """Bir sinir ağını (MLP ya da LSTM) verilen tahmin ayında eğitir ve 1-5 ay sonrasını tahmin eder."""

    def __init__(self, ag_turu, ayar, aylik_tablo, egitim_tablolari, tohum=RASTGELELIK_TOHUMU):
        self.ag_turu, self.ayar, self.tohum = ag_turu, ayar, tohum
        self.tablo = bes_ufku_yan_yana_koy(egitim_tablolari)
        self.kalem_sayisi = int(self.tablo["kalem_kodu"].max()) + 1
        self.lstm_dizileri = lstm_dizilerini_hazirla(aylik_tablo, self.tablo) if ag_turu == "lstm" else None

    def girdileri_hazirla(self, satir_numaralari, ortanca=None, olcek=None):
        """Seçilen satırlar için ağın girdisini hazırlar.
        MLP: sayısal girdiler ölçeklenir (ortanca ve ölçek yalnızca eğitim satırlarından hesaplanır).
        LSTM: 12 aylık dizi + kalem/taraf sütunları. Döner: (girdi, ortanca, ölçek)."""
        satirlar = self.tablo.loc[satir_numaralari]
        if self.ag_turu == "lstm":
            return [self.lstm_dizileri[satir_numaralari], kalem_ve_taraf_sutunlari(satirlar, self.kalem_sayisi)], ortanca, olcek
        sayisal = satirlar[[girdi for girdi in GIRDI_SUTUNLARI if girdi not in ("kalem_kodu", "taraf")]].to_numpy("float32")
        if ortanca is None:
            ortanca, olcek = np.nanmedian(sayisal, 0), np.nanstd(sayisal, 0) + 1e-6
        sayisal = (np.where(np.isnan(sayisal), ortanca, sayisal) - ortanca) / olcek
        return np.column_stack([sayisal, kalem_ve_taraf_sutunlari(satirlar, self.kalem_sayisi)]), ortanca, olcek

    def egit_ve_tahmin_et(self, tahmin_ayi, seri_listesi, yalnizca_son_kac_ay=None):
        """tahmin_ayi'na kadar bilinen satırlarla ağı eğitir, seri_listesi için 1-5 ay sonrasını tahmin eder."""
        tablo = self.tablo
        # Her satırın her ufku için hedef ayı tahmin ayında veya önce mi? Değilse o hedef bilinmiyor sayılır.
        hedef_biliniyor = np.column_stack([[str(pd.Period(ay, "M") + ufuk) <= tahmin_ayi for ay in tablo["ay"]]
                                           for ufuk in UFUKLAR])
        hedefler = np.where(hedef_biliniyor, tablo[[f"hedef_{ufuk}" for ufuk in UFUKLAR]].to_numpy(), np.nan).astype("float32")
        # Her serinin ilk 2 ayı atlanır (yeterli geçmiş yok); 1 ay sonrası hedefi bilinen satırlar kullanılır.
        kullanilabilir = (tablo["seri_icindeki_sira"] >= 2) & hedef_biliniyor[:, 0] & ~np.isnan(hedefler[:, 0])
        if yalnizca_son_kac_ay:   # öğrenme eğrisi için: yalnızca son N ayın satırları
            kullanilabilir &= tablo["ay"] > str(pd.Period(tahmin_ayi, "M") - yalnizca_son_kac_ay - 1)
        egitim = np.flatnonzero(kullanilabilir.to_numpy())

        # Erken durdurma için en son 5 ayın satırları ayrılır (tahmin ayından önceki 5 ay); ağ geri kalanıyla eğitilir.
        ayirma_siniri = str(pd.Period(tahmin_ayi, "M") - 6)
        erken_durdurma = egitim[tablo["ay"].to_numpy()[egitim] > ayirma_siniri]
        egitim = egitim[tablo["ay"].to_numpy()[egitim] <= ayirma_siniri]
        tahmin = np.flatnonzero(((tablo["ay"] == tahmin_ayi) & tablo["seri"].isin(seri_listesi)).to_numpy())

        egitim_girdisi, ortanca, olcek = self.girdileri_hazirla(egitim)
        durdurma_girdisi, _, _ = self.girdileri_hazirla(erken_durdurma, ortanca, olcek)
        tahmin_girdisi, _, _ = self.girdileri_hazirla(tahmin, ortanca, olcek)

        keras.utils.set_random_seed(self.tohum)   # aynı tohum = aynı başlangıç ağırlıkları
        girdi_sayisi = None if self.ag_turu == "lstm" else egitim_girdisi.shape[1]
        model = sinir_agi_kur(self.ag_turu, self.ayar, girdi_sayisi, self.kalem_sayisi)
        # En fazla 200 tur; ayrılan 5 ayda hata 15 tur boyunca düzelmezse durur ve en iyi hâline döner.
        durdurucu = keras.callbacks.EarlyStopping(patience=15, restore_best_weights=True)
        model.fit(egitim_girdisi, hedefler[egitim], validation_data=(durdurma_girdisi, hedefler[erken_durdurma]),
                  epochs=200, batch_size=64, verbose=0, callbacks=[durdurucu])
        self.egitim_satiri_sayisi = len(egitim)
        self.parametre_sayisi = model.count_params()
        tahmin_log_oranlari = model.predict(tahmin_girdisi, verbose=0)
        return self.tablo.loc[tahmin, ["seri", "son3_ortalama"]].reset_index(drop=True), tahmin_log_oranlari


def sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, donem, yalnizca_son_kac_ay=None):
    """Ağaç modellerindeki testin aynısı, sinir ağı için. Döner: gecmise_donuk_test ile aynı sütunlar."""
    serinin_ilk_ayi = aylik_tablo.groupby("seri")["ay"].min()
    sonuclar = []
    for tahmin_ayi in donem["tahmin_aylari"]:
        tahmin_edilecek_seriler = [seri for seri, ilk_ay in serinin_ilk_ayi.items()
                                   if (pd.Period(tahmin_ayi, "M") - pd.Period(ilk_ay, "M")).n + 1 >= EN_AZ_GECMIS_AY]
        tahmin_bilgileri, log_oranlar = tahminci.egit_ve_tahmin_et(tahmin_ayi, tahmin_edilecek_seriler, yalnizca_son_kac_ay)
        for sutun_no, ufuk in enumerate(UFUKLAR):
            if str(pd.Period(tahmin_ayi, "M") + ufuk) <= donem["son_hedef_ayi"]:
                adetler = log_orani_adede_cevir(log_oranlar[:, sutun_no], tahmin_bilgileri["son3_ortalama"].to_numpy())
                sonuclar += [(seri, tahmin_ayi, ufuk, adet) for seri, adet in zip(tahmin_bilgileri["seri"], adetler)]
    sonuc_tablosu = pd.DataFrame(sonuclar, columns=["seri", "tahmin_ayi", "ufuk", "tahmin"])
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    sonuc_tablosu["hedef_ay"] = [str(pd.Period(ay, "M") + ufuk) for ay, ufuk in zip(sonuc_tablosu["tahmin_ayi"], sonuc_tablosu["ufuk"])]
    sonuc_tablosu["gercek"] = [genis_tablo[seri].get(ay, np.nan) for ay, seri in zip(sonuc_tablosu["hedef_ay"], sonuc_tablosu["seri"])]
    sonuc_tablosu[["kaynak", "taraf", "kalem"]] = sonuc_tablosu["seri"].str.split(":", expand=True)
    return sonuc_tablosu


def derin_ogrenme_deneyini_calistir():
    """Üç deneyi sırayla yapar ve sonuçları sonuclar/derin/ klasörüne yazar."""
    aylik_tablo = aylik_kayip_tablosunu_oku()
    egitim_tablolari = her_ufuk_icin_egitim_tablosu(aylik_tablo)
    (SONUC_KLASORU / "derin").mkdir(parents=True, exist_ok=True)
    ozet, tohum_sonuclari, ayar_denemeleri = [], [], []
    for ag_turu in ("mlp", "lstm"):
        # 1) Ayar seçimi: her mimari ayar seçimi döneminde denenir
        hatalar = []
        for ayar in SINIR_AGI_IZGARALARI[ag_turu]:
            tahminci = SinirAgiTahmincisi(ag_turu, ayar, aylik_tablo, egitim_tablolari)
            hata = dolar_hatasi_hesapla(sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, AYAR_SECIM_DONEMI))[0]
            hatalar.append(hata)
            ayar_denemeleri.append({"model": ag_turu, "ayar": str(ayar), "parametre": tahminci.parametre_sayisi,
                                    "dogrulama_hatasi": hata})
            print(ag_turu, ayar, f"ayar seçimi hatası %{hata * 100:.1f}", flush=True)
        secilen_ayar = SINIR_AGI_IZGARALARI[ag_turu][int(np.argmin(hatalar))]

        # 2) Test + tohum deneyi: aynı ayar, üç farklı rastgele başlangıç
        for tohum in (RASTGELELIK_TOHUMU, 7, 123):
            tahminci = SinirAgiTahmincisi(ag_turu, secilen_ayar, aylik_tablo, egitim_tablolari, tohum)
            test_sonucu = sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, TEST_DONEMI)
            test_hatasi, ufuk_hatalari = dolar_hatasi_hesapla(test_sonucu)
            tohum_sonuclari.append({"model": ag_turu, "tohum": tohum, "test_dolar_hatasi": test_hatasi})
            if tohum == RASTGELELIK_TOHUMU:
                test_sonucu.assign(model=ag_turu).to_csv(SONUC_KLASORU / "derin" / f"{ag_turu}_test_tahminleri.csv", index=False)
                ozet.append({"model": ag_turu, "secilen_ayar": str(secilen_ayar), "parametre": tahminci.parametre_sayisi,
                             "egitim_satiri": tahminci.egitim_satiri_sayisi, "test_dolar_hatasi": test_hatasi,
                             **{f"ufuk_{ufuk}": hata for ufuk, hata in ufuk_hatalari.items()}})
            print(ag_turu, "tohum", tohum, f"test %{test_hatasi * 100:.1f}", flush=True)
    pd.DataFrame(ayar_denemeleri).to_csv(SONUC_KLASORU / "derin" / "ayar.csv", index=False)
    pd.DataFrame(ozet).to_csv(SONUC_KLASORU / "derin" / "ozet.csv", index=False)
    pd.DataFrame(tohum_sonuclari).to_csv(SONUC_KLASORU / "derin" / "tohum.csv", index=False)

    # 3) Öğrenme eğrisi
    ogrenme_egrisini_cikar(aylik_tablo, egitim_tablolari, ozet)


def ogrenme_egrisini_cikar(aylik_tablo, egitim_tablolari, ozet):
    """Eğitime son 12, 24, 36 ay ya da tüm geçmiş verilince test hatası (hız için 4 tahmin ayında)."""
    agac_ayarlari = (pd.read_csv(SONUC_KLASORU / "model_karsilastirma.csv")
                     .set_index("model")["secilen_ayar"].map(ast.literal_eval))
    donem = {"tahmin_aylari": ["2025-10", "2026-01", "2026-04", "2026-07"], "son_hedef_ayi": TEST_DONEMI["son_hedef_ayi"]}
    satirlar = []
    for son_kac_ay in (12, 24, 36, None):   # None = tüm geçmiş
        for model_adi in ("lgbm", "rf"):
            sonuc = agac_modelini_kisa_gecmisle_test_et(aylik_tablo, egitim_tablolari, model_adi,
                                                        agac_ayarlari[model_adi], donem, son_kac_ay)
            satirlar.append({"model": model_adi, "gecmis_ay": son_kac_ay or "tümü",
                             "test_dolar_hatasi": dolar_hatasi_hesapla(sonuc)[0]})
        for ag_bilgisi in ozet:
            tahminci = SinirAgiTahmincisi(ag_bilgisi["model"], ast.literal_eval(ag_bilgisi["secilen_ayar"]),
                                          aylik_tablo, egitim_tablolari)
            sonuc = sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, donem, son_kac_ay)
            satirlar.append({"model": ag_bilgisi["model"], "gecmis_ay": son_kac_ay or "tümü",
                             "test_dolar_hatasi": dolar_hatasi_hesapla(sonuc)[0]})
        print("öğrenme eğrisi", son_kac_ay, flush=True)
    pd.DataFrame(satirlar).to_csv(SONUC_KLASORU / "derin" / "ogrenme_egrisi.csv", index=False)


def agac_modelini_kisa_gecmisle_test_et(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem, son_kac_ay):
    """Ağaç modelini, eğitimde yalnızca son N ayın satırlarını kullanarak test eder."""
    if not son_kac_ay:
        return gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem)
    parcalar = []
    for tahmin_ayi in donem["tahmin_aylari"]:
        kisaltilmis = {ufuk: tablo[tablo["ay"] > str(pd.Period(tahmin_ayi, "M") - son_kac_ay - 1)]
                       for ufuk, tablo in egitim_tablolari.items()}
        tek_ay_donemi = {"tahmin_aylari": [tahmin_ayi], "son_hedef_ayi": donem["son_hedef_ayi"]}
        parcalar.append(gecmise_donuk_test(aylik_tablo, kisaltilmis, model_adi, ayarlar, tek_ay_donemi))
    return pd.concat(parcalar, ignore_index=True)


if __name__ == "__main__":
    derin_ogrenme_deneyini_calistir()
