"""Автономный запуск генерации для участка 1 (кварталы B015+B019) без UrbanDB и без сервиса авторизации.

Использование:
    python generate.py experiments/exp1.json            # результат в out/exp1/
    python generate.py experiments/exp2.json --out out/мой_запуск
    python generate.py my.json --blocks data/site1_blocks.geojson

Параметры задаются в JSON (см. experiments/*.json). Любой параметр GenParams можно добавить в generation_parameters_override.
Вместо UrbanDB нормативы услуг читаются из data/service_normatives_spb.json (заглушка FileAPI).
"""
import argparse, asyncio, copy, json, subprocess, sys, time, types, warnings
from pathlib import Path

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
REPO = HERE.parent  # корень репозитория (папка app/)
sys.path.insert(0, str(REPO))

# Заглушки модулей, которым нужны внешние сервисы (конфиг IDU и клиент UrbanDB); логика генерации их не использует
m = types.ModuleType("iduconfig"); m.Config = object; sys.modules["iduconfig"] = m
d = types.ModuleType("app.dependencies"); d.UrbanDBAPI = object; sys.modules["app.dependencies"] = d

import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402
from app.logic.generation_params import GenParams, ParamsProvider  # noqa: E402
from app.logic.building_capacity_optimizer import CapacityOptimizer  # noqa: E402
from app.logic.maximum_inscribed_rectangle import MIR  # noqa: E402
from app.logic.segments.capacity_calculator import SegmentCapacityCalculator  # noqa: E402
from app.logic.segments.scenario_search import BlockScenarioSearch  # noqa: E402
from app.logic.segments.plots_allocator import BlockPlotsAllocator  # noqa: E402
from app.logic.segments.context import BlockSegmentsContextBuilder  # noqa: E402
from app.logic.segments.solver import BlockSolver  # noqa: E402
from app.logic.segments.segments import SegmentsAllocator  # noqa: E402
from app.logic.plots.plots import PlotsGenerator  # noqa: E402
from app.logic.plots.plot_slicer import PlotSegmentSlicer  # noqa: E402
from app.logic.plots.plot_merge import PlotMerger  # noqa: E402
from app.logic.plots.plot_tuner import PlotTuner  # noqa: E402
from app.logic.buildings import BuildingsGenerator  # noqa: E402
from app.logic.block_generator import BlockGenerator  # noqa: E402
from app.logic.service_generation import ServiceGenerator  # noqa: E402
from app.logic.physical_objects_service import PhysicalObjectsService  # noqa: E402
from app.logic.building_params import BuildingGenParams, BuildingParamsProvider, PARAMS_BY_TYPE  # noqa: E402
from app.logic.generation import Genbuilder  # noqa: E402
from app.schema.dto import BlockFeatureCollection  # noqa: E402

RES = {"apartments", "residential", "dormitory", "house", "detached", "semidetached_house", "terrace"}


class FileAPI:
    """Заглушка UrbanDB: нормативы услуг читаются из JSON."""
    def __init__(self, path):
        self.path = path

    async def get_normatives_for_territory(self, territory_id, token=None):
        data = json.load(open(self.path, encoding="utf-8"))
        return pd.DataFrame([{k: x[k] for k in ("service_id", "service_name", "service_capacity")} for x in data["services"]],
                            columns=["service_id", "service_name", "service_capacity"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--out", default=None)
    ap.add_argument("--blocks", default=str(HERE / "data" / "site1_blocks.geojson"))
    ap.add_argument("--buildings", default=str(HERE / "data" / "raw_buildings.geojson"),
                    help="существующая застройка OSM; жилые здания отбрасываются, нежилые остаются как ограничения")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    out = Path(a.out) if a.out else HERE / "out" / Path(a.config).stem
    out.mkdir(parents=True, exist_ok=True)

    pp = ParamsProvider(GenParams(seed=cfg["seed"]))
    bpp = BuildingParamsProvider(base=BuildingGenParams(params_by_type=PARAMS_BY_TYPE))
    cap = CapacityOptimizer(bpp)
    solver = BlockSolver(cap, SegmentCapacityCalculator(), BlockScenarioSearch(), BlockPlotsAllocator(), BlockSegmentsContextBuilder())
    bg = BlockGenerator(cap, MIR(), SegmentsAllocator(cap, bpp, solver),
                        PlotsGenerator(pp, bpp, cap, PlotSegmentSlicer(), PlotMerger(), PlotTuner(pp, bpp)), BuildingsGenerator(), pp)
    gb = Genbuilder(None, FileAPI(str(HERE / "data" / "service_normatives_spb.json")), pp, bg, ServiceGenerator(pp), bpp, PhysicalObjectsService())

    blocks = json.load(open(a.blocks, encoding="utf-8"))
    for f in blocks["features"]:
        f["properties"]["zone"] = "residential"
    ob = gpd.read_file(a.buildings)
    existing = json.loads(ob[~ob.building.isin(RES)][["building", "geometry"]].to_json())  # в запуске экспериментов не передавалось
    b = copy.deepcopy(blocks)
    for ft, g in zip(b["features"], cfg.get("floors_group_by_block", [])):
        ft["properties"]["floors_group"] = g
    targets = {"residents": {"residential": cfg["residents"]},
               "density_scenario": {"residential": cfg.get("density_scenario", "min")},
               "default_floor_group": {"residential": cfg.get("default_floor_group", "medium")}}
    t0 = time.time()
    res = asyncio.run(gb.run(targets_by_zone=targets, blocks=BlockFeatureCollection.model_validate(b),
                             generation_parameters_override=cfg["generation_parameters_override"],
                             buildings_parameters_override=None, existing_buildings=None, territory_id=1))
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print("Готово за %.0f с: %s" % (time.time() - t0, out / "result.json"))
    crown = cfg["generation_parameters_override"].get("tree_crown_d", 15.0)
    subprocess.run([sys.executable, str(REPO / "scripts" / "export_qgis_project.py"), str(out / "result.json"), str(out),
                    "--scale", str(cfg.get("qgis_scale", 1000)), "--crown", str(crown)], check=True)


if __name__ == "__main__":
    main()
