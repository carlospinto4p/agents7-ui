// The page inside the desktop app: it asks the app where the backend is,
// and sends every request there with the key it was given.
//
// The app's side (`src-tauri/src/lib.rs`) is stubbed the way Tauri exposes
// it to a page. What the real window draws is checked with
// `scripts/headless_shot.sh`.

import { test, expect } from '@playwright/test';
import { AGENT, stubApi } from './_helpers.js';

const BACKEND = 'http://127.0.0.1:59999';

/**
 * Stand in for the app. `answers` maps a command to what it returns; an
 * `Error` makes it fail. The calls are kept in `window.calls`.
 */
async function stubApp(page, answers = {}) {
  const all = {
    backend: { url: BACKEND, key: 'test-key' },
    agents_folder: null,
    choose_agents_folder: false,
    save_text: true,
    ...answers,
  };
  const plain = Object.fromEntries(
    Object.entries(all).map(([name, answer]) => [
      name,
      answer instanceof Error ? { fails: answer.message } : { answer },
    ]),
  );
  await page.addInitScript((commands) => {
    const w = /** @type {any} */ (window);
    w.isTauri = true;
    w.calls = [];
    w.__TAURI_INTERNALS__ = {
      invoke: async (name, args) => {
        w.calls.push([name, args]);
        if (commands[name].fails) throw commands[name].fails;
        return commands[name].answer;
      },
    };
  }, plain);
}

const calls = (page, name) =>
  page.evaluate(
    (n) => /** @type {any} */ (window).calls.filter(([c]) => c === n),
    name,
  );

test('asks the backend of the app, with its key', async ({ page }) => {
  await stubApi(page, { agents: [{ ...AGENT, source: 'catalog' }] });
  await stubApp(page);
  const asked = page.waitForRequest((r) => r.url().endsWith('/api/catalog'));

  await page.goto('/#/catalog');

  const request = await asked;
  expect(request.url()).toBe(`${BACKEND}/api/catalog`);
  expect(request.headers().authorization).toBe('Bearer test-key');
  await expect(page.getByText('Test Chatter')).toBeVisible();
  // One backend serves every request of the page.
  expect(await calls(page, 'backend')).toHaveLength(1);
});

test('says why the backend did not start', async ({ page }) => {
  await stubApi(page);
  await stubApp(page, { backend: new Error('`uv` was not found') });

  await page.goto('/#/home');

  await expect(page.locator('main')).toContainText('`uv` was not found');
});

test('shows the agents folder, and starts over with a new one', async ({
  page,
}) => {
  await stubApi(page);
  await stubApp(page, {
    agents_folder: '/some/where/my_agents',
    choose_agents_folder: true,
  });
  await page.goto('/#/home');
  const button = page.getByRole('button', { name: 'Agents: my_agents' });
  await expect(button).toHaveAttribute('title', '/some/where/my_agents');

  const reloaded = page.waitForEvent('load');
  await button.click();
  await reloaded;
});

test('without a folder the button asks for one', async ({ page }) => {
  await stubApi(page);
  await stubApp(page);
  await page.goto('/#/home');

  await page.getByRole('button', { name: 'Choose agents folder' }).click();

  expect(await calls(page, 'choose_agents_folder')).toHaveLength(1);
});

test('a browser shows no folder button', async ({ page }) => {
  await stubApi(page);
  await page.goto('/#/home');

  await expect(page.locator('aside.sidebar')).toBeVisible();
  await expect(page.getByRole('button', { name: /agents/i })).toHaveCount(0);
});

test('downloads go through the save window', async ({ page }) => {
  await stubApi(page);
  await stubApp(page);
  await page.goto('/');

  await page.evaluate(async () => {
    const path = '/src/lib/format.js';
    const { downloadJson } = await import(path);
    downloadJson('out.json', { a: 1 });
  });

  expect(await calls(page, 'save_text')).toEqual([
    ['save_text', { name: 'out.json', text: '{\n  "a": 1\n}' }],
  ]);
});

test('the page declares itself dark', async ({ page }) => {
  // The app's webview draws dropdowns white otherwise. Chromium does not,
  // so only the declaration can be tested here.
  await stubApi(page);
  await page.goto('/');

  const scheme = await page.evaluate(
    () => getComputedStyle(document.documentElement).colorScheme,
  );
  expect(scheme).toBe('dark');
});
