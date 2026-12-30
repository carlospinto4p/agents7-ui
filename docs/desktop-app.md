# The Desktop App

A Tauri 2 app in `frontend/src-tauri/` that shows the Svelte page of
`frontend/` and runs the backend of `backend/`. It is the only way to open
the page: the browser version was removed in v1.0.0.

## How the window reaches the backend

1. The page's first request asks the app where the backend is (the
   `backend` command in `src/lib.rs`).
2. The app starts `backend/desktop.py` as its child, with a key made for
   that run in `API_KEY`. The child takes a free port on `127.0.0.1` and
   writes it as its first line.
3. The page sends its requests there with the key. `apiFetch` in
   `frontend/src/lib/api.js` adds both, and is the only way the page asks.
4. The backend ends when its input closes, which the system does when the
   app exits or is killed. A call to a model that is still running gets 3
   seconds, then the process ends anyway.

It is HTTP and not a pipe because chat replies arrive in pieces, and an
eval can take minutes while other pages keep asking.

If the backend stops, the next request starts a new one. Open chats are
lost with it: they live in its memory.

## Agents folder

Kept in `~/.config/dev.agents7.ui/settings.json` and given to the backend
as `CATALOG_PATH`. Until one is chosen, the backend's own setting applies
(`.env`, or the `catalog/` folder). Choosing another one restarts the
backend.

Agents that are packages are still installed into `backend/.venv`
(README, "Which agents it shows"). The app starts the backend without a
`uv sync`, and the install script syncs with `--inexact`, so both keep
them.

## Downloads and links

- Downloads open the desktop's save window: the webview has none.
- A link to a website opens in the browser. In the window it would
  replace the app.

## Look at the real window

The app draws with WebKitGTK, not Chromium, so the Playwright tests do not
show how it looks. `scripts/headless_shot.sh` photographs a debug build
off-screen:

```bash
corepack pnpm --dir frontend exec tauri build --debug --no-bundle
PAGE=reads AGENTS_FOLDER=/path/to/agents scripts/headless_shot.sh out.png
```

## The icon

`frontend/public/favicon.svg` is the drawing. The sidebar shows it, and the
app's icons are made from it:

```bash
corepack pnpm --dir frontend exec tauri icon public/favicon.svg
```

That also writes `icons/android/` and `icons/ios/`, which the app does not
use: delete them.
