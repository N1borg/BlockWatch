"""Run the live pipeline for the demo address and write data/ballard_demo*.json.

    python -m backend.scripts.build_demo_fixture "5300 Ballard Ave NW, Seattle, WA 98107"
"""
import asyncio
import json
import sys

from backend.config import DATA_DIR
from backend.services import claude, geo, search


async def main(address: str):
    loc = geo.resolve(address)
    print(f"Resolved: {loc}")
    results = await search.search_neighborhood(loc, use_cache=False)
    print(f"Tavily: {len(results)} results")
    brief = await claude.build_cards(loc, results)
    es = await claude.translate_brief(brief, "es")
    (DATA_DIR / "ballard_demo.json").write_text(json.dumps(brief.model_dump(), indent=2, ensure_ascii=False))
    (DATA_DIR / "ballard_demo.es.json").write_text(json.dumps(es.model_dump(), indent=2, ensure_ascii=False))
    print(f"Wrote {len(brief.cards)} cards to data/ballard_demo.json (+ .es.json)")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "5300 Ballard Ave NW, Seattle, WA 98107"))
