# BlockWatch backend (Person B — Search/Data + Claude layer)

FastAPI service that turns an address into the frozen `ai/schemas/card.json` brief.

```
address ──► geo.resolve (neighborhood + council district, offline)
        ──► Tavily: 5 parallel searches (SDCI permits, design review, SDOT, council, local news)
        ──► Claude (claude-opus-5-5, structured output): relevance filter + plain-language cards
        ──► grounding check (only real source URLs, ISO deadlines, looked-up council member)
        ──► file cache (backend/cache, TTL 6h)
```

## Run

```bash
cp .env.example .env            # fill TAVILY_API_KEY, ANTHROPIC_API_KEY
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload          # from repo root -> http://localhost:8000/docs
```

`USE_CACHED_DEMO=true` serves `data/ballard_demo.json` (and `data/ballard_demo.es.json` for Spanish) with zero network.
If a live call fails, `/api/brief` falls back to the fixture and `/api/draft-comment` falls back to a template draft.

Refresh the demo fixture with real data: `python -m backend.scripts.build_demo_fixture "<Ballard address>"`

## Endpoints

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/api/health` | – | key/flag status |
| GET | `/api/locate` | `?address=` | neighborhood, district, council member + email |
| POST | `/api/brief` | `{address, neighborhood?, language="en", refresh=false}` | `{neighborhood, cards[]}` (contract) |
| POST | `/api/draft-comment` | `{card, address?, neighborhood?, sender_name?, stance?, language}` | `{to_name, to_email, subject, body}` |
| POST | `/api/translate` | `{brief, language="es"}` | translated brief (ids, dates, numbers, sources unchanged) |
| POST | `/api/glossary` | `{term, context?, language}` | `{term, definition, why_it_matters}` |

Prompts live in `ai/prompts/*.md` (Person C can edit them without touching code).
Council members are in `backend/services/council_districts.json` — **verify names before demo day**.
