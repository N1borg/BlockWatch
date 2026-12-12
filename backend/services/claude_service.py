import asyncio
import json
import os
import re
from pathlib import Path
from anthropic import Anthropic

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "ai" / "prompts"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "ai" / "schemas" / "card.json"


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if match:
        return match.group(1).strip()
    return cleaned


def _get_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")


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

    client = Anthropic(api_key=api_key)
    user_message = (
        f"Address: {address}\n"
        f"Neighborhood: {district_info['neighborhood']}\n"
        f"District: {district_info['district']}\n"
        f"Council Member: {district_info['council_member']}\n"
        f"Council Email: {district_info['council_email']}\n\n"
        f"JSON Schema:\n{schema_text}\n\n"
        f"Tavily Search Results:\n{json.dumps(tavily_results, indent=2)}\n\n"
        "Return ONLY valid JSON matching the schema (no markdown fences, no commentary)."
    )

    msg = client.messages.create(
        model=_get_model(),
        max_tokens=3000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    text = msg.content[0].text
    parsed = json.loads(_strip_json_fences(text))
    if not isinstance(parsed, dict) or not parsed.get("cards"):
        return None
    parsed.setdefault("neighborhood", district_info["neighborhood"])
    parsed.setdefault("address", address)
    parsed.setdefault("district", district_info["district"])
    parsed.setdefault("council_member", district_info["council_member"])
    parsed.setdefault("council_email", district_info["council_email"])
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
    client = Anthropic(api_key=api_key)

    user_message = (
        f"Card:\n{json.dumps(card, indent=2)}\n\n"
        f"Resident Address/Block: {address or 'Seattle'}\n"
        f"Stance: {stance}\n"
        f"Tone: {tone}\n"
        f"Language: {language}\n\n"
        "Return ONLY valid JSON with keys: to, subject, body."
    )

    msg = client.messages.create(
        model=_get_model(),
        max_tokens=900,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    parsed = json.loads(_strip_json_fences(msg.content[0].text))
    if not all(k in parsed for k in ("to", "subject", "body")):
        return None
    return parsed


async def extract_brief_with_claude(
    address: str,
    district_info: dict[str, str],
    tavily_results: list[dict],
) -> dict | None:
    """Synthesize Tavily search results into BlockWatchBrief JSON via Claude API."""
    return await asyncio.to_thread(_extract_sync, address, district_info, tavily_results)


async def draft_comment_with_claude(
    card: dict,
    address: str,
    stance: str,
    tone: str,
    language: str,
) -> dict | None:
    """Draft a council public comment email via Claude API."""
    return await asyncio.to_thread(_draft_sync, card, address, stance, tone, language)
