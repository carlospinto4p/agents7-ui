<script>
  import { onMount } from 'svelte';
  import Sidebar from './components/Sidebar.svelte';
  import Home from './pages/Home.svelte';
  import Catalog from './pages/Catalog.svelte';
  import Classes from './pages/Classes.svelte';
  import Runner from './pages/Runner.svelte';
  import Chatter from './pages/Chatter.svelte';
  import Engine from './pages/Engine.svelte';
  import Eval from './pages/Eval.svelte';
  import Reads from './pages/Reads.svelte';
  import Phone from './pages/Phone.svelte';
  import { apiFetch } from './lib/api.js';

  let page = $state(getPage());
  let ollamaStatus = $state('checking');
  let canStart = $state(false);
  let starting = $state(false);
  let appName = $state('');
  let appVersion = $state('');

  function getPage() {
    // A page may carry a query after its path (`#/reads?read=…`),
    // which is its own business and not part of the page name.
    const path = window.location.hash.replace('#/', '').split('?')[0];
    return path.split('/')[0] || 'home';
  }

  $effect(() => {
    const onHashChange = () => {
      page = getPage();
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  });

  async function checkOllama() {
    try {
      const r = await apiFetch('/api/engine/status');
      const data = await r.json();
      ollamaStatus = data.available ? 'up' : 'down';
      canStart = !!data.can_start;
    } catch {
      ollamaStatus = 'down';
    }
  }

  async function startOllama() {
    if (starting) return;
    starting = true;
    try {
      // The endpoint blocks until Ollama is ready (or times out),
      // so a single status refresh afterwards is enough.
      await apiFetch('/api/engine/start', { method: 'POST' });
      await checkOllama();
    } catch {
      // leave status as-is; the pill keeps polling
    } finally {
      starting = false;
    }
  }

  onMount(() => {
    checkOllama();
    const id = setInterval(checkOllama, 30000);
    return () => clearInterval(id);
  });

  $effect(() => {
    apiFetch('/api/info')
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data) => {
        appName = data.name ?? '';
        appVersion = data.version ?? '';
      })
      .catch((err) => {
        console.warn('Could not load /api/info:', err);
      });
  });
</script>

<div class="shell">
  <Sidebar
    {page}
    name={appName}
    version={appVersion}
    {ollamaStatus}
    {canStart}
    {starting}
    onstart={startOllama}
  />
  <main>
    <div class="content">
      {#if page === 'home'}
        <Home />
      {:else if page === 'catalog'}
        <Catalog />
      {:else if page === 'classes'}
        <Classes />
      {:else if page === 'runner'}
        <Runner />
      {:else if page === 'chatter'}
        <Chatter />
      {:else if page === 'engine'}
        <Engine />
      {:else if page === 'eval'}
        <Eval />
      {:else if page === 'reads'}
        <Reads />
      {:else if page === 'phone'}
        <Phone />
      {:else}
        <p>Page not found.</p>
      {/if}
    </div>
  </main>
</div>

<style>
  .shell {
    display: flex;
    height: 100vh;
    height: 100dvh;
    width: 100%;
    overflow: hidden;
  }
  main {
    flex: 1;
    min-width: 0;
    overflow-y: auto;
  }
  .content {
    padding: 1.5rem;
    width: 100%;
    max-width: 1400px;
    margin: 0 auto;
  }
  /* Narrow window: the sidebar's top bar sits above the page, and the
     sidebar itself becomes a drawer outside the layout. */
  @media (max-width: 640px) {
    .shell {
      flex-direction: column;
    }
    main {
      flex: 1;
      min-height: 0;
    }
    .content {
      padding: 0.75rem;
    }
  }
</style>
