// Run only against the isolated HOTFIX-001 portal. Creates eight synthetic drafts unless --verify-runtime is used. See docs/HOTFIX-001.md.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const credentials = JSON.parse(fs.readFileSync(process.env.HF001_CREDENTIALS, 'utf8'));
const baseURL = 'http://127.0.0.1:11001';

const runtimeOnly = process.argv[2] === '--verify-runtime';
assert(process.argv.length === 2 || (runtimeOnly && process.argv.length === 3), 'Unknown browser arguments');

async function main() {
  const browser = await chromium.launch({
    executablePath: '/usr/bin/google-chrome', chromiumSandbox: true,
    args: ['--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']
  });
  const errors = new Set();
  let cancelNext = false;
  try {
    async function login(user) {
      const page = await browser.newPage({baseURL, viewport: {width: 1440, height: 1000}});
      page.setDefaultTimeout(12000);
      page.on('pageerror', error => errors.add(error.message));
      page.on('dialog', dialog => {
        if (cancelNext && dialog.type() === 'confirm') {
          cancelNext = false;
          return dialog.dismiss();
        }
        return dialog.accept();
      });
      const response = await page.goto('/account/login/');
      assert.equal(response.status(), 200);
      await page.fill('[name=login]', user);
      await page.fill('[name=password]', credentials[user]);
      await Promise.all([page.waitForNavigation({waitUntil:'domcontentloaded'}), page.click('#kt_sign_in_submit')]);
      assert(!page.url().includes('/account/login/'));
      return page;
    }
    const page = await login('hf001sales');
    const box = page.locator('#id_is_official');
    const draft = '/factor/view/safe/';
    const quotation = id => '/factor/prefactor/' + id + '/json/';
    const status = async (client, path) => (await client.request.get(path, {maxRedirects:0})).status();
    const pricing = page.locator('#main-form select[name=payment_method]');
    async function checkPricing(code) {
      assert.equal(await pricing.count(), 1);
      assert(await pricing.isVisible());
      assert(await pricing.isEnabled());
      assert.equal(await pricing.inputValue(), code);
      assert.equal(await pricing.locator('option:checked').getAttribute('value'), code);
      assert.deepEqual(await pricing.evaluate(el => new FormData(el.form).getAll(el.name)), [code]);
    }

    // Verify the served template and loaded code before allowing any draft POST.
    const source = fs.readFileSync(__dirname + '/templates/factor/safe_factor_create.html', 'utf8');
    const start = source.indexOf('var PF =');
    const end = source.indexOf('var SUPPLY_FRAGMENT_URL', start);
    assert(start >= 0 && end > start);
    const handler = source.slice(start, end).trim();
    const response = await page.goto(draft);
    assert.equal(response.status(), 200);
    assert((await response.text()).includes(handler), 'Authenticated HTML has a stale quotation handler');
    assert(await page.evaluate(code => Array.from(document.scripts).some(s => s.textContent.includes(code))
      && window.PF?.factorFields.payment_method === 'payment_method'
      && typeof window.confirmPrefactorReplacement === 'function'
      && typeof window.setSimple === 'function', handler), 'Loaded quotation script mismatch');
    await checkPricing('6,2 Month');
    const detail = await page.request.get(quotation(8101));
    assert.equal(detail.status(), 200);
    assert.equal((await detail.json()).payment_method, '6,2 Month', 'Check running view and 8101 fixture');
    console.log('Verified authenticated HTML, loaded import handler, default and quotation JSON');
    if (runtimeOnly) return;

    assert.equal(await status(page, quotation(8103)), 404);
    console.log('PASS out-of-scope detail');
    const original = {part:'HF001-PN', qty:2, price:1000, unit:50, discount:5, fraction:0.25, date:'2027-01-15'};
    const samples = {
      8101: {...original, text:'HF001-8101', official:true},
      8102: {...original, text:'HF001-8102', official:false},
      8201: {part:'HF02-A', qty:3, price:2000, unit:100, discount:10, fraction:0.4, date:'2027-02-01',
             text:'HF02 Alpha', official:true, total:5610},
      8202: {part:'HF02-B', qty:4, price:1500, unit:60, discount:2, fraction:0.3, date:'2027-02-02',
             text:'HF02 Beta', official:false, total:5640},
      8203: {part:'HF02-C', qty:5, price:800, unit:20, discount:5, fraction:0.2, date:'2027-02-03',
             text:'', official:false, total:3700}
    };
    samples[8301] = {...samples[8201], pricing:'0,Cash'};
    samples[8302] = {...samples[8202], pricing:'9,3 Month'};
    samples[8303] = {...samples[8203], pricing:''};
    const description = page.locator('#main-form textarea[name=description]');
    async function checkDescription(text) {
      assert.equal(await description.count(), 1);
      assert(await description.isVisible());
      assert(await description.isEditable());
      assert.equal(await description.inputValue(), text);
      assert.deepEqual(await description.evaluate(el => new FormData(el.form).getAll('description')), [text]);
    }
    async function check(official, sample) {
      assert.equal(await box.isChecked(), official);
      const total = sample.total ?? (official ? 1980 : 1800);
      await page.waitForFunction(n => document.querySelector('#id_total_price')?.value === String(n), total);
      const summary = await page.locator('.factor_total_price').first().textContent();
      assert.equal(summary.trim().replaceAll(',', ''), String(total));
      await page.waitForFunction(n => +JSON.parse(
        document.querySelector('[name=sale_type_multi_condition]').value
      )[0]?.base_total === n, total);
      const terms = JSON.parse(await page.locator('[name=sale_type_multi_condition]').first().inputValue());
      assert.equal(terms.length, 2);
      assert.equal(+terms[0].base_total, total);
      assert.equal(+terms[1].amount, sample.fraction);
      assert.equal(+terms[1].payment_amount, total * sample.fraction);
      assert.equal(terms[1]['Receipt Date'], sample.date + 'T00:00:00Z');
    }
    async function search(id) {
      await page.locator('#id_q + .select2 .select2-selection').click();
      await page.locator('.select2-container--open .select2-search__field').last().fill(String(id));
      return page.locator('.select2-results__option').filter({hasText:String(id)}).last();
    }
    async function select(id) {
      const sample = samples[id];
      const option = await search(id);
      const [data, supply] = await Promise.all([
        page.waitForResponse(r => r.url().endsWith(quotation(id))),
        page.waitForResponse(r => r.url().includes('/factor/supply-fragment/')),
        option.click()
      ]);
      assert.equal(data.status(), 200);
      assert.equal(supply.status(), 200);
      const json = await data.json();
      assert.equal(json.is_official, sample.official);
      assert.equal(json.description, sample.text);
      assert.equal(json.payment_method, sample.pricing ?? '6,2 Month');
      await checkPricing(json.payment_method);
      assert.equal(json.customer_party_id, 77001);
      assert.equal(json.rows[0].part_number_show, sample.part);
      assert.equal(json.sale_type, 53);
      assert.equal(json.rows.length, 1);
      await page.locator('.sp-data').first().waitFor({state:'attached'});
      await check(sample.official, sample);
      await checkDescription(sample.text);
      for (const [name, value] of Object.entries({
        q:id, currency_ref:json.currency_ref, customer_party_id:77001, sale_type:53, self_discount:sample.discount,
        'factoritem_set-TOTAL_FORMS':1, 'factoritem_set-0-price':sample.price, 'factoritem_set-0-quantity':sample.qty,
        'factoritem_set-0-discount_per_item':sample.unit, 'factoritem_set-0-part_number_show':sample.part,
        'factoritem_set-0-qi':json.rows[0].qi, 'factoritem_set-0-goods_code':json.rows[0].goods_id
      })) assert.equal(await page.locator('[name="' + name + '"]').first().inputValue(), String(value));
    }
    const snapshot = () => page.locator('#main-form').evaluate(form =>
      Array.from(new FormData(form)).filter(([key]) => key !== 'csrfmiddlewaretoken')
    );
    for (const [ids, manual, override] of [
      [[8101,8102,8101],false], [[8102],false], [[8101],true], [[8102],true],
      [[8201,8202,8201,8203],false],
      [[8301,8302,8301],false], [[8302],false,'3,1 Month'], [[8302,8303],false]
    ]) {
      assert.equal((await page.goto(draft)).status(), 200);
      await box.waitFor();
      await checkPricing('6,2 Month');
      for (const id of ids) {
        if (id === 8202 || (id === 8302 && ids[0] === 8301)) {
          await description.fill('Keep until confirmed');
          const before = await snapshot();
          const option = await search(id);
          cancelNext = true;
          await option.click();
          assert(!cancelNext);
          await page.keyboard.press('Escape');
          assert.deepEqual(await snapshot(), before);
          await checkDescription('Keep until confirmed');
          const previous = samples[ids[0]];
          await checkPricing(previous.pricing ?? '6,2 Month');
          await check(true, previous);
        }
        await select(id);
      }
      const sample = samples[ids.at(-1)];
      const expected = sample.official !== manual;
      if (override) await pricing.selectOption(override);
      const savedPricing = override ?? sample.pricing ?? '6,2 Month';
      await checkPricing(savedPricing);
      const text = manual ? 'Manual ' + sample.text : sample.text;
      if (manual) {
        await description.fill(text);
        await box.click();
        await check(expected, sample);
      }
      await checkDescription(text);
      assert.equal(await page.evaluate(() => new FormData(document.querySelector('#main-form')).get('is_official')), expected ? 'on' : null);
      const [post] = await Promise.all([
        page.waitForResponse(r => r.request().method()==='POST' && r.url().endsWith(draft)),
        page.click('#submit_draft')
      ]);
      assert.equal(post.status(), 302);
      await page.waitForURL(/safe\/\d+\/$/);
      assert.equal((await page.reload()).status(), 200);
      await check(expected, sample);
      await checkPricing(savedPricing);
      await checkDescription(text);
      console.log('PASS selection, draft, reload', ids, manual, new URL(page.url()).pathname);
    }
    const denied = await login('hf001denied');
    assert.equal(await status(denied, quotation(8101)), 404);
    assert.equal(await status(denied, draft), 403);
    console.log('PASS denied account');
  } finally {
    console.log('Page errors', [...errors]);
    await browser.close();
  }
}
main().catch(e => { console.error(e.message.slice(0,350), e.stack.split('\n').filter(l=>l.includes('.cjs:')).slice(-3)); process.exitCode = 1; });
