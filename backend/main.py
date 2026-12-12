import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.brief import router as brief_router

load_dotenv()

app = FastAPI(title="BlockWatch API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(brief_router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "mode": "cached" if os.getenv("USE_CACHED_DEMO", "true").lower() == "true" else "live",
    }
