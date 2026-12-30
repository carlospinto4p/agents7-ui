"""The backend as the desktop app starts it: a real child process."""

import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).parents[1]
ORIGIN = "tauri://localhost"


def _start(tmp_path: Path, **env: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "desktop.py"],
        cwd=BACKEND,
        env={
            **os.environ,
            "LOGS_DIR": str(tmp_path),
            "CATALOG_PATH": str(tmp_path),
            "CORS_ORIGINS": ORIGIN,
            **env,
        },
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@pytest.fixture
def backend(tmp_path):
    child = _start(tmp_path, API_KEY="test-key")
    port = json.loads(child.stdout.readline())["port"]
    yield child, f"http://127.0.0.1:{port}"
    child.kill()
    child.wait()


def test_desktop_answers_only_with_the_key(backend):
    _, url = backend
    key = {"Authorization": "Bearer test-key"}

    assert httpx.get(f"{url}/api/reads").status_code == 401
    answer = httpx.get(f"{url}/api/reads", headers=key)
    assert answer.json() == {"reads": []}


def test_desktop_lets_the_apps_window_ask(backend):
    _, url = backend
    answer = httpx.options(
        f"{url}/api/reads",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert answer.status_code == 200
    assert answer.headers["access-control-allow-origin"] == ORIGIN


def test_desktop_stops_when_its_input_closes(backend):
    child, url = backend
    httpx.get(f"{url}/api/health").raise_for_status()

    child.stdin.close()

    assert child.wait(timeout=10) == 0


def test_desktop_stops_while_a_request_is_running(tmp_path):
    """A `main` whose only slow route blocks a thread for a minute."""
    (tmp_path / "main.py").write_text(
        "import time\n"
        "from fastapi import FastAPI\n"
        "app = FastAPI()\n"
        "seen = []\n"
        "@app.get('/seen')\n"
        "async def get_seen(): return seen\n"
        "@app.get('/slow')\n"
        "def slow(): seen.append(1); time.sleep(60)\n"
    )
    child = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys; sys.path[:0] = sys.argv[1:];"
            "import desktop; desktop.main()",
            str(tmp_path),
            str(BACKEND),
        ],
        cwd=tmp_path,
        env={**os.environ, "API_KEY": "test-key"},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        url = (
            f"http://127.0.0.1:{json.loads(child.stdout.readline())['port']}"
        )
        with pytest.raises(httpx.ReadTimeout):
            httpx.get(f"{url}/slow", timeout=0.5)
        assert httpx.get(f"{url}/seen").json() == [1]

        child.stdin.close()

        assert child.wait(timeout=15) == 0
    finally:
        child.kill()
        child.wait()


def test_desktop_refuses_to_run_without_a_key(tmp_path):
    child = _start(tmp_path, API_KEY="")
    said, errors = child.communicate(timeout=30)

    assert child.returncode == 1
    assert said == ""
    assert "API_KEY" in errors
