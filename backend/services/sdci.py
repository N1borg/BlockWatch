"""Authoritative SDCI land-use data (no search engine in the loop).

Two public sources:
1. Seattle Open Data "Land Use Permits" (ht3q-kdvx): every land-use permit with address, zip,
   status, description, lat/long. No comment deadlines.
2. SDCI "Public Notices Summary" PDF (the Land Use Information Bulletin, published ~twice a week):
   notices of application / decision / public meeting with "Comments may be submitted through"
   and "Appeals must be submitted by" dates. Only the latest edition is online, so parsed notices
   are accumulated in backend/cache/sdci_notices.json across runs.
"""
import io
import json
import logging
import re
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

import httpx

from backend.config import CACHE_DIR
from backend.cache import store
from backend.services.geo import Location

log = logging.getLogger("blockwatch.sdci")
logging.getLogger("pypdf").setLevel(logging.ERROR)  # the city's PDF has a junk header; parsing still works

SOCRATA = "https://data.seattle.gov/resource/ht3q-kdvx.json"
NOTICES_PDF = "https://www.seattle.gov/dpd/luib/SDCI132_PublicNoticesSummary.pdf"
SHAPING_SEATTLE = "https://web.seattle.gov/sdci/ShapingSeattle/buildings/Details/{pn}"
COMMENT_HOWTO = "https://www.seattle.gov/sdci/permits/comment-on-a-project"
NOTICE_STORE = CACHE_DIR / "sdci_notices.json"
TIMEOUT = httpx.Timeout(15.0)

# Routine filings that rarely matter to neighbors (ranked last, not dropped).
_ROUTINE = re.compile(r"subdivide one development site into|adjust the boundary|unit lots|MHA\) payment|new parking space", re.I)


def _d(s: Optional[str]) -> Optional[str]:
    """'12/21/2026' or '2026-12-07T00:00:00' -> '2026-12-21'."""
    if not s:
        return None
    s = s.strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:10] if "-" in s else s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


# ---- 1. Open Data permits -----------------------------------------------------

async def _socrata(where: str, limit: int = 60) -> List[Dict]:
    params = {"$where": where, "$order": "applieddate DESC", "$limit": str(limit)}
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.get(SOCRATA, params=params)
        r.raise_for_status()
        return r.json()


async def permits_for(loc: Location, days: int = 270) -> List[Dict]:
    zips = ",".join(f"'{z}'" for z in loc.profile["zips"])
    since = (date.today() - timedelta(days=days)).isoformat()
    where = (f"originalzip in({zips}) AND (applieddate > '{since}' OR decisiondate > '{since}') "
             f"AND statuscurrent not in('Withdrawn','Canceled','Completed','Closed')")
    return await _socrata(where)


async def permits_by_number(numbers: List[str]) -> Dict[str, Dict]:
    if not numbers:
        return {}
    quoted = ",".join(f"'{n}'" for n in numbers)
    rows = await _socrata(f"permitnum in({quoted})", limit=len(numbers) + 5)
    return {r["permitnum"]: r for r in rows}


# ---- 2. Public notices PDF ----------------------------------------------------

_NOTICE = re.compile(
    r"(?P<action>[A-Z][^\n]{3,90}?)\s+for\s+project\s+(?P<pn0>\d{7})\s*-\s*(?P<sfx0>[A-Z]{2})\s*\(Click for complete notice information\)"
    r".*?Address:\s*(?P<address>.+?)\s+Project:\s*(?P<pn>\d{7}-[A-Z]{2})\s+Area:\s*(?P<area>.+?)\s+Notice Date:\s*(?P<notice_date>\d{1,2}/\d{1,2}/\d{4})"
    r"(?:\s+(?:Meeting Date|Hearing Date)[^:]*:\s*(?P<meeting_date>\d{1,2}/\d{1,2}/\d{4}))?"
    r"(?P<body>.*?)(?=Page\s+\d+\s+of\s+\d+|\b[A-Z][a-zA-Z' ,\-]{3,90}?\s+for\s+project\s+\d{7}\s*-\s*[A-Z]{2}\s*\(Click|\Z)",
    re.S,
)


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(\d+) (TH|ST|ND|RD)\b", r"\1\2", s)  # "65 TH" -> "65TH"
    return re.sub(r"(\d) -(\w)", r"\1-\2", s)


def parse_notices(text: str) -> List[Dict]:
    out = []
    for m in _NOTICE.finditer(text):
        body = _clean(m.group("body"))
        comment = re.search(r"Comments may be submitted through:\s*(\d{1,2}/\d{1,2}/\d{4})", body)
        appeal = re.search(r"Appeals must be submitted by:\s*(\d{1,2}/\d{1,2}/\d{4})", body)
        desc = re.sub(r"(Comments may be submitted through|Appeals must be submitted by):.*$", "", body)
        desc = re.sub(r"^Project Description\s*", "", desc).strip()
        out.append({
            "project_number": m.group("pn"),
            "action": re.split(r"\d{7}-[A-Z]{2}|Page \d+ of \d+|Notices of [A-Z]\w+", _clean(m.group("action")))[-1].strip(),
            "address": _clean(m.group("address")),
            "area": _clean(m.group("area")),
            "notice_date": _d(m.group("notice_date")),
            "meeting_date": _d(m.group("meeting_date")),
            "comment_deadline": _d(comment.group(1)) if comment else None,
            "appeal_deadline": _d(appeal.group(1)) if appeal else None,
            "description": desc[:1200],
        })
    return out


async def _fetch_notices_pdf() -> List[Dict]:
    from pypdf import PdfReader  # local import: optional dependency for offline mode

    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as c:
        r = await c.get(NOTICES_PDF)
        r.raise_for_status()
    reader = PdfReader(io.BytesIO(r.content), strict=False)
    text = "\n".join(p.extract_text() or "" for p in reader.pages)
    edition = re.search(r"Notices published on\s+([A-Za-z]+ \d{1,2}, \d{4})", text)
    notices = parse_notices(text)
    for n in notices:
        n["bulletin"] = edition.group(1) if edition else None
    log.info("SDCI bulletin %s: %d notices", edition.group(1) if edition else "?", len(notices))
    return notices


def _load_store() -> Dict[str, Dict]:
    try:
        return json.loads(NOTICE_STORE.read_text())
    except (OSError, ValueError):
        return {}


async def current_notices(max_age_s: int = 6 * 3600) -> List[Dict]:
    """All notices whose comment/appeal/meeting date has not passed (accumulated across bulletins)."""
    known = _load_store()
    if store.get("sdci", "bulletin-fetched", ttl=max_age_s) is None:
        try:
            for n in await _fetch_notices_pdf():
                known[f"{n['project_number']}|{n['action']}|{n['notice_date']}"] = n
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            NOTICE_STORE.write_text(json.dumps(known, indent=1, ensure_ascii=False))
            store.put("sdci", "bulletin-fetched", True)
        except Exception as exc:  # keep serving what we already have
            log.warning("SDCI notices fetch failed: %s", exc)
    today = date.today().isoformat()
    return [n for n in known.values()
            if max(filter(None, [n.get("comment_deadline"), n.get("appeal_deadline"), n.get("meeting_date"), ""])) >= today]


# ---- 3. Neighborhood view, shaped like search results for Claude ------------

def _as_result(category: str, title: str, pn: str, content: str, published: Optional[str], **extra) -> Dict:
    return {"category": category, "title": title, "url": SHAPING_SEATTLE.format(pn=pn),
            "published_date": published, "content": content, "score": 1.0, **extra}


async def for_neighborhood(loc: Location) -> List[Dict]:
    """Current SDCI notices + recent permits located in the neighborhood's zip codes."""
    zips = set(loc.profile["zips"])
    notices, permits = [], []
    try:
        notices = await current_notices()
    except Exception as exc:
        log.warning("notices unavailable: %s", exc)
    try:
        permits = await permits_for(loc)
    except Exception as exc:
        log.warning("Open Data permits unavailable: %s", exc)

    # Locate notices via Open Data (the bulletin has an address but no zip).
    meta = {}
    try:
        meta = await permits_by_number(sorted({n["project_number"] for n in notices}))
    except Exception as exc:
        log.warning("permit lookup failed: %s", exc)

    out, seen = [], set()
    for n in notices:
        p = meta.get(n["project_number"], {})
        if p.get("originalzip") not in zips:
            continue
        lines = [f"SDCI notice ({n.get('bulletin') or n['notice_date']}): {n['action']} for project {n['project_number']} at {n['address']}.",
                 n["description"],
                 f"Notice date: {n['notice_date']}."]
        if n.get("comment_deadline"):
            lines.append(f"Comments may be submitted through: {n['comment_deadline']}. How to comment: {COMMENT_HOWTO} or the 'Comment on This Project' button on the project page.")
        if n.get("appeal_deadline"):
            lines.append(f"Appeals must be submitted by: {n['appeal_deadline']} (to the Seattle Hearing Examiner).")
        if n.get("meeting_date"):
            lines.append(f"Meeting date: {n['meeting_date']}.")
        out.append(_as_result("sdci_notice", f"{n['action']}: {n['address']} ({n['project_number']})", n["project_number"],
                              " ".join(lines), n["notice_date"], project_number=n["project_number"],
                              comment_deadline=n.get("comment_deadline"), appeal_deadline=n.get("appeal_deadline"),
                              meeting_date=n.get("meeting_date"), address=n["address"],
                              routine=bool(_ROUTINE.search(n["description"])), local_mentions=[p.get("originalzip")]))
        seen.add(n["project_number"])

    for p in permits:
        pn = p.get("permitnum")
        if not pn or pn in seen:
            continue
        seen.add(pn)
        content = (f"SDCI land use permit {pn} at {p.get('originaladdress1')} ({p.get('originalzip')}). "
                   f"Status: {p.get('statuscurrent')}. Applied: {_d(p.get('applieddate'))}. "
                   f"Decision: {_d(p.get('decisiondate')) or 'pending'}. {p.get('description', '')[:900]} "
                   f"No public comment deadline is published yet; neighbors can comment any time before the decision via the project page.")
        out.append(_as_result("sdci_permit", f"{p.get('originaladdress1')} ({pn})", pn, content, _d(p.get("applieddate")),
                              project_number=pn, address=p.get("originaladdress1"), status=p.get("statuscurrent"),
                              routine=bool(_ROUTINE.search(p.get("description", ""))),
                              local_mentions=[p.get("originalzip")]))

    # Non-routine first, then soonest deadline / newest.
    out.sort(key=lambda r: (r["routine"], r.get("comment_deadline") or r.get("appeal_deadline") or "9999", -(int((r.get("published_date") or "0000").replace("-", "")[:8] or 0))))
    return out
