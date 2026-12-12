# Main Street Radar

> A weekly local intelligence brief for Seattle's independent small businesses, powered by **Claude** + **Tavily**.

Built in 2.5 hours at the **Claude Community Hackathon, Seattle** (December 2026).

---

## The hackathon

**Theme:** *Any local problem, as long as it uses Claude and Tavily.*

Teams picked one of three tracks:

| Track | Focus |
|---|---|
| 1. **City Hall Decoded** | Helping residents deal with local government |
| 2. **Main Street** | Helping local businesses thrive and compete locally |
| 3. **Ready for Anything** | Up-to-date, city-wide info on weather, disasters and emergencies |

**Our track: 2. Main Street**

---

## The problem

Chains have analysts, marketing teams and market data. The owner of an indie café in Fremont has none of that. Every week they miss:

- **Nearby events** that bring foot traffic their way (games, street fairs, markets, concerts)
- **Competitor moves**: a new shop opening three blocks away, a rival's promo
- **Disruptions**: road closures and construction blocking their entrance
- **Free money**: city, county and state grants that close before they hear about them

The information is public, but it's spread across dozens of news sites, event calendars and government pages. Nobody running a shop has time to read all of it.

## The solution

Enter your business type and neighborhood. In under a minute, Main Street Radar gives you a **one-page weekly brief**:

1. **This week's opportunities**: local events with a concrete action for each ("open an hour early Saturday")
2. **Watch out**: competitor openings, closures, construction
3. **Free money & help**: grants and programs you may qualify for, with deadlines
4. **Neighborhood buzz**: what locals are talking about
5. **Ready-to-post social captions** tied to this week's local happenings

Every item links to its source. No invented numbers.

## How it works

```
Business type + neighborhood
        │
        ▼
 Tavily: 4 parallel live searches
 (events · competitors · grants · local news/closures)
        │
        ▼
 Claude: filters, reasons and synthesizes
 a structured, cited, action-oriented brief
        │
        ▼
 Web UI: brief cards + source chips + copy-ready posts
```

- **Tavily** supplies fresh, local, sourced web data (`time_range`, `include_domains` for `seattle.gov`, `kingcounty.gov`, etc.)
- **Claude** (`claude-opus-5-5`, structured JSON output) turns the noisy results into decisions a business owner can act on.

## Tech stack

- Python 3.12+, FastAPI, `uv`
- `anthropic` (official SDK) · `tavily-python`
- Static `index.html` (vanilla JS, no build step)

## Getting started

```bash
cp .env.example .env        # add ANTHROPIC_API_KEY and TAVILY_API_KEY
uv sync
uv run uvicorn main:app --reload
```

Open http://localhost:8000. Add `?demo=1` to load the cached demo brief, which also works offline.

## Demo script (2 min)

1. *"Sam runs an indie coffee shop in Fremont. No marketing team, no time."*
2. Enter **indie coffee shop / Fremont, Seattle** and click **Scan my neighborhood**.
3. Walk through the brief: a weekend event and the action to take, a competitor opening nearby, a grant with a deadline.
4. Click **Copy** on a social post: *"Ready to publish in one click."*
5. Close: *"Live local intelligence for every shop on Main Street."*

## What's next

- Weekly email digest (subscription model)
- Draft grant applications from the business profile
- Multilingual briefs for Seattle's immigrant-owned businesses
- Expand beyond Seattle

## Team

Built by a team of 5 at the Claude Community Hackathon, Seattle.
