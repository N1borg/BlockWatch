"""Tier 1: authoritative SDCI land-use data (no search engine in the loop).

1. Seattle Open Data "Land Use Permits" (ht3q-kdvx): every land-use permit with address, zip, status,
   description, coordinates. No comment deadlines. (We use land-use permits, not Building Permits 76t5-zqzr:
   public comment and appeals attach to land-use decisions; building permits have no comment step.)
2. SDCI "Public Notices Summary" PDF (Land Use Information Bulletin, ~twice a week): notices of application /
   decision / public meeting with "Comments may be submitted through" / "Appeals must be submitted by" dates.
   Only the latest edition is online, so notices accumulate in the store across ingests.
The Seattle Services Portal shows the same notices in an interactive app; we link to it, we don't scrape it.
"""
import io
import logging
import re
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

import httpx

from backend.config import SOCRATA_APP_TOKEN
from backend.services import records
from backend.services.geo import Location

log = logging.getLogger("blockwatch.sdci")
logging.getLogger("pypdf").setLevel(logging.ERROR)  # the city's PDF has a junk header; parsing still works

SOCRATA = "https://data.seattle.gov/resource/ht3q-kdvx.json"
NOTICES_PDF = "https://www.seattle.gov/dpd/luib/SDCI132_PublicNoticesSummary.pdf"
SHAPING_SEATTLE = "https://web.seattle.gov/sdci/ShapingSeattle/buildings/Details/{pn}"
PORTAL_NOTICES = "https://services.seattle.gov/Portal/Cap/CapHome.aspx?module=DPDPublicNotice&TabName=DPDPublicNotice"
COMMENT_HOWTO = "https://www.seattle.gov/sdci/permits/comment-on-a-project"
TIMEOUT = httpx.Timeout(20.0)
PERMITS, NOTICES = "sdci_permits", "sdci_notices"
MAX_AGE_S = 12 * 3600


def _d(s: Optional[str]) -> Optional[str]:
    """'12/21/2026' or '2026-12-07T00:00:00.000' -> '2026-12-21'."""
    if not s:
        return None
    s = s.strip()
    for fmt, cut in (("%m/%d/%Y", None), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(s[:cut] if cut else s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


# ---- 1. Open Data permits -----------------------------------------------------

async def _socrata(where: str, limit: int = 5000) -> List[Dict]:
    params = {"$where": where, "$order": "applieddate DESC", "$limit": str(limit)}
    headers = {"X-App-Token": SOCRATA_APP_TOKEN} if SOCRATA_APP_TOKEN else {}
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.get(SOCRATA, params=params, headers=headers)
        r.raise_for_status()
        return r.json()


def _permit_record(p: Dict) -> Dict:
    pn = p.get("permitnum")
    rec = records.record(
        project_no=pn, title=f"{p.get('originaladdress1')} ({pn})", type=p.get("permittypemapped") or "Land Use Permit",
        address=p.get("originaladdress1"), notice_date=_d(p.get("applieddate")), description=p.get("description"),
        status=p.get("statuscurrent"), lat=p.get("latitude"), lon=p.get("longitude"),
        source_url=SHAPING_SEATTLE.format(pn=pn), source_tier=1, source="Seattle Open Data: Land Use Permits (ht3q-kdvx)",
        decision_date=_d(p.get("decisiondate")), zip=p.get("originalzip"),
    )
    return records.locate(rec, p.get("originalzip"))


async def ingest_permits(days: int = 270) -> int:
    since = (date.today() - timedelta(days=days)).isoformat()
    rows = await _socrata(f"(applieddate > '{since}' OR decisiondate > '{since}') "
                          f"AND statuscurrent not in('Withdrawn','Canceled','Completed','Closed')")
    recs = [_permit_record(p) for p in rows if p.get("permitnum")]
    records.save(PERMITS, recs)
    log.info("Open Data: %d land-use permits", len(recs))
    return len(recs)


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
        meeting = re.search(r"(?:Meeting|Hearing) (?:Date|will be held)[^:]*:\s*(\d{1,2}/\d{1,2}/\d{4})", body)
        desc = re.sub(r"(Comments may be submitted through|Appeals must be submitted by):.*$", "", body)
        desc = re.sub(r"^Project Description\s*", "", desc).strip()
        out.append({
            "project_number": m.group("pn"),
            "action": re.split(r"\d{7}-[A-Z]{2}|Page \d+ of \d+|Notices of [A-Z]\w+", _clean(m.group("action")))[-1].strip(),
            "address": _clean(m.group("address")),
            "area": _clean(m.group("area")),
            "notice_date": _d(m.group("notice_date")),
            "meeting_date": _d(m.group("meeting_date")) or (_d(meeting.group(1)) if meeting else None),
            "comment_deadline": _d(comment.group(1)) if comment else None,
            "appeal_deadline": _d(appeal.group(1)) if appeal else None,
            "description": desc[:1200],
            "raw_text": _clean(m.group(0))[:2500],
        })
    return out


async def _fetch_bulletin() -> List[Dict]:
    from pypdf import PdfReader

    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as c:
        r = await c.get(NOTICES_PDF)
        r.raise_for_status()
    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content), strict=False).pages)
    edition = re.search(r"Notices published on\s+([A-Za-z]+ \d{1,2}, \d{4})", text)
    notices = parse_notices(text)
    for n in notices:
        n["bulletin"] = edition.group(1) if edition else None
    log.info("SDCI bulletin %s: %d notices", edition.group(1) if edition else "?", len(notices))
    return notices


async def ingest_notices(keep_days_after_deadline: int = 7) -> int:
    known = {r["key"]: r for r in records.load(NOTICES)["records"] if r.get("key")}
    fresh = await _fetch_bulletin()

    # Join on project number to Open Data for coordinates (bulletin has an address but no zip/coords).
    meta = {}
    pns = sorted({n["project_number"] for n in fresh})
    if pns:
        try:
            rows = await _socrata("permitnum in(" + ",".join(f"'{p}'" for p in pns) + ")", limit=len(pns) + 5)
            meta = {r["permitnum"]: r for r in rows}
        except Exception as exc:
            log.warning("Open Data lookup for notices failed: %s", exc)

    for n in fresh:
        key = f"{n['project_number']}|{n['action']}|{n['notice_date']}"
        p = meta.get(n["project_number"], {})
        rec = records.record(
            key=key, project_no=n["project_number"], title=f"{n['action']}: {n['address']} ({n['project_number']})",
            type=n["action"], address=n["address"], area=n["area"], notice_date=n["notice_date"],
            comment_deadline=n["comment_deadline"], appeal_deadline=n["appeal_deadline"], meeting_date=n["meeting_date"],
            description=n["description"], raw_text=n["raw_text"], bulletin=n["bulletin"],
            lat=p.get("latitude"), lon=p.get("longitude"), status=p.get("statuscurrent"),
            source_url=SHAPING_SEATTLE.format(pn=n["project_number"]), source_tier=1,
            source=f"SDCI Land Use Information Bulletin ({n['bulletin']})",
        )
        known[key] = records.locate(rec, p.get("originalzip"))

    cutoff = (date.today() - timedelta(days=keep_days_after_deadline)).isoformat()
    kept = [r for r in known.values()
            if max(filter(None, [r.get("comment_deadline"), r.get("appeal_deadline"), r.get("meeting_date"), r.get("notice_date")])) >= cutoff]
    records.save(NOTICES, kept)
    return len(fresh)


# ---- 3. Per-neighborhood view for the brief ----------------------------------

async def ensure_fresh() -> None:
    """Ingest on demand when the store is missing or older than MAX_AGE_S (cron/startup ingest normally does this)."""
    for source, job in ((PERMITS, ingest_permits), (NOTICES, ingest_notices)):
        if records.age_seconds(source) > MAX_AGE_S:
            try:
                await job()
            except Exception as exc:  # keep serving whatever is stored
                log.warning("ingest %s failed: %s", source, exc)


def _claude_item(r: Dict, category: str) -> Dict:
    lines = [f"{r['source']}: {r['type']} for project {r['project_no']} at {r['address']}."]
    if r.get("status"):
        lines.append(f"Status: {r['status']}.")
    lines.append(r.get("description") or "")
    if r.get("notice_date"):
        lines.append(f"{'Notice' if category == 'sdci_notice' else 'Applied'}: {r['notice_date']}.")
    if r.get("comment_deadline"):
        lines.append(f"Comments may be submitted through: {r['comment_deadline']}. How to comment: the 'Comment on This Project' "
                     f"button on the project page, or {COMMENT_HOWTO}.")
    if r.get("appeal_deadline"):
        lines.append(f"Appeals must be submitted by: {r['appeal_deadline']} (to the Seattle Hearing Examiner).")
    if r.get("meeting_date"):
        lines.append(f"Meeting date: {r['meeting_date']}.")
    if category == "sdci_permit":
        lines.append("No public comment deadline is published yet; neighbors can comment on the project page before SDCI decides.")
    return {
        "category": category, "source_tier": 1, "title": r["title"], "url": r["source_url"],
        "published_date": r.get("notice_date"), "content": " ".join(x for x in lines if x),
        "project_number": r["project_no"], "address": r["address"], "council_district": r.get("council_district"),
        "comment_deadline": r.get("comment_deadline"), "appeal_deadline": r.get("appeal_deadline"),
        "meeting_date": r.get("meeting_date"), "routine": r["routine"], "located_by": r.get("located_by"),
        "local_mentions": [r.get("atlas_area") or r.get("area")], "score": 1.0,
    }


async def for_neighborhood(loc: Location) -> List[Dict]:
    await ensure_fresh()
    today = date.today().isoformat()
    out, seen = [], set()
    for r in records.for_neighborhood([NOTICES], loc.neighborhood_id):
        latest = max(filter(None, [r.get("comment_deadline"), r.get("appeal_deadline"), r.get("meeting_date"), ""]))
        if latest >= today:
            out.append(_claude_item(r, "sdci_notice"))
            seen.add(r["project_no"])
    for r in records.for_neighborhood([PERMITS], loc.neighborhood_id):
        if r["project_no"] not in seen:
            out.append(_claude_item(r, "sdci_permit"))
            seen.add(r["project_no"])
    # Non-routine first, then soonest deadline, then newest.
    out.sort(key=lambda x: (x["routine"], x.get("comment_deadline") or x.get("appeal_deadline") or x.get("meeting_date") or "9999"))
    return out
