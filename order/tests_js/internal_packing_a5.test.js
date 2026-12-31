const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {test} = require('node:test')
const vm = require('node:vm')

const template = fs.readFileSync(path.join(__dirname, '../templates/order/wh_packing_list.html'), 'utf8')
const script = template.slice(template.indexOf('function printInternalPacking('),
                              template.indexOf('function get_sepidar_buy_factor('))

test('same-tab preview isolates invoices, prints on demand and preserves edits', () => {
    assert.match(template, /type="button"[^>]+onclick="printInternalPacking\(this\)"/)
    assert.ok(template.includes('value="${row[\'remaining_quantity\']}"'))
    const inputs = ['4', '0', '2.5', ''].map(value => ({
        value, defaultValue: '10', get valueAsNumber() { return Number(this.value) },
    }))
    const rows = inputs.map((input, i) => ({
        cells: [i + 1, 'SKU', 'Part', 10, 10, '', 7101 + i, 'Customer'].map(textContent => ({textContent})),
        querySelector(selector) {
            assert.equal(selector, 'input[name^="receipt_quantity__"]')
            return input
        },
    }))
    const panel = {querySelector: s => s === '.accordion-button'
        ? {textContent: '8501'} : {tBodies: [{rows}]}}
    const button = {focus() {}, closest: s => { assert.equal(s, '.accordion-item'); return panel }}
    const printed = []
    const body = {
        replaceChildren() { printed.length = 0 },
        insertRow() {
            const cells = []
            printed.push(cells)
            return {insertCell() { const cell = {}; cells.push(cell); return cell }}
        },
    }
    const controls = {tbody: body, h2: {}, '[data-print]': {focus() {}}, '[data-close]': {}}
    let active = null
    let calls = 0
    const document = {
        createElement: () => ({querySelector: s => controls[s], remove() { active = null }}),
        body: {append(node) { active = node }},
    }
    const window = {print() { calls++ }, scrollTo() {}}
    const show = vm.runInNewContext(script + '\nprintInternalPacking', {document, window})
    show(button)
    assert.equal(calls, 0)
    assert.equal(active.dir, 'rtl')
    assert.equal(controls.h2.textContent, '8501')
    assert.match(active.innerHTML, /size: A5 portrait/)
    assert.match(active.innerHTML, /چاپ \/ ذخیره PDF/)
    assert.match(active.innerHTML, /<th>تعداد<\/th><th>فاکتور<\/th>/)
    assert.doesNotMatch(active.innerHTML, /<input|فاکتور پرتال|باقی مانده/)
    assert.deepEqual(printed.map(row => row[3].textContent), ['4', '۰', '2.5', '۰'])
    assert.deepEqual(printed[0].map(cell => cell.textContent), [1, 'SKU', 'Part', '4', 7101, 'Customer'])
    assert.deepEqual(inputs.map(input => input.value), ['4', '0', '2.5', ''])
    controls['[data-print]'].onclick()
    assert.equal(calls, 1)
    controls['[data-close]'].onclick()
    assert.equal(active, null)
    assert.deepEqual(inputs.map(i => i.value), ['4', '0', '2.5', ''])
    const otherRow = {...rows[2], cells: rows[2].cells.slice()}
    otherRow.cells[6] = {textContent: 7201}
    const other = {querySelector: s => s === '.accordion-button'
        ? {textContent: '8502'} : {tBodies: [{rows: [otherRow]}]}}
    show({closest: () => other, focus() {}})
    assert.equal(controls.h2.textContent, '8502')
    assert.deepEqual(printed.map(row => row[4].textContent), [7201])
    controls['[data-close]'].onclick()
    inputs[0].value = '7'
    show(button)
    assert.equal(printed[0][3].textContent, '7')
    assert.equal(calls, 1)
})
