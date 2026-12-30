<script>
  import { onMount } from 'svelte';
  import { apiFetch } from '../lib/api.js';

  // Connects the phone app to the backend on AWS: the code holds its
  // address and its key, so neither is typed on the phone.

  /** @type {{ url: string, qr: string } | null} */
  let code = $state(null);
  /** @type {string | null} */
  let error = $state(null);

  async function load() {
    error = null;
    try {
      const r = await apiFetch('/api/phone');
      const body = await r.json();
      if (!r.ok) throw new Error(body.detail ?? `HTTP ${r.status}`);
      code = body;
    } catch (e) {
      error = e.message;
    }
  }

  onMount(load);
</script>

<h2>Phone</h2>
<p>
  In the agents7 app on your phone, tap <strong>Scan the QR code</strong> and point
  it here.
</p>

<div class="code">
  {#if code}
    <img src={code.qr} alt="QR code that connects the phone app" />
  {:else if error}
    <div>
      <p class="error">{error}</p>
      <button type="button" onclick={load}>Try again</button>
    </div>
  {:else}
    <p>Asking AWS…</p>
  {/if}
</div>

<p class="muted">
  {#if code}It connects to {code.url}.{/if}
  The code contains your API key: anyone who scans it can use your agents.
</p>

<style>
  h2 {
    margin: 0 0 0.35rem;
    color: var(--text-strong);
  }
  p {
    font-size: 1.0625rem;
    line-height: 1.6;
    overflow-wrap: anywhere;
  }
  /* Keeps its size while loading, so nothing moves when the code arrives. */
  .code {
    min-height: 20rem;
    margin: 1rem 0;
  }
  img {
    display: block;
    width: 20rem;
    max-width: 100%;
    border-radius: 0.55rem;
  }
  .error {
    color: var(--fail);
  }
  .muted {
    color: var(--text-muted);
  }
  button {
    padding: 0.35rem 0.9rem;
    border: 1px solid var(--border);
    border-radius: 4px;
    background: var(--bg-surface);
    color: var(--text);
    cursor: pointer;
    font-size: 1.0625rem;
  }
  button:hover {
    background: var(--bg-raised);
  }
</style>
