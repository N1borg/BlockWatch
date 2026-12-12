"""Runtime configuration, read once from the environment (.env supported)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
USE_CACHED_DEMO = _flag("USE_CACHED_DEMO")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
CLAUDE_EFFORT = os.getenv("CLAUDE_EFFORT", "medium")  # brief call; "low" is ~10% faster
# >0: the API pre-generates every neighborhood's brief on startup (missing/stale only) and then every N minutes
WARM_INTERVAL_MINUTES = int(os.getenv("WARM_INTERVAL_MINUTES", "0"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", str(6 * 3600)))
MAX_CARDS = int(os.getenv("MAX_CARDS", "4"))
SOCRATA_APP_TOKEN = os.getenv("SOCRATA_APP_TOKEN", "")
INGEST_INTERVAL_MINUTES = int(os.getenv("INGEST_INTERVAL_MINUTES", "0") or 0)

DATA_DIR = ROOT / "data"
PROMPTS_DIR = ROOT / "ai" / "prompts"
CACHE_DIR = ROOT / "backend" / "cache"
DEMO_FIXTURE = DATA_DIR / "ballard_demo.json"
STORE_DIR = CACHE_DIR / "store"      # normalized ingested records (gitignored with backend/cache/)
GIS_DIR = ROOT / "backend" / "gis"   # committed GIS layers (council districts, neighborhoods)
