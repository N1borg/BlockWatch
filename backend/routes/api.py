"""HTTP routes. Every route degrades to the cached/template path instead of failing the demo."""
import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from backend import config
from backend.cache import store
from backend.models import (Brief, BriefRequest, BriefResponse, Draft, DraftRequest, DraftResponse,
                            GlossaryEntry, GlossaryRequest, TranslateRequest)
from backend.services import claude, fallback, geo, neighborhoods, search

log = logging.getLogger("blockwatch.api")
router = APIRouter(prefix="/api")


@router.get("/health")
async def health():
    return {
        "ok": True,
        "use_cached_demo": config.USE_CACHED_DEMO,
        "tavily_key": bool(config.TAVILY_API_KEY),
        "anthropic_key": bool(config.ANTHROPIC_API_KEY),
        "model": config.CLAUDE_MODEL,
    }


@router.get("/neighborhoods")
async def list_neighborhoods():
    """Selectable zones for the frontend dropdown."""
    return neighborhoods.list_public()


@router.get("/locate")
async def locate(address: str):
    return geo.resolve(address).dict()


def _brief_key(loc, req: BriefRequest, language: str) -> str:
    language = "en" if language in ("en", "es") else language  # Spanish is inline (card.es): same brief
    return f"v4|{loc.neighborhood_id}|{','.join(sorted(i.lower() for i in req.interests))}|{language}"


_inflight = {}  # brief key -> Future; concurrent requests for one neighborhood share one Claude call


def _start_generation(key: str, loc, req: BriefRequest) -> "asyncio.Future":
    """One generation per key at a time; the task outlives the request (result is cached either way)."""
    if key not in _inflight:
        task = asyncio.ensure_future(_generate_brief(loc, req))
        _inflight[key] = task
        task.add_done_callback(lambda t: (_inflight.pop(key, None),
                                          t.exception() and log.warning("brief refresh failed for %s: %s",
                                                                        key, t.exception())))
    return _inflight[key]


async def _live_brief(req: BriefRequest) -> Brief:
    """Fresh cache -> instant. Stale cache -> instant (stale-while-revalidate) + background refresh.
    No cache (or refresh=true) -> generate (~40 s)."""
    loc = geo.resolve(req.address, req.neighborhood, strict=True)
    key = _brief_key(loc, req, req.language.lower())
    if not req.refresh:
        hit = store.get_with_age("brief", key)
        if hit and hit[0]:
            value, age = hit
            if age > config.CACHE_TTL_SECONDS:
                log.info("serving stale brief (%.1f h) for %s; refreshing in background", age / 3600, loc.neighborhood_id)
                _start_generation(key, loc, req.model_copy(update={"refresh": True}))
            return Brief(**value)
    return await asyncio.shield(_start_generation(key, loc, req))


async def _generate_brief(loc, req: BriefRequest) -> Brief:
    lang = req.language.lower()

    results = await search.search_neighborhood(loc, use_cache=not req.refresh)
    if not results:
        raise RuntimeError("no official records or search results")
    brief = await claude.build_cards(loc, results, interests=req.interests)  # English + inline Spanish (card.es)
    store.put("brief", _brief_key(loc, req, "en"), brief.model_dump())
    if lang not in ("en", "es"):
        brief = await claude.translate_brief(brief, lang)
        store.put("brief", _brief_key(loc, req, lang), brief.model_dump())
    return brief


def _with_meta(b: Brief, req: BriefRequest, mode: str) -> BriefResponse:
    loc = geo.resolve(req.address, req.neighborhood) if mode == "live" else geo.resolve(None, "ballard")
    return BriefResponse(
        **b.model_dump(), address=req.address or loc.neighborhood, district=f"District {loc.district}" if loc.district else None,
        council_member=loc.council_member, council_email=loc.council_email, mode=mode,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


@router.post("/brief", response_model=BriefResponse)
async def brief(req: BriefRequest):
    # Frontend sends use_cache=false to mean "live data, not the saved demo"; a fresh cached live brief
    # (CACHE_TTL_SECONDS) still counts as live. Send refresh=true to force a new Claude call (~35 s).
    if config.USE_CACHED_DEMO:
        return _with_meta(fallback.demo_brief(), req, "cached")  # saved demo is Ballard's; labelled as such
    try:
        return _with_meta(await _live_brief(req), req, "live")
    except geo.UnknownLocation as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        loc = geo.resolve(req.address, req.neighborhood)
        log.exception("live brief failed for %s: %s", loc.neighborhood_id, exc)
        if loc.neighborhood_id == "ballard" and config.DEMO_FIXTURE.exists():
            return _with_meta(fallback.demo_brief(), req, "cached")
        # never show Ballard's saved cards under another neighborhood's name
        raise HTTPException(503, f"Couldn't build the {loc.neighborhood} brief right now. Try again in a minute.")



def _to_response(d: Draft) -> DraftResponse:
    return DraftResponse(**d.model_dump(), to=d.to_email)


@router.post("/draft-comment", response_model=DraftResponse)
@router.post("/draft", response_model=DraftResponse, include_in_schema=False)  # frontend alias
async def draft_comment(req: DraftRequest):
    loc = geo.resolve(req.address or req.neighborhood or "", req.neighborhood)
    if config.USE_CACHED_DEMO:
        return _to_response(fallback.template_draft(req.card, loc, req.sender_name, req.language, req.stance))
    try:
        return _to_response(await claude.draft_comment(req.card, loc, req.sender_name, req.stance, req.language,
                                                            tone=req.tone, address=req.address))
    except Exception as exc:
        log.warning("Claude draft failed, using template: %s", exc)
        return _to_response(fallback.template_draft(req.card, loc, req.sender_name, req.language, req.stance))


@router.post("/translate", response_model=Brief)
async def translate(req: TranslateRequest):
    if config.USE_CACHED_DEMO:
        return fallback.demo_brief(req.language)
    try:
        return await claude.translate_brief(req.brief, req.language)
    except Exception as exc:
        raise HTTPException(502, f"Translation unavailable: {exc}")


@router.post("/glossary", response_model=GlossaryEntry)
async def glossary(req: GlossaryRequest):
    cached = store.get("glossary", f"{req.term}|{req.language}", ttl=30 * 24 * 3600)
    if cached:
        return GlossaryEntry(**cached)
    try:
        entry = await claude.explain(req.term, req.context, req.language)
    except Exception as exc:
        raise HTTPException(502, f"Glossary unavailable: {exc}")
    store.put("glossary", f"{req.term}|{req.language}", entry.model_dump())
    return entry
