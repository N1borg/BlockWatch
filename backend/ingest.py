"""Scheduled ingest of Tier 1 feeds into backend/cache/store/*.json (normalized records).

    python -m backend.ingest                 # SDCI permits + SDCI bulletin + council agendas
    python -m backend.ingest --only sdci     # just SDCI
    python -m backend.ingest --gis           # also re-download the City GIS layers
    python -m backend.ingest --warm all      # or: --warm ballard fremont; pre-generate the Claude brief (~35 s each) so /api/brief is instant

Schedule (the SDCI bulletin is published ~Mon/Thu; Open Data updates daily):
    0 7,15 * * *  cd /path/to/repo && .venv/bin/python -m backend.ingest
or set INGEST_INTERVAL_MINUTES=360 and the API refreshes in-process while running.
The brief endpoint also ingests on demand when the store is older than 12h.
"""
import argparse
import asyncio
import logging
import time

import httpx

from backend.config import GIS_DIR
from backend.services import council, gis, sdci

log = logging.getLogger("blockwatch.ingest")
JOBS = {"sdci": [sdci.ingest_permits, sdci.ingest_notices], "council": [council.ingest]}


async def refresh_gis() -> None:
    GIS_DIR.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=60) as c:
        for name, url in gis.LAYERS.items():
            r = await c.get(url)
            r.raise_for_status()
            (GIS_DIR / name).write_bytes(r.content)
            log.info("GIS layer %s: %d bytes", name, len(r.content))


async def run_all(only=None) -> dict:
    results = {}
    for group, jobs in JOBS.items():
        if only and group not in only:
            continue
        for job in jobs:
            t = time.perf_counter()
            try:
                n = await job()
                results[f"{group}.{job.__name__}"] = {"records": n, "seconds": round(time.perf_counter() - t, 2)}
            except Exception as exc:
                results[f"{group}.{job.__name__}"] = {"error": f"{type(exc).__name__}: {exc}"}
                log.warning("ingest %s.%s failed: %s", group, job.__name__, exc)
    return results


async def warm(neighborhood_ids, only_stale: bool = False) -> dict:
    """Generate and cache the live brief for each neighborhood (served for CACHE_TTL_SECONDS).
    only_stale=True skips neighborhoods whose cached brief is still fresh (cheap restarts)."""
    from backend.cache import store
    from backend.config import CACHE_TTL_SECONDS
    from backend.models import BriefRequest
    from backend.routes.api import _brief_key, _live_brief
    from backend.services import geo, neighborhoods
    if "all" in neighborhood_ids:
        neighborhood_ids = [n["id"] for n in neighborhoods.list_public()]
    out = {}
    for nid in neighborhood_ids:
        if only_stale:
            hit = store.get_with_age("brief", _brief_key(geo.resolve(None, nid), BriefRequest(neighborhood=nid), "en"))
            if hit and hit[0] and hit[1] < CACHE_TTL_SECONDS:
                continue
        t0 = time.perf_counter()
        try:
            b = await _live_brief(BriefRequest(neighborhood=nid, refresh=True))
            out[f"brief.{nid}"] = {"cards": len(b.cards), "seconds": round(time.perf_counter() - t0, 1)}
        except Exception as exc:  # keep warming the others
            out[f"brief.{nid}"] = {"error": str(exc)}
    return out


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=list(JOBS))
    ap.add_argument("--gis", action="store_true", help="re-download City GIS layers first")
    ap.add_argument("--warm", nargs="*", metavar="NEIGHBORHOOD", help="pre-generate Claude briefs: ids, or 'all' (~35 s each)")
    ap.add_argument("--only-stale", action="store_true", help="with --warm: skip briefs that are still fresh")
    args = ap.parse_args()
    if args.gis:
        asyncio.run(refresh_gis())
    for k, v in asyncio.run(run_all(args.only)).items():
        print(f"{k:<28} {v}")
    if args.warm:
        for k, v in asyncio.run(warm(args.warm, only_stale=args.only_stale)).items():
            print(f"{k:<28} {v}")


if __name__ == "__main__":
    main()
