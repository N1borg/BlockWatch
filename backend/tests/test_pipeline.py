"""Offline regression tests for the data pipeline (no network)."""
from datetime import date

from backend.models import ClaudeBrief
from backend.services import claude, fallback, geo, gis, neighborhoods, records, search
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


def _ccard(**kw):
    base = dict(id="a", title="5-story building", category="Housing & Zoning", whats_happening="A design review happened.",
                why_it_matters="More homes.", how_to_act="Appeal by Dec 21", project_number="3036782-LU",
                sources=[{"title": "s", "url": "https://ok"}], deadline="2026-12-21",
                glossary=[{"term": "design review", "plain_english": "x"}, {"term": "SEPA", "plain_english": "y"}],
                es={"title": "Edificio"})
    base.update(kw)
    return base


def test_to_contract_grounding():
    loc = geo.resolve(None, "ballard")
    results = [{"url": "https://ok", "content": "Appeals must be submitted by 12/21/2026", "appeal_deadline": "2026-12-21",
                "project_number": "3036782-LU", "council_district": "6"},
               {"url": "https://d5", "content": "Project 3044999-LU at 9711 12th Ave NW", "project_number": "3044999-LU",
                "council_district": "5"}]
    brief = ClaudeBrief(neighborhood="Ballard", cards=[
        _ccard(),
        _ccard(id="b", deadline="2026-12-30", project_number="ST-INVENTED-1", category="Made Up"),  # bad date/number/category
        _ccard(id="c", sources=[{"title": "x", "url": "https://made.up"}]),                         # bad url -> dropped
        _ccard(id="d", deadline=None, project_number="3044999-LU", sources=[{"title": "d5", "url": "https://d5"}]),
    ])
    out = {c.id: c for c in claude._to_contract(brief, loc, results).cards}
    assert set(out) == {"a", "b", "d"}
    assert out["a"].deadline == "2026-12-21" and out["a"].project_number == "3036782-LU"
    assert [g.term for g in out["a"].glossary] == ["design review"]          # SEPA not in card text
    assert out["b"].deadline == "" and out["b"].project_number == "" and out["b"].category == "Other"
    assert out["a"].council_member == "District 6 — Dan Strauss"
    assert out["d"].council_member == "District 5 — Nilu Jenks"               # project's own district (GIS)
    assert out["d"].council_email == "nilu.jenks@seattle.gov"


def test_gis_and_record_location():
    assert gis.district_at(47.67519057, -122.36550011) == "6"                # 6400 8th Ave NW
    assert gis.atlas_area_at(47.67519057, -122.36550011) == "West Woodland"
    r = records.locate(records.record(project_no="3044422-LU", lat="47.67519057", lon="-122.36550011"))
    assert r["neighborhood_ids"] == ["ballard"] and r["council_district"] == "6" and r["located_by"] == "coordinates"
    r2 = records.locate(records.record(project_no="x", area="North / Northwest", address="1447 NW 65TH ST"))
    assert r2["neighborhood_ids"] == ["ballard"] and r2["located_by"] == "area+street"


def test_demo_fixture_matches_contract():
    b = fallback.demo_brief()
    assert b.neighborhood == "Ballard" and len(b.cards) >= 3
    assert all(c.sources and c.council_member for c in b.cards)


def test_every_profile_has_required_fields():
    for n in neighborhoods.all_profiles():
        for k in ("id", "name", "district", "zips", "streets", "design_review_board"):
            assert n.get(k), (n["id"], k)
        assert isinstance(n.get("sub_neighborhoods"), list), n["id"]


def test_resolve_any_neighborhood_and_unknown(monkeypatch):
    monkeypatch.setattr(geo, "geocode", lambda a: (47.65805, -122.34935) if "Leary" in a else None)  # Fremont, D6 side
    assert geo.resolve(None, "columbia-city").district == "2"
    assert geo.resolve(None, "Rainier Valley").neighborhood_id == "columbia-city"
    loc = geo.resolve("4001 Leary Way NW")
    assert loc.neighborhood_id == "fremont" and loc.district == "6"           # GIS district of the address itself
    for bad in [(None, "atlantis"), ("Portland, OR", None)]:
        try:
            geo.resolve(*bad, strict=True)
            assert False, bad
        except geo.UnknownLocation:
            pass
    assert geo.resolve(None, "atlantis").neighborhood_id == "ballard"         # non-strict callers keep the default


def test_brief_cache_shared_by_en_and_es():
    from backend.models import BriefRequest
    from backend.routes.api import _brief_key
    loc = geo.resolve(None, "fremont")
    req = BriefRequest(neighborhood="fremont")
    assert _brief_key(loc, req, "es") == _brief_key(loc, req, "en") != _brief_key(loc, req, "vi")


def test_stale_brief_served_instantly_and_refreshed_once(monkeypatch, tmp_path):
    import asyncio
    import time as _time

    from backend.cache import store
    from backend.models import Brief, BriefRequest
    from backend.routes import api

    monkeypatch.setattr(store, "CACHE_DIR", tmp_path)
    req = BriefRequest(neighborhood="fremont")
    key = api._brief_key(geo.resolve(None, "fremont"), req, "en")
    store.put("brief", key, Brief(neighborhood="Fremont", cards=[]).model_dump())
    p = store._path("brief", key)
    entry = __import__("json").loads(p.read_text()); entry["ts"] = _time.time() - 10 * 3600
    p.write_text(__import__("json").dumps(entry))

    calls = []

    async def fake_generate(loc, r):
        calls.append(r.refresh)
        await asyncio.sleep(0.05)
        b = Brief(neighborhood="Fremont (new)", cards=[])
        store.put("brief", key, b.model_dump())
        return b

    monkeypatch.setattr(api, "_generate_brief", fake_generate)

    async def run():
        first, second = await asyncio.gather(api._live_brief(req), api._live_brief(req))
        assert first.neighborhood == second.neighborhood == "Fremont"       # stale copy, no waiting
        await asyncio.sleep(0.1)
        assert calls == [True]                                               # exactly one background refresh
        assert (await api._live_brief(req)).neighborhood == "Fremont (new)"  # refreshed copy now served
    asyncio.run(run())
