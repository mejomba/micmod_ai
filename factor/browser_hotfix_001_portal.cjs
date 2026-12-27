// Run only against the isolated HOTFIX-001 portal. Creates four synthetic drafts. See docs/HOTFIX-001.md.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const credentials = JSON.parse(fs.readFileSync(process.env.HF001_CREDENTIALS, 'utf8'));
const baseURL = 'http://127.0.0.1:11001';

async function main() {
  const browser = await chromium.launch({
    executablePath: '/usr/bin/google-chrome', chromiumSandbox: true,
    args: ['--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']
  });
  const errors = new Set();
  try {
    async function login(user) {
      const page = await browser.newPage({baseURL, viewport: {width: 1440, height: 1000}});
      page.setDefaultTimeout(12000);
      page.on('pageerror', error => errors.add(error.message));
      page.on('dialog', dialog => dialog.accept());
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
    assert.equal(await status(page, quotation(8103)), 404);
    console.log('PASS out-of-scope detail');
    async function check(official) {
      assert.equal(await box.isChecked(), official);
      const total = official ? 1980 : 1800;
      await page.waitForFunction(n => document.querySelector('#id_total_price')?.value === String(n), total);
      const summary = await page.locator('.factor_total_price').first().textContent();
      assert.equal(summary.trim().replaceAll(',', ''), String(total));
      const terms = JSON.parse(await page.locator('[name=sale_type_multi_condition]').first().inputValue());
      assert.equal(terms.length, 2);
      assert.equal(+terms[0].base_total, total);
      assert.equal(+terms[1].amount, 0.25);
      assert.equal(+terms[1].payment_amount, total / 4);
      assert.equal(terms[1]['Receipt Date'], '2027-01-15T00:00:00Z');
    }
    async function select(id) {
      await page.locator('#id_q + .select2 .select2-selection').click();
      await page.locator('.select2-container--open .select2-search__field').last().fill(String(id));
      const [data, supply] = await Promise.all([
        page.waitForResponse(r => r.url().endsWith(quotation(id))),
        page.waitForResponse(r => r.url().includes('/factor/supply-fragment/')),
        page.locator('.select2-results__option').filter({hasText:String(id)}).last().click()
      ]);
      assert.equal(data.status(), 200);
      assert.equal(supply.status(), 200);
      const json = await data.json();
      assert.equal(json.is_official, id === 8101);
      assert.equal(json.description, 'HF001-' + id);
      assert.equal(json.customer_party_id, 77001);
      assert.equal(json.rows[0].part_number_show, 'HF001-PN');
      assert.equal(json.sale_type, 53);
      assert.equal(json.rows.length, 1);
      await page.locator('.sp-data').first().waitFor({state:'attached'});
      await page.waitForFunction(n => +JSON.parse(document.querySelector('[name=sale_type_multi_condition]').value)[0]?.base_total === n, id === 8101 ? 1980 : 1800);
      await check(id === 8101);
      for (const [name, value] of Object.entries({
        currency_ref:json.currency_ref, customer_party_id:77001, sale_type:53, self_discount:5,
        'factoritem_set-TOTAL_FORMS':1, 'factoritem_set-0-price':1000, 'factoritem_set-0-quantity':2,
        'factoritem_set-0-discount_per_item':50, 'factoritem_set-0-part_number_show':'HF001-PN'
      })) assert.equal(await page.locator('[name="' + name + '"]').first().inputValue(), String(value));
    }
    for (const [ids, manual] of [[[8101,8102,8101],false], [[8102],false], [[8101],true], [[8102],true]]) {
      assert.equal((await page.goto(draft)).status(), 200);
      await box.waitFor();
      for (const id of ids) await select(id);
      const expected = (ids.at(-1) === 8101) !== manual;
      if (manual) {
        await box.click();
        await page.waitForFunction(n => +JSON.parse(
          document.querySelector('[name=sale_type_multi_condition]').value
        )[0]?.base_total === n, expected ? 1980 : 1800);
        await check(expected);
      }
      assert.equal(await page.evaluate(() => new FormData(document.querySelector('#main-form')).get('is_official')), expected ? 'on' : null);
      const [post] = await Promise.all([
        page.waitForResponse(r => r.request().method()==='POST' && r.url().endsWith(draft)),
        page.click('#submit_draft')
      ]);
      assert.equal(post.status(), 302);
      await page.waitForURL(/safe\/\d+\/$/);
      assert.equal((await page.reload()).status(), 200);
      await check(expected);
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
