"""Run the real Tavily searches for one address and save the raw responses, unmodified, with timings.

    python -m backend.scripts.dump_tavily_raw ballard            # neighborhood id
    python -m backend.scripts.dump_tavily_raw "2205 NW Market St"  # or an address

Writes data/ballard_tavily_raw.json:
  - searches[]: the exact query + params the backend sends, Tavily's full response, seconds taken
  - extract:    Tavily extract on the top city-site URLs (full page text), seconds taken,
                and whether each page contains "how to comment" language
  - claude_input: the exact payload build_cards() would send to Claude for these results
"""
import asyncio
import json
import re
import sys
import time
from datetime import date

from tavily import AsyncTavilyClient

from backend.config import DATA_DIR, TAVILY_API_KEY
from backend.services import geo, neighborhoods, sdci, search

COMMENT_RE = re.compile(r"(public comment|comments? (may|can) be|submit (a |your )?comment|comment period|PRC@seattle\.gov|written comments)", re.I)


async def timed_search(client, q):
    params = {k: v for k, v in q.items() if k not in {"label", "query"}}
    t0 = time.perf_counter()
    try:
        res = await client.search(q["query"], search_depth="advanced", max_results=6, **params)
        err = None
    except Exception as exc:
        res, err = None, f"{type(exc).__name__}: {exc}"
    return {"label": q["label"], "query": q["query"], "params": {"search_depth": "advanced", "max_results": 6, **params},
            "seconds": round(time.perf_counter() - t0, 2), "error": err, "response": res}


async def main(arg: str):
    if not TAVILY_API_KEY:
        sys.exit("TAVILY_API_KEY is not set (add it to .env)")
    loc = geo.resolve(None, arg) if neighborhoods.get(arg) else geo.resolve(arg)
    address = arg
    client = AsyncTavilyClient(api_key=TAVILY_API_KEY)

    async def timed_sdci():
        t = time.perf_counter()
        try:
            return await sdci.for_neighborhood(loc), None, round(time.perf_counter() - t, 2)
        except Exception as exc:
            return [], f"{type(exc).__name__}: {exc}", round(time.perf_counter() - t, 2)

    t0 = time.perf_counter()
    sdci_task = asyncio.ensure_future(timed_sdci())
    searches = await asyncio.gather(*(timed_search(client, q) for q in search._queries(loc)))
    official, sdci_err, sdci_secs = await sdci_task
    search_wall = round(time.perf_counter() - t0, 2)

    # Same de-dup/truncation the backend applies -> exactly what Claude would see.
    results, seen = [], set()
    flat = [dict(r, category=s["label"]) for s in searches for r in ((s["response"] or {}).get("results") or [])]
    for r in sorted(flat, key=lambda r: -(r.get("score") or 0)):
        if r.get("url") and r["url"] not in seen:
            seen.add(r["url"])
            results.append({"category": r["category"], "title": r.get("title", ""), "url": r["url"],
                            "published_date": r.get("published_date"),
                            "content": (r.get("content") or "")[:search.CONTENT_CHARS], "score": r.get("score", 0)})
    raw_count = len(results)
    all_web = results
    results = official + search.localize(loc, results)
    dropped = [{"url": r["url"], "title": r["title"], "category": r["category"], "reason": r.get("drop_reason"),
                "dates_found": r.get("dates_found"), "local_mentions": r.get("local_mentions")}
               for r in all_web if r.get("drop_reason")]

    city_urls = [r["url"] for r in results if "seattle.gov" in r["url"] and not r["category"].startswith("sdci")][:5]
    t1 = time.perf_counter()
    try:
        extract_res = await client.extract(city_urls, extract_depth="basic", format="text") if city_urls else None
        extract_err = None
    except Exception as exc:
        extract_res, extract_err = None, f"{type(exc).__name__}: {exc}"
    extract_secs = round(time.perf_counter() - t1, 2)
    comment_hits = {}
    for page in (extract_res or {}).get("results", []):
        m = COMMENT_RE.search(page.get("raw_content") or "")
        comment_hits[page.get("url")] = (page["raw_content"][max(0, m.start() - 200): m.end() + 400] if m else None)

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "address": address,
        "location": loc.dict(),
        "timing_seconds": {"searches_parallel_wall": search_wall, "sdci_official_data": sdci_secs,
                           "per_search": {s["label"]: s["seconds"] for s in searches},
                           "extract": extract_secs},
        "searches": searches,
        "sdci_official": {"error": sdci_err, "count": len(official)},
        "web_results_dropped": dropped,
        "extract": {"urls": city_urls, "error": extract_err, "response": extract_res,
                    "how_to_comment_snippets": comment_hits},
        "claude_input": {
            "today": date.today().isoformat(),
            "resident": {"neighborhood_id": loc.neighborhood_id, "address": loc.address, "neighborhood": loc.neighborhood,
                         "council_district": loc.district, "council_member": loc.council_member},
            "neighborhood_context": {k: loc.profile.get(k) for k in
                                     ("sub_neighborhoods", "streets", "landmarks", "zips", "plan_center", "design_review_board")},
            "search_results": results,
        },
    }
    path = DATA_DIR / "ballard_tavily_raw.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"Wrote {path}: SDCI official {len(official)} | web {len(flat)} raw, {raw_count} de-duped, {raw_count - len(dropped)} kept "
          f"(dropped: {dict(__import__('collections').Counter(d['reason'] for d in dropped))})")
    print(f"SDCI data {sdci_secs}s; total wall time {search_wall}s (per search: {out['timing_seconds']['per_search']}); extract {extract_secs}s")
    print(f"Pages with how-to-comment text: {sum(1 for v in comment_hits.values() if v)}/{len(comment_hits)}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ballard"))
