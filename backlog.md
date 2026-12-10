# Backlog - agents7 UI

### 2026.11.23 (phone layout, v0.50.0)

- [ ] **[manual]** Try the UI on a real phone and say what still feels
  wrong. v0.50.0 was checked in a 390px headless browser only. Open
  `http://<computer's address>:5185` from the phone (README, "Use it
  on a phone"), add it to the home screen, and go through Catalog,
  Runner, Chatter and Eval. (MEDIUM, S)
- [ ] **Host the backend on AWS so the phone reaches it away from
  home.** The owner chose AWS on 10th December 2026. The Android app
  (its own repository, `carlospinto4p/agents7-kotlin`, which tracks its
  screens in its own backlog) calls this backend over HTTP at an address
  set in the app, and today only reaches it on the home Wi-Fi at port
  5191. The images exist (`Dockerfile.backend`, `docker-compose.yml`).
  Still to decide: the AWS service, how the catalog folder and the model
  provider keys get there, https, and setting `API_KEY`, which the app
  learns to send in its own backlog. (MEDIUM, L)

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
