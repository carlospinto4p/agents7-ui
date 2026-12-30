import { invoke } from '@tauri-apps/api/core';

/** @type {Promise<{ url: string, key: string }> | null} */
let backend = null;

/**
 * `fetch` for the backend's addresses, such as `/api/catalog`.
 *
 * The app starts the backend (`src-tauri/src/backend.rs`), on a port and
 * with a key that change each time.
 *
 * @param {string} path
 * @param {RequestInit} [init]
 */
export async function apiFetch(path, init = {}) {
  backend ??= invoke('backend');
  try {
    const { url, key } = await backend;
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${key}`);
    return await fetch(url + path, { ...init, headers });
  } catch (e) {
    // It may have stopped: the next request asks where it is again.
    backend = null;
    throw e instanceof Error ? e : new Error(String(e));
  }
}
