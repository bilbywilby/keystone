import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const DIST_DIR = path.resolve('dist/hosted');
const PORT = Number(process.env.HOSTED_UI_PORT || 4173);
const BASE_URL = `http://127.0.0.1:${PORT}`;

const SAMPLE_REPORT_JSON = JSON.stringify(
  {
    record_id: 'CLM-2026-001',
    claim_summary: {
      dos_start: '2026-01-10',
      dos_end: '2026-01-10',
      billed_cents: 125000,
      allowed_cents: 64000,
      paid_cents: 51200,
      patient_resp_cents: 12800,
      disputed_delta_cents: 0,
    },
    findings: [],
  },
  null,
  2,
);

function startStaticCspServer() {
  const manifestPath = path.join(DIST_DIR, 'csp-manifest.json');
  let csp =
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";
  if (fs.existsSync(manifestPath)) {
    const parsed = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
    if (parsed.csp) csp = parsed.csp;
  }

  const serverScript = `
import functools, http.server, sys
root, csp = sys.argv[1], sys.argv[2]
class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Content-Security-Policy", csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()
    def log_message(self, *args):
        pass
handler = functools.partial(Handler, directory=root)
http.server.ThreadingHTTPServer(("127.0.0.1", ${PORT}), handler).serve_forever()
`;

  const proc = spawn('python3', ['-c', serverScript, DIST_DIR, csp], {
    stdio: ['ignore', 'ignore', 'pipe'],
  });

  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      proc.kill('SIGTERM');
      reject(new Error('Timed out waiting for hosted CSP test server'));
    }, 5000);

    const probe = async () => {
      try {
        const res = await fetch(`${BASE_URL}/index.html`);
        if (res.ok) {
          clearTimeout(timer);
          resolve(proc);
          return;
        }
      } catch {
        // retry until ready
      }
      setTimeout(probe, 100);
    };
    probe();
  });
}

test.describe('Hosted UI smoke & CSP checks', () => {
  let serverProc;

  test.beforeAll(async () => {
    if (!fs.existsSync(path.join(DIST_DIR, 'index.html'))) {
      throw new Error(`Missing ${DIST_DIR}/index.html. Run scripts/build_hosted_ui.py first.`);
    }
    serverProc = await startStaticCspServer();
  });

  test.afterAll(async () => {
    if (serverProc && !serverProc.killed) {
      serverProc.kill('SIGTERM');
    }
  });

  test('index.html: example load, JSON paste, copy, download, print, zero CSP violations', async ({
    page,
    context,
  }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => {});

    const cspViolations = [];
    const pageErrors = [];

    page.on('console', (msg) => {
      const text = msg.text();
      if (msg.type() === 'error' && /content security policy|csp/i.test(text)) {
        cspViolations.push(text);
      }
    });
    page.on('pageerror', (err) => pageErrors.push(err.message));

    // Stub window.print so headless Chromium does not block on print dialogs.
    await page.addInitScript(() => {
      window.__printCalls = 0;
      window.print = () => {
        window.__printCalls += 1;
      };
    });

    const response = await page.goto(`${BASE_URL}/index.html`, {
      waitUntil: 'domcontentloaded',
    });
    expect(response?.status()).toBe(200);
    expect(response?.headers()['content-security-policy']).toContain("script-src 'self'");
    expect(response?.headers()['content-security-policy']).not.toContain('unsafe-inline');

    // #moneyFlow should start hidden before any chart renders.
    const moneyFlow = page.locator('#moneyFlow');
    if ((await moneyFlow.count()) > 0) {
      await expect(moneyFlow).toBeHidden();
    }

    // 1. Load example
    const exampleBtn = page.getByRole('button', { name: /show example|load example/i }).first();
    await expect(exampleBtn).toBeVisible();
    await exampleBtn.click();
    if ((await moneyFlow.count()) > 0) {
      await expect(moneyFlow).toBeVisible();
    }

    // 2. Paste / fill JSON report input and load it.
    const jsonInput = page.locator('textarea, [data-testid="json-input"]').first();
    if ((await jsonInput.count()) > 0) {
      await jsonInput.fill(SAMPLE_REPORT_JSON);
      const loadPasteBtn = page.getByRole('button', { name: /load pasted json/i }).first();
      if ((await loadPasteBtn.count()) > 0) {
        await loadPasteBtn.click();
      }
    }

    // 3. Copy report
    const copyBtn = page.getByRole('button', { name: /copy report/i }).first();
    await expect(copyBtn).toBeVisible();
    await copyBtn.click();

    // Verify status message.
    const statusRegion = page.locator('[aria-live="polite"], [role="status"]').first();
    if ((await statusRegion.count()) > 0) {
      await expect(statusRegion).not.toHaveText('');
    }

    // 4. Download report
    const downloadBtn = page.getByRole('button', { name: /download report/i }).first();
    await expect(downloadBtn).toBeVisible();
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      downloadBtn.click(),
    ]);
    expect(download.suggestedFilename()).toMatch(/\.(json|txt|html|md)$/i);
    const downloadedPath = await download.path();
    expect(downloadedPath).toBeTruthy();
    const downloadedBytes = fs.readFileSync(downloadedPath);
    expect(downloadedBytes.byteLength).toBeGreaterThan(0);

    // 5. Print report
    const printBtn = page.getByRole('button', { name: /print/i }).first();
    if ((await printBtn.count()) > 0) {
      await printBtn.click();
      const printCalls = await page.evaluate(() => window.__printCalls);
      expect(printCalls).toBeGreaterThanOrEqual(1);
    }

    // 6. Clear resets state
    const clearBtn = page.getByRole('button', { name: /^clear$/i }).first();
    if ((await clearBtn.count()) > 0) {
      await clearBtn.click();
      if ((await moneyFlow.count()) > 0) {
        await expect(moneyFlow).toBeHidden();
      }
    }

    expect(cspViolations, `CSP violations:\n${cspViolations.join('\n')}`).toEqual([]);
    expect(pageErrors, `Page errors:\n${pageErrors.join('\n')}`).toEqual([]);
  });

  test('triage.html: sample render, EN/ES toggle, zero CSP/page errors', async ({ page }) => {
    const cspViolations = [];
    const pageErrors = [];

    page.on('console', (msg) => {
      if (msg.type() === 'error' && /content security policy|csp/i.test(msg.text())) {
        cspViolations.push(msg.text());
      }
    });
    page.on('pageerror', (err) => pageErrors.push(err.message));

    const response = await page.goto(`${BASE_URL}/triage.html`, {
      waitUntil: 'domcontentloaded',
    });
    expect(response?.status()).toBe(200);
    await expect(page.locator('body')).not.toBeEmpty();

    await page.getByRole('button', { name: /load sample/i }).first().click();
    await page.getByRole('button', { name: /show top 3/i }).first().click();
    await expect(page.locator('#blockers .card').first()).toBeVisible();
    await expect(page.locator('#variances .card').first()).toBeVisible();

    const titleBefore = await page.locator('#title').textContent();
    await page.getByRole('button', { name: /toggle language/i }).first().click();
    await expect(page.locator('#title')).not.toHaveText(titleBefore || '');
    await expect(page.locator('html')).toHaveAttribute('lang', 'es');

    expect(cspViolations, `CSP violations:\n${cspViolations.join('\n')}`).toEqual([]);
    expect(pageErrors, `Page errors:\n${pageErrors.join('\n')}`).toEqual([]);
  });

  test('404.html: loads under strict CSP with navigation links', async ({ page }) => {
    const pageErrors = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));

    const response = await page.goto(`${BASE_URL}/404.html`, { waitUntil: 'domcontentloaded' });
    expect(response?.status()).toBe(200);
    await expect(page.getByRole('heading', { name: /page not found/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /open bill checker/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /open top 3 triage/i })).toBeVisible();
    expect(pageErrors, `Page errors:\n${pageErrors.join('\n')}`).toEqual([]);
  });

  test('file:// parity: index.html loads and example works with no page errors', async ({ page }) => {
    const pageErrors = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));
    await page.addInitScript(() => {
      window.__printCalls = 0;
      window.print = () => { window.__printCalls += 1; };
    });

    const fileUrl = 'file://' + path.resolve('app/index.html');
    await page.goto(fileUrl, { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('button', { name: /show example/i }).first()).toBeVisible();
    await page.getByRole('button', { name: /show example/i }).first().click();

    const moneyFlow = page.locator('#moneyFlow');
    if ((await moneyFlow.count()) > 0) {
      await expect(moneyFlow).toBeVisible();
    }

    const printBtn = page.getByRole('button', { name: /print/i }).first();
    if ((await printBtn.count()) > 0) {
      await printBtn.click();
      const printCalls = await page.evaluate(() => window.__printCalls);
      expect(printCalls).toBeGreaterThanOrEqual(1);
    }

    expect(pageErrors, `Page errors:\n${pageErrors.join('\n')}`).toEqual([]);
  });
});
