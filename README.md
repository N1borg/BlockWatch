# BlockWatch

> **City Hall, decoded for your address.** A hyperlocal, accessible Seattle civic brief and public-comment workspace powered by **Claude** + **Tavily**.

Built at the **Claude Community Hackathon, Seattle** (December 2026) — **Track 1: City Hall Decoded**.

---

## Why BlockWatch

Local government decisions—light rail station hearings, 8-story building permits, protected bike trail designs, and workforce housing approvals—directly reshape residents' blocks, yet details live across SDCI portals, SDOT project pages, Sound Transit DEIS notices, and neighborhood blogs. BlockWatch makes those updates readable and actionable for **anyone**, regardless of age, language, or familiarity with city jargon.

## Key Features

1. **Calm, single-column civic brief** — Plain-language cards showing *What is happening*, *Why it matters to your block*, project numbers, and human-friendly deadlines.
2. **Inline plain-language glossary** — Underlined civic acronyms (`DEIS`, `SDCI`, `Master Use Permit`, `SDOT`, `MFTE`) expand right inside the card when clicked.
3. **Slide-over public comment drawer** — One-click **Draft public comment** opens an accessible dialog pre-addressed to the right agency or Seattle City Council member (covering all 7 Seattle districts), with stance controls, collapsible tone options, copy, and `mailto:` export.
4. **Accessible by default** — Full **English / Español** switching, keyboard-friendly menus and `Escape`-dismissible dialogs, `44px+` touch targets, WCAG AA+ contrast, and an **Options** menu with **Large text** and **High-contrast borders** toggles.
5. **Hidden complexity via menus** — Secondary card actions (**Official sources**, **Explain city terms**, **Copy summary**) sit inside a clean **More** menu; presenter/backend switching (**Saved Ballard demo** vs. **Live search · Claude + Tavily**) sits inside the header **Options** menu.

---

## What's already built in this repo

- `frontend/` — **Next.js 15 + React 19 + Tailwind v4** app (`BlockWatchApp.tsx`, `BriefCard.tsx`, `ActionDrawer.tsx`, `i18n.ts`, `liveClients.ts`) with `/api/brief` and `/api/draft` routes supporting both FastAPI and direct Tavily + Claude API fallbacks.
- `backend/` — **FastAPI** service (details: [backend/README.md](backend/README.md)):
  - **Tier 1 official data** (`services/sdci.py`, `services/council.py`, `ingest.py`): Seattle Open Data land-use permits, the SDCI Land Use Information Bulletin PDF (comment/appeal deadlines), council agendas (Legistar API when a token is set). Normalized to one record schema and stored in `backend/cache/store/`; refreshed by `python -m backend.ingest` (cron) or on demand.
  - **Official City GIS** (`backend/gis/`, `services/gis.py`): 2024 council district polygons + Neighborhood Map Atlas; every project is placed by its coordinates, so each card is addressed to the council member of the project's own district.
  - **26 neighborhood profiles** (`services/neighborhoods.json`, `GET /api/neighborhoods`): sub-neighborhoods, streets, landmarks, zips, atlas areas, district shares.
  - **Tier 2/3 Tavily search** (`services/search.py`): SDOT, Sound Transit/King County, Parks/OPCD/Neighborhoods, council, local news; then locality, freshness and listing-page filters, plus Tavily extract for PDFs.
  - **Claude** (`services/claude.py`, `claude-opus-5-5`, structured output) runs Danny's `ai/prompts/extract_brief.md` and `draft_comment.md` verbatim: cards in the frozen contract with inline Spanish (`es`) and glossary; drafts routed to SDCI, the agency or the council member. Code re-checks grounding (sources, deadlines, project numbers, recipient emails; council member never generated).
  - Verified council roster (2026-12-12, seattle.gov/council/members): Rob Saka, Eddie Lin, Joy Hollingsworth, Maritza Rivera, Nilu Jenks, Dan Strauss, Robert Kettle; at-large Alexis Mercedes Rinck, Dionne Foster.
- `ai/` — Frozen JSON Schema (`ai/schemas/card.json`), Claude system prompts, and `test_prompts.mjs` (`node ai/test_prompts.mjs` against `data/ballard_tavily_raw.json`).
- `data/ballard_demo.json` — Up-to-date December 2026 Ballard fixture (Ballard Link DEIS opened Dec 11, 2026; `2401 NW Market St` `#3039108-LU`; Burke-Gilman Missing Link 60% design; `904 NW Market St` MFTE housing).
- `docs/demo-script.md` — Timed 90-second stage script.

---

## Getting started

```bash
cp .env.example .env
# Add TAVILY_API_KEY and ANTHROPIC_API_KEY
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`. The app always starts on live data (Ballard's live brief; if the backend is slow or offline the saved demo is shown as a placeholder and the live brief loads in the browser). **Options → Data source** can still switch to the **Saved Ballard demo**. Pick any of the 26 Seattle neighborhoods from the dropdown or type a street address (it is geocoded and placed with the City's GIS layers). The saved demo is Ballard only. Needs Node 18.18+ (this repo was built with Node 22 LTS).

**Backend (FastAPI + official data + Tavily + Claude):**
```bash
cd backend
uv sync
uv run uvicorn main:app --reload --port 8000
# or from the repo root with pip:  pip install -r backend/requirements.txt && uvicorn backend.main:app --reload
```
Refresh official data (SDCI permits + bulletin, council agendas): `python -m backend.ingest` (schedule it, e.g. `0 7,15 * * *`).
Set `WARM_INTERVAL_MINUTES=360` and the API keeps all 26 neighborhood briefs pre-generated (older briefs are served instantly while a fresh one is made). Or pre-generate by hand: `python -m backend.ingest --warm all` (~40 s per neighborhood, ~15 min for all 26; then ~0.1 s per request for 6 h). A neighborhood that isn't pre-generated still works: it takes ~40 s, the UI shows a "can take up to a minute" hint, and the frontend waits up to 90 s (`BACKEND_TIMEOUT_MS`).
Offline tests: `PYTHONPATH=. pytest -q backend/tests`.

## Deploy publicly (free)

See **[docs/deploy-vercel.md](docs/deploy-vercel.md)**. Vercel (Root Directory `frontend`) serves pre-generated briefs from `frontend/src/data/snapshot.json`, with no backend or keys needed. Refresh the snapshot with `python -m backend.scripts.export_snapshot` or the **Refresh neighborhood briefs** GitHub Action.

## Team
- **Creator** — Frontend & UX
- **Alexey** — Backend (Tavily & Seattle District Mapping)
- **Danny** — AI Layer (Claude API & Prompts)
- **Sahil** — Demo, Data Verification & Integration
