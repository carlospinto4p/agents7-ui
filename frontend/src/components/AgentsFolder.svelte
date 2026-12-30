<script>
  import { onMount } from 'svelte';
  import { invoke } from '@tauri-apps/api/core';

  // The folder the desktop app lists agents from, and the button that
  // changes it. In a browser the backend's `CATALOG_PATH` decides.

  let folder = $state('');
  let error = $state('');

  const name = $derived(folder.split(/[\\/]/).filter(Boolean).pop());

  onMount(async () => {
    try {
      folder = (await invoke('agents_folder')) ?? '';
    } catch (e) {
      error = String(e);
    }
  });

  async function choose() {
    error = '';
    try {
      // A new backend serves the new folder, so every page starts over.
      if (await invoke('choose_agents_folder')) location.reload();
    } catch (e) {
      error = String(e);
    }
  }
</script>

<div class="folder">
  <button type="button" onclick={choose} title={folder || undefined}>
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.8"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path
        d="M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"
      />
    </svg>
    <span>{name ? `Agents: ${name}` : 'Choose agents folder'}</span>
  </button>
  {#if error}
    <p role="alert">{error}</p>
  {/if}
</div>

<style>
  .folder {
    padding: 0.6rem;
    border-top: 1px solid var(--border);
  }
  button {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    width: 100%;
    padding: 0.5rem 0.7rem;
    border: none;
    border-radius: 0.55rem;
    background: transparent;
    color: var(--text-muted);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  button:hover,
  button:focus-visible {
    background: var(--bg-raised);
    color: var(--text-strong);
  }
  svg {
    width: 1.15rem;
    height: 1.15rem;
    flex-shrink: 0;
  }
  span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  p {
    padding: 0.3rem 0.7rem;
    color: var(--fail);
    overflow-wrap: anywhere;
  }
</style>
