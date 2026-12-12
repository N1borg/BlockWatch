"""Pydantic mirrors of ai/schemas/card.json (the team's frozen contract) + API request/response models.

Two card shapes:
- `ClaudeCard` / `ClaudeBrief`: what Claude produces (nullable deadline / project number, so it never has
  to invent one). Used as the structured-output schema.
- `Card` / `Brief`: the contract the frontend reads. `deadline` is an ISO date or "Ongoing";
  `project_number` is the official record number or "N/A". Conversion happens in claude._to_contract.
"""
from typing import List, Optional

from pydantic import BaseModel, Field

CATEGORIES = ["Housing & Zoning", "Transit & Rail", "Streets & Trails", "Transit & Streets",
              "Parks & Public Space", "Safety & Utilities", "City Policy", "Other"]
INTERESTS = {"housing": "Housing & Zoning", "traffic": "Transit & Streets", "transit": "Transit & Rail",
             "parks": "Parks & Public Space", "safety": "Safety & Utilities"}
NO_DEADLINE = ""   # ai/schemas/card.json: "" when no source states a cutoff ("Ongoing" only in demo data)
NO_PROJECT = ""    # ai/schemas/card.json: "" when no source states an identifier


class Source(BaseModel):
    title: str
    url: str


class GlossaryItem(BaseModel):
    term: str = Field(..., description="Exact jargon word/acronym as it appears in the card text")
    plain_english: str
    plain_spanish: Optional[str] = None


class CardSpanish(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    whats_happening: Optional[str] = None
    why_it_matters: Optional[str] = None
    how_to_act: Optional[str] = None


# ---- What Claude writes (structured output) ----------------------------------

class ClaudeCard(BaseModel):
    id: str
    title: str
    category: str = Field(..., description="One of: " + "; ".join(CATEGORIES))
    whats_happening: str
    why_it_matters: str
    deadline: Optional[str] = Field(..., description="YYYY-MM-DD copied from the sources, or null")
    how_to_act: str
    project_number: Optional[str] = Field(..., description="Official record number copied from the sources, or null")
    sources: List[Source]
    glossary: List[GlossaryItem]
    es: CardSpanish


class ClaudeBrief(BaseModel):
    neighborhood: str
    cards: List[ClaudeCard]


# ---- The contract (ai/schemas/card.json) -------------------------------------

class Card(BaseModel):
    id: str
    title: str
    category: Optional[str] = None
    whats_happening: str
    why_it_matters: str
    deadline: str = NO_DEADLINE            # ISO date, "" (or "Ongoing" in demo data)
    how_to_act: str
    council_member: str
    council_email: Optional[str] = None
    project_number: str = NO_PROJECT
    sources: List[Source]
    glossary: List[GlossaryItem] = []
    es: Optional[CardSpanish] = None


class Brief(BaseModel):
    neighborhood: str
    cards: List[Card]


# ---- API requests / responses -------------------------------------------------

class BriefResponse(Brief):
    """Contract brief + the optional top-level metadata the frontend reads (types/brief.ts)."""
    address: Optional[str] = None
    district: Optional[str] = None
    council_member: Optional[str] = None
    council_email: Optional[str] = None
    mode: Optional[str] = None  # "live" | "cached"
    generated_at: Optional[str] = None


class BriefRequest(BaseModel):
    neighborhood: Optional[str] = None  # profile id from GET /api/neighborhoods (preferred)
    address: Optional[str] = None       # optional; used to infer the neighborhood if none is selected
    interests: List[str] = []           # optional: housing, traffic, transit, parks, safety
    language: str = "en"                # "en" (Spanish is always included in card.es); others via /api/translate
    refresh: bool = False
    use_cache: Optional[bool] = None    # frontend alias: use_cache=false == refresh=true


class DraftRequest(BaseModel):
    card: Card
    address: Optional[str] = None
    neighborhood: Optional[str] = None
    sender_name: Optional[str] = None
    stance: str = "concern"             # "concern" | "support" | "question" (or free text)
    tone: Optional[str] = None          # "neighbor" | "concise" | "detailed"
    language: str = "en"


class Draft(BaseModel):
    to_name: str
    to_email: str
    subject: str
    body: str


class ClaudeDraft(BaseModel):
    """Output of ai/prompts/draft_comment.md."""
    to: str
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
