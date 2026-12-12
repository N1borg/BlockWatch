"""HTTP routes. Every route degrades to the cached/template path instead of failing the demo."""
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
    return f"v4|{loc.neighborhood_id}|{','.join(sorted(i.lower() for i in req.interests))}|{language}"


async def _live_brief(req: BriefRequest) -> Brief:
    loc = geo.resolve(req.address, req.neighborhood)
    lang = req.language.lower()
    if not req.refresh:
        cached = store.get("brief", _brief_key(loc, req, lang))
        if cached:
            return Brief(**cached)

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
    loc = geo.resolve(req.address, req.neighborhood)
    return BriefResponse(
        **b.model_dump(), address=req.address or loc.neighborhood, district=f"District {loc.district}" if loc.district else None,
        council_member=loc.council_member, council_email=loc.council_email, mode=mode,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


@router.post("/brief", response_model=BriefResponse)
async def brief(req: BriefRequest):
    if req.use_cache is False:
        req.refresh = True
    if config.USE_CACHED_DEMO:
        return _with_meta(fallback.demo_brief(), req, "cached")
    try:
        return _with_meta(await _live_brief(req), req, "live")
    except Exception as exc:
        log.exception("live brief failed, serving cached demo: %s", exc)
        if config.DEMO_FIXTURE.exists():
            return _with_meta(fallback.demo_brief(), req, "cached")
        raise HTTPException(502, f"Brief unavailable: {exc}")


_STANCES = {
    "concern": "concerned; ask the city to address neighbors' concerns before deciding",
    "support": "supportive; ask the city to approve it while keeping sidewalks safe and residents informed",
    "question": "neutral; ask specific clarifying questions and request a public answer",
}
_TONES = {"neighbor": "warm and personal", "concise": "very short, under 100 words", "detailed": "detailed and specific"}


def _to_response(d: Draft) -> DraftResponse:
    return DraftResponse(**d.model_dump(), to=d.to_email)


@router.post("/draft-comment", response_model=DraftResponse)
@router.post("/draft", response_model=DraftResponse, include_in_schema=False)  # frontend alias
async def draft_comment(req: DraftRequest):
    loc = geo.resolve(req.address or req.neighborhood or "", req.neighborhood)
    if config.USE_CACHED_DEMO:
        return _to_response(fallback.template_draft(req.card, loc, req.sender_name, req.language, req.stance))
    stance = _STANCES.get(req.stance, req.stance)
    if req.tone:
        stance += f"; tone: {_TONES.get(req.tone, req.tone)}"
    try:
        return _to_response(await claude.draft_comment(req.card, loc, req.sender_name, stance, req.language))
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
