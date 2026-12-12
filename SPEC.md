# SPEC — `sbai`: War-data–driven enemy spending forecast & own budget need

Author: orchestrator. Audience: the coder agent (implements this to the letter) and the reviewer agent (audits against it).
Project root: `/home/claude/savas_butce_ai`. Python package: `sbai` (in `src/sbai`).

## 0. What the system does

War: Russia–Ukraine (full-scale phase, from 2022-02-24). Enemy = RU, own side = UA (configurable labels only).
One forecast period = one calendar month.

1. Ingest REAL daily war data: (a) Ukrainian General Staff (GS) daily cumulative claims of Russian losses,
   (b) Oryx visually-confirmed equipment losses of both sides (daily snapshots by equipment type); rev. 9: only the
   own side's (UA) Oryx series are modelled — the enemy's losses come from GS only (§20).
2. Build a monthly panel of loss/expenditure flows per (source, side, category).
3. Compare forecasting models (baselines, ETS, a global LightGBM model, an ensemble) in a rolling-origin backtest
   over the last 12 months, and forecast every series 1..5 months ahead with ONE model, LightGBM (rev. 6: no per-series
   model selection, no prediction intervals, a single scenario).
4. Convert forecast units into money with documented unit costs → "what the enemy will spend/lose on what,
   and how much" for the next 1, 3 and 5 months.
5. Budget planner: own required budget per own capability category = replacement of own forecast losses +
   threat-response to the enemy's forecast spending (κ × mapped enemy value).
   This per-category need (W = 1, 3, 5 months) is the final deliverable (rev. 10, §21).
6. (Removed in rev. 10: the LP budget optimizer — with no fixed budget there is nothing to allocate.)
7. Produce a Turkish HTML/Markdown report, CSV outputs, and a CLI.

## 1. Hard rules (violating any of these is a critical defect)

- **R1 — No synthetic data.** Never generate, simulate, sample, interpolate, impute or invent data values anywhere
  (code, tests, fixtures, examples). Every number used for training, evaluation, costing or reporting must come from
  (a) the two fetched raw sources, or (b) the curated reference files in `config/reference/`.
  Tests must use the real fetched data (skip with a clear message if `data/raw` is missing). No `numpy.random`,
  no `random` module, no `sklearn.datasets`, no faker in `src/`. (LightGBM's `random_state` parameter is allowed.)
  Missing values stay missing (NaN) — they are never filled with made-up numbers.
- **R2 — Provenance.** Every raw file is recorded in `data/raw/MANIFEST.json` with repo URL, commit SHA, commit date,
  fetch time and sha256.
- **R3 — Tools.** Do NOT use any memory tools (`mcp__memory__*`) or past-conversation tools (conversation search,
  recent chats, read conversation). Do not do web research. Network use is limited to `git` against the two repos
  below and `pip install`.
- **R4 — Untrusted data.** Downloaded repos live only under `data/raw/<source_id>/`. Never execute, import or `cd`
  into anything there to run tools. Run Python as `python -I -m sbai ...` (install the project in editable mode).
- **R5 — Reference files are read-only.** `config/reference/*` and `SPEC.md` are owned by the orchestrator. If you
  believe one is wrong, report it; do not edit it.
- **R6 — Determinism.** Same inputs → same outputs. Fixed seeds via config; `deterministic: true` for LightGBM.
- **R7 — Fail loudly.** Unknown category names, schema violations, missing month-ends inside a series, NaNs inside a
  series range, solver failures → raise with a clear message. No silent drops.
- **R8 — Follow the spec.** If something here is impossible or ambiguous, stop and report instead of improvising.

## 2. Environment

- Python 3.13. Installed: pandas, numpy, scikit-learn, matplotlib, pyyaml, statsmodels 0.15, lightgbm 4.7, pytest.
  Install the project: `pip install --break-system-packages -e .` (setuptools, `src/` layout, `pyproject.toml`).
- GitHub works through an anonymous git proxy: always prefix git with `GIT_LFS_SKIP_SMUDGE=1`, use generous timeouts
  (600 s), never run two clones of the same repo in parallel; on HTTP 429 sleep 5 s and retry exactly once.
  The GitHub REST API is NOT available for these repos — use git only.
- Use `subprocess.run([...], check=True, timeout=..., capture_output=True, text=True)` (list args, never `shell=True`).

## 3. Repository layout

```
savas_butce_ai/
  pyproject.toml
  README.md                      # Turkish (Stage 3)
  SPEC.md                        # read-only
  config/default.yaml            # provided; read-only
  config/reference/              # provided; read-only
      eslestirmeler.yaml  birim_fiyatlar.csv  minfin_kayip_toplamlari.csv  resmi_butceler.csv
  src/sbai/
      __init__.py  __main__.py  komut_satiri.py  ayarlar.py  yardimci.py
      veri_indirme.py  genelkurmay_okuma.py  oryx_okuma.py  aylik_panel.py
      model_girdileri.py  tahmin_modelleri.py  model_testi.py  kayip_tahmini.py
      maliyet_hesabi.py  butce_ihtiyaci.py  rapor.py         # optimizer.py removed in rev. 10
  tests/                         # pytest
  data/raw/  data/interim/  data/processed/
  outputs/  outputs/figures/
```

Month keys are strings `YYYY-MM` in all CSV outputs. Money is in **USD millions** (`usd_m`) everywhere.

## 4. Stages

- **Stage 1:** §5 fetch, §6 GS ingest, §7 Oryx ingest, §8 panel + quality report, CLI `fetch`, `build`; tests T1–T5.
- **Stage 2:** §9 features, models, backtest + model comparison, final forecast; CLI `backtest`, `forecast`; tests T6–T7.
- **Stage 3:** §10 costing, §11 planner, §13 report, §14 CLI `plan`, `report`, `all` (§12 optimizer removed, rev. 10),
  README (Turkish); tests T8–T11.

After each stage: run the commands, run `pytest -q`, return the stage report (§16), then STOP and wait.

## 5. Fetch — `python -I -m sbai fetch [--latest] [--force]`

Sources (from `config/default.yaml`):

| id | repo | pinned commit | what |
|---|---|---|---|
| `gs_petroivaniuk` | https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset | `470f2f77a4369c0e41120977bf853d931e7b1303` | 3 JSON files under `data/` |
| `oryx_leedrake5` | https://github.com/leedrake5/russia-ukraine | `0156a54741dc097452d2a3037fe05705e3903a85` | `data/byType/*.csv` only (sparse) |

Target dirs: `data/raw/gs_petroivaniuk/`, `data/raw/oryx_leedrake5/`. Default = pinned commit; `--latest` = remote HEAD.
Idempotent: if the dir exists, its `remote.origin.url` matches (case-insensitive) and HEAD equals the wanted commit,
reuse it. Otherwise fail with a message, unless `--force`, which deletes that dir and re-fetches.

GS:
1. `git clone --depth 1 <url> <dir>`
2. if HEAD ≠ wanted: `git -C <dir> fetch --depth 1 origin <sha>` then `git -C <dir> checkout --detach <sha>`.

Oryx (sparse, partial clone):
1. `git clone --depth 1 --filter=blob:none --no-checkout <url> <dir>`
2. `git -C <dir> sparse-checkout init --no-cone`; write exactly `/data/byType/\n` to `<dir>/.git/info/sparse-checkout`
3. if wanted ≠ HEAD: `git -C <dir> fetch --depth 1 --filter=blob:none origin <sha>`
4. `git -C <dir> checkout --detach <wanted>`
5. if the number of `data/byType/*.csv` < `min_expected_files` (1700): run `git -C <dir> read-tree -mu HEAD`, re-count, fail if still short.

Manifest `data/raw/MANIFEST.json`:
```json
{"generated_at_utc": "...",
 "sources": [{"id": "...", "repo_url": "...", "commit_sha": "<40 hex>", "commit_date_iso": "...",
              "fetched_at_utc": "...", "fetch_mode": "pinned|latest",
              "files": [{"path": "data/raw/<id>/<relpath>", "sha256": "...", "bytes": 0}]}]}
```
GS: the 3 configured files. Oryx: every `data/byType/*.csv`, sorted by path.

## 6. GS ingestion (part of `build`)

Inputs: `russia_losses_equipment.json`, `russia_losses_personnel.json` (lists of daily cumulative records with key
`date`), `russia_losses_equipment_correction.json` (list of dated correction deltas).
Validate: dates parse as ISO, are unique and sorted; values are numbers or absent.

Daily cumulative per canonical category `c` (`mappings.gs_fields`):
- value(d) = sum of `primary` fields if **all** primary fields are present (non-null) on d;
  else, if `fallback` is defined and all fallback fields are present, sum of fallback fields; else NaN.
- `add_if_present` fields are added when present (treated as 0 when absent).
- Personnel comes from the personnel file (field `personnel`); equipment from the equipment file.

Month-end cumulative: for month M, `cum_end(M)` = value on the latest record date `d_M` with
`month_end(M) − tolerance ≤ d_M ≤ month_end(M)` (tolerance = `panel.month_end_tolerance_days` = 3); NaN if none.

Monthly flow for M (start_month ≤ M ≤ end_month):
`raw_value(M) = cum_end(M) − cum_end(M−1) − Σ corrections[c] with d_{M−1} < correction_date ≤ d_M`
(correction field names mapped by `mappings.gs_correction_fields`; several fields may map to one canonical category).
If either cum_end is NaN → the flow is NaN (category not available yet). A series starts at its first non-NaN month.
`value = max(raw_value, 0)`; every clipped month is recorded in the quality report.

Output `data/interim/rusya_aylik_kayip_gs.csv`: `source,side,category,month,value,raw_value,corrections_applied`
(`source=gs`, `side=RU`). Also save `data/interim/rusya_gunluk_kumulatif_gs.csv` (date × category).

Expected sanity values (pinned data): months 2022-03…2026-10 for most categories; `tank` 2022-03 = 464;
`personnel` 2022-03 = 12200; `uav` 2026-10 = 50566; `cruise_missile` starts 2022-06; `special` starts 2022-04;
`ugv` starts 2026-06.

## 7. Oryx ingestion (part of `build`)

For each file `data/byType/YYYY-MM-DD.csv` (date from the filename is authoritative; files must form a contiguous
daily sequence — if a gap exists, the next day's diff spans the gap; log it):
- Read as strings; required columns `country`, `equipment_type`, `type_total`. Normalise the type name:
  lowercase, collapse whitespace runs (including newlines) to a single space, strip.
- Skip (and count in the quality report): empty names; names starting with `losses`; names in `oryx_known_garbage`;
  names mapped to `null` in `oryx_types`.
- **Unknown names** (not in `oryx_types`, not skipped above) → collect (country, name, first/last date, n_days,
  max total) and **raise**.
- `type_total` → int (accept "12" or "12.0"); otherwise raise. Unknown country → raise.
- Duplicate (country, name) inside one file → keep the **max** `type_total`; count duplicates.
- side = `oryx_country_to_side[country]`.

Daily canonical flow for side s, category c, day t (from the 2nd file on):
- `types_t` = set of raw names of category c present on day t; `cum_c(t)` = Σ totals over `types_t`.
- If `types_t == types_{t−1}`: `flow = cum_c(t) − cum_c(t−1)`.
- Else (**taxonomy change**: renames, removals, new lists): `d_cont = Σ_{r ∈ types_t ∩ types_{t−1}} (total_r(t) − total_r(t−1))`
  and **`flow = max(d_cont, 0)`** (rev. 2 — **superseded by §17.3 rev. 4**). Write an event row: `side,category,date,d_sum,d_cont,flow,new_types,gone_types`
  where `d_sum = cum_c(t) − cum_c(t−1)`. (Rationale verified on the real data: on these days `d_sum` contains artifacts
  such as −144 for RU uav on 2022-11-15 and +53 for a newly created list on 2022-08-13; a negative `d_cont` means items
  were moved out of a continuing list into a new list of the same category (e.g. RU afv 2022-05-07: −13), which is a
  reorganisation, not a negative loss — hence the floor at 0.)
- Monthly `raw_value(M)` = Σ daily flows of days in M; `value = max(raw_value, 0)` (log clips).
- Series start: the first month M ≥ start_month such that category c (side s) has ≥ 1 raw type present on the day
  before the first day of M. Months before the start are absent (not 0).

Outputs: `data/interim/oryx_gunluk_kayip_akisi.csv` (`side,category,date,flow`), `data/interim/ukrayna_aylik_kayip_oryx.csv`
(`source,side,category,month,value,raw_value`, `source=oryx`), `data/interim/oryx_sinif_degisiklikleri.csv`.

## 8. Panel — `python -I -m sbai build`

- `series_id = f"{source}:{side}:{category}"`, e.g. `gs:RU:tank`, `oryx:UA:afv`.
- `end_month = auto` → min over sources of the source's last complete month. GS: latest M with a record within
  tolerance of month_end(M). Oryx: latest M with a file for month_end(M). Expected: `2026-10`.
- **Series start overrides (rev. 2):** `panel.series_start_overrides` (config) maps series_id → first month to keep.
  Months before the override are dropped from the panel (and from everything downstream); log them in the quality
  report. Reason: Oryx split its combined UAV list into reconnaissance (excluded) and combat lists on 2022-11-15 (RU)
  and 2023-03-27 (UA), so earlier months of `oryx:*:uav` use a different definition. **Rev. 8:** the Oryx UAV
  types are mapped to null, so `oryx:*:uav` no longer exist and the override list is empty (combat-UAV counts were
  near zero: RU 22, UA 12 over the whole panel; the reconnaissance list stopped on 2026-05-03).
- Rows only for months in [series start, end_month]; any NaN inside that range → raise.
- `eligible = n_months ≥ forecast.min_history_months` (24). Expected ineligible: `gs:RU:ugv`.
- Write `data/processed/aylik_kayip_paneli.csv`: `series_id,source,side,category,month,value,raw_value,eligible`.
- Write `data/processed/yarim_ay_kontrolu.csv`: for the month after end_month (e.g. 2026-11), each series' flow so far
  and the number of days covered (GS: cum at last record − cum_end(end_month) − corrections; Oryx: Σ daily flows).
  Used only as a sanity check in the report — never for training or evaluation.
- Write `data/processed/veri_kalite_raporu.json` and `.md`: per source (date range, n records, missing dates);
  per series (start, end, n_months, eligible, n_clipped, total); taxonomy events (count + rows); duplicates;
  skipped/garbage counts; corrections applied per category; and an informational "level shift" table:
  ratio = mean(last 6 months) / mean(the same 6 calendar months one year earlier), NaN if undefined.

## 9. Forecasting

### 9.1 Notation
Series i has months `start_i … end_month`; `y_{i,t} ≥ 0`. An origin T means: only data with month ≤ T may be used.
`ma3_{i,t}` = mean of the available values among `y_{i,t−2..t}` (≥ 1 value).

### 9.2 Candidates (forecast of `y_{i,T+h}`, h = 1..5)
- `naive`: `y_{i,T}`
- `ma3`: `ma3_{i,T}`
- `snaive12`: `y_{i,T+h−12}` if that month ≥ start_i, else fall back to `naive` (flag `snaive_fallback`).
- `ets`: statsmodels `ExponentialSmoothing(log1p(y_{start..T}), trend='add', damped_trend=True, seasonal=None,
  initialization_method='estimated').fit(optimized=True)`; take the h-step forecast, `expm1`, clip at 0.
  If the fit raises, or the result is non-finite, or it exceeds 10 × max(history) → use `ma3` (count fallbacks).
  Suppress statsmodels warnings.
- `lgbm`: global direct model per horizon h (§9.3).
- `ens`: arithmetic mean of the `ets`, `lgbm` and `ma3` forecasts.

### 9.3 LightGBM (one model per (origin T, horizon h))
Training rows: every eligible series i and month t with `t ≥ start_i + 2` and `t + h ≤ T`.
Target: `z = log1p(y_{i,t+h}) − log1p(ma3_{i,t})`. Prediction: `ŷ = clip0(expm1(ẑ + log1p(ma3_{i,T})))`.
Features at (i, t), computed from data ≤ t only (NaN where unavailable):
- `lag1..lag6` = `log1p(y_{i,t−k+1})`, k = 1..6
- `ma3_l, ma6_l, ma12_l` = log1p(mean of the last 3/6/12 available values; needs ≥1/≥3/≥6 values)
- `std6` = population std of log1p(y) over the last 6 months (≥ 3 values)
- `mom1 = lag1 − lag2`, `mom3 = lag1 − lag4`, `dev6 = lag1 − ma6_l`
- ~~`tgt_month_sin`, `tgt_month_cos`~~ — **removed in rev. 3.** Reason: on the selection window `snaive12` is ~3× worse
  than `naive` for GS (no exploitable annual seasonality), and with < 5 annual cycles a tree model uses calendar
  features to memorise one-off regime shifts that happened to fall in certain months (observed: the Feb–Mar 2026 GS
  uav/vehicles surge produced spurious rising h = 4–5 forecasts for Feb–Mar 2027). Seasonality remains testable through
  the `snaive12` candidate.
- `category` (pandas Categorical with the fixed sorted list of all categories), `group` (Categorical:
  `gs_RU`, `oryx_UA`; rev. 9 — `oryx_RU` removed)
- `x_gs_personnel_lag1`, `x_gs_personnel_mom3`, `x_gs_artillery_lag1`, `x_gs_uav_lag1` (from the GS series at t)
- `x_pair_lag1` (rev. 9): the other side of the same fight in the same category: for `gs:RU:c` → log1p(`oryx:UA:c`
  at t); for `oryx:UA:c` → log1p(`gs:RU:c` at t); NaN if the pair series does not exist (e.g. `personnel`,
  `cruise_missile`, `ugv` are GS-only).
Model: `lightgbm.LGBMRegressor(**config.forecast.lgbm)`. Ineligible series: excluded from training; forecast = `ma3`.

### 9.4 Backtest — `python -I -m sbai backtest` (rev. 6)
- Origins: the last `test_window_months` (12) months before end_month: T = `end_month − 12 … end_month − 1`
  (2025-10 … 2026-09 for end_month 2026-10). For each T and h with `T + h ≤ end_month`, for every eligible series with
  `T − start_i + 1 ≥ min_history`: compute **all** candidates from data ≤ T only. LightGBM is retrained for every
  (T, h) on rows with `t + h ≤ T`. Points per series: 12, 11, 10, 9, 8 for h = 1..5. There is no selection/test split.
- `outputs/model_testi_tahminleri.csv`: `series_id,origin,h,target_month,model,pred,actual,scale,flags`.
- Metrics per (series, h, model): n, MAE, RMSE, MASE, sMAPE, mean log error (`log1p(a) − log1p(p)`).
  MASE: per point `|a − p| / scale`, `scale` = mean |y_t − y_{t−1}| over the series' months ≤ origin (1.0 if 0).
  sMAPE per point `2|a−p|/(|a|+|p|)`, 0 when both are 0.
  `outputs/model_testi_hatalari.csv`: `series_id,group,h,model,n,mae,rmse,mase,smape,mean_log_error`.
- Runtime target: < 10 minutes (≈ 15 s in practice).

### 9.5 Model comparison — `outputs/model_karsilastirmasi.csv` (rev. 6; replaces model selection)
A **cell** is one (series, h). For each scope ∈ {`overall` (key `all`), `horizon` (key `1`..`5`), `group` (key
`gs_RU`/`oryx_UA`), `category` (key = category)} and each model, over the cells of that key:
`n_points` (Σ n), `n_cells`, `mase_mean`, `mase_median` (of the cells' MASE), `wins` (cells where the model has the
lowest MASE; ties |Δ| < 1e-12 → the simpler model in the order of `forecast.candidates` = naive, ma3, snaive12, ets,
lgbm, ens), `win_share = wins / cells`, `beats_naive_share` (share of cells with MASE < naive's; NaN for naive), `rank`
by `mase_mean` within (scope, key) (1 = best; ties → simpler model). Columns:
`scope,key,model,n_points,n_cells,mase_mean,mase_median,wins,win_share,beats_naive_share,rank`. The overall ranking is
logged. The comparison is informational only: it does not choose the final model.

### 9.6 Final forecast — `python -I -m sbai forecast` (rev. 6)
Origin = end_month. `forecast.final_model: lgbm` — for **every** eligible series and h = 1..5 the LightGBM direct model
of horizon h trained on all eligible rows with `t + h ≤ end_month` (§9.3). Ineligible series (history <
min_history_months; currently only `gs:RU:ugv`): `model = ma3_fallback`, `units = ma3`, flag `insufficient_history`.
One value per series-month (no intervals). `forecast` reads only the panel (not the backtest outputs).
One file per side (rev. 11): `rusya_*` holds only the `gs:RU:*` rows (enemy), `ukrayna_*` only the `oryx:UA:*` rows
(own side); concatenated (Rusya first) they give exactly the former single table.
- `outputs/rusya_kayip_tahmini_aylik.csv`, `outputs/ukrayna_kayip_tahmini_aylik.csv`: `series_id,source,side,category,origin,h,target_month,model,units,eligible,flags`
- `outputs/rusya_kayip_tahmini.csv`, `outputs/ukrayna_kayip_tahmini.csv`: `series_id,source,side,category,origin,window,units,eligible` with
  `units = Σ_{h=1..W}` of the monthly values for W ∈ (1, 3, 5).

(Rev. 1–5 §9.5 model selection and §9.6 split-conformal intervals were **removed in rev. 6**, together with the config
keys `tie_break_order`, `min_selection_points`, `interval_quantiles`, `min_residuals_for_series_interval`,
`conformal_window` and the outputs `model_selection.csv`, `backtest_intervals.csv`, `backtest_metrics_group.csv`.)

## 10. Costing

- Unit costs from `birim_fiyatlar.csv` (`unit_cost_usd_m`, `priced`). Unpriced categories → money NaN, excluded from
  money totals and flagged.
- For every window row: `value_usd_m = units × unit_cost`; `value_low_usd_m / value_high_usd_m = value_usd_m ×
  sensitivity_multipliers` (0.5 / 1.5).
- `outputs/rusya_kayip_degeri.csv`: for `gs:RU:*` only (rev. 9), per window W and category:
  `source,side,window,category,series_id,units,unit_cost_usd_m,value_usd_m,value_low_usd_m,value_high_usd_m,priced,
  eligible,flags`, plus one `TOTAL` row per (source, W) summing priced rows.
- `outputs/ukrayna_kayip_degeri.csv`: same for `oryx:UA:*`.
- `outputs/model_testi_dolar_degeri.csv`: for each backtest (origin, h) where all priced `gs:RU` series have a prediction:
  monetized total actual vs. predicted, for (a) the final model `lgbm` and (b) `naive`
  (`pred_lgbm_usd_m`, `pred_naive_usd_m`, `ape_lgbm`, `ape_naive`; `ape = |pred − actual| / actual`).
  `model_testi_dolar_ozeti.csv`: MAPE per h for both (`h,n_points,mape_lgbm,mape_naive`).

## 11. Planner — `python -I -m sbai plan [--window W]`

- κ: if `auto` → `UKR sipri_milex(kappa_year) / RUS sipri_milex(kappa_year)` from `resmi_butceler.csv`
  (expected 84.1 / 190 = 0.442632).
- For W ∈ report_windows (single scenario, rev. 6):
  - `enemy_value_c = value_usd_m` (window W) of `gs:RU:c`, priced only (rev. 9: always GS; `planner.enemy_source`
    removed — its presence in the config raises)
  - `own_value_c = value_usd_m` (window W) of `oryx:UA:c`, priced only
  - `replacement_j = Σ_{c: replacement_map[c] = j} own_value_c`
  - `threat_j = κ × Σ_c threat_map[c][j] × enemy_value_c`
  - `need_j = replacement_j + threat_j`, `share_j = need_j / Σ_j need_j`
- `outputs/ukrayna_butce_ihtiyaci.csv`: `window,category_id,name_tr,replacement_usd_m,threat_usd_m,need_usd_m,share,kappa`
  (rev. 9: `enemy_source` column removed)
- `outputs/butce_hesap_baglami.json` (plausibility context only):
  - enemy official budget per target month: RUS `national_defence` of the target month's year / 12
    (2026 → 12121.0 bn RUB budget law; 2027 → 17100 bn RUB draft — mark the status), converted with FX 84.411 RUB/USD;
    per window: official enemy budget for the window vs. forecast enemy value (`forecast_enemy_value_usd_m`, ratio);
  - own official budget: UKR 2026 `defence_security_usd` 97.6 bn USD / 12 per month (2026 used as proxy for 2027 months,
    flagged); own need per window (`need_usd_m`) and `ratio_need_to_official`.

## 12. Optimizer — removed (rev. 10)

The LP budget allocation step (`optimize`, example budgets, budget sweep, `allocation_W*_B*.csv`,
`allocations_summary.csv`, `budget_sweep.csv`, `optimize_meta.json`, the `optimizer:` config section) was removed by
design: the deliverable is the per-category need of §11; with no fixed budget there is nothing to allocate (§21).

## 13. Report — `python -I -m sbai report`

Turkish. Self-contained `outputs/rapor.html` (inline CSS, figures embedded as base64 PNG) and `outputs/rapor.md`
(figures referenced from `outputs/figures/`). matplotlib Agg backend, DejaVu Sans. Turkish number format in the report
(thousands `.`, decimal `,`); money as "milyon USD" with 1 decimal and totals also in "milyar USD".
Sections, in this order:
1. **Yönetici özeti** — for W = 1, 3, 5: enemy forecast total value and top-3 categories; own need total and
   category shares; a short interpretation stating that the result is the per-category need for W = 1/3/5 (rev. 10).
2. **Veri kaynakları ve doğrulama** — table from MANIFEST (source, repo, commit, commit date, files, date range);
   unit-cost table (category, cost, derivation, source); official budget rows used; the sentence
   "Bu çalışmada sentetik, simüle edilmiş veya uydurulmuş veri kullanılmamıştır." plus how this is verified (T1, T11).
3. **Veri kalitesi** — series table (start, months, eligible, clipped), taxonomy events (count + examples),
   level-shift table (flag GS `uav` and `vehicles` increases in 2026), series-start overrides, and a partial-month
   sanity check: for each GS series, `pace = flow_so_far / (forecast(h=1) × days_covered / days_in_month)` (display only;
   label it "Kasım ilk N gün temposu / tahmin").
4. **Yöntem** — candidates, features, direct multi-horizon, LightGBM as the single final model, the 12-month backtest.
5. **Model karşılaştırması** (rev. 6) — from `model_karsilastirmasi.csv`: overall ranking table (model, ortalama MASE,
   medyan MASE, kazandığı hücre sayısı, Naive'i yenme oranı), best model per horizon, per group; 3–5 "bulgular" bullets
   generated only from the numbers; one sentence that the final forecast uses LightGBM for all series as the project's
   main model; monetized total backtest MAPE per h (lgbm vs naive).
6. **Düşman harcama tahmini** — per W: table (category, units, unit cost, value, low–high cost sensitivity) for GS
   (the only enemy source, rev. 9; no Oryx-RU comparison); mark rows where `forecast(h=5) / y(end_month)` is > 1.5 or < 0.67 as
   "güçlü değişim öngörüsü"; stacked-bar chart of value by category for W = 1, 3, 5; line charts (last 24 months +
   the LightGBM forecast for h = 1..5, no band) for the top-4 enemy categories by W = 5 value.
7. **İhtiyaç bütçesi** — per W: replacement, threat, total, share by own category; stacked-bar chart;
   plausibility context from `butce_hesap_baglami.json`.
8. **Varsayımlar ve sınırlılıklar** — must include: GS numbers are Ukrainian official claims (likely overstated);
   Oryx is a visually confirmed lower bound and reflects documentation dates (batch updates); unit costs are average
   implied values from Forbes-Ukraine-based totals (minfin), the UAV cost is highly uncertain; personnel cost covers the
   sign-on bonus only; `threat_map` and κ are policy assumptions; ammunition, fuel, salaries and aid are not modelled;
   2026 structural shifts; single-value forecasts (no intervals); no causal claims.
9. **Nasıl çalıştırılır** — CLI commands.
Also write `outputs/calistirma_ozeti.json` with the key numbers (end_month, n_series, final_model, backtest origins, overall
model comparison, best model per h, monetized backtest MAPE per h, enemy totals per W, own need per W, κ).
Figures: `fig1_dusman_deger.png`, `fig2_tahmin_top4.png`, `fig3_ihtiyac.png` (rev. 10: the allocation and sweep
figures 4–6 and the former section 8 were removed).

## 14. CLI — `python -I -m sbai <command> [--config config/default.yaml]`

`fetch [--latest] [--force]`, `build`, `backtest`, `forecast`, `plan [--window W]`,
`report`, `all [--window W (default 3)] [--latest]` = fetch → build → backtest → forecast → plan → report
(rev. 10: no `optimize` command and no `--budget-usd-m` option);
finish with a short Turkish summary on stdout. Log to stdout and `outputs/run.log`. Each step reads earlier steps'
files from disk and fails with a clear message if they are missing.

## 15. Tests (pytest, in `tests/`, real data only; skip if `data/raw` is missing)

- **T1** manifest integrity: every listed file's sha256 matches; commit SHAs are 40-hex; Oryx files ≥ 1700.
- **T2** GS monthly reconciliation: recompute independently from the raw JSON (in the test) and check
  `raw_value = cum_end(M) − cum_end(M−1) − corrections(M)` for every series/month.
- **T3** Oryx name coverage: every normalised name in every file is mapped, garbage, empty, or starts with `losses`.
- **T4** Oryx taxonomy rule: recompute daily flows independently for `RU uav`, `RU vehicles`, `UA special`, `RU afv`,
  `UA uav`; equal to the ingest output; on non-event days the flow equals `d_sum`; on event days it equals `max(d_cont, 0)`.
- **T5** panel integrity: contiguous months per series, no NaN in range, values ≥ 0, end_month recomputed from raw
  matches, `gs:RU:ugv` ineligible, no `oryx:*:uav` series (rev. 8).
- **T6** no feature leakage: for origins {2024-02, 2025-06, end_month−1}: features at T from the full panel equal the
  features from the panel truncated at T (NaN-aware exact equality); every LightGBM training row for (T, h) has t + h ≤ T.
- **T7** (rev. 6) backtest: origins are exactly the last 12 months; every candidate for every eligible series and
  (T, h) with T + h ≤ end_month (12..8 points per series); no duplicate (series, origin, h, model); no leakage: the
  predictions of the first and last origin recomputed from the panel truncated at T are identical; the LightGBM
  feature list contains no calendar features; `model_karsilastirmasi.csv` agrees with an independent recomputation from
  `model_testi_hatalari.csv` (means, medians, wins, win/beats-naive shares, ranks).
- **T8** costing: `value = units × unit_cost` for priced, NaN for unpriced; minfin 2026-11-24 totals / GS cumulative
  (latest record ≤ 2026-11-24) within 0.5 % of `birim_fiyatlar.csv`.
- **T9** planner: Σ threat = κ × Σ enemy priced value (rel. tol 1e-9); Σ replacement = Σ own priced value.
- **T10** optimizer — removed in rev. 10 (no optimizer).
- **T11** static scan of `src/sbai/*.py`: forbid `np.random`, `numpy.random`, `import random`, `from random`,
  `sklearn.datasets`, `faker`.

## 17. Rev. 4 — reviewer-driven fixes (these statements SUPERSEDE earlier sections where they conflict)

17.1 **Fetch reuse (§5, R2).** Reusing an existing source dir additionally requires
`git -C <dir> status --porcelain --untracked-files=all` to be empty, and — if a previous MANIFEST exists for the same
commit — every file's sha256 to equal the previous MANIFEST entry. Otherwise fail with a clear message (unless `--force`).

17.2 **GS fields (§6, R7).** Every field of every GS record must be `date`, a field used by `gs_fields`
(primary/fallback/add_if_present), or listed in `mappings.gs_ignored_fields`; anything else → raise (list the fields,
files and first/last dates).

17.3 **Oryx daily flow rule (§7; replaces the rev. 2 rule).** For side s and day t, let `names_t(s)` = the set of all
valid normalised type names of side s on day t (mapped names, including those mapped to `null`; excluding empty,
`losses…` and garbage names). For category c:
- If `types_t == types_{t−1}`: `d = cum_c(t) − cum_c(t−1)`.
- Else: `d = Σ_{continuing r} (total_r(t) − total_r(t−1)) + Σ_{rename pairs} (total_new(t) − total_old(t−1))`, where a
  rename pair is `old ∈ gone_types`, `new ∈ new_types` with `mappings.oryx_renames[old] == new`.
- If `names_t(s) ≠ names_{t−1}(s)` (**side-level taxonomy change**, which includes every category-level change):
  `flow = max(d, 0)` for **every** category of side s; otherwise `flow = d`.
  (Evidence: on 2022-08-13 RU items moved from afv (−28) and vehicles (−11) into a new special list; on 2026-05-04,
  the day recon-UAV/UGV lists disappeared, UA vehicles fell by 57. These are reorganisations, not negative losses.
  Verified pure renames such as RU vehicles 2023-06-08 (+14) and RU naval 2023-09-13 (+2) are now counted.)
- Events CSV: one row per (side, category, date) where the category's types changed, or where the side-level floor
  changed the value; columns `side,category,date,side_level_change,d_sum,d_cont,d_rename,d,flow,new_types,gone_types`.

17.4 **Oryx month-end files (§7, R7).** A file must exist for month_end(M) for every M in [start_month − 1, end_month];
otherwise raise. Gaps between month ends are allowed: the next available day's diff spans the gap (log each gap).

17.5 **Panel overrides (§8).** An override for an unknown series_id, earlier than the natural start, or after
end_month → raise. Eligibility is computed **after** the overrides are applied.

17.6 **Atomic build and hash chain (§8, R2, R7).**
- `build` writes interim/processed outputs into temporary directories and replaces the old ones only after every
  validation passed (a failed build leaves no mixed state; old outputs stay intact).
- `build` writes `data/processed/build_meta.json` = {manifest_sha256 (of MANIFEST.json), panel_sha256, built_at_utc}.
- `backtest`, `forecast`, `plan`, `report` each write `outputs/<step>_meta.json` holding the sha256 of the
  inputs they consumed, and each step verifies before running that its inputs' hashes equal what their producers
  recorded (manifest → build → backtest → forecast → plan → report). Mismatch → raise "stale outputs: re-run
  `<step>`".

17.7 **Tests (§15).**
- **T4** recompute daily flows under 17.3 for **all** (side, category) pairs (22) and verify the duplicate rule (every
  duplicate group keeps the max; counts equal the quality report).
- **T5** additionally compares **every** panel series-month (`value`, `raw_value`) and every series start (incl.
  overrides) with an independent recomputation from the raw files (GS and Oryx), and checks eligibility after overrides.
- **T12 (new)** hash chain: copy the project's processed/output files into a temp dir, alter one byte of
  `aylik_kayip_paneli.csv` there, and check that the next step raises the "stale outputs" error.

17.7b **threat_map revision (rev. 4b).** In `eslestirmeler.yaml`, enemy `vehicles` now maps to `{uas_ew: 0.5, fires: 0.5}`
(interdiction by drones/EW and fires) instead of `{logistics: 1.0}`; the own logistics need now comes from replacement
only. Mention this policy assumption in report section 9.

17.8 **Report (§13) additions.**
- ~~Section 5: one-sided upper coverage of P90~~ (obsolete since rev. 6: no intervals). Was: one-sided upper coverage of P90 on the test window = share of test points with `actual ≤ p90`, per h
  (and in `calistirma_ozeti.json`). Say clearly what the empirical coverage means for the P90 budget scenario.
- Section 9: after the overrides, Oryx combat-UAV counts are tiny (RU 22 units in 47 months, UA 12 in 43), so the own
  UAV replacement need is ≈ 0 and the UAV/EW budget comes almost entirely from the threat side.
- Sections 3–4: describe the rev. 4 Oryx flow rule in one short paragraph.

## 18. Rev. 5 — final-audit fixes (SUPERSEDE earlier sections where they conflict)

18.1 **(Obsolete since rev. 6 — the backtest covers only the last 12 months and there is no selection window.)**
**No look-ahead in the test evaluation (§9.4/§9.5).** Let `S = end_month − test_window_months` (= 2025-10).
Selection window = backtest points with `target_month ≤ S`. **Test window = points with `origin ≥ S`** (so test targets
start at S + h). Points with `origin < S < target_month` belong to neither window and are excluded from selection, test
metrics, test coverage and the monetized backtest summary (they stay in `model_testi_tahminleri.csv` with
`window = 'excluded'`). Test points per series therefore are 12, 11, 10, 9, 8 for h = 1..5 — state this in the report.
Conformal pools are unchanged (§9.6: residuals with target ≤ origin, any window).

18.2 **Optimizer (§12).** Obsolete — the optimizer was removed in rev. 10 (§21).

18.3 **Hash chain covers configuration (§17.6).** Each step's `*_meta.json` also records the sha256 of every config and
reference file the step reads (`config/default.yaml`, `config/reference/eslestirmeler.yaml`, `birim_fiyatlar.csv`,
`resmi_butceler.csv`, `minfin_kayip_toplamlari.csv` — whichever that step reads), and every step verifies them like its
other inputs: a changed config/reference file after a step ran → the next step that depends on it raises "stale outputs:
re-run `<step>`" (`build` is the producer of the config hashes it reads; `plan` of unit costs/budgets/threat_map, etc.).
Rewrite the report §2 sentence about T12 so it is exactly true.

18.4 **Tests that can catch real bugs.**
- **T13 (new; rev. 6 form)** independent recomputation from `aylik_kayip_paneli.csv`: every backtest row's actual, scale
  (months ≤ origin only), naive / ma3 / snaive12 (incl. fallback flags), ens; per-(series, h, model) metrics; and every
  final forecast in `rusya_kayip_tahmini_aylik.csv + ukrayna_kayip_tahmini_aylik.csv` (LightGBM for every eligible series by an independent LightGBM fit, ma3 for
  ineligible ones) plus the window sums. (Do not import sbai's model/backtest code in the test.)
- Float comparisons in tests use tolerances (or `float_precision='round_trip'`), never exact equality on parsed floats.
- **T12** additionally: changing one config/reference file after `plan` makes `report` raise the stale error.

18.5 **Report (§13).**
- Section 1 (Yönetici özeti) adds one sentence: the need is ~97–98 % threat-driven and the UAV category is ~46 % of
  the enemy value at a highly uncertain unit cost, so the split of the need mainly reflects `threat_map`, κ and the UAV
  unit cost (state the actual computed percentages).
- Section 5 states the backtest origins (last 12 months) and the number of test points per h.

## 19. Rev. 6 — simplification (SUPERSEDES earlier sections where they conflict)

The project must be easy to explain, so:
- **One final model:** LightGBM (`forecast.final_model: lgbm`) forecasts every eligible series and every horizon
  (§9.6). Ineligible series keep the ma3 fallback.
- **No per-series model selection and no prediction intervals:** removed `model_selection.csv`,
  `backtest_intervals.csv`, `backtest_metrics_group.csv`, the conformal code and the related config keys.
- **Model comparison instead of selection:** the three candidate models (naive, ets, lgbm; rev. 7 — ma3, snaive12 and ens dropped) are backtested on the last 12 months only and compared in
  `model_karsilastirmasi.csv` (§9.5); the report presents the comparison in section 5 "Model karşılaştırması".
- **Single scenario everywhere:** plain column names (`units`, `value_usd_m`, `value_low_usd_m`, `value_high_usd_m`),
  no `scenario` column in `ukrayna_butce_ihtiyaci.csv`; no `planner.scenarios` config and no `--scenario` CLI option.

## 20. Rev. 9 — enemy from GS only, own side from Oryx only (SUPERSEDES earlier sections where they conflict)

- **Source rule:** the enemy's (Russia's) losses come ONLY from the GS series `gs:RU:*`; own (Ukraine) losses come ONLY
  from the Oryx series `oryx:UA:*`. No `oryx:RU:*` series exists in the panel, features, backtest, forecasts, costing
  tables, planner or report.
- **Config:** `panel.oryx_sides: [UA]` (validated: non-empty, no duplicates, every entry a side of
  `mappings.oryx_country_to_side`). `build` keeps only these sides when it turns Oryx daily flows into monthly series
  (`data/interim/ukrayna_aylik_kayip_oryx.csv`, the panel, `yarim_ay_kontrolu.csv`). The raw Oryx files contain both countries, so the
  daily flows (`oryx_gunluk_kayip_akisi.csv`) and taxonomy events are still computed for **both** sides (raw-data
  verification, T4); the quality report (`oryx_sides`: kept / dropped / note) and the log say so.
- **Features (§9.3):** `group` ∈ {`gs_RU`, `oryx_UA`}; `x_pair_lag1`: `gs:RU:c` ↔ `oryx:UA:c` (NaN if the pair series
  does not exist). The 20 feature names are unchanged.
- **Costing / planner (§10, §11):** `rusya_kayip_degeri.csv` has GS rows only; `planner.enemy_source` and the
  `enemy_source` column of `ukrayna_butce_ihtiyaci.csv` are removed; `planner.own_source` stays `oryx`.
- **Report (§13):** no Oryx-RU totals, text or comparison table; groups only `gs_RU` and `oryx_UA`;
  `calistirma_ozeti.json` `enemy_total_value_usd_m` has only `gs`.
- **Tests:** T4 still recomputes the daily flows/events of all 20 raw (side, category) pairs, checks monthly rows only
  for `panel.oryx_sides` and that the other sides have none; T5 asserts no `oryx:RU:*` series and
  `(source, side)` ∈ {(gs, RU), (oryx, UA)}; T8/T9 enemy = GS only; T13 recomputes the features with the new pair rule.

## 21. Rev. 10 — LP allocation step removed (SUPERSEDES earlier sections where they conflict)

- **Decision:** the linear-programming budget allocation step was removed by design. The deliverable is the budget
  need per own category (`outputs/ukrayna_butce_ihtiyaci.csv`, §11) for the 1/3/5-month windows:
  need_j = replacement of own (Oryx UA) forecast losses × unit cost + κ × enemy (GS RU) forecast loss value mapped to
  own categories via `threat_map`. With no fixed budget there is nothing to allocate.
- **Removed:** `src/sbai/optimizer.py`; CLI `optimize` and `all --budget-usd-m`; the `optimizer:` config section;
  `scipy` as a direct dependency; outputs `allocation_W*_B*.csv`, `allocations_summary.csv`, `budget_sweep.csv`,
  `optimize_meta.json`; report section 8 "Verilen bütçeyle optimal dağılım" and figures `fig4_dagilim_W3.png`,
  `fig5_tarama_acik.png`, `fig6_tarama_karsilama.png`; the allocation table/text in the executive summary;
  `example_allocation` in `calistirma_ozeti.json`; test T10.
- **Unchanged:** build, backtest, forecast, costing and planner (their CSV outputs are identical). The hash chain is
  manifest → build → backtest → forecast → plan → report; T12 checks that `report` raises the stale error.
- **Report:** sections 1–7 as before (section 1 states that the result is the per-category need for W = 1/3/5),
  then 8 "Varsayımlar ve sınırlılıklar" and 9 "Nasıl çalıştırılır"; figures 1–3 only.

## 22. Rev. 11 — readable Turkish file and module names (SUPERSEDES earlier sections where they conflict)

- **Decision:** every data table, output and code module got a self-explaining Turkish name (ASCII only, no
  ş/ğ/ü/ı/ö/ç). Earlier sections were updated in place; the contents and columns of every table are unchanged.
- **Split:** the final forecasts are written per side: `rusya_kayip_tahmini[_aylik].csv` (enemy, GS) and
  `ukrayna_kayip_tahmini[_aylik].csv` (own side, Oryx). Costing, planner and report read both files
  (`yardimci.read_forecasts`); T8/T13 check that each file holds only its own side.
- **Unchanged:** the CLI commands (`fetch`, `build`, `backtest`, `forecast`, `plan`, `report`, `all`), the step meta
  files (`build_meta.json`, `<step>_meta.json`), `run.log`, `config/default.yaml`, the config keys and all columns.

| old name | new name |
|---|---|
| `src/sbai/cli.py`, `config.py`, `utils.py` | `komut_satiri.py`, `ayarlar.py`, `yardimci.py` |
| `fetch.py`, `ingest_gs.py`, `ingest_oryx.py` | `veri_indirme.py`, `genelkurmay_okuma.py`, `oryx_okuma.py` |
| `panel.py`, `features.py`, `models.py` | `aylik_panel.py`, `model_girdileri.py`, `tahmin_modelleri.py` |
| `backtest.py`, `forecast.py` | `model_testi.py`, `kayip_tahmini.py` |
| `costing.py`, `planner.py`, `report.py` | `maliyet_hesabi.py`, `butce_ihtiyaci.py`, `rapor.py` |
| `config/reference/mappings.yaml`, `unit_costs.csv` | `eslestirmeler.yaml`, `birim_fiyatlar.csv` |
| `config/reference/official_budgets.csv`, `minfin_cost_totals.csv` | `resmi_butceler.csv`, `minfin_kayip_toplamlari.csv` |
| `data/interim/gs_daily_cumulative.csv`, `gs_monthly.csv` | `rusya_gunluk_kumulatif_gs.csv`, `rusya_aylik_kayip_gs.csv` |
| `data/interim/oryx_daily_flows.csv`, `oryx_monthly.csv` | `oryx_gunluk_kayip_akisi.csv`, `ukrayna_aylik_kayip_oryx.csv` |
| `data/interim/oryx_taxonomy_events.csv` | `oryx_sinif_degisiklikleri.csv` |
| `data/processed/monthly_panel.csv`, `partial_month.csv` | `aylik_kayip_paneli.csv`, `yarim_ay_kontrolu.csv` |
| `data/processed/quality_report.json/.md` | `veri_kalite_raporu.json/.md` |
| `outputs/backtest_predictions.csv`, `backtest_metrics.csv` | `model_testi_tahminleri.csv`, `model_testi_hatalari.csv` |
| `outputs/model_comparison.csv` | `model_karsilastirmasi.csv` |
| `outputs/backtest_value.csv`, `backtest_value_summary.csv` | `model_testi_dolar_degeri.csv`, `model_testi_dolar_ozeti.csv` |
| `outputs/forecasts_windows.csv` | `rusya_kayip_tahmini.csv` + `ukrayna_kayip_tahmini.csv` |
| `outputs/forecasts_monthly.csv` | `rusya_kayip_tahmini_aylik.csv` + `ukrayna_kayip_tahmini_aylik.csv` |
| `outputs/enemy_spending_forecast.csv`, `own_loss_forecast.csv` | `rusya_kayip_degeri.csv`, `ukrayna_kayip_degeri.csv` |
| `outputs/budget_need.csv`, `planner_context.json` | `ukrayna_butce_ihtiyaci.csv`, `butce_hesap_baglami.json` |
| `outputs/report.html/.md`, `run_summary.json` | `rapor.html/.md`, `calistirma_ozeti.json` |

## 16. Stage report (what you return after each stage)

1. Stage N completed: yes/no
2. Files created/modified
3. Commands run and exit codes
4. Key outputs with numbers (e.g. series count, month range, test MASE per h selected vs naive)
5. `pytest -q` summary line
6. Deviations from SPEC (should be none; explain any)
7. Open issues / questions for the orchestrator
