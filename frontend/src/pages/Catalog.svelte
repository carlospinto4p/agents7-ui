<script>
  import { onMount } from 'svelte';
  import JsonViewer from '../components/JsonViewer.svelte';
  import ChatPanel from '../components/ChatPanel.svelte';
  import { CHATTER_TYPES, isToolAgent } from '../constants.js';
  import {
    fmtCost,
    cacheLabel,
    retryLabel,
    stepMetaLine,
    copyText,
    downloadJson,
  } from '../lib/format.js';
  import { apiFetch } from '../lib/api.js';

  let agents = $state([]);
  let loading = $state(true);
  /** @type {string | null} */
  let error = $state(null);
  /** @type {any} */
  let selected = $state(null);
  let detailLoading = $state(false);

  // ── Collapse state (persists while component is mounted) ──
  let open = $state({
    runner: true,
    character: true,
    schema: true,
    examples: true,
    prompt: false,
    yaml: false,
  });

  // ── Inline runner ──────────────────────────────────────────
  let runnerValues = $state({});
  let runnerText = $state('');
  let runnerRunning = $state(false);
  /** @type {any} */
  let runnerResult = $state(null);
  /** @type {string | null} */
  let runnerError = $state(null);
  let elapsedRunner = $state(0);
  /** @type {number | null} */
  let runnerDuration = $state(null);
  let stepsOpen = $state([]);

  let query = $state('');

  // Match an agent against the search box over name, type, provider,
  // and model — the fields a user would search by.
  function matchesQuery(a, q) {
    if (!q) return true;
    const models = a.step_engines?.length
      ? a.step_engines.map((s) => s.model)
      : [a.model];
    const providers = a.step_engines?.length
      ? a.step_engines.map((s) => s.provider)
      : [a.provider];
    const hay = [a.name, a.display_name, a.agent_type, ...models, ...providers]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return hay.includes(q);
  }

  let grouped = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return agents.reduce(
      (acc, a) => {
        if (a.source in acc && matchesQuery(a, q)) acc[a.source].push(a);
        return acc;
      },
      { catalog: [], example: [], integration_test: [] },
    );
  });

  let totalMatches = $derived(
    grouped.catalog.length +
      grouped.example.length +
      grouped.integration_test.length,
  );

  /** @type {any} */
  let catalogChat = $state(null);

  // Chatter-family agents run through the stateful chat API, not the
  // one-shot /api/run runner — so the detail page embeds a chat panel
  // instead of a JSON input.
  let isChatterAgent = $derived(
    !!selected && CHATTER_TYPES.has(selected.agent_type),
  );

  let runnerExInput = $derived(selected?.system_examples?.[0]?.input ?? null);

  // Per-field inputs when example input is a plain object
  let runnerFields = $derived(
    runnerExInput != null &&
      typeof runnerExInput === 'object' &&
      !Array.isArray(runnerExInput)
      ? Object.entries(runnerExInput).map(([k, v]) => ({
          name: k,
          placeholder: typeof v === 'object' ? JSON.stringify(v) : String(v),
        }))
      : [],
  );

  let isToolAgentSelected = $derived(
    !!selected && isToolAgent(selected.agent_type),
  );

  // Single text input when example input is a plain string, or when
  // this is a tool agent — it answers a user message in free text and
  // has neither an output model nor a field input schema to fall back
  // on, so it takes free text even with no `system_examples` entry.
  let runnerIsText = $derived(
    runnerFields.length === 0 &&
      (typeof runnerExInput === 'string' || isToolAgentSelected),
  );

  let runnerDesc = $derived(
    runnerFields.length > 0 || (runnerIsText && runnerExInput != null)
      ? 'Prefilled from a sample input. Edit the values and Run.'
      : isToolAgentSelected
        ? 'Ask this agent a question in plain text.'
        : "Enter a JSON object matching this agent's input.",
  );

  // Pair each tool call with the result that answered it — same
  // pairing logic as the standalone Runner page.
  let toolCallSteps = $derived.by(() => {
    const steps = runnerResult?.tool_steps;
    if (!steps) return [];
    const calls = [];
    const byIteration = new Map();
    for (const s of steps) {
      if (s.kind === 'tool_call') {
        const call = {
          name: s.name,
          iteration: s.iteration,
          arguments: s.arguments ?? {},
          result: null,
          error: null,
        };
        calls.push(call);
        if (!byIteration.has(s.iteration)) byIteration.set(s.iteration, []);
        byIteration.get(s.iteration).push(call);
      } else if (s.kind === 'tool_result') {
        const match = (byIteration.get(s.iteration) ?? []).find(
          (c) => c.result === null,
        );
        if (match) {
          match.result = s.result ?? '';
          // `error` is the flag, not the text: `result` already holds
          // the "Error: ..." message the model was handed, and a tool
          // may return text starting with "Error:" and have succeeded.
          match.error = s.error ?? null;
        }
      }
    }
    return calls;
  });

  let runnerSubmittable = $derived(
    !runnerRunning &&
      !!selected &&
      ((runnerFields.length > 0 &&
        runnerFields.every(
          (f) => (runnerValues[f.name] ?? '').trim() !== '',
        )) ||
        (runnerIsText && runnerText.trim() !== '')),
  );

  $effect(() => {
    if (!runnerRunning) return;
    runnerDuration = null;
    elapsedRunner = 0;
    const id = setInterval(() => {
      elapsedRunner++;
    }, 1000);
    return () => {
      clearInterval(id);
      runnerDuration = elapsedRunner;
    };
  });

  let runnerMetaLine = $derived.by(() => {
    const parts = [];
    if (runnerDuration != null) parts.push(`${runnerDuration}s`);
    if (runnerResult?.metrics?.tokens)
      parts.push(`${runnerResult.metrics.tokens} tok`);
    const cost = fmtCost(runnerResult?.metrics?.cost_cents);
    if (cost) parts.push(cost);
    const cached = cacheLabel(runnerResult?.metrics);
    if (cached) parts.push(cached);
    // The duration above is this page's own stopwatch, which was
    // running through the retries too — so this says how much of
    // it went on attempts that failed.
    const retries = retryLabel(runnerResult?.metrics);
    if (retries) parts.push(retries);
    const modelLabel = selected?.step_engines?.length
      ? selected.step_engines
          .map((s) => s.model)
          .filter(Boolean)
          .join(', ')
      : selected?.model;
    if (modelLabel) parts.push(modelLabel);
    return parts.join(' · ');
  });

  // ── Character panel (persona / scene / guard) ───────────────
  // Roleplay agents carry three structured blocks the runner alone
  // never shows. Field order below mirrors the framework's Persona
  // and Scene dataclasses so the panel reads like the config does.
  const PERSONA_ROWS = [
    ['full_name', 'Full name'],
    ['birthdate', 'Birthdate'],
    ['nationality', 'Nationality'],
    ['occupation', 'Occupation'],
    ['language', 'Language'],
  ];
  const PHYSICAL_ROWS = [
    ['height', 'Height'],
    ['build', 'Build'],
    ['hair', 'Hair'],
    ['eyes', 'Eyes'],
    ['skin', 'Skin'],
    ['distinguishing_features', 'Distinguishing features'],
  ];
  const PERSONA_CHIPS = [
    ['personality', 'Personality'],
    ['interests', 'Interests'],
  ];
  const PERSONA_TEXTS = [
    ['backstory', 'Backstory'],
    ['speaking_style', 'Speaking style'],
  ];
  const SCENE_ROWS = [['time_period', 'Time period']];
  const SCENE_TEXTS = [
    ['setting', 'Setting'],
    ['situation', 'Situation'],
    ['goal', 'Goal'],
  ];
  const SCENE_LISTS = [
    ['rules', 'Rules'],
    ['other_characters', 'Other characters'],
  ];

  // Label/value pairs for the fields in `spec` that are actually set.
  function rows(obj, spec) {
    if (!obj || typeof obj !== 'object') return [];
    return spec
      .map(([key, label]) => ({ label, value: obj[key] }))
      .filter((r) => r.value != null && String(r.value).trim() !== '');
  }

  function listOf(obj, key) {
    const v = obj?.[key];
    return Array.isArray(v) ? v.filter((x) => x != null && x !== '') : [];
  }

  // `extra` is a free-form key/value map on both Persona and Scene.
  function extraRows(obj) {
    const extra = obj?.extra;
    if (!extra || typeof extra !== 'object' || Array.isArray(extra)) return [];
    return Object.entries(extra)
      .filter(([, v]) => v != null && String(v).trim() !== '')
      .map(([label, value]) => ({ label, value }));
  }

  // A YAML literal block (`|`) keeps the config file's hard line
  // wraps, which render as a ragged narrow column. Reflow each
  // paragraph and keep blank lines as paragraph breaks. The YAML
  // Source section below still shows the text exactly as written.
  function prose(text) {
    return String(text)
      .split(/\n\s*\n/)
      .map((p) => p.replace(/\s*\n\s*/g, ' ').trim())
      .filter(Boolean)
      .join('\n\n');
  }

  // `max_guard_retries` → `Max guard retries`.
  function humanize(key) {
    const spaced = key.replace(/_/g, ' ');
    return spaced.charAt(0).toUpperCase() + spaced.slice(1);
  }

  function fmtValue(value) {
    if (typeof value === 'boolean') return value ? 'yes' : 'no';
    return String(value);
  }

  let persona = $derived(selected?.persona ?? null);
  let scene = $derived(selected?.scene ?? null);
  let guard = $derived(selected?.guard ?? null);

  let guardSettingRows = $derived(
    Object.entries(guard?.settings ?? {}).map(([k, v]) => ({
      label: humanize(k),
      value: fmtValue(v),
    })),
  );

  let characterTabs = $derived(
    [
      persona ? { key: 'persona', label: 'Persona' } : null,
      scene ? { key: 'scene', label: 'Scene' } : null,
      guard ? { key: 'guard', label: 'Guard' } : null,
    ].filter((t) => t !== null),
  );

  /** @type {string | null} */
  let characterTab = $state(null);

  // Derived rather than reset in an effect: selecting another agent
  // whose tabs differ falls back to its first tab on its own, with no
  // reactive dependency on the fetch state.
  let activeCharacterTab = $derived(
    characterTabs.some((t) => t.key === characterTab)
      ? characterTab
      : (characterTabs[0]?.key ?? null),
  );

  // Load the catalog once on mount — not a reactive effect, so it
  // can never re-fire on unrelated state changes.
  onMount(() => {
    apiFetch('/api/catalog')
      .then((r) => r.json())
      .then((data) => {
        agents = data;
        loading = false;
      })
      .catch((e) => {
        error = e.message;
        loading = false;
      });
  });

  async function openAgent(name) {
    detailLoading = true;
    selected = null;
    error = null;
    runnerValues = {};
    runnerText = '';
    runnerResult = null;
    runnerError = null;
    runnerDuration = null;
    try {
      const r = await apiFetch(`/api/catalog/${encodeURIComponent(name)}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      selected = await r.json();
      const ex = selected?.system_examples?.[0]?.input;
      if (ex && typeof ex === 'object' && !Array.isArray(ex)) {
        const defaults = {};
        for (const [k, v] of Object.entries(ex)) {
          defaults[k] = typeof v === 'object' ? JSON.stringify(v) : String(v);
        }
        runnerValues = defaults;
      } else if (typeof ex === 'string') {
        runnerText = ex;
      }
    } catch (e) {
      error = e.message;
    } finally {
      detailLoading = false;
    }
  }

  function back() {
    selected = null;
    error = null;
  }

  function toggle(key) {
    open[key] = !open[key];
  }

  async function runAgent() {
    if (!selected) return;
    runnerRunning = true;
    runnerResult = null;
    runnerError = null;

    let body;
    if (runnerFields.length > 0) {
      body = {};
      for (const f of runnerFields) {
        const raw = runnerValues[f.name] ?? '';
        try {
          body[f.name] = JSON.parse(raw);
        } catch {
          body[f.name] = raw;
        }
      }
    } else if (runnerIsText) {
      // API uses body.get("input_data", body) — wrap string inputs
      body = { input_data: runnerText };
    } else {
      try {
        body = JSON.parse(runnerText);
      } catch {
        body = runnerText;
      }
    }

    try {
      const r = await apiFetch(
        `/api/run/${encodeURIComponent(selected.name)}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
      );
      if (!r.ok) {
        let detail = '';
        try {
          detail = (await r.json()).detail ?? '';
        } catch {}
        runnerError = detail || `HTTP ${r.status}`;
      } else {
        runnerResult = await r.json();
        stepsOpen = (runnerResult.steps ?? []).map(() => true);
      }
    } catch (e) {
      runnerError = e.message;
    }
    runnerRunning = false;
  }

  function outputEntries(obj) {
    if (!obj || typeof obj !== 'object') return [];
    return Object.entries(obj);
  }

  // Transient "copied" flags keyed by which block was copied.
  let copied = $state({ output: false, yaml: false });
  async function copyBlock(key, text) {
    if (await copyText(text)) {
      copied[key] = true;
      setTimeout(() => {
        copied[key] = false;
      }, 1200);
    }
  }
  function downloadOutput() {
    downloadJson(`${selected.name}.json`, {
      agent: selected.name,
      output: runnerResult.output,
      metrics: runnerResult.metrics,
    });
  }
</script>

{#if loading}
  <p class="state-msg">Loading catalog…</p>
{:else if detailLoading}
  <p class="state-msg">Loading…</p>
{:else if error && !selected}
  <p class="state-msg error">{error}</p>
{:else if selected}
  <div class="detail">
    <button class="back-btn" onclick={back}>← Catalog</button>

    <div class="detail-header">
      <h1>{selected.display_name ?? selected.name}</h1>
      {#if selected.description}
        <p class="detail-desc">{selected.description}</p>
      {/if}
      {#if selected.demonstrates}
        <div class="demonstrates-row">
          <span class="demonstrates-label">Demonstrates</span>
          <span class="badge demo-class">{selected.demonstrates.class}</span>
          {#if selected.demonstrates.feature}
            <span class="badge demo-feature">
              {selected.demonstrates.feature}
            </span>
          {/if}
        </div>
      {/if}
      <div class="badges">
        {#if selected.agent_type}
          <span class="badge type">{selected.agent_type}</span>
        {/if}
        {#if selected.step_engines?.length}
          {#each [...new Set(selected.step_engines
                .map((s) => s.provider)
                .filter(Boolean))] as p}
            <span class="badge provider">{p}</span>
          {/each}
          {#each [...new Set(selected.step_engines
                .map((s) => s.model)
                .filter(Boolean))] as m}
            <span class="badge model">{m}</span>
          {/each}
        {:else}
          {#if selected.provider}
            <span class="badge provider">{selected.provider}</span>
          {/if}
          {#if selected.model}
            <span class="badge model">{selected.model}</span>
          {/if}
        {/if}
        {#if selected.version != null}
          <span class="badge version">v{selected.version}</span>
        {/if}
      </div>
      {#if selected.step_engines?.length}
        <div class="detail-step-engines">
          {#each selected.step_engines as s, i}
            {#if i > 0}<span class="step-arrow">→</span>{/if}
            <span class="step-engine">
              {s.name}{s.provider || s.model
                ? ` (${[s.provider, s.model].filter(Boolean).join(' / ')})`
                : ''}
            </span>
          {/each}
        </div>
      {:else if selected.pipeline_steps?.length}
        <div class="detail-steps">{selected.pipeline_steps.join(' → ')}</div>
      {/if}
    </div>

    <!-- Runner -->
    <section>
      <button class="sec-hdr" onclick={() => toggle('runner')}>
        <h2>Runner</h2>
        <span class="chevron" class:closed={!open.runner}>▾</span>
      </button>
      {#if open.runner}
        <div class="runner-body">
          {#if isChatterAgent}
            <p class="section-desc">
              Conversational agent with memory. Send it a message below, or open
              the full
              <a
                class="chatter-link"
                href={`#/chatter/${encodeURIComponent(selected.name)}`}
              >
                Chatter page →
              </a>
            </p>
            <div class="inline-chat">
              <ChatPanel bind:this={catalogChat} agentName={selected.name} />
            </div>
            <button
              class="reset-conv-btn"
              onclick={() => catalogChat?.restart()}
            >
              Reset conversation
            </button>
          {:else}
            <p class="section-desc">{runnerDesc}</p>
            {#if runnerFields.length > 0}
              <div class="runner-fields">
                {#each runnerFields as f}
                  <label class="runner-field">
                    <span class="field-label">{f.name}</span>
                    <input
                      type="text"
                      placeholder={f.placeholder}
                      bind:value={runnerValues[f.name]}
                      disabled={runnerRunning}
                      spellcheck="false"
                    />
                  </label>
                {/each}
              </div>
            {:else if runnerIsText}
              <label class="runner-field">
                <span class="field-label">Input</span>
                <input
                  type="text"
                  placeholder={runnerExInput ?? 'Enter input…'}
                  bind:value={runnerText}
                  disabled={runnerRunning}
                  spellcheck="false"
                />
              </label>
            {:else}
              <label class="runner-field">
                <span class="field-label">JSON Input</span>
                <textarea
                  rows="3"
                  placeholder={'{ "field": "value" }'}
                  bind:value={runnerText}
                  disabled={runnerRunning}
                  spellcheck="false"></textarea>
              </label>
            {/if}

            <button
              class="run-btn"
              onclick={runAgent}
              disabled={!runnerSubmittable}
            >
              Run
            </button>

            {#if runnerRunning}
              <div class="loading-bar-wrap">
                <div class="loading-bar-track">
                  <div class="loading-bar-fill"></div>
                </div>
                <span class="running-hint">Running… {elapsedRunner}s</span>
              </div>
            {/if}

            {#if runnerError}
              <p class="runner-error">{runnerError}</p>
            {/if}

            {#if runnerResult}
              <div class="output-card">
                <div class="output-card-hdr">
                  <span class="output-label">
                    {runnerResult.tool_steps ? 'Answer' : 'Output'}
                  </span>
                  {#if runnerResult.error}
                    <span class="status-badge s-fail">loop error</span>
                  {:else if runnerResult.parse_error}
                    <span class="status-badge s-fail">parse error</span>
                  {:else}
                    <span class="status-badge s-pass">✓ pass</span>
                  {/if}
                  {#if runnerMetaLine}
                    <span class="token-count">{runnerMetaLine}</span>
                  {/if}
                  <div class="card-actions">
                    <button
                      class="tool-btn"
                      onclick={() =>
                        copyBlock(
                          'output',
                          JSON.stringify(
                            runnerResult.output ?? runnerResult.raw_response,
                            null,
                            2,
                          ),
                        )}
                    >
                      {copied.output ? '✓ Copied' : 'Copy'}
                    </button>
                    {#if !runnerResult.parse_error && runnerResult.output}
                      <button class="tool-btn" onclick={downloadOutput}>
                        ⬇ JSON
                      </button>
                    {/if}
                  </div>
                </div>
                {#if runnerResult.tool_steps}
                  {#if runnerResult.error}
                    <p class="runner-error">{runnerResult.error}</p>
                  {:else}
                    <p class="answer-text">{runnerResult.answer}</p>
                  {/if}
                {:else if runnerResult.parse_error}
                  <pre class="raw-response">{runnerResult.raw_response}</pre>
                {:else if runnerResult.output}
                  <table class="output-table">
                    <tbody>
                      {#each outputEntries(runnerResult.output) as [k, v]}
                        <tr>
                          <td class="out-key">{k}</td>
                          <td class="out-val">
                            {typeof v === 'object'
                              ? JSON.stringify(v)
                              : String(v)}
                          </td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                {/if}
              </div>

              {#if toolCallSteps.length > 0}
                <div class="steps-section" data-testid="tool-trajectory">
                  <span class="steps-label">
                    Trajectory <span class="steps-count">
                      ({toolCallSteps.length}
                      {toolCallSteps.length === 1 ? 'call' : 'calls'})
                    </span>
                  </span>
                  {#each toolCallSteps as step, i}
                    <div
                      class="step-card tool-step"
                      class:rejected={step.error != null}
                    >
                      <div class="tool-step-header">
                        <span class="step-num">{i + 1}</span>
                        <span class="tool-name">{step.name}</span>
                        {#if step.error != null}
                          <span
                            class="tool-rejected"
                            data-testid="tool-rejected"
                          >
                            rejected
                          </span>
                        {/if}
                        <span class="tool-iteration">
                          iteration {step.iteration + 1}
                        </span>
                      </div>
                      <div class="tool-step-body">
                        <div class="tool-io">
                          <span class="io-label">Arguments</span>
                          {#if Object.keys(step.arguments ?? {}).length > 0}
                            <table class="output-table">
                              <tbody>
                                {#each outputEntries(step.arguments) as [k, v]}
                                  <tr>
                                    <td class="out-key">{k}</td>
                                    <td class="out-val">
                                      {typeof v === 'object'
                                        ? JSON.stringify(v)
                                        : String(v)}
                                    </td>
                                  </tr>
                                {/each}
                              </tbody>
                            </table>
                          {:else}
                            <p class="muted">No arguments</p>
                          {/if}
                        </div>
                        <div class="tool-io">
                          <span class="io-label">
                            {step.error != null ? 'Error' : 'Result'}
                          </span>
                          {#if step.result != null}
                            <pre
                              class="tool-result"
                              class:rejected={step.error !=
                                null}>{step.result}</pre>
                          {:else}
                            <p class="muted">
                              No result. The loop ended before this call
                              returned.
                            </p>
                          {/if}
                        </div>
                      </div>
                    </div>
                  {/each}
                </div>
              {/if}

              {#if runnerResult.steps?.length > 0}
                <div class="steps-section">
                  <span class="steps-label">Steps</span>
                  {#each runnerResult.steps as step, i}
                    <div class="step-card">
                      <button
                        class="step-header"
                        onclick={() => {
                          stepsOpen[i] = !stepsOpen[i];
                        }}
                      >
                        <span class="step-num">{i + 1}</span>
                        <span class="step-name">{step.name}</span>
                        {#if selected.step_engines?.[i]?.provider}
                          <span class="badge provider">
                            {selected.step_engines[i].provider}
                          </span>
                        {/if}
                        {#if selected.step_engines?.[i]?.model}
                          <span class="badge model">
                            {selected.step_engines[i].model}
                          </span>
                        {/if}
                        {#if step.metrics?.tokens}
                          <span class="step-meta">
                            {stepMetaLine(step.metrics)}
                          </span>
                        {/if}
                        <span class="chevron" class:closed={!stepsOpen[i]}>
                          ▾
                        </span>
                      </button>
                      {#if stepsOpen[i]}
                        <div class="step-body">
                          <div class="step-io">
                            <span class="io-label">Input</span>
                            <table class="output-table">
                              <tbody>
                                {#each outputEntries(step.input) as [k, v]}
                                  <tr>
                                    <td class="out-key">{k}</td>
                                    <td class="out-val">
                                      {typeof v === 'object'
                                        ? JSON.stringify(v)
                                        : String(v)}
                                    </td>
                                  </tr>
                                {/each}
                              </tbody>
                            </table>
                          </div>
                          <div class="step-io">
                            <span class="io-label">Output</span>
                            {#if step.output}
                              <table class="output-table">
                                <tbody>
                                  {#each outputEntries(step.output) as [k, v]}
                                    <tr>
                                      <td class="out-key">{k}</td>
                                      <td class="out-val">
                                        {typeof v === 'object'
                                          ? JSON.stringify(v)
                                          : String(v)}
                                      </td>
                                    </tr>
                                  {/each}
                                </tbody>
                              </table>
                            {:else}
                              <p class="muted">No output (parse error)</p>
                            {/if}
                          </div>
                        </div>
                      {/if}
                    </div>
                  {/each}
                </div>
              {/if}
            {/if}
          {/if}
        </div>
      {/if}
    </section>

    <!-- Persona / Scene / Guard -->
    {#if characterTabs.length > 0}
      <section class="character-section">
        <button class="sec-hdr" onclick={() => toggle('character')}>
          <h2>Character</h2>
          <span class="chevron" class:closed={!open.character}>▾</span>
        </button>
        {#if open.character}
          <div class="char-tabs">
            {#each characterTabs as t}
              <button
                class="tab-btn"
                class:active={activeCharacterTab === t.key}
                onclick={() => (characterTab = t.key)}
              >
                {t.label}
              </button>
            {/each}
          </div>

          {#if activeCharacterTab === 'persona'}
            <p class="section-desc">
              The character this agent plays, rendered into its system prompt
              before every request.
            </p>
            <div class="char-panel">
              {#each rows(persona, PERSONA_ROWS) as r}
                <div class="kv-row">
                  <span class="kv-label">{r.label}</span>
                  <span class="kv-value">{r.value}</span>
                </div>
              {/each}

              {#if rows(persona.physical, PHYSICAL_ROWS).length > 0}
                <div class="char-block">
                  <h3 class="char-block-title">Physical appearance</h3>
                  {#each rows(persona.physical, PHYSICAL_ROWS) as r}
                    <div class="kv-row">
                      <span class="kv-label">{r.label}</span>
                      <span class="kv-value">{r.value}</span>
                    </div>
                  {/each}
                </div>
              {/if}

              {#each PERSONA_CHIPS as [key, label]}
                {#if listOf(persona, key).length > 0}
                  <div class="char-block">
                    <h3 class="char-block-title">{label}</h3>
                    <div class="chip-row">
                      {#each listOf(persona, key) as item}
                        <span class="badge trait">{item}</span>
                      {/each}
                    </div>
                  </div>
                {/if}
              {/each}

              {#each PERSONA_TEXTS as [key, label]}
                {#if persona[key]}
                  <div class="char-block">
                    <h3 class="char-block-title">{label}</h3>
                    <p class="char-text">{prose(persona[key])}</p>
                  </div>
                {/if}
              {/each}

              {#if extraRows(persona).length > 0}
                <div class="char-block">
                  <h3 class="char-block-title">Additional details</h3>
                  {#each extraRows(persona) as r}
                    <div class="kv-row">
                      <span class="kv-label">{r.label}</span>
                      <span class="kv-value">{r.value}</span>
                    </div>
                  {/each}
                </div>
              {/if}
            </div>
          {:else if activeCharacterTab === 'scene'}
            <p class="section-desc">
              Where the character is and what constrains them. Rendered into the
              system prompt alongside the persona.
            </p>
            <div class="char-panel">
              {#each rows(scene, SCENE_ROWS) as r}
                <div class="kv-row">
                  <span class="kv-label">{r.label}</span>
                  <span class="kv-value">{r.value}</span>
                </div>
              {/each}

              {#each SCENE_TEXTS as [key, label]}
                {#if scene[key]}
                  <div class="char-block">
                    <h3 class="char-block-title">{label}</h3>
                    <p class="char-text">{prose(scene[key])}</p>
                  </div>
                {/if}
              {/each}

              {#each SCENE_LISTS as [key, label]}
                {#if listOf(scene, key).length > 0}
                  <div class="char-block">
                    <h3 class="char-block-title">
                      {label} ({listOf(scene, key).length})
                    </h3>
                    <ul class="char-list">
                      {#each listOf(scene, key) as item}
                        <li>{item}</li>
                      {/each}
                    </ul>
                  </div>
                {/if}
              {/each}

              {#if extraRows(scene).length > 0}
                <div class="char-block">
                  <h3 class="char-block-title">Additional details</h3>
                  {#each extraRows(scene) as r}
                    <div class="kv-row">
                      <span class="kv-label">{r.label}</span>
                      <span class="kv-value">{r.value}</span>
                    </div>
                  {/each}
                </div>
              {/if}
            </div>
          {:else if activeCharacterTab === 'guard'}
            <p class="section-desc">
              A second model checks every reply before it reaches the
              conversation, and asks for a rewrite when the reply breaks
              character or the scene's rules.
            </p>
            <div class="char-panel">
              <div class="kv-row">
                <span class="kv-label">Guard model</span>
                <span class="kv-value">
                  {[guard.provider, guard.model].filter(Boolean).join(' / ') ||
                    '—'}
                  {#if guard.engine_inherited}
                    <span class="kv-note">inherited from the agent</span>
                  {/if}
                </span>
              </div>
              {#if guard.think != null}
                <div class="kv-row">
                  <span class="kv-label">Thinking</span>
                  <span class="kv-value">{fmtValue(guard.think)}</span>
                </div>
              {/if}
              {#each guardSettingRows as r}
                <div class="kv-row">
                  <span class="kv-label">{r.label}</span>
                  <span class="kv-value">{r.value}</span>
                </div>
              {/each}

              {#if listOf(guard, 'forbidden_terms').length > 0}
                <div class="char-block">
                  <h3 class="char-block-title">
                    Forbidden terms ({listOf(guard, 'forbidden_terms').length})
                  </h3>
                  <div class="chip-row">
                    {#each listOf(guard, 'forbidden_terms') as term}
                      <span class="badge forbidden">{term}</span>
                    {/each}
                  </div>
                </div>
              {/if}

              <div class="char-block">
                <h3 class="char-block-title">Character summary</h3>
                {#if guard.persona_summary}
                  <p class="char-text">{prose(guard.persona_summary)}</p>
                {:else}
                  <p class="char-text muted">
                    Not set in the config, so derived from the persona{scene
                      ? ' and scene'
                      : ''}.
                  </p>
                {/if}
              </div>
            </div>
          {/if}
        {/if}
      </section>
    {/if}

    <!-- Output Schema / Model -->
    {#if selected.output_schema}
      <section>
        <button class="sec-hdr" onclick={() => toggle('schema')}>
          <h2>Output Schema</h2>
          <span class="chevron" class:closed={!open.schema}>▾</span>
        </button>
        {#if open.schema}
          <p class="section-desc">
            Derived from the agent's Pydantic output model.
          </p>
          <JsonViewer value={selected.output_schema} />
        {/if}
      </section>
    {:else if selected.output_model}
      <section>
        <button class="sec-hdr" onclick={() => toggle('schema')}>
          <h2>Output Model</h2>
          <span class="chevron" class:closed={!open.schema}>▾</span>
        </button>
        {#if open.schema}
          <p class="section-desc">
            The Pydantic model class that defines the structured output for this
            agent.
          </p>
          <code class="inline-code">{selected.output_model}</code>
        {/if}
      </section>
    {/if}

    <!-- Examples -->
    {#if selected.system_examples?.length}
      <section>
        <button class="sec-hdr" onclick={() => toggle('examples')}>
          <h2>Examples ({selected.system_examples.length})</h2>
          <span class="chevron" class:closed={!open.examples}>▾</span>
        </button>
        {#if open.examples}
          <p class="section-desc">
            Few-shot pairs injected into the system prompt to guide output
            format.
          </p>
          <div class="examples">
            {#each selected.system_examples.slice(0, 4) as ex}
              <div class="example">
                <div class="ex-row">
                  <span class="ex-label">in</span>
                  <code>
                    {typeof ex.input === 'string'
                      ? ex.input
                      : JSON.stringify(ex.input)}
                  </code>
                </div>
                <div class="ex-row">
                  <span class="ex-label">out</span>
                  <code>
                    {ex.output != null ? JSON.stringify(ex.output) : '—'}
                  </code>
                </div>
              </div>
            {/each}
            {#if selected.system_examples.length > 4}
              <p class="muted">
                +{selected.system_examples.length - 4} more in config
              </p>
            {/if}
          </div>
        {/if}
      </section>
    {/if}

    <!-- System Prompt -->
    {#if selected.system_prompt}
      <section>
        <button class="sec-hdr" onclick={() => toggle('prompt')}>
          <h2>System Prompt</h2>
          <span class="chevron" class:closed={!open.prompt}>▾</span>
        </button>
        {#if open.prompt}
          <p class="section-desc">
            Sent to the LLM at the start of every request.
          </p>
          <pre class="code prompt">{selected.system_prompt}</pre>
        {/if}
      </section>
    {/if}

    <!-- YAML Source -->
    <section>
      <button class="sec-hdr" onclick={() => toggle('yaml')}>
        <h2>YAML Source</h2>
        <span class="chevron" class:closed={!open.yaml}>▾</span>
      </button>
      {#if open.yaml}
        <p class="section-desc">The source configuration for this agent.</p>
        <div class="block-actions">
          <button
            class="tool-btn"
            onclick={() => copyBlock('yaml', selected.raw_yaml)}
          >
            {copied.yaml ? '✓ Copied' : 'Copy'}
          </button>
        </div>
        <pre class="code yaml-src">{selected.raw_yaml}</pre>
      {/if}
    </section>
  </div>
{:else}
  <div class="catalog">
    <div class="page-intro">
      <h1 class="page-title">Catalog</h1>
      <p class="intro-desc">
        <strong>Catalog agents</strong> are purpose-built for specific tasks.
        <strong>Framework examples</strong>
        are reference implementations bundled with agents7.
        <strong>Integration tests</strong> verify provider compatibility.
      </p>
    </div>
    {#if agents.length === 0}
      <p class="muted">No agents found in catalog.</p>
    {:else}
      <div class="search-row">
        <input
          class="search-box"
          type="search"
          placeholder="Search agents by name, type, provider, or model…"
          bind:value={query}
          spellcheck="false"
        />
        {#if query.trim()}
          <span class="search-count">
            {totalMatches} match{totalMatches === 1 ? '' : 'es'}
          </span>
        {/if}
      </div>
      {#if totalMatches === 0}
        <p class="muted">No agents match “{query}”.</p>
      {/if}
      {#each [{ key: 'catalog', label: 'Catalog Agents' }, { key: 'example', label: 'Framework Examples' }, { key: 'integration_test', label: 'Framework Integration Tests' }] as section}
        {#if grouped[section.key].length > 0}
          <h2 class="section-heading">{section.label}</h2>
          <div class="grid">
            {#each grouped[section.key] as agent}
              {@const cardModels = agent.step_engines?.length
                ? [
                    ...new Set(
                      agent.step_engines.map((s) => s.model).filter(Boolean),
                    ),
                  ]
                : agent.model
                  ? [agent.model]
                  : []}
              {@const cardProvider = agent.step_engines?.length
                ? [
                    ...new Set(
                      agent.step_engines.map((s) => s.provider).filter(Boolean),
                    ),
                  ].join(', ')
                : (agent.provider ?? '')}
              <button class="card" onclick={() => openAgent(agent.name)}>
                <div class="card-name">{agent.display_name ?? agent.name}</div>
                <div class="card-meta">
                  {#if agent.agent_type}
                    <span class="badge type">{agent.agent_type}</span>
                  {/if}
                  {#each cardModels as model}
                    <span class="badge model">{model}</span>
                  {/each}
                </div>
                {#if agent.description}
                  <div class="card-desc">{agent.description}</div>
                {/if}
                {#if agent.demonstrates}
                  <div class="card-demonstrates">
                    <span class="demonstrates-label">Demonstrates</span>
                    <span class="badge demo-class">
                      {agent.demonstrates.class}
                    </span>
                    {#if agent.demonstrates.feature}
                      <span class="badge demo-feature">
                        {agent.demonstrates.feature}
                      </span>
                    {/if}
                  </div>
                {/if}
                {#if agent.pipeline_steps?.length}
                  <div class="card-steps">
                    {agent.pipeline_steps.join(' → ')}
                  </div>
                {/if}
                <div class="card-footer">
                  {#if cardProvider}{cardProvider}{/if}
                  {#if agent.version != null}
                    · v{agent.version}{/if}
                </div>
              </button>
            {/each}
          </div>
        {/if}
      {/each}
    {/if}
  </div>
{/if}

<style>
  .state-msg {
    color: var(--text-muted);
    font-size: 1.0625rem;
    margin: 2rem 0;
  }
  .state-msg.error {
    color: var(--fail);
  }
  .muted {
    color: var(--text-muted);
    font-size: 1.0625rem;
    margin: 0.25rem 0 0;
  }

  /* Page intro */
  .page-intro {
    margin-bottom: 1.75rem;
  }
  .page-title {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--text-strong);
    margin: 0 0 0.4rem;
  }
  .intro-desc {
    color: var(--text-muted);
    font-size: 1.0625rem;
    line-height: 1.6;
    margin: 0;
  }

  .section-desc {
    color: var(--text-muted);
    font-size: 1.0625rem;
    line-height: 1.5;
    margin: 0 0 0.6rem;
  }

  /* Catalog list */
  .catalog {
    max-width: 1200px;
    margin: 0 auto;
  }

  /* Detail */
  .detail {
    max-width: 900px;
    margin: 0 auto;
  }

  .section-heading {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-muted);
    margin: 1.75rem 0 0.75rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border);
  }
  .section-heading:first-child {
    margin-top: 0;
  }

  .grid {
    display: flex;
    flex-wrap: wrap;
    gap: 1rem;
  }
  .card {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem 1rem 0.85rem;
    text-align: left;
    cursor: pointer;
    transition:
      box-shadow 0.15s,
      border-color 0.15s,
      transform 0.15s;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    /* Grow to fill the row, but a long title widens its own card
       (min-width defaults to content, so the nowrap title sets the
       floor) instead of wrapping. */
    flex: 1 1 200px;
    max-width: 360px;
  }
  .card:hover {
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
    border-color: var(--accent);
    transform: translateY(-2px);
  }
  .card-name {
    font-weight: 600;
    font-size: 1.0625rem;
    color: var(--text-strong);
    line-height: 1.35;
    white-space: nowrap;
  }
  .card-meta {
    display: flex;
    gap: 0.4rem;
    flex-wrap: wrap;
    min-width: 0;
  }
  .card-desc {
    font-size: 1.0625rem;
    color: var(--text-muted);
    line-height: 1.45;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .card-demonstrates {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }
  .card-demonstrates .demonstrates-label {
    font-size: 0.8rem;
  }
  .card-steps {
    font-size: 1.0625rem;
    color: var(--text-muted);
    font-style: italic;
  }
  .card-footer {
    font-size: 1.0625rem;
    color: var(--text-muted);
  }

  /* Demonstrates label — shared between card and detail view */
  .demonstrates-label {
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    font-size: 0.9rem;
    color: var(--text-muted);
  }

  /* Badges */
  .badge {
    display: inline-flex;
    align-items: center;
    max-width: 100%;
    padding: 0.1rem 0.5rem;
    border-radius: 999px;
    font-size: 0.9rem;
    font-weight: 500;
    line-height: 1.45;
    letter-spacing: 0.01em;
    /* Long model names wrap instead of overflowing the card. */
    overflow-wrap: anywhere;
    word-break: break-word;
  }
  .badge.type {
    background: var(--info-bg);
    color: var(--accent);
  }
  .badge.model {
    background: var(--pass-bg);
    color: var(--pass);
    font-family: ui-monospace, 'Cascadia Code', monospace;
  }
  .badge.provider {
    background: var(--warn-bg);
    color: var(--warn);
  }
  .badge.version {
    background: var(--neutral-bg);
    color: var(--neutral);
  }
  .badge.demo-class {
    background: var(--info-bg);
    color: var(--accent);
    font-family: ui-monospace, 'Cascadia Code', monospace;
  }
  .badge.demo-feature {
    background: var(--neutral-bg);
    color: var(--neutral);
  }
  .badge.trait {
    background: var(--info-bg);
    color: var(--accent);
  }
  .badge.forbidden {
    background: var(--fail-bg);
    color: var(--fail);
    font-family: ui-monospace, 'Cascadia Code', monospace;
  }

  /* Character panel (persona / scene / guard) */
  .char-tabs {
    display: flex;
    border: 1px solid var(--border);
    border-radius: 6px;
    overflow: hidden;
    width: fit-content;
    max-width: 100%;
    margin-bottom: 0.7rem;
  }
  .tab-btn {
    padding: 0.35rem 0.85rem;
    border: none;
    background: var(--bg-surface);
    font-size: 1.0625rem;
    font-weight: 500;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      background 0.12s,
      color 0.12s;
  }
  .tab-btn + .tab-btn {
    border-left: 1px solid var(--border);
  }
  .tab-btn.active {
    background: var(--accent);
    color: #fff;
    font-weight: 600;
  }
  .tab-btn:not(.active):hover {
    background: var(--bg-raised);
  }

  .char-panel {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    min-width: 0;
  }
  .kv-row {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.5rem;
    min-width: 0;
  }
  .kv-label {
    flex: 0 0 11rem;
    max-width: 100%;
    font-size: 1.0625rem;
    color: var(--text-muted);
  }
  .kv-value {
    flex: 1 1 14rem;
    min-width: 0;
    font-size: 1.0625rem;
    color: var(--text-strong);
    overflow-wrap: anywhere;
  }
  .kv-note {
    margin-left: 0.4rem;
    font-size: 0.9rem;
    color: var(--text-muted);
  }
  .char-block {
    margin-top: 0.7rem;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    min-width: 0;
  }
  .char-block-title {
    font-size: 1.0625rem;
    font-weight: 600;
    color: var(--text-muted);
    margin: 0;
  }
  .char-text {
    font-size: 1.0625rem;
    line-height: 1.55;
    color: var(--text);
    /* Backstories and scene settings keep their config line breaks. */
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  .char-text.muted {
    color: var(--text-muted);
  }
  .char-list {
    margin: 0;
    padding-left: 1.15rem;
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    font-size: 1.0625rem;
    color: var(--text);
  }
  .char-list li {
    overflow-wrap: anywhere;
  }
  .chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    min-width: 0;
  }

  /* Back button */
  .back-btn {
    background: none;
    border: none;
    color: var(--accent);
    cursor: pointer;
    font-size: 1.0625rem;
    padding: 0;
    margin-bottom: 1.25rem;
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
  }
  .back-btn:hover {
    text-decoration: underline;
  }

  .detail-header {
    margin-bottom: 1.75rem;
  }
  .detail-header h1 {
    font-size: 1.45rem;
    font-weight: 700;
    margin: 0 0 0.6rem;
    color: var(--text-strong);
  }
  .detail-desc {
    font-size: 1.0625rem;
    color: var(--text-muted);
    line-height: 1.55;
    margin: 0 0 0.85rem;
  }
  .demonstrates-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    margin: 0 0 0.85rem;
  }
  .badges {
    display: flex;
    gap: 0.4rem;
    flex-wrap: wrap;
  }
  .detail-steps {
    font-size: 1.0625rem;
    color: var(--text-muted);
    font-style: italic;
    margin-top: 0.5rem;
  }
  .detail-step-engines {
    font-size: 1.0625rem;
    color: var(--text-muted);
    margin-top: 0.5rem;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.25rem;
  }
  .step-arrow {
    color: var(--text-muted);
    opacity: 0.5;
  }
  .step-engine {
    font-style: italic;
  }

  /* Section layout */
  .detail section {
    margin-bottom: 1.75rem;
  }

  /* Collapsible section header */
  .sec-hdr {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: none;
    border: none;
    border-bottom: 1px solid var(--border);
    padding: 0 0 0.45rem;
    margin: 0 0 0.65rem;
    cursor: pointer;
    text-align: left;
  }
  .sec-hdr:hover h2 {
    color: var(--text);
  }

  .detail section .sec-hdr h2 {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--text-muted);
    margin: 0;
    transition: color 0.12s;
  }

  .chevron {
    font-size: 1.0625rem;
    color: var(--text-muted);
    line-height: 1;
    transition: transform 0.18s;
  }
  .chevron.closed {
    transform: rotate(-90deg);
  }

  /* Collapsed section: tighten bottom margin */
  .detail
    section:has(.sec-hdr):not(:has(.runner-body)):not(:has(.section-desc)) {
    margin-bottom: 0.75rem;
  }

  /* Runner */
  .runner-body {
    display: flex;
    flex-direction: column;
    gap: 0.7rem;
  }
  .runner-fields {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .runner-field {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }
  .field-label {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .runner-body input[type='text'] {
    padding: 0.4rem 0.6rem;
    border: 1px solid var(--border);
    border-radius: 6px;
    font-size: 1.0625rem;
    font-family: ui-monospace, 'Cascadia Code', monospace;
    width: 100%;
    box-sizing: border-box;
    background: var(--bg-surface);
    color: var(--text);
  }
  .runner-body input[type='text']:disabled {
    opacity: 0.4;
  }
  .runner-body input[type='text']::placeholder {
    color: var(--text-muted);
  }
  .runner-body textarea {
    padding: 0.55rem 0.7rem;
    border: 1px solid var(--border);
    border-radius: 6px;
    font-size: 1.0625rem;
    font-family: ui-monospace, 'Cascadia Code', monospace;
    resize: vertical;
    width: 100%;
    box-sizing: border-box;
    line-height: 1.55;
    background: var(--bg-surface);
    color: var(--text);
  }
  .runner-body textarea:disabled {
    opacity: 0.4;
  }
  .runner-body textarea::placeholder {
    color: var(--text-muted);
  }

  .run-btn {
    padding: 0.45rem 1.1rem;
    background: var(--accent);
    color: #fff;
    border: none;
    border-radius: 6px;
    font-size: 1.0625rem;
    font-weight: 600;
    cursor: pointer;
    width: fit-content;
    transition: background 0.15s;
  }
  .run-btn:hover:not(:disabled) {
    background: #3a8ef0;
  }
  .run-btn:disabled {
    background: rgba(76, 158, 255, 0.3);
    cursor: not-allowed;
  }

  .runner-error {
    color: var(--fail);
    font-size: 1.0625rem;
    margin: 0;
  }

  /* Inline chat (chatter-family agents) */
  .inline-chat {
    height: 460px;
  }
  .chatter-link {
    color: var(--accent);
    text-decoration: none;
    font-weight: 600;
  }
  .chatter-link:hover {
    text-decoration: underline;
  }
  .reset-conv-btn {
    align-self: flex-start;
    padding: 0.35rem 0.85rem;
    border: 1px solid var(--border);
    border-radius: 6px;
    background: var(--bg-surface);
    color: var(--text-muted);
    font-size: 1.0625rem;
    cursor: pointer;
  }
  .reset-conv-btn:hover {
    background: var(--bg-raised);
    color: var(--text);
  }

  /* Output card */
  .output-card {
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }
  .output-card-hdr {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 0.85rem;
    background: var(--bg-raised);
    border-bottom: 1px solid var(--border);
  }
  .output-label {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .token-count {
    margin-left: auto;
    font-size: 1.0625rem;
    color: var(--text-muted);
  }

  /* Search box */
  .search-row {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 1.25rem;
  }
  .search-box {
    flex: 1;
    max-width: 480px;
    padding: 0.45rem 0.7rem;
    border: 1px solid var(--border);
    border-radius: 6px;
    font-size: 1.0625rem;
    background: var(--bg-surface);
    color: var(--text);
  }
  .search-box:focus {
    outline: none;
    border-color: var(--accent);
  }
  .search-box::placeholder {
    color: var(--text-muted);
  }
  .search-count {
    font-size: 1.0625rem;
    color: var(--text-muted);
  }

  /* Copy / download buttons */
  .card-actions {
    display: flex;
    gap: 0.4rem;
    margin-left: auto;
  }
  .block-actions {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 0.4rem;
  }
  .tool-btn {
    background: none;
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text-muted);
    font-size: 1.0625rem;
    padding: 0.15rem 0.55rem;
    cursor: pointer;
    white-space: nowrap;
  }
  .tool-btn:hover {
    background: var(--bg-surface);
    color: var(--text);
  }

  /* Loading bar */
  .loading-bar-wrap {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }
  .loading-bar-track {
    height: 3px;
    background: var(--border);
    border-radius: 2px;
    overflow: hidden;
    position: relative;
  }
  .loading-bar-fill {
    position: absolute;
    top: 0;
    left: 0;
    height: 100%;
    width: 35%;
    background: var(--accent);
    border-radius: 2px;
    animation: loading-slide 1.2s ease-in-out infinite;
  }
  @keyframes loading-slide {
    0% {
      left: -35%;
    }
    100% {
      left: 110%;
    }
  }
  .running-hint {
    font-size: 1.0625rem;
    color: var(--text-muted);
  }
  .raw-response {
    margin: 0;
    padding: 0.75rem 0.85rem;
    font-size: 1.0625rem;
    font-family: ui-monospace, 'Cascadia Code', monospace;
    white-space: pre-wrap;
    word-break: break-all;
    color: var(--fail);
    background: var(--bg-surface);
  }
  .output-table {
    width: 100%;
    border-collapse: collapse;
  }
  .output-table tr {
    border-bottom: 1px solid var(--border);
  }
  .output-table tr:last-child {
    border-bottom: none;
  }
  .out-key {
    padding: 0.45rem 0.85rem;
    font-size: 1.0625rem;
    font-weight: 600;
    color: var(--text-muted);
    width: 140px;
    white-space: nowrap;
    vertical-align: top;
    background: var(--bg-surface);
  }
  .out-val {
    padding: 0.45rem 0.85rem;
    font-size: 1.0625rem;
    color: var(--text);
    font-family: ui-monospace, 'Cascadia Code', monospace;
    word-break: break-all;
    background: var(--bg-surface);
  }
  .status-badge {
    display: inline-block;
    font-size: 1.0625rem;
    font-weight: 600;
    padding: 0.12rem 0.42rem;
    border-radius: 4px;
  }
  .s-pass {
    background: var(--pass-bg);
    color: var(--pass);
  }
  .s-fail {
    background: var(--fail-bg);
    color: var(--fail);
  }

  /* Existing code block styles */
  .code {
    background: var(--bg-raised);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 0.85rem 1rem;
    font-size: 1.0625rem;
    line-height: 1.55;
    overflow-x: auto;
    overflow-y: auto;
    white-space: pre;
    margin: 0;
    max-height: 300px;
    font-family: ui-monospace, 'Cascadia Code', 'Fira Code', monospace;
    color: var(--text);
    scrollbar-width: thin;
    scrollbar-color: var(--border) transparent;
  }
  .code::-webkit-scrollbar {
    width: 5px;
    height: 5px;
  }
  .code::-webkit-scrollbar-track {
    background: transparent;
  }
  .code::-webkit-scrollbar-corner {
    background: transparent;
  }
  .code::-webkit-scrollbar-thumb {
    background: var(--border);
    border-radius: 3px;
  }
  .code::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
  }

  .code.prompt {
    max-height: 220px;
  }
  .code.yaml-src {
    max-height: 340px;
  }

  .inline-code {
    background: var(--bg-raised);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.2rem 0.5rem;
    font-size: 1.0625rem;
    font-family: ui-monospace, monospace;
    color: var(--text);
  }

  /* Examples */
  .examples {
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }
  .example {
    background: var(--bg-raised);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 0.55rem 0.85rem;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }
  .ex-row {
    display: flex;
    gap: 0.65rem;
    align-items: baseline;
    font-size: 1.0625rem;
  }
  .ex-label {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
    min-width: 22px;
  }
  .ex-row code {
    font-family: ui-monospace, monospace;
    color: var(--text);
  }

  /* Pipeline steps breakdown */
  .steps-section {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
  }
  .steps-label {
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .steps-count {
    font-weight: 400;
    text-transform: none;
    letter-spacing: 0;
  }

  /* Tool-agent answer and trajectory */
  .answer-text {
    margin: 0;
    padding: 0.75rem 0.9rem;
    font-size: 1.0625rem;
    line-height: 1.6;
    color: var(--text);
    white-space: pre-wrap;
  }
  .tool-step-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.45rem 0.85rem;
    background: var(--bg-raised);
    border-bottom: 1px solid var(--border);
  }
  .tool-name {
    font-family: monospace;
    font-size: 1.0625rem;
    font-weight: 600;
    color: var(--text-strong);
  }
  .tool-iteration {
    margin-left: auto;
    font-size: 1.0625rem;
    color: var(--text-muted);
  }
  .tool-step-body {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    padding: 0.7rem 0.85rem;
  }
  .tool-io {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }
  .tool-result {
    margin: 0;
    padding: 0.5rem 0.65rem;
    background: var(--bg-raised);
    border-radius: 6px;
    font-family: monospace;
    font-size: 1.0625rem;
    white-space: pre-wrap;
    word-break: break-word;
    color: var(--text);
    overflow-x: auto;
  }

  /* A call the tool threw out. It reached the tool and got no
     answer back, so it must not read like an ordinary result. */
  .tool-step.rejected {
    border-color: var(--fail);
  }
  .tool-rejected {
    padding: 0.1rem 0.5rem;
    border-radius: 999px;
    background: var(--fail-bg);
    color: var(--fail);
    font-size: 0.9375rem;
    font-weight: 500;
  }
  .tool-result.rejected {
    background: var(--fail-bg);
    color: var(--fail);
  }

  .step-card {
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }
  .step-header {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.45rem 0.85rem;
    background: var(--bg-raised);
    border: none;
    border-bottom: 1px solid var(--border);
    text-align: left;
    cursor: pointer;
  }
  .step-header:hover {
    background: var(--bg-raised);
    filter: brightness(1.05);
  }
  .step-num {
    font-size: 1.0625rem;
    font-weight: 700;
    background: var(--accent);
    color: #fff;
    border-radius: 50%;
    width: 18px;
    height: 18px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .step-name {
    font-size: 1.0625rem;
    font-weight: 600;
    color: var(--text-strong);
  }
  .step-meta {
    margin-left: auto;
    font-size: 1.0625rem;
    color: var(--text-muted);
  }
  .step-body {
    display: flex;
    flex-direction: column;
  }
  .step-io {
    padding: 0.5rem 0.85rem;
    border-bottom: 1px solid var(--border);
  }
  .step-io:last-child {
    border-bottom: none;
  }
  .io-label {
    display: block;
    font-size: 1.0625rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--text-muted);
    margin-bottom: 0.35rem;
  }
</style>
