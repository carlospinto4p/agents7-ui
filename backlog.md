# Backlog - agents7 UI

### Next major version

- [ ] **[manual]** Decide whether the browser version goes now that there
  is a desktop app (v0.55.0): `docker-compose.yml`, `Dockerfile.frontend`,
  `nginx.conf`, ports 5185 and 5191, and the phone layout. Removing it
  also ends opening the UI from a phone's browser, and `agents7-kotlin`
  has only the Catalog so far and reaches the backend on 5191. The AWS
  backend is separate and stays. (MEDIUM, M)

### 30th December 2026 (desktop app, v0.55.0)

- [ ] **[manual]** Use the desktop app: open **agents7** from the
  applications menu, choose the agents folder at the bottom of the
  sidebar, save a correction on the Reads page and download a report.
  The folder and save windows, and a chat reply arriving in the window,
  were not tried by hand. (MEDIUM, S)
- [ ] **[manual]** Say whether the icon is right. It is the sidebar's mark
  with rounded corners, `frontend/src-tauri/icons/app-icon.svg`; the owner
  has not chosen it among candidates. (LOW, S)

### 2026.11.23 (phone layout, v0.50.0)

- [ ] **[manual]** Try the UI on a real phone and say what still feels
  wrong. v0.50.0 was checked in a 390px headless browser only. Open
  `http://<computer's address>:5185` from the phone (README, "Use it
  on a phone"), add it to the home screen, and go through Catalog,
  Runner, Chatter and Eval. (MEDIUM, S)
- [ ] **Host the backend on AWS so the phone reaches it away from
  home.** The owner chose AWS on 10th December 2026 and the shape on
  12th December 2026 (roadmap step 3): one Lambda run from a container
  image, reached at its free HTTPS function URL with response streaming,
  started on demand. Fargate, App Runner (closed to new customers since
  30th April 2026) and AWS Batch were weighed and set aside. Approved
  resources, eu-west-2, names prefixed `agents7-ui-`: an ECR repository
  and the Lambda (`agents7-ui-backend`), a DynamoDB table for chat
  sessions (`agents7-ui-chat-sessions`), an S3 bucket for the Reads
  page's `feedback.yml` edits and galanto's character facts
  (`agents7-ui-data`), its role and log group. Keys are SecureString
  parameters under `/agents7/ui/`, put there by the owner. The image
  carries galanto and nicks_tagger. Steps (MEDIUM, L):
  - [ ] **[manual]** Chat with galanto from the phone on the deployed
    backend, once the app sends the key (agents7-kotlin backlog, "Send
    the backend's API key"). Deployed 12th December 2026, image 0.54.1
    (galanto at commit `2439daa`, nicks_tagger v1.3.82), at
    `https://xavu6yvd5l56zxmgles3snciji0tczfa.lambda-url.eu-west-2.on.aws/`.
    The owner checked `api/catalog` with the key the same day: it lists
    galanto and NicksTagger.
  - Not in the cloud: Ollama (so nicks_tagger, which runs on Ollama,
    needs another engine there), requests longer than Lambda's limit.

### Layout — 4th October 2026

- [ ] **[manual]** Look at the rebuilt block above a read's
  conversation and say whether it is what you wanted. Shipped in
  v0.46.0 after the operator asked for it to be "more stylish" and
  better organised: four sections (Run, Context, Knew already,
  Variants), label above value, long values on a row of their own,
  the facts as a list. Open any read on the Reads page,
  `http://localhost:5186/#/reads`, with the dev server up. The layout is tested; how it looks is the
  operator's call. (LOW, S)

### Config — 12th July 2026

- [ ] **[manual]** Set `ANTHROPIC_API_KEY` in the repository's `.env`
  so the Chatter page's Anthropic provider override can be used; the
  owner adds it (11th December 2026). Then restart the backend and
  check that `curl -s http://localhost:5185/api/chat/providers` no
  longer reports Anthropic as not ready. Until set, Anthropic shows as
  "not ready" on the Chatter page. `OPENAI_COMPAT_API_KEY` is set (DeepSeek,
  23rd August 2026). (LOW, S)
