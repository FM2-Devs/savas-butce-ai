# Savaş Verisiyle Düşman Harcama Tahmini ve Bütçe Optimizasyonu — Rusya–Ukrayna

_Oluşturulma (UTC): 2026-11-25T13:26:25Z · son tam ay: 2026-10 · seriler: 36 · sbai_

## 1. Yönetici özeti

Veri Ekim 2026 sonuna kadar tam aylar içerir (son tam ay: 2026-10); tahminler Kasım 2026 – Mart 2027 dönemini kapsar. Düşman = Rusya (RU), kendi taraf = Ukrayna (UA). Para birimi: milyon USD. Değerler, tahmin edilen kayıp adetlerinin belgelenmiş ortalama birim maliyetlerle çarpımıdır (düşmanın kayıplarını yerine koymak için yapacağı harcamanın bir göstergesi).

**Pencere bazında özet (P50)**

| Pencere | Düşman tahmini değer (GS, P50) | En büyük 3 kategori | Kendi ihtiyaç (P50) |
|---|---:|---|---:|
| 1 ay | 9.522,6 milyon USD (9,52 milyar USD) | İHA'lar 4.519,4 milyon USD; Araçlar ve yakıt tankerleri 1.965,7 milyon USD; Personel 1.269,5 milyon USD | 4.308,0 milyon USD (4,31 milyar USD) |
| 3 ay | 28.843,6 milyon USD (28,84 milyar USD) | İHA'lar 13.216,8 milyon USD; Araçlar ve yakıt tankerleri 6.136,8 milyon USD; Personel 3.902,1 milyon USD | 13.082,9 milyon USD (13,08 milyar USD) |
| 5 ay | 54.310,4 milyon USD (54,31 milyar USD) | İHA'lar 26.470,9 milyon USD; Araçlar ve yakıt tankerleri 11.843,9 milyon USD; Personel 6.534,7 milyon USD | 24.548,6 milyon USD (24,55 milyar USD) |

**Kendi ihtiyacın kategori payları (P50)**

| Kendi kategori | Pay, 1 ay | Pay, 3 ay | Pay, 5 ay |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | %13,0 | %13,2 | %11,8 |
| Zırhlı/mekanize ve tanksavar | %2,9 | %3,1 | %2,7 |
| Topçu ve roket ateş desteği | %21,3 | %21,6 | %20,6 |
| Hava ve füze savunması | %25,3 | %25,2 | %26,4 |
| İHA, karşı-İHA ve elektronik harp | %35,0 | %34,5 | %36,3 |
| Hava araçları | %2,2 | %2,3 | %2,2 |
| Lojistik ve araçlar | %0,1 | %0,0 | %0,0 |
| Deniz kuvvetleri | %0,2 | %0,1 | %0,1 |
| Özel teçhizat (mühendislik, radar, K2) | %0,0 | %0,0 | %0,0 |

**Optimal dağılım: 3 ay, P50, bütçe = 0,8 × ihtiyaç = 10.466,3 milyon USD (durum: optimal)**

| Kategori | İhtiyaç | Tahsis | Karşılama |
|---|---:|---:|---:|
| Personel ve kuvvet üretimi | 1.727,2 milyon USD | 1.554,5 milyon USD | %90 |
| Zırhlı/mekanize ve tanksavar | 411,2 milyon USD | 164,5 milyon USD | %40 |
| Topçu ve roket ateş desteği | 2.819,8 milyon USD | 1.973,8 milyon USD | %70 |
| Hava ve füze savunması | 3.292,8 milyon USD | 2.581,1 milyon USD | %78 |
| İHA, karşı-İHA ve elektronik harp | 4.519,4 milyon USD | 4.067,4 milyon USD | %90 |
| Hava araçları | 296,1 milyon USD | 118,4 milyon USD | %40 |
| Lojistik ve araçlar | 6,4 milyon USD | 2,6 milyon USD | %40 |
| Deniz kuvvetleri | 10,0 milyon USD | 4,0 milyon USD | %40 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 milyon USD | 0,0 milyon USD | — |

Yorum: GS iddialarına dayalı tahmine göre önümüzdeki 3 ayda düşman kayıplarının tahmini değeri (P50) 28.843,6 milyon USD (28,84 milyar USD); bunun %45,8 kadarı İHA'lar kaleminden gelir. Aynı dönem için Oryx'in görsel olarak doğrulanmış alt sınırı çok daha düşüktür (528,1 milyon USD). Kendi ihtiyacın %97,6 kadarı tehdit karşılığından (κ = 0,4426 × eşlenmiş düşman değeri), kalanı Oryx'e göre kendi kayıplarımızın ikamesinden oluşur. Bütçe ihtiyacın %80'i olduğunda optimizasyon, kritikliği en yüksek kategorileri İHA, karşı-İHA ve elektronik harp (kritiklik 1,92, karşılama %90), Hava ve füze savunması (kritiklik 1,53, karşılama %78) öne alır; Personel ve kuvvet üretimi için %90 taban korunur (karşılama %90); en düşük karşılama %40 ile Zırhlı/mekanize ve tanksavar, Hava araçları, Lojistik ve araçlar, Deniz kuvvetleri kategorilerindedir. Bütçe kısıtının gölge değeri: 3,05 (ek 1 milyon USD'nin amaç fonksiyonunda sağladığı azalış). Sonuçlar birim maliyet, κ ve tehdit eşlemesi varsayımlarına duyarlıdır ve nedensel bir iddia içermez.

Duyarlılık: ihtiyacın %97,4–%97,9 kadarı tehdit kaynaklıdır (1, 3, 5 ay; P50 ve P90) ve İHA kalemi, birim maliyeti çok belirsiz olduğu hâlde düşman değerinin (GS, P50) %45,8–%48,7 kadarını oluşturur; bu nedenle bütçenin kategorilere dağılımı esas olarak threat_map, κ ve İHA birim maliyeti varsayımlarını yansıtır.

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

Doğrulama: tüm sayılar iki ham kaynaktan (GS günlük kümülatif iddiaları ve Oryx günlük anlık görüntüleri) veya config/reference altındaki küratörlü referans dosyalarından gelir. T1 testi MANIFEST'teki her dosyanın sha256 özetini ve commit kimliklerini yeniden doğrular; T11 testi kaynak kodu statik olarak tarar ve rastgele sayı üreteçlerinin (NumPy'nin ve Python'un rastgele sayı modülleri) ya da örnek/sahte veri üreten kütüphanelerin (scikit-learn örnek veri kümeleri, sahte veri kütüphaneleri) kullanımını yasaklar. T2–T5 aylık serileri ham dosyalardan, T13 geriye dönük test satırlarını, metrikleri, model seçimini, üretim kantillerini ve nihai tahminleri panelden bağımsız olarak yeniden hesaplar. Her adım, tükettiği ara/çıktı dosyalarının (build için MANIFEST.json'un) ve okuduğu yapılandırma/referans dosyalarının (config/default.yaml ve mappings.yaml; plan ve report için ayrıca unit_costs.csv ve official_budgets.csv) sha256 özetlerini kaydeder; bu dosyalardan biri bir adım çalıştıktan sonra değişirse, o adımın çıktılarını kullanan sonraki adım 'stale outputs' hatasıyla durur. T12 bunu monthly_panel.csv ve budget_need.csv'de tek bayt değişikliğiyle ve plan'dan sonra unit_costs.csv ile threat_map değişikliğiyle doğrular; ham dosyaların MANIFEST'e uygunluğunu build adımı ve T1 denetler. Eksik değerler hiçbir zaman doldurulmaz.

## 3. Veri kalitesi

**Seriler (36 seri, 35 uygun; dönem 2022-03 – 2026-10)**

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
| Oryx RU – İHA'lar | 2022-12 | 47 | Evet | 0 |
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
| Oryx UA – İHA'lar | 2023-04 | 43 | Evet | 0 |
| Oryx UA – Araçlar ve yakıt tankerleri | 2022-03 | 56 | Evet | 1 |

Oryx akış kuralı (rev. 4): bir kategorinin tür listesi değişmediyse günlük akış, kategori toplamının farkıdır. Liste değiştiyse yalnızca iki günde de bulunan listelerin farkı ile doğrulanmış saf yeniden adlandırmaların (eski liste → yeni liste, mappings.oryx_renames) farkı toplanır. Bir tarafın geçerli liste adları kümesi değiştiği günlerde (null'a eşlenen listeler dahil; ör. 2026-05'te keşif İHA'sı ve İKA listelerinin kaldırılması) o tarafın tüm kategorilerinde akış 0'ın altına inemez: bu günlerdeki negatif değerler kayıp değil, kalemlerin kategoriler arasında yeniden sınıflandırılmasıdır. Toplam 77 olay satırı; bunların 28 tanesinde akış 0'a sabitlendi. En büyük artefaktlı örnekler:

| Taraf | Kategori | Tarih | d_sum | d_cont | d_rename | Kullanılan akış | Yeni listeler | Kalkan listeler |
|---|---|---|---:|---:|---:|---:|---|---|
| RU | Araçlar ve yakıt tankerleri | 2026-05-10 | -215 | 0 | 0 | 0 | trucks and similar vehicles | trucks, vehicles, jeeps, and trains |
| RU | İHA'lar | 2022-11-15 | -144 | 0 | 0 | 0 | unmanned combat aerial vehicles | unmanned aerial vehicles |
| RU | Özel teçhizat | 2022-04-03 | -73 | 3 | 0 | 3 | — | anti-tank guided missiles |
| UA | İHA'lar | 2023-03-27 | -75 | 0 | 0 | 0 | — | unmanned aerial vehicles |
| UA | Araçlar ve yakıt tankerleri | 2026-05-04 | -57 | -57 | 0 | 0 | — | — |
| RU | Özel teçhizat | 2022-08-13 | 53 | 0 | 0 | 0 | artillery support vehicles and equipment | — |
| UA | Özel teçhizat | 2022-04-03 | -52 | 0 | 0 | 0 | radars and communications equipment | anti-tank guided missiles\|radars |
| RU | Özel teçhizat | 2022-04-10 | 48 | 7 | 0 | 7 | command posts and communications stations | communications stations |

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
| Oryx RU – İHA'lar | 0,8 | 0,2 | 5,00 | ↑ güçlü artış |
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
| Oryx UA – İHA'lar | 0,0 | 0,0 | — |  |
| Oryx UA – Araçlar ve yakıt tankerleri | 10,0 | 20,5 | 0,49 | ↓ güçlü azalış |

Seri başlangıç düzeltmeleri: Oryx birleşik İHA listesini keşif (hariç) ve muharebe listelerine böldüğü için (RU 2022-11-15, UA 2023-03-27) oryx:*:uav serilerinin önceki ayları farklı tanıma dayanır ve panelden çıkarılmıştır.

| Seri | Doğal başlangıç | Kullanılan başlangıç | Çıkarılan ay |
|---|---|---|---:|
| Oryx RU – İHA'lar | 2022-04 | 2022-12 | 8 |
| Oryx UA – İHA'lar | 2022-04 | 2023-04 | 12 |

Kısmi ay sağlama kontrolü (Kasım 2026, ilk 23 gün; yalnızca gösterim — eğitimde veya değerlendirmede kullanılmaz): tempo = gerçekleşen akış / (P50(h=1) × 23 / 30).

| Seri | Gerçekleşen (23 gün) | Tahmine göre beklenen | Kasım ilk 23 gün temposu / tahmin |
|---|---:|---:|---:|
| GS RU – Zırhlı muharebe araçları | 303 | 120 | 2,52 |
| GS RU – Hava savunma sistemleri | 37,0 | 36,0 | 1,03 |
| GS RU – Uçaklar | 0,0 | 1,8 | 0,00 |
| GS RU – Topçu | 922 | 935 | 0,99 |
| GS RU – Seyir füzeleri | 138 | 34,5 | 4,00 |
| GS RU – Helikopterler | 0,0 | 0,4 | 0,00 |
| GS RU – Çok namlulu roketatarlar | 48,0 | 56,7 | 0,85 |
| GS RU – Deniz unsurları | 0,0 | 0,3 | 0,00 |
| GS RU – Personel | 49.000 | 40.076 | 1,22 |
| GS RU – Özel teçhizat | 65,0 | 69,0 | 0,94 |
| GS RU – Tanklar | 37,0 | 49,3 | 0,75 |
| GS RU – İHA'lar | 26.142 | 38.767 | 0,67 |
| GS RU – İnsansız kara araçları | 164 | 246 | 0,67 |
| GS RU – Araçlar ve yakıt tankerleri | 9.582 | 10.056 | 0,95 |

## 4. Yöntem

- Aylık panel: GS kümülatif iddialarının ay sonu farkları (düzeltmeler düşülerek) ve Oryx günlük anlık görüntülerinin günlük farklarının aylık toplamı; negatif aylık değerler 0'a kırpılır ve raporlanır.
- Oryx günlük akışı (rev. 4): liste değişmeyen kategorilerde toplam farkı; liste değişen kategorilerde süren listelerin ve doğrulanmış saf yeniden adlandırmaların farkı; tarafın liste kümesinin değiştiği günlerde o tarafın her kategorisinde akış = max(fark, 0) (yeniden sınıflandırma negatif kayıp sayılmaz).
- Aday modeller: naive (son ay), ma3 (son 3 ay ortalaması), snaive12 (12 ay önceki değer), ets (log1p ölçeğinde sönümlü toplamsal trendli üstel düzeltme; başarısızlıkta ma3), lgbm (tüm uygun serilerde eğitilen global LightGBM, her ufuk için ayrı doğrudan model), ens (ets, lgbm ve ma3 ortalaması).
- LightGBM özellikleri (yalnızca t ve öncesi veri): log1p gecikmeler 1–6, 3/6/12 aylık ortalamalar, 6 aylık standart sapma, momentum (lag1−lag2, lag1−lag4), 6 aylık ortalamadan sapma, kategori ve grup, GS personel/topçu/İHA dışsal değişkenleri ve eş seri (RU↔UA veya GS↔Oryx-RU). Takvim özellikleri yoktur (rev. 3): az sayıda yıllık döngüde tek seferlik rejim değişimlerini mevsimsellik gibi ezberliyordu. Hedef: log1p(y_{t+h}) − log1p(ma3_t).
- Kayan başlangıçlı geriye dönük test: başlangıçlar 2024-02 – 2026-09; her (başlangıç, ufuk) için LightGBM yeniden eğitilir; yalnızca başlangıçta en az 24 aylık geçmişi olan uygun seriler değerlendirilir.
- Seçim/test ayrımı (rev. 5): S = 2025-10 olmak üzere hedef ayı ≤ S olan noktalar seçim penceresi, başlangıç ayı ≥ S olan noktalar test penceresidir (hedefler S + h'den başlar). Başlangıcı S'den önce, hedefi S'den sonra olan noktalar her iki pencereden de çıkarılır: model seçimi hedefi ≤ S olan bilgiyi kullandığından bu noktaları test etmek gelecek bilgisi sızıntısı olurdu; bu noktalar yalnızca kalıntı havuzlarında kullanılır. Her (seri, ufuk) için seçim penceresinde en az 6 noktası olan adaylardan en düşük ortalama MASE'li model seçilir (eşitlikte basit model önce); hiçbiri yeterli değilse ens.
- Tahmin aralıkları: log ölçeğinde çevrimiçi kayan pencereli split-conformal. Başlangıç T'de verilen aralık, seçilen modelin hedef ayı ≤ T olan en son 24 kalıntısının %10 ve %90 kantillerini kullanır (en az 8 kalıntı; yoksa aynı grubun havuzu). Test noktaları kendi başlangıçlarında verilen aralıkla değerlendirilir; nihai tahminin başlangıcı T = 2026-10.
- Pencere toplamları (1, 3, 5 ay) ve kategori toplamları P10/P90 için komonoton toplanır (ihtiyatlı).
- Bütçe planı: ikame_j = kendi (Oryx UA) kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman değeri_c; κ = UKR / RUS SIPRI 2025 askerî harcaması = 0,442632.
- Optimizasyon: dışbükey parçalı doğrusal açık cezası (bantlar %10/%20/%30/%40, cezalar 1/2/4/8), kritiklik ağırlığı c_j = (1−β) + β·T_j/ort(T), personel tabanı %90, tavan 1,25 × ihtiyaç; scipy linprog (HiGHS).

## 5. Model başarımı

**Test penceresi (başlangıç ≥ S = 2025-10; hedefler 2025-11 – 2026-10): seri MASE ortalamaları; beceri = 1 − MASE(seçilen)/MASE(naive); kapsama = P10–P90 içinde kalan test noktası payı**

| Grup | h | MASE seçilen | MASE naive | MASE ma3 | Beceri (naive'e göre) | P10–P90 kapsama (hedef %80) | P90 üst kapsama (hedef %90) | Test noktası |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GS – RU (iddia) | 1 | 1,647 | 1,633 | 2,127 | -%0,8 | %70,5 | %80,1 | 156 |
| GS – RU (iddia) | 2 | 2,919 | 2,692 | 3,298 | -%8,4 | %65,7 | %76,9 | 143 |
| GS – RU (iddia) | 3 | 4,332 | 4,165 | 4,734 | -%4,0 | %57,7 | %65,4 | 130 |
| GS – RU (iddia) | 4 | 5,154 | 5,762 | 6,325 | %10,6 | %52,1 | %60,7 | 117 |
| GS – RU (iddia) | 5 | 6,586 | 7,482 | 8,038 | %12,0 | %51,9 | %56,7 | 104 |
| Oryx – RU | 1 | 0,640 | 0,758 | 0,663 | %15,5 | %64,4 | %82,6 | 132 |
| Oryx – RU | 2 | 0,633 | 0,791 | 0,698 | %20,0 | %69,4 | %86,0 | 121 |
| Oryx – RU | 3 | 0,694 | 0,814 | 0,717 | %14,7 | %63,6 | %80,9 | 110 |
| Oryx – RU | 4 | 0,713 | 0,833 | 0,728 | %14,5 | %64,6 | %80,8 | 99 |
| Oryx – RU | 5 | 0,744 | 0,879 | 0,775 | %15,4 | %51,1 | %71,6 | 88 |
| Oryx – UA | 1 | 0,532 | 0,630 | 0,552 | %15,7 | %75,0 | %88,6 | 132 |
| Oryx – UA | 2 | 0,583 | 0,661 | 0,593 | %11,7 | %77,7 | %92,6 | 121 |
| Oryx – UA | 3 | 0,580 | 0,687 | 0,578 | %15,6 | %68,2 | %83,6 | 110 |
| Oryx – UA | 4 | 0,626 | 0,714 | 0,619 | %12,3 | %67,7 | %83,8 | 99 |
| Oryx – UA | 5 | 0,662 | 0,680 | 0,626 | %2,7 | %63,6 | %83,0 | 88 |
| Tümü | 1 | 0,980 | 1,043 | 1,172 | %6,0 | %70,0 | %83,6 | 420 |
| Tümü | 2 | 1,466 | 1,456 | 1,631 | -%0,7 | %70,6 | %84,7 | 385 |
| Tümü | 3 | 2,009 | 2,019 | 2,165 | %0,5 | %62,9 | %76,0 | 350 |
| Tümü | 4 | 2,335 | 2,626 | 2,773 | %11,1 | %61,0 | %74,3 | 315 |
| Tümü | 5 | 2,888 | 3,269 | 3,426 | %11,7 | %55,4 | %69,6 | 280 |

Test penceresi tanımı (rev. 5): S = 2025-10 (son tam ay − 12 ay). Test noktaları, başlangıcı S veya sonrası olan noktalardır (hedefler S + h'den başlar); seçim penceresi hedefi ≤ S olan noktalardır; başlangıcı S'den önce ve hedefi S'den sonra olan noktalar ne seçimde ne testte (metrik, kapsama, parasal MAPE) kullanılır. Böylece seri başına test noktası sayısı h = 1, 2, 3, 4, 5 için sırasıyla 12, 11, 10, 9, 8 olur.

Tek taraflı P90 kapsaması (test penceresi): gerçekleşen aylık değerin P90 tahminine eşit veya altında kaldığı test noktalarının payı (her nokta kendi başlangıcında verilen aralıkla değerlendirilir) — h=1: %83,6, h=2: %84,7, h=3: %76,0, h=4: %74,3, h=5: %69,6. Tüm ufuklarda nominal %90'ın altındadır (en düşük h=5: %69,6, en yüksek h=2: %84,7); yani P90 tahmini, nominal %10 yerine test noktalarının %15,3–%30,4 kadarında aşılmıştır.

P90 bütçe senaryosu için anlamı: P90 senaryosundaki ihtiyaç, bu seri-ay P90 tahminlerinden (düşmanın ve kendi tarafın kayıpları) türetilir. Geriye dönük test, tek bir seri-ay için gerçekleşen kaybın P90'ı yukarıdaki oranlarda aşmadığını gösterir; dolayısıyla P90 senaryosu ihtiyatlı bir üst senaryodur, kesin bir üst sınır değildir ve 2026'daki gibi rejim değişimlerinde aşılabilir. Pencere ve kategori toplamlarında P90'lar komonoton toplandığı için toplam düzeyindeki P90 tipik olarak daha ihtiyatlıdır; toplam düzeyindeki kapsama ayrıca test edilmemiştir.

**Seçilen model sıklığı (seri × ufuk)**

| Model | h=1 | h=2 | h=3 | h=4 | h=5 | Toplam |
|---|---:|---:|---:|---:|---:|---:|
| naive (son değer) | 10 | 8 | 8 | 4 | 6 | 36 |
| ma3 (3 aylık ortalama) | 3 | 2 | 2 | 4 | 4 | 15 |
| snaive12 (12 ay önceki) | 0 | 0 | 0 | 2 | 3 | 5 |
| ets (sönümlü trend) | 9 | 11 | 17 | 11 | 8 | 56 |
| lgbm (LightGBM) | 8 | 8 | 5 | 10 | 12 | 43 |
| ens (ets+lgbm+ma3 ort.) | 5 | 6 | 3 | 4 | 2 | 20 |

**Parasallaştırılmış GS toplamı için geriye dönük test MAPE'si (test penceresi)**

| h | MAPE seçilen | MAPE naive | Nokta |
|---:|---:|---:|---:|
| 1 | %12,1 | %12,3 | 12 |
| 2 | %23,5 | %20,3 | 11 |
| 3 | %31,9 | %28,8 | 10 |
| 4 | %28,6 | %34,2 | 9 |
| 5 | %32,7 | %39,6 | 8 |

## 6. Düşman harcama tahmini

Birincil kaynak GS iddialarıdır. Birim değerleri P50 [P10–P90]; değer = birim × birim maliyet; düşük–yüksek sütunu birim maliyet duyarlılığıdır (×0,5 ve ×1,5). 'Güçlü değişim öngörüsü': P50(h=5) / 2026-10 değeri > 1,50 veya < 0,67. Fiyatlanmamış kategoriler para toplamlarına dahil edilmez.

**GS – 1 aylık pencere (Kasım 2026)**

| Kategori | Birim P50 [P10–P90] | Birim maliyet | Değer P50 | Düşük – yüksek maliyet | P50(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 50.566 [43.981 – 92.676] | 0,089377 | 4.519,4 milyon USD | 2.259,7 – 6.779,2 | 1,56 | güçlü değişim öngörüsü |
| Araçlar ve yakıt tankerleri | 13.117 [11.800 – 19.113] | 0,14986 | 1.965,7 milyon USD | 982,9 – 2.948,6 | 1,52 | güçlü değişim öngörüsü |
| Personel | 52.274 [45.016 – 59.614] | 0,024286 | 1.269,5 milyon USD | 634,8 – 1.904,3 | 1,00 |  |
| Topçu | 1.220 [912 – 1.792] | 0,8019 | 978,3 milyon USD | 489,2 – 1.467,5 | 1,19 |  |
| Hava savunma sistemleri | 46,9 [29,3 – 106] | 7,0079 | 328,7 milyon USD | 164,3 – 493,0 | 1,20 |  |
| Seyir füzeleri | 45,0 [17,4 – 99,3] | 3 | 135,0 milyon USD | 67,5 – 202,5 | 4,23 | güçlü değişim öngörüsü |
| Tanklar | 64,3 [40,4 – 98,7] | 1,5507 | 99,6 milyon USD | 49,8 – 149,5 | 1,00 |  |
| Zırhlı muharebe araçları | 157 [90,8 – 183] | 0,59767 | 93,8 milyon USD | 46,9 – 140,8 | 1,00 |  |
| Çok namlulu roketatarlar | 73,9 [55,8 – 145] | 0,90336 | 66,8 milyon USD | 33,4 – 100,2 | 1,19 |  |
| Uçaklar | 2,3 [0,5 – 9,4] | 18,799 | 43,8 milyon USD | 21,9 – 65,7 | 0,21 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,3 [0,0 – 1,4] | 50,595 | 16,9 milyon USD | 8,4 – 25,3 | — |  |
| Helikopterler | 0,5 [0,0 – 4,5] | 10,437 | 5,0 milyon USD | 2,5 – 7,4 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 90,0 [47,8 – 140] | — | — | — | 1,00 | fiyatlanmadı |
| İnsansız kara araçları | 321 [aralık yok] | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 9.522,6 milyon USD (9,52 milyar USD) | 4.761,3 – 14.283,9 | — | P10–P90: 7.957,7 – 15.761,9 |

**GS – 3 aylık pencere (Kasım 2026 – Ocak 2027)**

| Kategori | Birim P50 [P10–P90] | Birim maliyet | Değer P50 | Düşük – yüksek maliyet | P50(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 147.877 [113.651 – 277.596] | 0,089377 | 13.216,8 milyon USD | 6.608,4 – 19.825,1 | 1,56 | güçlü değişim öngörüsü |
| Araçlar ve yakıt tankerleri | 40.950 [33.080 – 65.941] | 0,14986 | 6.136,8 milyon USD | 3.068,4 – 9.205,2 | 1,52 | güçlü değişim öngörüsü |
| Personel | 160.674 [134.781 – 195.718] | 0,024286 | 3.902,1 milyon USD | 1.951,1 – 5.853,2 | 1,00 |  |
| Topçu | 3.660 [2.376 – 6.082] | 0,8019 | 2.935,0 milyon USD | 1.467,5 – 4.402,4 | 1,19 |  |
| Hava savunma sistemleri | 152 [81,9 – 375] | 7,0079 | 1.066,9 milyon USD | 533,5 – 1.600,4 | 1,20 |  |
| Seyir füzeleri | 206 [96,0 – 493] | 3 | 616,7 milyon USD | 308,3 – 925,0 | 4,23 | güçlü değişim öngörüsü |
| Zırhlı muharebe araçları | 486 [241 – 661] | 0,59767 | 290,6 milyon USD | 145,3 – 435,9 | 1,00 |  |
| Tanklar | 187 [98,2 – 271] | 1,5507 | 290,4 milyon USD | 145,2 – 435,6 | 1,00 |  |
| Çok namlulu roketatarlar | 221 [133 – 489] | 0,90336 | 199,7 milyon USD | 99,9 – 299,6 | 1,19 |  |
| Uçaklar | 8,6 [1,4 – 31,7] | 18,799 | 160,8 milyon USD | 80,4 – 241,2 | 0,21 | güçlü değişim öngörüsü |
| Deniz unsurları | 0,4 [0,0 – 3,5] | 50,595 | 17,9 milyon USD | 8,9 – 26,8 | — |  |
| Helikopterler | 0,9 [0,0 – 10,8] | 10,437 | 9,9 milyon USD | 4,9 – 14,8 | ∞ | güçlü değişim öngörüsü |
| Özel teçhizat | 270 [104 – 556] | — | — | — | 1,00 | fiyatlanmadı |
| İnsansız kara araçları | 964 [aralık yok] | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 28.843,6 milyon USD (28,84 milyar USD) | 14.421,8 – 43.265,3 | — | P10–P90: 21.599,3 – 50.570,9 |

**GS – 5 aylık pencere (Kasım 2026 – Mart 2027)**

| Kategori | Birim P50 [P10–P90] | Birim maliyet | Değer P50 | Düşük – yüksek maliyet | P50(h=5)/son ay | Not |
|---|---:|---:|---:|---:|---:|---|
| İHA'lar | 296.171 [220.661 – 599.547] | 0,089377 | 26.470,9 milyon USD | 13.235,4 – 39.706,3 | 1,56 | güçlü değişim öngörüsü |
| Araçlar ve yakıt tankerleri | 79.033 [59.937 – 141.102] | 0,14986 | 11.843,9 milyon USD | 5.921,9 – 17.765,8 | 1,52 | güçlü değişim öngörüsü |
| Personel | 269.074 [217.721 – 344.738] | 0,024286 | 6.534,7 milyon USD | 3.267,4 – 9.802,1 | 1,00 |  |
| Topçu | 6.002 [4.033 – 9.928] | 0,8019 | 4.813,0 milyon USD | 2.406,5 – 7.219,5 | 1,19 |  |
| Hava savunma sistemleri | 276 [148 – 831] | 7,0079 | 1.936,6 milyon USD | 968,3 – 2.905,0 | 1,20 |  |
| Seyir füzeleri | 366 [182 – 864] | 3 | 1.098,4 milyon USD | 549,2 – 1.647,5 | 4,23 | güçlü değişim öngörüsü |
| Zırhlı muharebe araçları | 831 [341 – 1.140] | 0,59767 | 496,8 milyon USD | 248,4 – 745,2 | 1,00 |  |
| Tanklar | 308 [142 – 436] | 1,5507 | 477,8 milyon USD | 238,9 – 716,7 | 1,00 |  |
| Çok namlulu roketatarlar | 404 [239 – 935] | 0,90336 | 364,6 milyon USD | 182,3 – 547,0 | 1,19 |  |
| Uçaklar | 12,5 [1,4 – 56,7] | 18,799 | 235,5 milyon USD | 117,8 – 353,3 | 0,21 | güçlü değişim öngörüsü |
| Helikopterler | 1,9 [0,1 – 20,1] | 10,437 | 20,3 milyon USD | 10,1 – 30,4 | ∞ | güçlü değişim öngörüsü |
| Deniz unsurları | 0,4 [0,0 – 5,1] | 50,595 | 17,9 milyon USD | 8,9 – 26,8 | — |  |
| Özel teçhizat | 450 [138 – 1.265] | — | — | — | 1,00 | fiyatlanmadı |
| İnsansız kara araçları | 1.607 [aralık yok] | — | — | — | 1,26 | fiyatlanmadı, yetersiz geçmiş (ma3) |
| TOPLAM (fiyatlı) | — | — | 54.310,4 milyon USD (54,31 milyar USD) | 27.155,2 – 81.465,6 | — | P10–P90: 39.474,3 – 103.217,9 |

**Oryx-RU karşılaştırması: tahmini değer P50 (milyon USD); Oryx görsel olarak doğrulanmış alt sınırdır**

| Kategori | GS 1 ay | Oryx 1 ay | GS 3 ay | Oryx 3 ay | GS 5 ay | Oryx 5 ay |
|---|---:|---:|---:|---:|---:|---:|
| Zırhlı muharebe araçları | 93,8 | 8,4 | 290,6 | 24,7 | 496,8 | 42,2 |
| Hava savunma sistemleri | 328,7 | 50,2 | 1.066,9 | 150,5 | 1.936,6 | 250,9 |
| Uçaklar | 43,8 | 42,8 | 160,8 | 128,4 | 235,5 | 213,9 |
| Topçu | 978,3 | 12,8 | 2.935,0 | 37,8 | 4.813,0 | 63,5 |
| Helikopterler | 5,0 | 10,8 | 9,9 | 35,5 | 20,3 | 72,5 |
| Çok namlulu roketatarlar | 66,8 | 8,0 | 199,7 | 23,9 | 364,6 | 37,6 |
| Deniz unsurları | 16,9 | 27,3 | 17,9 | 77,5 | 17,9 | 147,8 |
| Tanklar | 99,6 | 9,9 | 290,4 | 28,3 | 477,8 | 50,3 |
| İHA'lar | 4.519,4 | 0,0 | 13.216,8 | 0,0 | 26.470,9 | 0,1 |
| Araçlar ve yakıt tankerleri | 1.965,7 | 5,8 | 6.136,8 | 21,5 | 11.843,9 | 39,0 |
| TOPLAM (fiyatlı) | 9.522,6 | 176,0 | 28.843,6 | 528,1 | 54.310,4 | 917,8 |

![Şekil 1 – GS düşman tahmini değeri (P50), 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)](figures/fig1_dusman_deger.png)

_Şekil 1 – GS düşman tahmini değeri (P50), 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)_

![Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve P10/P50/P90 tahmin yelpazesi (model her ufuk için ayrı seçildiğinden P50 yolu ufuklar arasında sıçrayabilir)](figures/fig2_yelpaze_top4.png)

_Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve P10/P50/P90 tahmin yelpazesi (model her ufuk için ayrı seçildiğinden P50 yolu ufuklar arasında sıçrayabilir)_

## 7. İhtiyaç bütçesi

İhtiyaç = ikame (kendi kayıplarımızın değeri, Oryx UA) + tehdit karşılığı (κ = 0,442632 × threat_map ile eşlenen düşman değeri, kaynak: GS).

**1 aylık ihtiyaç (milyon USD); toplam P50 = 4.308,0 milyon USD (4,31 milyar USD)**

| Kategori | P50 ikame | P50 tehdit | P50 toplam | P50 pay | P90 ikame | P90 tehdit | P90 toplam | P90 pay |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 561,9 | 561,9 | %13,0 | 0,0 | 640,8 | 640,8 | %9,0 |
| Zırhlı/mekanize ve tanksavar | 40,6 | 85,6 | 126,2 | %2,9 | 63,3 | 116,2 | 179,6 | %2,5 |
| Topçu ve roket ateş desteği | 21,9 | 897,6 | 919,5 | %21,3 | 36,7 | 1.328,0 | 1.364,7 | %19,1 |
| Hava ve füze savunması | 7,0 | 1.081,6 | 1.088,6 | %25,3 | 21,0 | 2.063,9 | 2.084,9 | %29,1 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 1.508,0 | 1.508,0 | %35,0 | 0,0 | 2.631,2 | 2.631,2 | %36,8 |
| Hava araçları | 20,9 | 72,7 | 93,6 | %2,2 | 57,8 | 164,1 | 222,0 | %3,1 |
| Lojistik ve araçlar | 2,6 | 0,0 | 2,6 | %0,1 | 4,1 | 0,0 | 4,1 | %0,1 |
| Deniz kuvvetleri | 0,0 | 7,5 | 7,5 | %0,2 | 0,0 | 32,4 | 32,4 | %0,5 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 93,0 | 4.215,0 | 4.308,0 | %100,0 | 183,0 | 6.976,7 | 7.159,7 | %100,0 |

**3 aylık ihtiyaç (milyon USD); toplam P50 = 13.082,9 milyon USD (13,08 milyar USD)**

| Kategori | P50 ikame | P50 tehdit | P50 toplam | P50 pay | P90 ikame | P90 tehdit | P90 toplam | P90 pay |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 1.727,2 | 1.727,2 | %13,2 | 0,0 | 2.103,9 | 2.103,9 | %9,2 |
| Zırhlı/mekanize ve tanksavar | 154,1 | 257,2 | 411,2 | %3,1 | 230,9 | 360,9 | 591,7 | %2,6 |
| Topçu ve roket ateş desteği | 74,1 | 2.745,7 | 2.819,8 | %21,6 | 132,1 | 4.541,5 | 4.673,6 | %20,3 |
| Hava ve füze savunması | 19,2 | 3.273,6 | 3.292,8 | %25,2 | 61,3 | 6.458,5 | 6.519,8 | %28,4 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 4.519,4 | 4.519,4 | %34,5 | 0,0 | 8.260,0 | 8.260,0 | %35,9 |
| Hava araçları | 59,9 | 236,1 | 296,1 | %2,3 | 167,3 | 582,0 | 749,3 | %3,3 |
| Lojistik ve araçlar | 6,4 | 0,0 | 6,4 | %0,0 | 10,5 | 0,0 | 10,5 | %0,0 |
| Deniz kuvvetleri | 2,1 | 7,9 | 10,0 | %0,1 | 2,1 | 77,5 | 79,6 | %0,3 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 315,8 | 12.767,1 | 13.082,9 | %100,0 | 604,2 | 22.384,3 | 22.988,4 | %100,0 |

**5 aylık ihtiyaç (milyon USD); toplam P50 = 24.548,6 milyon USD (24,55 milyar USD)**

| Kategori | P50 ikame | P50 tehdit | P50 toplam | P50 pay | P90 ikame | P90 tehdit | P90 toplam | P90 pay |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Personel ve kuvvet üretimi | 0,0 | 2.892,5 | 2.892,5 | %11,8 | 0,0 | 3.705,8 | 3.705,8 | %7,9 |
| Zırhlı/mekanize ve tanksavar | 232,7 | 431,4 | 664,1 | %2,7 | 370,4 | 600,7 | 971,1 | %2,1 |
| Topçu ve roket ateş desteği | 133,2 | 4.913,0 | 5.046,2 | %20,6 | 262,1 | 8.577,5 | 8.839,6 | %18,9 |
| Hava ve füze savunması | 29,0 | 6.457,8 | 6.486,8 | %26,4 | 79,9 | 13.571,8 | 13.651,7 | %29,2 |
| İHA, karşı-İHA ve elektronik harp | 0,0 | 8.908,3 | 8.908,3 | %36,3 | 0,0 | 17.828,5 | 17.828,5 | %38,2 |
| Hava araçları | 99,4 | 428,6 | 528,0 | %2,2 | 251,1 | 1.289,3 | 1.540,4 | %3,3 |
| Lojistik ve araçlar | 10,0 | 0,0 | 10,0 | %0,0 | 17,5 | 0,0 | 17,5 | %0,0 |
| Deniz kuvvetleri | 4,9 | 7,9 | 12,8 | %0,1 | 4,9 | 113,9 | 118,7 | %0,3 |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | 0,0 | %0,0 | 0,0 | 0,0 | 0,0 | %0,0 |
| TOPLAM | 509,1 | 24.039,5 | 24.548,6 | %100,0 | 985,8 | 45.687,5 | 46.673,4 | %100,0 |

![Şekil 3 – Pencere ve senaryoya göre ihtiyaç bütçesi](figures/fig3_ihtiyac.png)

_Şekil 3 – Pencere ve senaryoya göre ihtiyaç bütçesi_

**Makullük bağlamı (yalnızca bilgi): RUS 'national defence' bütçesi, kur 84,411 RUB/USD (2026-09-28)**

| Pencere | RUS resmî savunma bütçesi (aylık/12) | Tahmini düşman değeri P50 | Oran | Bütçe durumu |
|---|---:|---:|---:|---|
| 1 ay | 11.966,3 milyon USD | 9.522,6 milyon USD | %79,6 | budget_law |
| 3 ay | 40.814,2 milyon USD | 28.843,6 milyon USD | %70,7 | budget_law, draft_2027_29_budget |
| 5 ay | 74.577,6 milyon USD | 54.310,4 milyon USD | %72,8 | budget_law, draft_2027_29_budget |

**UKR 2026 savunma ve güvenlik bütçesi 97,6 milyar USD (amended_budget); 2027 ayları için 2026 vekil olarak kullanılmıştır**

| Pencere | UKR resmî savunma-güvenlik bütçesi (aylık/12) | Kendi ihtiyaç P50 | Oran | 2026 vekil kullanılan aylar |
|---|---:|---:|---:|---|
| 1 ay | 8.133,3 milyon USD | 4.308,0 milyon USD | %53,0 | — |
| 3 ay | 24.400,0 milyon USD | 13.082,9 milyon USD | %53,6 | 2027-01 |
| 5 ay | 40.666,7 milyon USD | 24.548,6 milyon USD | %60,4 | 2027-01, 2027-02, 2027-03 |

## 8. Verilen bütçeyle optimal dağılım

Doğrusal program: toplam tahsis ≤ bütçe; her kategori için açık, artan cezalı dört banda ayrılır (dışbükey); kritiklik ağırlığı tehdit payına göre artar; ihtiyacın üzerindeki tahsis (en fazla %25) çok küçük bir ödülle (ε) değerlendirilir. Gölge değer, bütçe kısıtının dual değeridir (ek 1 milyon USD'nin amaç fonksiyonundaki azalışı). Bütçe, tabanların toplamından (personel için ihtiyacın %90'ı) küçük olduğunda tabanlar φ = bütçe / taban toplamı oranında küçültülür (durum: tabanlar gevşetildi); bu durumda bütçe kısıtının dual değeri bütçenin marjinal değerini göstermez ve gölge değer tabanlar gevşetildiği için tanımsız olarak verilir (CSV'de boş/NaN).

**3 ay, P50, bütçe = 0,8 × ihtiyaç = 10.466,3 milyon USD — durum: optimal, φ = 1,000, toplam açık 2.616,6 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 3,051**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.727,2 | 1.554,5 | %90,0 | 172,7 | 0,0 | 1,041 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 411,2 | 164,5 | %40,0 | 246,7 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 2.819,8 | 1.973,8 | %70,0 | 845,9 | 0,0 | 1,360 | %0 | aktif |
| Hava ve füze savunması | 3.292,8 | 2.581,1 | %78,4 | 711,8 | 0,0 | 1,526 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.519,4 | 4.067,4 | %90,0 | 451,9 | 0,0 | 1,916 | %0 | aktif |
| Hava araçları | 296,1 | 118,4 | %40,0 | 177,6 | 0,0 | 0,574 | %0 | aktif |
| Lojistik ve araçlar | 6,4 | 2,6 | %40,0 | 3,9 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 10,0 | 4,0 | %40,0 | 6,0 | 0,0 | 0,502 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

**3 ay, P50, bütçe = 1,0 × ihtiyaç = 13.082,9 milyon USD — durum: optimal, φ = 1,000, toplam açık 0,0 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 0,019**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 1.727,2 | 1.727,2 | %100,0 | 0,0 | 0,0 | 1,041 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 411,2 | 411,2 | %100,0 | 0,0 | 0,0 | 0,581 | %0 | aktif |
| Topçu ve roket ateş desteği | 2.819,8 | 2.819,8 | %100,0 | 0,0 | 0,0 | 1,360 | %0 | aktif |
| Hava ve füze savunması | 3.292,8 | 3.292,8 | %100,0 | 0,0 | 0,0 | 1,526 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 4.519,4 | 4.519,4 | %100,0 | 0,0 | 0,0 | 1,916 | %0 | aktif |
| Hava araçları | 296,1 | 296,1 | %100,0 | 0,0 | 0,0 | 0,574 | %0 | aktif |
| Lojistik ve araçlar | 6,4 | 6,4 | %100,0 | 0,0 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 10,0 | 10,0 | %100,0 | 0,0 | 0,0 | 0,502 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

**3 ay, P90, bütçe = 0,8 × ihtiyaç = 18.390,7 milyon USD — durum: optimal, φ = 1,000, toplam açık 4.597,7 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 3,308**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 2.103,9 | 1.893,5 | %90,0 | 210,4 | 0,0 | 0,876 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 591,7 | 236,7 | %40,0 | 355,0 | 0,0 | 0,564 | %0 | aktif |
| Topçu ve roket ateş desteği | 4.673,6 | 3.271,5 | %70,0 | 1.402,1 | 0,0 | 1,312 | %0 | aktif |
| Hava ve füze savunması | 6.519,8 | 5.219,2 | %80,1 | 1.300,5 | 0,0 | 1,654 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 8.260,0 | 7.434,0 | %90,0 | 826,0 | 0,0 | 1,976 | %0 | aktif |
| Hava araçları | 749,3 | 299,7 | %40,0 | 449,6 | 0,0 | 0,604 | %0 | aktif |
| Lojistik ve araçlar | 10,5 | 4,2 | %40,0 | 6,3 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 79,6 | 31,8 | %40,0 | 47,8 | 0,0 | 0,514 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

**3 ay, P90, bütçe = 1,0 × ihtiyaç = 22.988,4 milyon USD — durum: optimal, φ = 1,000, toplam açık 0,0 milyon USD, dağıtılmayan 0,0 milyon USD, gölge değer 0,020**

| Kategori | İhtiyaç | Tahsis | Karşılama | Açık | Fazla | Kritiklik | Taban | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Personel ve kuvvet üretimi | 2.103,9 | 2.103,9 | %100,0 | 0,0 | 0,0 | 0,876 | %90 | aktif |
| Zırhlı/mekanize ve tanksavar | 591,7 | 591,7 | %100,0 | 0,0 | 0,0 | 0,564 | %0 | aktif |
| Topçu ve roket ateş desteği | 4.673,6 | 4.673,6 | %100,0 | 0,0 | 0,0 | 1,312 | %0 | aktif |
| Hava ve füze savunması | 6.519,8 | 6.519,8 | %100,0 | 0,0 | 0,0 | 1,654 | %0 | aktif |
| İHA, karşı-İHA ve elektronik harp | 8.260,0 | 8.260,0 | %100,0 | 0,0 | 0,0 | 1,976 | %0 | aktif |
| Hava araçları | 749,3 | 749,3 | %100,0 | 0,0 | 0,0 | 0,604 | %0 | aktif |
| Lojistik ve araçlar | 10,5 | 10,5 | %100,0 | 0,0 | 0,0 | 0,500 | %0 | aktif |
| Deniz kuvvetleri | 79,6 | 79,6 | %100,0 | 0,0 | 0,0 | 0,514 | %0 | aktif |
| Özel teçhizat (mühendislik, radar, K2) | 0,0 | 0,0 | — | 0,0 | 0,0 | — | %0 | ihtiyaç yok |

Kullanıcı bütçesi verilmedi (python -I -m sbai all --budget-usd-m B veya optimize komutuyla eklenebilir).

![Şekil 4 – İhtiyaç ve optimal tahsis (3 ay, P50, bütçe = 0,8 × ihtiyaç)](figures/fig4_dagilim_W3_p50.png)

_Şekil 4 – İhtiyaç ve optimal tahsis (3 ay, P50, bütçe = 0,8 × ihtiyaç)_

![Şekil 5 – Bütçe taraması: bütçe/ihtiyaç oranına göre toplam açık (3 ay, P50 ve P90)](figures/fig5_tarama_acik.png)

_Şekil 5 – Bütçe taraması: bütçe/ihtiyaç oranına göre toplam açık (3 ay, P50 ve P90)_

![Şekil 6 – Bütçe taraması: kategori bazında karşılama oranı (3 ay, P50); yatay çizgi = %100](figures/fig6_tarama_karsilama.png)

_Şekil 6 – Bütçe taraması: kategori bazında karşılama oranı (3 ay, P50); yatay çizgi = %100_

**Bütçe taraması tablosu (3 ay, P50; milyon USD)**

| Bütçe / ihtiyaç | Bütçe | Toplam açık | Amaç değeri |
|---:|---:|---:|---:|
| 0,5 | 6.541,4 | 6.541,4 | 26.376,9 |
| 0,6 | 7.849,7 | 5.233,2 | 17.422,5 |
| 0,7 | 9.158,0 | 3.924,9 | 10.233,3 |
| 0,8 | 10.466,3 | 2.616,6 | 5.341,7 |
| 0,9 | 11.774,6 | 1.308,3 | 1.862,8 |
| 1,0 | 13.082,9 | 0,0 | 0,0 |
| 1,1 | 14.391,2 | 0,0 | -24,4 |
| 1,2 | 15.699,5 | 0,0 | -43,2 |
| 1,3 | 17.007,7 | 0,0 | -49,3 |
| 1,4 | 18.316,0 | 0,0 | -49,3 |
| 1,5 | 19.624,3 | 0,0 | -49,3 |

## 9. Varsayımlar ve sınırlılıklar

- GS rakamları Ukrayna Silahlı Kuvvetleri Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır ve muhtemelen abartılıdır.
- Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir; bu nedenle bir alt sınırdır ve kaybın gerçekleştiği tarihi değil belgelenme tarihini yansıtır (toplu güncellemeler aylık akışlarda sıçramalara yol açar).
- Birim maliyetler, Forbes Ukraine temelli toplamlardan (index.minfin.com.ua) türetilmiş ortalama örtük değerlerdir; İHA birim maliyeti özellikle belirsizdir (GS İHA sayıları son 6 ayda bir yıl önceki aynı ayların 7,79 katıdır ve tür karışımı bilinmiyor; gerçek ortalama birim maliyet çok daha düşük olabilir). Kendi kayıplarımıza aynı ortalamalar uygulanmıştır.
- Personel maliyeti yalnızca işe alım (imza) primini kapsar; maaş, ölüm/yaralanma tazminatları dahil değildir.
- threat_map (düşman kategorisi → kendi yetenek alanı eşlemesi) ve κ politika varsayımlarıdır. Eşleme revizyonu (rev. 4b): düşmanın araç kayıpları ('vehicles') %50 'İHA, karşı-İHA ve elektronik harp', %50 'Topçu ve roket ateş desteği' olarak eşlenir (araç hareketinin İHA/elektronik harp ve ateş desteğiyle engellenmesi; önceki sürümde tamamı 'Lojistik ve araçlar' kategorisine gidiyordu). Böylece kendi 'Lojistik ve araçlar' ihtiyacı yalnızca kendi araç kayıplarımızın ikamesinden gelir (5 ay, P50: 10,0 milyon USD).
- Mühimmat, yakıt, maaşlar ve dış yardım modellenmemiştir; özel teçhizat ve insansız kara araçları fiyatlanmamıştır ve para toplamlarına girmez.
- 2026'daki yapısal değişimler geçmişe dayalı modellerin güvenilirliğini azaltır (son 6 ayın bir yıl önceki aynı aylara oranı > 1,5 olan GS serileri: İHA'lar 7,79×, Özel teçhizat 5,65×, Hava savunma sistemleri 4,35×, Araçlar ve yakıt tankerleri 3,89×, Çok namlulu roketatarlar 3,21×, Topçu 1,56×). Test penceresindeki P10–P90 aralık kapsaması: %64,7 (hedef %80; hedefin altında).
- Seri başlangıç düzeltmelerinden sonra Oryx'in muharebe İHA'sı sayıları çok küçüktür (RU: 47 ayda toplam 22 adet, UA: 43 ayda toplam 12 adet). Bu nedenle kendi İHA ikame ihtiyacı ≈ 0'dır ve 'İHA, karşı-İHA ve elektronik harp' bütçesi neredeyse tamamen tehdit tarafından gelir (5 ay, P50: ikame 0,0 milyon USD, tehdit 8.908,3 milyon USD).
- Pencere (1/3/5 ay) ve kategori toplamlarında P10/P90 değerleri komonoton toplanmıştır; bu aralıkları ihtiyatlı (geniş) yapar ve P10/P90 toplamları olasılıksal olarak tam %10/%90 değildir.
- RUS 2027 savunma bütçesi taslaktır; UKR için 2027 aylarında 2026 bütçesi vekil olarak kullanılmıştır. Resmî bütçe karşılaştırmaları yalnızca makullük bağlamıdır.
- Sonuçlar tahmine dayalı ve korelasyoneldir; hiçbir nedensel iddia içermez.

## 10. Nasıl çalıştırılır

- pip install --break-system-packages -e .
- python -I -m sbai all [--budget-usd-m B] [--window 3] [--scenario p50] [--latest]
- Adım adım: python -I -m sbai fetch → build → backtest → forecast → plan → optimize --window W --budget-usd-m B [--scenario p50|p90] → report
- Testler: python -I -m pytest -q
- Çıktılar: outputs/ (CSV, report.html, report.md, figures/, run_summary.json, run.log), data/processed/ (panel ve kalite raporu).

