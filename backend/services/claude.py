"""Claude layer: relevance filter + card copy, comment drafting, translation, glossary."""
import json
import logging
import re
from datetime import date
from typing import Dict, List, Optional, Type, TypeVar

import anthropic
from pydantic import BaseModel

from backend.config import ANTHROPIC_API_KEY, CLAUDE_EFFORT, CLAUDE_MODEL, MAX_CARDS, PROMPTS_DIR, ROOT
from backend.models import (CATEGORIES, INTERESTS, NO_DEADLINE, NO_PROJECT, Brief, Card, ClaudeBrief, ClaudeDraft,
                            Draft, GlossaryEntry)
from backend.services.dates import find_dates
from backend.services.geo import Location, council_for

log = logging.getLogger("blockwatch.claude")

LANGUAGES = {"en": "English", "es": "Spanish", "zh": "Chinese (Simplified)", "vi": "Vietnamese",
             "so": "Somali", "ko": "Korean", "tl": "Tagalog", "am": "Amharic"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

T = TypeVar("T", bound=BaseModel)
_client: Optional[anthropic.AsyncAnthropic] = None


class ClaudeError(RuntimeError):
    pass


def language_name(code: str) -> str:
    return LANGUAGES.get(code.lower(), code)


def _prompt(name: str, **kw) -> str:
    text = (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    return text.format(**kw) if kw else text  # Danny's prompts are used verbatim (no placeholders)


SCHEMA_PATH = ROOT / "ai" / "schemas" / "card.json"


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        # Zero-arg client also picks up `ant auth login` credentials when no key is set.
        _client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else anthropic.AsyncAnthropic()
    return _client


async def _parse(system: str, user: str, output: Type[T], effort: str = "medium", max_tokens: int = 16000) -> T:
    try:
        resp = await client().beta.messages.parse(
            model=CLAUDE_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=output,
            output_config={"effort": effort},
            thinking={"type": "adaptive"},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as exc:
        raise ClaudeError("Claude authentication failed - set ANTHROPIC_API_KEY") from exc
    except anthropic.RateLimitError as exc:
        raise ClaudeError("Claude rate limited, try again shortly") from exc
    except anthropic.APIStatusError as exc:
        raise ClaudeError(f"Claude API error {exc.status_code}: {exc.message}") from exc
    except anthropic.APIConnectionError as exc:
        raise ClaudeError("Could not reach the Claude API") from exc
    except anthropic.AnthropicError as exc:  # e.g. no credentials configured
        raise ClaudeError(str(exc)) from exc

    if resp.stop_reason == "refusal":
        raise ClaudeError("Claude declined this request")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise ClaudeError(f"Claude returned no structured output (stop_reason={resp.stop_reason})")
    return resp.parsed_output


# ---- 1. Relevance filter + card copy -----------------------------------------

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TRUSTED_RECIPIENT_DOMAINS = ("@seattle.gov", "@soundtransit.org", "@kingcounty.gov")


def _dates_by_url(results: List[Dict]) -> Dict[str, set]:
    out: Dict[str, set] = {}
    for r in results:
        ds = set(r.get("dates_found") or []) | set(find_dates(f"{r.get('published_date') or ''} {r.get('content', '')}"))
        ds |= {r.get(k) for k in ("comment_deadline", "appeal_deadline", "meeting_date") if r.get(k)}
        out[r["url"]] = ds
    return out


def _project_numbers(results: List[Dict]) -> Dict[str, Optional[str]]:
    """Official record numbers present in the inputs -> council district of that project (from GIS)."""
    out: Dict[str, Optional[str]] = {}
    for r in results:
        if r.get("project_number"):
            out[r["project_number"]] = r.get("council_district")
    return out


def _to_contract(brief: ClaudeBrief, loc: Location, results: List[Dict]) -> Brief:
    """Enforce grounding, then convert Claude's cards to the frontend contract.

    - sources must be inputs; cards with none are dropped
    - deadline must appear in one of the card's sources, else ""
    - project_number must be an official number from the inputs (or appear verbatim in a source), else ""
    - council member/email come from the project's location (GIS) or the neighborhood, never from Claude
    - glossary terms must appear in the card text
    """
    dates = _dates_by_url(results)
    texts = {r["url"]: f"{r.get('title', '')} {r.get('content', '')}" for r in results}
    projects = _project_numbers(results)
    cards: List[Card] = []
    for c in brief.cards:
        sources = [s for s in c.sources if s.url in dates]
        if not sources:
            log.info("dropping ungrounded card %s", c.id)
            continue
        deadline = c.deadline if c.deadline and _ISO.match(c.deadline) and any(c.deadline in dates[s.url] for s in sources) else None
        if not c.deadline:  # prompt copies only literal YYYY-MM-DD; recover "by Feb. 9, 2027" if a cited source states it
            stated = [d for d in find_dates(c.how_to_act) if any(d in dates[s.url] for s in sources)]
            deadline = min(stated) if stated else None
        if c.deadline and not deadline:
            log.info("card %s: deadline %s not in its sources", c.id, c.deadline)
        pn = (c.project_number or "").strip()
        if pn and pn not in projects and not any(pn in texts[s.url] for s in sources):
            log.info("card %s: project number %s not in its sources", c.id, pn)
            pn = ""
        member, email, _ = council_for(projects.get(pn) or loc.district)
        body = f"{c.title} {c.whats_happening} {c.why_it_matters} {c.how_to_act}".lower()
        glossary = [g for g in c.glossary if g.term.lower() in body]
        cards.append(Card(
            id=c.id, title=c.title, category=c.category if c.category in CATEGORIES else "Other",
            whats_happening=c.whats_happening, why_it_matters=c.why_it_matters, deadline=deadline or NO_DEADLINE,
            how_to_act=c.how_to_act, council_member=member, council_email=email, project_number=pn or NO_PROJECT,
            sources=sources, glossary=glossary, es=c.es,
        ))
    cards.sort(key=lambda c: c.deadline if _ISO.match(c.deadline) else "9999-12-31")
    return Brief(neighborhood=loc.neighborhood, cards=cards[:MAX_CARDS])


def _brief_message(loc: Location, results: List[Dict], interests: Optional[List[str]], today: date) -> str:
    """User message in the format ai/prompts/extract_brief.md expects (same header as ai/test_prompts.mjs)."""
    focus = [INTERESTS.get(i.lower(), i) for i in (interests or [])]
    context = {k: loc.profile.get(k) for k in
               ("sub_neighborhoods", "streets", "landmarks", "zips", "plan_center", "design_review_board")}
    return (
        f"Today: {today.isoformat()}\n"
        f"Address: {loc.address or loc.neighborhood + ', Seattle, WA'}\n"
        f"Neighborhood: {loc.neighborhood}\n"
        f"District: District {loc.district}\n"
        f"Council Member: {loc.council_member}\n"
        f"Council Email: {loc.council_email}\n"
        f"Neighborhood Context (names and streets that count as local): {json.dumps(context, ensure_ascii=False)}\n"
        + (f"Resident Interests (prefer these categories when choosing among qualifying items): {', '.join(focus)}\n"
           if focus else "")
        + "Source Tiers: 1 = official City data feeds (SDCI notices, permits, council agendas), "
          "2 = official agency sites, 3 = local news. Prefer the lowest tier for the same item.\n\n"
        f"Schema:\n{SCHEMA_PATH.read_text(encoding='utf-8')}\n\n"
        f"Tavily Results:\n{json.dumps(results, ensure_ascii=False, indent=2)}\n\n"
        "Return ONLY valid JSON matching the schema (no markdown fences, no commentary)."
    )


async def build_cards(loc: Location, results: List[Dict], interests: Optional[List[str]] = None,
                      today: Optional[date] = None) -> Brief:
    """System prompt: ai/prompts/extract_brief.md (Danny). Structured output + _to_contract enforce grounding."""
    user = _brief_message(loc, results, interests, today or date.today())
    brief = await _parse(_prompt("extract_brief"), user, ClaudeBrief, effort=CLAUDE_EFFORT, max_tokens=20000)
    return _to_contract(brief, loc, results)


# ---- 2. Comment drafting ------------------------------------------------------

def recipient(card: Card, loc: Location):
    """Card's recipient if it came from our lookup (or a known agency), else the neighborhood's member."""
    if card.council_email and card.council_email.lower().endswith(_TRUSTED_RECIPIENT_DOMAINS):
        if not card.council_email.lower().endswith("@seattle.gov"):  # agency inbox, e.g. Sound Transit
            return f"{card.council_email} (cc: {card.council_member or loc.council_member})", card.council_email
        return card.council_member or loc.council_member, card.council_email
    return loc.council_member, loc.council_email


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


async def draft_comment(card: Card, loc: Location, sender_name: Optional[str], stance: str, language: str = "en",
                        tone: Optional[str] = None, address: Optional[str] = None) -> Draft:
    """System prompt: ai/prompts/draft_comment.md (Danny). Claude picks SDCI / agency / council routing;
    the recipient email is accepted only if it appears on the card, never generated."""
    user = (
        f"Card:\n{json.dumps(card.model_dump(), indent=2, ensure_ascii=False)}\n\n"
        f"Resident Address/Block: {address or loc.address or loc.neighborhood}\n"
        f"Stance: {stance}\n"
        f"Tone: {tone or 'neighbor'}\n"
        f"Language: {'es' if language.lower().startswith('es') else 'en'}\n\n"
        "Return ONLY valid JSON with keys: to, subject, body."
    )
    out = await _parse(_prompt("draft_comment"), user, ClaudeDraft, effort="low", max_tokens=4000)
    allowed = {e.lower() for e in _EMAIL.findall(card.model_dump_json())}
    to_email = out.to.strip() if out.to.strip().lower() in allowed else ""
    if out.to.strip() and not to_email:
        log.info("draft recipient %s is not on the card; leaving it empty", out.to)
    to_name = (card.council_member if to_email and to_email == card.council_email and to_email.endswith("@seattle.gov")
               else to_email or "Official comment form (see the card's How to act)")
    body = out.body.replace("[Your name]", sender_name) if sender_name else out.body
    return Draft(to_name=to_name, to_email=to_email, subject=out.subject, body=body)


# ---- 3. Translation (languages beyond the inline Spanish) ---------------------

async def translate_brief(brief: Brief, language: str) -> Brief:
    if language.lower() == "en":
        return brief
    system = _prompt("translate", language=language_name(language))
    out = await _parse(system, brief.model_dump_json(), Brief, effort="low")
    by_id = {c.id: c for c in brief.cards}
    for c in out.cards:  # re-impose fields that must stay verbatim
        o = by_id.get(c.id)
        if o:
            c.deadline, c.council_member, c.council_email, c.project_number, c.sources, c.category = (
                o.deadline, o.council_member, o.council_email, o.project_number, o.sources, o.category)
    out.neighborhood = brief.neighborhood
    return out


# ---- 4. Glossary ("explain like I'm new here") --------------------------------

async def explain(term: str, context: Optional[str], language: str = "en") -> GlossaryEntry:
    system = _prompt("glossary", language=language_name(language))
    user = f"Term: {term}\nContext: {context or '(none)'}"
    return await _parse(system, user, GlossaryEntry, effort="low", max_tokens=2000)
