# BlockWatch

> **City Hall, decoded for your address.** Enter a Seattle address and get the handful of things City Hall is doing on your block, with what's happening, why it matters, the deadline, and one click to send a comment to the right council member. Powered by **Claude** and **Tavily**.

Built at the **Claude Community Hackathon, Seattle** (December 2026).

---

## The hackathon

**Theme:** *Any local problem, as long as it uses Claude and Tavily.*

| Track | Focus |
|---|---|
| 1. **City Hall Decoded** | Helping residents deal with local government |
| 2. **Main Street** | Helping local businesses thrive and compete locally |
| 3. **Ready for Anything** | Up-to-date, city-wide info on weather, disasters and emergencies |

**Our track: 1. City Hall Decoded**

> The project started as *Main Street Radar* (track 2). The team switched to BlockWatch; see `INSTRUCTION.md` for the build plan.

## The problem

Land-use permits, design review meetings, street projects and council votes are all public, but they are spread across SDCI notices, SDOT project pages, Legistar and local news. They are written in jargon, and their comment windows close before most neighbors hear about them. Residents who don't read English well are shut out almost entirely.

## The solution

*"Maria lives in Ballard."* She enters her address and gets **4 cards**. Each one has:

- **What's happening**: plain language, facts only
- **Why it matters**: the concrete effect on her block
- **Deadline**: the next comment deadline, meeting or vote
- **How to act**: one action, plus **Draft comment**, which writes an email to her council member that cites the project number
- **Sources**: every card links to the city and news pages it came from

Everything, the drafted comment included, can switch to **Spanish**.

## How it works

```
Address
   │  geo.resolve: neighborhood + council district (offline lookup)
   ▼
Tavily: 5 parallel searches
   (SDCI permits · design review · SDOT projects · council · local news)
   ▼
Claude (claude-opus-5-5, structured JSON output)
   relevance filter → plain-language cards → grounding check
   (only real source URLs, ISO dates, looked-up council member)
   ▼
FastAPI backend (/api/brief, /api/draft-comment, /api/translate, /api/glossary)
   ▼
Next.js frontend: cards, comment drafting, EN/ES toggle, sources
```

The frontend's own API routes fall back in this order: **FastAPI backend → direct Tavily + Claude → cached Ballard fixture**, so the demo never depends on the network.

## Repo layout

| Path | Owner | What |
|---|---|---|
| `frontend/` | A | Next.js 15 + Tailwind UI (`src/components`, `src/app/api/{brief,draft}`) |
| `backend/` | B | FastAPI: Tavily search, Claude layer, cache, fallbacks ([backend/README.md](backend/README.md)) |
| `ai/schemas/card.json` | all | **Frozen** data contract |
| `ai/prompts/*.md` | C | Claude prompts (cards, comment, translate, glossary) |
| `data/ballard_demo.json` | D | Cached demo fixture (currently a placeholder; see below) |
| `docs/next-steps.md` | all | Roadmap / next development steps |

## Getting started

```bash
cp .env.example .env                 # add TAVILY_API_KEY and ANTHROPIC_API_KEY

# Backend (Python 3.9+)
python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
.venv/bin/uvicorn backend.main:app --reload        # http://localhost:8000/docs

# Frontend (Node 20+)
cd frontend && npm install && npm run dev          # http://localhost:3000
```

- `USE_CACHED_DEMO=true` serves the Ballard fixture with no network calls, in both backend and frontend.
- To try the live path: set `USE_CACHED_DEMO=false`, run the backend, and set `BACKEND_URL` for the frontend (default `http://localhost:8000`).
- To regenerate the demo fixture from live data: `.venv/bin/python -m backend.scripts.build_demo_fixture "<Ballard address>"`

## Demo script (under 2 min)

1. *"Maria lives in Ballard."* Enter a NW Market St address. Four cards appear.
2. Highlight **"Proposed 6-story building on NW Market St, comment period ends Dec 19"**.
3. Click **Draft comment**. The email is addressed to the District 6 council member and cites the project number.
4. Switch to **Español**. The brief and the comment are now in Spanish.
5. Open the sources panel: SDCI / SDOT / council / news links.

## Tech stack

- **Backend:** Python, FastAPI, `anthropic` SDK (structured outputs, adaptive thinking, server-side refusal fallbacks), `tavily-python` (async search + extract)
- **Frontend:** Next.js 15, React 19, Tailwind 4, Motion
- **Models:** `claude-opus-5-5` by default (`CLAUDE_MODEL` overrides)

## Status

See the Definition of Done in [INSTRUCTION.md](INSTRUCTION.md#8-definition-of-done-demo-checklist) and the roadmap in [docs/next-steps.md](docs/next-steps.md).

## Team

Built by a team of 4–5 at the Claude Community Hackathon, Seattle.
