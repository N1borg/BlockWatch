# INSTRUCTION.md — BlockWatch 1-Hour Sprint & Sync Rules

> **Project:** BlockWatch — City Hall, decoded for your address.
> **Remaining Time:** 60 minutes, 4-person team, single GitHub repo (`main`).
> **Tech Stack:** Next.js 15 (`frontend/`) + FastAPI (`backend/`) + **Tavily** + **Claude API** (`anthropic`).
> **Team:** **Creator (You)** on Frontend · **Alexey** on Backend · **Danny** on AI Layer · **Sahil** on Demo & Integration.

---

## 1. What's Already Built & Live on `main`

The Creator has already built, verified, and pushed the simplified MVP foundation:

```
Hackathon-Claude-Seattle/
├── README.md
├── INSTRUCTION.md                 # this file (team rules & 60-min sprint plan)
├── .env.example                   # TAVILY_API_KEY, ANTHROPIC_API_KEY, ANTHROPIC_MODEL, USE_CACHED_DEMO, BACKEND_URL
├── .gitignore                     # ignores node_modules, .next, .env*, backend/cache/
├── frontend/                      # Next.js 15 + Tailwind v4 + Phosphor Icons + Motion
│   └── src/
│       ├── app/
│       │   ├── page.tsx           # SSR entry loading data/ballard_demo.json
│       │   └── api/
│       │       ├── brief/route.ts # Proxies to FastAPI -> direct Tavily+Claude fallback -> cached fixture
│       │       └── draft/route.ts # Proxies to FastAPI -> direct Claude fallback -> Sound Transit/Council template
│       ├── components/
│       │   ├── BlockWatchApp.tsx  # Calm single-column UI, EN/ES switch, Options menu (text size, high contrast, data mode)
│       │   ├── BriefCard.tsx      # Plain-language cards, inline glossary terms, Draft CTA + "More" menu
│       │   └── ActionDrawer.tsx   # Accessible slide-over dialog (Draft comment + Official sources)
│       ├── lib/
│       │   ├── i18n.ts            # Full EN/ES UI dictionary + human-friendly deadline formatting
│       │   └── liveClients.ts     # All 7 Seattle districts + direct Tavily/Claude fallback helpers
│       └── types/brief.ts         # TypeScript contract matching ai/schemas/card.json
├── backend/                       # FastAPI + Tavily + Anthropic Claude SDK
│   ├── pyproject.toml             # uv dependencies (fastapi, anthropic, tavily-python, pydantic, uvicorn)
│   ├── main.py                    # CORS + /health + /api router
│   ├── routes/brief.py            # POST /api/brief & POST /api/draft (calls Tavily + Claude)
│   ├── services/
│   │   ├── tavily_service.py      # Parallel domain-scoped Tavily search + disk cache in backend/cache/
│   │   ├── claude_service.py      # Claude brief extraction + bilingual comment drafting
│   │   └── district_map.py        # All 7 Seattle Council Districts (2026) -> Rep & email mapping
│   └── cache/                     # Local Tavily cache (gitignored)
├── ai/
│   ├── schemas/card.json          # FROZEN shared JSON schema
│   └── prompts/
│       ├── extract_brief.md       # System prompt for Claude structured brief extraction
│       └── draft_comment.md       # System prompt for Claude public-comment drafting
├── data/
│   └── ballard_demo.json          # Real Dec 2026 Ballard fixture (Ballard Link DEIS, 2401 NW Market St, Burke-Gilman 60%, 904 NW Market St)
└── docs/
    └── demo-script.md             # 90-second stage walkthrough
```

### Latest Updates Included in `main`
- **Simplified, accessible UI:** Calm single-column layout (`max-w-[820px]`), WCAG AA+ contrast, keyboard `Escape` support, skip link, and `aria-live` updates.
- **Hidden menus for clutter-free UX:**
  - Header **Options** menu holds `Text size (Standard / Large)`, `High-contrast borders`, `View all official sources`, and `Data source (Saved Ballard demo / Live search · Claude + Tavily)`.
  - Card **More** menu holds `Official sources`, `Explain city terms`, and `Copy plain-language summary`.
  - **ActionDrawer** slides over only when drafting a comment or inspecting sources, with tone controls tucked behind `Customize length & tone`.
- **Verified Dec 2026 Seattle data:** All 7 City Council districts mapped (Rob Saka, Eddie Lin, Joy Hollingsworth, Maritza Rivera, Nilu Jenks, Dan Strauss, Bob Kettle) and real Ballard projects including the Ballard Link Light Rail DEIS comment window (opened Dec 11, 2026) with Sound Transit recipient formatting.

---

## 2. Conflict-Free Ownership Rules (Read Before Editing)

To guarantee **zero merge conflicts** in the final hour:

1. **Strict file boundaries — edit ONLY your assigned files:**
   - **Creator (You):** `frontend/` (`feat/frontend`)
   - **Alexey:** `backend/services/tavily_service.py`, `backend/services/district_map.py`, `backend/routes/brief.py` (`feat/backend-alexey`)
   - **Danny:** `backend/services/claude_service.py`, `ai/prompts/extract_brief.md`, `ai/prompts/draft_comment.md` (`feat/ai-danny`)
   - **Sahil:** `data/`, `docs/demo-script.md` (`feat/demo-sahil`)
2. **Do NOT touch `ai/schemas/card.json`**, `README.md`, `INSTRUCTION.md`, or `.gitignore` without posting in the group chat first.
3. **Never commit `.env`, `.env.local`, API keys, or `backend/cache/` files.**
4. **Never wait on someone else's branch:**
   - **Alexey** runs Tavily queries locally and pastes one real sample JSON result into group chat.
   - **Danny** develops/tests `claude_service.py` immediately using that pasted sample (or `data/ballard_demo.json`).
   - **Creator & Sahil** run `frontend/` against `Saved Ballard demo` while backend + AI mature.
5. **Merge order at `:35`:** `feat/backend-alexey` → `feat/ai-danny` → `feat/demo-sahil` → `feat/frontend` into `main` on **one demo machine**.

---

## 3. The Frozen Data Contract (`ai/schemas/card.json`)

Required keys (never rename):
- Top-level: `neighborhood`, `cards` (optional: `address`, `district`, `council_member`, `council_email`)
- Per card: `id`, `title`, `whats_happening`, `why_it_matters`, `deadline`, `how_to_act`, `council_member`, `project_number`, `sources` (`[{ title, url }]`)
- Optional enrichments used by the UI when present: `category`, `council_email`, `glossary` (`[{ term, plain_english, plain_spanish }]`), `es` (`{ title, category, whats_happening, why_it_matters, how_to_act }`)

---

## 4. 60-Minute Execution Clock

| Window | Who | Action |
|---|---|---|
| **`0:00 – 0:05`** | Everyone | `git pull origin main`, copy `.env.example` → `.env` with `TAVILY_API_KEY` + `ANTHROPIC_API_KEY`, create your assigned branch. |
| **`0:05 – 0:35`** | **Creator** | Polish mobile/keyboard details in `frontend/` while viewing live at `http://localhost:3000`. |
| **`0:05 – 0:35`** | **Alexey** | Run `cd backend && uv sync && uv run uvicorn main:app --reload --port 8000`; tune Tavily queries (`time_range="month"`) and share one live search JSON snippet with Danny. |
| **`0:05 – 0:35`** | **Danny** | Tune `extract_brief.md` + `draft_comment.md` in `claude_service.py`; verify strict JSON output matching `card.json` with `es` + `glossary`. |
| **`0:05 – 0:35`** | **Sahil** | Verify links in `data/ballard_demo.json`, optionally add `data/capitol_hill_demo.json`, and prep `docs/demo-script.md`. |
| **`0:35 – 0:50`** | **Integration** | Merge all 4 branches into `main` in order; run backend + frontend together; click **Options → Live search (Claude + Tavily)** and verify end-to-end. |
| **`0:50 – 1:00`** | **Freeze & Rehearse** | **Feature freeze at `:50`.** Verify **Options → Saved Ballard demo** works offline. **Sahil** runs the 90s demo twice, timed. |

---

## 5. Definition of Done (Stage Checklist)

- [ ] `2205 NW Market St, Ballard` renders 4 Dec 2026 updates in a calm, single-column layout.
- [ ] Clicking **DEIS** or **SDCI** inline (or **More → Explain city terms**) opens the plain-language guide inside the card.
- [ ] Clicking **Draft public comment** opens the slide-over drawer pre-addressed (`ballardlink@soundtransit.org` or `dan.strauss@seattle.gov`) with the project ID.
- [ ] **English / Español** switches cards, menus, inline terms, and drafted email cleanly.
- [ ] **Options → Live search (Claude + Tavily)** works end-to-end, and **Options → Saved Ballard demo** guarantees an instant offline fallback.
- [ ] Demo runs twice under 90 seconds.
