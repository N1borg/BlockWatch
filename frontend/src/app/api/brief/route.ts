import { NextRequest, NextResponse } from "next/server";
import { promises as fs } from "node:fs";
import path from "node:path";
import type { BlockWatchBrief } from "@/types/brief";
import { runLiveTavilyAndClaudeBrief } from "@/lib/liveClients";
import { isSnapshotMode, matchNeighborhood, snapshotBrief, snapshotDemo } from "@/lib/snapshot";

async function loadBallardDemo(): Promise<BlockWatchBrief> {
  if (isSnapshotMode()) return snapshotDemo();
  const fixturePath = path.resolve(process.cwd(), "..", "data", "ballard_demo.json");
  const raw = await fs.readFile(fixturePath, "utf-8");
  const parsed = JSON.parse(raw) as BlockWatchBrief;
  return { ...parsed, mode: "cached" };
}

function isBallard(address: string, neighborhood?: string): boolean {
  if (neighborhood) return neighborhood === "ballard";
  return /ballard|98107|98117|nw market/i.test(address);
}

// A live brief can take ~40 s the first time a neighborhood is checked (official data + search + Claude);
// after that the backend serves it from cache in well under a second.
const BACKEND_TIMEOUT_MS = Number(process.env.BACKEND_TIMEOUT_MS || 90000);

export async function POST(req: NextRequest) {
  let address = "";
  let neighborhood: string | undefined;
  let requestedMode: "cached" | "live" | undefined;

  try {
    const body = (await req.json()) as { address?: string; neighborhood?: string; mode?: "cached" | "live" };
    if (body.address) address = body.address;
    if (body.neighborhood) neighborhood = body.neighborhood;
    requestedMode = body.mode;
  } catch {
    // Allow empty POST body to fall back cleanly to Ballard demo
  }
  if (!address && !neighborhood) address = "2205 NW Market St, Seattle, WA 98107";

  // Static hosting (e.g. Vercel free plan): serve the pre-generated briefs, no backend or API keys needed.
  if (isSnapshotMode() && requestedMode !== "cached") {
    const match = matchNeighborhood(neighborhood || address);
    const brief = match && snapshotBrief(match.id, neighborhood ? undefined : address);
    if (brief) return NextResponse.json(brief);
    return NextResponse.json(
      { error: "Couldn't match that to a Seattle neighborhood. Pick your neighborhood from the list, or try a ZIP code." },
      { status: 422 }
    );
  }

  const defaultLive = (process.env.USE_CACHED_DEMO ?? "true").toLowerCase() === "false";
  const shouldTryLive = requestedMode ? requestedMode === "live" : defaultLive;
  const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";

  if (shouldTryLive) {
    // 1. Primary path: FastAPI backend (official data + Tavily + Claude), any Seattle neighborhood
    let backendReachable = false;
    try {
      const res = await fetch(`${backendUrl}/api/brief`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ address: address || undefined, neighborhood, use_cache: false }),
        signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
      });
      backendReachable = true;
      if (res.ok) {
        return NextResponse.json((await res.json()) as BlockWatchBrief); // zero cards is a valid answer
      }
      const err = (await res.json().catch(() => ({}))) as { detail?: string };
      if (res.status === 422 || !isBallard(address, neighborhood)) {
        return NextResponse.json({ error: err.detail || "Couldn't load updates for that area." }, { status: res.status });
      }
    } catch {
      // FastAPI not running (or timed out); try direct Tavily + Claude if keys are present in Next.js env
    }

    // 2. Direct Next.js fallback (address-based) only when the backend is down
    if (!backendReachable) {
      try {
        const directLive = await runLiveTavilyAndClaudeBrief(address || neighborhood || "");
        if (directLive) {
          return NextResponse.json(directLive);
        }
      } catch {
        // Fall through
      }
      if (!isBallard(address, neighborhood)) {
        return NextResponse.json(
          { error: "Live updates are unavailable right now (backend offline or busy). Try again in a minute." },
          { status: 503 }
        );
      }
    }
  }

  // Saved demo: Ballard only, never relabelled as another neighborhood
  return NextResponse.json(await loadBallardDemo());
}

export async function GET() {
  const demo = await loadBallardDemo();
  return NextResponse.json(demo);
}
