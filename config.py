"""Environment-driven configuration. Kept as plain module-level constants
rather than a settings framework -- there's only a handful of values."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "data" / "reading_brief.db"))
SCHEMA_PATH = BASE_DIR / "schema.sql"
PROFILE_PATH = BASE_DIR / "data" / "profile.json"
SEED_PAPERS_PATH = BASE_DIR / "data" / "seed_papers.json"

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

UNPAYWALL_EMAIL = os.environ.get("UNPAYWALL_EMAIL", "")
SEMANTIC_SCHOLAR_API_KEY = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "")
PUBMED_API_KEY = os.environ.get("PUBMED_API_KEY", "")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")

MAX_ITEMS_PER_BRIEF = 5
RECENT_LOOKBACK_DAYS_FOR_DEDUPE = 30
