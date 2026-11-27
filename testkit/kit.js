// ticket-team testkit — afspeelcode voor scenario's. Wordt door scripts/tt-scenario.py in een zelfstandig script
// ingebed en via browser_run_code_unsafe (parameter `filename`) in de Playwright-server afgespeeld. Er is daar geen
// require of fs: alles wat nodig is, staat in dit bestand of in de ingebedde SCENARIOS/CONFIG.
//
// Elk scenario draait in een verse browsercontext (geen achtergebleven login of winkelwagen). Een navigatie van het
// hoofdframe naar een host die niet lokaal is, wordt afgebroken vóór het verzoek vertrekt; productie ziet dus niets.
// De uitvoer is compact JSON: per scenario geslaagd of de eerste gefaalde stap met foutmelding, URL en screenshot.

// Sleutels die een stap verfijnen; de overige sleutel is het soort stap.
const MODIFIERS = ['desc', 'value', 'timeout', 'as', 'store', 'min', 'max', 'eq', 'fullPage', 'allowStatus', 'element', 'on'];
const LOCAL = /(^|\.)(localhost|test|local)$|^127\.0\.0\.1$/;

function hostAllowed(host, config) {
  const bare = host.replace(/:\d+$/, '');
  if (LOCAL.test(bare)) return true;
  if ((config.hosts || []).includes(bare)) return true;
  return config.readonly && (config.remoteHosts || []).includes(bare);
}

function locator(page, spec) {
  if (typeof spec === 'string') spec = { text: spec };
  let scope = page;
  if (spec.within) scope = page.locator(spec.within).first();
  let loc;
  if (spec.role) loc = scope.getByRole(spec.role, spec.name !== undefined ? { name: spec.name, exact: !!spec.exact } : {});
  else if (spec.label) loc = scope.getByLabel(spec.label, { exact: !!spec.exact });
  else if (spec.placeholder) loc = scope.getByPlaceholder(spec.placeholder, { exact: !!spec.exact });
  else if (spec.testid) loc = scope.getByTestId(spec.testid);
  else if (spec.text) loc = scope.getByText(spec.text, { exact: !!spec.exact });
  else if (spec.css) loc = scope.locator(spec.css);
  else throw new Error('onbekende locator: ' + JSON.stringify(spec));
  return spec.nth !== undefined ? loc.nth(spec.nth) : loc.first();
}

function describe(step) {
  const key = Object.keys(step).find(k => !MODIFIERS.includes(k));
  const val = step[key];
  return step.desc || `${key} ${typeof val === 'string' ? val : JSON.stringify(val)}`.slice(0, 120);
}

function baseFor(config, scenario, store) {
  const name = store || scenario.store;
  if (name && config.stores && config.stores[name]) return config.stores[name].replace(/\/$/, '');
  return (scenario.base || config.baseUrl || '').replace(/\/$/, '');
}

function absolute(config, scenario, url, store) {
  if (/^https?:\/\//.test(url)) return url;
  return baseFor(config, scenario, store) + (url.startsWith('/') ? url : '/' + url);
}

const MUTATING = ['click', 'fill', 'select', 'check', 'press', 'login', 'hover'];

async function login(page, step, config, scenario) {
  const name = typeof step.login === 'string' ? step.login : step.login.account;
  const account = (config.accounts || {})[name];
  if (!account) throw new Error(`account "${name}" staat niet in testkit.json`);
  const custom = (config.login || {})[account.type] || {};
  if (account.type === 'admin') {
    if (!config.adminUrl) throw new Error('admin_url ontbreekt in testkit.json');
    await page.goto(config.adminUrl, { waitUntil: 'domcontentloaded' });
    await locator(page, custom.user || { css: '#username' }).fill(account.username);
    await locator(page, custom.pass || { css: '#login' }).fill(account.password);
    await locator(page, custom.pass || { css: '#login' }).press('Enter');
    // Wacht tot het inlogformulier weg is of er een foutmelding staat (de pagina was al geladen vóór het versturen).
    await Promise.race([
      page.locator('#username').waitFor({ state: 'detached', timeout: 30000 }),
      page.locator('.message-error, .messages .error').first().waitFor({ state: 'visible', timeout: 30000 }),
    ]).catch(() => {});
    if (/\/tfa\//.test(page.url())) throw new Error('2FA-scherm na admin-login: veiligheidsmaatregel, niet omzeilen — vraag de gebruiker');
    if (await page.locator('#username').count()) throw new Error('admin-login mislukt (inlogformulier staat er nog)');
    return;
  }
  await page.goto(absolute(config, scenario, custom.url || '/customer/account/login/', account.store), { waitUntil: 'domcontentloaded' });
  await locator(page, custom.user || { css: 'input[name="login[username]"]' }).fill(account.email);
  const pass = locator(page, custom.pass || { css: 'input[name="login[password]"]' });
  await pass.fill(account.password);
  if (custom.submit) await locator(page, custom.submit).click();
  else await pass.press('Enter');
  // Wacht tot de browser van de inlogpagina af is (eerste request na een cache-flush kan traag zijn).
  const loginPath = (custom.url || '/customer/account/login').replace(/\/$/, '');
  await page.waitForURL(u => !u.toString().includes(loginPath), { timeout: 30000 }).catch(() => {});
  if (page.url().includes(loginPath)) throw new Error('klant-login mislukt (nog op de inlogpagina)');
}

async function runStep(page, step, config, scenario, result) {
  const kind = Object.keys(step).find(k => !MODIFIERS.includes(k));
  if (config.readonly && MUTATING.includes(kind)) throw new Error(`stap "${kind}" is niet toegestaan in read-only (nazorg)`);
  const timeout = step.timeout || config.timeout || 15000;
  switch (kind) {
    case 'goto': {
      const url = absolute(config, scenario, step.goto, step.store);
      const response = await page.goto(url, { waitUntil: scenario.waitUntil || 'domcontentloaded', timeout: Math.max(timeout, 60000) });
      const status = response ? response.status() : 0;
      const allowed = step.allowStatus || [];
      if (status >= 400 && !allowed.includes(status)) throw new Error(`HTTP ${status} op ${url}`);
      return;
    }
    case 'login': return login(page, step, config, scenario);
    case 'click': return locator(page, step.click).click({ timeout });
    case 'hover': return locator(page, step.hover).hover({ timeout });
    case 'fill': return locator(page, step.fill).fill(String(step.value), { timeout });
    case 'press': return step.on ? locator(page, step.on).press(step.press, { timeout }) : page.keyboard.press(step.press);
    case 'select': return locator(page, step.select).selectOption(step.value, { timeout });
    case 'check': return locator(page, step.check).check({ timeout });
    case 'wait': return page.waitForTimeout(step.wait);
    case 'waitFor': return locator(page, step.waitFor).waitFor({ state: 'visible', timeout });
    case 'waitForUrl': {
      const pattern = step.waitForUrl;
      return page.waitForURL(u => u.toString().includes(pattern), { timeout });
    }
    case 'viewport': return page.setViewportSize({ width: step.viewport[0], height: step.viewport[1] });
    case 'expectText':
    case 'expectNoText': {
      const spec = typeof step[kind] === 'string' ? { text: step[kind] } : step[kind];
      const scope = spec.within ? page.locator(spec.within).first() : page.locator('body');
      const deadline = Date.now() + (kind === 'expectText' ? timeout : 1000);
      let text = '';
      do {
        text = await scope.innerText({ timeout }).catch(() => '');
        if (text.includes(spec.text) === (kind === 'expectText')) return;
        await page.waitForTimeout(250);
      } while (Date.now() < deadline);
      throw new Error(kind === 'expectText' ? `tekst niet gevonden: "${spec.text}"` : `tekst onverwacht aanwezig: "${spec.text}"`);
    }
    case 'expectCount': {
      const spec = typeof step.expectCount === 'string' ? { css: step.expectCount } : step.expectCount;
      const base = spec.within ? page.locator(spec.within).first() : page;
      const loc = spec.css ? base.locator(spec.css) : spec.role ? base.getByRole(spec.role, spec.name ? { name: spec.name } : {}) : base.getByText(spec.text);
      await loc.first().waitFor({ state: 'attached', timeout }).catch(() => {});
      const n = await loc.count();
      if (step.eq !== undefined && n !== step.eq) throw new Error(`aantal ${n}, verwacht ${step.eq}`);
      if (step.min !== undefined && n < step.min) throw new Error(`aantal ${n}, verwacht minimaal ${step.min}`);
      if (step.max !== undefined && n > step.max) throw new Error(`aantal ${n}, verwacht maximaal ${step.max}`);
      result.measures[step.as || describe(step)] = n;
      return;
    }
    case 'expectVisible': return locator(page, step.expectVisible).waitFor({ state: 'visible', timeout });
    case 'expectHidden': return locator(page, step.expectHidden).waitFor({ state: 'hidden', timeout });
    case 'expectUrl': {
      const u = page.url();
      if (!u.includes(step.expectUrl)) throw new Error(`URL is ${u}, verwacht iets met "${step.expectUrl}"`);
      return;
    }
    case 'expectJs': {
      // Wacht tot de expressie waar is (pagina's die na het laden nog met JavaScript bijwerken).
      const deadline = Date.now() + timeout;
      let value;
      do {
        value = await page.evaluate(step.expectJs).catch(e => 'fout: ' + e.message);
        if (value && !(typeof value === 'string' && value.startsWith('fout: '))) return;
        await page.waitForTimeout(250);
      } while (Date.now() < deadline);
      throw new Error(`expectJs gaf ${JSON.stringify(value)}: ${step.expectJs.slice(0, 100)}`);
    }
    case 'measure': {
      result.measures[step.as || 'meting'] = await page.evaluate(step.measure);
      return;
    }
    case 'screenshot': {
      const path = `${config.screenshotDir}/${step.screenshot}.png`;
      if (step.element) await locator(page, step.element).screenshot({ path });
      else await page.screenshot({ path, fullPage: !!step.fullPage });
      result.screenshots.push(path);
      return;
    }
    default:
      throw new Error('onbekende stap: ' + JSON.stringify(step).slice(0, 120));
  }
}

async function runScenario(browser, scenario, config) {
  const result = { scenario: scenario.id, ok: false, steps: scenario.steps.length, screenshots: [], measures: {} };
  if (scenario.ac) result.ac = scenario.ac;
  const viewport = scenario.viewport || config.viewport || [1440, 900];
  const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: viewport[0], height: viewport[1] } });
  const blocked = [];
  const errors = [];
  await context.route('**/*', route => {
    const request = route.request();
    let mainFrame = false;
    try { mainFrame = request.isNavigationRequest() && !request.frame().parentFrame(); } catch (e) { mainFrame = false; }
    if (mainFrame) {
      const host = new URL(request.url()).host;
      if (!hostAllowed(host, config)) { blocked.push(request.url()); return route.abort('blockedbyclient'); }
    }
    return route.continue();
  });
  // Trace per scenario: de gebruiker kan stap voor stap terugkijken wat er getest is (Playwright Trace Viewer).
  const tracing = !!config.traceDir;
  if (tracing) await context.tracing.start({ screenshots: true, snapshots: true }).catch(() => {});
  const page = await context.newPage();
  page.on('pageerror', e => { if (errors.length < 5) errors.push(String(e.message || e).slice(0, 200)); });
  let n = 0;
  try {
    for (const step of scenario.steps) {
      n++;
      await runStep(page, step, config, scenario, result);
      const url = page.url();
      if (url.startsWith('http') && !hostAllowed(new URL(url).host, config)) throw new Error('NIET LOKAAL: ' + new URL(url).host);
      if (blocked.length) throw new Error('NIET LOKAAL: navigatie naar ' + blocked[0] + ' tegengehouden');
    }
    result.ok = true;
  } catch (e) {
    let error = String(e.message || e).split('\n')[0].slice(0, 300);
    if (blocked.length) error = `NIET LOKAAL: navigatie naar ${blocked[0]} tegengehouden (die omgeving heeft niets ontvangen)`;
    result.failed = { step: n, what: describe(scenario.steps[n - 1] || {}), error, url: page.url() };
    try {
      const path = `${config.screenshotDir}/FAIL-${scenario.id}.png`;
      await page.screenshot({ path });
      result.failed.screenshot = path;
    } catch (ignored) { /* pagina weg */ }
  } finally {
    if (blocked.length) result.blocked = blocked.slice(0, 3);
    if (errors.length) result.pageErrors = errors;
    if (tracing) {
      const path = `${config.traceDir}/${scenario.id}.zip`;
      await context.tracing.stop({ path }).then(() => { result.trace = path; }).catch(() => {});
    }
    await context.close().catch(() => {});
  }
  if (!result.screenshots.length) delete result.screenshots;
  if (!Object.keys(result.measures).length) delete result.measures;
  return result;
}

async function runAll(page, scenarios, config) {
  const browser = page.context().browser();
  if (!browser) throw new Error('geen browser-object beschikbaar (draai via de ticket-team browser-server)');
  const results = [];
  for (const scenario of scenarios) results.push(await runScenario(browser, scenario, config));
  const failed = results.filter(r => !r.ok).length;
  return { ok: failed === 0, passed: results.length - failed, failed, results };
}
