# Backlog - agents7 UI

### 30th December 2026 (desktop app, v0.55.0)

- [ ] **[manual]** Use the desktop app: open **agents7** from the
  applications menu, choose the agents folder at the bottom of the
  sidebar, save a correction on the Reads page and download a report.
  The folder and save windows, and a chat reply arriving in the window,
  were not tried by hand. (MEDIUM, S)
- [ ] **Take the README's three screenshots again.** `docs/screenshots/`
  shows the browser version with the old sidebar mark. (LOW, S)
- [ ] **A page test once found an empty page.** `chatter-save-read.spec.js`,
  "saving sends the names typed", waited 5 seconds for the transcript and
  the page had drawn nothing, on 30th December 2026. The cause is not
  known: 354 repeats of the chat tests and two more full runs did not show
  it. If it returns, run with `--trace=retain-on-failure` and read the
  trace. (LOW, S)

### 2026.12.30 (backend on AWS)

- [ ] **A read with an extra JSON file does not open.** `_recordings` in
  `backend/routers/reads.py` takes every `*.json` in the folder as a
  recording, so galanto's `docs/reads/2026-09-17-man`, which also holds
  `guard-verdicts-fix.json`, is listed and then answers 400 "is not a chat
  recording". Found on 30th December 2026. Skip a file that is not a
  recording, and say on the page that it was skipped. (MEDIUM, S)
- [ ] **Start faster on AWS.** After a quiet spell the Lambda takes 10
  seconds to start, and AWS stops a start at 10 seconds: on 30th December
  2026 the first request got "Internal Server Error" and the second
  answered in 10.5 seconds (`Init Duration: 9986.99 ms` in
  `/aws/lambda/agents7-ui-backend`). The phone app hides it since 0.8.0 by
  waiting longer and asking twice. Give the function more memory, which
  also gives it more CPU (`MEMORY_MB` in `infra/backend_stack.py`, 1024
  now, 175 used), and measure the start again; then look at what the
  imports cost. Needs a deploy. (MEDIUM, S)

### 2026.11.23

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
  the facts as a list. Open any read on the app's Reads page. The
  layout is tested; how it looks is the operator's call. (LOW, S)

### Config — 12th July 2026

- [ ] **[manual]** Set `ANTHROPIC_API_KEY` in the repository's `.env`
  so the Chatter page's Anthropic provider override can be used; the
  owner adds it (11th December 2026). Then open the app again and
  check that the Chatter page no longer shows Anthropic as "not
  ready". `OPENAI_COMPAT_API_KEY` is set (DeepSeek, 23rd August
  2026). (LOW, S)
