import json
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
REPO = BACKEND.parent
UPDATES = REPO / "data" / "fixtures" / "updates"
TRUTH = json.loads((REPO / "data" / "labels" / "updates_truth_SYNTHETIC.json").read_text())
EXPECTED_FLAGS = json.loads((REPO / "data" / "labels" / "expected_flags_SYNTHETIC.json").read_text())


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    from app.config import get_settings

    get_settings.cache_clear()
    from app import db

    db.init_engine(os.environ["DATABASE_URL"])
    yield tmp_path
    from app.llm import set_model_override

    set_model_override(None)
    get_settings.cache_clear()
