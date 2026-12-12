import { NextResponse } from "next/server";
import { promises as fs } from "node:fs";
import path from "node:path";
import { isSnapshotMode, snapshotNeighborhoods } from "@/lib/snapshot";

type Option = { id: string; name: string };

// Neighborhood list for the picker: from the FastAPI backend, else straight from its profile file.
export async function GET() {
  if (isSnapshotMode()) return NextResponse.json(snapshotNeighborhoods());
  const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";
  try {
    const res = await fetch(`${backendUrl}/api/neighborhoods`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) {
      const list = (await res.json()) as Option[];
      return NextResponse.json(list.map(({ id, name }) => ({ id, name })));
    }
  } catch {
    // backend not running
  }
  try {
    const file = path.resolve(process.cwd(), "..", "backend", "services", "neighborhoods.json");
    const raw = JSON.parse(await fs.readFile(file, "utf-8"));
    const items: Option[] = Array.isArray(raw) ? raw : raw.neighborhoods ?? Object.values(raw);
    return NextResponse.json(items.map(({ id, name }) => ({ id, name })));
  } catch {
    return NextResponse.json([]);
  }
}
