"""Point-in-polygon lookups against official City of Seattle GIS layers (no extra dependencies).

Layers (downloaded from the City's ArcGIS Hub, committed under backend/gis/):
- council_districts.geojson: "Seattle City Council District 2024" (C_DISTRICT 1-7)
- neighborhoods.geojson:     "Neighborhood Map Atlas Neighborhoods" (L_HOOD / S_HOOD, 94 areas)
Refresh with:  python -m backend.ingest --gis
"""
import json
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Tuple

from backend.config import GIS_DIR

ARCGIS = "https://services.arcgis.com/ZOyb2t4B0UYuYNYH/arcgis/rest/services"
LAYERS = {
    "council_districts.geojson": f"{ARCGIS}/Seattle_City_Council_Districts/FeatureServer/0/query"
                                 "?where=1%3D1&outFields=C_DISTRICT,DISPLAY_NAME&outSR=4326&geometryPrecision=5&f=geojson",
    "neighborhoods.geojson": f"{ARCGIS}/nma_nhoods_sub/FeatureServer/0/query"
                             "?where=1%3D1&outFields=L_HOOD,S_HOOD,S_HOOD_ALT_NAMES&outSR=4326&geometryPrecision=5&f=geojson",
}

Ring = List[Tuple[float, float]]  # (lon, lat)


def _polygons(geom: Dict) -> List[List[Ring]]:
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def _in_ring(x: float, y: float, ring: Ring) -> bool:
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _in_polygon(x: float, y: float, poly: List[Ring]) -> bool:
    return _in_ring(x, y, poly[0]) and not any(_in_ring(x, y, hole) for hole in poly[1:])


class _Layer:
    def __init__(self, path):
        self.features = []
        for f in json.loads(path.read_text())["features"]:
            polys = _polygons(f["geometry"] or {})
            pts = [p for poly in polys for p in poly[0]]
            if not pts:
                continue
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.features.append((f["properties"], polys, (min(xs), min(ys), max(xs), max(ys))))

    def at(self, lat: float, lon: float) -> Optional[Dict]:
        for props, polys, (x0, y0, x1, y1) in self.features:
            if x0 <= lon <= x1 and y0 <= lat <= y1 and any(_in_polygon(lon, lat, p) for p in polys):
                return props
        return None

    def bbox(self, pred) -> Optional[Tuple[float, float, float, float]]:
        boxes = [b for props, _, b in self.features if pred(props)]
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


@lru_cache(maxsize=None)
def _layer(name: str) -> _Layer:
    return _Layer(GIS_DIR / name)


def district_at(lat, lon) -> Optional[str]:
    try:
        p = _layer("council_districts.geojson").at(float(lat), float(lon))
    except (TypeError, ValueError):
        return None
    return str(p["C_DISTRICT"]) if p else None


def atlas_area_at(lat, lon) -> Optional[str]:
    """Neighborhood Map Atlas small area (S_HOOD), e.g. 'Whittier Heights'."""
    try:
        p = _layer("neighborhoods.geojson").at(float(lat), float(lon))
    except (TypeError, ValueError):
        return None
    return p["S_HOOD"] if p else None


def bbox_for_areas(areas: Iterable[str]) -> Optional[Tuple[float, float, float, float]]:
    """(min_lon, min_lat, max_lon, max_lat) around the given atlas areas."""
    wanted = set(areas)
    return _layer("neighborhoods.geojson").bbox(lambda p: p["S_HOOD"] in wanted)


def sample_points(area: str, n: int = 7):
    """Grid points inside one atlas area (used to compute a neighborhood's council districts)."""
    layer = _layer("neighborhoods.geojson")
    for props, polys, (x0, y0, x1, y1) in layer.features:
        if props["S_HOOD"] != area:
            continue
        for i in range(n):
            for j in range(n):
                x, y = x0 + (x1 - x0) * (i + 0.5) / n, y0 + (y1 - y0) * (j + 0.5) / n
                if any(_in_polygon(x, y, p) for p in polys):
                    yield y, x
