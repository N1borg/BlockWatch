"""Offline regression tests for the data pipeline (no network)."""
from datetime import date

from backend.models import Brief
from backend.services import claude, geo, neighborhoods, search
from backend.services.dates import find_dates
from backend.services.sdci import parse_notices

TODAY = date(2026, 12, 12)

# Excerpt of the real SDCI bulletin text (Dec 7, 2026 edition, pypdf output) + an Oct application notice.
BULLETIN = """Page  2  of  5  Director's Analysis and Decision for project  3036782 -LU (Click for complete notice information)
Address:   1447  NW  65 TH ST Project:   3036782-LU Area:   North / Northwest Notice Date:   12/7/2026
Project Description Land Use application to allow a  5 -story,  60 -unit apartment  building with retail.
Appeals must be submitted by:   12/21/2026 Application - Revised for project 3043398-LU (Click for complete notice information)
Address: 6601 NE WINDERMERE RD Project: 3043398-LU Area: Northeast Notice Date: 10/1/2026 Project Description
Land Use Application to subdivide one parcel into three parcels of land. Comments may be submitted through: 10/14/2026"""


def test_parse_notices():
    ns = {n["project_number"]: n for n in parse_notices(BULLETIN)}
    assert ns["3036782-LU"]["appeal_deadline"] == "2026-12-21"
    assert ns["3036782-LU"]["address"] == "1447 NW 65TH ST"
    assert "5-story, 60-unit" in ns["3036782-LU"]["description"]
    assert ns["3043398-LU"]["action"] == "Application - Revised"
    assert ns["3043398-LU"]["comment_deadline"] == "2026-10-14"


def test_find_dates():
    assert find_dates("Comments through 12/21/2026 and May 19, 2025", TODAY) == ["2025-05-19", "2026-12-21"]
    assert find_dates("comment period ends Dec 19", TODAY) == ["2026-12-19"]


def test_resolve_neighborhood():
    assert geo.resolve(None, "ballard").council_member.startswith("District 6")
    assert geo.resolve("1447 NW 65th St, 98117").neighborhood_id == "ballard"
    assert geo.resolve("400 Broadway E").neighborhood_id == "capitol-hill"


def _r(category, title, url, content, published=None):
    return {"category": category, "title": title, "url": url, "content": content, "published_date": published, "score": 0.5}


def test_localize_filters():
    loc = geo.resolve(None, "ballard")
    results = [
        _r("news", "Ballard rezone hearing", "https://x/1", "Hearing on NW Market St project", "2026-12-01"),
        _r("design_review", "Meeting Detail", "https://x/2", "904 NW Market St EDG meeting May 19, 2025"),
        _r("sdot", "Renton Ave S Safety", "https://x/3", "Other projects: Ballard Bridge"),
        _r("council", "Strauss Archives", "https://council.seattle.gov/tag/strauss/page/2", "Ballard"),
        _r("news", "Bird flu", "https://x/5", "Idaho cattle", "2026-11-22"),
    ]
    kept = [r["url"] for r in search.localize(loc, results, TODAY)]
    assert kept == ["https://x/1"]
    reasons = {r["url"]: r.get("drop_reason") for r in results}
    assert reasons["https://x/2"] == "stale"
    assert reasons["https://x/3"] == "not local"
    assert reasons["https://council.seattle.gov/tag/strauss/page/2"] == "listing page"


def test_clean_cards_grounding():
    loc = geo.resolve(None, "ballard")
    results = [{"url": "https://ok", "content": "Appeals must be submitted by 12/21/2026", "appeal_deadline": "2026-12-21"}]
    card = dict(id="a", title="t", whats_happening="w", why_it_matters="y", how_to_act="h", council_member="WRONG",
                project_number="3036782-LU", sources=[{"title": "s", "url": "https://ok"}])
    brief = Brief(neighborhood="Ballard", cards=[
        dict(card, deadline="2026-12-21"),
        dict(card, id="b", deadline="2026-12-30"),                                    # date not in source -> null
        dict(card, id="c", deadline=None, sources=[{"title": "x", "url": "https://made.up"}]),  # bad url -> dropped
    ])
    out = claude._clean_cards(brief, loc, results)
    assert [c.id for c in out.cards] == ["a", "b"]
    assert out.cards[0].deadline == "2026-12-21" and out.cards[1].deadline is None
    assert all(c.council_member == "District 6 — Dan Strauss" for c in out.cards)


def test_every_profile_has_required_fields():
    for n in neighborhoods.all_profiles():
        for k in ("id", "name", "district", "zips", "streets", "design_review_board"):
            assert n.get(k), (n["id"], k)
        assert isinstance(n.get("sub_neighborhoods"), list), n["id"]
