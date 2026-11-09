from pathlib import Path
import contextvars
import contextlib

from typing import Dict, Any, Iterator, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class GenParams(BaseModel):
    model_config = ConfigDict(frozen=True)
    INNER_BORDER: int = 3
    """width of inner plot border restricted for construction"""
    MAX_COVERAGE: float = 0.9
    """control parameter for building generation"""
    rectangle_finder_step: int = 5
    """parameter for maximum rectangle inscription, lower - higher quality and lower speed"""
    minimal_rectangle_side: int = 40
    """minimal side length for rectangle segments"""
    jobs_number: int = 5
    """jobs number for MIR"""
    la_per_person: int = 18
    """normative square meters for person, used in service deman calculation"""
    max_service_attempts: int = 200
    """limit for attempts for service placement"""
    max_sites_per_service_per_block: int = 10
    """limit for number of service of one type in block"""
    physical_objects_exclusion_buffer_m: float = 5.0
    """Buffer (in meters) around physical objects that will be excluded from generation."""
    physical_objects_exclusion_dynamic: bool = True
    """If True, buffer is chosen per physical object based on its geometry size and building_params."""
    physical_objects_exclusion_min_buffer_m: float = 3.0
    """Lower bound for dynamic buffer (in meters)."""
    physical_objects_exclusion_max_buffer_m: float = 60.0
    """Upper bound for dynamic buffer (in meters)."""
    landscape_enabled: bool = False
    """If True, greenery (lawn, trees) and surface parking are computed after buildings and services (app/logic/landscape.py)."""
    housing_class: Literal["standard", "business"] = "standard"
    """Housing comfort class (SP 42.13330.2026, tables 6.1 and 8.16): drives total flat area per resident and parking per apartment."""
    persons_per_apartment: Optional[float] = None
    """Average residents per apartment; if None, permanent parking is 350 cars per 1000 residents (SP 42, 8.113 note 2)."""
    parking_type: Literal["underground", "surface", "mixed"] = "mixed"
    """Parking type for permanent places, chosen by the user: underground only, surface only, or mixed (minimal underground share)."""
    roads_enabled: bool = False
    """If True (requires landscape_enabled), intra-block roads are generated (app/logic/roads.py) and parking/greenery are placed around them."""
    floor_height_m: float = 3.0
    """Assumed storey height (m) used to convert floors to building height for fire-access road width; not a norm."""
    tree_crown_d: float = 15.0
    """Mature crown diameter (m) of the planted tree; assumption, not a norm (Acer platanoides: 15-20 m)."""
    tree_density: float = Field(1.0, ge=0.0, le=1.0)
    """Share of trees kept from the full hexagonal grid (0..1); 1.0 - as before. User parameter (no norm), reported as an assumption. Thinning is random, driven by seed."""
    tree_zones: list[Literal["all", "roads", "parking", "courtyards"]] = Field(default_factory=lambda: ["all"])
    """Where trees may be planted: all (whole free lawn, as before), roads (strip along roads and paths), parking (strip along parking patches), courtyards (near house walls); several allowed. Strip widths are assumptions (landscape.py)."""
    shrubs_enabled: bool = True
    """If True (with landscape_enabled), shrubs are placed along building walls and parking patches (distances: SP 42, table 6.3)."""
    shrub_species: list[str] = Field(default_factory=lambda: ["spirea", "cotoneaster", "barberry", "lilac", "rose"])
    """Shrub species used: spirea, cotoneaster, barberry, lilac, rose (named in the Smolny report of 14.11.2024); sizes per species are assumptions."""
    shrub_wall_belt: bool = True
    """Shrub belt along building walls (2.5 m from the wall, assumption)."""
    shrub_parking_hedge: bool = True
    """Shrub hedge along parking patches (1.0 m from the patch edge, assumption)."""
    parking_layout: Literal["along_roads", "free"] = "along_roads"
    """along_roads: roads are built first, surface parking patches are pressed to the road (no separate access roads); free: patches near the house, access road added if far."""
    road_style: Literal["minimal", "loop"] = "minimal"
    """Intra-block road scheme: minimal = shortest tree of fire access roads, dead ends only up to 150 m (SP 42, 8.49); loop = every dead end is closed by a second exit to the street (looped scheme, methodical guideline, secondary source)."""
    norm_mode: Literal["extended", "strict"] = "extended"
    """Reporting mode: extended = checks based on secondary sources and assumptions count as passed; strict = only checks based on a verified SP 42 text count as passed, the rest are reported as unverified."""
    fire_corridor_reserve: bool = False
    """True: buildings are set back from their plot boundary by margin(h) = minimum wall gap + half of the fire road width for the building height (SP 4.13130 p. 8.1.4, 8.1.6; app/logic/corridors.py), so that a fire access road with normative wall gaps fits between neighbouring buildings; service buildings are kept the same distance from residential ones. Reduces the achievable density. False: fixed INNER_BORDER (as before)."""
    fire_corridor_reserve_services: bool = True
    """Only with fire_corridor_reserve: also keep service buildings away from residential ones by the reserved corridor. False: services are placed into the free area as before (they may then stand closer than a fire road allows)."""
    service_grid_fallback: bool = False
    """False by default (opt-in). True: if random sampling finds no service plot, scan a regular grid (step 5 m) with the smallest plot of the project before giving up."""
    service_site_reserve: bool = False
    """False by default (opt-in). True: if some services found no space, residential buildings are generated again on blocks with sites cut out for the missing services (service_reserve.py); the second layout is kept only if it places more service types."""
    service_exclude_unservable_courts: bool = False
    """False by default (opt-in). True: service building projects with a courtyard/notch into which a fire access road cannot fit (inscribed circle of the notch between the minimum courtyard size and 2 x (SP 4.13130 p. 8.1.6 wall gap + road corner margin)) are not used; the norm (SP 4.13130 p. 8.1.9) requires a road into such a courtyard, and the road engine cannot enter it. If every project of a service type would be excluded, the type keeps all its projects."""
    service_projects_file: str = str( Path(__file__).resolve().parent / "service_projects.geojson")
    """path to service projects file with geometry and plot/building parameters"""
    seed: Optional[int] = None
    """random seed for service placement; None - non-deterministic"""

    def patched(self, patch: Dict[str, Any]) -> "GenParams":
        def deep_merge(a, b):
            if isinstance(a, dict) and isinstance(b, dict):
                c = dict(a)
                for k, v in b.items():
                    c[k] = deep_merge(c.get(k), v)
                return c
            return b if b is not None else a

        data = self.model_dump()
        merged = deep_merge(data, patch)
        return self.__class__.model_validate(merged)


class ParamsProvider:
    def __init__(self, base: GenParams):
        self._var: contextvars.ContextVar[GenParams] = contextvars.ContextVar(
            "gen_params", default=base
        )

    def current(self) -> GenParams:
        return self._var.get()

    @contextlib.contextmanager
    def override(self, new_params: GenParams) -> Iterator[None]:
        token = self._var.set(new_params)
        try:
            yield
        finally:
            self._var.reset(token)
