"""Резервирование площадок под сервисы до размещения жилья (вариант размещения «сервисы первыми»).

Если после обычного размещения часть сервисов не нашла места (причина «не хватило места»), жильё размещается повторно на
кварталах, из которых вырезаны площадки под недостающие сервисы. Размер площадки задаётся наибольшим проектом сервиса
(минимальные размеры его участка) с запасом pad по периметру. Площадки ставятся в угол квартала, чтобы остаток квартала
оставался связным."""
from __future__ import annotations

import math
from typing import Dict, List

import geopandas as gpd
from shapely.affinity import rotate, translate
from shapely.geometry import box


def _find_corner_rect(poly_rot, w: float, h: float, step: float = 5.0):
    """Прямоугольник w×h целиком внутри poly_rot, прижатый к одному из углов габарита; None, если не помещается."""
    minx, miny, maxx, maxy = poly_rot.bounds
    xs = [minx + i * step for i in range(int((maxx - minx - w) / step) + 1)]
    ys = [miny + j * step for j in range(int((maxy - miny - h) / step) + 1)]
    if not xs or not ys:
        return None
    corners = [(minx, miny), (maxx, miny), (minx, maxy), (maxx, maxy)]
    cands = []
    for x in xs:
        for y in ys:
            r = box(x, y, x + w, y + h)
            if poly_rot.contains(r):
                d = min(math.hypot(x + w / 2 - cx, y + h / 2 - cy) for cx, cy in corners)
                cands.append((d, r))
    return min(cands, key=lambda t: t[0])[1] if cands else None


def plan_reserved_sites(blocks_utm: gpd.GeoDataFrame, projects_utm: gpd.GeoDataFrame,
                        unplaced: Dict[str, float], angle_fn, pad: float = 5.0) -> List:
    """unplaced: {услуга: нераспределённая вместимость}. Возвращает список полигонов-резервов (в CRS кварталов)."""
    sites = []
    used = set()
    order = list(blocks_utm.assign(_area=blocks_utm.geometry.area).sort_values("_area", ascending=False).index)
    for service, cap in unplaced.items():
        pr = projects_utm[projects_utm["service"] == service]
        if pr.empty or cap <= 0:
            continue
        big = pr.sort_values("capacity", ascending=False).iloc[0]
        n = max(1, int(math.ceil(cap / float(big["capacity"]))))
        w = float(big["plot_length_min"]) + 2 * pad
        h = float(big["plot_width_min"]) + 2 * pad
        for _ in range(n):
            placed = False
            for idx in order:
                if idx in used:
                    continue
                geom = blocks_utm.loc[idx].geometry
                ang = angle_fn(geom)
                c = geom.centroid
                rot = rotate(geom, -ang, origin=c, use_radians=False)
                for ww, hh in ((w, h), (h, w)):
                    r = _find_corner_rect(rot, ww, hh)
                    if r is not None:
                        sites.append(rotate(r, ang, origin=c, use_radians=False))
                        used.add(idx)
                        placed = True
                        break
                if placed:
                    break
    return sites
