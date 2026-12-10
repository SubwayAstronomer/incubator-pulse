"""Runtime settings."""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database_url: str
    llm_model: str
    redis_url: str
    mentors_path: Path
    rules_path: Path
    updates_dir: Path
    cors_origins: tuple


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./pulse.db"),
        llm_model=os.getenv("LLM_MODEL", "google:gemini-3.8-flash"),
        redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        mentors_path=Path(os.getenv("MENTORS_PATH", str(REPO_ROOT / "data" / "mentors.yaml"))),
        rules_path=Path(os.getenv("FLAG_RULES_PATH", str(REPO_ROOT / "data" / "flag_rules.yaml"))),
        updates_dir=Path(os.getenv("UPDATES_DIR", str(REPO_ROOT / "data" / "fixtures" / "updates"))),
        cors_origins=tuple(os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")),
    )
