import geopandas as gpd
from shapely.geometry import box

from app.logic.service_reserve import plan_reserved_sites


def _projects():
    return gpd.GeoDataFrame(
        {"service": ["Школа", "Школа"], "capacity": [550, 1100],
         "plot_length_min": [120.0, 150.0], "plot_width_min": [90.0, 120.0]},
        geometry=[box(0, 0, 1, 1)] * 2, crs=32636,
    )


def test_site_is_reserved_inside_block_for_unplaced_service():
    blocks = gpd.GeoDataFrame(geometry=[box(0, 0, 400, 300)], crs=32636)
    sites = plan_reserved_sites(blocks, _projects(), {"Школа": 900.0}, lambda g: 0.0)
    assert len(sites) == 1
    assert blocks.geometry.iloc[0].contains(sites[0])
    # размер: минимальный участок наибольшего проекта плюс запас по периметру
    minx, miny, maxx, maxy = sites[0].bounds
    assert abs((maxx - minx) - 160.0) < 1e-6 or abs((maxx - minx) - 130.0) < 1e-6


def test_no_site_when_block_too_small():
    blocks = gpd.GeoDataFrame(geometry=[box(0, 0, 100, 100)], crs=32636)
    assert plan_reserved_sites(blocks, _projects(), {"Школа": 900.0}, lambda g: 0.0) == []


def test_no_site_for_zero_capacity():
    blocks = gpd.GeoDataFrame(geometry=[box(0, 0, 400, 300)], crs=32636)
    assert plan_reserved_sites(blocks, _projects(), {"Школа": 0.0}, lambda g: 0.0) == []
