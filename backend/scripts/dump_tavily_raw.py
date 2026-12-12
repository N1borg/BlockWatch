"""Run the real data pipeline for one neighborhood and save every input, unmodified, with timings.

    python -m backend.scripts.dump_tavily_raw ballard            # neighborhood id
    python -m backend.scripts.dump_tavily_raw "2205 NW Market St"  # or an address

Writes data/<id>_pipeline_raw.json:
  - official:        Tier 1 records (SDCI notices + Open Data permits + council agendas) as Claude sees them
  - searches[]:      each Tavily query, its params, Tavily's full response, seconds
  - web_dropped[]:   web results removed by the filters, with the reason (stale / not local / listing page)
  - claude_input:    the exact payload build_cards() sends to Claude
"""
import asyncio
import json
import sys
import time
from datetime import date

from tavily import AsyncTavilyClient

from backend.config import DATA_DIR, TAVILY_API_KEY
from backend.services import council, geo, neighborhoods, sdci, search


async def timed_search(client, q):
    params = {k: v for k, v in q.items() if k not in {"label", "query", "tier"}}
    t0 = time.perf_counter()
    try:
        res, err = await client.search(q["query"], search_depth="advanced", max_results=6, **params), None
    except Exception as exc:
        res, err = None, f"{type(exc).__name__}: {exc}"
    return {"label": q["label"], "tier": q["tier"], "query": q["query"],
            "params": {"search_depth": "advanced", "max_results": 6, **params},
            "seconds": round(time.perf_counter() - t0, 2), "error": err, "response": res}


async def main(arg: str):
    if not TAVILY_API_KEY:
        sys.exit("TAVILY_API_KEY is not set (add it to .env)")
    loc = geo.resolve(None, arg) if neighborhoods.get(arg) else geo.resolve(arg)
    client = AsyncTavilyClient(api_key=TAVILY_API_KEY)

    t0 = time.perf_counter()
    official_task = asyncio.ensure_future(sdci.for_neighborhood(loc))
    searches = await asyncio.gather(*(timed_search(client, q) for q in search._queries(loc)))
    official = await official_task + council.for_neighborhood(loc.neighborhood_id)
    t_parallel = round(time.perf_counter() - t0, 2)

    web, seen = [], set()
    for s in searches:
        for r in (s["response"] or {}).get("results") or []:
            if r.get("url") and r["url"] not in seen:
                seen.add(r["url"])
                web.append({"category": s["label"], "source_tier": s["tier"], "title": r.get("title", ""), "url": r["url"],
                            "published_date": r.get("published_date"),
                            "content": (r.get("content") or "")[:search.CONTENT_CHARS], "score": r.get("score", 0)})
    kept = search.localize(loc, web)
    t1 = time.perf_counter()
    await search._deepen(loc, kept)
    t_extract = round(time.perf_counter() - t1, 2)
    dropped = [{k: r.get(k) for k in ("url", "title", "category", "drop_reason", "dates_found", "local_mentions")}
               for r in web if r.get("drop_reason")]

    results = official + kept
    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "input": arg,
        "location": loc.dict(),
        "timing_seconds": {"official_and_searches_parallel": t_parallel,
                           "per_search": {s["label"]: s["seconds"] for s in searches}, "extract": t_extract},
        "counts": {"official": len(official), "web_raw": len(web), "web_kept": len(kept), "web_dropped": len(dropped)},
        "official": official,
        "searches": searches,
        "web_dropped": dropped,
        "claude_input": {
            "today": date.today().isoformat(),
            "resident": {"neighborhood_id": loc.neighborhood_id, "address": loc.address, "neighborhood": loc.neighborhood,
                         "council_district": loc.district, "council_member": loc.council_member,
                         "neighborhood_council_districts": loc.district_shares},
            "neighborhood_context": {k: loc.profile.get(k) for k in
                                     ("sub_neighborhoods", "streets", "landmarks", "zips", "plan_center", "design_review_board")},
            "search_results": results,
        },
    }
    path = DATA_DIR / f"{loc.neighborhood_id}_pipeline_raw.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"Wrote {path}")
    print(f"counts: {out['counts']}  dropped by reason: "
          f"{ {r: sum(d['drop_reason'] == r for d in dropped) for r in {d['drop_reason'] for d in dropped}} }")
    print(f"timing: {out['timing_seconds']}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ballard"))
