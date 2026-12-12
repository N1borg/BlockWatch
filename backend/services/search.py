"""Tavily search pipeline: parallel, neighborhood-scoped civic searches."""
import asyncio
import logging
from typing import Dict, List

from tavily import AsyncTavilyClient

from backend.cache import store
from backend.config import TAVILY_API_KEY
from backend.services import neighborhoods
from backend.services.geo import Location

log = logging.getLogger("blockwatch.search")

CITY_DOMAINS = ["seattle.gov", "seattle.legistar.com", "web.seattle.gov", "cosweb.seattle.gov"]
NEWS_DOMAINS = ["seattletimes.com", "kuow.org", "publicola.com", "theurbanist.org", "kiro7.com", "king5.com",
                "komonews.com", "axios.com", "mynorthwest.com", "southseattleemerald.com"]
CONTENT_CHARS = 1500
# Categories kept even without a local mention (citywide votes can still affect the block).
CITYWIDE_OK = {"council"}


def _queries(loc: Location) -> List[Dict]:
    p = loc.profile
    name = p["name"].split(" (")[0]
    streets = " ".join(p["streets"][:3])
    subs = " ".join(p["sub_neighborhoods"][:3])
    center = p["plan_center"][0] if p["plan_center"] else name
    news = p["news_domains"] + NEWS_DOMAINS
    return [
        # SDCI pages name street addresses, not neighborhoods -> search by street and zip.
        {"label": "permits", "query": f"SDCI land use application {streets} Seattle",
         "include_domains": ["web.seattle.gov", "seattle.gov"]},
        {"label": "permits_zip", "query": f"SDCI land use notice of application public comment {' '.join(p['zips'])} Seattle",
         "include_domains": ["web.seattle.gov", "seattle.gov"]},
        {"label": "design_review", "query": f"{p['design_review_board']} Design Review Board meeting {name} {p['streets'][0]}",
         "include_domains": CITY_DOMAINS},
        {"label": "sdot", "query": f"SDOT project {name} {subs} {p['streets'][0]} construction",
         "include_domains": CITY_DOMAINS, "time_range": "year"},
        {"label": "council", "query": f"Seattle City Council {name} {center} vote public hearing District {loc.district}",
         "include_domains": CITY_DOMAINS + ["council.seattle.gov"], "time_range": "month"},
        {"label": "news", "query": f"{name} {subs} Seattle development proposal city council SDOT",
         "include_domains": news, "topic": "news", "time_range": "month"},
    ]


def localize(loc: Location, results: List[Dict]) -> List[Dict]:
    """Tag each result with the neighborhood terms it mentions; drop non-local ones (except citywide council items)."""
    kept = []
    for r in results:
        hits = neighborhoods.mentions(loc.profile, f"{r['title']} {r['url']} {r['content']}")
        r["local_mentions"] = hits[:8]
        if hits or r["category"] in CITYWIDE_OK:
            kept.append(r)
    return kept


async def _one(client: AsyncTavilyClient, q: Dict) -> List[Dict]:
    params = {k: v for k, v in q.items() if k not in {"label", "query"}}
    try:
        res = await client.search(q["query"], search_depth="advanced", max_results=6, **params)
    except Exception as exc:  # one failed search should not kill the brief
        log.warning("tavily search %s failed: %s", q["label"], exc)
        return []
    out = []
    for r in res.get("results", []):
        out.append({
            "category": q["label"],
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "published_date": r.get("published_date"),
            "content": (r.get("content") or "")[:CONTENT_CHARS],
            "score": r.get("score", 0),
        })
    return out


async def search_neighborhood(loc: Location, use_cache: bool = True) -> List[Dict]:
    """Run all civic searches in parallel; return de-duplicated results (by URL)."""
    cache_key = f"v2|{loc.neighborhood_id}"
    if use_cache:
        cached = store.get("search", cache_key)
        if cached is not None:
            return cached
    if not TAVILY_API_KEY:
        raise RuntimeError("TAVILY_API_KEY is not set")

    client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
    batches = await asyncio.gather(*(_one(client, q) for q in _queries(loc)))

    seen, results = set(), []
    for r in sorted((r for b in batches for r in b), key=lambda r: -(r["score"] or 0)):
        if r["url"] and r["url"] not in seen:
            seen.add(r["url"])
            results.append(r)
    results = localize(loc, results)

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
