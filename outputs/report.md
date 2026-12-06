# Savaş Verisiyle Düşman Harcama Tahmini ve Bütçe Optimizasyonu — Rusya–Ukrayna

_Oluşturulma (UTC): 2026-12-06T12:16:17Z · son tam ay: 2026-10 · seriler: 34 · sbai_

## 1. Yönetici özeti

Veri Ekim 2026 sonuna kadar tam aylar içerir (son tam ay: 2026-10); tahminler Kasım 2026 – Mart 2027 dönemini kapsar. Düşman = Rusya (RU), kendi taraf = Ukrayna (UA). Para birimi: milyon USD. Değerler, tahmin edilen kayıp adetlerinin belgelenmiş ortalama birim maliyetlerle çarpımıdır (düşmanın kayıplarını yerine koymak için yapacağı harcamanın bir göstergesi).

**Pencere bazında özet**

| Pencere | Düşman tahmini değer (GS) | En büyük 3 kategori | Kendi ihtiyaç |
|---|---:|---|---:|
| 1 ay | 9.333,8 milyon USD (9,33 milyar USD) | İHA'lar 4.334,6 milyon USD; Araçlar ve yakıt tankerleri 1.983,2 milyon USD; Personel 1.310,9 milyon USD | 4.227,5 milyon USD (4,23 milyar USD) |
| 3 ay | 28.550,2 milyon USD (28,55 milyar USD) | İHA'lar 12.822,2 milyon USD; Araçlar ve yakıt tankerleri 6.315,4 milyon USD; Personel 3.598,9 milyon USD | 12.955,9 milyon USD (12,96 milyar USD) |
| 5 ay | 53.363,2 milyon USD (53,36 milyar USD) | İHA'lar 24.587,7 milyon USD; Araçlar ve yakıt tankerleri 12.140,5 milyon USD; Topçu 6.240,8 milyon USD | 24.151,7 milyon USD (24,15 milyar USD) |

**Kendi ihtiyacın kategori payları**

| Kendi kategori | Pay, 1 ay | Pay, 3 ay | Pay, 5 ay |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | %13,7 | %12,3 | %11,2 |
| Zırhlı/mekanize ve tanksavar | %2,9 | %3,2 | %2,9 |
| Topçu ve roket ateş desteği | %21,9 | %23,5 | %23,8 |
| Hava ve füze savunması | %24,2 | %23,8 | %24,1 |
| İHA, karşı-İHA ve elektronik harp | %35,0 | %34,7 | %35,5 |
| Hava araçları | %2,4 | %2,5 | %2,3 |
| Lojistik ve araçlar | %0,0 | %0,0 | %0,0 |
| Deniz kuvvetleri | %0,0 | %0,1 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | %0,0 | %0,0 | %0,0 |

**Optimal dağılım: 3 ay, bütçe = 0,8 × ihtiyaç = 10.364,8 milyon USD (durum: optimal)**

| Kategori | İhtiyaç | Tahsis | Karşılama |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | 1.593,0 milyon USD | 1.433,7 milyon USD | %90 |
| Zırhlı/mekanize ve tanksavar | 411,0 milyon USD | 164,4 milyon USD | %40 |
| Topçu ve roket ateş desteği | 3.043,2 milyon USD | 2.130,2 milyon USD | %70 |
| Hava ve füze savunması | 3.078,2 milyon USD | 2.457,7 milyon USD | %80 |
| İHA, karşı-İHA ve elektronik harp | 4.493,1 milyon USD | 4.043,8 milyon USD | %90 |
| Hava araçları | 322,3 milyon USD | 128,9 milyon USD | %40 |
| Lojistik ve araçlar | 5,3 milyon USD | 2,1 milyon USD | %40 |
| Deniz kuvvetleri | 10,0 milyon USD | 4,0 milyon USD | %40 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 milyon USD | 0,0 milyon USD | — |

Yorum: GS iddialarına dayalı LightGBM tahminine göre önümüzdeki 3 ayda düşman kayıplarının tahmini değeri 28.550,2 milyon USD (28,55 milyar USD); bunun %44,9 kadarı İHA'lar kaleminden gelir. Aynı dönem için Oryx'in görsel olarak doğrulanmış alt sınırı çok daha düşüktür (570,5 milyon USD). Kendi ihtiyacın %97,5 kadarı tehdit karşılığından (κ = 0,4426 × eşlenmiş düşman değeri), kalanı Oryx'e göre kendi kayıplarımızın ikamesinden oluşur. Bütçe ihtiyacın %80'i olduğunda optimizasyon, kritikliği en yüksek kategorileri İHA, karşı-İHA ve elektronik harp (kritiklik 1,92, karşılama %90), Hava ve füze savunması (kritiklik 1,47, karşılama %80) öne alır; Personel ve kuvvet üretimi için %90 taban korunur (karşılama %90); en düşük karşılama %40 ile Zırhlı/mekanize ve tanksavar, Hava araçları, Lojistik ve araçlar, Deniz kuvvetleri kategorilerindedir. Bütçe kısıtının gölge değeri: 2,94 (ek 1 milyon USD'nin amaç fonksiyonunda sağladığı azalış). Sonuçlar birim maliyet, κ ve tehdit eşlemesi varsayımlarına duyarlıdır ve nedensel bir iddia içermez.

Duyarlılık: ihtiyacın %97,5–%97,8 kadarı tehdit kaynaklıdır (1, 3, 5 ay) ve İHA kalemi, birim maliyeti çok belirsiz olduğu hâlde düşman değerinin (GS) %44,9–%46,4 kadarını oluşturur; bu nedenle bütçenin kategorilere dağılımı esas olarak threat_map, κ ve İHA birim maliyeti varsayımlarını yansıtır.

## 2. Veri kaynakları ve doğrulama

**Ham veri kaynakları (data/raw/MANIFEST.json)**

| Kaynak | Depo | Commit | Commit tarihi | Dosya | Tarih aralığı |
|---|---|---|---|---:|---|
| gs_petroivaniuk | https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset | 470f2f77a4369c0e41120977bf853d931e7b1303 | 2026-11-22T14:18:50+02:00 | 3 | 2022-02-25 – 2026-11-23 |
| oryx_leedrake5 | https://github.com/leedrake5/russia-ukraine | 0156a54741dc097452d2a3037fe05705e3903a85 | 2026-11-23T19:30:01-08:00 | 1.734 | 2022-02-24 – 2026-11-23 |

**Birim maliyetler (config/reference/unit_costs.csv; türetme ve kaynak sütunları referans dosyasından aynen alınmıştır, ondalık ayırıcı noktadır)**

| Kategori | Birim maliyet (milyon USD) | Türetme (dosyadaki özgün metin) | Kaynak |
|---|---:|---|---|
| Tanklar (tank) | 1,5507 | 19364.2 USD m (Tanks, 24.02.2022-24.11.2026) / 12487 (GS cumulative 'tank', dataset record 2026-11-23) | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Zırhlı muharebe araçları (afv) | 0,59767 | 15493.3 USD m (Armored fighting vehicle) / 25923 (GS 'APC') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Topçu (artillery) | 0,8019 | 42228.8 USD m (Cannons) / 52661 (GS 'field artillery') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Çok namlulu roketatarlar (mrl) | 0,90336 | 2073.2 USD m (MLRS) / 2295 (GS 'MRL') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Hava savunma sistemleri (air_defense) | 7,0079 | 12383.0 USD m (Anti-aircraft warfare) / 1767 (GS 'anti-aircraft warfare') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Uçaklar (aircraft) | 18,799 | 8497.1 USD m (Planes) / 452 (GS 'aircraft') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Helikopterler (helicopter) | 10,437 | 3715.6 USD m (Helicopters) / 356 (GS 'helicopter') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| İHA'lar (uav) | 0,089377 | 55128.0 USD m (UAV, operational-tactical level) / 616803 (GS 'drone') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Seyir füzeleri (cruise_missile) | 3 | 15834.0 USD m (Cruise missiles) / 5278 (GS 'cruise missiles') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Deniz unsurları (naval) | 50,595 | 1872.0 USD m (Ships (boats)) / 37 (GS 'naval ship' 35 + 'submarines' 2) | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Araçlar ve yakıt tankerleri (vehicles) | 0,14986 | 26683.5 USD m (Cars and cisterns) / 178062 (GS 'vehicles and fuel tanks') | Multi (index.minfin.com.ua) - Cost of losses of the Russian troops in Ukraine (unit costs per Forbes Ukraine) 2026-11-24 |
| Özel teçhizat (special) | fiyatlanmadı | n/a | No published unit cost found |
| İnsansız kara araçları (ugv) | fiyatlanmadı | n/a | No published unit cost found |
| Personel (personnel) | 0,024286 | (1.65m RUB average regional sign-on bonus by Aug 2026 + 0.40m RUB federal payment) = 2.05m RUB / 84.411 RUB per USD | Re:Russia War Analytics (13.10.2026) citing Janis Kluge; FX derived from Reuters (28.09.2026) 2026-10-13 |

**Kullanılan resmî bütçe satırları (config/reference/official_budgets.csv)**

| Ülke | Dönem | Ölçü | Değer | Birim | Durum | Kaynak |
|---|---|---|---:|---|---|---|
| RUS | 2026 | national_defence | 12.121 | billion RUB | budget_law | SIPRI Insights on Peace and Security 2026/01 (J. Cooper), Tables 6-7 |
| RUS | 2027 | national_defence | 17.100 | billion RUB | draft_2027_29_budget | Meduza citing Reuters: Russia plans record defense spending of 17 trillion rubles in 2027 |
| RUS | 2025 | sipri_milex | 190 | billion USD (current) | sipri_estimate | SIPRI press release, 27 April 2026 |
| UKR | 2025 | sipri_milex | 84,1 | billion USD (current) | sipri_estimate | SIPRI press release, 27 April 2026 |
| UKR | 2026 | defence_security_usd | 97,6 | billion USD | amended_budget | Kyiv Post: Ukraine Approves Record Defense Budget Increase |
| FX | 2026-09-28 | rub_per_usd | 84,411 | RUB per USD | derived | Reuters via Meduza / Kyiv Post: 17.1 trillion RUB = USD 202.58 billion |

Bu çalışmada sentetik, simüle edilmiş veya uydurulmuş veri kullanılmamıştır.

Doğrulama: tüm sayılar iki ham kaynaktan (GS günlük kümülatif iddiaları ve Oryx günlük anlık görüntüleri) veya config/reference altındaki küratörlü referans dosyalarından gelir. T1 testi MANIFEST'teki her dosyanın sha256 özetini ve commit kimliklerini yeniden doğrular; T11 testi kaynak kodu statik olarak tarar ve rastgele sayı üreteçlerinin (NumPy'nin ve Python'un rastgele sayı modülleri) ya da örnek/sahte veri üreten kütüphanelerin (scikit-learn örnek veri kümeleri, sahte veri kütüphaneleri) kullanımını yasaklar. T2–T5 aylık serileri ham dosyalardan, T13 geriye dönük test satırlarını, metrikleri, model karşılaştırma tablosunu ve nihai LightGBM tahminlerini panelden bağımsız olarak yeniden hesaplar. Her adım, tükettiği ara/çıktı dosyalarının (build için MANIFEST.json'un) ve okuduğu yapılandırma/referans dosyalarının (config/default.yaml ve mappings.yaml; plan ve report için ayrıca unit_costs.csv ve official_budgets.csv) sha256 özetlerini kaydeder; bu dosyalardan biri bir adım çalıştıktan sonra değişirse, o adımın çıktılarını kullanan sonraki adım 'stale outputs' hatasıyla durur. T12 bunu monthly_panel.csv ve budget_need.csv'de tek bayt değişikliğiyle ve plan'dan sonra unit_costs.csv ile threat_map değişikliğiyle doğrular; ham dosyaların MANIFEST'e uygunluğunu build adımı ve T1 denetler. Eksik değerler hiçbir zaman doldurulmaz.

## 3. Veri kalitesi

**Seriler (34 seri, 33 uygun; dönem 2022-03 – 2026-10)**

| Seri | Başlangıç | Ay sayısı | Tahmine uygun (≥ 24 ay) | Kırpılan ay |
|---|---|---:|---|---:|
| GS RU – Zırhlı muharebe araçları | 2022-03 | 56 | Evet | 0 |
| GS RU – Hava savunma sistemleri | 2022-03 | 56 | Evet | 0 |
| GS RU – Uçaklar | 2022-03 | 56 | Evet | 0 |
| GS RU – Topçu | 2022-03 | 56 | Evet | 0 |
| GS RU – Seyir füzeleri | 2022-06 | 53 | Evet | 0 |
| GS RU – Helikopterler | 2022-03 | 56 | Evet | 0 |
| GS RU – Çok namlulu roketatarlar | 2022-03 | 56 | Evet | 0 |
| GS RU – Deniz unsurları | 2022-03 | 56 | Evet | 0 |
| GS RU – Personel | 2022-03 | 56 | Evet | 0 |
| GS RU – Özel teçhizat | 2022-04 | 55 | Evet | 0 |
| GS RU – Tanklar | 2022-03 | 56 | Evet | 0 |
| GS RU – İHA'lar | 2022-03 | 56 | Evet | 0 |
| GS RU – İnsansız kara araçları | 2026-06 | 5 | Hayır | 0 |
| GS RU – Araçlar ve yakıt tankerleri | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Zırhlı muharebe araçları | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Hava savunma sistemleri | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Uçaklar | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Topçu | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Helikopterler | 2022-03 | 56 | Evet | 1 |
| Oryx RU – Çok namlulu roketatarlar | 2022-03 | 56 | Evet | 1 |
| Oryx RU – Deniz unsurları | 2022-04 | 55 | Evet | 1 |
| Oryx RU – Özel teçhizat | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Tanklar | 2022-03 | 56 | Evet | 0 |
| Oryx RU – Araçlar ve yakıt tankerleri | 2022-03 | 56 | Evet | 0 |
| Oryx UA – Zırhlı muharebe araçları | 2022-03 | 56 | Evet | 0 |
| Oryx UA – Hava savunma sistemleri | 2022-03 | 56 | Evet | 2 |
| Oryx UA – Uçaklar | 2022-03 | 56 | Evet | 1 |
| Oryx UA – Topçu | 2022-03 | 56 | Evet | 0 |
| Oryx UA – Helikopterler | 2022-04 | 55 | Evet | 4 |
| Oryx UA – Çok namlulu roketatarlar | 2022-04 | 55 | Evet | 2 |
| Oryx UA – Deniz unsurları | 2022-04 | 55 | Evet | 0 |
| Oryx UA – Özel teçhizat | 2022-03 | 56 | Evet | 0 |
| Oryx UA – Tanklar | 2022-03 | 56 | Evet | 0 |
| Oryx UA – Araçlar ve yakıt tankerleri | 2022-03 | 56 | Evet | 1 |

Oryx akış kuralı (rev. 4): bir kategorinin tür listesi değişmediyse günlük akış, kategori toplamının farkıdır. Liste değiştiyse yalnızca iki günde de bulunan listelerin farkı ile doğrulanmış saf yeniden adlandırmaların (eski liste → yeni liste, mappings.oryx_renames) farkı toplanır. Bir tarafın geçerli liste adları kümesi değiştiği günlerde (null'a eşlenen listeler dahil; ör. 2026-05'te keşif İHA'sı ve İKA listelerinin kaldırılması) o tarafın tüm kategorilerinde akış 0'ın altına inemez: bu günlerdeki negatif değerler kayıp değil, kalemlerin kategoriler arasında yeniden sınıflandırılmasıdır. Toplam 72 olay satırı; bunların 27 tanesinde akış 0'a sabitlendi. En büyük artefaktlı örnekler:

| Taraf | Kategori | Tarih | d_sum | d_cont | d_rename | Kullanılan akış | Yeni listeler | Kalkan listeler |
|---|---|---|---:|---:|---:|---:|---|---|
| RU | Araçlar ve yakıt tankerleri | 2026-05-10 | -215 | 0 | 0 | 0 | trucks and similar vehicles | trucks, vehicles, jeeps, and trains |
| RU | Özel teçhizat | 2022-04-03 | -73 | 3 | 0 | 3 | — | anti-tank guided missiles |
| UA | Araçlar ve yakıt tankerleri | 2026-05-04 | -57 | -57 | 0 | 0 | — | — |
| RU | Özel teçhizat | 2022-08-13 | 53 | 0 | 0 | 0 | artillery support vehicles and equipment | — |
| UA | Özel teçhizat | 2022-04-03 | -52 | 0 | 0 | 0 | radars and communications equipment | anti-tank guided missiles\|radars |
| RU | Özel teçhizat | 2022-04-10 | 48 | 7 | 0 | 7 | command posts and communications stations | communications stations |
| RU | Zırhlı muharebe araçları | 2022-04-10 | -29 | -29 | 0 | 0 | — | — |
| RU | Zırhlı muharebe araçları | 2022-08-13 | -28 | -28 | 0 | 0 | — | — |

Seviye kayması (bilgi amaçlı): son 6 ayın ortalaması / bir yıl önceki aynı 6 ayın ortalaması (2026-05..2026-10 ve 2025-05..2025-10). Bu orana göre 2026'da GS İHA serisi 7,79 katına çıkmıştır, GS araç serisi 3,89 katına çıkmıştır; bu yapısal kırılmalar tahmin belirsizliğini büyütür. Oranı > 1,5 olan seriler '↑ güçlü artış', < 0,67 olanlar '↓ güçlü azalış' olarak işaretlenmiştir.

| Seri | Son 6 ay ort. | Önceki yıl ort. | Oran | İşaret |
|---|---:|---:|---:|---|
| GS RU – Zırhlı muharebe araçları | 187,8 | 192,7 | 0,97 |  |
| GS RU – Hava savunma sistemleri | 62,3 | 14,3 | 4,35 | ↑ güçlü artış |
| GS RU – Uçaklar | 2,8 | 9,7 | 0,29 | ↓ güçlü azalış |
| GS RU – Topçu | 1.799,2 | 1.155,3 | 1,56 | ↑ güçlü artış |
| GS RU – Seyir füzeleri | 93,5 | 119,8 | 0,78 |  |
| GS RU – Helikopterler | 0,7 | 1,8 | 0,36 | ↓ güçlü azalış |
| GS RU – Çok namlulu roketatarlar | 81,8 | 25,5 | 3,21 | ↑ güçlü artış |
| GS RU – Deniz unsurları | 0,3 | 0,0 | — |  |
| GS RU – Personel | 42.980,0 | 31.645,0 | 1,36 |  |
| GS RU – Özel teçhizat | 118,7 | 21,0 | 5,65 | ↑ güçlü artış |
| GS RU – Tanklar | 91,5 | 96,5 | 0,95 |  |
| GS RU – İHA'lar | 54.550,2 | 7.006,2 | 7,79 | ↑ güçlü artış |
| GS RU – İnsansız kara araçları | — | — | — |  |
| GS RU – Araçlar ve yakıt tankerleri | 12.645,7 | 3.252,2 | 3,89 | ↑ güçlü artış |
| Oryx RU – Zırhlı muharebe araçları | 23,5 | 111,2 | 0,21 | ↓ güçlü azalış |
| Oryx RU – Hava savunma sistemleri | 6,8 | 6,2 | 1,11 |  |
| Oryx RU – Uçaklar | 3,5 | 4,8 | 0,72 |  |
| Oryx RU – Topçu | 20,7 | 22,7 | 0,91 |  |
| Oryx RU – Helikopterler | 2,2 | 1,8 | 1,18 |  |
| Oryx RU – Çok namlulu roketatarlar | 9,3 | 7,8 | 1,19 |  |
| Oryx RU – Deniz unsurları | 1,3 | 0,0 | — |  |
| Oryx RU – Özel teçhizat | 8,0 | 11,8 | 0,68 |  |
| Oryx RU – Tanklar | 11,0 | 44,5 | 0,25 | ↓ güçlü azalış |
| Oryx RU – Araçlar ve yakıt tankerleri | 51,8 | 58,8 | 0,88 |  |
| Oryx UA – Zırhlı muharebe araçları | 122,7 | 152,2 | 0,81 |  |
| Oryx UA – Hava savunma sistemleri | 0,5 | 2,0 | 0,25 | ↓ güçlü azalış |
| Oryx UA – Uçaklar | 1,0 | 0,8 | 1,20 |  |
| Oryx UA – Topçu | 30,3 | 26,8 | 1,13 |  |
| Oryx UA – Helikopterler | 0,5 | 0,2 | 3,00 | ↑ güçlü artış |
| Oryx UA – Çok namlulu roketatarlar | 3,8 | 1,3 | 2,88 | ↑ güçlü artış |
| Oryx UA – Deniz unsurları | 0,3 | 0,2 | 2,00 | ↑ güçlü artış |
| Oryx UA – Özel teçhizat | 6,7 | 9,7 | 0,69 |  |
| Oryx UA – Tanklar | 8,8 | 26,2 | 0,34 | ↓ güçlü azalış |
| Oryx UA – Araçlar ve yakıt tankerleri | 10,0 | 20,5 | 0,49 | ↓ güçlü azalış |

Kısmi ay sağlama kontrolü (Kasım 2026, ilk 23 gün; yalnızca gösterim — eğitimde veya değerlendirmede kullanılmaz): tempo = gerçekleşen akış / (tahmin(h=1) × 23 / 30).

| Seri | Gerçekleşen (23 gün) | Tahmine göre beklenen | Kasım ilk 23 gün temposu / tahmin |
|---|---:|---:|---:|
| GS RU – Zırhlı muharebe araçları | 303 | 114 | 2,66 |
| GS RU – Hava savunma sistemleri | 37,0 | 39,2 | 0,94 |
| GS RU – Uçaklar | 0,0 | 2,0 | 0,00 |
| GS RU – Topçu | 922 | 933 | 0,99 |
| GS RU – Seyir füzeleri | 138 | 18,6 | 7,42 |
| GS RU – Helikopterler | 0,0 | 0,3 | 0,00 |
| GS RU – Çok namlulu roketatarlar | 48,0 | 56,4 | 0,85 |
| GS RU – Deniz unsurları | 0,0 | 0,0 | 0,00 |
| GS RU – Personel | 49.000 | 41.383 | 1,18 |
| GS RU – Özel teçhizat | 65,0 | 75,1 | 0,87 |
| GS RU – Tanklar | 37,0 | 43,1 | 0,86 |
| GS RU – İHA'lar | 26.142 | 37.182 | 0,70 |
| GS RU – İnsansız kara araçları | 164 | 246 | 0,67 |
| GS RU – Araçlar ve yakıt tankerleri | 9.582 | 10.146 | 0,94 |

## 4. Yöntem

- Aylık panel: GS kümülatif iddialarının ay sonu farkları (düzeltmeler düşülerek) ve Oryx günlük anlık görüntülerinin günlük farklarının aylık toplamı; negatif aylık değerler 0'a kırpılır ve raporlanır.
- Oryx günlük akışı (rev. 4): liste değişmeyen kategorilerde toplam farkı; liste değişen kategorilerde süren listelerin ve doğrulanmış saf yeniden adlandırmaların farkı; tarafın liste kümesinin değiştiği günlerde o tarafın her kategorisinde akış = max(fark, 0) (yeniden sınıflandırma negatif kayıp sayılmaz).
- Karşılaştırılan 3 model: naive (son ayın değeri; en basit kıyas noktası), ets (log1p ölçeğinde sönümlü toplamsal trendli üstel düzeltme; başarısızlıkta son 3 ay ortalaması), lgbm (tüm uygun serilerde eğitilen global LightGBM, her ufuk için ayrı doğrudan model).
- LightGBM özellikleri (yalnızca t ve öncesi veri): log1p gecikmeler 1–6, 3/6/12 aylık ortalamalar, 6 aylık standart sapma, momentum (lag1−lag2, lag1−lag4), 6 aylık ortalamadan sapma, kategori ve grup, GS personel/topçu/İHA dışsal değişkenleri ve eş seri (RU↔UA veya GS↔Oryx-RU). Takvim özellikleri yoktur (rev. 3): az sayıda yıllık döngüde tek seferlik rejim değişimlerini mevsimsellik gibi ezberliyordu. Hedef: log1p(y_{t+h}) − log1p(ma3_t).
- Nihai model: tüm uygun seriler (en az 24 aylık geçmiş) ve tüm ufuklar (h = 1–5) için tek model, LightGBM kullanılır (her ufuk için tüm serilerde ortak eğitilen ayrı bir doğrudan model; başlangıç T = 2026-10, eğitim satırları t + h ≤ T). Geçmişi kısa olan seriler (yalnızca GS RU – İnsansız kara araçları) son 3 ayın ortalamasıyla (ma3) tahmin edilir. Seri bazında model seçimi ve tahmin aralığı yoktur; tahmin tek bir değerdir.
- Model karşılaştırması (geriye dönük test): yalnızca son 12 ay; başlangıçlar T = 2025-10 – 2026-09, ufuklar T + h ≤ 2026-10 olacak şekilde. Her tahmin yalnızca T ve öncesindeki veriyi kullanır; LightGBM her (T, h) için yeniden eğitilir. Üç modelin tümü tüm uygun serilerde çalıştırılır ve MASE ile karşılaştırılır (bölüm 5).
- Pencere toplamları (1, 3, 5 ay): aylık tahminlerin toplamı.
- Bütçe planı: ikame_j = kendi (Oryx UA) kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman değeri_c; κ = UKR / RUS SIPRI 2025 askerî harcaması = 0,442632.
- Optimizasyon: dışbükey parçalı doğrusal açık cezası (bantlar %10/%20/%30/%40, cezalar 1/2/4/8), kritiklik ağırlığı c_j = (1−β) + β·T_j/ort(T), personel tabanı %90, tavan 1,25 × ihtiyaç; scipy linprog (HiGHS).

## 5. Model karşılaştırması

Geriye dönük test yalnızca son 12 ayı kapsar: başlangıç ayları T = 2025-10 – 2026-09; her başlangıçta modeller yalnızca T ve öncesindeki veriyle kurulur ve T + h ≤ 2026-10 olan ufuklar değerlendirilir (seri başına h = 1 için 12, h = 5 için 8 test noktası). Her (seri, ufuk) çifti bir hücredir: 33 seri × 5 ufuk = 165 hücre. Hücre MASE'si, o hücredeki test noktalarının mutlak hatasının, serinin T'ye kadarki ortalama aylık değişimine bölümünün ortalamasıdır (MASE < 1: hata, serinin tipik aylık değişiminden küçük). Bir hücreyi en düşük MASE'li model 'kazanır' (eşitlikte daha basit model).

Nihai tahminde, projenin ana modeli olarak tüm uygun seriler ve tüm ufuklar için LightGBM kullanılır; aşağıdaki tablolar seçim için değil, LightGBM'in basit modellere göre nerede iyi ve nerede zayıf olduğunu göstermek içindir.

**Genel sıralama (ortalama MASE'ye göre; 165 hücre, son 12 ay)**

| Sıra | Model | Ortalama MASE | Medyan MASE | Kazandığı hücre sayısı | Naive'i yenme oranı |
|---:|---|---:|---:|---:|---:|
| 1 | lgbm (LightGBM) | 2,016 | 0,784 | 61 (%37) | %63 |
| 2 | naive (son değer) | 2,162 | 0,846 | 41 (%25) | — |
| 3 | ets (sönümlü trend) | 2,463 | 0,706 | 63 (%38) | %63 |

**Ufka göre en iyi model (ortalama MASE)**

| Ufuk | En iyi model | Ort. MASE | LightGBM ort. MASE (sıra) | Naive ort. MASE | En çok kazanan (hücre) |
|---|---|---:|---:|---:|---|
| h = 1 | lgbm (LightGBM) | 1,010 | 1,010 (1.) | 1,067 | lgbm (LightGBM) (13/33) |
| h = 2 | lgbm (LightGBM) | 1,471 | 1,471 (1.) | 1,488 | ets (sönümlü trend) (17/33) |
| h = 3 | lgbm (LightGBM) | 2,001 | 2,001 (1.) | 2,094 | ets (sönümlü trend) (15/33) |
| h = 4 | lgbm (LightGBM) | 2,506 | 2,506 (1.) | 2,739 | lgbm (LightGBM) (14/33) |
| h = 5 | lgbm (LightGBM) | 3,094 | 3,094 (1.) | 3,422 | lgbm (LightGBM) (17/33) |

**Veri grubuna göre en iyi model (ortalama MASE)**

| Grup | En iyi model | Ort. MASE | LightGBM ort. MASE (sıra) | Naive ort. MASE | En çok kazanan (hücre) |
|---|---|---:|---:|---:|---|
| GS – RU (iddia) | lgbm (LightGBM) | 4,114 | 4,114 (1.) | 4,347 | naive (son değer) (25/65) |
| Oryx – RU | ets (sönümlü trend) | 0,633 | 0,647 (2.) | 0,742 | ets (sönümlü trend) (24/50) |
| Oryx – UA | ets (sönümlü trend) | 0,641 | 0,659 (2.) | 0,742 | ets (sönümlü trend) (21/50) |

Bulgular (yalnızca yukarıdaki sayılardan):

- Ortalama MASE'ye göre en iyi model lgbm (LightGBM) (2,016), medyan MASE'ye göre en iyi model ets (sönümlü trend) (0,706). Tüm modellerde ortalama MASE medyandan yüksektir; yani hata dağılımı sağa çarpıktır ve az sayıda hücredeki büyük hatalar ortalamayı yükseltir.
- LightGBM genel sıralamada 1. sıradadır (ortalama MASE 2,016, medyan 0,784); 165 hücrenin 61 tanesini kazanır ve hücrelerin %63 kadarında naive'den daha düşük MASE'ye sahiptir. En çok hücre kazanan model: ets (sönümlü trend) (63 hücre).
- Ufuklara göre LightGBM, ortalama MASE'de h = 1, 2, 3, 4, 5 için en iyi modeldir.
- Gruplara göre LightGBM'in sırası: GS – RU (iddia) 1., Oryx – RU 2., Oryx – UA 2.; kategori bazında (13 kategori) LightGBM 5 kategoride ortalama MASE'de birinci sıradadır (Zırhlı muharebe araçları, Topçu, Tanklar, İHA'lar, Araçlar ve yakıt tankerleri).
- Basit modeller: naive (son değer) genel sıralamada 2. sıradadır (ortalama MASE 2,162); en zayıf model ets (sönümlü trend) (ortalama MASE 2,463, naive'i hücrelerin yalnızca %63 kadarında yener).

**Parasallaştırılmış GS toplamı (fiyatlı kategorilerin değeri) için geriye dönük test MAPE'si, son 12 ay**

| h | MAPE LightGBM | MAPE naive | Nokta |
|---:|---:|---:|---:|
| 1 | %12,3 | %12,3 | 12 |
| 2 | %18,4 | %20,3 | 11 |
| 3 | %27,7 | %28,8 | 10 |
| 4 | %32,2 | %34,2 | 9 |
| 5 | %34,4 | %39,6 | 8 |

## 6. Düşman harcama tahmini

Birincil kaynak GS iddialarıdır. Birim = LightGBM tahmini (pencere içindeki aylık tahminlerin toplamı); değer = birim × birim maliyet; düşük–yüksek sütunu birim maliyet duyarlılığıdır (×0,5 ve ×1,5). 'Güçlü değişim öngörüsü': tahmin(h=5) / 2026-10 değeri > 1,50 veya < 0,67. Fiyatlanmamış kategoriler para toplamlarına dahil edilmez.

**GS – 1 aylık pencere (Kasım 2026)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 48.498 | 0,089377 | 4.334,6 milyon USD | 2.167,3 – 6.501,9 | 1,36 |  |
| Araçlar ve yakıt tankerleri | 13.234 | 0,14986 | 1.983,2 milyon USD | 991,6 – 2.974,8 | 1,58 | güçlü değişim öngörüsü |
| Personel | 53.978 | 0,024286 | 1.310,9 milyon USD | 655,5 – 1.966,4 | 0,95 |  |
| Topçu | 1.216 | 0,8019 | 975,4 milyon USD | 487,7 – 1.463,2 | 1,46 |  |
| Hava savunma sistemleri | 51,2 | 7,0079 | 358,6 milyon USD | 179,3 – 537,9 | 1,19 |  |
| Zırhlı muharebe araçları | 149 | 0,59767 | 88,9 milyon USD | 44,5 – 133,4 | 1,09 |  |
| Tanklar | 56,2 | 1,5507 | 87,1 milyon USD | 43,6 – 130,7 | 0,90 |  |
| Seyir füzeleri | 24,3 | 3 | 72,8 milyon USD | 36,4 – 109,2 | 2,03 | güçlü değişim öngörüsü |
| Çok namlulu roketatarlar | 73,6 | 0,90336 | 66,4 milyon USD | 33,2 – 99,7 | 1,32 |  |
| Uçaklar | 2,6 | 18,799 | 48,7 milyon USD | 24,3 – 73,0 | 0,20 | güçlü değişim öngörüsü |
| Helikopterler | 0,4 | 10,437 | 4,5 milyon USD | 2,3 – 6,8 | ∞ | güçlü değişim öngörüsü |
| Deniz unsurları | 0,1 | 50,595 | 2,6 milyon USD | 1,3 – 3,9 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 98,0 | — | — | — | 1,50 | güçlü değişim öngörüsü, fiyatlanmadı |
| İnsansız kara araçları | 321 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 9.333,8 milyon USD (9,33 milyar USD) | 4.666,9 – 14.000,8 | — |  |

**GS – 3 aylık pencere (Kasım 2026 – Ocak 2027)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 143.462 | 0,089377 | 12.822,2 milyon USD | 6.411,1 – 19.233,3 | 1,36 |  |
| Araçlar ve yakıt tankerleri | 42.142 | 0,14986 | 6.315,4 milyon USD | 3.157,7 – 9.473,0 | 1,58 | güçlü değişim öngörüsü |
| Personel | 148.186 | 0,024286 | 3.598,9 milyon USD | 1.799,4 – 5.398,3 | 0,95 |  |
| Topçu | 4.158 | 0,8019 | 3.334,4 milyon USD | 1.667,2 – 5.001,6 | 1,46 |  |
| Hava savunma sistemleri | 166 | 7,0079 | 1.164,1 milyon USD | 582,0 – 1.746,1 | 1,19 |  |
| Seyir füzeleri | 111 | 3 | 333,2 milyon USD | 166,6 – 499,8 | 2,03 | güçlü değişim öngörüsü |
| Tanklar | 190 | 1,5507 | 295,0 milyon USD | 147,5 – 442,5 | 0,90 |  |
| Zırhlı muharebe araçları | 474 | 0,59767 | 283,1 milyon USD | 141,6 – 424,7 | 1,09 |  |
| Çok namlulu roketatarlar | 244 | 0,90336 | 220,0 milyon USD | 110,0 – 330,0 | 1,32 |  |
| Uçaklar | 8,1 | 18,799 | 152,9 milyon USD | 76,4 – 229,3 | 0,20 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,4 | 50,595 | 21,3 milyon USD | 10,7 – 32,0 | ∞ | güçlü değişim öngörüsü |
| Helikopterler | 0,9 | 10,437 | 9,7 milyon USD | 4,9 – 14,6 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 322 | — | — | — | 1,50 | güçlü değişim öngörüsü, fiyatlanmadı |
| İnsansız kara araçları | 964 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 28.550,2 milyon USD (28,55 milyar USD) | 14.275,1 – 42.825,4 | — |  |

**GS – 5 aylık pencere (Kasım 2026 – Mart 2027)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 275.101 | 0,089377 | 24.587,7 milyon USD | 12.293,8 – 36.881,5 | 1,36 |  |
| Araçlar ve yakıt tankerleri | 81.012 | 0,14986 | 12.140,5 milyon USD | 6.070,3 – 18.210,8 | 1,58 | güçlü değişim öngörüsü |
| Topçu | 7.783 | 0,8019 | 6.240,8 milyon USD | 3.120,4 – 9.361,2 | 1,46 |  |
| Personel | 252.496 | 0,024286 | 6.132,1 milyon USD | 3.066,1 – 9.198,2 | 0,95 |  |
| Hava savunma sistemleri | 291 | 7,0079 | 2.042,7 milyon USD | 1.021,4 – 3.064,1 | 1,19 |  |
| Seyir füzeleri | 180 | 3 | 539,9 milyon USD | 270,0 – 809,9 | 2,03 | güçlü değişim öngörüsü |
| Zırhlı muharebe araçları | 839 | 0,59767 | 501,6 milyon USD | 250,8 – 752,4 | 1,09 |  |
| Tanklar | 313 | 1,5507 | 484,6 milyon USD | 242,3 – 727,0 | 0,90 |  |
| Çok namlulu roketatarlar | 455 | 0,90336 | 410,6 milyon USD | 205,3 – 615,9 | 1,32 |  |
| Uçaklar | 12,0 | 18,799 | 225,3 milyon USD | 112,7 – 338,0 | 0,20 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,8 | 50,595 | 39,0 milyon USD | 19,5 – 58,6 | ∞ | güçlü değişim öngörüsü |
| Helikopterler | 1,7 | 10,437 | 18,2 milyon USD | 9,1 – 27,3 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 586 | — | — | — | 1,50 | güçlü değişim öngörüsü, fiyatlanmadı |
| İnsansız kara araçları | 1.607 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 53.363,2 milyon USD (53,36 milyar USD) | 26.681,6 – 80.044,9 | — |  |

**Oryx-RU karşılaştırması: tahmini değer (milyon USD); Oryx görsel olarak doğrulanmış alt sınırdır**

| Kategori | GS 1 ay | Oryx 1 ay | GS 3 ay | Oryx 3 ay | GS 5 ay | Oryx 5 ay |
|---|---:|---:|---:|---:|---:|---:|
| Zırhlı muharebe araçları | 88,9 | 9,0 | 283,1 | 25,2 | 501,6 | 40,1 |
| Hava savunma sistemleri | 358,6 | 44,1 | 1.164,1 | 139,9 | 2.042,7 | 252,1 |
| Uçaklar | 48,7 | 60,2 | 152,9 | 177,2 | 225,3 | 290,1 |
| Topçu | 975,4 | 14,1 | 3.334,4 | 40,4 | 6.240,8 | 69,7 |
| Helikopterler | 4,5 | 15,8 | 9,7 | 39,4 | 18,2 | 74,5 |
| Çok namlulu roketatarlar | 66,4 | 4,6 | 220,0 | 15,3 | 410,6 | 26,1 |
| Deniz unsurları | 2,6 | 29,5 | 21,3 | 84,9 | 39,0 | 149,3 |
| Tanklar | 87,1 | 10,2 | 295,0 | 32,1 | 484,6 | 55,7 |
| Araçlar ve yakıt tankerleri | 1.983,2 | 5,5 | 6.315,4 | 16,0 | 12.140,5 | 27,6 |
| TOPLAM (fiyatlı) | 9.333,8 | 193,2 | 28.550,2 | 570,5 | 53.363,2 | 985,3 |

![Şekil 1 – GS düşman tahmini değeri, 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)](figures/fig1_dusman_deger.png)

_Şekil 1 – GS düşman tahmini değeri, 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)_

![Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve LightGBM tahmini (h = 1–5; her ufuk ayrı bir doğrudan model olduğundan tahmin yolu ufuklar arasında sıçrayabilir)](figures/fig2_tahmin_top4.png)

_Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve LightGBM tahmini (h = 1–5; her ufuk ayrı bir doğrudan model olduğundan tahmin yolu ufuklar arasında sıçrayabilir)_

## 7. İhtiyaç bütçesi

İhtiyaç = ikame (kendi kayıplarımızın değeri, Oryx UA) + tehdit karşılığı (κ = 0,442632 × threat_map ile eşlenen düşman değeri, kaynak: GS).

**1 aylık ihtiyaç (milyon USD); toplam = 4.227,5 milyon USD (4,23 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 580,3 | 580,3 | %13,7 |
| Zırhlı/mekanize ve tanksavar | 43,4 | 77,9 | 121,4 | %2,9 |
| Topçu ve roket ateş desteği | 23,8 | 900,1 | 923,9 | %21,9 |
| Hava ve füze savunması | 5,9 | 1.015,1 | 1.021,0 | %24,2 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 1.477,6 | 1.477,6 | %35,0 |
| Hava araçları | 21,3 | 79,4 | 100,7 | %2,4 |
| Lojistik ve araçlar | 1,6 | 0,0 | 1,6 | %0,0 |
| Deniz kuvvetleri | 0,0 | 1,1 | 1,1 | %0,0 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 96,0 | 4.131,5 | 4.227,5 | %100,0 |

**3 aylık ihtiyaç (milyon USD); toplam = 12.955,9 milyon USD (12,96 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 1.593,0 | 1.593,0 | %12,3 |
| Zırhlı/mekanize ve tanksavar | 155,1 | 255,9 | 411,0 | %3,2 |
| Topçu ve roket ateş desteği | 72,2 | 2.971,0 | 3.043,2 | %23,5 |
| Hava ve füze savunması | 21,0 | 3.057,2 | 3.078,2 | %23,8 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 4.493,1 | 4.493,1 | %34,7 |
| Hava araçları | 64,6 | 257,6 | 322,3 | %2,5 |
| Lojistik ve araçlar | 5,3 | 0,0 | 5,3 | %0,0 |
| Deniz kuvvetleri | 0,6 | 9,4 | 10,0 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 318,7 | 12.637,2 | 12.955,9 | %100,0 |

**5 aylık ihtiyaç (milyon USD); toplam = 24.151,7 milyon USD (24,15 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 2.714,3 | 2.714,3 | %11,2 |
| Zırhlı/mekanize ve tanksavar | 257,4 | 436,5 | 694,0 | %2,9 |
| Topçu ve roket ateş desteği | 122,0 | 5.631,0 | 5.753,0 | %23,8 |
| Hava ve füze savunması | 31,7 | 5.788,4 | 5.820,2 | %24,1 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 8.580,6 | 8.580,6 | %35,5 |
| Hava araçları | 109,3 | 452,1 | 561,4 | %2,3 |
| Lojistik ve araçlar | 9,5 | 0,0 | 9,5 | %0,0 |
| Deniz kuvvetleri | 1,5 | 17,3 | 18,8 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 531,5 | 23.620,3 | 24.151,7 | %100,0 |

![Şekil 3 – Pencereye göre ihtiyaç bütçesi](figures/fig3_ihtiyac.png)

_Şekil 3 – Pencereye göre ihtiyaç bütçesi_

**Makullük bağlamı (yalnızca bilgi): RUS 'national defence' bütçesi, kur 84,411 RUB/USD (2026-09-28)**

| Pencere | RUS resmî savunma bütçesi (aylık/12) | Tahmini düşman değeri | Oran | Bütçe durumu |
|---|---:|---:|---:|---|
| 1 ay | 11.966,3 milyon USD | 9.333,8 milyon USD | %78,0 | budget_law |
| 3 ay | 40.814,2 milyon USD | 28.550,2 milyon USD | %70,0 | budget_law, draft_2027_29_budget |
| 5 ay | 74.577,6 milyon USD | 53.363,2 milyon USD | %71,6 | budget_law, draft_2027_29_budget |

**UKR 2026 savunma ve güvenlik bütçesi 97,6 milyar USD (amended_budget); 2027 ayları için 2026 vekil olarak kullanılmıştır**

| Pencere | UKR resmî savunma-güvenlik bütçesi (aylık/12) | Kendi ihtiyaç | Oran | 2026 vekil kullanılan aylar |
|---|---:|---:|---:|---|
| 1 ay | 8.133,3 milyon USD | 4.227,5 milyon USD | %52,0 | — |
| 3 ay | 24.400,0 milyon USD | 12.955,9 milyon USD | %53,1 | 2027-01 |
| 5 ay | 40.666,7 milyon USD | 24.151,7 milyon USD | %59,4 | 2027-01, 2027-02, 2027-03 |

## 8. Verilen bütçeyle optimal dağılım

Doğrusal program: toplam tahsis ≤ bütçe; her kategori için açık, artan cezalı dört banda ayrılır (dışbükey); kritiklik ağırlığı tehdit payına göre artar; ihtiyacın üzerindeki tahsis (en fazla %25) çok küçük bir ödülle (ε) değerlendirilir. Gölge değer, bütçe kısıtının dual değeridir (ek 1 milyon USD'nin amaç fonksiyonundaki azalışı). Bütçe, tabanların toplamından (personel için ihtiyacın %90'ı) küçük olduğunda tabanlar φ = bütçe / taban toplamı oranında küçültülür (durum: tabanlar gevşetildi); bu durumda bütçe kısıtının dual değeri bütçenin marjinal değerini göstermez ve gölge değer tabanlar gevşetildiği için tanımsız olarak verilir (CSV'de boş/NaN).

**3 ay, bütçe = 0,8 × ihtiyaç = 10.364,8 milyon USD — durum: optimal, φ = 1,000, toplam açık 2.591,2 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 2,935**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.593,0 | 1.433,7 | %90,0 | 159,3 | 0,0 | 1,004 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 411,0 | 164,4 | %40,0 | 246,6 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 3.043,2 | 2.130,2 | %70,0 | 913,0 | 0,0 | 1,440 | %0 | aktif |
| Hava ve füze savunması | 3.078,2 | 2.457,7 | %79,8 | 620,5 | 0,0 | 1,468 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.493,1 | 4.043,8 | %90,0 | 449,3 | 0,0 | 1,922 | %0 | aktif |
| Hava araçları | 322,3 | 128,9 | %40,0 | 193,4 | 0,0 | 0,582 | %0 | aktif |
| Lojistik ve araçlar | 5,3 | 2,1 | %40,0 | 3,2 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 10,0 | 4,0 | %40,0 | 6,0 | 0,0 | 0,503 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

**3 ay, bütçe = 1,0 × ihtiyaç = 12.955,9 milyon USD — durum: optimal, φ = 1,000, toplam açık 0,0 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 0,019**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.593,0 | 1.593,0 | %100,0 | 0,0 | 0,0 | 1,004 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 411,0 | 411,0 | %100,0 | 0,0 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 3.043,2 | 3.043,2 | %100,0 | 0,0 | 0,0 | 1,440 | %0 | aktif |
| Hava ve füze savunması | 3.078,2 | 3.078,2 | %100,0 | 0,0 | 0,0 | 1,468 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.493,1 | 4.493,1 | %100,0 | 0,0 | 0,0 | 1,922 | %0 | aktif |
| Hava araçları | 322,3 | 322,3 | %100,0 | 0,0 | 0,0 | 0,582 | %0 | aktif |
| Lojistik ve araçlar | 5,3 | 5,3 | %100,0 | 0,0 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 10,0 | 10,0 | %100,0 | 0,0 | 0,0 | 0,503 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

Kullanıcı bütçesi verilmedi (python -I -m sbai all --budget-usd-m B veya optimize komutuyla eklenebilir).

![Şekil 4 – İhtiyaç ve optimal tahsis (3 ay, bütçe = 0,8 × ihtiyaç)](figures/fig4_dagilim_W3.png)

_Şekil 4 – İhtiyaç ve optimal tahsis (3 ay, bütçe = 0,8 × ihtiyaç)_

![Şekil 5 – Bütçe taraması: bütçe/ihtiyaç oranına göre toplam açık (3 ay)](figures/fig5_tarama_acik.png)

_Şekil 5 – Bütçe taraması: bütçe/ihtiyaç oranına göre toplam açık (3 ay)_

![Şekil 6 – Bütçe taraması: kategori bazında karşılama oranı (3 ay); yatay çizgi = %100](figures/fig6_tarama_karsilama.png)

_Şekil 6 – Bütçe taraması: kategori bazında karşılama oranı (3 ay); yatay çizgi = %100_

**Bütçe taraması tablosu (3 ay; milyon USD)**

| Bütçe / ihtiyaç | Bütçe | Toplam açık | Amaç değeri |
|---:|---:|---:|---:|
| 0,5 | 6.478,0 | 6.478,0 | 25.960,3 |
| 0,6 | 7.773,6 | 5.182,4 | 17.355,4 |
| 0,7 | 9.069,2 | 3.886,8 | 10.099,6 |
| 0,8 | 10.364,8 | 2.591,2 | 5.322,5 |
| 0,9 | 11.660,3 | 1.295,6 | 1.842,9 |
| 1,0 | 12.955,9 | 0,0 | 0,0 |
| 1,1 | 14.251,5 | 0,0 | -24,1 |
| 1,2 | 15.547,1 | 0,0 | -42,9 |
| 1,3 | 16.842,7 | 0,0 | -48,9 |
| 1,4 | 18.138,3 | 0,0 | -48,9 |
| 1,5 | 19.433,9 | 0,0 | -48,9 |

## 9. Varsayımlar ve sınırlılıklar

- GS rakamları Ukrayna Silahlı Kuvvetleri Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır ve muhtemelen abartılıdır.
- Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir; bu nedenle bir alt sınırdır ve kaybın gerçekleştiği tarihi değil belgelenme tarihini yansıtır (toplu güncellemeler aylık akışlarda sıçramalara yol açar).
- Birim maliyetler, Forbes Ukraine temelli toplamlardan (index.minfin.com.ua) türetilmiş ortalama örtük değerlerdir; İHA birim maliyeti özellikle belirsizdir (GS İHA sayıları son 6 ayda bir yıl önceki aynı ayların 7,79 katıdır ve tür karışımı bilinmiyor; gerçek ortalama birim maliyet çok daha düşük olabilir). Kendi kayıplarımıza aynı ortalamalar uygulanmıştır.
- Personel maliyeti yalnızca işe alım (imza) primini kapsar; maaş, ölüm/yaralanma tazminatları dahil değildir.
- threat_map (düşman kategorisi → kendi yetenek alanı eşlemesi) ve κ politika varsayımlarıdır. Eşleme revizyonu (rev. 4b): düşmanın araç kayıpları ('vehicles') %50 'İHA, karşı-İHA ve elektronik harp', %50 'Topçu ve roket ateş desteği' olarak eşlenir (araç hareketinin İHA/elektronik harp ve ateş desteğiyle engellenmesi; önceki sürümde tamamı 'Lojistik ve araçlar' kategorisine gidiyordu). Böylece kendi 'Lojistik ve araçlar' ihtiyacı yalnızca kendi araç kayıplarımızın ikamesinden gelir (5 ay: 9,5 milyon USD).
- Mühimmat, yakıt, maaşlar ve dış yardım modellenmemiştir; özel teçhizat ve insansız kara araçları fiyatlanmamıştır ve para toplamlarına girmez.
- 2026'daki yapısal değişimler geçmişe dayalı modellerin güvenilirliğini azaltır (son 6 ayın bir yıl önceki aynı aylara oranı > 1,5 olan GS serileri: İHA'lar 7,79×, Özel teçhizat 5,65×, Hava savunma sistemleri 4,35×, Araçlar ve yakıt tankerleri 3,89×, Çok namlulu roketatarlar 3,21×, Topçu 1,56×). Tahminler tek bir değerdir (tahmin aralığı verilmez); olası hata büyüklüğü için bölüm 5'teki geriye dönük test hatalarına bakılabilir.
- Oryx yalnızca enkazı fotoğraflanıp tanınan İHA'ları sayar; keşif İHA listesi Mayıs 2026'da kesildi, muharebe İHA sayıları ise neredeyse sıfırdır. Bu nedenle Oryx İHA serileri panelden çıkarılmıştır; kendi İHA ikame ihtiyacı 0'dır ve 'İHA, karşı-İHA ve elektronik harp' bütçesi neredeyse tamamen tehdit tarafından gelir (5 ay: ikame 0,0 milyon USD, tehdit 8.580,6 milyon USD).
- LightGBM tüm seriler için tek model olarak kullanılır; bölüm 5'e göre geriye dönük testte genel sıralamada 1. sıradadır ve bazı ufuk/gruplarda başka modeller daha düşük ortalama MASE vermiştir.
- RUS 2027 savunma bütçesi taslaktır; UKR için 2027 aylarında 2026 bütçesi vekil olarak kullanılmıştır. Resmî bütçe karşılaştırmaları yalnızca makullük bağlamıdır.
- Sonuçlar tahmine dayalı ve korelasyoneldir; hiçbir nedensel iddia içermez.

## 10. Nasıl çalıştırılır

- pip install --break-system-packages -e .
- python -I -m sbai all [--budget-usd-m B] [--window 3] [--latest]
- Adım adım: python -I -m sbai fetch → build → backtest → forecast → plan → optimize --window W --budget-usd-m B → report
- Testler: python -I -m pytest -q
- Çıktılar: outputs/ (CSV, report.html, report.md, figures/, run_summary.json, run.log), data/processed/ (panel ve kalite raporu).

