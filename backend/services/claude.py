"""Claude layer: relevance filter + card copy, comment drafting, translation, glossary."""
import json
import logging
import re
from datetime import date
from typing import Dict, List, Optional, Type, TypeVar

import anthropic
from pydantic import BaseModel

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL, MAX_CARDS, PROMPTS_DIR
from backend.models import Brief, Card, Draft, GlossaryEntry
from backend.services.dates import find_dates
from backend.services.geo import Location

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
    return (PROMPTS_DIR / f"{name}.md").read_text().format(**kw)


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


def _dates_by_url(results: List[Dict]) -> Dict[str, set]:
    out: Dict[str, set] = {}
    for r in results:
        ds = set(r.get("dates_found") or []) | set(find_dates(f"{r.get('published_date') or ''} {r.get('content', '')}"))
        ds |= {r.get(k) for k in ("comment_deadline", "appeal_deadline", "meeting_date") if r.get(k)}
        out[r["url"]] = ds
    return out


def _clean_cards(brief: Brief, loc: Location, results: List[Dict]) -> Brief:
    """Enforce grounding: real source URLs, deadlines that appear in those sources, correct council member."""
    dates = _dates_by_url(results)
    cards: List[Card] = []
    for c in brief.cards:
        c.sources = [s for s in c.sources if s.url in dates]
        if not c.sources:
            log.info("dropping ungrounded card %s", c.id)
            continue
        if c.deadline and (not _ISO.match(c.deadline) or not any(c.deadline in dates[s.url] for s in c.sources)):
            log.info("card %s: deadline %s not found in its sources -> null", c.id, c.deadline)
            c.deadline = None
        c.council_member = loc.council_member
        cards.append(c)
    cards.sort(key=lambda c: c.deadline or "9999-12-31")
    return Brief(neighborhood=loc.neighborhood, cards=cards[:MAX_CARDS])


async def build_cards(loc: Location, results: List[Dict], language: str = "en", today: Optional[date] = None) -> Brief:
    today = today or date.today()
    system = _prompt("cards", max_cards=MAX_CARDS, language=language_name(language))
    payload = {
        "today": today.isoformat(),
        "resident": {"address": loc.address, "neighborhood": loc.neighborhood,
                     "council_district": loc.district, "council_member": loc.council_member},
        "neighborhood_context": {k: loc.profile.get(k) for k in
                                 ("sub_neighborhoods", "streets", "landmarks", "zips", "plan_center", "design_review_board")},
        "search_results": results,
    }
    user = "Build this resident's BlockWatch brief from these search results.\n\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    brief = await _parse(system, user, Brief, effort="medium")
    return _clean_cards(brief, loc, results)


# ---- 2. Comment drafting ------------------------------------------------------

async def draft_comment(card: Card, loc: Location, sender_name: Optional[str], stance: str, language: str = "en") -> Draft:
    system = _prompt("comment", language=language_name(language), stance=stance)
    user = json.dumps({
        "card": card.model_dump(),
        "resident": {"address": loc.address, "neighborhood": loc.neighborhood, "sender_name": sender_name},
        "recipient": {"name": loc.council_member, "email": loc.council_email},
    }, ensure_ascii=False, indent=1)
    draft = await _parse(system, "Draft the comment for this card.\n\n" + user, Draft, effort="low", max_tokens=4000)
    # Recipient is looked up, never generated.
    draft.to_name, draft.to_email = loc.council_member, loc.council_email
    return draft


# ---- 3. Translation -----------------------------------------------------------

async def translate_brief(brief: Brief, language: str) -> Brief:
    if language.lower() == "en":
        return brief
    system = _prompt("translate", language=language_name(language))
    out = await _parse(system, brief.model_dump_json(), Brief, effort="low")
    # Re-impose untranslatable fields from the original so nothing drifts.
    by_id = {c.id: c for c in brief.cards}
    for c in out.cards:
        orig = by_id.get(c.id)
        if orig:
            c.deadline, c.council_member, c.project_number, c.sources = orig.deadline, orig.council_member, orig.project_number, orig.sources
    out.neighborhood = brief.neighborhood
    return out


# ---- 4. Glossary ("explain like I'm new here") --------------------------------

async def explain(term: str, context: Optional[str], language: str = "en") -> GlossaryEntry:
    system = _prompt("glossary", language=language_name(language))
    user = f"Term: {term}\nContext: {context or '(none)'}"
    return await _parse(system, user, GlossaryEntry, effort="low", max_tokens=2000)
