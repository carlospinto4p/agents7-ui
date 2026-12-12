import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

# Redirect file-based logging to a throwaway dir for the whole test
# session. Importing ``main`` runs ``configure_logging()`` as a module
# side effect, which installs WARNING/ERROR file handlers rooted at
# ``$LOGS_DIR/logs`` (or ``<backend>/logs`` when unset). Without this,
# any warning a router test triggers would be persisted into the
# committed ``backend/logs/`` tree and later trip the session-start
# container-log check. Set it at conftest import time, before any test
# module imports ``main``. Tests that exercise ``logging_setup``
# directly override ``LOGS_DIR`` per-test via ``monkeypatch``.
os.environ.setdefault(
    "LOGS_DIR", tempfile.mkdtemp(prefix="agents7ui-test-logs-")
)


def _metrics() -> dict:
    return {
        "tokens": 10,
        "prompt_tokens": 100,
        "cached_prompt_tokens": 90,
        "total_duration": 1.0,
        "cost_cents": 0.01,
        "cached": False,
        "model": "openai_compat::demo-1",
        "retries": 0,
        "retry_duration": 0.0,
    }


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    """A catalog with one agent holding one read of two conversations."""
    import routers.reads as reads_mod
    from agents7.eval.chat_review import (
        Recording,
        TurnRecord,
        save_recording,
    )

    folder = tmp_path / "demo_agent" / "docs" / "reads" / "2026-09-20"
    folder.mkdir(parents=True)
    for name, opener in (("warm", "buenas"), ("cold", "hola")):
        save_recording(
            Recording(
                conversation_id=name,
                agent="demo",
                agent_version="1.2.3",
                recorded="2026-09-20T10:00:00+00:00",
                context={"nick": "Marta_87"},
                facts=("Le gusta llegar el último.",),
                turns=(
                    TurnRecord(0, None, opener, _metrics()),
                    TurnRecord(1, "ya", "vale", _metrics()),
                ),
            ),
            folder / f"{name}.json",
        )
    monkeypatch.setattr(reads_mod, "CATALOG_PATH", tmp_path)
    return tmp_path, folder


@pytest.fixture
def read_path() -> str:
    """The `catalog` fixture's read, relative to the catalog."""
    return "demo_agent/docs/reads/2026-09-20"
