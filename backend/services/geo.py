"""Neighborhood (selected, or inferred from an address) -> search profile + council district."""
import json
import logging
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional, Tuple

import httpx

from backend.services import gis, neighborhoods

log = logging.getLogger("blockwatch.geo")
GEOCODER = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"  # public, no key

_COUNCIL = json.loads((Path(__file__).parent / "council_districts.json").read_text())["districts"]
AT_LARGE = "Seattle City Council (at-large)"
DEFAULT_ID = "ballard"


@dataclass
class Location:
    address: str
    neighborhood: str
    neighborhood_id: str
    district: Optional[str]
    council_member: str
    council_email: str
    council_salutation: str
    profile: Dict = field(repr=False, default_factory=dict)
    district_shares: Dict = field(default_factory=dict)

    def dict(self):
        d = asdict(self)
        d.pop("profile")
        return d


def council_for(district: Optional[str]):
    """(display string, email, salutation) for a council district number."""
    d = _COUNCIL.get(district or "")
    if not d:
        return AT_LARGE, "council@seattle.gov", "Members of the Seattle City Council"
    return f"District {district} — {d['member']}", d["email"], f"Councilmember {d['member']}"


class UnknownLocation(ValueError):
    """The neighborhood or address is not one of the Seattle areas BlockWatch covers."""


@lru_cache(maxsize=512)
def geocode(address: str) -> Optional[Tuple[float, float]]:
    """(lat, lon) for a street address in Seattle, or None (no house number, no match, or service down)."""
    if not re.search(r"\d+\s+\w", address):
        return None
    q = address if re.search(r"seattle", address, re.I) else f"{address}, Seattle, WA"
    try:
        r = httpx.get(GEOCODER, params={"address": q, "benchmark": "Public_AR_Current", "format": "json"}, timeout=5)
        m = r.json()["result"]["addressMatches"]
        if m:
            return float(m[0]["coordinates"]["y"]), float(m[0]["coordinates"]["x"])
    except Exception as exc:
        log.info("geocoder unavailable: %s", exc)
    return None


def _profile_for_point(lat: float, lon: float) -> Optional[Dict]:
    area = gis.atlas_area_at(lat, lon)
    if not area:
        return None
    return next((p for p in neighborhoods.all_profiles() if area in (p.get("atlas_areas") or [])), None)


def _location(prof: Dict, address: Optional[str], district: Optional[str] = None) -> Location:
    district = district or prof["district"]
    member, email, salutation = council_for(district)
    return Location(address=address or prof["name"], neighborhood=prof["name"], neighborhood_id=prof["id"],
                    district=district, council_member=member, council_email=email,
                    council_salutation=salutation, profile=prof, district_shares=prof.get("district_shares", {}))


def resolve(address: Optional[str] = None, neighborhood: Optional[str] = None, strict: bool = False) -> Location:
    """`neighborhood` may be a profile id ("ballard") or a name. Otherwise a street address is geocoded and placed
    with the City GIS layers (neighborhood + its own council district); then name/street/zip matching.
    strict=True raises UnknownLocation instead of defaulting to Ballard."""
    if neighborhood:
        prof = neighborhoods.get(neighborhood) or neighborhoods.match_address(neighborhood)
        if prof:
            return _location(prof, address)
        if strict:
            raise UnknownLocation(f"'{neighborhood}' is not a Seattle neighborhood BlockWatch covers")
    if address and address.strip():
        point = geocode(address.strip())
        if point:
            prof = _profile_for_point(*point)
            if prof:
                return _location(prof, address, gis.district_at(*point))
            if strict:
                raise UnknownLocation(f"'{address}' is outside the Seattle neighborhoods BlockWatch covers")
        prof = neighborhoods.match_address(address)
        if prof:
            return _location(prof, address)
        if strict:
            raise UnknownLocation(f"Couldn't place '{address}'. Pick your neighborhood from the list instead")
    return _location(neighborhoods.get(DEFAULT_ID), address)
