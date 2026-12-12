"""Neighborhood (selected, or inferred from an address) -> search profile + council district."""
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Optional

from backend.services import neighborhoods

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


def resolve(address: Optional[str] = None, neighborhood: Optional[str] = None) -> Location:
    """`neighborhood` may be a profile id ("ballard") or a name; otherwise infer from `address`."""
    prof = neighborhoods.get(neighborhood or "") or (neighborhoods.match_address(neighborhood) if neighborhood else None)
    if not prof and address:
        prof = neighborhoods.match_address(address)
    prof = prof or neighborhoods.get(DEFAULT_ID)
    member, email, salutation = council_for(prof["district"])
    return Location(address=address or prof["name"], neighborhood=prof["name"], neighborhood_id=prof["id"],
                    district=prof["district"], council_member=member, council_email=email,
                    council_salutation=salutation, profile=prof, district_shares=prof.get("district_shares", {}))
