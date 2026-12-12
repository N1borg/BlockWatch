# BlockWatch: next development steps

Goal: pick a neighborhood and get 3-6 grounded cards (deadline, official project number, action). One click drafts a comment to the right council member or agency, in English or Spanish. The demo runs offline.

## Done (2026-12-12)
- Frontend MVP + team contract (`ai/schemas/card.json`) merged with the official-data backend.
- Tier 1: Open Data land-use permits, SDCI bulletin deadlines, normalized record store, scheduled ingest.
- Official GIS: council districts 2024 + Neighborhood Map Atlas; per-project council member; 5 district corrections.
- Tier 2/3: Sound Transit / King County, Parks / OPCD / Neighborhoods added; PDF extract; locality, freshness and listing filters.
- Claude: inline Spanish + glossary, 8th-grade wording, interests, drafts under 160 words, grounding for dates, numbers and recipients.
- Backend uses Danny's `extract_brief.md` / `draft_comment.md` verbatim, with code-side grounding checks.
- Council roster verified against seattle.gov/council/members (D2 Eddie Lin, D5 Nilu Jenks).

## P0: before the demo
1. **Live Claude run: done 2026-12-12.** Ballard gives 4 grounded cards (Ballard Link DEIS due 2027-02-09; rezone 3044422-LU; 3044533-LU; Shilshole shoreline 3044424-LU), each with Spanish and a glossary. The brief takes ~35 s at `medium` (31 s at `low`); the draft takes ~4 s. Review the cards with Danny against `data/ballard_pipeline_raw.json`.
2. **Fix the fixture's invented project numbers** (Person D): `ST-BLE-DEIS-2026`, `SDOT-BGT-ML-60`, `SDCI-904-MARKET` → official numbers or `""`. Frontend: hide the `#` badge when `project_number` is empty.
3. **Neighborhood dropdown: done.** All 26 neighborhoods plus geocoded addresses. Next: optional interest chips mapped to `interests`.
4. **Always instant: done.** Stale-while-revalidate plus `WARM_INTERVAL_MINUTES=360` (the API refreshes all 26 briefs every 6 h). Previously: **Pre-warm before stage:** `python -m backend.ingest --warm all` (~15 min); then every neighborhood answers in ~0.1 s. Cold neighborhoods work too (~40 s, 90 s timeout, loading hint). Re-warm if the demo is more than 6 h after warming (`CACHE_TTL_SECONDS`).
5. **Run `python -m backend.ingest` before the demo** and schedule it (cron, twice daily).

## P1
6. **Legistar token** from the City Clerk → `LEGISTAR_TOKEN` (anonymous API access is 403). Then council hearings get real dates.
7. **Address → GIS for user input:** geocode a typed address (City geocoder) and place it with `gis.district_at`, so split neighborhoods get the right default member.
8. **More languages in the UI** (vi, zh, so): the backend `/api/translate` already supports them.
9. **Building Permits (76t5-zqzr)** as secondary context ("construction starting") for projects already approved.
10. **Observability:** log per-request latency, tokens, dropped cards and ungrounded fields.

## P2
11. Weekly email/SMS alerts for new notices in a saved neighborhood.
12. Send directly: SDCI comment portal deep link, mailto with draft, calendar files for deadlines.
13. Per-city config (domains, GIS layers, feeds) for other cities.
14. HOA / private documents via user upload (the guide's Tier 2 note).
