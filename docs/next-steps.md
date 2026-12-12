# BlockWatch: next development steps

Goal (from `INSTRUCTION.md`): **a Ballard address yields 4 grounded cards. One click drafts a comment to the right council member that cites the project number. The brief and comment switch to Spanish. The demo runs twice in under 2 minutes with no live-network dependency.** Everything below is ordered by how much it moves that goal.

## Done since the first version
- Neighborhood picker backend: 25 profiles, `GET /api/neighborhoods`, profile-driven queries.
- Official SDCI data replaces web search for permits: Open Data permits + bulletin deadlines (fixes "only generic SDCI pages" and "no dates").
- Freshness filter, stricter local filter (menus, citywide plans, listing pages), deadline grounding.
- Council D5 corrected to Nilu Jenks (sworn in 2026-12-01).

## P0: before demo freeze (Hours 2–3)
0. **Frontend:** swap the address box for a dropdown fed by `GET /api/neighborhoods`, and send `{neighborhood: id}` to `/api/brief`.

1. **Run the live pipeline once with real keys** (B + D)
   - Put `TAVILY_API_KEY` and `ANTHROPIC_API_KEY` in `.env`, then run `python -m backend.scripts.build_demo_fixture "<NW Market St address>"`.
   - This replaces the placeholder `data/ballard_demo.json` (whose project number is `3035xxx` and whose links are general city pages) with real cards, and writes `ballard_demo.es.json`.
   - Hand-check every card against its source. The demo card must have the real SDCI project number and deadline.
2. **Verify the council roster** (D): `backend/services/council_districts.json` (backend) and `SEATTLE_DISTRICTS` in `frontend/src/lib/liveClients.ts` (frontend). The district → member mapping is the "correct council member" demo claim.
3. **Close the contract gap between frontend and backend** (all four, one decision)
   - The frontend's `CivicCard` expects `deadline` and `project_number` as non-null strings. The contract allows `null`, so the UI must handle `null`: show "No deadline" and hide the project chip.
   - The frontend reads Spanish from `card.es` and terms from `card.glossary`. The backend instead returns a fully translated brief (`language: "es"` or `/api/translate`). Pick one:
     - **(a) Recommended:** add optional `category`, `glossary[]` and `es{}` to `card.json`, and have the Claude card prompt emit them in the same call. This is one round trip and makes the toggle instant.
     - **(b)** Have the frontend call `/api/brief` with `language: "es"`.
4. **Use a single live path.** `frontend/src/lib/liveClients.ts` duplicates the Tavily and Claude calls with raw `fetch` (`claude-sonnet-4-5`, no structured output, no grounding check). Keep it only as a last-resort fallback, or delete it, so every live card goes through the backend's grounding checks.
5. **Latency vs the 15 s frontend timeout.** A cold Tavily + Claude brief can exceed it. Either:
   - pre-warm the backend cache for the demo address (one `/api/brief` call before going on stage), or
   - raise the frontend timeout for `/api/brief` to about 60 s and show a "scanning City Hall…" state.
6. **Rehearse in fixture mode** (`USE_CACHED_DEMO=true`, network off) twice, timed, per the Definition of Done.

## P1: right after the hackathon

7. ~~Real permit data~~ (done via Open Data + SDCI bulletin). Remaining: bulletins are only kept from the day we start fetching; run the fetch on a schedule (twice a week) so 14-day comment windows are never missed.
   *Original note:* **Real permit data instead of search snippets.** Query Seattle Open Data (SDCI building and land-use permits, Socrata API) by distance from the geocoded address to get exact project numbers, addresses and comment-period dates. Use Tavily `extract` on the matching notice pages, and Claude for the plain-language layer. This fixes the weakest link: deadlines found in snippets.
8. **Real geocoding.** Replace the keyword/zip lookup with the City of Seattle geocoder plus the council-district GIS layer, so addresses on a district border are assigned correctly.
9. **Glossary UI.** Wire "Explain like I'm new here" to `/api/glossary`, which already exists and caches each term for 30 days.
10. **Tests + CI.** Add pytest for `geo.resolve`, `_clean_cards` grounding, the fallbacks and the route contracts (the mocked-Claude harness pattern is already proven). Add `next build` + lint for the frontend, run both on PRs into `dev`.
11. **Observability.** Log Tavily and Claude latency, token usage and dropped (ungrounded) cards per request, to tune prompts against real failures.

## P2: product direction

12. **Alerts.** Let residents subscribe to their address for a weekly email/SMS digest when a new notice lands within a radius. This is the retention loop, since comment windows are short.
13. **More languages.** Seattle's top languages after Spanish are Chinese, Vietnamese, Somali, Korean, Tagalog and Amharic. The backend's `LANGUAGES` map already supports them. Add UI strings and have native speakers review the comment templates.
14. **Send, not just draft.** Add a `mailto:` link or SDCI comment-portal deep link with the draft pre-filled, plus "add to calendar" for meetings and deadlines.
15. **Other cities.** Move the Seattle-specific pieces (domains, district table, permit API) into a per-city config, to reuse for Tacoma, Bellevue and Portland.
16. **Accessibility and trust.** WCAG pass on the UI. Show a "last checked" timestamp and source quality on every card. Add a "report an error" link.
