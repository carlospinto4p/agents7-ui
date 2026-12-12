# Backlog - agents7 UI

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
  - [x] Framework v9.28.0: `from_yaml(path, **overrides)` replaces a
    chatter's memory, fact store and call log.
  - [x] Backend v0.51.0: chat sessions in DynamoDB when
    `CHAT_SESSIONS_TABLE` is set, the chatter rebuilt each request.
  - [x] Backend v0.52.0: a writable copy of the catalog in `/tmp`, laid
    over with the `DATA_BUCKET` bucket's files and put back after each
    write (feedback, saved reads, facts); keys from `PARAMETER_PATH`.
  - [x] Backend v0.53.0: `Dockerfile.lambda` and
    `scripts/build_lambda_image.sh`. Checked locally on a read-only
    disk; the adapter itself only runs on Lambda, so the first real
    test of it is the deploy.
  - [x] Backend v0.54.0: `infra/` CDK app, two stacks, steps in
    `docs/aws.md`. Template diff taken 12th December 2026.
  - [ ] **[manual]** Check the deployed backend with the key. Deployed
    12th December 2026, image 0.54.1 (galanto at commit `2439daa`,
    nicks_tagger v1.3.82), at
    `https://xavu6yvd5l56zxmgles3snciji0tczfa.lambda-url.eu-west-2.on.aws/`.
    `api/health` answers and `api/catalog` refuses a request without
    the key. Run `curl -H "Authorization: Bearer <API_KEY>"
    <url>api/catalog` and see galanto listed, then chat with galanto
    from the phone once the app sends the key (agents7-kotlin backlog,
    "Send the backend's API key").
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
