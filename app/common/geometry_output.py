"""Preserve polygonal area when repairing numerical topology defects."""
from shapely import make_valid
from shapely.geometry import Polygon
from shapely.ops import unary_union


def polygonal_valid(geometry):
    fixed = make_valid(geometry) if not geometry.is_valid else geometry
    if fixed.geom_type in ("Polygon", "MultiPolygon"):
        return fixed
    parts = []
    for part in getattr(fixed, "geoms", []):
        area = polygonal_valid(part)
        if not area.is_empty:
            parts.append(area)
    return unary_union(parts) if parts else Polygon()


def valid_output(geometry):
    if geometry is None or geometry.is_empty or geometry.is_valid:
        return geometry
    if geometry.geom_type in ("Polygon", "MultiPolygon"):
        return polygonal_valid(geometry)
    return make_valid(geometry)
