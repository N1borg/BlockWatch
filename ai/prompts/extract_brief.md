# Extract Civic Brief Prompt (Person C)

System prompt for Claude structured JSON extraction from Tavily search results.

## Input
- `address`: user address (e.g., `"2205 NW Market St, Seattle, WA 98107"`)
- `neighborhood`: resolved neighborhood (e.g., `"Ballard"`)
- `council_member`: mapped Seattle City Council member (e.g., `"District 6 — Dan Strauss"`)
- `tavily_results`: array of `{ title, url, content, published_date }`

## Output Contract
Must strictly validate against `ai/schemas/card.json` (`neighborhood` + `cards[]` with `id`, `title`, `whats_happening`, `why_it_matters`, `deadline`, `how_to_act`, `council_member`, `project_number`, `sources`).

## Rules
1. Only cite URLs present in `tavily_results`. Never invent project numbers or dates.
2. Keep `whats_happening` to 2 plain sentences (8th-grade reading level, no bureaucracy jargon without explanation).
3. Keep `why_it_matters` concrete to someone living within 10 blocks.
4. Return exactly 4 high-signal cards sorted by soonest `deadline`.
5. Populate `es` translations for `title`, `category`, `whats_happening`, `why_it_matters`, and `how_to_act`.
