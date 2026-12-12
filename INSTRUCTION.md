# INSTRUCTION.md — BlockWatch Team Build Plan

> **Project:** BlockWatch — City Hall, decoded for your address.
> **Format:** 3-hour hackathon, 4-person team, single GitHub repo.
> **Golden rule:** Freeze the data contract first, then build in parallel. Nobody blocks anybody.

---

## 1. Repo Structure

```
blockwatch/
├── README.md
├── INSTRUCTION.md        # this file
├── .env.example
├── frontend/             # Next.js app (Person A)
│   ├── app/
│   ├── components/
│   └── lib/
├── backend/              # API + search pipeline (Person B)
│   ├── routes/
│   ├── services/
│   └── cache/
├── ai/                   # Claude prompts + drafting (Person C)
│   ├── prompts/
│   └── schemas/
├── data/                 # Cached demo fixtures (Person D)
│   └── ballard_demo.json
└── docs/
    └── demo-script.md
```

Keep frontend and backend in separate folders. All four people read one shared contract: `ai/schemas/card.json`. This is what prevents merge conflicts.

---

## 2. The Shared Data Contract (build in first 15 minutes)

Agree on this JSON shape **before** anyone writes feature code. Freeze it. Everything hangs off it.

```json
{
  "neighborhood": "Ballard",
  "cards": [
    {
      "id": "proj-123",
      "title": "Proposed 6-story building on NW Market St",
      "whats_happening": "…",
      "why_it_matters": "…",
      "deadline": "2026-12-19",
      "how_to_act": "Submit public comment",
      "council_member": "District 6 — …",
      "project_number": "3035xxx",
      "sources": [{ "title": "…", "url": "…" }]
    }
  ]
}
```

Once frozen:
- **Person A** builds UI against mock data in this shape.
- **Person B** fills it with real search results.
- **Person C** fills the text fields (whats_happening, why_it_matters, how_to_act).

---

## 3. Four Workstreams

| Person | Owns | First deliverable |
|---|---|---|
| **A — Frontend** | Address input, card grid, translation toggle, sources panel | Static cards rendering from mock JSON |
| **B — Search/Data** | Tavily integration, extraction, caching, council-district mapping | Real search returning populated JSON |
| **C — AI Layer** | Claude relevance filter, card copy, comment/email drafting, glossary | Drafted comment from a card |
| **D — Integration/Demo** | Wiring, cached fixtures, council member lookup, demo script, pitch | End-to-end flow working |

Person **D** is the "glue" role — they own the integration branch and the demo, the highest-risk job on demo day.

---

## 4. Hour-by-Hour Timeline

### Hour 1 — Foundations (everyone)
- **0:00–0:15** — All four agree on the JSON contract, commit it to `ai/schemas/card.json`.
- **0:15–1:00** — Each person builds their first deliverable in isolation against mock data, on their own branch.
- **Checkpoint at 1:00** — Person D merges branches into `dev`; confirm frontend renders backend JSON.

### Hour 2 — The Magic
- **A:** comment modal, language switch, deadline badges.
- **B:** real Tavily extraction + caching for the Ballard demo address.
- **C:** comment drafting with correct council member and project number; wire the "Explain like I'm new here" glossary.
- **D:** hook up the cached Ballard fixture so the demo never depends on live search.
- **Checkpoint at 2:00** — full flow runs end-to-end on cached data.

### Hour 3 — Polish & Rehearse
- Fix integration seams, add the sources panel, verify the Spanish toggle.
- Person D locks the demo script and runs it twice, timed.
- **Freeze feature work at 2:45.** Only bug fixes after.

---

## 5. GitHub Setup

- **Branches:**
  - `main` — protected, demo-ready only
  - `dev` — integration branch
  - `feat/frontend`, `feat/search`, `feat/ai`, `feat/integration` — one per person
- **Issues:** one issue per workstream deliverable, labeled `frontend`, `backend`, `ai`, `demo`. Assign each to its owner.
- **Project board:** columns `Backlog → In Progress → In Review → Done`.
- **PR rule:** every merge to `dev` needs one approving review from Person D.
- **`.env.example`:** commit key names only — `TAVILY_API_KEY`, `ANTHROPIC_API_KEY` — with empty values. Never commit real secrets.

---

## 6. Conflict-Avoidance Rules

- Never edit another person's folder. Need a change? Open an issue or ping them.
- Only Person D merges to `dev`; everyone else PRs into it.
- The JSON contract is read-only once frozen. If it must change, all four agree in the group chat first.
- Commit small and often — merge at each hourly checkpoint, not one giant PR at the end.

---

## 7. Demo-Day Safety Net

Person D owns `data/ballard_demo.json` with the exact Maria-in-Ballard cards from the demo script:

> "Maria lives in Ballard." Enter address → 4 cards appear → highlight "Proposed 6-story building on NW Market St, comment period ends Dec 19" → click "draft comment" → email appears, addressed to the right council member, citing the project number → switch to Spanish.

If live search or the API fails on stage, flip one env flag (`USE_CACHED_DEMO=true`) and the app serves the cached result. The demo path is deterministic even though the product is live.

---

## 8. Definition of Done (demo checklist)

- [ ] Enter a Ballard address, get 4 cards with deadline + action.
- [ ] One click drafts a comment addressed to the correct council member with the project number.
- [ ] Language toggle renders the brief and comment in Spanish.
- [ ] Sources panel lists SDOT / council / news links.
- [ ] Cached fallback works with `USE_CACHED_DEMO=true`.
- [ ] Demo runs twice under 2 minutes without a live-network dependency.

---

## 9. Progress log

**2026-12-12, after Hour 1**
- [x] Contract committed: `ai/schemas/card.json`
- [x] **A, Frontend:** Next.js MVP on `main` (cards, comment drafting, EN/ES, sources/inspector rail)
- [x] **B, Backend:** FastAPI + Tavily (5 parallel civic searches, cache) + Claude (cards, drafting, translation, glossary), with grounding checks and offline fallbacks; see `backend/README.md`
- [x] **C, AI prompts:** first versions in `ai/prompts/` (backend loads them at runtime; edit freely)
- [~] **D, Demo:** `data/ballard_demo.json` is a **placeholder**. Regenerate it with `python -m backend.scripts.build_demo_fixture` once keys are set, and verify the council members in `backend/services/council_districts.json`
- [ ] Live end-to-end run with real `TAVILY_API_KEY` / `ANTHROPIC_API_KEY`
- [ ] `dev` branch and PR flow (Hour 1 work was merged straight to `main`)

Next steps: [docs/next-steps.md](docs/next-steps.md).

**2026-12-12, Hour 2 (backend)**
- [x] Neighborhood picker backend (`GET /api/neighborhoods`, 25 profiles; Ballard verified)
- [x] Official SDCI data (Open Data permits + Public Notices bulletin with comment/appeal deadlines) feeds Claude alongside Tavily
- [x] Freshness, locality and deadline-grounding filters; offline tests in `backend/tests`
- [x] Real Ballard inputs in `data/ballard_tavily_raw.json`, e.g. 1447 NW 65th St (3036782-LU), appeals due 2026-12-21; 6400 8th Ave NW contract rezone (3044422-LU)
- [ ] Frontend dropdown → `/api/neighborhoods` (Person A)
- [ ] First live Claude run (needs `ANTHROPIC_API_KEY`)
