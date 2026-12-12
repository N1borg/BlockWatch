"""Normalized civic records (the schema from the team's sources guide) + a small JSON store.

Core fields (Suggestions_for_sources.md):
    project_no, title, type, address, area, council_district, notice_date,
    comment_deadline, description, source_url, source_tier, raw_text
Extras we also keep:
    appeal_deadline, meeting_date, status, lat, lon, atlas_area, neighborhood_ids, source, fetched_at, routine

source_tier: 1 = structured official feed, 2 = official site via Tavily, 3 = local news.
Records are joined on project_no; location comes from coordinates (GIS), then zip, then the notice's Area.
"""
import json
import re
import time
from typing import Dict, Iterable, List, Optional

from backend.config import STORE_DIR
from backend.services import gis, neighborhoods

ROUTINE = re.compile(r"subdivide one development site into|adjust the boundary|unit lots|MHA\) payment|new parking space", re.I)

# Bulletin "Area" -> neighborhoods it can contain (last-resort location when a notice has no coordinates).
BULLETIN_AREAS = {
    "North / Northwest": {"ballard", "fremont", "phinney-greenwood", "crown-hill", "green-lake", "bitter-lake", "northgate", "wallingford"},
    "Northeast": {"university-district", "roosevelt-ravenna", "northeast-seattle", "lake-city", "northgate", "wallingford"},
    "Downtown / Central": {"downtown-belltown", "pioneer-square-cid", "capitol-hill", "central-district", "south-lake-union", "eastlake"},
    "Magnolia / Queen Anne": {"magnolia", "queen-anne", "south-lake-union"},
    "South": {"beacon-hill", "columbia-city", "rainier-beach", "georgetown-sodo", "pioneer-square-cid"},
    "West Seattle": {"west-seattle", "delridge-south-park"},
}

_ATLAS_TO_PROFILE = None


def _atlas_to_profile() -> Dict[str, str]:
    global _ATLAS_TO_PROFILE
    if _ATLAS_TO_PROFILE is None:
        _ATLAS_TO_PROFILE = {a: n["id"] for n in neighborhoods.all_profiles() for a in n.get("atlas_areas", [])}
    return _ATLAS_TO_PROFILE


def record(**kw) -> Dict:
    base = {k: None for k in ("project_no", "title", "type", "address", "area", "council_district", "notice_date",
                              "comment_deadline", "description", "source_url", "source_tier", "raw_text",
                              "appeal_deadline", "meeting_date", "status", "lat", "lon", "atlas_area", "source")}
    base.update(kw)
    base.setdefault("neighborhood_ids", [])
    base["fetched_at"] = base.get("fetched_at") or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    base["routine"] = bool(ROUTINE.search(base.get("description") or ""))
    return base


def locate(r: Dict, zip_code: Optional[str] = None) -> Dict:
    """Fill council_district / atlas_area / neighborhood_ids: coordinates first, then zip, then bulletin Area + street."""
    how = None
    if r.get("lat") and r.get("lon"):
        r["council_district"] = gis.district_at(r["lat"], r["lon"]) or r.get("council_district")
        r["atlas_area"] = gis.atlas_area_at(r["lat"], r["lon"])
        pid = _atlas_to_profile().get(r["atlas_area"] or "")
        if pid:
            r["neighborhood_ids"], how = [pid], "coordinates"
    if not r["neighborhood_ids"] and zip_code:
        r["neighborhood_ids"] = [n["id"] for n in neighborhoods.all_profiles() if zip_code in n["zips"]]
        how = "zip" if r["neighborhood_ids"] else None
    if not r["neighborhood_ids"] and r.get("area") in BULLETIN_AREAS and r.get("address"):
        cands = [n for n in neighborhoods.all_profiles() if n["id"] in BULLETIN_AREAS[r["area"]]]
        r["neighborhood_ids"] = [n["id"] for n in cands if any(s in n["streets"] for s in neighborhoods.mentions(n, r["address"]))]
        how = "area+street" if r["neighborhood_ids"] else None
    r["located_by"] = how
    return r


# ---- store -------------------------------------------------------------------

def _path(source: str):
    return STORE_DIR / f"{source}.json"


def load(source: str) -> Dict:
    try:
        return json.loads(_path(source).read_text())
    except (OSError, ValueError):
        return {"updated_at": 0, "records": []}


def save(source: str, records: List[Dict]) -> None:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    _path(source).write_text(json.dumps({"updated_at": time.time(), "records": records}, indent=1, ensure_ascii=False))


def age_seconds(source: str) -> float:
    return time.time() - load(source).get("updated_at", 0)


def for_neighborhood(sources: Iterable[str], nid: str) -> List[Dict]:
    return [r for s in sources for r in load(s)["records"] if nid in (r.get("neighborhood_ids") or [])]
