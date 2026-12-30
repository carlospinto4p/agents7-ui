<script>
  import { inApp } from '../lib/api.js';
  import AgentsFolder from './AgentsFolder.svelte';

  // Lateral navigation menu, mirroring the market_wrapper sidebar
  // style. Uses the project's CSS custom-property design tokens and
  // inline SVG icons (no icon dependency).

  let {
    page = 'home',
    name = '',
    version = '',
    ollamaStatus = 'checking',
    canStart = false,
    starting = false,
    onstart = () => {},
  } = $props();

  // ── Drag-to-resize ──────────────────────────────────────
  // Width is user-adjustable via the right-edge handle and
  // persisted across sessions in localStorage. Clamped so the
  // sidebar can never collapse below its icons+labels or grow
  // past a sensible share of the viewport.
  const MIN_WIDTH = 180;
  const MAX_WIDTH = 420;
  const DEFAULT_WIDTH = 300;
  const STORAGE_KEY = 'agents7.sidebarWidth';

  function loadWidth() {
    const raw = Number(localStorage.getItem(STORAGE_KEY));
    return raw >= MIN_WIDTH && raw <= MAX_WIDTH ? raw : DEFAULT_WIDTH;
  }

  let width = $state(loadWidth());
  let dragging = $state(false);

  function startResize(e) {
    e.preventDefault();
    dragging = true;
    const startX = e.clientX;
    const startW = width;
    document.body.style.userSelect = 'none';
    document.body.style.cursor = 'col-resize';

    const onMove = (ev) => {
      const next = startW + (ev.clientX - startX);
      width = Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, next));
    };
    const onUp = () => {
      dragging = false;
      document.body.style.userSelect = '';
      document.body.style.cursor = '';
      localStorage.setItem(STORAGE_KEY, String(width));
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  }

  function resetWidth() {
    width = DEFAULT_WIDTH;
    localStorage.setItem(STORAGE_KEY, String(width));
  }

  // Keyboard resizing: focus the handle and nudge with arrows.
  function onHandleKey(e) {
    const step = e.shiftKey ? 24 : 8;
    let next = width;
    if (e.key === 'ArrowLeft') next = width - step;
    else if (e.key === 'ArrowRight') next = width + step;
    else if (e.key === 'Home') next = MIN_WIDTH;
    else if (e.key === 'End') next = MAX_WIDTH;
    else return;
    e.preventDefault();
    width = Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, next));
    localStorage.setItem(STORAGE_KEY, String(width));
  }

  // ── Phone menu ──────────────────────────────────────────
  // Below 640px the sidebar leaves the layout: a top bar shows the
  // page name and a menu button, and the sidebar slides in over the
  // page as a drawer. Picking a page, the backdrop or Escape closes it.
  let menuOpen = $state(false);

  function onWindowKey(e) {
    if (e.key === 'Escape' && menuOpen) menuOpen = false;
  }

  // Each nav item carries the SVG inner markup for its icon (24x24,
  // stroke-based to match a clean line-icon look).
  const nav = [
    {
      key: 'home',
      label: 'Home',
      icon: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    },
    {
      key: 'catalog',
      label: 'Catalog',
      icon: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    },
    {
      key: 'classes',
      label: 'Classes',
      icon: '<rect x="9" y="2" width="6" height="5" rx="1"/><rect x="2" y="17" width="6" height="5" rx="1"/><rect x="16" y="17" width="6" height="5" rx="1"/><path d="M12 7v4M5 17v-2a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v2"/>',
    },
    {
      key: 'runner',
      label: 'Runner',
      icon: '<polygon points="6 3 20 12 6 21 6 3"/>',
    },
    {
      key: 'chatter',
      label: 'Chatter',
      icon: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    },
    {
      key: 'engine',
      label: 'Engine',
      icon: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    },
    {
      key: 'eval',
      label: 'Eval',
      icon: '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
    },
    {
      key: 'reads',
      label: 'Reads',
      icon: '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    },
  ];

  const pageLabel = $derived(
    nav.find((item) => item.key === page)?.label ?? 'agents7',
  );
</script>

<svelte:window onkeydown={onWindowKey} />

<header class="topbar">
  <button
    type="button"
    class="menu-btn"
    aria-label="Open menu"
    aria-expanded={menuOpen}
    aria-controls="app-sidebar"
    onclick={() => (menuOpen = true)}
  >
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      aria-hidden="true"
    >
      <path d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  </button>
  <span class="topbar-title">{pageLabel}</span>
  <span
    class="topbar-status"
    class:up={ollamaStatus === 'up'}
    class:down={ollamaStatus === 'down'}
    title="Ollama: {ollamaStatus}"
    role="img"
    aria-label="Ollama: {ollamaStatus}"
  ></span>
</header>

{#if menuOpen}
  <button
    type="button"
    class="backdrop"
    aria-label="Close menu"
    onclick={() => (menuOpen = false)}
  ></button>
{/if}

<aside
  id="app-sidebar"
  class="sidebar"
  class:dragging
  class:open={menuOpen}
  style="width: {width}px"
>
  <div class="brand">
    <div class="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 32 32" fill="none">
        <path
          d="M6 22 L11 10 L16 18 L21 12 L26 22"
          stroke="currentColor"
          stroke-width="2.4"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <circle cx="26" cy="22" r="1.8" fill="currentColor" />
      </svg>
    </div>
    <div class="brand-text">
      <div class="brand-name">{name || 'agents7'}</div>
      <div class="brand-sub">{version ? `v${version}` : ''}</div>
    </div>
  </div>

  <nav class="nav">
    {#each nav as item (item.key)}
      {@const active = page === item.key}
      <a
        href={`#/${item.key}`}
        class="nav-item"
        class:active
        aria-current={active ? 'page' : undefined}
        aria-label={item.label}
        title={item.label}
        onclick={() => (menuOpen = false)}
      >
        <svg
          class="nav-icon"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width={active ? 2.2 : 1.8}
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          {@html item.icon}
        </svg>
        <span class="nav-label">{item.label}</span>
        {#if active}
          <span class="nav-dot"></span>
        {/if}
      </a>
    {/each}
  </nav>

  {#if inApp}
    <AgentsFolder />
  {/if}

  <div class="engine-block">
    <div
      class="ollama-pill"
      class:up={ollamaStatus === 'up'}
      class:down={ollamaStatus === 'down'}
      title="Ollama: {ollamaStatus}"
    >
      <span class="dot"></span>
      <span class="pill-label">Ollama</span>
    </div>
    {#if ollamaStatus === 'down' && canStart}
      <button class="start-btn" onclick={() => onstart()} disabled={starting}>
        {starting ? 'Starting…' : 'Start'}
      </button>
    {/if}
  </div>

  <!-- Right-edge grab strip: drag to resize, arrows to nudge,
       double-click to reset. A native button is interactive and
       focusable, so it needs no role/tabindex a11y overrides. -->
  <button
    type="button"
    class="resize-handle"
    aria-label="Resize sidebar"
    onmousedown={startResize}
    ondblclick={resetWidth}
    onkeydown={onHandleKey}
  ></button>
</aside>

<style>
  .sidebar {
    position: relative;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    height: 100%;
    border-right: 1px solid var(--border);
    background: var(--bg-surface);
  }

  /* ── Resize handle ──────────────────────────────────── */
  .resize-handle {
    position: absolute;
    top: 0;
    right: -3px;
    width: 6px;
    height: 100%;
    padding: 0;
    border: none;
    background: transparent;
    appearance: none;
    cursor: col-resize;
    z-index: 5;
    transition: background 0.12s ease;
  }
  .resize-handle:hover,
  .sidebar.dragging .resize-handle {
    background: var(--accent-dim);
  }
  .resize-handle:focus-visible {
    outline: none;
    background: var(--accent);
  }

  /* ── Brand ──────────────────────────────────────────── */
  .brand {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding: 1.1rem 1.15rem;
  }
  .brand-mark {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 2.15rem;
    height: 2.15rem;
    border-radius: 0.6rem;
    color: var(--accent);
    background: var(--accent-dim);
    border: 1px solid var(--accent);
    flex-shrink: 0;
  }
  .brand-mark svg {
    width: 1.2rem;
    height: 1.2rem;
  }
  .brand-text {
    line-height: 1.2;
    min-width: 0;
  }
  .brand-name {
    font-weight: 700;
    font-size: 1.3rem;
    letter-spacing: -0.4px;
    color: var(--text-strong);
  }
  .brand-sub {
    font-family: ui-monospace, 'Cascadia Code', monospace;
    font-size: 1.0625rem;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* ── Nav ────────────────────────────────────────────── */
  .nav {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    flex: 1;
    padding: 0.4rem 0.6rem;
    overflow-y: auto;
  }
  .nav-item {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.5rem 0.7rem;
    border-radius: 0.55rem;
    color: var(--text-muted);
    font-size: 1.0625rem;
    text-decoration: none;
    border: 1px solid transparent;
    transition:
      background 0.12s ease,
      color 0.12s ease;
  }
  .nav-item:hover {
    background: var(--bg-raised);
    color: var(--text-strong);
    text-decoration: none;
  }
  .nav-item.active {
    background: var(--accent-dim);
    color: var(--accent);
    border-color: var(--accent);
    font-weight: 600;
  }
  .nav-icon {
    width: 1.15rem;
    height: 1.15rem;
    flex-shrink: 0;
  }
  .nav-dot {
    margin-left: auto;
    width: 0.4rem;
    height: 0.4rem;
    border-radius: 50%;
    background: var(--accent);
    flex-shrink: 0;
  }

  /* ── Engine status ──────────────────────────────────── */
  .engine-block {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.85rem 1.15rem;
    border-top: 1px solid var(--border);
  }
  .ollama-pill {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    font-size: 1.0625rem;
    color: var(--neutral);
    padding: 0.2rem 0.55rem;
    border-radius: 10px;
    background: var(--neutral-bg);
    border: 1px solid transparent;
    user-select: none;
  }
  .ollama-pill.up {
    color: var(--pass);
    background: var(--pass-bg);
  }
  .ollama-pill.down {
    color: var(--fail);
    background: var(--fail-bg);
  }
  .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
    flex-shrink: 0;
  }
  .start-btn {
    border: 1px solid var(--accent);
    background: var(--accent-dim);
    color: var(--accent);
    font-size: 1.0625rem;
    font-weight: 600;
    padding: 0.2rem 0.7rem;
    border-radius: 10px;
    cursor: pointer;
  }
  .start-btn:hover:not(:disabled) {
    background: var(--accent);
    color: var(--bg);
  }
  .start-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  /* ── Phone: top bar and drawer ─────────────────────── */
  .topbar,
  .backdrop {
    display: none;
  }

  @media (max-width: 640px) {
    .topbar {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      flex-shrink: 0;
      height: 3.25rem;
      padding: 0 0.5rem;
      padding-top: env(safe-area-inset-top);
      box-sizing: content-box;
      border-bottom: 1px solid var(--border);
      background: var(--bg-surface);
    }
    .menu-btn {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 3rem;
      height: 3rem;
      padding: 0;
      border: none;
      border-radius: 0.55rem;
      background: transparent;
      color: var(--text-strong);
      cursor: pointer;
    }
    .menu-btn:hover,
    .menu-btn:focus-visible {
      background: var(--bg-raised);
    }
    .menu-btn svg {
      width: 1.4rem;
      height: 1.4rem;
    }
    .topbar-title {
      flex: 1;
      min-width: 0;
      font-weight: 700;
      font-size: 1.2rem;
      color: var(--text-strong);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .topbar-status {
      width: 0.6rem;
      height: 0.6rem;
      margin: 0 0.9rem;
      border-radius: 50%;
      background: var(--neutral);
      flex-shrink: 0;
    }
    .topbar-status.up {
      background: var(--pass);
    }
    .topbar-status.down {
      background: var(--fail);
    }

    .backdrop {
      display: block;
      position: fixed;
      inset: 0;
      z-index: 40;
      padding: 0;
      border: none;
      background: rgba(0, 0, 0, 0.55);
      cursor: default;
    }

    /* The dragged width is an inline style, so the drawer has to
       override it. The stored width is untouched and comes back as
       soon as the window is wide again. */
    .sidebar {
      position: fixed;
      top: 0;
      bottom: 0;
      left: 0;
      z-index: 50;
      width: min(18rem, 85vw) !important;
      height: auto;
      padding-top: env(safe-area-inset-top);
      padding-bottom: env(safe-area-inset-bottom);
      transform: translateX(-100%);
      visibility: hidden;
      transition:
        transform 0.2s ease,
        visibility 0.2s;
      box-shadow: 0 0 24px rgba(0, 0, 0, 0.5);
    }
    .sidebar.open {
      transform: none;
      visibility: visible;
    }
    .resize-handle {
      display: none;
    }
    .nav-item {
      padding: 0.75rem 0.8rem;
    }
  }

  @media (max-width: 640px) and (prefers-reduced-motion: reduce) {
    .sidebar {
      transition: none;
    }
  }
</style>
