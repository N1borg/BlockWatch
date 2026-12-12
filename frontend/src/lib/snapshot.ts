// Static snapshot of pre-generated briefs (backend/scripts/export_snapshot.py).
// Used when the app is hosted without the Python backend, e.g. on Vercel's free plan.
import snapshot from "@/data/snapshot.json";
import type { BlockWatchBrief } from "@/types/brief";

type SnapshotNeighborhood = {
  id: string;
  name: string;
  district: string | null;
  council_member: string;
  council_email: string;
  zips: string[];
  names: string[];
  streets: string[];
};

const neighborhoods = snapshot.neighborhoods as SnapshotNeighborhood[];
const briefs = snapshot.briefs as unknown as Record<string, BlockWatchBrief>;

/** Snapshot mode: DATA_SOURCE=snapshot, or on Vercel when no BACKEND_URL is configured. */
export function isSnapshotMode(): boolean {
  const source = (process.env.DATA_SOURCE || "").toLowerCase();
  if (source === "snapshot") return true;
  if (source === "backend") return false;
  return Boolean(process.env.VERCEL) && !process.env.BACKEND_URL;
}

export function snapshotNeighborhoods(): { id: string; name: string }[] {
  return neighborhoods.map(({ id, name }) => ({ id, name }));
}

export function snapshotDemo(): BlockWatchBrief {
  return { ...(snapshot.demo as unknown as BlockWatchBrief), mode: "cached" };
}

export function snapshotExportedAt(): string {
  return snapshot.exported_at;
}

function norm(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
}

/** Neighborhood for an id, a name, a ZIP, or a street address (names > streets > ZIPs). */
export function matchNeighborhood(input: string): SnapshotNeighborhood | undefined {
  const byId = neighborhoods.find((n) => n.id === input);
  if (byId) return byId;
  const text = ` ${norm(input)} `;
  let best: SnapshotNeighborhood | undefined;
  let bestScore = 0;
  for (const n of neighborhoods) {
    let score = 0;
    for (const name of n.names) if (name.length > 3 && text.includes(` ${norm(name)} `)) score += 3;
    for (const street of n.streets) if (text.includes(` ${norm(street)} `)) score += 2;
    for (const zip of n.zips) if (text.includes(` ${zip} `)) score += 1;
    if (score > bestScore) {
      best = n;
      bestScore = score;
    }
  }
  return best;
}

export function snapshotBrief(neighborhoodId: string, address?: string): BlockWatchBrief | undefined {
  const brief = briefs[neighborhoodId];
  return brief ? { ...brief, address: address || brief.address, mode: "live" } : undefined;
}
