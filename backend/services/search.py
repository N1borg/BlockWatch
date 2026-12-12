"""Tavily search pipeline: parallel, neighborhood-scoped civic searches."""
import asyncio
import logging
from typing import Dict, List

from tavily import AsyncTavilyClient

from backend.cache import store
from backend.config import TAVILY_API_KEY
from backend.services.geo import Location

log = logging.getLogger("blockwatch.search")

CITY_DOMAINS = ["seattle.gov", "seattle.legistar.com", "web.seattle.gov", "cosweb.seattle.gov"]
NEWS_DOMAINS = ["myballard.com", "seattletimes.com", "capitolhillseattle.com", "westseattleblog.com",
                "kuow.org", "publicola.com", "theurbanist.org", "seattle.curbed.com", "kiro7.com", "king5.com"]
CONTENT_CHARS = 1500


def _queries(loc: Location) -> List[Dict]:
    n = loc.neighborhood
    district = f"District {loc.district}" if loc.district else ""
    return [
        {"label": "permits", "query": f"{n} Seattle land use application public comment period SDCI notice",
         "include_domains": CITY_DOMAINS, "time_range": "month"},
        {"label": "design_review", "query": f"{n} Seattle design review board meeting proposed building",
         "include_domains": CITY_DOMAINS, "time_range": "month"},
        {"label": "sdot", "query": f"SDOT {n} Seattle street project construction closure",
         "include_domains": CITY_DOMAINS, "time_range": "month"},
        {"label": "council", "query": f"Seattle City Council {district} {n} public hearing vote legislation",
         "include_domains": CITY_DOMAINS, "time_range": "month"},
        {"label": "news", "query": f"{n} Seattle neighborhood development proposal city hall news",
         "include_domains": NEWS_DOMAINS, "topic": "news", "time_range": "month"},
    ]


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
    cache_key = f"{loc.neighborhood}|{loc.district}"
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
