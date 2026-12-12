import asyncio
import hashlib
import json
import os
from pathlib import Path
from tavily import TavilyClient

CACHE_DIR = Path(__file__).resolve().parents[1] / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

SEATTLE_DOMAINS = [
    "seattle.gov",
    "cosaccela.seattle.gov",
    "kingcounty.gov",
    "myballard.com",
    "theurbanist.org",
    "capitolhillseattle.com",
    "publicola.com",
]


def _search_sync(client: TavilyClient, query: str) -> list[dict]:
    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=6,
        include_domains=SEATTLE_DOMAINS,
    )
    return response.get("results", [])


async def search_civic_updates(address: str, neighborhood: str) -> list[dict]:
    """Query Tavily in parallel for Seattle permits, transit updates, and Council news."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return []

    cache_key = hashlib.sha256(f"{neighborhood}:{address}".lower().encode()).hexdigest()[:16]
    cache_file = CACHE_DIR / f"tavily_{cache_key}.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    client = TavilyClient(api_key=api_key)
    queries = [
        f"{neighborhood} Seattle {address} SDCI building permit public comment MUP",
        f"{neighborhood} Seattle SDOT transit project City Council public comment",
    ]

    batches = await asyncio.gather(
        *(asyncio.to_thread(_search_sync, client, q) for q in queries)
    )

    seen_urls: set[str] = set()
    merged: list[dict] = []
    for batch in batches:
        for item in batch:
            url = item.get("url")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            merged.append(
                {
                    "title": item.get("title", ""),
                    "url": url,
                    "content": (item.get("content") or "")[:1200],
                    "score": item.get("score"),
                }
            )

    if merged:
        cache_file.write_text(json.dumps(merged, indent=2), encoding="utf-8")

    return merged
