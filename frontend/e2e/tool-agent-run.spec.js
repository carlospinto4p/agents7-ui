// Tool agents on the Runner page.
//
// A tool agent has no `system_examples` and no output model, so the
// page must fall back to a free-text input for it and render the
// answer plus the tool-call trajectory instead of an output table.
// Asserts the rendered DOM, not just that a request was made.

import { test, expect } from '@playwright/test';
import { stubApi } from './_helpers.js';

const TOOL_AGENT = {
  name: 'store_assistant',
  display_name: 'StoreAssistant',
  agent_type: 'tool',
  provider: 'ollama',
  model: 'gemma4:12b',
  version: '1',
  description: 'Answers questions by calling catalog and stock tools.',
};

// The shape `/api/run` returns for a tool agent: a flat event list
// covering two calls across two iterations, then the answer.
const RUN_RESULT = {
  agent: 'StoreAssistant',
  answer: 'Yes — we have 8 blue mugs in stock at EUR 12.50 each.',
  thinking: null,
  error: null,
  output: null,
  raw_response: 'Yes — we have 8 blue mugs in stock at EUR 12.50 each.',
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
      result: '{"sku": "MUG-01", "unit_price_cents": 1250}',
    },
    {
      kind: 'tool_call',
      iteration: 1,
      name: 'check_stock',
      arguments: { sku: 'MUG-01' },
    },
    {
      kind: 'tool_result',
      iteration: 1,
      name: 'check_stock',
      result: '{"units": 8}',
    },
    { kind: 'answer', iteration: 2 },
  ],
  metrics: {
    tokens: 412,
    prompt_tokens: 300,
    total_duration: 2.4,
    cost_cents: null,
  },
};

async function stubRun(page, json) {
  await page.route('**/api/run/**', (route) => route.fulfill({ json }));
}

async function openRunner(page) {
  await page.goto('/#/runner');
  await expect(page.getByRole('heading', { name: /runner/i })).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await stubApi(page, { agents: [TOOL_AGENT] });
});

test('a tool agent gets a free-text input despite having no examples', async ({
  page,
}) => {
  await openRunner(page);

  // Without the tool fallback this agent lands in 'none' mode and
  // shows "No input schema found" with Run permanently disabled.
  const input = page.locator('textarea');
  await expect(input).toBeVisible();
  await expect(page.getByText('No input schema found')).toHaveCount(0);

  const run = page.getByRole('button', { name: 'Run', exact: true });
  await expect(run).toBeDisabled();
  await input.fill('Any blue mugs?');
  await expect(run).toBeEnabled();
});

test('the answer and the tool trajectory are rendered', async ({ page }) => {
  await stubRun(page, RUN_RESULT);
  await openRunner(page);

  await page.locator('textarea').fill('Any blue mugs?');
  await page.getByRole('button', { name: 'Run', exact: true }).click();

  // The free-text answer, under an "Answer" label rather than the
  // structured-output "Output" one.
  await expect(page.getByText(RUN_RESULT.answer)).toBeVisible();
  await expect(page.getByText('Answer', { exact: true })).toBeVisible();

  // Both calls appear, paired with the result that answered them.
  const trajectory = page.getByTestId('tool-trajectory');
  await expect(trajectory).toBeVisible();
  await expect(trajectory.locator('.tool-step')).toHaveCount(2);
  await expect(trajectory).toContainText('find_product');
  await expect(trajectory).toContainText('check_stock');
  await expect(trajectory).toContainText('{"sku": "MUG-01"');
  await expect(trajectory).toContainText('{"units": 8}');

  // Arguments are rendered per call, not dumped as one blob.
  await expect(trajectory).toContainText('query');
  await expect(trajectory).toContainText('blue mug');
});

test('a call the tool rejected is marked, not shown as a result', async ({
  page,
}) => {
  await stubRun(page, {
    ...RUN_RESULT,
    answer: 'Sorry, I could not find that product.',
    raw_response: 'Sorry, I could not find that product.',
    tool_steps: [
      {
        kind: 'tool_call',
        iteration: 0,
        name: 'find_product',
        arguments: { query: { type: 'string', value: 'blue mug' } },
      },
      {
        kind: 'tool_result',
        iteration: 0,
        name: 'find_product',
        result: 'Error: Invalid arguments for `find_product`',
        error: 'Invalid arguments for `find_product`',
      },
      { kind: 'answer', iteration: 1 },
    ],
  });
  await openRunner(page);

  await page.locator('textarea').fill('Any blue mugs?');
  await page.getByRole('button', { name: 'Run', exact: true }).click();

  const trajectory = page.getByTestId('tool-trajectory');
  const step = trajectory.locator('.tool-step');
  await expect(step).toHaveCount(1);

  // The badge, and the card carrying the failure class — without
  // them the page reads an "Error: ..." string as an ordinary
  // result, which is the string-sniffing the framework dropped.
  await expect(page.getByTestId('tool-rejected')).toBeVisible();
  await expect(step).toHaveClass(/rejected/);
  await expect(trajectory.locator('.tool-result.rejected')).toHaveCount(1);

  // The block is labelled Error rather than Result.
  await expect(trajectory).toContainText('Error');
  await expect(trajectory.getByText('Result', { exact: true })).toHaveCount(0);
});

test('a successful call carries no rejected marking', async ({ page }) => {
  await stubRun(page, RUN_RESULT);
  await openRunner(page);

  await page.locator('textarea').fill('Any blue mugs?');
  await page.getByRole('button', { name: 'Run', exact: true }).click();

  const trajectory = page.getByTestId('tool-trajectory');
  await expect(trajectory.locator('.tool-step')).toHaveCount(2);
  await expect(page.getByTestId('tool-rejected')).toHaveCount(0);
  await expect(trajectory.locator('.tool-result.rejected')).toHaveCount(0);
});

test('an exhausted loop shows the error and the calls it did make', async ({
  page,
}) => {
  await stubRun(page, {
    ...RUN_RESULT,
    answer: null,
    raw_response: null,
    parse_error: true,
    error: 'ToolAgent `StoreAssistant` exceeded 6 iterations.',
    tool_steps: RUN_RESULT.tool_steps.slice(0, 2),
    metrics: { ...RUN_RESULT.metrics, tokens: 0 },
  });
  await openRunner(page);

  await page.locator('textarea').fill('Any blue mugs?');
  await page.getByRole('button', { name: 'Run', exact: true }).click();

  await expect(page.getByText('loop error')).toBeVisible();
  await expect(page.getByText('exceeded 6 iterations')).toBeVisible();

  // The trajectory survives the error — it is what explains it.
  const trajectory = page.getByTestId('tool-trajectory');
  await expect(trajectory.locator('.tool-step')).toHaveCount(1);
  await expect(trajectory).toContainText('find_product');
});

test.describe('in a narrow window', () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true });

  test('the answer header wraps below the label, each item on one line', async ({
    page,
  }) => {
    await stubRun(page, {
      ...RUN_RESULT,
      metrics: { ...RUN_RESULT.metrics, cost_cents: 0.42 },
    });
    await openRunner(page);

    await page.locator('textarea').fill('Any blue mugs?');
    await page.getByRole('button', { name: 'Run', exact: true }).click();

    const header = page.locator('.output-card-header');
    const label = await header.locator('.output-label').boundingBox();
    const badge = header.locator('.status-badge');
    const meta = header.locator('.token-count');
    await expect(badge).toBeVisible();

    // The badge and the timing sit on a row of their own under
    // "ANSWER" instead of being squeezed beside it.
    const badgeBox = await badge.boundingBox();
    expect(badgeBox.y).toBeGreaterThanOrEqual(label.y + label.height);

    // Neither the badge nor the timing breaks over several lines.
    const lines = (el) =>
      el.evaluate((node) => {
        const range = document.createRange();
        range.selectNodeContents(node);
        return new Set(
          [...range.getClientRects()].map((r) => Math.round(r.top)),
        ).size;
      });
    expect(await lines(badge)).toBe(1);
    expect(await lines(meta)).toBe(1);

    // Keeping them on one line does not push them out of the card.
    const card = await header.boundingBox();
    for (const item of [badge, meta]) {
      const box = await item.boundingBox();
      expect(box.x + box.width).toBeLessThanOrEqual(card.x + card.width);
    }
  });
});
