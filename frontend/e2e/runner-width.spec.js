// On the Runner page only the inputs are capped at 700px.
//
// The form, the output card and the steps list each carried
// `max-width: 700px`, so on a wide window the agent description
// wrapped at 700px with the right half of the page empty. The
// owner chose (11th December 2026) to let the description, output
// and steps fill the column and keep the cap on the inputs alone.

import { test, expect } from '@playwright/test';
import { stubApi } from './_helpers.js';

const LONG = 'A description that goes on for a while. '.repeat(12);

const AGENT = {
  name: 'store_assistant',
  display_name: 'StoreAssistant',
  agent_type: 'tool',
  provider: 'ollama',
  model: 'gemma4:12b',
  version: '1',
  description: LONG,
};

const RUN_RESULT = {
  agent: 'StoreAssistant',
  answer: LONG,
  thinking: null,
  error: null,
  output: null,
  raw_response: LONG,
  parse_error: false,
  tool_steps: [
    {
      kind: 'tool_call',
      iteration: 0,
      name: 'find_product',
      arguments: { query: 'blue mug' },
    },
    {
      kind: 'tool_result',
      iteration: 0,
      name: 'find_product',
      result: '{"sku": "MUG-01"}',
    },
    { kind: 'answer', iteration: 1 },
  ],
  metrics: {
    tokens: 412,
    prompt_tokens: 300,
    total_duration: 2.4,
    cost_cents: null,
  },
};

test.use({ viewport: { width: 1920, height: 1080 } });

const width = async (locator) => (await locator.boundingBox()).width;

test('the description, output and steps fill the column', async ({ page }) => {
  await stubApi(page, { agents: [AGENT] });
  await page.route('**/api/run/**', (route) =>
    route.fulfill({ json: RUN_RESULT }),
  );
  await page.goto('/#/runner');

  await page.locator('textarea').fill('Any blue mugs?');
  await page.getByRole('button', { name: 'Run', exact: true }).click();
  await expect(page.locator('.output-card')).toBeVisible();

  const full = await width(page.locator('.setup'));
  expect(full).toBeGreaterThan(1000);
  for (const block of ['.agent-desc', '.output-card', '.steps-section']) {
    expect(await width(page.locator(block).first()), block).toBe(full);
  }
});

test('the inputs stay at 700px', async ({ page }) => {
  await stubApi(page, { agents: [AGENT] });
  await page.goto('/#/runner');

  await expect(page.locator('textarea')).toBeVisible();
  expect(await width(page.locator('textarea'))).toBeLessThanOrEqual(700);
});
