"""Pydantic mirrors of ai/schemas/card.json (the frozen contract) + API request/response models."""
from typing import List, Optional

from pydantic import BaseModel, Field


class Source(BaseModel):
    title: str
    url: str


class Card(BaseModel):
    id: str
    title: str
    whats_happening: str
    why_it_matters: str
    deadline: Optional[str] = Field(..., description="YYYY-MM-DD, or null if the sources give none")
    how_to_act: str
    council_member: str
    project_number: Optional[str]
    sources: List[Source]


class Brief(BaseModel):
    neighborhood: str
    cards: List[Card]


# ---- API requests / responses -------------------------------------------------

class BriefResponse(Brief):
    """Contract brief + optional metadata the frontend reads (types/brief.ts). Additive only."""
    address: Optional[str] = None
    district: Optional[str] = None
    council_member: Optional[str] = None
    council_email: Optional[str] = None
    mode: Optional[str] = None  # "live" | "cached"
    generated_at: Optional[str] = None


class BriefRequest(BaseModel):
    neighborhood: Optional[str] = None  # profile id from GET /api/neighborhoods (preferred)
    address: Optional[str] = None       # optional; used to infer the neighborhood if none is selected
    language: str = "en"
    refresh: bool = False
    use_cache: Optional[bool] = None  # frontend alias: use_cache=false == refresh=true


class DraftRequest(BaseModel):
    card: Card
    address: Optional[str] = None
    neighborhood: Optional[str] = None
    sender_name: Optional[str] = None
    # Free text, or the frontend's enum: "concern" | "support" | "question"
    stance: str = "concern"
    tone: Optional[str] = None  # frontend: "neighbor" | "concise" | "detailed"
    language: str = "en"


class Draft(BaseModel):
    to_name: str
    to_email: str
    subject: str
    body: str


class DraftResponse(Draft):
    to: str  # same as to_email; the frontend reads `to`


class TranslateRequest(BaseModel):
    brief: Brief
    language: str = "es"


class GlossaryRequest(BaseModel):
    term: str
    context: Optional[str] = None
    language: str = "en"


class GlossaryEntry(BaseModel):
    term: str
    definition: str
    why_it_matters: str
