"""BlockWatch API.

Run either way:
    uvicorn backend.main:app --reload                 # from the repo root
    cd backend && uv run uvicorn main:app --reload    # from backend/ (README)
"""
import asyncio
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # allow `uvicorn main:app` from inside backend/
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from backend import config  # noqa: E402
from backend.routes.api import router  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("blockwatch")

app = FastAPI(title="BlockWatch API", version="0.2.0",
              description="City Hall, decoded for your neighborhood. Official Seattle data + Tavily + Claude.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "cached" if config.USE_CACHED_DEMO else "live"}


@app.on_event("startup")
async def _schedule_ingest() -> None:
    """Optional in-process schedule (INGEST_INTERVAL_MINUTES>0). Cron + `python -m backend.ingest` also works."""
    if config.USE_CACHED_DEMO or config.INGEST_INTERVAL_MINUTES <= 0:
        return
    from backend import ingest

    async def loop():
        while True:
            try:
                await ingest.run_all()
            except Exception as exc:  # never crash the API over a feed
                log.warning("scheduled ingest failed: %s", exc)
            await asyncio.sleep(config.INGEST_INTERVAL_MINUTES * 60)

    asyncio.ensure_future(loop())
