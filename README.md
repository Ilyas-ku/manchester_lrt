# Manchester Metrolink и плотность населения

Карты лёгкого метро Большого Манчестера (Metrolink, все 99 остановок, 9 маршрутов, включая пригороды:
Bury, Rochdale, Oldham, Ashton, Eccles, Trafford Centre, Altrincham, Airport, East Didsbury) и плотности
населения по переписи 2021 года (LSOA), а также их совмещение.

## Результаты
- `web/index.html` — интерактивная карта (слои: плотность, маршруты, остановки, зона 800 м). Нужен статический сервер:
  `cd web && python3 -m http.server`.
- `output/1_metrolink_network.png` — схема сети.
- `output/2_population_density.png` — плотность населения.
- `output/3_density_with_metrolink.png` — плотность + Metrolink + зона 800 м.
- `data/processed/stats.json` — охват населения 800-метровой зоной (всего и по боро).

## Данные
- Линии, остановки: OpenStreetMap через Overpass API (© участники OSM, ODbL). Снимок 2026-11-28.
- Население и плотность: ONS Census 2021, TS001 и TS006 (Nomis), уровень LSOA 2021.
- Границы LSOA 2021: ONS, super generalised clipped (BSC) — упрощённые, поэтому охват является оценкой
  (доля населения LSOA считается пропорционально доле площади внутри зоны).

## Сборка
```bash
pip install geopandas matplotlib
python3 scripts/build.py      # data/processed + output/*.png
python3 scripts/make_web.py   # web/index.html
```
