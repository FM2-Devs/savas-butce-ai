# Savaş Verisiyle Düşman Harcama Tahmini ve Bütçe Optimizasyonu — Rusya–Ukrayna

_Oluşturulma (UTC): 2026-12-06T12:29:53Z · son tam ay: 2026-10 · seriler: 24 · sbai_

## 1. Yönetici özeti

Veri Ekim 2026 sonuna kadar tam aylar içerir (son tam ay: 2026-10); tahminler Kasım 2026 – Mart 2027 dönemini kapsar. Düşman = Rusya (RU), kendi taraf = Ukrayna (UA). Düşman kayıpları yalnızca GS iddialarından, kendi kayıplarımız yalnızca Oryx'in Ukrayna listesinden alınır. Para birimi: milyon USD. Değerler, tahmin edilen kayıp adetlerinin belgelenmiş ortalama birim maliyetlerle çarpımıdır (düşmanın kayıplarını yerine koymak için yapacağı harcamanın bir göstergesi).

**Pencere bazında özet**

| Pencere | Düşman tahmini değer (GS) | En büyük 3 kategori | Kendi ihtiyaç |
|---|---:|---|---:|
| 1 ay | 9.189,6 milyon USD (9,19 milyar USD) | İHA'lar 4.272,2 milyon USD; Araçlar ve yakıt tankerleri 1.845,9 milyon USD; Personel 1.319,1 milyon USD | 4.173,6 milyon USD (4,17 milyar USD) |
| 3 ay | 28.680,0 milyon USD (28,68 milyar USD) | İHA'lar 12.864,7 milyon USD; Araçlar ve yakıt tankerleri 6.189,4 milyon USD; Personel 3.754,9 milyon USD | 13.051,3 milyon USD (13,05 milyar USD) |
| 5 ay | 53.280,3 milyon USD (53,28 milyar USD) | İHA'lar 24.516,5 milyon USD; Araçlar ve yakıt tankerleri 12.027,2 milyon USD; Personel 6.358,0 milyon USD | 24.173,8 milyon USD (24,17 milyar USD) |

**Kendi ihtiyacın kategori payları**

| Kendi kategori | Pay, 1 ay | Pay, 3 ay | Pay, 5 ay |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | %14,0 | %12,7 | %11,6 |
| Zırhlı/mekanize ve tanksavar | %3,0 | %3,3 | %2,9 |
| Topçu ve roket ateş desteği | %22,1 | %23,3 | %23,8 |
| Hava ve füze savunması | %24,2 | %23,8 | %24,1 |
| İHA, karşı-İHA ve elektronik harp | %34,2 | %34,2 | %35,2 |
| Hava araçları | %2,4 | %2,5 | %2,3 |
| Lojistik ve araçlar | %0,0 | %0,0 | %0,0 |
| Deniz kuvvetleri | %0,0 | %0,1 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | %0,0 | %0,0 | %0,0 |

**Optimal dağılım: 3 ay, bütçe = 0,8 × ihtiyaç = 10.441,0 milyon USD (durum: optimal)**

| Kategori | İhtiyaç | Tahsis | Karşılama |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | 1.662,0 milyon USD | 1.495,8 milyon USD | %90 |
| Zırhlı/mekanize ve tanksavar | 432,0 milyon USD | 172,8 milyon USD | %40 |
| Topçu ve roket ateş desteği | 3.041,7 milyon USD | 2.129,2 milyon USD | %70 |
| Hava ve füze savunması | 3.107,3 milyon USD | 2.485,3 milyon USD | %80 |
| İHA, karşı-İHA ve elektronik harp | 4.469,2 milyon USD | 4.022,3 milyon USD | %90 |
| Hava araçları | 326,7 milyon USD | 130,7 milyon USD | %40 |
| Lojistik ve araçlar | 4,4 milyon USD | 1,8 milyon USD | %40 |
| Deniz kuvvetleri | 7,9 milyon USD | 3,2 milyon USD | %40 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 milyon USD | 0,0 milyon USD | — |

Yorum: GS iddialarına dayalı LightGBM tahminine göre önümüzdeki 3 ayda düşman kayıplarının tahmini değeri 28.680,0 milyon USD (28,68 milyar USD); bunun %44,9 kadarı İHA'lar kaleminden gelir. Kendi ihtiyacın %97,3 kadarı tehdit karşılığından (κ = 0,4426 × eşlenmiş düşman değeri), kalanı Oryx'e göre kendi kayıplarımızın ikamesinden oluşur. Bütçe ihtiyacın %80'i olduğunda optimizasyon, kritikliği en yüksek kategorileri İHA, karşı-İHA ve elektronik harp (kritiklik 1,91, karşılama %90), Hava ve füze savunması (kritiklik 1,47, karşılama %80) öne alır; Personel ve kuvvet üretimi için %90 taban korunur (karşılama %90); en düşük karşılama %40 ile Zırhlı/mekanize ve tanksavar, Hava araçları, Lojistik ve araçlar, Deniz kuvvetleri kategorilerindedir. Bütçe kısıtının gölge değeri: 2,95 (ek 1 milyon USD'nin amaç fonksiyonunda sağladığı azalış). Sonuçlar birim maliyet, κ ve tehdit eşlemesi varsayımlarına duyarlıdır ve nedensel bir iddia içermez.

Duyarlılık: ihtiyacın %97,3–%97,6 kadarı tehdit kaynaklıdır (1, 3, 5 ay) ve İHA kalemi, birim maliyeti çok belirsiz olduğu hâlde düşman değerinin (GS) %44,9–%46,5 kadarını oluşturur; bu nedenle bütçenin kategorilere dağılımı esas olarak threat_map, κ ve İHA birim maliyeti varsayımlarını yansıtır.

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

**Seriler (24 seri, 23 uygun; dönem 2022-03 – 2026-10)**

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

Oryx akış kuralı (rev. 4): bir kategorinin tür listesi değişmediyse günlük akış, kategori toplamının farkıdır. Liste değiştiyse yalnızca iki günde de bulunan listelerin farkı ile doğrulanmış saf yeniden adlandırmaların (eski liste → yeni liste, mappings.oryx_renames) farkı toplanır. Bir tarafın geçerli liste adları kümesi değiştiği günlerde (null'a eşlenen listeler dahil; ör. 2026-05'te keşif İHA'sı ve İKA listelerinin kaldırılması) o tarafın tüm kategorilerinde akış 0'ın altına inemez: bu günlerdeki negatif değerler kayıp değil, kalemlerin kategoriler arasında yeniden sınıflandırılmasıdır. Toplam 72 olay satırı; bunların 27 tanesinde akış 0'a sabitlendi. Günlük akışlar ve olaylar ham dosyaların doğrulanması için her iki taraf için de hesaplanır; panele ise yalnızca UA tarafının Oryx serileri girer (rev. 9). En büyük artefaktlı örnekler:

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
| GS RU – Zırhlı muharebe araçları | 303 | 118 | 2,56 |
| GS RU – Hava savunma sistemleri | 37,0 | 36,5 | 1,01 |
| GS RU – Uçaklar | 0,0 | 1,9 | 0,00 |
| GS RU – Topçu | 922 | 995 | 0,93 |
| GS RU – Seyir füzeleri | 138 | 20,5 | 6,74 |
| GS RU – Helikopterler | 0,0 | 0,2 | 0,00 |
| GS RU – Çok namlulu roketatarlar | 48,0 | 60,0 | 0,80 |
| GS RU – Deniz unsurları | 0,0 | 0,0 | — |
| GS RU – Personel | 49.000 | 41.643 | 1,18 |
| GS RU – Özel teçhizat | 65,0 | 73,4 | 0,89 |
| GS RU – Tanklar | 37,0 | 42,7 | 0,87 |
| GS RU – İHA'lar | 26.142 | 36.647 | 0,71 |
| GS RU – İnsansız kara araçları | 164 | 246 | 0,67 |
| GS RU – Araçlar ve yakıt tankerleri | 9.582 | 9.444 | 1,01 |

## 4. Yöntem

- Aylık panel: GS kümülatif iddialarının ay sonu farkları (düzeltmeler düşülerek) ve Oryx günlük anlık görüntülerinin günlük farklarının aylık toplamı; negatif aylık değerler 0'a kırpılır ve raporlanır.
- Oryx günlük akışı (rev. 4): liste değişmeyen kategorilerde toplam farkı; liste değişen kategorilerde süren listelerin ve doğrulanmış saf yeniden adlandırmaların farkı; tarafın liste kümesinin değiştiği günlerde o tarafın her kategorisinde akış = max(fark, 0) (yeniden sınıflandırma negatif kayıp sayılmaz).
- Karşılaştırılan 3 model: naive (son ayın değeri; en basit kıyas noktası), ets (log1p ölçeğinde sönümlü toplamsal trendli üstel düzeltme; başarısızlıkta son 3 ay ortalaması), lgbm (tüm uygun serilerde eğitilen global LightGBM, her ufuk için ayrı doğrudan model).
- LightGBM özellikleri (yalnızca t ve öncesi veri): log1p gecikmeler 1–6, 3/6/12 aylık ortalamalar, 6 aylık standart sapma, momentum (lag1−lag2, lag1−lag4), 6 aylık ortalamadan sapma, kategori ve grup, GS personel/topçu/İHA dışsal değişkenleri ve eş seri (aynı kategoride çatışmanın öbür tarafı: GS RU ↔ Oryx UA; eş seri yoksa boş). Takvim özellikleri yoktur (rev. 3): az sayıda yıllık döngüde tek seferlik rejim değişimlerini mevsimsellik gibi ezberliyordu. Hedef: log1p(y_{t+h}) − log1p(ma3_t).
- Nihai model: tüm uygun seriler (en az 24 aylık geçmiş) ve tüm ufuklar (h = 1–5) için tek model, LightGBM kullanılır (her ufuk için tüm serilerde ortak eğitilen ayrı bir doğrudan model; başlangıç T = 2026-10, eğitim satırları t + h ≤ T). Geçmişi kısa olan seriler (yalnızca GS RU – İnsansız kara araçları) son 3 ayın ortalamasıyla (ma3) tahmin edilir. Seri bazında model seçimi ve tahmin aralığı yoktur; tahmin tek bir değerdir.
- Model karşılaştırması (geriye dönük test): yalnızca son 12 ay; başlangıçlar T = 2025-10 – 2026-09, ufuklar T + h ≤ 2026-10 olacak şekilde. Her tahmin yalnızca T ve öncesindeki veriyi kullanır; LightGBM her (T, h) için yeniden eğitilir. Üç modelin tümü tüm uygun serilerde çalıştırılır ve MASE ile karşılaştırılır (bölüm 5).
- Pencere toplamları (1, 3, 5 ay): aylık tahminlerin toplamı.
- Bütçe planı: ikame_j = kendi (Oryx UA) kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman değeri_c; κ = UKR / RUS SIPRI 2025 askerî harcaması = 0,442632.
- Optimizasyon: dışbükey parçalı doğrusal açık cezası (bantlar %10/%20/%30/%40, cezalar 1/2/4/8), kritiklik ağırlığı c_j = (1−β) + β·T_j/ort(T), personel tabanı %90, tavan 1,25 × ihtiyaç; scipy linprog (HiGHS).

## 5. Model karşılaştırması

Geriye dönük test yalnızca son 12 ayı kapsar: başlangıç ayları T = 2025-10 – 2026-09; her başlangıçta modeller yalnızca T ve öncesindeki veriyle kurulur ve T + h ≤ 2026-10 olan ufuklar değerlendirilir (seri başına h = 1 için 12, h = 5 için 8 test noktası). Her (seri, ufuk) çifti bir hücredir: 23 seri × 5 ufuk = 115 hücre. Hücre MASE'si, o hücredeki test noktalarının mutlak hatasının, serinin T'ye kadarki ortalama aylık değişimine bölümünün ortalamasıdır (MASE < 1: hata, serinin tipik aylık değişiminden küçük). Bir hücreyi en düşük MASE'li model 'kazanır' (eşitlikte daha basit model).

Nihai tahminde, projenin ana modeli olarak tüm uygun seriler ve tüm ufuklar için LightGBM kullanılır; aşağıdaki tablolar seçim için değil, LightGBM'in basit modellere göre nerede iyi ve nerede zayıf olduğunu göstermek içindir.

**Genel sıralama (ortalama MASE'ye göre; 115 hücre, son 12 ay)**

| Sıra | Model | Ortalama MASE | Medyan MASE | Kazandığı hücre sayısı | Naive'i yenme oranı |
|---:|---|---:|---:|---:|---:|
| 1 | lgbm (LightGBM) | 2,624 | 0,942 | 43 (%37) | %59 |
| 2 | naive (son değer) | 2,779 | 0,975 | 34 (%30) | — |
| 3 | ets (sönümlü trend) | 3,259 | 0,815 | 38 (%33) | %59 |

**Ufka göre en iyi model (ortalama MASE)**

| Ufuk | En iyi model | Ort. MASE | LightGBM ort. MASE (sıra) | Naive ort. MASE | En çok kazanan (hücre) |
|---|---|---:|---:|---:|---|
| h = 1 | lgbm (LightGBM) | 1,212 | 1,212 (1.) | 1,224 | naive (son değer) (9/23) |
| h = 2 | naive (son değer) | 1,838 | 1,873 (2.) | 1,838 | lgbm (LightGBM) (9/23) |
| h = 3 | lgbm (LightGBM) | 2,642 | 2,642 (1.) | 2,683 | ets (sönümlü trend) (11/23) |
| h = 4 | lgbm (LightGBM) | 3,260 | 3,260 (1.) | 3,598 | lgbm (LightGBM) (13/23) |
| h = 5 | lgbm (LightGBM) | 4,132 | 4,132 (1.) | 4,554 | lgbm (LightGBM) (10/23) |

**Veri grubuna göre en iyi model (ortalama MASE)**

| Grup | En iyi model | Ort. MASE | LightGBM ort. MASE (sıra) | Naive ort. MASE | En çok kazanan (hücre) |
|---|---|---:|---:|---:|---|
| GS – RU (iddia) | lgbm (LightGBM) | 4,125 | 4,125 (1.) | 4,347 | lgbm (LightGBM), naive (son değer) (24/65) |
| Oryx – UA | ets (sönümlü trend) | 0,641 | 0,673 (2.) | 0,742 | ets (sönümlü trend) (21/50) |

Bulgular (yalnızca yukarıdaki sayılardan):

- Ortalama MASE'ye göre en iyi model lgbm (LightGBM) (2,624), medyan MASE'ye göre en iyi model ets (sönümlü trend) (0,815). Tüm modellerde ortalama MASE medyandan yüksektir; yani hata dağılımı sağa çarpıktır ve az sayıda hücredeki büyük hatalar ortalamayı yükseltir.
- LightGBM genel sıralamada 1. sıradadır (ortalama MASE 2,624, medyan 0,942); 115 hücrenin 43 tanesini kazanır ve hücrelerin %59 kadarında naive'den daha düşük MASE'ye sahiptir. En çok hücre kazanan model: lgbm (LightGBM) (43 hücre).
- Ufuklara göre LightGBM, ortalama MASE'de h = 1, 3, 4, 5 için en iyi modeldir; h = 2 için en iyi model naive (son değer).
- Gruplara göre LightGBM'in sırası: GS – RU (iddia) 1., Oryx – UA 2.; kategori bazında (13 kategori) LightGBM 5 kategoride ortalama MASE'de birinci sıradadır (Topçu, Deniz unsurları, Tanklar, İHA'lar, Araçlar ve yakıt tankerleri).
- Basit modeller: naive (son değer) genel sıralamada 2. sıradadır (ortalama MASE 2,779); en zayıf model ets (sönümlü trend) (ortalama MASE 3,259, naive'i hücrelerin yalnızca %59 kadarında yener).

**Parasallaştırılmış GS toplamı (fiyatlı kategorilerin değeri) için geriye dönük test MAPE'si, son 12 ay**

| h | MAPE LightGBM | MAPE naive | Nokta |
|---:|---:|---:|---:|
| 1 | %13,3 | %12,3 | 12 |
| 2 | %20,2 | %20,3 | 11 |
| 3 | %29,2 | %28,8 | 10 |
| 4 | %33,2 | %34,2 | 9 |
| 5 | %35,6 | %39,6 | 8 |

## 6. Düşman harcama tahmini

Düşman kayıplarının tek kaynağı GS iddialarıdır (Oryx yalnızca kendi kayıplarımız için kullanılır). Birim = LightGBM tahmini (pencere içindeki aylık tahminlerin toplamı); değer = birim × birim maliyet; düşük–yüksek sütunu birim maliyet duyarlılığıdır (×0,5 ve ×1,5). 'Güçlü değişim öngörüsü': tahmin(h=5) / 2026-10 değeri > 1,50 veya < 0,67. Fiyatlanmamış kategoriler para toplamlarına dahil edilmez.

**GS – 1 aylık pencere (Kasım 2026)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 47.800 | 0,089377 | 4.272,2 milyon USD | 2.136,1 – 6.408,3 | 1,41 |  |
| Araçlar ve yakıt tankerleri | 12.318 | 0,14986 | 1.845,9 milyon USD | 923,0 – 2.768,9 | 1,59 | güçlü değişim öngörüsü |
| Personel | 54.317 | 0,024286 | 1.319,1 milyon USD | 659,6 – 1.978,7 | 0,95 |  |
| Topçu | 1.298 | 0,8019 | 1.040,9 milyon USD | 520,4 – 1.561,3 | 1,41 |  |
| Hava savunma sistemleri | 47,6 | 7,0079 | 333,7 milyon USD | 166,9 – 500,6 | 1,21 |  |
| Zırhlı muharebe araçları | 154 | 0,59767 | 92,3 milyon USD | 46,2 – 138,5 | 0,99 |  |
| Tanklar | 55,7 | 1,5507 | 86,4 milyon USD | 43,2 – 129,7 | 0,89 |  |
| Seyir füzeleri | 26,7 | 3 | 80,1 milyon USD | 40,0 – 120,1 | 1,87 | güçlü değişim öngörüsü |
| Çok namlulu roketatarlar | 78,2 | 0,90336 | 70,7 milyon USD | 35,3 – 106,0 | 1,36 |  |
| Uçaklar | 2,4 | 18,799 | 45,6 milyon USD | 22,8 – 68,4 | 0,20 | güçlü değişim öngörüsü |
| Helikopterler | 0,3 | 10,437 | 2,7 milyon USD | 1,4 – 4,1 | ∞ | güçlü değişim öngörüsü |
| Deniz unsurları | 0,0 | 50,595 | 0,0 milyon USD | 0,0 – 0,0 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 95,8 | — | — | — | 1,29 | fiyatlanmadı |
| İnsansız kara araçları | 321 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 9.189,6 milyon USD (9,19 milyar USD) | 4.594,8 – 13.784,5 | — |  |

**GS – 3 aylık pencere (Kasım 2026 – Ocak 2027)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 143.937 | 0,089377 | 12.864,7 milyon USD | 6.432,3 – 19.297,0 | 1,41 |  |
| Araçlar ve yakıt tankerleri | 41.301 | 0,14986 | 6.189,4 milyon USD | 3.094,7 – 9.284,1 | 1,59 | güçlü değişim öngörüsü |
| Personel | 154.612 | 0,024286 | 3.754,9 milyon USD | 1.877,5 – 5.632,4 | 0,95 |  |
| Topçu | 4.182 | 0,8019 | 3.353,5 milyon USD | 1.676,8 – 5.030,3 | 1,41 |  |
| Hava savunma sistemleri | 163 | 7,0079 | 1.139,7 milyon USD | 569,9 – 1.709,6 | 1,21 |  |
| Seyir füzeleri | 127 | 3 | 379,8 milyon USD | 189,9 – 569,7 | 1,87 | güçlü değişim öngörüsü |
| Zırhlı muharebe araçları | 488 | 0,59767 | 291,4 milyon USD | 145,7 – 437,1 | 0,99 |  |
| Tanklar | 186 | 1,5507 | 288,9 milyon USD | 144,4 – 433,3 | 0,89 |  |
| Çok namlulu roketatarlar | 262 | 0,90336 | 236,6 milyon USD | 118,3 – 354,9 | 1,36 |  |
| Uçaklar | 8,3 | 18,799 | 156,0 milyon USD | 78,0 – 233,9 | 0,20 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,4 | 50,595 | 17,9 milyon USD | 9,0 – 26,9 | ∞ | güçlü değişim öngörüsü |
| Helikopterler | 0,7 | 10,437 | 7,3 milyon USD | 3,6 – 10,9 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 325 | — | — | — | 1,29 | fiyatlanmadı |
| İnsansız kara araçları | 964 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 28.680,0 milyon USD (28,68 milyar USD) | 14.340,0 – 43.020,1 | — |  |

**GS – 5 aylık pencere (Kasım 2026 – Mart 2027)**

| Kategori | Birim (adet) | Birim maliyet | Değer | Düşük – yüksek maliyet | Tahmin(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 274.304 | 0,089377 | 24.516,5 milyon USD | 12.258,3 – 36.774,8 | 1,41 |  |
| Araçlar ve yakıt tankerleri | 80.256 | 0,14986 | 12.027,2 milyon USD | 6.013,6 – 18.040,8 | 1,59 | güçlü değişim öngörüsü |
| Personel | 261.799 | 0,024286 | 6.358,0 milyon USD | 3.179,0 – 9.537,1 | 0,95 |  |
| Topçu | 7.757 | 0,8019 | 6.220,6 milyon USD | 3.110,3 – 9.331,0 | 1,41 |  |
| Hava savunma sistemleri | 279 | 7,0079 | 1.955,6 milyon USD | 977,8 – 2.933,4 | 1,21 |  |
| Seyir füzeleri | 193 | 3 | 578,9 milyon USD | 289,4 – 868,3 | 1,87 | güçlü değişim öngörüsü |
| Zırhlı muharebe araçları | 806 | 0,59767 | 481,8 milyon USD | 240,9 – 722,6 | 0,99 |  |
| Tanklar | 298 | 1,5507 | 462,6 milyon USD | 231,3 – 694,0 | 0,89 |  |
| Çok namlulu roketatarlar | 458 | 0,90336 | 413,7 milyon USD | 206,8 – 620,5 | 1,36 |  |
| Uçaklar | 12,0 | 18,799 | 225,7 milyon USD | 112,9 – 338,6 | 0,20 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,6 | 50,595 | 28,3 milyon USD | 14,2 – 42,5 | ∞ | güçlü değişim öngörüsü |
| Helikopterler | 1,1 | 10,437 | 11,3 milyon USD | 5,7 – 17,0 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 571 | — | — | — | 1,29 | fiyatlanmadı |
| İnsansız kara araçları | 1.607 | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 53.280,3 milyon USD (53,28 milyar USD) | 26.640,2 – 79.920,5 | — |  |

![Şekil 1 – GS düşman tahmini değeri, 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)](figures/fig1_dusman_deger.png)

_Şekil 1 – GS düşman tahmini değeri, 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)_

![Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve LightGBM tahmini (h = 1–5; her ufuk ayrı bir doğrudan model olduğundan tahmin yolu ufuklar arasında sıçrayabilir)](figures/fig2_tahmin_top4.png)

_Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve LightGBM tahmini (h = 1–5; her ufuk ayrı bir doğrudan model olduğundan tahmin yolu ufuklar arasında sıçrayabilir)_

## 7. İhtiyaç bütçesi

İhtiyaç = ikame (kendi kayıplarımızın değeri, Oryx UA) + tehdit karşılığı (κ = 0,442632 × threat_map ile eşlenen düşman değeri, kaynak: GS).

**1 aylık ihtiyaç (milyon USD); toplam = 4.173,6 milyon USD (4,17 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 583,9 | 583,9 | %14,0 |
| Zırhlı/mekanize ve tanksavar | 47,7 | 79,1 | 126,8 | %3,0 |
| Topçu ve roket ateş desteği | 23,5 | 900,5 | 924,1 | %22,1 |
| Hava ve füze savunması | 6,7 | 1.002,3 | 1.009,0 | %24,2 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 1.427,9 | 1.427,9 | %34,2 |
| Hava araçları | 26,6 | 73,9 | 100,5 | %2,4 |
| Lojistik ve araçlar | 1,5 | 0,0 | 1,5 | %0,0 |
| Deniz kuvvetleri | 0,0 | 0,0 | 0,0 | %0,0 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 105,9 | 4.067,6 | 4.173,6 | %100,0 |

**3 aylık ihtiyaç (milyon USD); toplam = 13.051,3 milyon USD (13,05 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 1.662,0 | 1.662,0 | %12,7 |
| Zırhlı/mekanize ve tanksavar | 175,2 | 256,8 | 432,0 | %3,3 |
| Topçu ve roket ateş desteği | 82,8 | 2.958,9 | 3.041,7 | %23,3 |
| Hava ve füze savunması | 19,8 | 3.087,5 | 3.107,3 | %23,8 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 4.469,2 | 4.469,2 | %34,2 |
| Hava araçları | 74,5 | 252,2 | 326,7 | %2,5 |
| Lojistik ve araçlar | 4,4 | 0,0 | 4,4 | %0,0 |
| Deniz kuvvetleri | 0,0 | 7,9 | 7,9 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 356,6 | 12.694,7 | 13.051,3 | %100,0 |

**5 aylık ihtiyaç (milyon USD); toplam = 24.173,8 milyon USD (24,17 milyar USD)**

| Kategori | İkame | Tehdit | Toplam | Pay |
|---|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 2.814,3 | 2.814,3 | %11,6 |
| Zırhlı/mekanize ve tanksavar | 290,6 | 418,0 | 708,7 | %2,9 |
| Topçu ve roket ateş desteği | 145,0 | 5.598,4 | 5.743,4 | %23,8 |
| Hava ve füze savunması | 29,6 | 5.787,1 | 5.816,7 | %24,1 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 8.520,5 | 8.520,5 | %35,2 |
| Hava araçları | 116,7 | 432,8 | 549,5 | %2,3 |
| Lojistik ve araçlar | 8,3 | 0,0 | 8,3 | %0,0 |
| Deniz kuvvetleri | 0,0 | 12,5 | 12,5 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 590,2 | 23.583,6 | 24.173,8 | %100,0 |

![Şekil 3 – Pencereye göre ihtiyaç bütçesi](figures/fig3_ihtiyac.png)

_Şekil 3 – Pencereye göre ihtiyaç bütçesi_

**Makullük bağlamı (yalnızca bilgi): RUS 'national defence' bütçesi, kur 84,411 RUB/USD (2026-09-28)**

| Pencere | RUS resmî savunma bütçesi (aylık/12) | Tahmini düşman değeri | Oran | Bütçe durumu |
|---|---:|---:|---:|---|
| 1 ay | 11.966,3 milyon USD | 9.189,6 milyon USD | %76,8 | budget_law |
| 3 ay | 40.814,2 milyon USD | 28.680,0 milyon USD | %70,3 | budget_law, draft_2027_29_budget |
| 5 ay | 74.577,6 milyon USD | 53.280,3 milyon USD | %71,4 | budget_law, draft_2027_29_budget |

**UKR 2026 savunma ve güvenlik bütçesi 97,6 milyar USD (amended_budget); 2027 ayları için 2026 vekil olarak kullanılmıştır**

| Pencere | UKR resmî savunma-güvenlik bütçesi (aylık/12) | Kendi ihtiyaç | Oran | 2026 vekil kullanılan aylar |
|---|---:|---:|---:|---|
| 1 ay | 8.133,3 milyon USD | 4.173,6 milyon USD | %51,3 | — |
| 3 ay | 24.400,0 milyon USD | 13.051,3 milyon USD | %53,5 | 2027-01 |
| 5 ay | 40.666,7 milyon USD | 24.173,8 milyon USD | %59,4 | 2027-01, 2027-02, 2027-03 |

## 8. Verilen bütçeyle optimal dağılım

Doğrusal program: toplam tahsis ≤ bütçe; her kategori için açık, artan cezalı dört banda ayrılır (dışbükey); kritiklik ağırlığı tehdit payına göre artar; ihtiyacın üzerindeki tahsis (en fazla %25) çok küçük bir ödülle (ε) değerlendirilir. Gölge değer, bütçe kısıtının dual değeridir (ek 1 milyon USD'nin amaç fonksiyonundaki azalışı). Bütçe, tabanların toplamından (personel için ihtiyacın %90'ı) küçük olduğunda tabanlar φ = bütçe / taban toplamı oranında küçültülür (durum: tabanlar gevşetildi); bu durumda bütçe kısıtının dual değeri bütçenin marjinal değerini göstermez ve gölge değer tabanlar gevşetildiği için tanımsız olarak verilir (CSV'de boş/NaN).

**3 ay, bütçe = 0,8 × ihtiyaç = 10.441,0 milyon USD — durum: optimal, φ = 1,000, toplam açık 2.610,3 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 2,946**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.662,0 | 1.495,8 | %90,0 | 166,2 | 0,0 | 1,024 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 432,0 | 172,8 | %40,0 | 259,2 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 3.041,7 | 2.129,2 | %70,0 | 912,5 | 0,0 | 1,432 | %0 | aktif |
| Hava ve füze savunması | 3.107,3 | 2.485,3 | %80,0 | 622,0 | 0,0 | 1,473 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.469,2 | 4.022,3 | %90,0 | 446,9 | 0,0 | 1,908 | %0 | aktif |
| Hava araçları | 326,7 | 130,7 | %40,0 | 196,0 | 0,0 | 0,579 | %0 | aktif |
| Lojistik ve araçlar | 4,4 | 1,8 | %40,0 | 2,6 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 7,9 | 3,2 | %40,0 | 4,8 | 0,0 | 0,502 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

**3 ay, bütçe = 1,0 × ihtiyaç = 13.051,3 milyon USD — durum: optimal, φ = 1,000, toplam açık 0,0 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 0,019**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.662,0 | 1.662,0 | %100,0 | 0,0 | 0,0 | 1,024 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 432,0 | 432,0 | %100,0 | 0,0 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 3.041,7 | 3.041,7 | %100,0 | 0,0 | 0,0 | 1,432 | %0 | aktif |
| Hava ve füze savunması | 3.107,3 | 3.107,3 | %100,0 | 0,0 | 0,0 | 1,473 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.469,2 | 4.469,2 | %100,0 | 0,0 | 0,0 | 1,908 | %0 | aktif |
| Hava araçları | 326,7 | 326,7 | %100,0 | 0,0 | 0,0 | 0,579 | %0 | aktif |
| Lojistik ve araçlar | 4,4 | 4,4 | %100,0 | 0,0 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 7,9 | 7,9 | %100,0 | 0,0 | 0,0 | 0,502 | %0 | aktif |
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
| 0,5 | 6.525,6 | 6.525,6 | 26.069,6 |
| 0,6 | 7.830,8 | 5.220,5 | 17.408,4 |
| 0,7 | 9.135,9 | 3.915,4 | 10.125,5 |
| 0,8 | 10.441,0 | 2.610,3 | 5.334,9 |
| 0,9 | 11.746,2 | 1.305,1 | 1.845,3 |
| 1,0 | 13.051,3 | 0,0 | 0,0 |
| 1,1 | 14.356,4 | 0,0 | -24,1 |
| 1,2 | 15.661,6 | 0,0 | -43,0 |
| 1,3 | 16.966,7 | 0,0 | -49,0 |
| 1,4 | 18.271,8 | 0,0 | -49,0 |
| 1,5 | 19.576,9 | 0,0 | -49,0 |

## 9. Varsayımlar ve sınırlılıklar

- GS rakamları Ukrayna Silahlı Kuvvetleri Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır ve muhtemelen abartılıdır.
- Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir; bu nedenle bir alt sınırdır ve kaybın gerçekleştiği tarihi değil belgelenme tarihini yansıtır (toplu güncellemeler aylık akışlarda sıçramalara yol açar). Oryx burada yalnızca kendi kayıplarımız (UA) için kullanıldığından ikame ihtiyacı da bir alt sınır niteliğindedir; düşman tarafı yalnızca GS'ye dayanır ve bağımsız bir kaynakla karşılaştırılmaz.
- Birim maliyetler, Forbes Ukraine temelli toplamlardan (index.minfin.com.ua) türetilmiş ortalama örtük değerlerdir; İHA birim maliyeti özellikle belirsizdir (GS İHA sayıları son 6 ayda bir yıl önceki aynı ayların 7,79 katıdır ve tür karışımı bilinmiyor; gerçek ortalama birim maliyet çok daha düşük olabilir). Kendi kayıplarımıza aynı ortalamalar uygulanmıştır.
- Personel maliyeti yalnızca işe alım (imza) primini kapsar; maaş, ölüm/yaralanma tazminatları dahil değildir.
- threat_map (düşman kategorisi → kendi yetenek alanı eşlemesi) ve κ politika varsayımlarıdır. Eşleme revizyonu (rev. 4b): düşmanın araç kayıpları ('vehicles') %50 'İHA, karşı-İHA ve elektronik harp', %50 'Topçu ve roket ateş desteği' olarak eşlenir (araç hareketinin İHA/elektronik harp ve ateş desteğiyle engellenmesi; önceki sürümde tamamı 'Lojistik ve araçlar' kategorisine gidiyordu). Böylece kendi 'Lojistik ve araçlar' ihtiyacı yalnızca kendi araç kayıplarımızın ikamesinden gelir (5 ay: 8,3 milyon USD).
- Mühimmat, yakıt, maaşlar ve dış yardım modellenmemiştir; özel teçhizat ve insansız kara araçları fiyatlanmamıştır ve para toplamlarına girmez.
- 2026'daki yapısal değişimler geçmişe dayalı modellerin güvenilirliğini azaltır (son 6 ayın bir yıl önceki aynı aylara oranı > 1,5 olan GS serileri: İHA'lar 7,79×, Özel teçhizat 5,65×, Hava savunma sistemleri 4,35×, Araçlar ve yakıt tankerleri 3,89×, Çok namlulu roketatarlar 3,21×, Topçu 1,56×). Tahminler tek bir değerdir (tahmin aralığı verilmez); olası hata büyüklüğü için bölüm 5'teki geriye dönük test hatalarına bakılabilir.
- Oryx yalnızca enkazı fotoğraflanıp tanınan İHA'ları sayar; keşif İHA listesi Mayıs 2026'da kesildi, muharebe İHA sayıları ise neredeyse sıfırdır. Bu nedenle Oryx İHA serileri panelden çıkarılmıştır; kendi İHA ikame ihtiyacı 0'dır ve 'İHA, karşı-İHA ve elektronik harp' bütçesi neredeyse tamamen tehdit tarafından gelir (5 ay: ikame 0,0 milyon USD, tehdit 8.520,5 milyon USD).
- LightGBM tüm seriler için tek model olarak kullanılır; bölüm 5'e göre geriye dönük testte genel sıralamada 1. sıradadır ve bazı ufuk/gruplarda başka modeller daha düşük ortalama MASE vermiştir.
- RUS 2027 savunma bütçesi taslaktır; UKR için 2027 aylarında 2026 bütçesi vekil olarak kullanılmıştır. Resmî bütçe karşılaştırmaları yalnızca makullük bağlamıdır.
- Sonuçlar tahmine dayalı ve korelasyoneldir; hiçbir nedensel iddia içermez.

## 10. Nasıl çalıştırılır

- pip install --break-system-packages -e .
- python -I -m sbai all [--budget-usd-m B] [--window 3] [--latest]
- Adım adım: python -I -m sbai fetch → build → backtest → forecast → plan → optimize --window W --budget-usd-m B → report
- Testler: python -I -m pytest -q
- Çıktılar: outputs/ (CSV, report.html, report.md, figures/, run_summary.json, run.log), data/processed/ (panel ve kalite raporu).

