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

class BriefRequest(BaseModel):
    address: str
    neighborhood: Optional[str] = None
    language: str = "en"
    refresh: bool = False


class DraftRequest(BaseModel):
    card: Card
    address: Optional[str] = None
    neighborhood: Optional[str] = None
    sender_name: Optional[str] = None
    stance: str = "concerned; ask for the city to address neighbors' concerns"
    language: str = "en"


class Draft(BaseModel):
    to_name: str
    to_email: str
    subject: str
    body: str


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
