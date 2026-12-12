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
| POST | `/api/brief` | `{address, neighborhood?, language="en", refresh=false, use_cache?}` | `{neighborhood, cards[]}` (contract) + optional `address, district, council_member, council_email, mode, generated_at` |
| POST | `/api/draft-comment` (alias `/api/draft`) | `{card, address?, neighborhood?, sender_name?, stance?, tone?, language}` | `{to, to_name, to_email, subject, body}` |
| POST | `/api/translate` | `{brief, language="es"}` | translated brief (ids, dates, numbers, sources unchanged) |
| POST | `/api/glossary` | `{term, context?, language}` | `{term, definition, why_it_matters}` |

### Frontend compatibility

The Next.js routes (`frontend/src/app/api/brief` and `frontend/src/app/api/draft`) call this service at `BACKEND_URL`:
- `use_cache: false` is treated as `refresh: true`.
- `/api/draft` is an alias of `/api/draft-comment`. It accepts the frontend's `stance` (`concern|support|question`) and `tone` (`neighbor|concise|detailed`) enums and returns `to`.
- Extra card fields the frontend sends (`category`, `es`, `glossary`, `council_email`) are ignored.
- **Latency:** a cold live brief (Tavily + Claude) can take longer than the frontend's 15 s timeout. Warm the cache first: run one `/api/brief` call before the demo, or use the build script.

### Grounding rules (enforced in code, not only in the prompt)
- A card survives only if at least one of its source URLs came back from Tavily.
- A deadline that isn't `YYYY-MM-DD` becomes `null`.
- `council_member` and the draft recipient always come from `council_districts.json`, never from Claude.
- Translation keeps `id`, `deadline`, `project_number`, `council_member` and `sources` byte-identical.

Prompts live in `ai/prompts/*.md` (Person C can edit them without touching code).
Council members are in `backend/services/council_districts.json` — **verify names before demo day**.
