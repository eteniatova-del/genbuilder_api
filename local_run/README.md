# Автономный запуск генерации (участок 1, кварталы B015 + B019)

Запуск без UrbanDB и без сервиса авторизации: нормативы услуг читаются из `data/service_normatives_spb.json`. Код генератора берётся из корня репозитория (`app/`), поэтому папка должна лежать внутри репозитория.

## Состав
- `generate.py` — запуск одного эксперимента; результат в `out/<имя>/` (`buildings/greenery/parking/roads.geojson`, `result.json`, `open_in_qgis.py`).
- `generate_adaptive.py` — каскад вариантов размещения (этажность кварталов, другой seed, снижение численности); код репозитория не меняет.
- `metrics.py` — сводка показателей результата (жители, здания, парковки, озеленение, сервисы, ошибки проверок).
- `experiments/` — параметры экспериментов (JSON): `exp1–3` (исходные), `exp4–7` (исходные, 17 000/9 826 жителей), `exp8–17` (серия с резервированием коридоров), `exp4r, exp5m, exp6h, exp7h, exp19, exp19_s*` (повторы и перебор seed с доработанным алгоритмом).
- `data/` — границы кварталов (`site1_blocks.geojson`), слои OSM (`raw_*.geojson`), нормативы услуг.
- `asis_data/` — данные участка 1 «как есть» (метрики, 81 здание, сопоставление с Реформой ЖКХ), см. `asis_data/README_данные_участок1.md`.
- `qgis/make_maps.py` — скрипт консоли Python QGIS: карты с легендой, масштабной линейкой и подписью.
- `requirements_local.txt` — версии библиотек (Python 3.13).

## Запуск
```
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r local_run/requirements_local.txt
cd local_run
python generate.py experiments/exp19.json
python metrics.py exp19
```
Важно: нужен **pandas 2.3.3** (указан в `requirements_local.txt`). С pandas 3 в `plots/plot_tuner.py` теряется столбец `src_index`, сервисы не запрашиваются (статус `no_demand`).

Время одного расчёта с наземной парковкой около 4–8 минут, с подземной около 1 минуты.

## Каскад вариантов
```
python generate_adaptive.py experiments/exp9.json --workers 2 --steps 0.85,0.7
```
Результаты — в `out/adaptive/`, сводка — `out/adaptive/summary.json`. Критерии принятия: нет нарушений проверок проездов, размещены все типы сервисов, число жителей не ниже 99 % заданного.

## Открыть результат в QGIS
Консоль Python → «Открыть скрипт» → `out/<имя>/open_in_qgis.py` → «Запустить».
Карты с легендой: в консоли QGIS
```
BASE_DIR='<папка с папками слоёв>'; ONLY=['exp19']; exec(open('qgis/make_maps.py',encoding='utf-8').read())
```
(папка слоёв `BASE_DIR/<имя>/` должна содержать четыре `*.geojson`; слой проездов должен быть MultiPolygon).

## Параметры эксперимента
Скопируйте JSON из `experiments/` и меняйте: `seed`, `residents`, `floors_group_by_block` (`high`/`medium`/`low`), а в `generation_parameters_override` — `road_style` (minimal / loop), `parking_type`, `parking_layout`, `housing_class`, `tree_density`, `tree_zones`, `fire_corridor_reserve`, `service_exclude_unservable_courts`, `service_site_reserve`, `service_grid_fallback` и др. Полный список — `app/logic/generation_params.py`.

Другой участок: `python generate.py my.json --blocks путь/к/кварталам.geojson` (GeoJSON, EPSG:4326). Для другой территории нужен свой файл нормативов в том же формате.

## Ограничения
- Заглушка нормативов заменяет UrbanDB.
- Существующая жилая застройка в эти запуски не передавалась.
- Проверки проездов и резервирование коридоров используют одни константы (`RoadParams`): нулевое число нарушений — это согласованность, а не независимое подтверждение нормы.
- При полной численности (17 000) лучшие запуски дают 1–5 нарушений проверок проездов в зависимости от seed.
- Нормативные документы (СП 42, СП 4.13130, СП 396) в репозиторий не входят.
