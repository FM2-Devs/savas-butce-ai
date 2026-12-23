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
# Dosyada yazı olarak duran ayarları Python sözlüğüne çevirmek için
import ast
# Ortam ayarlarını değiştirmek için
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")   # TensorFlow'un uzun uyarılarını gizler
# Matematik ve dizi işlemleri için
import numpy as np
# Tablo işlemleri için
import pandas as pd
# TensorFlow: derin öğrenme kütüphanesi
import tensorflow as tf
# Keras: TensorFlow içinde ağ kurmayı kolaylaştıran bölüm
from tensorflow import keras

# Projenin diğer dosyalarından kullanılan sabitler ve fonksiyonlar
from kaynak.degerlendirme import (AYAR_SECIM_DONEMI, EN_AZ_GECMIS_AY, SONUC_KLASORU, TEST_DONEMI, UFUKLAR,
                                  dolar_hatasi_hesapla, gecmise_donuk_test, her_ufuk_icin_egitim_tablosu)
from kaynak.modeller import RASTGELELIK_TOHUMU
from kaynak.ozellikler import GIRDI_SUTUNLARI, log_orani_adede_cevir
from kaynak.veri import aylik_kayip_tablosunu_oku

# TensorFlow'un aynı anda çalıştıracağı iş parçacığı sayısını 2 yap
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
    # 1 ay sonrası tablosunu temel al, hedefle ilgili sütunları çıkar (girdiler bütün ufuklarda aynı)
    tablo = egitim_tablolari[1].drop(columns=["hedef", "gercek", "hedef_ay"]).copy()
    # Her ufkun hedefini sırayla ekle
    for ufuk in UFUKLAR:
        # O ufkun hedef sütununu hedef_1, hedef_2... adıyla yaz
        tablo[f"hedef_{ufuk}"] = egitim_tablolari[ufuk]["hedef"].to_numpy()
    # Beş hedefi yan yana duran tabloyu geri ver
    return tablo


def lstm_dizilerini_hazirla(aylik_tablo, tablo):
    """Her satır için son 12 ayın log kayıpları (son 3 ay ortalamasına göre). Eksik aylar 0 ve işaretli.
    Döner: [satır sayısı, 12 ay, 2] boyutunda dizi (değer, "bu ay var mı" işareti)."""
    # Satırlar ay, sütunlar seri olacak biçime getir
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    # Başta tamamı 0 olan boş dizi: her satır için 12 ay, her ay için 2 sayı
    diziler = np.zeros((len(tablo), LSTM_AY_SAYISI, 2), dtype="float32")
    # Tablonun her satırını sırayla işle
    for satir_no, (seri, ay, son3_ortalama) in enumerate(zip(tablo["seri"], tablo["ay"], tablo["son3_ortalama"])):
        # Serinin bu aya kadarki (bu ay dahil) son 12 değerini al
        son_aylar = genis_tablo[seri].loc[:ay].dropna().to_numpy()[-LSTM_AY_SAYISI:]
        # 1. sayı: kaybın son 3 ay ortalamasına göre log oranı. 12 aydan azsa sona yaslanır, başı 0 kalır
        diziler[satir_no, LSTM_AY_SAYISI - len(son_aylar):, 0] = np.log1p(son_aylar) - np.log1p(son3_ortalama)
        # 2. sayı: 1 = bu ayın verisi var. 0 kalan aylar "veri yok" demektir
        diziler[satir_no, LSTM_AY_SAYISI - len(son_aylar):, 1] = 1.0
    # Hazır dizileri geri ver
    return diziler


def kalem_ve_taraf_sutunlari(tablo, kalem_sayisi):
    """Kalem için 0/1 sütunları (her kaleme bir sütun) ve taraf sütunu."""
    # np.eye: köşegeni 1 olan tablo. Kalem kodu 2 ise 3. sütun 1, diğerleri 0 olur
    kalem_sutunlari = np.eye(kalem_sayisi)[tablo["kalem_kodu"].astype(int)]
    # Kalem sütunlarının yanına taraf sütununu ekle (0 = Rusya, 1 = Ukrayna)
    return np.column_stack([kalem_sutunlari, tablo["taraf"]]).astype("float32")


def bilinmeyenleri_atlayan_hata(gercek, tahmin):
    """Ortalama mutlak hata; hedefi henüz bilinmeyen ufuklar (NaN) hesaba katılmaz."""
    # Hangi hedefler biliniyor? is_nan: boş mu; logical_not: tersini al
    bilinen = tf.math.logical_not(tf.math.is_nan(gercek))
    # Yalnızca bilinenleri seç (boolean_mask), |gerçek - tahmin| hesapla, ortalamasını al
    return tf.reduce_mean(tf.abs(tf.boolean_mask(gercek, bilinen) - tf.boolean_mask(tahmin, bilinen)))


def sinir_agi_kur(ag_turu, ayar, girdi_sayisi, kalem_sayisi):
    """MLP ya da LSTM ağını kurar. Çıkış katmanı 5 sayı verir: 1-5 ay sonrası için birer tahmin."""
    # --- MLP: girdiler art arda nöron katmanlarından geçer ---
    if ag_turu == "mlp":
        # Giriş kapısı: kaç girdi sütunu varsa o kadar sayı alır
        katman = girdi_katmani = keras.Input((girdi_sayisi,))
        # Her katman için bir kez çalışır (ör. 128, sonra 64, sonra 32 nöron)
        for noron_sayisi in ayar["katmanlar"]:
            # Not: katmanların kurulma sırası rastgele başlangıç ağırlıklarını etkiler (sonuçlar bu sırayla üretildi).
            # Dropout: eğitimde nöronların bir kısmını rastgele kapatır, ağın ezberlemesini zorlaştırır
            dropout_katmani = keras.layers.Dropout(ayar["dropout"])
            # Dense: her nöron önceki katmanın hepsine bağlıdır. relu: eksi sonuçları 0 yapar
            tam_bagli_katman = keras.layers.Dense(noron_sayisi, activation="relu")
            # Veriyi önce nöron katmanından, sonra dropout'tan geçir
            katman = dropout_katmani(tam_bagli_katman(katman))
        # MLP'nin tek girdisi var
        girdiler = girdi_katmani
    # --- LSTM: son 12 ayı sırayla okuyan, hafızalı ağ ---
    else:
        # 1. girdi: 12 ay x 2 sayı (değer ve "veri var mı" işareti)
        dizi_girdisi = keras.Input((LSTM_AY_SAYISI, 2))
        # 2. girdi: kalem sütunları + taraf sütunu
        kalem_taraf_girdisi = keras.Input((kalem_sayisi + 1,))
        # birim = hafızadaki sayı adedi. Çıktısı, 12 ayın özetidir
        katman = keras.layers.LSTM(ayar["birim"], dropout=ayar["dropout"])(dizi_girdisi)       # 12 ayı sırayla okur
        # LSTM'in özetiyle kalem/taraf sütunlarını yan yana koy
        katman = keras.layers.Concatenate()([katman, kalem_taraf_girdisi])                     # kalem/taraf bilgisi eklenir
        # Birleşen bilgiyi 16 nöronluk bir katmandan geçir
        katman = keras.layers.Dense(16, activation="relu")(katman)
        # LSTM'in iki girdisi var
        girdiler = [dizi_girdisi, kalem_taraf_girdisi]
    # Son katman 5 nöronlu: her nöron bir ufkun (1-5 ay sonrası) tahminini verir
    model = keras.Model(girdiler, keras.layers.Dense(len(UFUKLAR))(katman))
    # Adam: ağırlıkları ayarlayan yöntem, 1e-3 = 0,001 adım büyüklüğü;  loss: azaltılacak hata
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss=bilinmeyenleri_atlayan_hata)
    # Kurulan (henüz eğitilmemiş) ağı geri ver
    return model


class SinirAgiTahmincisi:
    """Bir sinir ağını (MLP ya da LSTM) verilen tahmin ayında eğitir ve 1-5 ay sonrasını tahmin eder."""

    # Nesne oluşturulurken bir kez çalışır: gereken her şeyi hazırlayıp saklar
    def __init__(self, ag_turu, ayar, aylik_tablo, egitim_tablolari, tohum=RASTGELELIK_TOHUMU):
        # Ağ türünü, ayarını ve rastgelelik tohumunu sakla
        self.ag_turu, self.ayar, self.tohum = ag_turu, ayar, tohum
        # Beş hedefi yan yana duran tabloyu hazırla
        self.tablo = bes_ufku_yan_yana_koy(egitim_tablolari)
        # Kaç farklı kalem var? (kodlar 0'dan başladığı için + 1)
        self.kalem_sayisi = int(self.tablo["kalem_kodu"].max()) + 1
        # LSTM ise 12 aylık dizileri hazırla; MLP'nin buna ihtiyacı yok (None = yok)
        self.lstm_dizileri = lstm_dizilerini_hazirla(aylik_tablo, self.tablo) if ag_turu == "lstm" else None

    def girdileri_hazirla(self, satir_numaralari, ortanca=None, olcek=None):
        """Seçilen satırlar için ağın girdisini hazırlar.
        MLP: sayısal girdiler ölçeklenir (ortanca ve ölçek yalnızca eğitim satırlarından hesaplanır).
        LSTM: 12 aylık dizi + kalem/taraf sütunları. Döner: (girdi, ortanca, ölçek)."""
        # İstenen satırları tablodan al
        satirlar = self.tablo.loc[satir_numaralari]
        # LSTM'in girdisi zaten hazır
        if self.ag_turu == "lstm":
            # 12 aylık diziler ile kalem/taraf sütunlarını geri ver
            return [self.lstm_dizileri[satir_numaralari], kalem_ve_taraf_sutunlari(satirlar, self.kalem_sayisi)], ortanca, olcek
        # MLP: kalem kodu ve taraf dışındaki sayısal girdileri al
        sayisal = satirlar[[girdi for girdi in GIRDI_SUTUNLARI if girdi not in ("kalem_kodu", "taraf")]].to_numpy("float32")
        # Ortanca verilmediyse bunlar eğitim satırlarıdır: ölçeği buradan öğren
        if ortanca is None:
            # Her sütunun ortancası ve standart sapması (1e-6: 0'a bölmeyi önleyen çok küçük sayı)
            ortanca, olcek = np.nanmedian(sayisal, 0), np.nanstd(sayisal, 0) + 1e-6
        # Boşları ortancayla doldur, ortancayı çıkar, ölçeğe böl: bütün girdiler benzer büyüklüğe gelir
        sayisal = (np.where(np.isnan(sayisal), ortanca, sayisal) - ortanca) / olcek
        # Sayısal girdilerin yanına kalem/taraf sütunlarını ekleyip geri ver
        return np.column_stack([sayisal, kalem_ve_taraf_sutunlari(satirlar, self.kalem_sayisi)]), ortanca, olcek

    def egit_ve_tahmin_et(self, tahmin_ayi, seri_listesi, yalnizca_son_kac_ay=None):
        """tahmin_ayi'na kadar bilinen satırlarla ağı eğitir, seri_listesi için 1-5 ay sonrasını tahmin eder."""
        # Kısa yazmak için
        tablo = self.tablo
        # Her satırın her ufku için hedef ayı tahmin ayında veya önce mi? Değilse o hedef bilinmiyor sayılır.
        # Her satır ve ufuk için: satırın ayı + ufuk, tahmin ayını geçmiyorsa True
        hedef_biliniyor = np.column_stack([[str(pd.Period(ay, "M") + ufuk) <= tahmin_ayi for ay in tablo["ay"]]
                                           for ufuk in UFUKLAR])
        # Bilinen hedefleri al, bilinmeyenlerin yerine boş (NaN) koy: ağ geleceği göremez
        hedefler = np.where(hedef_biliniyor, tablo[[f"hedef_{ufuk}" for ufuk in UFUKLAR]].to_numpy(), np.nan).astype("float32")
        # Her serinin ilk 2 ayı atlanır (yeterli geçmiş yok); 1 ay sonrası hedefi bilinen satırlar kullanılır.
        kullanilabilir = (tablo["seri_icindeki_sira"] >= 2) & hedef_biliniyor[:, 0] & ~np.isnan(hedefler[:, 0])
        if yalnizca_son_kac_ay:   # öğrenme eğrisi için: yalnızca son N ayın satırları
            # Belirlenen aydan eski satırları çıkar
            kullanilabilir &= tablo["ay"] > str(pd.Period(tahmin_ayi, "M") - yalnizca_son_kac_ay - 1)
        # Şartları sağlayan satırların numaralarını al
        egitim = np.flatnonzero(kullanilabilir.to_numpy())

        # Erken durdurma için en son 5 ayın satırları ayrılır (tahmin ayından önceki 5 ay); ağ geri kalanıyla eğitilir.
        # Sınır: tahmin ayından 6 ay öncesi
        ayirma_siniri = str(pd.Period(tahmin_ayi, "M") - 6)
        # Sınırdan sonraki aylar: ağın ezberleyip ezberlemediğini kontrol etmek için
        erken_durdurma = egitim[tablo["ay"].to_numpy()[egitim] > ayirma_siniri]
        # Sınıra kadarki aylar: ağın gerçekten öğrendiği satırlar
        egitim = egitim[tablo["ay"].to_numpy()[egitim] <= ayirma_siniri]
        # Tahmin edilecek satırlar: tahmin ayı ve istenen seriler
        tahmin = np.flatnonzero(((tablo["ay"] == tahmin_ayi) & tablo["seri"].isin(seri_listesi)).to_numpy())

        # Eğitim girdisini hazırla; ortanca ve ölçek burada hesaplanır
        egitim_girdisi, ortanca, olcek = self.girdileri_hazirla(egitim)
        # Diğer iki girdiyi eğitimden gelen AYNI ortanca ve ölçekle hazırla (bilgi sızmasın)
        durdurma_girdisi, _, _ = self.girdileri_hazirla(erken_durdurma, ortanca, olcek)
        tahmin_girdisi, _, _ = self.girdileri_hazirla(tahmin, ortanca, olcek)

        keras.utils.set_random_seed(self.tohum)   # aynı tohum = aynı başlangıç ağırlıkları
        # MLP için girdi sütunu sayısı; LSTM'in girdi boyutu sabit olduğu için gerekmez
        girdi_sayisi = None if self.ag_turu == "lstm" else egitim_girdisi.shape[1]
        # Ağı kur
        model = sinir_agi_kur(self.ag_turu, self.ayar, girdi_sayisi, self.kalem_sayisi)
        # En fazla 200 tur; ayrılan 5 ayda hata 15 tur boyunca düzelmezse durur ve en iyi hâline döner.
        # Hata düzelmeyi bırakınca eğitimi durduran kural
        durdurucu = keras.callbacks.EarlyStopping(patience=15, restore_best_weights=True)
        # Ağı eğit: eğitim satırlarından öğren, ayrılan aylarda her tur sonunda kontrol et
        model.fit(egitim_girdisi, hedefler[egitim], validation_data=(durdurma_girdisi, hedefler[erken_durdurma]),
                  # epochs: veriyi baştan sona kaç kez görebileceği;  batch_size: her adımda kaç satıra bakacağı
                  epochs=200, batch_size=64, verbose=0, callbacks=[durdurucu])
        # Kaç satırla eğitildiğini sakla (raporda kullanılır)
        self.egitim_satiri_sayisi = len(egitim)
        # Ağın öğrendiği sayı (ağırlık) adedini sakla
        self.parametre_sayisi = model.count_params()
        # Eğitilmiş ağa tahmin yaptır: her seri için 5 sayı
        tahmin_log_oranlari = model.predict(tahmin_girdisi, verbose=0)
        # Serilerin adını ve son 3 ay ortalamasını tahminlerle birlikte geri ver
        return self.tablo.loc[tahmin, ["seri", "son3_ortalama"]].reset_index(drop=True), tahmin_log_oranlari


def sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, donem, yalnizca_son_kac_ay=None):
    """Ağaç modellerindeki testin aynısı, sinir ağı için. Döner: gecmise_donuk_test ile aynı sütunlar."""
    # Her serinin veride göründüğü ilk ay
    serinin_ilk_ayi = aylik_tablo.groupby("seri")["ay"].min()
    # Bütün tahminleri biriktireceğimiz boş liste
    sonuclar = []
    # Dönemdeki her tahmin ayı için
    for tahmin_ayi in donem["tahmin_aylari"]:
        # En az 24 aylık geçmişi olan serileri seç
        tahmin_edilecek_seriler = [seri for seri, ilk_ay in serinin_ilk_ayi.items()
                                   if (pd.Period(tahmin_ayi, "M") - pd.Period(ilk_ay, "M")).n + 1 >= EN_AZ_GECMIS_AY]
        # Ağı bu aya kadarki veriyle eğit, 1-5 ay sonrasını tahmin et
        tahmin_bilgileri, log_oranlar = tahminci.egit_ve_tahmin_et(tahmin_ayi, tahmin_edilecek_seriler, yalnizca_son_kac_ay)
        # Ağın 5 çıkışını tek tek al (1. sütun = 1 ay sonrası...)
        for sutun_no, ufuk in enumerate(UFUKLAR):
            # Hedef ayı dönemin dışına taşan ufukları atla
            if str(pd.Period(tahmin_ayi, "M") + ufuk) <= donem["son_hedef_ayi"]:
                # Log oranı kayıp adedine çevir
                adetler = log_orani_adede_cevir(log_oranlar[:, sutun_no], tahmin_bilgileri["son3_ortalama"].to_numpy())
                # Bütün serilerin tahminlerini listeye ekle
                sonuclar += [(seri, tahmin_ayi, ufuk, adet) for seri, adet in zip(tahmin_bilgileri["seri"], adetler)]
    # Listeyi tabloya çevir
    sonuc_tablosu = pd.DataFrame(sonuclar, columns=["seri", "tahmin_ayi", "ufuk", "tahmin"])
    # Gerçek değerleri bulmak için geniş tablo
    genis_tablo = aylik_tablo.pivot(index="ay", columns="seri", values="deger")
    # Tahmin edilen ay = tahmin ayı + ufuk
    sonuc_tablosu["hedef_ay"] = [str(pd.Period(ay, "M") + ufuk) for ay, ufuk in zip(sonuc_tablosu["tahmin_ayi"], sonuc_tablosu["ufuk"])]
    # O ayda gerçekleşen kaybı tahminin yanına yaz
    sonuc_tablosu["gercek"] = [genis_tablo[seri].get(ay, np.nan) for ay, seri in zip(sonuc_tablosu["hedef_ay"], sonuc_tablosu["seri"])]
    # Seri adını ":" işaretinden bölüp üç sütun yap
    sonuc_tablosu[["kaynak", "taraf", "kalem"]] = sonuc_tablosu["seri"].str.split(":", expand=True)
    # Tahmin ile gerçeğin yan yana durduğu tabloyu geri ver
    return sonuc_tablosu


def derin_ogrenme_deneyini_calistir():
    """Üç deneyi sırayla yapar ve sonuçları sonuclar/derin/ klasörüne yazar."""
    # Aylık kayıp tablosunu oku
    aylik_tablo = aylik_kayip_tablosunu_oku()
    # 1-5 ay sonrası için eğitim tablolarını kur
    egitim_tablolari = her_ufuk_icin_egitim_tablosu(aylik_tablo)
    # Kayıt klasörü yoksa oluştur
    (SONUC_KLASORU / "derin").mkdir(parents=True, exist_ok=True)
    # Üç deneyin sonuçları için boş listeler
    ozet, tohum_sonuclari, ayar_denemeleri = [], [], []
    # Önce MLP, sonra LSTM
    for ag_turu in ("mlp", "lstm"):
        # 1) Ayar seçimi: her mimari ayar seçimi döneminde denenir
        # Her mimarinin hatasını tutacak liste
        hatalar = []
        # Üç mimariyi sırayla dene
        for ayar in SINIR_AGI_IZGARALARI[ag_turu]:
            # Bu ayarla bir tahminci oluştur
            tahminci = SinirAgiTahmincisi(ag_turu, ayar, aylik_tablo, egitim_tablolari)
            # Ayar seçimi döneminde test et, dolar hatasını al
            hata = dolar_hatasi_hesapla(sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, AYAR_SECIM_DONEMI))[0]
            # Hatayı listeye ekle
            hatalar.append(hata)
            # Denemeyi rapor için kaydet
            ayar_denemeleri.append({"model": ag_turu, "ayar": str(ayar), "parametre": tahminci.parametre_sayisi,
                                    "dogrulama_hatasi": hata})
            # Sonucu ekrana yaz
            print(ag_turu, ayar, f"ayar seçimi hatası %{hata * 100:.1f}", flush=True)
        # En düşük hatayı veren mimariyi seç
        secilen_ayar = SINIR_AGI_IZGARALARI[ag_turu][int(np.argmin(hatalar))]

        # 2) Test + tohum deneyi: aynı ayar, üç farklı rastgele başlangıç
        # Başlangıç ağırlıkları rastgeledir; üç farklı tohumla sonucun ne kadar oynadığına bakılır
        for tohum in (RASTGELELIK_TOHUMU, 7, 123):
            # Seçilen ayar ve bu tohumla yeni bir tahminci oluştur
            tahminci = SinirAgiTahmincisi(ag_turu, secilen_ayar, aylik_tablo, egitim_tablolari, tohum)
            # Test döneminde tahmin yap
            test_sonucu = sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, TEST_DONEMI)
            # Test hatasını hesapla
            test_hatasi, ufuk_hatalari = dolar_hatasi_hesapla(test_sonucu)
            # Bu tohumun sonucunu kaydet
            tohum_sonuclari.append({"model": ag_turu, "tohum": tohum, "test_dolar_hatasi": test_hatasi})
            # Asıl sonuç 42 numaralı tohumunkidir: sitede ve raporda bu kullanılır
            if tohum == RASTGELELIK_TOHUMU:
                # Tahminleri dosyaya kaydet
                test_sonucu.assign(model=ag_turu).to_csv(SONUC_KLASORU / "derin" / f"{ag_turu}_test_tahminleri.csv", index=False)
                # Özet satırını ekle: ayar, parametre sayısı, eğitim satırı sayısı, hatalar
                ozet.append({"model": ag_turu, "secilen_ayar": str(secilen_ayar), "parametre": tahminci.parametre_sayisi,
                             "egitim_satiri": tahminci.egitim_satiri_sayisi, "test_dolar_hatasi": test_hatasi,
                             **{f"ufuk_{ufuk}": hata for ufuk, hata in ufuk_hatalari.items()}})
            # Sonucu ekrana yaz
            print(ag_turu, "tohum", tohum, f"test %{test_hatasi * 100:.1f}", flush=True)
    # Üç sonuç tablosunu dosyalara kaydet
    pd.DataFrame(ayar_denemeleri).to_csv(SONUC_KLASORU / "derin" / "ayar.csv", index=False)
    pd.DataFrame(ozet).to_csv(SONUC_KLASORU / "derin" / "ozet.csv", index=False)
    pd.DataFrame(tohum_sonuclari).to_csv(SONUC_KLASORU / "derin" / "tohum.csv", index=False)

    # 3) Öğrenme eğrisi
    ogrenme_egrisini_cikar(aylik_tablo, egitim_tablolari, ozet)


def ogrenme_egrisini_cikar(aylik_tablo, egitim_tablolari, ozet):
    """Eğitime son 12, 24, 36 ay ya da tüm geçmiş verilince test hatası (hız için 4 tahmin ayında)."""
    # Modellerin daha önce seçilmiş ayarlarını dosyadan oku (burada Random Forest ve LightGBM'inki kullanılır)
    agac_ayarlari = (pd.read_csv(SONUC_KLASORU / "model_karsilastirma.csv")
                     .set_index("model")["secilen_ayar"].map(ast.literal_eval))
    # Test döneminden 4 tahmin ayı seçilir
    donem = {"tahmin_aylari": ["2025-10", "2026-01", "2026-04", "2026-07"], "son_hedef_ayi": TEST_DONEMI["son_hedef_ayi"]}
    # Sonuç satırları için boş liste
    satirlar = []
    # Eğitime verilen geçmişin uzunluğunu değiştir
    for son_kac_ay in (12, 24, 36, None):   # None = tüm geçmiş
        # Önce iki ağaç modelini test et
        for model_adi in ("lgbm", "rf"):
            # Modeli yalnızca son N ayın verisiyle eğitip test et
            sonuc = agac_modelini_kisa_gecmisle_test_et(aylik_tablo, egitim_tablolari, model_adi,
                                                        agac_ayarlari[model_adi], donem, son_kac_ay)
            # Hatasını kaydet
            satirlar.append({"model": model_adi, "gecmis_ay": son_kac_ay or "tümü",
                             "test_dolar_hatasi": dolar_hatasi_hesapla(sonuc)[0]})
        # Sonra iki sinir ağını (MLP ve LSTM) test et
        for ag_bilgisi in ozet:
            # Ağı seçilmiş ayarıyla hazırla
            tahminci = SinirAgiTahmincisi(ag_bilgisi["model"], ast.literal_eval(ag_bilgisi["secilen_ayar"]),
                                          aylik_tablo, egitim_tablolari)
            # Yalnızca son N ayın verisini ver (son 5 ayı erken durdurmaya ayrılır), sonra test et
            sonuc = sinir_agini_gecmise_donuk_test_et(aylik_tablo, tahminci, donem, son_kac_ay)
            # Hatasını kaydet
            satirlar.append({"model": ag_bilgisi["model"], "gecmis_ay": son_kac_ay or "tümü",
                             "test_dolar_hatasi": dolar_hatasi_hesapla(sonuc)[0]})
        # Hangi aşamada olduğumuzu ekrana yaz
        print("öğrenme eğrisi", son_kac_ay, flush=True)
    # Öğrenme eğrisi tablosunu kaydet
    pd.DataFrame(satirlar).to_csv(SONUC_KLASORU / "derin" / "ogrenme_egrisi.csv", index=False)


def agac_modelini_kisa_gecmisle_test_et(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem, son_kac_ay):
    """Ağaç modelini, eğitimde yalnızca son N ayın satırlarını kullanarak test eder."""
    # Sınır verilmediyse bütün geçmişle normal testi yap
    if not son_kac_ay:
        return gecmise_donuk_test(aylik_tablo, egitim_tablolari, model_adi, ayarlar, donem)
    # Her tahmin ayının sonucu için boş liste
    parcalar = []
    # Her tahmin ayı için eğitim tablosu ayrı kısaltılır
    for tahmin_ayi in donem["tahmin_aylari"]:
        # Tahmin ayından N ay öncesinden daha eski satırları çıkar (cevabı bilinmeyenler eğitimde ayrıca elenir)
        kisaltilmis = {ufuk: tablo[tablo["ay"] > str(pd.Period(tahmin_ayi, "M") - son_kac_ay - 1)]
                       for ufuk, tablo in egitim_tablolari.items()}
        # Yalnızca bu tahmin ayını içeren bir dönem tanımla
        tek_ay_donemi = {"tahmin_aylari": [tahmin_ayi], "son_hedef_ayi": donem["son_hedef_ayi"]}
        # Kısaltılmış tabloyla testi yap ve sonucu ekle
        parcalar.append(gecmise_donuk_test(aylik_tablo, kisaltilmis, model_adi, ayarlar, tek_ay_donemi))
    # Bütün ayların sonuçlarını alt alta birleştirip geri ver
    return pd.concat(parcalar, ignore_index=True)


# Bu bölüm yalnızca dosya doğrudan çalıştırılınca çalışır
if __name__ == "__main__":
    derin_ogrenme_deneyini_calistir()
