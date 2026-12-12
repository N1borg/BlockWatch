import { promises as fs } from "node:fs";
import path from "node:path";
import type { BlockWatchBrief } from "@/types/brief";
import { BlockWatchApp } from "@/components/BlockWatchApp";
import { isSnapshotMode, snapshotBrief, snapshotDemo } from "@/lib/snapshot";

// Render per request so the page always starts from live data (not a build-time snapshot).
export const dynamic = "force-dynamic";

const DEFAULT_NEIGHBORHOOD = "ballard";

async function loadDemo(): Promise<BlockWatchBrief> {
  if (isSnapshotMode()) return snapshotDemo();
  const fixturePath = path.resolve(process.cwd(), "..", "data", "ballard_demo.json");
  return JSON.parse(await fs.readFile(fixturePath, "utf-8")) as BlockWatchBrief;
}

// Live by default: a pre-generated brief comes back in ~0.1 s. If the backend is busy or down,
// show the saved demo as a placeholder and let the client fetch the live brief after load.
async function getInitialBrief(): Promise<{ brief: BlockWatchBrief; needsLiveFetch: boolean }> {
  if (isSnapshotMode()) {
    const brief = snapshotBrief(DEFAULT_NEIGHBORHOOD);
    if (brief) return { brief, needsLiveFetch: false };
  }
  const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backendUrl}/api/brief`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ neighborhood: DEFAULT_NEIGHBORHOOD, use_cache: false }),
      signal: AbortSignal.timeout(5000),
      cache: "no-store",
    });
    if (res.ok) {
      const brief = (await res.json()) as BlockWatchBrief;
      if (brief.mode === "live") return { brief, needsLiveFetch: false };
    }
  } catch {
    // backend busy or offline
  }
  return { brief: { ...(await loadDemo()), mode: "live" }, needsLiveFetch: true };
}

export default async function HomePage() {
  const { brief, needsLiveFetch } = await getInitialBrief();
  return <BlockWatchApp initialBrief={brief} loadLiveOnMount={needsLiveFetch} />;
}
