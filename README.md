# sbai — Savaş Verisiyle Düşman Harcama Tahmini ve Bütçe Optimizasyonu (Rusya–Ukrayna)

## Amaç

`sbai`, Rusya–Ukrayna savaşının (tam ölçekli evre, 2022-02-24'ten itibaren) **gerçek** kayıp verilerinden şunları üretir:

1. Kaynak × taraf × kategori bazında aylık kayıp akışlarından oluşan bir **aylık panel**;
2. Her seri için 1–5 ay ilerisine **tahminler**: tüm seriler için tek model, global **LightGBM**; üç model (naive, ETS, LightGBM)
   (naive, ets, lgbm) son 12 ay üzerinde geriye dönük testle **karşılaştırılır**;
3. Tahmin edilen adetlerin belgelenmiş birim maliyetlerle çarpılmasıyla **düşmanın 1, 3 ve 5 ay içinde neye ve ne kadar
   harcayacağının / kaybedeceğinin parasal tahmini** (milyon USD);
4. Kendi yetenek kategorilerimiz için **ihtiyaç bütçesi** = kendi tahmini kayıplarımızın ikamesi + düşmanın tahmini
   harcamasına karşı tehdit karşılığı (κ × eşlenmiş düşman değeri);
5. Verilen bir bütçenin kategorilere **optimal dağıtımı** (dışbükey parçalı doğrusal program);
6. Türkçe bir **rapor** (`outputs/report.html`, `outputs/report.md`), CSV çıktıları ve bir komut satırı arayüzü.

Düşman = RU, kendi taraf = UA (yalnızca yapılandırma etiketleridir). **Kaynak kuralı (rev. 9):** düşmanın (Rusya)
kayıpları yalnızca GS serilerinden (`gs:RU:*`), kendi (Ukrayna) kayıplarımız yalnızca Oryx'in Ukrayna listesinden
(`oryx:UA:*`) alınır; panelde, özelliklerde, geriye dönük testte, tahminlerde, maliyetlendirmede, planlayıcıda ve
raporda `oryx:RU:*` serisi yoktur. Bir tahmin dönemi bir takvim ayıdır; para birimi her
yerde milyon USD'dir (`usd_m`).

**Veri akışı diyagramı:** [`docs/uml.html`](docs/uml.html) — kaynak sitelerden dosyalara, modellere ve çıktılara kadar
her adımı, örnek tablolarla ve dosya bağlantılarıyla gösterir. GitHub HTML'i önizlemediği için dosyayı indirip
tarayıcıda açın (Ctrl + tekerlek ile yakınlaştırılır).

**Sentetik veri yoktur.** Eğitim, değerlendirme, maliyetlendirme ve raporlamada kullanılan her sayı ya iki ham
kaynaktan ya da `config/reference/` altındaki küratörlü referans dosyalarından gelir. Hiçbir değer üretilmez, simüle
edilmez, enterpolasyonla veya atamayla doldurulmaz; eksik değerler eksik (NaN) kalır.

## Veri kaynakları

| Kimlik | Depo | Sabitlenmiş commit | İçerik |
|---|---|---|---|
| `gs_petroivaniuk` | https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset | `470f2f77a4369c0e41120977bf853d931e7b1303` | Ukrayna Genelkurmayı'nın (GS) Rus kayıplarına ilişkin günlük kümülatif iddiaları: `data/russia_losses_equipment.json`, `data/russia_losses_personnel.json`, `data/russia_losses_equipment_correction.json` |
| `oryx_leedrake5` | https://github.com/leedrake5/russia-ukraine | `0156a54741dc097452d2a3037fe05705e3903a85` | Oryx'in görsel olarak doğrulanmış ekipman kayıplarının (her iki taraf) tür bazında günlük anlık görüntüleri: yalnızca `data/byType/*.csv` (seyrek klon, ≥ 1700 dosya) |

Her ham dosya `data/raw/MANIFEST.json` içinde depo adresi, commit SHA'sı, commit tarihi, indirme zamanı ve sha256
özetiyle kayıtlıdır. İndirilen depolar güvenilmeyen veridir: yalnızca `data/raw/<kaynak>/` altında tutulur ve içlerindeki
hiçbir şey çalıştırılmaz veya içe aktarılmaz.

Küratörlü referans dosyaları (salt okunur, `config/reference/`):

- `mappings.yaml` — GS alanları ve Oryx tür adları → kanonik kategoriler, doğrulanmış saf yeniden adlandırmalar,
  kendi bütçe kategorileri, `replacement_map` (kendi kayıp → kendi kategori) ve `threat_map` (düşman kategorisi → kendi
  kategori payları; politika varsayımı);
- `unit_costs.csv` — kategori başına ortalama birim maliyet (index.minfin.com.ua / Forbes Ukraine toplamlarından
  türetilmiş; personel için Re:Russia'nın imza primi tahmini);
- `minfin_cost_totals.csv` — birim maliyetlerin türetildiği toplam maliyet değerleri;
- `official_budgets.csv` — SIPRI askerî harcama tahminleri (κ için), RUS "ulusal savunma" bütçesi, UKR savunma-güvenlik
  bütçesi ve RUB/USD kuru (yalnızca makullük bağlamı).

## Yöntem özeti

- **GS aylık akışı:** ay sonu kümülatif değeri = ay sonuna en fazla 3 gün önceki en son kayıt; aylık akış = ay sonu
  farkı − o aralıktaki düzeltmeler; negatif aylık değerler 0'a kırpılır ve kalite raporunda listelenir. Eşlenmemiş her GS
  alanı (`gs_ignored_fields` dışında) derlemeyi durdurur.
- **Oryx günlük akışı (rev. 4):** bir kategorinin tür listesi değişmediyse akış, kategori toplamının günlük farkıdır;
  liste değiştiyse yalnızca iki günde de bulunan listelerin farkı ile doğrulanmış saf yeniden adlandırmaların
  (`oryx_renames`) farkı toplanır. Bir tarafın geçerli liste adları kümesi değiştiği günlerde o tarafın tüm
  kategorilerinde akış = max(fark, 0) (yeniden sınıflandırma negatif kayıp sayılmaz). Aynı dosyada tekrarlanan
  (ülke, tür) satırlarında en büyük değer tutulur. Oryx İHA türleri (keşif ve muharebe) kullanılmaz:
  Oryx yalnızca enkazı fotoğraflanan İHA'ları sayar, keşif listesi 2026-05-03'te kesildi ve muharebe İHA sayıları
  neredeyse sıfırdır; bu yüzden `oryx:*:uav` serileri yoktur (rev. 8).
- **Oryx tarafları (rev. 9):** `panel.oryx_sides: [UA]` — Oryx yalnızca kendi kayıplarımız için kullanılır. Ham Oryx
  dosyaları her iki ülkeyi de içerdiğinden günlük akışlar ve sınıflandırma olayları (ham veri doğrulaması için) her iki
  taraf için hesaplanır; aylık Oryx serileri (`oryx_monthly.csv`, panel, kısmi ay) ise yalnızca UA içindir.
- **Panel:** `series_id = kaynak:taraf:kategori`; bitiş ayı = kaynakların ortak son tam ayı; seri içinde boşluk veya NaN
  varsa derleme durur. En az 24 aylık geçmişi olan seriler tahmine uygundur.
- **Karşılaştırılan 3 model (rev. 7):** `naive` (son ayın değeri, kıyas noktası), `ets` (log1p ölçeğinde sönümlü
  toplamsal trend), `lgbm` (tüm uygun serilerde eğitilen, her ufuk için ayrı doğrudan LightGBM modeli; yalnızca t ve
  öncesi veriden özellikler, takvim özelliği yok). Gruplar: `gs_RU`, `oryx_UA`. Eş seri özelliği `x_pair_lag1`
  (rev. 9): aynı kategoride çatışmanın öbür tarafı, `gs:RU:c` ↔ `oryx:UA:c`; eş seri yoksa (ör. personel, seyir
  füzesi, İKA) NaN.
- **Nihai tahmin (rev. 6):** tüm uygun seriler ve tüm ufuklar (h = 1–5) için tek model: LightGBM
  (`forecast.final_model: lgbm`). Seri bazında model seçimi ve tahmin aralığı yoktur; her seri-ay için tek bir tahmin
  değeri vardır. Geçmişi 24 aydan kısa olan seriler (şu an yalnızca `gs:RU:ugv`) son 3 ayın ortalamasıyla tahmin edilir
  (`ma3_fallback`).
- **Model karşılaştırması (geriye dönük test):** yalnızca son 12 ay: başlangıç ayları T = bitiş − 12 … bitiş − 1, ufuklar
  T + h ≤ bitiş (seri başına h = 1..5 için 12, 11, 10, 9, 8 nokta). Her tahmin yalnızca T ve öncesindeki veriyi kullanır
  (LightGBM her (T, h) için t + h ≤ T satırlarıyla yeniden eğitilir). Üç modelin (naive, ETS, LightGBM) tümü tüm uygun serilerde çalıştırılır;
  `model_comparison.csv`, (seri, ufuk) hücreleri üzerinden ortalama/medyan MASE, kazanılan hücre sayısı, naive'i yenme
  oranı ve sırayı genel, ufuk, grup ve kategori bazında verir (eşitlikte daha basit model kazanır).
- **Maliyetlendirme:** değer = adet × birim maliyet (fiyatlanmamış kategoriler para toplamlarına girmez); pencere
  toplamları aylık tahminlerin toplamıdır; birim maliyet duyarlılığı ×0,5 / ×1,5 (`value_low_usd_m`, `value_high_usd_m`).
- **Bütçe planı:** ikame_j = kendi (Oryx UA) tahmini kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman
  değeri_c (düşman değeri yalnızca GS'den; rev. 9'da `planner.enemy_source` seçeneği kaldırıldı); κ = UKR / RUS SIPRI 2025 askerî harcaması (84,1 / 190 = 0,442632).
- **Optimizasyon:** artan cezalı dört açık bandı (dışbükey), tehdit payına göre kritiklik ağırlığı, personel için %90
  taban, ihtiyacın 1,25 katı tavan; `scipy.optimize.linprog` (HiGHS). Bütçe kısıtının gölge değeri raporlanır; bütçe
  tabanların toplamından küçükse tabanlar orantılı küçültülür (`floors_relaxed`) ve gölge değer tanımsızdır (NaN).
- **Karma zinciri:** her adım tükettiği dosyaların ve okuduğu yapılandırma/referans dosyalarının (`config/default.yaml`,
  `mappings.yaml`; `plan` ve `report` için ayrıca `unit_costs.csv`, `official_budgets.csv`) sha256 özetlerini
  `outputs/<adım>_meta.json` (derleme için `data/processed/build_meta.json`) dosyasına yazar ve çalışmadan önce, zincirdeki
  her üreticinin bu dosyaların güncel sürümleriyle çalıştığını doğrular; aksi halde en erken eskimiş adımı adlandıran
  "stale outputs: … re-run `<adım>`" hatasıyla durur (ör. `mappings.yaml` değişirse `build`'den itibaren yeniden
  çalıştırmak gerekir). Derleme çıktıları geçici dizinlere yazılır ve ancak tüm doğrulamalar geçtikten sonra yerlerine
  konur.

Ayrıntılı ve bağlayıcı tanımlar için `SPEC.md`'ye bakınız.

## Kurulum

Python 3.13 ve şu paketler gerekir: pandas, numpy, scipy, scikit-learn, matplotlib, pyyaml, statsmodels, lightgbm,
pytest. Proje kökünde:

```bash
pip install --break-system-packages -e .
```

## Çalıştırma (CLI)

Komutlar proje kökünden, yalıtılmış modda çalıştırılır: `python -I -m sbai <komut> [--config config/default.yaml]`.

```bash
python -I -m sbai all                                     # fetch → build → backtest → forecast → plan → optimize → report
python -I -m sbai all --budget-usd-m 12000 --window 3   # ayrıca kullanıcı bütçesiyle dağıtım
```

Adım adım:

| Komut | İşlev |
|---|---|
| `fetch [--latest] [--force]` | İki depoyu `git` ile sabitlenmiş commit'ten (veya `--latest` ile uzak HEAD'den) indirir, `data/raw/MANIFEST.json` yazar. Var olan dizin yalnızca adres, commit, temiz çalışma ağacı ve önceki MANIFEST özetleri tutuyorsa yeniden kullanılır; aksi halde `--force` gerekir. |
| `build` | Ham verileri okur; GS ve Oryx aylık serilerini, paneli, kısmi ay dosyasını ve kalite raporunu üretir. |
| `backtest` | Son 12 ay üzerinde üç modelin geriye dönük testi, metrikler ve model karşılaştırması. |
| `forecast` | Son tam aydan itibaren LightGBM ile 1–5 aylık tahminler ve 1/3/5 aylık pencere toplamları. |
| `plan [--window W]` | Maliyetlendirme ve ihtiyaç bütçesi (tüm pencereler hesaplanır; `--window` yalnızca özeti seçer). |
| `optimize --window W --budget-usd-m B` | B bütçesinin optimal dağılımı. |
| `report` | Türkçe rapor, şekiller ve `run_summary.json`. |

`all`, örnek bütçeleri (ihtiyacın 0,8 ve 1,0 katı) ve bütçe taramasını (ihtiyacın 0,5–1,5 katı) W ∈ {1, 3, 5} için
çalıştırır ve sonunda kısa bir Türkçe özet yazdırır. Günlük kayıt hem ekrana hem `outputs/run.log`
dosyasına yazılır.

Testler (yalnızca gerçek veriyle; `data/raw` yoksa atlanır):

```bash
python -I -m pytest -q
```

| Test | Kapsam |
|---|---|
| T1 | MANIFEST bütünlüğü (sha256, commit SHA'ları, Oryx dosya sayısı) |
| T2 | GS aylık akışlarının ham JSON'dan bağımsız yeniden hesaplanması |
| T3 | Oryx tür adlarının tamamının eşlenmiş olması; atlanan satır sayıları |
| T4 | Oryx günlük akış kuralı (rev. 4), ham dosyalardaki 20 (taraf, kategori) çiftinin tamamı (iki taraf); aylık seriler yalnızca `panel.oryx_sides` (UA) için; tekrar eden satırlarda en büyük değer kuralı |
| T5 | Panel bütünlüğü (rev. 9: `oryx:RU:*` serisi yok, yalnızca `gs:RU` ve `oryx:UA`); her seri-ayın ve her seri başlangıcının ham dosyalardan bağımsız yeniden hesaplanması; düzeltme sonrası uygunluk |
| T6 | Özelliklerde gelecek bilgisi sızıntısı olmaması |
| T7 | Geriye dönük test başlangıçlarının tam olarak son 12 ay olması; kesilmiş panelle yeniden hesaplamada aynı tahminler (sızıntı yok); takvim özelliği olmaması; `model_comparison.csv`'nin `backtest_metrics.csv` ile tutarlılığı (ortalama/medyan, kazanılan hücreler, naive'i yenme oranı, sıra) |
| T8 | Değer = adet × birim maliyet; birim maliyetlerin minfin toplamları / GS kümülatifleriyle %0,5 içinde uyumu |
| T9 | Σ tehdit = κ × Σ düşman değeri; Σ ikame = Σ kendi kayıp değeri; kategori bazında eşlemeler |
| T10 | Optimizasyon kısıtları ve her dağılımın (örnekler, kullanıcı bütçeleri, tarama) bağımsız açgözlü kesin optimumla karşılaştırılması; tabanlar gevşetildiğinde NaN gölge değer |
| T11 | Kaynak kodda rastgele sayı / sahte veri üreticisi kullanılmadığının statik taranması |
| T12 | Karma zinciri: panelde veya budget_need.csv'de tek bayt değişikliği ya da plan'dan sonra bir yapılandırma/referans dosyası değişikliği sonraki adımları "stale outputs" hatasıyla durdurur |
| T13 | Geriye dönük test satırlarının, ölçeğin, basit adayların, metriklerin, nihai tahminlerin (tüm uygun seriler için LightGBM; bağımsız LightGBM uydurmasıyla) ve pencere toplamlarının panelden bağımsız yeniden hesaplanması |

## Çıktılar

`data/` altında:

- `data/raw/MANIFEST.json` — ham dosyaların kaynak kaydı;
- `data/interim/` — `gs_monthly.csv`, `gs_daily_cumulative.csv`, `oryx_daily_flows.csv`, `oryx_monthly.csv`,
  `oryx_taxonomy_events.csv`;
- `data/processed/` — `monthly_panel.csv`, `partial_month.csv` (yalnızca sağlama kontrolü), `quality_report.json/.md`,
  `build_meta.json`.

`outputs/` altında:

| Dosya | İçerik |
|---|---|
| `backtest_predictions.csv`, `backtest_metrics.csv` | Son 12 ayın geriye dönük test tahminleri ve (seri, ufuk, model) başına hata metrikleri (MAE, RMSE, MASE, sMAPE) |
| `model_comparison.csv` | Model karşılaştırması: kapsam (genel/ufuk/grup/kategori) × model başına ortalama ve medyan MASE, kazanılan hücre, naive'i yenme oranı, sıra |
| `forecasts_monthly.csv`, `forecasts_windows.csv` | Aylık tahminler (`units`) ve 1/3/5 aylık pencere toplamları |
| `enemy_spending_forecast.csv`, `own_loss_forecast.csv` | Düşman (yalnızca GS) ve kendi (Oryx-UA) tahmini değerleri, kategori ve TOPLAM satırları |
| `backtest_value.csv`, `backtest_value_summary.csv` | Parasallaştırılmış GS toplamının geriye dönük testi ve ufuk başına MAPE |
| `budget_need.csv`, `planner_context.json` | Pencere/kategori bazında ikame, tehdit ve toplam ihtiyaç; resmî bütçelerle makullük bağlamı |
| `allocation_W{W}_B{B}.csv`, `allocations_summary.csv`, `budget_sweep.csv` | Dağılım sonuçları, özet (durum, φ, gölge değer) ve bütçe taraması |
| `report.html`, `report.md`, `figures/*.png`, `run_summary.json` | Türkçe rapor (HTML kendi içinde bütündür), şekiller ve anahtar sayılar |
| `*_meta.json`, `run.log` | Karma zinciri kayıtları ve çalışma günlüğü |

## Sınırlılıklar

- GS rakamları Ukrayna Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır ve muhtemelen
  abartılıdır.
- Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir: bir alt sınırdır ve kaybın değil belgelenmenin tarihini
  yansıtır (toplu güncellemeler aylık akışlarda sıçramalar yaratır). Oryx yalnızca kendi kayıplarımız için
  kullanıldığından ikame ihtiyacı da bir alt sınır niteliğindedir; düşman tarafı yalnızca GS'ye dayanır ve bağımsız bir
  kaynakla karşılaştırılmaz. Seri başlangıç düzeltmelerinden sonra Oryx'in
  muharebe İHA'sı sayıları çok küçüktür; bu yüzden kendi İHA ikame ihtiyacı neredeyse sıfırdır ve İHA/EW bütçesi
  neredeyse tamamen tehdit tarafından gelir.
- Birim maliyetler ortalama örtük değerlerdir (Forbes Ukraine temelli toplamlar); İHA birim maliyeti çok belirsizdir.
  Kendi kayıplarımıza da aynı ortalamalar uygulanır. Personel maliyeti yalnızca imza primini kapsar.
- `threat_map` ve κ politika varsayımlarıdır (rev. 4b: düşmanın araç kayıpları yarı yarıya İHA/EW ve ateş desteğine
  eşlenir; lojistik ihtiyacı yalnızca ikameden gelir).
- Mühimmat, yakıt, maaşlar ve dış yardım modellenmez; özel teçhizat ve insansız kara araçları fiyatlanmamıştır.
- 2026'daki yapısal kırılmalar (özellikle GS İHA ve araç serileri) geçmişe dayalı modellerin güvenilirliğini azaltır.
- Tahminler tek bir değerdir (tahmin aralığı yoktur); olası hata büyüklüğü için raporun 5. bölümündeki geriye dönük
  test hatalarına bakılabilir. LightGBM tüm seriler için kullanılır, ancak her ufuk/grup/kategoride en iyi model
  olmayabilir (güncel karşılaştırma raporun 5. bölümündedir).
- RUS 2027 savunma bütçesi taslaktır; UKR 2027 ayları için 2026 bütçesi vekil olarak kullanılır. Resmî bütçe
  karşılaştırmaları yalnızca makullük bağlamıdır.
- Sonuçlar tahmine dayalı ve korelasyoneldir; nedensel bir iddia içermez.
