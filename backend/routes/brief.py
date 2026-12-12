import json
import os
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.claude_service import (
    draft_comment_with_claude,
    extract_brief_with_claude,
)
from services.district_map import resolve_district
from services.tavily_service import search_civic_updates

router = APIRouter()

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "ballard_demo.json"


class BriefRequest(BaseModel):
    address: str
    use_cache: bool | None = None


class DraftRequest(BaseModel):
    card: dict
    address: str = ""
    stance: str = "concern"
    tone: str = "neighbor"
    language: str = "en"


def load_cached_demo() -> dict:
    with DATA_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data["mode"] = "cached"
    return data


@router.post("/brief")
async def get_brief(payload: BriefRequest) -> dict:
    use_cached = payload.use_cache
    if use_cached is None:
        use_cached = os.getenv("USE_CACHED_DEMO", "true").lower() == "true"

    if use_cached:
        return load_cached_demo()

    district_info = resolve_district(payload.address)
    results = await search_civic_updates(
        address=payload.address,
        neighborhood=district_info["neighborhood"],
    )
    if results:
        try:
            brief = await extract_brief_with_claude(
                address=payload.address,
                district_info=district_info,
                tavily_results=results,
            )
            if brief:
                brief["mode"] = "live"
                return brief
        except Exception:
            pass

    return load_cached_demo()


@router.post("/draft")
async def draft_comment(payload: DraftRequest) -> dict:
    card = payload.card
    if not card or "title" not in card:
        raise HTTPException(status_code=400, detail="Missing card payload")

    try:
        ai_draft = await draft_comment_with_claude(
            card=card,
            address=payload.address,
            stance=payload.stance,
            tone=payload.tone,
            language=payload.language,
        )
        if ai_draft:
            return ai_draft
    except Exception:
        pass

    project_number = card.get("project_number", "N/A")
    council_email = card.get("council_email", "dan.strauss@seattle.gov")
    council_member = card.get("council_member", "District 6")
    title = card.get("title", "")

    if payload.language == "es":
        return {
            "to": council_email,
            "subject": f"Comentario público — Proyecto #{project_number} ({title})",
            "body": (
                f"Estimado/a representante ({council_member}):\n\n"
                f"Le escribo como vecino/a respecto al Proyecto #{project_number}: {title}. "
                f"Solicito que el equipo municipal priorice la seguridad peatonal, el acceso al transporte público y la mitigación de impactos antes de la fecha límite ({card.get('deadline', 'próxima')}).\n\n"
                "Gracias por considerar este comentario en el registro público."
            ),
        }

    return {
        "to": council_email,
        "subject": f"Public Comment — Project #{project_number} ({title})",
        "body": (
            f"Dear {council_member},\n\n"
            f"I am writing as a nearby resident regarding Project #{project_number}: {title}. "
            f"Ahead of the {card.get('deadline', 'upcoming')} comment deadline, please prioritize pedestrian safety, street-level accessibility, and clear neighborhood mitigation.\n\n"
            "Thank you for entering this into the public record."
        ),
    }
