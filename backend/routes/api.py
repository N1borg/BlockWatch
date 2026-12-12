"""HTTP routes. Every route degrades to the cached/template path instead of failing the demo."""
import logging

from fastapi import APIRouter, HTTPException

from backend import config
from backend.cache import store
from backend.models import (Brief, BriefRequest, Draft, DraftRequest, GlossaryEntry, GlossaryRequest,
                            TranslateRequest)
from backend.services import claude, fallback, geo, search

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


@router.get("/locate")
async def locate(address: str):
    return geo.resolve(address).dict()


async def _live_brief(req: BriefRequest) -> Brief:
    loc = geo.resolve(req.address, req.neighborhood)
    key = f"{loc.neighborhood}|{loc.district}|{req.language}"
    if not req.refresh:
        cached = store.get("brief", key)
        if cached:
            return Brief(**cached)

    results = await search.search_neighborhood(loc, use_cache=not req.refresh)
    if not results:
        raise RuntimeError("Tavily returned no results")
    brief = await claude.build_cards(loc, results, language="en")
    store.put("brief", f"{loc.neighborhood}|{loc.district}|en", brief.model_dump())
    if req.language != "en":
        brief = await claude.translate_brief(brief, req.language)
        store.put("brief", key, brief.model_dump())
    return brief


@router.post("/brief", response_model=Brief)
async def brief(req: BriefRequest):
    if config.USE_CACHED_DEMO:
        return fallback.demo_brief(req.language)
    try:
        return await _live_brief(req)
    except Exception as exc:
        log.exception("live brief failed, serving cached demo: %s", exc)
        if config.DEMO_FIXTURE.exists():
            return fallback.demo_brief(req.language)
        raise HTTPException(502, f"Brief unavailable: {exc}")


@router.post("/draft-comment", response_model=Draft)
async def draft_comment(req: DraftRequest):
    loc = geo.resolve(req.address or req.neighborhood or "", req.neighborhood)
    if config.USE_CACHED_DEMO:
        return fallback.template_draft(req.card, loc, req.sender_name, req.language)
    try:
        return await claude.draft_comment(req.card, loc, req.sender_name, req.stance, req.language)
    except Exception as exc:
        log.warning("Claude draft failed, using template: %s", exc)
        return fallback.template_draft(req.card, loc, req.sender_name, req.language)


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
