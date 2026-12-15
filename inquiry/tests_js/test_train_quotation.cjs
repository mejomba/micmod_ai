const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.resolve(__dirname, '../../assets/js/extra/quotation1.js'), 'utf8');
const start = source.indexOf('function setTrainPriceData(');
const end = source.indexOf('\nfunction set_price_data(', start);
assert.ok(start >= 0 && end > start, 'Train integration function exists');
const setTrainPriceData = vm.runInNewContext(source.slice(start, end) + '\nsetTrainPriceData;');

function row(previousMethod, previousPrices, finalPrice = '123') {
    const priceJson = {value: JSON.stringify(previousPrices)};
    const method = {dataset: {previous_price_method: previousMethod}};
    const final = {value: finalPrice};
    const snapshots = [{value: '1'}, {value: '2'}, {value: '3'}];
    return {priceJson, method, final, snapshots,
        querySelector(selector) {
            if (selector.startsWith('textarea')) return priceJson;
            if (selector.startsWith('[data-previous')) return method;
            if (selector.startsWith('input')) return final;
            throw new Error(selector);
        },
        querySelectorAll(selector) {
            const index = Number(selector.match(/cost_([123])/)[1]) - 1;
            return [snapshots[index]];
        },
    };
}

const train = {type: 'train', unique_title: 'train', value: 120};
const air = {type: 'air', unique_title: 'air', value: 160};
const original = row('train', [train, air]);
setTrainPriceData({price_list: [train, air], train_prices: {
    rial_final_price: 120, rial_final_price_new_order: 130, rmb_final_price: 2,
}}, original);
assert.deepEqual(original.snapshots.map(field => field.value), [120, 130, 2]);
assert.deepEqual(JSON.parse(original.priceJson.value), [train, air]);
assert.equal(original.method.dataset.previous_price_method, 'train');

setTrainPriceData({price_list: [air]}, original);
assert.equal(original.method.dataset.previous_price_method, '----------');
assert.equal(original.final.value, '');
assert.deepEqual(original.snapshots.map(field => field.value), ['', '', '']);

const existingAir = row('air', [air]);
setTrainPriceData({price_list: [air]}, existingAir);
assert.equal(existingAir.method.dataset.previous_price_method, 'air');
assert.equal(existingAir.final.value, '123');

const custom = row('custom rail', [{type: 'train', unique_title: 'custom rail', value: 77}]);
setTrainPriceData({price_list: [air]}, custom);
assert.equal(custom.final.value, '');
console.log('PASS train quotation refresh and snapshot regression');
