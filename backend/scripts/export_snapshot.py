"""Export the pre-generated briefs as one static file the frontend bundles (free Vercel hosting, no backend).

    python -m backend.ingest --warm all --only-stale     # make sure every brief exists (Claude calls)
    python -m backend.scripts.export_snapshot            # -> frontend/src/data/snapshot.json

The snapshot holds, per neighborhood, the same JSON /api/brief returns, plus the picker list (names, ZIPs,
sub-neighborhoods, streets for simple address matching) and the saved Ballard demo.
Fails if a neighborhood has no generated brief, unless --allow-missing.
"""
import argparse
import json
import sys
from datetime import datetime, timezone

from backend.cache import store
from backend.config import DEMO_FIXTURE, ROOT
from backend.models import Brief, BriefRequest
from backend.routes.api import _brief_key, _with_meta
from backend.services import geo, neighborhoods

OUT = ROOT / "frontend" / "src" / "data" / "snapshot.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-missing", action="store_true")
    args = ap.parse_args()

    picker, briefs, missing, oldest = [], {}, [], None
    for p in neighborhoods.all_profiles():
        loc = geo.resolve(None, p["id"])
        req = BriefRequest(neighborhood=p["id"])
        picker.append({
            "id": p["id"], "name": p["name"], "district": loc.district,
            "council_member": loc.council_member, "council_email": loc.council_email,
            "zips": p.get("zips", []),
            "names": [p["name"], *p.get("sub_neighborhoods", [])],
            "streets": p.get("streets", []),
        })
        hit = store.get_with_age("brief", _brief_key(loc, req, "en"))
        if not hit or not hit[0]:
            missing.append(p["id"])
            continue
        value, age = hit

        resp = _with_meta(Brief(**value), req, "live").model_dump()
        resp["generated_at"] = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() - age, timezone.utc) \
            .isoformat(timespec="seconds")
        briefs[p["id"]] = resp
        oldest = max(oldest or 0, age)

    if missing and not args.allow_missing:
        sys.exit(f"No generated brief for: {', '.join(missing)}. Run: python -m backend.ingest --warm all --only-stale")

    snapshot = {
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "neighborhoods": picker,
        "briefs": briefs,
        "demo": json.loads(DEMO_FIXTURE.read_text()),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n")
    cards = sum(len(b["cards"]) for b in briefs.values())
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(briefs)} neighborhoods, {cards} cards, "
          f"oldest brief {round((oldest or 0) / 3600, 1)} h, {OUT.stat().st_size // 1024} KB"
          + (f"; missing: {missing}" if missing else ""))


if __name__ == "__main__":
    main()
