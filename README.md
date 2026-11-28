# Manchester Metrolink и плотность населения

Карты лёгкого метро Большого Манчестера (Metrolink, все 99 остановок, 9 маршрутов, включая пригороды:
Bury, Rochdale, Oldham, Ashton, Eccles, Trafford Centre, Altrincham, Airport, East Didsbury) и плотности
населения по переписи 2021 года (уровень Output Area, ~300 жителей), а также их совмещение.

## Результаты
Английские версии: `web/index.en.html`, `output/en/*.png`.

- `web/index.html` — интерактивная карта (слои: плотность, маршруты, остановки, зона 800 м). Нужен статический сервер:
  `cd web && python3 -m http.server`.
- `output/1_metrolink_network.png` — схема сети.
- `output/2_population_density.png` — плотность населения.
- `output/3_density_with_metrolink.png` — плотность + Metrolink + зона 800 м.
- `output/4_jobs_retail_with_metrolink.png` — плотность рабочих мест, торговые объекты + Metrolink.
- `output/5_capacity.png` — провозная способность по расписанию (трамваев/ч и пасс./ч в утренний час пик).
- `data/processed/capacity_stats.json`, `capacity_segments.geojson` — частота и провозная способность по перегонам.
- `data/processed/stats.json` — охват населения 800-метровой зоной (всего и по боро).

## Данные
- Линии, остановки: OpenStreetMap через Overpass API (© участники OSM, ODbL). Снимок 2026-11-28.
- Население и плотность: ONS Census 2021, TS001 и TS006 (Nomis), уровень Output Area 2021
  (8 966 участков в Большом Манчестере, медиана 307 жителей). Это самый мелкий уровень, на котором
  перепись публикует численность населения.
- Рабочие места: ONS Business Register and Employment Survey (BRES) 2024, employment (наёмные работники +
  работающие владельцы), LSOA 2021, Nomis NM_189_1. Внутри LSOA считаются равномерно распределёнными.
- Торговля: OpenStreetMap — shop=mall, department_store, supermarket; landuse=retail площадью ≥ 2 га.
  Полнота и единообразие разметки OSM не гарантированы.
- Границы OA 2021: ONS, generalised clipped (BGC, 20 м). Для веб-карты дополнительно упрощены на 4 м.
- Охват 800-метровой зоной: население OA берётся пропорционально доле его площади внутри зоны
  (внутри OA население считается равномерным). Проверка по центроидам OA даёт почти тот же результат.
- `data/raw/gm_census2021_lsoa.csv`, `gm_lsoa_2021_bsc.geojson` — прежний вариант на уровне LSOA (для сравнения).

- Расписание: TfGM GTFS (odata.tfgm.com, выгрузка 2026-11-27), подмножество Metrolink в `data/raw/gtfs_metrolink`.
  Вместимость M5000 — 206 пассажиров; одиночный/сдвоенный состав в GTFS не указан, поэтому диапазон ×1…×2.

## Сборка
```bash
pip install geopandas matplotlib
python3 scripts/build.py      # data/processed + output/*.png
python3 scripts/capacity.py    # провозная способность из GTFS
python3 scripts/make_web.py   # web/index.html
```
