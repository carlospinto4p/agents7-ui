
## Changelog - agents7 UI


### v1.1.0 - 30th December 2026

- Added the Phone page: a QR code that connects the Android app to the backend
  on AWS. `routers/phone.py` reads the address and the API key with this
  computer's AWS credentials. Only the desktop app serves it.
- `boto3` is now a dependency of the backend, in place of the `aws` extra, and
  `segno` draws the code.


### v1.0.1 - 30th December 2026

- New icon, chosen by the owner: a curved 7 of separate pieces, with an
  orange dot at its foot. `frontend/public/favicon.svg` is the drawing, and
  the app's icons and the sidebar use it.


### v1.0.0 - 30th December 2026

- Removed the browser version. The desktop app replaces it:
  - `Dockerfile.frontend`, `nginx.conf` and the `frontend` service of
    `docker-compose.yml`, with port 5185 and `FRONTEND_PORT`.
  - The files that let a phone add the page to its home screen.
  - The page's proxy to a backend on port 8002.
- `docker-compose.yml` now runs the backend alone, on port 5191, for the
  Android app.
- `backend/main.py`: no web page may call the backend unless
  `CORS_ORIGINS` names it. The desktop app sets its own.
- `frontend/src/lib/`: `apiFetch()` and `downloadText()` ask only the app.
- Browser tests stand in for the app in every spec, and
  `e2e/phone.spec.js` is now `e2e/narrow-window.spec.js`.


### v0.55.0 - 30th December 2026

- Added a desktop app, with the same pages as the browser version
  (`docs/desktop-app.md`):
  - `frontend/src-tauri/`: a Tauri 2 window. It starts the backend itself,
    on a free local port with a key made for each run, and the backend
    ends with it.
  - `backend/desktop.py`: the backend as the app runs it.
  - `frontend/src/lib/api.js`: `apiFetch()`, which every page now uses to
    reach the backend, in the app and in a browser.
  - `frontend/src/components/AgentsFolder.svelte`: a button in the app's
    sidebar that chooses the agents folder and remembers it.
  - `scripts/install_desktop_app.sh`: builds the app and adds it to the
    applications menu.
  - `scripts/headless_shot.sh`: photographs the real window off-screen.
- In the app, downloads open a save window, and links to websites open in
  the browser.
- Added `cargo fmt`, `cargo clippy` and `cargo test` pre-commit checks.
- The page declares itself dark, so the app does not draw dropdowns white.
- `frontend/vite.config.js`: the dev server stops when port 5186 is taken,
  instead of using another one.


### v0.54.12 - 29th December 2026

- Added a `prettier` pre-commit check. It formats the frontend files a
  commit changes. When it changes one, the commit stops so the result can
  be staged. `corepack pnpm -C frontend run format` formats every file.
- Formatted all the frontend code, in the style most of it already had.


### v0.54.11 - 29th December 2026

- Added an `oxlint` pre-commit check. A commit is refused when it
  finds code that is likely wrong in the frontend files it changes.
  `corepack pnpm -C frontend run lint` checks every file.


### v0.54.10 - 29th December 2026

- Added a `svelte-check` pre-commit check. A commit that changes the
  frontend is refused when its types have errors. It needs
  `corepack pnpm -C frontend install` once per checkout.
- Annotated the frontend's variables that start empty and are filled
  from the API, so that the check passes. The pages work as before.


### v0.54.9 - 28th December 2026

- Rotated changelog: archived 3 entries to `changelog/2026.md`.


### v0.54.8 - 26th December 2026

- Removed the `warn-unstaged-claude` pre-commit check and its script. It never
  stopped a commit: pre-commit sets unstaged edits aside before it runs any
  hook.
- Updated the changelog scripts in `.pre-commit-scripts/` and `scripts/`: they
  also read a Godot project's version, and skip crates copied into
  `src-tauri/vendor/`.


### v0.54.7 - 25th December 2026

- `.claude/rules/versioning.md`: breaking changes are collected for the
  next major version, which the maintainer decides when to make. One that
  touches nothing released yet takes a minor version.


### v0.54.6 - 16th December 2026

- Rotated changelog: archived 2 entries to `changelog/2026.md`.


### v0.54.5 - 13th December 2026

- Updated the changelog pre-commit guards:
  - `.pre-commit-scripts/check_changelog_headers.sh`: deleting one copy
    of a version entry that appears twice in the staged changelogs no
    longer counts as overwriting it.
  - `.pre-commit-scripts/check_version_changelog.sh`: also checks a
    version bump in the root `CMakeLists.txt`.
  - `scripts/changelog-add.sh`: updated to the current version.


### v0.54.4 - 13th December 2026

- Rotated changelog: archived 12 entries to `changelog/2026.md`.


### v0.54.3 - 12th December 2026

- Fixed `.claude/rules/committing.md`, which named files this repo does
  not have:
  - the test step runs the backend, infra and frontend commands from
    `CLAUDE.md`, not `tests/unit`;
  - the lock step names `backend/uv.lock` and no longer points at a
    missing `check_lock_version.py` script;
  - two git habits no longer explain themselves by a hook outside this
    repository.
- Fixed `.claude/rules/versioning.md`: the version is in
  `backend/pyproject.toml`.


### v0.54.2 - 12th December 2026

- Deployed the backend to AWS, image 0.54.1:
  - `infra/backend_stack.py`: the note on the missing `kms:Decrypt`
    grant now says the first deploy checked it.
  - `docs/aws.md` and `scripts/build_lambda_image.sh`: an agent can be
    given as a pushed commit, since galanto has no tag after v0.6.6.


### v0.54.1 - 12th December 2026

- Updated `.claude/rules/committing.md`: removed "Merge Into `main`
  After Every Prompt" and its step in the post-change workflow, so work
  is committed straight to `main` again (owner, 12th December 2026).


### v0.54.0 - 12th December 2026

- Added `infra/`, a CDK app with efaws, for eu-west-2:
  - `image_repository_stack.py`: the `agents7-ui-backend` ECR repository,
    with Lambda allowed to pull from it.
  - `backend_stack.py`: the Lambda and its streaming URL, its role and log
    group, the `agents7-ui-chat-sessions` table and the `agents7-ui-data`
    bucket.
  - `tests/test_stacks.py`: 10 tests on the synthesized templates.
  - `uv.lock` holds `aws-cdk-lib` at 2.273.0, the newest the installed
    `cdk` command reads.
- Added `docs/aws.md`: what runs where, and the deploy steps.
- Updated `README.md`: a section pointing to it.
- Updated `CLAUDE.md`: the CDK app's install and test commands.
- Updated `.env.example`: `PARAMETER_PATH` example matches the stack.
- Updated `.gitignore`: `infra/cdk.out/`.


### v0.53.0 - 12th December 2026

- Added `Dockerfile.lambda`: the backend as an AWS Lambda image.
  - Runs uvicorn behind the Lambda Web Adapter 1.0.0, response streaming on.
  - Holds galanto and nicks_tagger on the import path, not installed, so
    each is listed once.
  - Writes its log files to /tmp; CloudWatch keeps the console output.
- Added `scripts/build_lambda_image.sh`: exports each agent's release tag
  with `git archive` and builds a single-platform amd64 image.


### v0.52.0 - 12th December 2026

- Added `backend/cloud_setup.py`, run on import before the routers:
  - `load_parameters()`: with `PARAMETER_PATH` set, Parameter Store values
    become environment variables named by their last segment.
  - `prepare_catalog()`: with `DATA_BUCKET` set, the catalog is copied to
    `/tmp/catalog` and the bucket's `catalog/` objects are laid over it.
  - `upload_changed()`: puts back the catalog files a route just wrote,
    leaving SQLite stores on the worker.
- Updated the routes that write into the catalog to call `upload_changed()`:
  - `backend/routers/reads.py`: saving feedback.
  - `backend/routers/chat.py`: saving a read, remembering facts.
- Updated `backend/main.py`: imports `cloud_setup` before the routers.
- Updated `.env.example`: `DATA_BUCKET`, `PARAMETER_PATH`.
- Added `backend/tests/test_cloud_setup.py`: 9 tests.


### v0.51.0 - 12th December 2026

- Added `backend/sessions.py`: where chat sessions live between requests.
  - `MemorySessions`: the live chatter in this process, as before.
  - `DynamoSessions`: a DynamoDB item per session, the chatter rebuilt on
    every request with its history passed through `from_yaml`'s
    overrides. Chosen when `CHAT_SESSIONS_TABLE` is set, for AWS Lambda.
- Updated `backend/routers/chat.py`:
  - `_build_chatter()`: builds a session's chatter from what it was
    started with; `start_chat` and the DynamoDB store share it.
  - `_Transcript.to_dict()` / `from_dict()`, so a transcript can be stored.
- Updated `backend/pyproject.toml`:
  - agents7 v9.28.0, for `from_yaml` overrides.
  - An `aws` extra with boto3, and moto for the tests.
- Updated `Dockerfile.backend`: agents7 v9.28.0.
- Updated `.env.example`: `CHAT_SESSIONS_TABLE`.
- Added `backend/tests/test_sessions.py`: 10 tests.
- Updated `backend/tests/test_security.py`: the rate-limit and expiry
  tests use the new store.


### v0.50.6 - 11th December 2026

- Updated `frontend/src/pages/Runner.svelte`: only the inputs keep the 700px width limit. The agent description, the output card and the steps list fill the page column, so on a wide window the description no longer wraps at 700px.
- Added `frontend/e2e/runner-width.spec.js`: 2 tests at a 1920px window.


### v0.50.5 - 11th December 2026

- Fixed `frontend/src/App.svelte`: a failed `/api/info` (an error response or a network error) is logged with `console.warn` instead of being swallowed, so the console says why the sidebar shows no version.
- Added `frontend/e2e/info-warning.spec.js`: 3 tests.


### v0.50.4 - 10th December 2026

- Fixed `frontend/src/pages/Reads.svelte`: the read picker shows the agent name alone when a read has no version (a sample), instead of `david vunknown`.
- Updated the framework pin to v9.27.3 (`backend/pyproject.toml`, `Dockerfile.backend`), which does the same for the Agent row of a read's Run block.
- Removed em dashes from on-screen text:
  - `frontend/src/`: the Chatter, Eval, Engine, Runner, Catalog and Reads pages, and `ChatPanel.svelte`.
  - `backend/routers/`: the unknown `agent_type` error in `run.py` and the existing-recording error in `chat.py`.


### v0.50.3 - 10th December 2026

- Fixed `frontend/src/pages/Runner.svelte`: under 640px the answer header puts the label on its own row, with the badge, timing and buttons on one row below it, instead of squeezing them onto three lines.
- Added `frontend/e2e/tool-agent-run.spec.js`: a phone-width test of that header.


### v0.50.2 - 25th November 2026

- Rotated changelog: archived 3 entries to `changelog/2026.md`.


### v0.50.1 - 23rd November 2026

- Updated `.claude/rules/committing.md`: "Merge Into `main` After Every
  Prompt": every prompt that changes the repository ends with its branch
  merged into `main` through a merge-commit pull request, in every session
  (local, web or the phone) and in all of the owner's repositories.
  Added as a step of the post-change workflow too.


### v0.50.0 - 23rd November 2026

- The UI now works on a phone:
  - `frontend/src/components/Sidebar.svelte`: below 640px a top bar
    shows the page name, the Ollama status and a menu button, and the
    sidebar opens as a drawer over the page (closed by picking a page,
    the backdrop or Escape). It replaces the icon rail from v0.45.0.
  - `frontend/src/App.svelte`, `frontend/src/app.css`: the layout
    stacks under the top bar, uses the visible screen height (`dvh`),
    and keeps clear of the notch and home bar.
  - `frontend/src/app.css`: a table wider than the screen scrolls
    sideways on its own instead of widening the page.
  - `frontend/src/pages/Chatter.svelte`: the selects fit the screen
    (they pushed the page to 626px), and the chat gets a screen of its
    own below the agent's details instead of being squashed.
- Added home-screen install: `frontend/public/manifest.webmanifest`,
  app icons (`icon.svg`, `icon-192.png`, `icon-512.png`,
  `apple-touch-icon.png`) and the matching tags in `index.html`.
- Browser tests:
  - Added `frontend/e2e/phone.spec.js`: 13 tests at 390px, covering the
    drawer, every page's width, a wide table and the manifest.
  - Updated `frontend/e2e/sidebar.spec.js`: the icon rail tests now
    test the drawer, plus a test that a wide window has no top bar.
- Updated `README.md`: "Use it on a phone".


### v0.49.7 - 10th November 2026

- Rotated changelog: archived 11 entries to `changelog/2026.md`.


### v0.49.6 - 8th November 2026

- Updated `.claude/rules/00-rule-index.md`: regenerated, it now lists
  `metrics-completeness`.


### v0.49.5 - 7th November 2026

- `backend/uv.lock`: framework tag `v9.25.9` re-resolved to commit
  `bb03025`. The framework's history was rewritten and its repository
  recreated, so the tag names a new commit; the code under it only
  changed in docstrings, tests and the guard prompt's examples.


### v0.49.4 - 7th November 2026

- Fixed `backend/routers/chat.py` `save_as_read`: for an agent found
  only as an installed package (outside `CATALOG_PATH`), the read was
  written into the installed package and then answered with a server
  error. It is now refused before anything is written, with a message
  saying to point `CATALOG_PATH` at the agent's checkout.
- `backend/tests/test_chat_save_read.py`: regression test for it.
- `docs/reads.md`: says which agents can be saved.


### v0.49.3 - 7th November 2026

- `README.md`: three screenshots, in `docs/screenshots/`: the Catalog,
  a Chatter conversation and an Eval run. Taken with the framework's
  public samples and the public sentiment classifier, with real model
  calls on Ollama.
- `backlog.md`: two display issues seen while taking them.


### v0.49.2 - 7th November 2026

- `README.md` is a short overview (104 lines, was 211): what the UI does,
  which agents it shows, running it locally and with Compose,
  configuration, tests and logs.
- Added `docs/reads.md`: the Reads page in detail, moved from the README.
- `.claude/rules/committing.md`: user-facing changes go in `docs/`; the
  README stays an overview (owner, 7th November 2026).
- `backend/routers/catalog.py`: a comment pointed at a framework page
  that no longer exists; it now names `docs/agent-packages.md`.


### v0.49.1 - 7th November 2026

- `README.md`: the example agent installs from its renamed repository,
  `agent-sentiment_classifier`, tag `v0.1.1`.


### v0.49.0 - 7th November 2026

- `backend/routers/catalog.py`: the catalog also lists agent packages
  installed in the backend's environment, found through the
  `agents7.agents` entry point group (`ENTRY_POINT_GROUP`), after the
  `CATALOG_PATH` folder's configs. A config found both ways is listed
  once; an entry point that fails to load or names a missing file is
  logged and skipped. Run, Eval and Chat find these agents by name like
  any other. Step 3 of the framework's `docs/repository-split.md`.
- `backend/tests/test_catalog.py`: 5 tests for installed agents.
- `README.md`: how to install an agent package beside the UI.


### v0.48.1 - 7th November 2026

- Added the project's Claude Code setup, carried over from the old
  combined repository and cleaned for a public repository:
  - `CLAUDE.md`: written for the UI, with the old file's general rules
    kept as they were.
  - `.claude/rules/`: committing, versioning, testing, the review-area
    notes (with the Svelte `$effect` notes), `metrics-completeness.md`
    (triggered by `backend/` and `frontend/src/`), and a rule index.
  - `.claude/skills/fix-errors/` and its `.opencode/` command, with
    paths at the repository root.
  - `.claude/settings.json`: tool permissions.
- Added the pre-commit setup: `.pre-commit-config.yaml` (ruff pinned to
  v0.15.9, changelog and version guards) and `.pre-commit-scripts/`;
  `pre-commit` joins the backend's dev dependencies so the hook has a
  stable environment.
- Added `scripts/changelog-add.sh`.


### v0.48.0 - 7th November 2026

- The UI is now its own repository, cut from the old combined one with
  its history (the stretch from 24th August to 7th November 2026 is
  one squashed commit). The repository root is the old `agents7_ui/`
  folder, plus `docker-compose.yml`.
- The framework is a tagged release instead of a sibling folder:
  - `backend/pyproject.toml`: `agents7` comes from
    `github.com/carlospinto4p/agents7` at tag `v9.25.9`.
  - `Dockerfile.backend`: installs the same tag (`AGENTS7_TAG`)
    instead of copying the framework's source; build context is the
    repository root.
  - `backend/main.py`: `/api/readme` serves the installed package's
    README instead of reading a sibling file, and answers `404` when
    the package is missing.
- The UI ships no agents. The default catalog is the repository's
  git-ignored `catalog/` folder instead of the old `samples/`;
  `CATALOG_PATH` still overrides it, and Compose mounts `catalog/`
  read-only at `/app/catalog`.
- Updated every path that assumed the `agents7_ui/` folder:
  `docker-compose.yml`, `scripts/install_catalog.py`, the install hint
  in `routers/utils.py`, `.env.example`, `README.md`, `env_setup.py`.
- Added `LICENSE` (MIT) and `ruff.toml`; `.dockerignore` and
  `.gitignore` cover the new layout.
- `tests/test_security.py`: the README tests read package metadata,
  and a new test checks the `404`.
