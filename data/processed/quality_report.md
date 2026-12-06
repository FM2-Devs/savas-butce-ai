# Data quality report
Generated (UTC): 2026-12-06T00:58:48Z  
Panel months: 2022-03 .. 2026-10 (end_month setting: auto; last complete month GS = 2026-10, Oryx = 2026-10)  
Series: 36 (35 eligible with >= 24 months; ineligible: gs:RU:ugv)
## Sources
| source | commit | commit_date | fetch_mode | files |
|---|---|---|---|---|
| gs_petroivaniuk | 470f2f77a4369c0e41120977bf853d931e7b1303 | 2026-11-22T14:18:50+02:00 | pinned | 3 |
| oryx_leedrake5 | 0156a54741dc097452d2a3037fe05705e3903a85 | 2026-11-23T19:30:01-08:00 | pinned | 1734 |

### GS (General Staff claims)
| file | first_date | last_date | n_records | missing_dates |
|---|---|---|---|---|
| russia_losses_equipment.json | 2022-02-25 | 2026-11-23 | 1732 | 2026-11-22 |
| russia_losses_personnel.json | 2022-02-25 | 2026-11-23 | 1732 | 2026-11-22 |

Fields deliberately ignored (`mappings.gs_ignored_fields`; any other unused field makes the build raise):

| file | field | n_records | first_date | last_date | value_types |
|---|---|---|---|---|---|
| russia_losses_equipment.json | day | 1732 | 2022-02-25 | 2026-11-23 | int |
| russia_losses_equipment.json | mobile SRBM system | 36 | 2022-03-26 | 2022-04-30 | int |
| russia_losses_equipment.json | greatest losses direction | 203 | 2022-04-25 | 2023-01-02 | str |
| russia_losses_personnel.json | day | 1732 | 2022-02-25 | 2026-11-23 | int |
| russia_losses_personnel.json | personnel* | 1732 | 2022-02-25 | 2026-11-23 | str |
| russia_losses_personnel.json | POW | 62 | 2022-02-25 | 2022-04-27 | int |
| russia_losses_equipment_correction.json | day | 28 | 2022-10-13 | 2025-12-31 | int |

### Oryx (visually confirmed, leedrake5 byType snapshots)
Files: 1734 (2022-02-24 .. 2026-11-23); rows read: 89854; rows kept: 79687; missing dates: none

## Series (panel, after series start overrides)
| series_id | start | end | n_months | eligible | n_clipped | total |
|---|---|---|---|---|---|---|
| gs:RU:afv | 2022-03 | 2026-10 | 56 | True | 0 | 24778 |
| gs:RU:air_defense | 2022-03 | 2026-10 | 56 | True | 0 | 1711 |
| gs:RU:aircraft | 2022-03 | 2026-10 | 56 | True | 0 | 419 |
| gs:RU:artillery | 2022-03 | 2026-10 | 56 | True | 0 | 51415 |
| gs:RU:cruise_missile | 2022-06 | 2026-10 | 53 | True | 0 | 4832 |
| gs:RU:helicopter | 2022-03 | 2026-10 | 56 | True | 0 | 325 |
| gs:RU:mrl | 2022-03 | 2026-10 | 56 | True | 0 | 2216 |
| gs:RU:naval | 2022-03 | 2026-10 | 56 | True | 0 | 34 |
| gs:RU:personnel | 2022-03 | 2026-10 | 56 | True | 0 | 1581060 |
| gs:RU:special | 2022-04 | 2026-10 | 55 | True | 0 | 4933 |
| gs:RU:tank | 2022-03 | 2026-10 | 56 | True | 0 | 12298 |
| gs:RU:uav | 2022-03 | 2026-10 | 56 | True | 0 | 590321 |
| gs:RU:ugv | 2026-06 | 2026-10 | 5 | False | 0 | 1526 |
| gs:RU:vehicles | 2022-03 | 2026-10 | 56 | True | 0 | 167844 |
| oryx:RU:afv | 2022-03 | 2026-10 | 56 | True | 0 | 10178 |
| oryx:RU:air_defense | 2022-03 | 2026-10 | 56 | True | 0 | 559 |
| oryx:RU:aircraft | 2022-03 | 2026-10 | 56 | True | 0 | 202 |
| oryx:RU:artillery | 2022-03 | 2026-10 | 56 | True | 0 | 1700 |
| oryx:RU:helicopter | 2022-03 | 2026-10 | 56 | True | 1 | 182 |
| oryx:RU:mrl | 2022-03 | 2026-10 | 56 | True | 1 | 640 |
| oryx:RU:naval | 2022-04 | 2026-10 | 55 | True | 1 | 38 |
| oryx:RU:special | 2022-03 | 2026-10 | 56 | True | 0 | 1423 |
| oryx:RU:tank | 2022-03 | 2026-10 | 56 | True | 0 | 4418 |
| oryx:RU:uav | 2022-12 | 2026-10 | 47 | True | 0 | 22 |
| oryx:RU:vehicles | 2022-03 | 2026-10 | 56 | True | 0 | 4866 |
| oryx:UA:afv | 2022-03 | 2026-10 | 56 | True | 0 | 6836 |
| oryx:UA:air_defense | 2022-03 | 2026-10 | 56 | True | 2 | 243 |
| oryx:UA:aircraft | 2022-03 | 2026-10 | 56 | True | 1 | 119 |
| oryx:UA:artillery | 2022-03 | 2026-10 | 56 | True | 0 | 1295 |
| oryx:UA:helicopter | 2022-04 | 2026-10 | 55 | True | 4 | 61 |
| oryx:UA:mrl | 2022-04 | 2026-10 | 55 | True | 2 | 127 |
| oryx:UA:naval | 2022-04 | 2026-10 | 55 | True | 0 | 30 |
| oryx:UA:special | 2022-03 | 2026-10 | 56 | True | 0 | 624 |
| oryx:UA:tank | 2022-03 | 2026-10 | 56 | True | 0 | 1461 |
| oryx:UA:uav | 2023-04 | 2026-10 | 43 | True | 0 | 12 |
| oryx:UA:vehicles | 2022-03 | 2026-10 | 56 | True | 1 | 1429 |

## Series start overrides (`panel.series_start_overrides`): 2

Months before the override start are dropped from the panel and from everything downstream.

| series_id | natural_start | override_start | n_dropped_months | dropped_months |
|---|---|---|---|---|
| oryx:RU:uav | 2022-04 | 2022-12 | 8 | 2022-04:31, 2022-05:27, 2022-06:15, 2022-07:11, 2022-08:19, 2022-09:12, 2022-10:8, 2022-11:7 |
| oryx:UA:uav | 2022-04 | 2023-04 | 12 | 2022-04:8, 2022-05:0, 2022-06:6, 2022-07:4, 2022-08:4, 2022-09:3, 2022-10:11, 2022-11:6, 2022-12:4, 2023-01:12, 2023-02:16, 2023-03:7 |

## Clipped months (raw_value < 0 set to 0): 14 (13 inside the panel, 1 in months dropped by an override)

| series_id | month | raw_value | in_panel |
|---|---|---|---|
| oryx:RU:helicopter | 2025-04 | -1 | True |
| oryx:RU:mrl | 2022-08 | -4 | True |
| oryx:RU:naval | 2022-11 | -1 | True |
| oryx:UA:air_defense | 2022-07 | -1 | True |
| oryx:UA:air_defense | 2023-11 | -1 | True |
| oryx:UA:aircraft | 2023-12 | -1 | True |
| oryx:UA:helicopter | 2023-03 | -1 | True |
| oryx:UA:helicopter | 2023-04 | -1 | True |
| oryx:UA:helicopter | 2023-11 | -1 | True |
| oryx:UA:helicopter | 2025-03 | -1 | True |
| oryx:UA:mrl | 2023-10 | -1 | True |
| oryx:UA:mrl | 2024-04 | -1 | True |
| oryx:UA:uav | 2022-05 | -1 | False |
| oryx:UA:vehicles | 2023-11 | -1 | True |

## Oryx taxonomy events: 77

Per (side, category):

| series | events |
|---|---|
| RU:afv | 5 |
| RU:air_defense | 6 |
| RU:artillery | 3 |
| RU:mrl | 3 |
| RU:naval | 2 |
| RU:special | 12 |
| RU:tank | 4 |
| RU:uav | 2 |
| RU:vehicles | 8 |
| UA:afv | 4 |
| UA:air_defense | 5 |
| UA:aircraft | 1 |
| UA:artillery | 1 |
| UA:helicopter | 1 |
| UA:mrl | 2 |
| UA:naval | 1 |
| UA:special | 8 |
| UA:tank | 2 |
| UA:uav | 3 |
| UA:vehicles | 4 |

Rule (SPEC §17.3): `d_cont` = change over the continuing type names, `d_rename` = change over verified pure renames (`mappings.oryx_renames`), `d` = d_cont + d_rename (or the category-sum change `d_sum` when the category's names did not change); on side-level taxonomy-change days (the side's set of valid names changed, incl. lists mapped to null) `flow` = max(d, 0) for every category of that side. 77 of the 77 event rows fall on side-level change days; 28 were floored.

| side | category | date | side_level_change | d_sum | d_cont | d_rename | d | flow | new_types | gone_types |
|---|---|---|---|---|---|---|---|---|---|---|
| RU | afv | 2022-02-27 | True | 18 | 12 | 0 | 12 | 12 | armoured personnel carriers |  |
| RU | afv | 2022-04-10 | True | -29 | -29 | 0 | -29 | 0 |  |  |
| RU | afv | 2022-05-07 | True | 1 | -13 | 0 | -13 | 0 | self-propelled anti-tank missile systems |  |
| RU | afv | 2022-08-13 | True | -28 | -28 | 0 | -28 | 0 |  |  |
| RU | afv | 2026-05-10 | True | -6 | -6 | 0 | -6 | 0 |  |  |
| RU | air_defense | 2022-02-28 | True | 12 | 9 | 0 | 9 | 9 | man-portable air defence systems\|self-propelled anti-aircraft guns |  |
| RU | air_defense | 2022-03-11 | True | 3 | 2 | 0 | 2 | 2 | anti-aircraft guns |  |
| RU | air_defense | 2022-04-03 | True | -23 | 1 | 0 | 1 | 1 |  | man-portable air defence systems |
| RU | air_defense | 2022-12-10 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | air_defense | 2023-09-13 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | air_defense | 2025-09-23 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | artillery | 2022-02-25 | True | 5 | 0 | 0 | 0 | 0 | artillery\|mortars |  |
| RU | artillery | 2022-02-28 | True | 5 | 0 | 0 | 0 | 0 | heavy mortars\|self-propelled artillery\|towed artillery | artillery\|mortars |
| RU | artillery | 2022-12-10 | True | -20 | 5 | 0 | 5 | 5 |  | heavy mortars |
| RU | mrl | 2022-02-25 | True | 4 | 0 | 0 | 0 | 0 | multiple rocket launchers |  |
| RU | mrl | 2022-04-10 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | mrl | 2025-06-22 | True | 0 | 0 | 0 | 0 | 0 | rocket and missile artillery | multiple rocket launchers |
| RU | naval | 2022-03-22 | True | 1 | 0 | 0 | 0 | 0 | naval ships |  |
| RU | naval | 2023-09-13 | True | 2 | 0 | 2 | 2 | 2 | naval ships and submarines | naval ships |
| RU | special | 2022-02-26 | True | 14 | 9 | 0 | 9 | 9 | anti-tank guided missiles\|communications vehicles |  |
| RU | special | 2022-02-28 | True | 6 | 5 | 0 | 5 | 5 | jammers and deception systems |  |
| RU | special | 2022-03-01 | True | 3 | 2 | 1 | 3 | 3 | communications station | communications vehicles |
| RU | special | 2022-03-05 | True | 10 | 10 | 0 | 10 | 10 | communications stations | communications station |
| RU | special | 2022-03-06 | True | 21 | 20 | 0 | 20 | 20 | radars |  |
| RU | special | 2022-03-25 | True | 5 | 0 | 5 | 5 | 5 | engineering vehicles and equipment | engineering vehicles |
| RU | special | 2022-04-03 | True | -73 | 3 | 0 | 3 | 3 |  | anti-tank guided missiles |
| RU | special | 2022-04-10 | True | 48 | 7 | 0 | 7 | 7 | command posts and communications stations | communications stations |
| RU | special | 2022-05-07 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | special | 2022-08-13 | True | 53 | 0 | 0 | 0 | 0 | artillery support vehicles and equipment |  |
| RU | special | 2024-04-21 | True | -3 | -3 | 0 | -3 | 0 |  |  |
| RU | special | 2025-09-23 | True | 25 | 1 | 0 | 1 | 1 | artillery and missile support vehicles and equipment | artillery support vehicles and equipment |
| RU | tank | 2022-05-07 | True | -2 | -2 | 0 | -2 | 0 |  |  |
| RU | tank | 2022-11-21 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | tank | 2025-05-26 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | tank | 2026-05-10 | True | -4 | -4 | 0 | -4 | 0 |  |  |
| RU | uav | 2022-03-02 | True | 1 | 0 | 0 | 0 | 0 | unmanned aerial vehicles |  |
| RU | uav | 2022-11-15 | True | -144 | 0 | 0 | 0 | 0 | unmanned combat aerial vehicles | unmanned aerial vehicles |
| RU | vehicles | 2022-03-01 | True | 11 | 9 | 0 | 9 | 9 | logistics trains |  |
| RU | vehicles | 2022-08-13 | True | -11 | -11 | 0 | -11 | 0 |  |  |
| RU | vehicles | 2022-11-21 | True | -4 | 2 | 0 | 2 | 2 |  | logistics trains |
| RU | vehicles | 2023-06-08 | True | 14 | 0 | 14 | 14 | 14 | trucks, vehicles, and jeeps | trucks, vehicles and jeeps |
| RU | vehicles | 2025-05-26 | True | 14 | 0 | 14 | 14 | 14 | trucks, vehicles, jeeps, and trains | trucks, vehicles, and jeeps |
| RU | vehicles | 2025-06-22 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| RU | vehicles | 2025-09-23 | True | -5 | -5 | 0 | -5 | 0 |  |  |
| RU | vehicles | 2026-05-10 | True | -215 | 0 | 0 | 0 | 0 | trucks and similar vehicles | trucks, vehicles, jeeps, and trains |
| UA | afv | 2022-05-13 | True | 12 | 2 | 0 | 2 | 2 | self-propelled anti-tank missile systems |  |
| UA | afv | 2022-06-16 | True | 3 | 0 | 0 | 0 | 0 | mine-resistant ambush protected |  |
| UA | afv | 2023-03-27 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| UA | afv | 2023-04-04 | True | -7 | -7 | 0 | -7 | 0 |  |  |
| UA | air_defense | 2022-02-28 | True | 9 | 2 | 0 | 2 | 2 | man-portable air defence systems |  |
| UA | air_defense | 2022-03-03 | True | 9 | 8 | 0 | 8 | 8 | anti-aircraft guns |  |
| UA | air_defense | 2022-03-13 | True | 1 | 0 | 0 | 0 | 0 | self-propelled anti-aircraft guns |  |
| UA | air_defense | 2022-04-03 | True | -13 | 3 | 0 | 3 | 3 |  | man-portable air defence systems |
| UA | air_defense | 2023-04-04 | True | -2 | -2 | 0 | -2 | 0 |  |  |
| UA | aircraft | 2023-04-04 | True | -1 | -1 | 0 | -1 | 0 |  |  |
| UA | artillery | 2022-02-26 | True | 2 | 0 | 0 | 0 | 0 | towed artillery |  |
| UA | helicopter | 2022-03-11 | True | 1 | 0 | 0 | 0 | 0 | helicopters |  |
| UA | mrl | 2022-03-06 | True | 2 | 0 | 0 | 0 | 0 | multiple rocket launchers |  |
| UA | mrl | 2025-06-22 | True | 0 | 0 | 0 | 0 | 0 | rocket and missile artillery | multiple rocket launchers |
| UA | naval | 2022-03-04 | True | 1 | 0 | 0 | 0 | 0 | naval ships |  |
| UA | special | 2022-02-25 | True | 1 | 0 | 0 | 0 | 0 | anti-tank guided missiles |  |
| UA | special | 2022-03-05 | True | 4 | 3 | 0 | 3 | 3 | engineering vehicles |  |
| UA | special | 2022-04-03 | True | -52 | 0 | 0 | 0 | 0 | radars and communications equipment | anti-tank guided missiles\|radars |
| UA | special | 2022-05-13 | True | 2 | 0 | 0 | 0 | 0 | command posts and communications stations |  |
| UA | special | 2022-06-05 | True | 1 | 0 | 0 | 0 | 0 | jammers and deception systems |  |
| UA | special | 2022-08-06 | True | 0 | 0 | 0 | 0 | 0 | engineering vehicles and equipment | engineering vehicles |
| UA | special | 2022-08-07 | True | 9 | -2 | 0 | -2 | 0 | artillery support vehicles and equipment |  |
| UA | special | 2025-09-23 | True | 7 | 4 | 0 | 4 | 4 | artillery and missile support vehicles and equipment | artillery support vehicles and equipment |
| UA | tank | 2022-08-06 | True | -2 | -2 | 0 | -2 | 0 |  |  |
| UA | tank | 2023-04-04 | True | -2 | -2 | 0 | -2 | 0 |  |  |
| UA | uav | 2022-03-08 | True | 1 | 0 | 0 | 0 | 0 | unmanned aerial vehicles |  |
| UA | uav | 2022-11-15 | True | 0 | -17 | 0 | -17 | 0 | unmanned combat aerial vehicles |  |
| UA | uav | 2023-03-27 | True | -75 | 0 | 0 | 0 | 0 |  | unmanned aerial vehicles |
| UA | vehicles | 2022-08-07 | True | -2 | -2 | 0 | -2 | 0 |  |  |
| UA | vehicles | 2023-04-04 | True | -5 | 0 | -5 | -5 | 0 | trucks, vehicles, and jeeps | trucks, vehicles and jeeps |
| UA | vehicles | 2026-05-04 | True | -57 | -57 | 0 | -57 | 0 |  |  |
| UA | vehicles | 2026-05-10 | True | 3 | 0 | 0 | 0 | 0 | trucks and similar vehicles | trucks, vehicles, and jeeps |

## Oryx duplicates (same country + name in one file; max kept): 28 groups, 28 extra rows

| date | country | name | n_rows | values | kept |
|---|---|---|---|---|---|
| 2022-05-28 | Ukraine | infantry mobility vehicles | 2 | 100,2 | 100 |
| 2022-05-29 | Ukraine | infantry mobility vehicles | 2 | 100,2 | 100 |
| 2022-05-30 | Ukraine | infantry mobility vehicles | 2 | 101,2 | 101 |
| 2022-05-31 | Ukraine | infantry mobility vehicles | 2 | 102,2 | 102 |
| 2022-06-01 | Ukraine | infantry mobility vehicles | 2 | 101,2 | 101 |
| 2022-06-02 | Ukraine | infantry mobility vehicles | 2 | 101,2 | 101 |
| 2022-06-03 | Ukraine | infantry mobility vehicles | 2 | 101,2 | 101 |
| 2022-06-04 | Ukraine | infantry mobility vehicles | 2 | 102,2 | 102 |
| 2022-06-05 | Ukraine | infantry mobility vehicles | 2 | 103,2 | 103 |
| 2022-06-06 | Ukraine | infantry mobility vehicles | 2 | 103,2 | 103 |
| 2022-06-07 | Ukraine | infantry mobility vehicles | 2 | 103,2 | 103 |
| 2022-06-08 | Ukraine | infantry mobility vehicles | 2 | 103,2 | 103 |
| 2022-06-09 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-10 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-11 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-12 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-13 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-14 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2022-06-15 | Ukraine | infantry mobility vehicles | 2 | 104,2 | 104 |
| 2026-01-21 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-22 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-23 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-24 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-25 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-26 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-27 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-28 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |
| 2026-01-29 | Ukraine | self-propelled anti-tank missile systems | 2 | 19,19 | 19 |

## Oryx skipped rows

| reason | name | rows |
|---|---|---|
| empty name |  | 11 |
| name starts with 'losses' | (683 distinct names) | 2856 |
| known garbage | tured: 569) | 2 |
| mapped to null | all types | 3468 |
| mapped to null | reconnaissance unmanned aerial vehicles | 2400 |
| mapped to null | unmanned ground vehicles | 1430 |

## GS corrections applied (subtracted from monthly flows)

| category | n_correction_deltas | n_applied | n_nonzero_applied | sum_applied | not_applied_in_panel |
|---|---|---|---|---|---|
| personnel | 28 | 28 | 2 | 1810 |  |
| tank | 28 | 28 | 3 | 2 |  |
| afv | 28 | 28 | 7 | 26 |  |
| artillery | 28 | 28 | 8 | 250 |  |
| mrl | 28 | 28 | 7 | 10 |  |
| air_defense | 28 | 28 | 6 | 14 |  |
| aircraft | 28 | 28 | 5 | 4 |  |
| helicopter | 28 | 28 | 1 | 2 |  |
| uav | 28 | 28 | 15 | 337 |  |
| cruise_missile | 28 | 28 | 18 | 188 |  |
| naval | 56 | 56 | 1 | 1 |  |
| vehicles | 28 | 28 | 8 | 285 |  |
| special | 28 | 28 | 5 | -95 |  |
| ugv | 0 | 0 | 0 | 0 |  |

## Level shift (informational)

ratio = mean(last 6 months) / mean(the same 6 calendar months one year earlier); NaN if undefined.

| series_id | last6_months | prev_year_months | mean_last6 | mean_prev_year | ratio |
|---|---|---|---|---|---|
| gs:RU:afv | 2026-05..2026-10 | 2025-05..2025-10 | 187.833 | 192.667 | 0.975 |
| gs:RU:air_defense | 2026-05..2026-10 | 2025-05..2025-10 | 62.333 | 14.333 | 4.349 |
| gs:RU:aircraft | 2026-05..2026-10 | 2025-05..2025-10 | 2.833 | 9.667 | 0.293 |
| gs:RU:artillery | 2026-05..2026-10 | 2025-05..2025-10 | 1799.167 | 1155.333 | 1.557 |
| gs:RU:cruise_missile | 2026-05..2026-10 | 2025-05..2025-10 | 93.500 | 119.833 | 0.780 |
| gs:RU:helicopter | 2026-05..2026-10 | 2025-05..2025-10 | 0.667 | 1.833 | 0.364 |
| gs:RU:mrl | 2026-05..2026-10 | 2025-05..2025-10 | 81.833 | 25.500 | 3.209 |
| gs:RU:naval | 2026-05..2026-10 | 2025-05..2025-10 | 0.333 | 0 | NaN |
| gs:RU:personnel | 2026-05..2026-10 | 2025-05..2025-10 | 42980 | 31645 | 1.358 |
| gs:RU:special | 2026-05..2026-10 | 2025-05..2025-10 | 118.667 | 21 | 5.651 |
| gs:RU:tank | 2026-05..2026-10 | 2025-05..2025-10 | 91.500 | 96.500 | 0.948 |
| gs:RU:uav | 2026-05..2026-10 | 2025-05..2025-10 | 54550.167 | 7006.167 | 7.786 |
| gs:RU:ugv | 2026-05..2026-10 | 2025-05..2025-10 | NaN | NaN | NaN |
| gs:RU:vehicles | 2026-05..2026-10 | 2025-05..2025-10 | 12645.667 | 3252.167 | 3.888 |
| oryx:RU:afv | 2026-05..2026-10 | 2025-05..2025-10 | 23.500 | 111.167 | 0.211 |
| oryx:RU:air_defense | 2026-05..2026-10 | 2025-05..2025-10 | 6.833 | 6.167 | 1.108 |
| oryx:RU:aircraft | 2026-05..2026-10 | 2025-05..2025-10 | 3.500 | 4.833 | 0.724 |
| oryx:RU:artillery | 2026-05..2026-10 | 2025-05..2025-10 | 20.667 | 22.667 | 0.912 |
| oryx:RU:helicopter | 2026-05..2026-10 | 2025-05..2025-10 | 2.167 | 1.833 | 1.182 |
| oryx:RU:mrl | 2026-05..2026-10 | 2025-05..2025-10 | 9.333 | 7.833 | 1.191 |
| oryx:RU:naval | 2026-05..2026-10 | 2025-05..2025-10 | 1.333 | 0 | NaN |
| oryx:RU:special | 2026-05..2026-10 | 2025-05..2025-10 | 8 | 11.833 | 0.676 |
| oryx:RU:tank | 2026-05..2026-10 | 2025-05..2025-10 | 11 | 44.500 | 0.247 |
| oryx:RU:uav | 2026-05..2026-10 | 2025-05..2025-10 | 0.833 | 0.167 | 5.000 |
| oryx:RU:vehicles | 2026-05..2026-10 | 2025-05..2025-10 | 51.833 | 58.833 | 0.881 |
| oryx:UA:afv | 2026-05..2026-10 | 2025-05..2025-10 | 122.667 | 152.167 | 0.806 |
| oryx:UA:air_defense | 2026-05..2026-10 | 2025-05..2025-10 | 0.500 | 2 | 0.250 |
| oryx:UA:aircraft | 2026-05..2026-10 | 2025-05..2025-10 | 1 | 0.833 | 1.200 |
| oryx:UA:artillery | 2026-05..2026-10 | 2025-05..2025-10 | 30.333 | 26.833 | 1.130 |
| oryx:UA:helicopter | 2026-05..2026-10 | 2025-05..2025-10 | 0.500 | 0.167 | 3 |
| oryx:UA:mrl | 2026-05..2026-10 | 2025-05..2025-10 | 3.833 | 1.333 | 2.875 |
| oryx:UA:naval | 2026-05..2026-10 | 2025-05..2025-10 | 0.333 | 0.167 | 2 |
| oryx:UA:special | 2026-05..2026-10 | 2025-05..2025-10 | 6.667 | 9.667 | 0.690 |
| oryx:UA:tank | 2026-05..2026-10 | 2025-05..2025-10 | 8.833 | 26.167 | 0.338 |
| oryx:UA:uav | 2026-05..2026-10 | 2025-05..2025-10 | 0 | 0 | NaN |
| oryx:UA:vehicles | 2026-05..2026-10 | 2025-05..2025-10 | 10 | 20.500 | 0.488 |

## Partial month 2026-11 (sanity check only; never used for training or evaluation)

| series_id | flow_so_far | days_covered | last_date |
|---|---|---|---|
| gs:RU:afv | 303 | 23 | 2026-11-23 |
| gs:RU:air_defense | 37 | 23 | 2026-11-23 |
| gs:RU:aircraft | 0 | 23 | 2026-11-23 |
| gs:RU:artillery | 922 | 23 | 2026-11-23 |
| gs:RU:cruise_missile | 138 | 23 | 2026-11-23 |
| gs:RU:helicopter | 0 | 23 | 2026-11-23 |
| gs:RU:mrl | 48 | 23 | 2026-11-23 |
| gs:RU:naval | 0 | 23 | 2026-11-23 |
| gs:RU:personnel | 49000 | 23 | 2026-11-23 |
| gs:RU:special | 65 | 23 | 2026-11-23 |
| gs:RU:tank | 37 | 23 | 2026-11-23 |
| gs:RU:uav | 26142 | 23 | 2026-11-23 |
| gs:RU:ugv | 164 | 23 | 2026-11-23 |
| gs:RU:vehicles | 9582 | 23 | 2026-11-23 |
| oryx:RU:afv | 14 | 23 | 2026-11-23 |
| oryx:RU:air_defense | 3 | 23 | 2026-11-23 |
| oryx:RU:aircraft | 4 | 23 | 2026-11-23 |
| oryx:RU:artillery | 9 | 23 | 2026-11-23 |
| oryx:RU:helicopter | 3 | 23 | 2026-11-23 |
| oryx:RU:mrl | 9 | 23 | 2026-11-23 |
| oryx:RU:naval | 1 | 23 | 2026-11-23 |
| oryx:RU:special | 13 | 23 | 2026-11-23 |
| oryx:RU:tank | 9 | 23 | 2026-11-23 |
| oryx:RU:uav | 0 | 23 | 2026-11-23 |
| oryx:RU:vehicles | 22 | 23 | 2026-11-23 |
| oryx:UA:afv | 71 | 23 | 2026-11-23 |
| oryx:UA:air_defense | 0 | 23 | 2026-11-23 |
| oryx:UA:aircraft | 0 | 23 | 2026-11-23 |
| oryx:UA:artillery | 15 | 23 | 2026-11-23 |
| oryx:UA:helicopter | 0 | 23 | 2026-11-23 |
| oryx:UA:mrl | 2 | 23 | 2026-11-23 |
| oryx:UA:naval | 0 | 23 | 2026-11-23 |
| oryx:UA:special | 4 | 23 | 2026-11-23 |
| oryx:UA:tank | 3 | 23 | 2026-11-23 |
| oryx:UA:uav | 0 | 23 | 2026-11-23 |
| oryx:UA:vehicles | 7 | 23 | 2026-11-23 |
