"""Council agendas and hearings (Legistar).

- With LEGISTAR_TOKEN set: Legistar Web API (webapi.legistar.com/v1/seattle), upcoming events + agenda items.
  The API refuses anonymous requests (HTTP 403 as of 2026-12-12); request a token from the City Clerk.
  NOTE: this path is written against Granicus' documented API but has not been run (no token yet).
- Without a token: Tavily search restricted to seattle.legistar.com / council pages, keeping only items that
  show an upcoming date. Tier 2 (official site via search).
Records are stored as "council_agenda" and mapped to neighborhoods by the place names they mention.
"""
import logging
import os
import re
from datetime import date, timedelta
from typing import Dict, List

import httpx
from tavily import AsyncTavilyClient

from backend.config import TAVILY_API_KEY
from backend.services import neighborhoods, records
from backend.services.dates import find_dates

log = logging.getLogger("blockwatch.council")
LEGISTAR = "https://webapi.legistar.com/v1/seattle"
SOURCE = "council_agenda"
COUNCIL_DOMAINS = ["seattle.legistar.com", "council.seattle.gov", "seattle.gov"]


_MEETING = re.compile(r"\b(agenda|meeting|hearing|committee|public comment|council briefing)\b", re.I)


def _readable(title: str) -> bool:
    """Reject OCR/PDF garbage titles (few real words)."""
    words = re.findall(r"[A-Za-z]{3,}", title)
    return len(words) >= 3


def _neighborhood_ids(text: str) -> List[str]:
    return [n["id"] for n in neighborhoods.all_profiles() if neighborhoods.mentions(n, text, names_only=True)]


async def _from_legistar(token: str, days: int = 30) -> List[Dict]:
    start, end = date.today().isoformat(), (date.today() + timedelta(days=days)).isoformat()
    params = {"token": token, "$filter": f"EventDate ge datetime'{start}' and EventDate le datetime'{end}'", "$orderby": "EventDate"}
    out = []
    async with httpx.AsyncClient(timeout=20) as c:
        events = (await c.get(f"{LEGISTAR}/events", params=params)).raise_for_status().json()
        for ev in events[:25]:
            items = (await c.get(f"{LEGISTAR}/events/{ev['EventId']}/eventitems", params={"token": token, "AgendaNote": 1})).json()
            when = (ev.get("EventDate") or "")[:10]
            for it in items:
                title = it.get("EventItemTitle") or ""
                if not title.strip():
                    continue
                text = f"{ev.get('EventBodyName')} {when} {ev.get('EventTime') or ''}: {title}"
                out.append(records.locate(records.record(
                    project_no=it.get("EventItemMatterFile"), title=title[:160], type=f"{ev.get('EventBodyName')} agenda item",
                    address=ev.get("EventLocation"), meeting_date=when, notice_date=when, description=title[:1200],
                    raw_text=text[:2500], source_url=ev.get("EventInSiteURL") or "https://seattle.legistar.com/Calendar.aspx",
                    source_tier=1, source="Seattle Legistar Web API", neighborhood_ids=_neighborhood_ids(title))))
    return out


async def _from_tavily() -> List[Dict]:
    if not TAVILY_API_KEY:
        return []
    client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
    queries = [
        "Seattle City Council committee agenda public hearing land use rezone",
        "Seattle City Council Land Use committee agenda upcoming meeting",
        "Seattle City Council Transportation committee agenda upcoming meeting public comment",
    ]
    today = date.today()
    out, seen = [], set()
    for q in queries:
        try:
            res = await client.search(q, search_depth="advanced", max_results=8, include_domains=COUNCIL_DOMAINS, time_range="month")
        except Exception as exc:
            log.warning("council search failed: %s", exc)
            continue
        for r in res.get("results", []):
            url, content = r.get("url"), r.get("content") or ""
            if not url or url in seen:
                continue
            seen.add(url)
            title = r.get("title", "")
            horizon = (today + timedelta(days=45)).isoformat()
            upcoming = [d for d in find_dates(f"{title} {content}", today) if today.isoformat() <= d <= horizon]
            if not upcoming or not _MEETING.search(f"{title} {content[:300]}") or not _readable(title):
                continue
            out.append(records.record(
                title=r.get("title", "")[:160], type="Council agenda / hearing", meeting_date=upcoming[0],
                description=content[:1200], raw_text=content[:2500], source_url=url, source_tier=2,
                source="Seattle City Council (via Tavily)", neighborhood_ids=_neighborhood_ids(f"{r.get('title', '')} {content}")))
    return out


async def ingest() -> int:
    token = os.getenv("LEGISTAR_TOKEN", "")
    recs: List[Dict] = []
    if token:
        try:
            recs = await _from_legistar(token)
        except Exception as exc:
            log.warning("Legistar API failed (%s); falling back to Tavily", exc)
    if not recs:
        recs = await _from_tavily()
    records.save(SOURCE, recs)
    log.info("council: %d upcoming agenda records", len(recs))
    return len(recs)


def for_neighborhood(nid: str) -> List[Dict]:
    """Upcoming council items that name this neighborhood, shaped like search results for Claude."""
    today = date.today().isoformat()
    out = []
    for r in records.for_neighborhood([SOURCE], nid):
        if (r.get("meeting_date") or "") < today:
            continue
        out.append({"category": "council_agenda", "source_tier": r["source_tier"], "title": r["title"], "url": r["source_url"],
                    "published_date": r.get("notice_date"), "content": f"Meeting date: {r['meeting_date']}. {r['description']}",
                    "project_number": r.get("project_no"), "meeting_date": r["meeting_date"],
                    "local_mentions": r["neighborhood_ids"], "score": 0.9})
    return out
