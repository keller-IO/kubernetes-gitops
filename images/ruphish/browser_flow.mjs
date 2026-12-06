// Real-browser admin flow for the local pilot. Synthetic data only; prints one JSON report.
// The Python harness judges the report; this script only observes and records.
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const { chromium } = createRequire('/opt/e2e/')('playwright');
const base = 'http://127.0.0.1:3333';
const secret = (name) => readFileSync(`/secrets/${name}`, 'utf8');
const report = {
  steps: [], phase: 'start', campaign_id: null, error: null,
  page_errors: [], console_errors: [], csp_violations: [],
  failed_requests: [], http_errors: [], external_requests: [],
};
const kill = setTimeout(() => {
  report.error = 'Global browser flow timeout';
  console.log(JSON.stringify(report));
  process.exit(3);
}, 240_000);

function observe(page) {
  page.setDefaultTimeout(20_000);
  page.on('pageerror', (error) => report.page_errors.push(error.message.slice(0, 300)));
  page.on('console', (message) => {
    // Chromium's own HTTP failure line duplicates http_errors/failed_requests, which carry phase and path.
    if (message.type() === 'error' && !message.text().startsWith('Failed to load resource:')) {
      report.console_errors.push(message.text().slice(0, 300));
    }
  });
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (!['127.0.0.1:3333', '127.0.0.1:8081'].includes(url.host) && url.protocol !== 'data:') {
      report.external_requests.push(url.origin);
    }
  });
  page.on('requestfailed', (request) => {
    // Navigations started by the next step abort in-flight requests; that is not a failure.
    if (request.failure()?.errorText !== 'net::ERR_ABORTED') {
      report.failed_requests.push(`${new URL(request.url()).pathname} ${request.failure()?.errorText}`);
    }
  });
  page.on('response', (response) => {
    if (response.status() >= 400) {
      report.http_errors.push({
        phase: report.phase, status: response.status(),
        method: response.request().method(), path: new URL(response.url()).pathname,
      });
    }
  });
}

async function newPage(browser) {
  const context = await browser.newContext({ locale: 'en-US', timezoneId: 'UTC' });
  await context.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      console.error(`CSP violation: ${event.violatedDirective} ${event.blockedURI}`);
      window.__cspViolations = (window.__cspViolations || 0) + 1;
    });
  });
  const page = await context.newPage();
  observe(page);
  return page;
}

async function step(name, action) {
  report.phase = name;
  await action();
  report.steps.push(name);
}

async function login(page, password) {
  await page.goto(`${base}/login`);
  await page.getByRole('heading', { name: 'Sign in' }).waitFor();
  await page.getByLabel('Username').fill('admin');
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

async function heading(page, name) {
  await page.getByRole('heading', { name, exact: true, level: 1 }).waitFor();
}

async function create(page, path, button, fill) {
  await page.goto(`${base}${path}/new`);
  await fill();
  await page.getByRole('button', { name: button, exact: true }).last().click();
  await page.waitForURL(new RegExp(`${path}/\\d+$`));
}

async function countCsp(page) {
  report.csp_violations.push(...Array(await page.evaluate(() => window.__cspViolations || 0)).fill(page.url()));
}

const browser = await chromium.launch({ headless: true, args: ['--disable-dev-shm-usage'] });
try {
  const page = await newPage(browser);
  const name = (value) => page.getByLabel('Name', { exact: true }).fill(value);

  await step('bootstrap_login_requires_password_change', async () => {
    await login(page, secret('bootstrap'));
    await heading(page, 'Choose your password');
    await page.goto(`${base}/campaigns`);
    await heading(page, 'Choose your password');
  });
  await step('password_changed_in_ui', async () => {
    await page.getByLabel('New password', { exact: true }).fill(secret('changed'));
    await page.getByLabel('Confirm new password').fill(secret('changed'));
    await page.getByRole('button', { name: 'Save password' }).click();
    await heading(page, 'Dashboard');
  });
  await step('domain_created', () => create(page, '/domains', 'Create domain', async () => {
    await name('UI local pilot only');
    await page.getByLabel('Public origin').fill('http://127.0.0.1:8081');
  }));
  await step('group_created', () => create(page, '/groups', 'Create group', async () => {
    await name('synthetic-ui-group');
    await page.getByRole('button', { name: 'Add recipient' }).click();
    await page.getByLabel('Recipient 1 Email').fill('synthetic@example.test');
  }));
  await step('template_created', () => create(page, '/templates', 'Create email template', async () => {
    await name('UI pilot text');
    await page.getByLabel('Subject').fill('Synthetic pilot');
    await page.getByRole('textbox', { name: 'HTML source' })
      .fill('<p>Synthetic click-only test: <a href="{{.URL}}">link</a></p>');
    await page.getByLabel('Plain-text alternative').fill('Synthetic click-only test: {{.URL}}');
  }));
  await step('page_created', () => create(page, '/pages', 'Create landing page', async () => {
    await name('UI form-free page');
    await page.getByRole('textbox', { name: 'HTML source' }).fill('<h1>Synthetic pilot only</h1>');
  }));
  await step('sending_profile_created', () => create(page, '/smtp', 'Create sending profile', async () => {
    await name('UI disabled local discard');
    await page.getByLabel('SMTP host and port').fill('127.0.0.1:9');
    await page.getByLabel('Sender address').fill('training@example.test');
  }));
  await step('campaign_reviewed_without_tracking_or_mailer', async () => {
    await page.goto(`${base}/campaigns/new`);
    await page.getByLabel('Campaign name').fill('UI synthetic click-only pilot');
    await page.getByLabel(/synthetic-ui-group/).check();
    await page.getByRole('button', { name: 'Continue' }).click();
    await page.getByRole('heading', { name: 'Content and destination' }).waitFor();
    const pick = (label, option) => page.getByRole('combobox', { name: label }).selectOption({ label: option });
    await pick('Email template', 'UI pilot text');
    await pick('Sending profile', 'UI disabled local discard');
    await pick('Landing page', 'UI form-free page');
    await pick('Campaign origin', 'UI local pilot only (127.0.0.1)');
    await page.getByLabel('Track email opens').uncheck();
    await page.getByRole('button', { name: 'Continue' }).click();
    await page.getByRole('combobox', { name: 'Launch timing' }).waitFor();
    await page.getByRole('button', { name: 'Continue' }).click();
    await page.getByRole('heading', { name: 'Review', exact: true }).waitFor();
    const tracking = page.getByRole('region', { name: 'Submission tracking' });
    await tracking.getByText('Not tracked', { exact: true }).waitFor();
    await page.getByText('The mailer is disabled.', { exact: false }).waitFor();
  });
  await step('campaign_launched_without_delivery', async () => {
    await page.getByRole('button', { name: 'Launch campaign' }).click();
    await page.waitForURL(/\/campaigns\/\d+\/delivery$/);
    report.campaign_id = Number(new URL(page.url()).pathname.split('/')[2]);
    await page.getByText('Delivery processing is disabled in this process.').waitFor();
  });
  await countCsp(page);

  await step('bootstrap_password_rejected', async () => {
    const fresh = await newPage(browser);
    await login(fresh, secret('bootstrap'));
    await fresh.getByRole('alert').filter({ hasText: /./ }).first().waitFor();
    await heading(fresh, 'Sign in');
    await countCsp(fresh);
  });
  await step('changed_password_login', async () => {
    const fresh = await newPage(browser);
    await login(fresh, secret('changed'));
    await heading(fresh, 'Dashboard');
    await countCsp(fresh);
  });
} catch (error) {
  report.error = `${report.phase}: ${error.message.split('\n')[0].slice(0, 300)}`;
} finally {
  await browser.close();
  clearTimeout(kill);
}
console.log(JSON.stringify(report));
