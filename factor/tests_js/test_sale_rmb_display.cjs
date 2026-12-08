// Run with Node.js; exercise the actual language bridge without npm/DOM dependencies.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../static/factor/js/sale_rmb_display.js'), 'utf8');

function start(stored, htmlLang, ready = 'complete', absent = false) {
  const events = {};
  const root = {lang: htmlLang};
  const strip = absent ? null : {dataset: {}};
  const document = {
    readyState: ready, documentElement: root,
    querySelector(selector) {
      assert.equal(selector, '#sac-root .sac-rmb-strip');
      return strip;
    },
    addEventListener(name, callback) {
      assert.ok(!events[name], 'duplicate handler: ' + name);
      events[name] = callback;
    }
  };
  let observer = null;
  let observed = 0;
  const sandbox = {document, localStorage: {getItem(key) {
    assert.equal(key, 'Dason-language');
    if (stored instanceof Error) throw stored;
    return stored;
  }}, MutationObserver: class {
    constructor(callback) { observer = callback; }
    observe(element, options) {
      assert.equal(element, root);
      assert.equal(String(options.attributeFilter), 'lang');
      observed++;
    }
  }, fetch() { assert.fail('Unexpected network request'); }};
  vm.runInNewContext(source, sandbox);
  if (ready === 'loading') events.DOMContentLoaded();
  return {strip, root, events, observer, observed, sandbox};
}

let x = start('en', 'ar', 'loading');
assert.equal(x.strip.dataset.rmbLanguage, 'en');
assert.equal(x.observed, 1);
x.events.click({target: {closest: () => ({dataset: {lang: 'fa'}})}});
assert.equal(x.strip.dataset.rmbLanguage, 'fa');
x.root.lang = 'en'; x.observer();
assert.equal(x.strip.dataset.rmbLanguage, 'en');
x.events.click({target: {closest: () => null}});
assert.equal(x.strip.dataset.rmbLanguage, 'en');
vm.runInNewContext(source, {...x.sandbox, document: {...x.sandbox.document, readyState: 'complete'}});
assert.equal(start('fa','en').strip.dataset.rmbLanguage, 'fa');
assert.equal(start(null,'en').strip.dataset.rmbLanguage, 'en');
assert.equal(start(new Error('blocked'),'ar').strip.dataset.rmbLanguage, 'fa');
assert.equal(start('en','ar','complete',true).observed, 0);
console.log('RMB display language bridge tests passed');
