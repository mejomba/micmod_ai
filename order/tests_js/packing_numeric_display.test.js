const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');
const context = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/order/js/packing_proposals.js'), 'utf8'), context);
const format = context.packingNumericDisplay;

test('quantity grouping preserves exact decimal precision and removes insignificant zeros', () => {
    for (const [raw, expected] of [
        ['2.0000', '2'], ['1234567.2500', '1,234,567.25'],
        ['999999999.9999', '999,999,999.9999'], ['0.000001', '0.000001'],
        ['1234.00000001','1,234.00000001'], ['-1234.5000', '-1,234.5'],
        ['0.0000', '0'], ['',''], ['1,234.5', '1,234.5'],
        ['2.12345','2.12345'], ['invalid','invalid'], ['۱۲۳۴٫۵۰۰۰','1,234.5'],
        ['1.20e+4', '12,000'], ['4.50e-7', '0.00000045'], ['.50', '0.5'],
        ['1e9999', '1e9999'], ['40*30*20', '40*30*20'],
    ]) assert.equal(format(raw), expected);
});

test('live grouping preserves trailing zeros and decimal editing states', () => {
    const group = context.packingGroupWhileTyping;
    const samples = ['1', '12', '123', '1234', '12345', '123456', '1234567.25', '-1234.', '1234.5000'];
    assert.deepEqual(samples.map(group),
        ['1', '12', '123', '1,234', '12,345', '123,456', '1,234,567.25', '-1,234.', '1,234.5000']);
});

test('pasted grouping is validated before separators are removed', () => {
    const token = context.packingNumericToken;
    assert.equal(token('۱٬۲۳۴٫۵۰۰۰'), '1234.5000');
    assert.equal(token('١,٢٣٤.٥٠'), '1234.50');
    assert.equal(token('1,234,567.25'), '1234567.25');
    assert.equal(token('12,34.50'), null);
    assert.equal(token('12,,345'), null);
    assert.equal(token('1.23,456'), null);
    assert.equal(token('1,23', true), '123'); // separator already owned by the editor
});

test('caret mapping preserves both ends of a selection around generated separators', () => {
    const {packingCaretOffset: offset, packingCaretPosition: position} = context;
    assert.equal(offset('12,345.50', 6), 5);
    assert.equal(position('123,456.50', 5), 6);
    assert.equal(position('123,456.50', 2), 2);
    assert.equal(position('123,456.50', 6), 7);
    assert.equal(position('123,456.50', 0), 0);
});

test('proposal comparison treats equivalent valid values as unchanged and keeps excess precision invalid', () => {
    const key = context.packingProposalQuantityKey;
    assert.equal(key('1234.5'), key('1234.5000'));
    assert.equal(key('12.345e2'), key('1234.5'));
    assert.equal(key('1e-4'), key('0.0001'));
    assert.notEqual(key('1234.50000'), key('1234.5'));
    assert.notEqual(key('1e-5'), key('0.0001'));
});
