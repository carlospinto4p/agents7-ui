// A failed /api/info is logged with console.warn, so the console says
// why the sidebar shows no version.

import { test, expect } from '@playwright/test';
import { stubApi } from './_helpers.js';

async function warningsWhile(page, fail) {
  const warnings = [];
  page.on('console', (msg) => {
    if (msg.type() === 'warning') warnings.push(msg.text());
  });
  await stubApi(page);
  await page.route('**/api/info', fail);
  await page.goto('/');
  await expect(page.locator('.brand-sub')).toHaveText('');
  await expect
    .poll(() => warnings.find((w) => w.includes('/api/info')))
    .toBeTruthy();
  return warnings.find((w) => w.includes('/api/info'));
}

test('an error response from /api/info is logged', async ({ page }) => {
  const warning = await warningsWhile(page, (route) =>
    route.fulfill({ status: 500, body: 'boom' }),
  );
  expect(warning).toContain('HTTP 500');
});

test('a network error on /api/info is logged', async ({ page }) => {
  const warning = await warningsWhile(page, (route) => route.abort());
  expect(warning).toContain('Could not load /api/info');
});

test('a working /api/info logs no warning', async ({ page }) => {
  const warnings = [];
  page.on('console', (msg) => {
    if (msg.type() === 'warning') warnings.push(msg.text());
  });
  await stubApi(page);
  await page.goto('/');
  await expect(page.locator('.brand-sub')).toHaveText('v0.0.0-test');
  expect(warnings.filter((w) => w.includes('/api/info'))).toEqual([]);
});
