"""Address -> neighborhood + council district (offline, deterministic)."""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

_DATA = json.loads((Path(__file__).parent / "council_districts.json").read_text())

# Street-name hints for addresses that omit the neighborhood and zip.
_STREET_HINTS = {
    "nw market": "Ballard", "ballard ave": "Ballard", "leary": "Ballard", "15th ave nw": "Ballard", "24th ave nw": "Ballard",
    "n 36th": "Fremont", "fremont ave": "Fremont", "broadway e": "Capitol Hill", "e pike": "Capitol Hill",
    "california ave sw": "West Seattle", "rainier ave": "Columbia City", "university way": "University District",
}

AT_LARGE = "Seattle City Council (at-large)"


@dataclass
class Location:
    address: str
    neighborhood: str
    district: Optional[str]
    council_member: str
    council_email: str
    council_salutation: str

    def dict(self):
        return asdict(self)


def _council(district: Optional[str]):
    d = _DATA["districts"].get(district or "")
    if not d:
        return AT_LARGE, "council@seattle.gov", "Members of the Seattle City Council"
    return f"District {district} — {d['member']}", d["email"], f"Councilmember {d['member']}"


def resolve(address: str, neighborhood_hint: Optional[str] = None) -> Location:
    text = f"{neighborhood_hint or ''} {address}".lower()
    neighborhood, district = None, None

    for name, dist in sorted(_DATA["neighborhoods"].items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(name)}\b", text):
            neighborhood, district = name.title(), dist
            break

    if not neighborhood:
        m = re.search(r"\b(98\d{3})\b", text)
        if m and m.group(1) in _DATA["zips"]:
            neighborhood, district = _DATA["zips"][m.group(1)]

    if not neighborhood:
        for hint, name in _STREET_HINTS.items():
            if hint in text:
                neighborhood = name
                district = _DATA["neighborhoods"].get(name.lower())
                break

    member, email, salutation = _council(district)
    return Location(address=address, neighborhood=neighborhood or "Seattle", district=district,
                    council_member=member, council_email=email,
                    council_salutation=salutation)
