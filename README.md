# Savaş verisinden bütçe ihtiyacı: yapay zekâ ile kayıp tahmini

Rusya–Ukrayna savaşının aylık kayıp verisinden 1–5 ay sonrasını tahmin eder, tahmini dolara çevirip Ukrayna'nın bütçe ihtiyacını hesaplar. Bir istatistik yöntemi (ETS), üç makine öğrenmesi modeli (Ridge, Random Forest, LightGBM) ve iki derin öğrenme modeli (MLP, LSTM) aynı koşullarda karşılaştırılır.

> Eğitim amaçlıdır. Rusya'nın kayıpları Ukrayna Genelkurmayı'nın resmî iddialarıdır (abartılı olabilir); Ukrayna'nın kayıpları Oryx'in fotoğrafla doğrulanmış listesidir (alt sınır).

## Çevrimiçi

- Sunum sitesi (GitHub Pages): https://fm2-devs.github.io/savas-butce-ai/
  Sitedeki "Kodu göster" pencereleri ilgili kodu satır satır açıklar, dosya adları bu depodaki dosyaya bağlanır.

## Kurulum

Python 3.12 veya 3.13.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

TensorFlow yalnızca derin öğrenme deneyi için gerekir.

## Çalıştırma sırası

| Komut | Ne yapar | Süre |
|---|---|---|
| `python -m kaynak.veri` | Ham verileri indirir, `veri/islenmis/aylik_panel.csv` üretir (internet gerekir) | ~1 dk |
| `python -m kaynak.degerlendirme` | Her model için hiperparametre seçimi + son 12 ayda test | ~8 dk |
| `python -m kaynak.derin` | MLP ve LSTM: ayar seçimi, test, tohum deneyi, öğrenme eğrisi | ~30 dk |
| `python -m kaynak.tahmin` | Seçilen modelle gelecek 1–5 ay tahmini ve bütçe ihtiyacı | <1 dk |
| `python sunum/olustur.py` | Sunum sitesini `sunum/index.html` olarak üretir | birkaç sn |

İşlenmiş panel ve tüm sonuçlar depoda hazır durur; yalnızca defterlere bakmak için hiçbir komut çalıştırmak gerekmez.

## Jupyter defterleri (adım adım değer analizi)

| Defter | İçerik |
|---|---|
| `defterler/01_veri_kesfi.ipynb` | Seriler, tek bir serinin ay ay incelenmesi, grafikler |
| `defterler/02_ozellikler.ipynb` | 19 girdi ve hedefin tek bir satırda elle hesaplanması |
| `defterler/03_modeller.ipynb` | ETS katsayıları, Ridge katsayıları, RF önemleri, LightGBM'in ilk ağacı |
| `defterler/04_hiperparametre.ipynb` | Denenen tüm ayarlar ve her parametrenin etkisi |
| `defterler/05_karsilastirma.ipynb` | Test sonuçları, dolar hatasının elle hesabı, seri bazında hata |
| `defterler/06_derin_ogrenme.ipynb` | MLP/LSTM, parametre sayısı, tohum deneyi, öğrenme eğrisi |
| `defterler/07_butce.ipynb` | Gelecek tahmini ve bütçe ihtiyacının hesabı |

## Yöntem kısaca

- **Veri:** 23 seri (Rusya 13, Ukrayna 10), Mart 2022 – Ekim 2026, aylık.
- **Hedef:** h ay sonraki kaybın, son 3 ayın ortalamasına göre log oranı.
- **Test:** Son 12 ayın her biri bir tahmin anı; her anda model o güne kadarki veriyle yeniden eğitilir, 1–5 ay sonrası tahmin edilir.
- **Hiperparametre:** Izgara araması, test aylarından önceki doğrulama döneminde (2024-05 → 2025-10).
- **Ölçü:** Dolar hatası = Σ|tahmin − gerçek| × birim fiyat / Σ gerçek × birim fiyat.
- **Nihai model:** ML modelleri içinde test hatası en düşük olan: LightGBM. Her modelin hiperparametreleri test aylarından önce seçildi.
- **Bütçe:** İhtiyaç = yerine koyma (Ukrayna'nın kayıp değeri) + tehdit karşılığı (Rusya'nın kayıp değeri × eşleştirme payı × κ). κ = Ukrayna / Rusya askerî harcaması (SIPRI 2025).

## Klasör yapısı

```
ayarlar/        birim fiyatlar ve resmî bütçeler (kaynaklarıyla)
veri/islenmis/  aylık kayıp paneli
kaynak/         Python modülleri
  veri.py          ham veriyi indirme, aylık panel
  ozellikler.py    19 girdi ve hedef
  modeller.py      ETS, Ridge, Random Forest, LightGBM ve ızgaraları
  degerlendirme.py geriye dönük test, dolar hatası, hiperparametre seçimi
  derin.py         MLP ve LSTM deneyi (Keras)
  tahmin.py        nihai tahmin
  butce.py         dolar değeri ve bütçe ihtiyacı
defterler/      Jupyter defterleri
sonuclar/       tüm sonuç tabloları (CSV)
sunum/          sunum sitesi ve üretici betik
```

## Kaynaklar

- Ukrayna Genelkurmayı iddiaları: [PetroIvaniuk/2022-ukraine-russia-war-dataset](https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset) (sabit sürüm `470f2f7`)
- Oryx: [leedrake5/russia-ukraine](https://github.com/leedrake5/russia-ukraine) (sabit sürüm `0156a54`)
- Birim fiyatlar: index.minfin.com.ua (Forbes Ukraine birim maliyetleri), personel için Re:Russia
- Askerî harcamalar: SIPRI
