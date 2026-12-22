/* Dependency-free checks for the order list's full-export controller. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(process.argv[2] || path.join(__dirname, '../assets/js/local/order-list-full-export.js'), 'utf8');

function fixture(paymentPanel = false) {
    const handlers = {}, requests = [], outputs = [], alerts = [], processing = [];
    const params = {draw: 7, start: 20, length: 10, q: 'active', search: {value: 'Alpha'},
        columns: [{name: 'item_brand', search: {value: 'A'}}], payment_filter: 'scheduled'};
    let response = {draw: 7, recordsFiltered: 2, data: [
        {item_brand: 'Alpha', count_in_box: 0, secret: 'private'},
        {item_brand: '=formula', count_in_box: null, secret: 'private'}
    ]};
    let json = {draw: 7};
    const settings = {iDraw: 7, aoColumns: [
        {sName: '', mData: null}, {sName: 'item_brand', mData: 'item_brand'},
        {sName: 'secret', mData: 'secret'}, {sName: 'count_in_box', mData: 'count_in_box'}
    ]};
    const originalExport = options => {
        assert.deepEqual(Array.from(options.columns), [1, 3]);
        return {header: ['Brand', 'Box'], body: [['current page only', 1]], footer: null};
    };
    const dt = {
        ajax: {params: () => params, json: () => json}, settings: () => [settings],
        columns: () => ({indexes: () => ({toArray: () => [0, 1, 3]})}),
        buttons: {exportData: originalExport}
    };
    const table = {
        on(names, handler) { names.split(' ').forEach(name => { handlers[name] = handler; }); },
        DataTable: () => dt
    };
    let pending = Promise.resolve();
    function deferred(promise) {
        return {then(ok, fail) { return deferred(promise.then(ok, fail)); },
            always(fn) { pending = promise.finally(fn); return deferred(pending); }};
    }
    function $(selector) { return {val: () => 'csrf-token'}; }
    $.extend = (deep, target, ...sources) => Object.assign(target, ...sources.map(source => JSON.parse(JSON.stringify(source))));
    $.ajax = options => { requests.push(options); return deferred(Promise.resolve(response)); };
    const kinds = ['copyHtml5', 'excelHtml5', 'csvHtml5', 'pdfHtml5'];
    $.fn = {dataTable: {Buttons: {stripData: value => value}, ext: {buttons: Object.fromEntries(kinds.map(kind => [kind, {
        action(event, api) { outputs.push({kind, data: JSON.parse(JSON.stringify(api.buttons.exportData()))}); }
    }]))}}};
    const context = vm.createContext({$, document: {getElementById: () => paymentPanel ? {} : null},
        alert: message => alerts.push(message)});
    vm.runInContext(source + '\nthis.controller = OrderListFullExport;', context);
    const buttons = context.controller.buttons(table, '/order/list/datatable/');
    function fire(name, data) { if (handlers[name]) handlers[name]({}, data); }
    async function click(kind) {
        const config = buttons.find(button => button.extend === kind);
        config.action.call({processing: value => processing.push(value)}, {}, dt, {}, config);
        await pending;
        assert.equal(dt.buttons.exportData, originalExport);
    }
    return {fire, click, requests, outputs, alerts, processing, params, settings,
        setResponse: value => { response = value; }, setJson: value => { json = value; }};
}

(async () => {
    const normal = fixture();
    normal.fire('draw.dt');
    normal.params.search.value = 'changed after accepted draw';
    for (const kind of ['copyHtml5', 'excelHtml5', 'csvHtml5', 'pdfHtml5']) {
        await normal.click(kind);
        const request = normal.requests.at(-1);
        assert.equal(request.data.start, 0);
        assert.equal(request.data.length, -1);
        assert.equal(request.data.q, 'active');
        assert.equal(request.data.search.value, 'Alpha');
        assert.equal(request.data.columns[0].search.value, 'A');
        assert.equal(request.headers['X-CSRFToken'], 'csrf-token');
        const body = normal.outputs.at(-1).data.body;
        assert.deepEqual(body, [['Alpha', 0], [kind === 'csvHtml5' || kind === 'copyHtml5' ? "'=formula" : '=formula', '']]);
    }
    assert.deepEqual(normal.processing, [true, false, true, false, true, false, true, false]);
    normal.fire('preXhr.dt');
    normal.setJson({draw: 6});
    normal.fire('draw.dt');
    await normal.click('excelHtml5');
    assert.equal(normal.requests.length, 4);
    assert.equal(normal.alerts.length, 1);

    const trade = fixture(true);
    trade.fire('draw.dt');
    await trade.click('excelHtml5');
    assert.equal(trade.requests.length, 0);
    trade.fire('tradeExportReady', trade.params);
    await trade.click('excelHtml5');
    assert.equal(trade.requests[0].data.payment_filter, 'scheduled');
    trade.fire('tradeExportPending');
    await trade.click('excelHtml5');
    assert.equal(trade.requests.length, 1);

    const invalid = fixture();
    invalid.fire('draw.dt');
    invalid.setResponse({draw: 7, recordsFiltered: 2, data: []});
    await invalid.click('pdfHtml5');
    assert.equal(invalid.outputs.length, 0);
    assert.equal(invalid.alerts.length, 1);
    assert.deepEqual(invalid.processing, [true, false]);
    console.log('PASS: full export for 4 formats, accepted snapshots, hidden columns, zero/null, stale/failed response and CSV/copy protection');
})().catch(error => { console.error(error); process.exitCode = 1; });
