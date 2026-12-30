// The page whose QR code connects the phone app to the backend on AWS.

import { test, expect } from '@playwright/test';
import { stubApi } from './_helpers.js';

const URL = 'https://example.lambda-url.eu-west-2.on.aws';
const QR =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/%3E";

test('shows the code, opened from the sidebar', async ({ page }) => {
  await stubApi(page);
  await page.route('**/api/phone', (route) =>
    route.fulfill({ json: { url: URL, qr: QR } }),
  );
  await page.goto('/#/home');

  await page.getByRole('link', { name: 'Phone' }).click();

  await expect(
    page.getByRole('img', { name: 'QR code that connects the phone app' }),
  ).toHaveAttribute('src', QR);
  await expect(page.locator('main')).toContainText(URL);
});

test('says why there is no code, and tries again', async ({ page }) => {
  await stubApi(page);
  let fails = true;
  await page.route('**/api/phone', (route) =>
    fails
      ? route.fulfill({
          status: 502,
          json: { detail: 'AWS did not answer: no credentials' },
        })
      : route.fulfill({ json: { url: URL, qr: QR } }),
  );
  await page.goto('/#/phone');
  await expect(page.locator('main')).toContainText('no credentials');

  fails = false;
  await page.getByRole('button', { name: 'Try again' }).click();

  await expect(page.getByRole('img', { name: /QR code/ })).toBeVisible();
});
