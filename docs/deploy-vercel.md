# Deploy BlockWatch for free on Vercel

The public site runs **without the Python backend**. Every neighborhood's brief is generated ahead of time
(official Seattle data + Tavily + Claude) and bundled into the frontend as `frontend/src/data/snapshot.json`.
Vercel's free Hobby plan serves it: no servers, no API keys on Vercel, every neighborhood loads instantly.

| | Local (full backend) | Vercel (snapshot) |
|---|---|---|
| Neighborhood picker (26) | ✅ | ✅ |
| Typed address | geocoded + City GIS | matched by ZIP / neighborhood name / street name |
| Spanish | ✅ | ✅ |
| Comment drafts | Claude (`draft_comment.md`) | free template, or Claude if you add `ANTHROPIC_API_KEY` |
| Freshness | refreshed every 6 h | as of the last snapshot refresh |
| Cost to host | your machine | $0 (Claude/Tavily only when you refresh) |

## 1. Refresh the snapshot (on your machine)

```bash
cd Hackathon-Claude-Seattle
.venv/bin/python -m backend.ingest --warm all --only-stale   # generates only missing/stale briefs
.venv/bin/python -m backend.scripts.export_snapshot          # writes frontend/src/data/snapshot.json
git add frontend/src/data/snapshot.json && git commit -m "Refresh snapshot" && git push
```
`export_snapshot` refuses to write a snapshot with a missing neighborhood. `--only-stale` skips briefs under 6 h old.

## 2. Create the Vercel project

1. Sign in at **vercel.com** with GitHub (Hobby plan: free, for non-commercial use).
2. **Add New… → Project → Import** `N1borg/BlockWatch`.
   The repo belongs to N1borg: either the owner imports it, or the owner grants the Vercel GitHub app access, or you fork it and import your fork.
3. In **Configure Project**:
   - **Root Directory:** `frontend` (click *Edit* and choose the folder).
   - **Framework Preset:** Next.js (detected automatically). Leave build/output settings as they are.
   - **Environment Variables:** `DATA_SOURCE` = `snapshot`.
     Optional; Vercel uses the snapshot automatically when `BACKEND_URL` is not set.
     Do **not** add `ANTHROPIC_API_KEY` or `TAVILY_API_KEY` unless you want Claude-written drafts (see step 5).
4. Click **Deploy**. About 1 minute later you get `https://<project>.vercel.app`.

**If the build ends with `No Output Directory named "public" found`:** the project's Framework Preset is "Other".
`frontend/vercel.json` sets `"framework": "nextjs"`. Also, in **Settings → Build and Deployment**, set Framework Preset
to **Next.js** and turn off any Output Directory override, then redeploy.

## 3. Check the live site

- The page opens on Ballard's cards.
- The dropdown lists 26 neighborhoods, and each loads instantly.
- Typing `98118` shows Columbia City; typing `Portland, OR` shows the "pick your neighborhood" message.
- The EN/ES toggle works, and **Write comment** shows a draft instantly.
- **Options → Data source → Saved Ballard demo** still shows the hand-made demo.

Every push to `main` redeploys automatically. Pull requests get preview URLs.

## 4. Keep it fresh (optional)

`.github/workflows/refresh-briefs.yml` regenerates all briefs on GitHub's servers and commits the snapshot.
Vercel then redeploys.

1. GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:
   add `ANTHROPIC_API_KEY` and `TAVILY_API_KEY`. Repo admin rights are needed.
2. **Actions → Refresh neighborhood briefs → Run workflow**. It takes ~20 minutes.
3. To run it automatically, uncomment the `schedule:` block (Mon + Thu, when SDCI publishes its bulletin).

Each run costs ~26 Claude calls (≈ $5 at Opus 5.5 prices) plus ~130 Tavily searches. Tavily's free plan covers
1,000 per month, about 7 runs. GitHub Actions minutes are free for public repos.

## 5. Claude-written drafts on Vercel (optional, costs money)

Add `ANTHROPIC_API_KEY` in Vercel → Project → Settings → Environment Variables and redeploy.
Drafts then use Claude (about a cent each) instead of the template.
The URL is public, so anyone can trigger these calls. Set a monthly spend limit in the Claude Console.

## Security checklist

- Keys pasted into chat or shared anywhere should be **rotated** before going public.
- Never commit `.env`. The snapshot contains only public city data and generated text: `export_snapshot` reads no keys.
- `frontend/src/data/snapshot.json` is public once deployed. It holds the same data the site shows.
