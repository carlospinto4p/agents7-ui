// A read folder may hold a JSON file that is not a recording. The page
// shows the conversations and names what it left out.

import { test, expect } from '@playwright/test';
import { openRead } from './_reads.js';

test('a skipped file is named', async ({ page }) => {
  await openRead(page, [], { skipped: ['guard-verdicts.json', 'b.json'] });

  await expect(page.getByTestId('skipped')).toHaveText(
    'Not chat recordings, so not shown: guard-verdicts.json, b.json',
  );
});

test('nothing is said when nothing was skipped', async ({ page }) => {
  await openRead(page, [], { skipped: [] });

  await expect(page.getByTestId('skipped')).toHaveCount(0);
});
