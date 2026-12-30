# agents7-ui

A desktop app for [agents7](https://github.com/carlospinto4p/agents7) agents.
Browse them, run them, chat with them and score them against their eval
sets. You can also read back recorded conversations and correct them
turn by turn ([docs/reads.md](docs/reads.md)). A Tauri 2
window with a Svelte page, and a FastAPI backend that the app starts
itself. The same page also runs in a browser.

![The Catalog page, listing the framework's sample agents](docs/screenshots/catalog.png)

![A conversation with the sample persona agent on the Chatter page](docs/screenshots/chatter.png)

![The sentiment classifier scored against its eval set on the Eval page](docs/screenshots/eval.png)

## Which agents it shows

The UI ships no agents. It lists two kinds:

- **Installed agent packages**, found through the `agents7.agents` entry
  point group. Install one into the backend's environment, for example:

  ```bash
  uv pip install --python backend/.venv/bin/python \
      "sentiment-classifier @ git+https://github.com/carlospinto4p/agent-sentiment_classifier@v0.1.1"
  ```

  It must pin the same agents7 tag as `backend/pyproject.toml`. A
  `uv sync` on the backend removes it, so install it again afterwards.
- **Configs in a folder**: `catalog/` by default (git-ignored, empty),
  or the folder `CATALOG_PATH` names. The framework's `samples/` folder
  is a good start. If a config there belongs to a package, install the
  package with `scripts/install_catalog.py`, and again after any
  `uv sync`. Until then, Run and Eval answer with the module they could
  not import.

## The desktop app

Linux, with `uv`, Rust, `pnpm` (through corepack) and
[Tauri's system packages](https://v2.tauri.app/start/prerequisites/):

```bash
corepack pnpm --dir frontend install
scripts/install_desktop_app.sh
```

It adds **agents7** to the applications menu. **Choose agents folder**, at
the bottom of the sidebar, sets the folder it lists agents and reads from.
The app remembers it.

The app runs the Python code of this checkout. After a change in
`backend/`, open the app again; after one in `frontend/`, run the script
again. While developing, `tauri dev` shows each change to the page at once:

```bash
corepack pnpm --dir frontend exec tauri dev
```

How the window and the backend talk is in
[docs/desktop-app.md](docs/desktop-app.md).

## Run in a browser

Needs Ollama, plus `uv` and `pnpm` (through corepack). The defaults use Ollama
on `localhost:11434`, so no configuration is needed to start.

```bash
ollama serve

# backend, on port 8002
cd backend
uv run uvicorn main:app --port 8002 --reload

# frontend, on port 5186, from the repository root
corepack pnpm --dir frontend install
corepack pnpm --dir frontend dev
```

Open <http://localhost:5186>.

To try an unreleased agents7 change, run
`uv pip install -e <agents7 checkout>` in `backend/`. The next `uv sync`
puts the pinned tag back.

## Run with Docker Compose

```bash
docker compose up -d --build      # http://localhost:5185
```

Set `FRONTEND_PORT` in `.env` to use another port. The backend container
reaches Ollama at `host.docker.internal`, so Ollama on the host must
listen on more than `localhost`:

```ini
# sudo systemctl edit ollama
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
```

Then `sudo systemctl restart ollama`. On a machine reachable from
outside, block port 11434 in the firewall.

## Use it on a phone

The agents still run on the computer; the phone only opens the UI.
Below 640px wide the sidebar becomes a menu behind a button in the top
bar.

1. Start the Docker Compose stack, which listens on every network
   address, or the dev server with `corepack pnpm dev --host`.
2. On the phone, open `http://<computer's address>:5185` (5186 for the
   dev server).
3. To keep it as an app, use the browser's *Add to Home screen*. It
   opens in a window of its own only from an HTTPS address, such as one
   from `tailscale serve`; from plain `http://` it may open as a
   browser tab.

The UI has no login, so anyone who can reach the port can run agents.
Keep it on a network you trust, or reach it over a VPN like Tailscale.

## Run the backend on AWS

The backend can also run as an AWS Lambda, for an app that calls it
away from home. The CDK app is in `infra/`; the steps are in
[docs/aws.md](docs/aws.md).

## Configuration

[`.env.example`](.env.example) lists every variable: `OLLAMA_HOST`,
`CORS_ORIGINS`, `API_KEY`, provider keys. Copy it to `.env`. Both the
local backend and the Compose stack read it, and a variable set in the
environment wins over the file.

## Tests

From `backend/`:

```bash
uv run pytest tests/ -v
```

Browser tests, from `frontend/`. They need no backend: every `/api`
call is stubbed.

```bash
corepack pnpm exec playwright install chromium   # once per machine
corepack pnpm run test:e2e
```

The app's Rust code. One test starts the real backend:

```bash
cargo test --manifest-path frontend/src-tauri/Cargo.toml
```

## Logs

The backend writes its warnings to `logs/warnings/` and its errors to
`logs/errors/`, one file per start: under `backend/logs/` when run
locally, `logs/` with Compose. For the frontend, use
`docker compose logs frontend`.

## License

MIT
