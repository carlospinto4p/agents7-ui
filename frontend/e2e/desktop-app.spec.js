// The page inside the desktop app: it asks the app where the backend is,
// and sends every request there with the key it was given.
//
// The app's side (`src-tauri/src/lib.rs`) is stubbed the way Tauri exposes
// it to a page. What the real window draws is checked with
// `scripts/headless_shot.sh`.

import { test, expect } from '@playwright/test';
import { AGENT, BACKEND, stubApi, stubApp } from './_helpers.js';

const calls = (page, name) =>
  page.evaluate(
    (n) => /** @type {any} */ (window).calls.filter(([c]) => c === n),
    name,
  );

test('asks the backend of the app, with its key', async ({ page }) => {
  await stubApi(page, { agents: [{ ...AGENT, source: 'catalog' }] });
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
  await page.goto('/#/home');

  await page.getByRole('button', { name: 'Choose agents folder' }).click();

  expect(await calls(page, 'choose_agents_folder')).toHaveLength(1);
});

test('downloads go through the save window', async ({ page }) => {
  await stubApi(page);
  await page.route('**/api/chat/start/**', (route) =>
    route.fulfill({ json: { session_id: 'sess-1' } }),
  );
  await page.route('**/api/chat/*/stream', (route) =>
    route.fulfill({
      contentType: 'text/event-stream',
      body: 'data: {"delta": "buenas"}\n\nevent: done\ndata: {}\n\n',
    }),
  );
  await page.goto('/#/chatter');
  await page.locator('.input-row textarea').fill('hola');
  await page.locator('.send-btn').click();
  await expect(page.locator('.bubble.assistant .bubble-text')).toHaveText(
    'buenas',
  );

  await page.getByRole('button', { name: 'Transcript' }).click();

  const saved = await calls(page, 'save_text');
  expect(saved).toHaveLength(1);
  const { name, text } = saved[0][1];
  expect(name).toBe('chat-test_chatter.json');
  expect(JSON.parse(text)).toMatchObject([
    { role: 'user', text: 'hola' },
    { role: 'assistant', text: 'buenas' },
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
