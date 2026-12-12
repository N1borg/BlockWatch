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
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", str(6 * 3600)))
MAX_CARDS = int(os.getenv("MAX_CARDS", "4"))

DATA_DIR = ROOT / "data"
PROMPTS_DIR = ROOT / "ai" / "prompts"
CACHE_DIR = ROOT / "backend" / "cache"
DEMO_FIXTURE = DATA_DIR / "ballard_demo.json"
