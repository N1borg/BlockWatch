"""Neighborhood search profiles: the selectable zones and every term that identifies them."""
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

_PATH = Path(__file__).parent / "neighborhoods.json"


@lru_cache(maxsize=1)
def _all() -> Dict[str, Dict]:
    return {n["id"]: n for n in json.loads(_PATH.read_text())["neighborhoods"]}


def all_profiles() -> List[Dict]:
    return list(_all().values())


@lru_cache(maxsize=None)
def _name_terms(nid: str) -> tuple:
    n = _all()[nid]
    names = [n["name"].split(" (")[0]] + n["sub_neighborhoods"]
    names += [p.strip() for p in re.split(r"&|,", n["name"].split(" (")[0]) if p.strip()]
    return tuple(sorted({t for t in names if len(t) > 3}, key=len, reverse=True))


def list_public() -> List[Dict]:
    """What the frontend dropdown needs."""
    return [{"id": n["id"], "name": n["name"], "district": n["district"],
             "sub_neighborhoods": n["sub_neighborhoods"], "verified": n["verified"]} for n in _all().values()]


def get(nid: str) -> Optional[Dict]:
    return _all().get((nid or "").strip().lower())


def terms(n: Dict) -> List[str]:
    """Every phrase that ties a page to this neighborhood (used by the local-relevance filter)."""
    names = [n["name"].split(" (")[0]] + n["sub_neighborhoods"] + n["plan_center"] + n["landmarks"]
    names += [p.strip() for p in re.split(r"&|,", n["name"]) if p.strip()]
    return sorted({t for t in names + n["streets"] + n["zips"] if t}, key=len, reverse=True)


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"(\d+) (th|st|nd|rd)\b", r"\1\2", s)
    s = re.sub(r"\b(avenue)\b", "ave", s)
    s = re.sub(r"\b(street)\b", "st", s)
    s = re.sub(r"\b(northwest)\b", "nw", s)
    s = re.sub(r"\b(northeast)\b", "ne", s)
    s = re.sub(r"\b(southwest)\b", "sw", s)
    return re.sub(r"\s+", " ", s)


def mentions(n: Dict, text: str, names_only: bool = False) -> List[str]:
    """Which of the neighborhood's terms appear in a piece of text."""
    t = _norm(text)
    vocab = _name_terms(n["id"]) if names_only else terms(n)
    return [term for term in vocab if re.search(rf"(?<![\w]){re.escape(_norm(term))}(?![\w])", t)]


def match_address(address: str) -> Optional[Dict]:
    """Best neighborhood for a free-text address: names > streets > zips (scored by specificity)."""
    best, best_score = None, 0
    for n in _all().values():
        score = 0
        hits = mentions(n, address)
        for h in hits:
            if h in n["zips"]:
                score += 1
            elif h in n["streets"]:
                score += 2
            else:
                score += 3
        if score > best_score:
            best, best_score = n, score
    return best
