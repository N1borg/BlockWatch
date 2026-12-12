# BlockWatch backend

FastAPI service that turns a Seattle neighborhood into the frozen `ai/schemas/card.json` brief, following the team's sources guide (Tier 1 structured feeds → Tier 2 official sites via Tavily → Tier 3 local news).

```
neighborhood (GET /api/neighborhoods picker), or a street address → Census geocoder → City GIS (neighborhood + own district);
   unknown place → 422 (never silently Ballard)
   │  profile: sub-neighborhoods, streets, landmarks, zips, atlas areas, council-district shares
   ├─► Tier 1 official records (backend/cache/store, refreshed by ingest; on demand if >12h old)
   │     • Seattle Open Data land-use permits (ht3q-kdvx)          → placed by coordinates (City GIS)
   │     • SDCI Public Notices bulletin PDF → comment / appeal / meeting deadlines, joined on project number
   │     • Council agendas: Legistar Web API (needs LEGISTAR_TOKEN), else Tavily on Legistar/council pages
   ├─► Tier 2/3 Tavily: SDOT · Sound Transit/King County · Parks/OPCD/Neighborhoods · council · local news
   │     → locality filter (not menus/citywide lists/other neighborhoods) → freshness (dates on page)
   │     → Tavily extract for kept PDFs / undated pages
   ▼
Claude (claude-opus-5-5, structured output, server-side refusal fallbacks)
   system prompt = ai/prompts/extract_brief.md (Danny, verbatim); message header as in ai/test_prompts.mjs
   + neighborhood context, interests, source tiers → cards with inline Spanish (es) + glossary
   ▼
Grounding: source URL must be an input · deadline must appear in that source (else ""; a date written in
           words in how_to_act, e.g. "by Feb. 9, 2027", is used if the cited source states it)
           · project number must be official/in the source (else "")
           · council member + email from the project's GIS district (else the neighborhood's), never from Claude
```

## Run

```bash
cp .env.example .env                          # TAVILY_API_KEY, ANTHROPIC_API_KEY
cd backend && uv sync && uv run uvicorn main:app --reload --port 8000
# or from the repo root:
pip install -r backend/requirements.txt && uvicorn backend.main:app --reload
```

| Env | Effect |
|---|---|
| `USE_CACHED_DEMO=true` | serve `data/ballard_demo.json`, no network calls |
| `CLAUDE_EFFORT` | brief call effort (default `medium`; `low` is ~10% faster) |
| `CLAUDE_MODEL` | backend model (default `claude-opus-5-5`); `ANTHROPIC_MODEL` is only for the frontend's direct fallback |
| `SOCRATA_APP_TOKEN` | free data.seattle.gov token; raises Open Data rate limits |
| `LEGISTAR_TOKEN` | enables the Legistar Web API (anonymous access returns 403) |
| `WARM_INTERVAL_MINUTES` | >0: keep all 26 briefs pre-generated (missing/stale on startup, then all every N min; e.g. 360) |
| `INGEST_INTERVAL_MINUTES` | >0: refresh Tier 1 data in-process on a timer |

## Ingest (Tier 1)

```bash
python -m backend.ingest            # SDCI permits + bulletin + council agendas
python -m backend.ingest --gis      # also re-download City GIS layers
# cron: 0 7,15 * * *  cd /path/to/repo && .venv/bin/python -m backend.ingest
```
**Users never wait:** a brief older than `CACHE_TTL_SECONDS` is still served instantly while a fresh one is generated in the background (stale-while-revalidate), and `WARM_INTERVAL_MINUTES=360` keeps every neighborhood pre-generated. Only a neighborhood that has never been generated takes ~40 s.

**Before a demo:** `python -m backend.ingest --warm all` (add `--only-stale` to skip fresh ones) (or `--warm ballard fremont`) pre-generates the Claude briefs (~40 s each). Concurrent requests for the same neighborhood share one Claude call, and a client timeout doesn't cancel it: the result is still cached. If a live brief fails, only Ballard falls back to the saved demo; other neighborhoods get a 503 with a retry message. `/api/brief` then answers in ~0.1 s for `CACHE_TTL_SECONDS` (6 h). `use_cache:false` (what the frontend sends) means "live, not the demo file" and still uses a fresh cached live brief; send `refresh:true` to force a new Claude call.

The bulletin only keeps its latest edition online, so run ingest at least twice a week; notices accumulate in `backend/cache/store/sdci_notices.json`.

Normalized record (`services/records.py`): `project_no, title, type, address, area, council_district, notice_date, comment_deadline, description, source_url, source_tier, raw_text` plus `appeal_deadline, meeting_date, status, lat, lon, atlas_area, neighborhood_ids, located_by, routine`.
Location order: coordinates → GIS (council district + atlas area) → zip → bulletin Area + street.

## Endpoints

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/health`, `/api/health` | – | status / key flags |
| GET | `/api/neighborhoods` | – | picker list (`id, name, district, sub_neighborhoods, verified`) |
| GET | `/api/locate` | `?address=` | neighborhood, district, council member |
| POST | `/api/brief` | `{neighborhood?, address?, interests?: [housing, traffic, transit, parks, safety], language?, use_cache?}` | contract brief + `address, district, council_member, council_email, mode, generated_at` |
| POST | `/api/draft` (alias `/api/draft-comment`) | `{card, address?, stance: concern/support/question, tone: neighbor/concise/detailed, language}` | `{to, to_name, to_email, subject, body}` |
| POST | `/api/translate` | `{brief, language}` (vi, zh, so, ko, tl, am; Spanish is inline) | translated brief |
| POST | `/api/glossary` | `{term, context?, language}` | plain-language definition |

Every route degrades instead of failing: live brief → cached fixture; Claude draft → stance-aware template.

## Prompts

| File | Owner | Used for |
|---|---|---|
| `ai/prompts/extract_brief.md` | Danny | `/api/brief` card writing (system prompt, verbatim) |
| `ai/prompts/draft_comment.md` | Danny | `/api/draft`: Claude picks SDCI / agency / council; email accepted only if on the card |
| `ai/prompts/translate.md` | backend | `/api/translate` (languages beyond inline Spanish) |
| `ai/prompts/glossary.md` | backend | `/api/glossary` |

`ai/test_prompts.mjs` (Danny) tests the prompts directly against `data/ballard_tavily_raw.json`.

## Debug / prompt testing

`python -m backend.scripts.dump_tavily_raw ballard` → `data/ballard_pipeline_raw.json` with Tier 1 records, every raw Tavily response, the web results dropped and why, timings, and the exact Claude payload.

Tests (offline): `PYTHONPATH=. pytest -q backend/tests`.

## Deliberate deviations from the sources guide
- **Land Use Permits (ht3q-kdvx) instead of Building Permits (76t5-zqzr):** comments and appeals attach to land-use decisions.
- **Bulletin PDF instead of the Services Portal:** same notices; the portal is an interactive app (we link to it, we don't scrape it).
- **One Claude call** (relevance + card writing) instead of a separate small-model relevance pass: deterministic filters do most of the sorting, and one call is faster for the demo.
- **Location by coordinates rather than the notice's Area field:** Area ("North / Northwest") is too coarse and doesn't match council districts; it is the last fallback.
