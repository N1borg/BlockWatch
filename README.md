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
- `backend/` — **FastAPI** service (`main.py`, `routes/brief.py`) with:
  - `services/tavily_service.py`: parallel domain-scoped **Tavily** search (`seattle.gov`, `cosaccela.seattle.gov`, `kingcounty.gov`, `myballard.com`, `theurbanist.org`, `capitolhillseattle.com`, `publicola.com`) + disk caching in `backend/cache/`.
  - `services/claude_service.py`: **Anthropic Claude API** (`claude-sonnet-4-5`) structured brief extraction (`ai/prompts/extract_brief.md`) and bilingual comment drafting (`ai/prompts/draft_comment.md`).
  - `services/district_map.py`: all 7 Seattle City Council districts (Rob Saka, Eddie Lin, Joy Hollingsworth, Maritza Rivera, Nilu Jenks, Dan Strauss, Bob Kettle).
- `ai/` — Frozen JSON Schema (`ai/schemas/card.json`) and Claude system prompts.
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
Open `http://localhost:3000`. Use **Options → Data source** in the header to switch between **Saved Ballard demo** and **Live search (Claude + Tavily)**.

**Backend (FastAPI + Tavily + Claude):**
```bash
cd backend
uv sync
uv run uvicorn main:app --reload --port 8000
```

## Team
- **Creator** — Frontend & UX
- **Alexey** — Backend (Tavily & Seattle District Mapping)
- **Danny** — AI Layer (Claude API & Prompts)
- **Sahil** — Demo, Data Verification & Integration
