"""Tavily search pipeline: parallel, neighborhood-scoped civic searches."""
import asyncio
import logging
import re
from datetime import date, timedelta
from typing import Dict, List, Optional

from tavily import AsyncTavilyClient

from backend.cache import store
from backend.config import TAVILY_API_KEY
from backend.services import council, neighborhoods, records, sdci
from backend.services.dates import find_dates
from backend.services.geo import Location

log = logging.getLogger("blockwatch.search")

CITY_DOMAINS = ["seattle.gov", "seattle.legistar.com", "web.seattle.gov", "council.seattle.gov"]
REGIONAL_DOMAINS = ["soundtransit.org", "kingcounty.gov", "seattleschools.org"]
NEWS_DOMAINS = ["seattletimes.com", "mynorthwest.com", "kuow.org", "publicola.com", "theurbanist.org", "king5.com",
                "kiro7.com", "komonews.com", "southseattleemerald.com"]
CONTENT_CHARS = 1500
# Categories kept even without a local mention (citywide votes can still affect the block).
CITYWIDE_OK = {"council"}


def _queries(loc: Location) -> List[Dict]:
    """Tier 2 (official sites via Tavily) + Tier 3 (local news). Permits/notices come from sdci.py (Tier 1)."""
    p = loc.profile
    name = p["name"].split(" (")[0]
    subs = " ".join(p["sub_neighborhoods"][:3])
    street = p["streets"][0]
    center = p["plan_center"][0] if p["plan_center"] else name
    news = p["news_domains"] + NEWS_DOMAINS
    return [
        {"label": "sdot", "tier": 2, "query": f"SDOT project {name} {subs} {street} public comment construction",
         "include_domains": CITY_DOMAINS, "time_range": "year"},
        {"label": "transit", "tier": 2, "query": f"{name} Sound Transit light rail King County Metro project public comment open house",
         "include_domains": REGIONAL_DOMAINS, "time_range": "year"},
        {"label": "parks_planning", "tier": 2,
         "query": f"{name} {subs} Seattle Parks OPCD planning Department of Neighborhoods community meeting",
         "include_domains": ["seattle.gov"], "time_range": "year"},
        {"label": "council", "tier": 2, "query": f"Seattle City Council {name} {center} vote public hearing District {loc.district}",
         "include_domains": CITY_DOMAINS, "time_range": "month"},
        {"label": "news", "tier": 3, "query": f"{name} {subs} Seattle development proposal city council SDOT",
         "include_domains": news, "topic": "news", "time_range": "month"},
    ]


STALE_DAYS = 180
# Categories whose pages must show a recent date to be trusted as current.
NEEDS_RECENT_DATE = {"design_review"}


# Index/listing pages (blog tags, archives, pagination) are never a single actionable item.
_LISTING_URL = re.compile(r"/(tag|tags|category|author|archives?)/|/page/\d+/?$", re.I)


def _others_mentioned(loc: Location, text: str, names_only: bool = True) -> int:
    """How many *other* neighborhoods are referenced in the text (terms shared with ours don't count)."""
    ours = set(neighborhoods.terms(loc.profile))
    count = 0
    for n in neighborhoods.all_profiles():
        if n["id"] == loc.neighborhood_id:
            continue
        if any(t not in ours for t in neighborhoods.mentions(n, text, names_only=names_only)):
            count += 1
    return count


_CIVIC_DECISION = re.compile(r"\b(vote[sd]?|hearing|legislation|ordinance|council bill|resolution|public comment|rezon\w*|zoning)\b", re.I)


def _citywide_decision(r: Dict, dates: List[str], others_head: int, today: date) -> bool:
    """A citywide council item is worth passing on only if it is a recent/upcoming decision, not a bio or calendar page."""
    recent = (today - timedelta(days=60)).isoformat()
    return (r["category"] in CITYWIDE_OK and not others_head and bool(dates) and dates[-1] >= recent
            and bool(_CIVIC_DECISION.search(f"{r['title']} {r['content']}")))


def localize(loc: Location, results: List[Dict], today: Optional[date] = None) -> List[Dict]:
    """Keep results that are about this neighborhood and still current.

    - local: title/url names this neighborhood, or the content does and the page is not a
      citywide list (pages naming 4+ other neighborhoods are lists/menus/plans).
    - fresh: newest date on the page is within STALE_DAYS (or in the future); design-review pages
      must show such a date at all.
    Council items are kept even when citywide.
    """
    today = today or date.today()
    cutoff = (today - timedelta(days=STALE_DAYS)).isoformat()
    kept = []
    for r in results:
        head = f"{r['title']} {r['url']}"
        hits = neighborhoods.mentions(loc.profile, f"{head} {r['content']}")
        head_hits = neighborhoods.mentions(loc.profile, head)
        others_head = _others_mentioned(loc, head, names_only=False)
        others_all = _others_mentioned(loc, r["content"])
        local = bool(head_hits) or (bool(hits) and others_all < 4 and not others_head)
        dates = find_dates(f"{r.get('published_date') or ''} {r['content']}", today)
        r["local_mentions"] = hits[:8]
        r["dates_found"] = dates[-6:]
        fresh = (not dates and r["category"] not in NEEDS_RECENT_DATE) or (dates and dates[-1] >= cutoff)
        if _LISTING_URL.search(r["url"]):
            r["drop_reason"] = "listing page"
        elif not fresh:
            r["drop_reason"] = "stale"
        elif not (local or _citywide_decision(r, dates, others_head, today)):
            r["drop_reason"] = "not local"
        else:
            kept.append(r)
    return kept


async def _one(client: AsyncTavilyClient, q: Dict) -> List[Dict]:
    params = {k: v for k, v in q.items() if k not in {"label", "query", "tier"}}
    try:
        res = await client.search(q["query"], search_depth="advanced", max_results=6, **params)
    except Exception as exc:  # one failed search should not kill the brief
        log.warning("tavily search %s failed: %s", q["label"], exc)
        return []
    out = []
    for r in res.get("results", []):
        out.append({
            "category": q["label"],
            "source_tier": q["tier"],
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "published_date": r.get("published_date"),
            "content": (r.get("content") or "")[:CONTENT_CHARS],
            "score": r.get("score", 0),
        })
    return out


async def _deepen(loc: Location, results: List[Dict], limit: int = 3) -> None:
    """Tavily extract for kept PDFs / undated city pages: replace the snippet with the passage about this neighborhood."""
    targets = [r for r in results if r["source_tier"] == 2 and (r["url"].lower().endswith(".pdf") or not r.get("dates_found"))][:limit]
    pages = {p["url"]: p["content"] for p in await extract([r["url"] for r in targets])}
    for r in targets:
        text = pages.get(r["url"]) or ""
        hits = neighborhoods.mentions(loc.profile, text)
        if not hits:
            continue
        i = neighborhoods._norm(text).find(neighborhoods._norm(hits[0]))
        r["content"] = text[max(0, i - 500): i + CONTENT_CHARS - 500]
        r["dates_found"] = find_dates(r["content"])[-6:]
        r["extracted"] = True


async def search_neighborhood(loc: Location, use_cache: bool = True) -> List[Dict]:
    """Tier 1 official records (SDCI, council agendas) + Tier 2/3 Tavily results, filtered and de-duplicated."""
    cache_key = f"v4|{loc.neighborhood_id}"
    if use_cache:
        cached = store.get("search", cache_key)
        if cached is not None:
            return cached

    sdci_task = asyncio.ensure_future(sdci.for_neighborhood(loc))
    batches: List[List[Dict]] = []
    if TAVILY_API_KEY:
        client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
        if records.age_seconds(council.SOURCE) > sdci.MAX_AGE_S:
            asyncio.ensure_future(council.ingest())  # refresh in the background; next request uses it
        batches = await asyncio.gather(*(_one(client, q) for q in _queries(loc)))
    else:
        log.warning("TAVILY_API_KEY not set: official data only")
    try:
        official = await sdci_task
    except Exception as exc:
        log.warning("SDCI data unavailable: %s", exc)
        official = []
    official += council.for_neighborhood(loc.neighborhood_id)

    seen, web = set(), []
    for r in sorted((r for b in batches for r in b), key=lambda r: -(r["score"] or 0)):
        if r["url"] and r["url"] not in seen:
            seen.add(r["url"])
            web.append(r)
    web = localize(loc, web)
    if web:
        await _deepen(loc, web)
    results = official + web

    if results:
        store.put("search", cache_key, results)
    return results


async def extract(urls: List[str]) -> List[Dict]:
    """Pull full page text for a few URLs (used to deepen a single card)."""
    if not TAVILY_API_KEY or not urls:
        return []
    client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
    try:
        res = await client.extract(urls[:5], extract_depth="basic", format="text")
    except Exception as exc:
        log.warning("tavily extract failed: %s", exc)
        return []
    return [{"url": r.get("url"), "content": (r.get("raw_content") or "")[:6000]} for r in res.get("results", [])]
