import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from anthropic import Anthropic

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "ai" / "prompts"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "ai" / "schemas" / "card.json"
SEATTLE_TZ = ZoneInfo("America/Los_Angeles")
MAX_CARDS = 4

# English + Spanish output is roughly twice as long as English alone.
BRIEF_MAX_TOKENS = 6000
DRAFT_MAX_TOKENS = 1500


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if match:
        return match.group(1).strip()
    return cleaned


def _get_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")


def _today() -> str:
    """Today's date in Seattle, so the prompt can drop items whose deadline has already passed."""
    return datetime.now(SEATTLE_TZ).date().isoformat()


def _client(api_key: str) -> Anthropic:
    return Anthropic(api_key=api_key, timeout=60.0, max_retries=1)


def _response_text(msg) -> str | None:
    """All text blocks of a reply, or None if the reply was cut off (its JSON would be incomplete)."""
    if getattr(msg, "stop_reason", None) == "max_tokens":
        return None
    return "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")


def _parse_json(text: str | None):
    if not text:
        return None
    try:
        return json.loads(_strip_json_fences(text))
    except json.JSONDecodeError:
        return None


def _clean_cards(cards) -> list[dict]:
    """Last guard for the frozen contract: every card needs at least one source; at most MAX_CARDS."""
    kept: list[dict] = []
    for card in cards if isinstance(cards, list) else []:
        if not isinstance(card, dict):
            continue
        sources = [s for s in card.get("sources") or [] if isinstance(s, dict) and s.get("url")]
        if not sources:
            continue
        card["sources"] = sources
        kept.append(card)
    return kept[:MAX_CARDS]


def _extract_sync(
    address: str,
    district_info: dict[str, str],
    tavily_results: list[dict],
) -> dict | None:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key or not tavily_results:
        return None

    system_prompt = PROMPTS_DIR.joinpath("extract_brief.md").read_text(encoding="utf-8")
    schema_text = SCHEMA_PATH.read_text(encoding="utf-8")

    user_message = (
        f"Today: {_today()}\n"
        f"Address: {address}\n"
        f"Neighborhood: {district_info['neighborhood']}\n"
        f"District: {district_info['district']}\n"
        f"Council Member: {district_info['council_member']}\n"
        f"Council Email: {district_info['council_email']}\n\n"
        f"JSON Schema:\n{schema_text}\n\n"
        f"Tavily Search Results:\n{json.dumps(tavily_results, indent=2)}\n\n"
        "Return ONLY valid JSON matching the schema (no markdown fences, no commentary)."
    )

    msg = _client(api_key).messages.create(
        model=_get_model(),
        max_tokens=BRIEF_MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    parsed = _parse_json(_response_text(msg))
    if not isinstance(parsed, dict):
        return None
    cards = _clean_cards(parsed.get("cards"))
    if not cards:
        return None  # caller falls back to the saved demo
    parsed["cards"] = cards
    parsed.setdefault("neighborhood", district_info["neighborhood"])
    parsed.setdefault("address", address)
    parsed.setdefault("district", district_info["district"])
    parsed.setdefault("council_member", district_info["council_member"])
    parsed.setdefault("council_email", district_info["council_email"])
    parsed["generated_at"] = datetime.now(SEATTLE_TZ).isoformat(timespec="seconds")
    return parsed


def _draft_sync(
    card: dict,
    address: str,
    stance: str,
    tone: str,
    language: str,
) -> dict | None:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    system_prompt = PROMPTS_DIR.joinpath("draft_comment.md").read_text(encoding="utf-8")

    user_message = (
        f"Card:\n{json.dumps(card, indent=2, ensure_ascii=False)}\n\n"
        f"Resident Address/Block: {address or 'Seattle'}\n"
        f"Stance: {stance}\n"
        f"Tone: {tone}\n"
        f"Language: {language}\n\n"
        "Return ONLY valid JSON with keys: to, subject, body."
    )

    msg = _client(api_key).messages.create(
        model=_get_model(),
        max_tokens=DRAFT_MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    parsed = _parse_json(_response_text(msg))
    if not isinstance(parsed, dict) or not all(k in parsed for k in ("to", "subject", "body")):
        return None
    return parsed


async def extract_brief_with_claude(
    address: str,
    district_info: dict[str, str],
    tavily_results: list[dict],
) -> dict | None:
    """Synthesize Tavily search results into BlockWatchBrief JSON (English + Spanish) via Claude."""
    return await asyncio.to_thread(_extract_sync, address, district_info, tavily_results)


async def draft_comment_with_claude(
    card: dict,
    address: str,
    stance: str,
    tone: str,
    language: str,
) -> dict | None:
    """Draft a public comment (English or Spanish) via Claude."""
    return await asyncio.to_thread(_draft_sync, card, address, stance, tone, language)
