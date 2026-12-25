/* Run against the synthetic StaticLiveServerTestCase, never the persistent portal. */
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';

const logPath = process.argv[2];
if (!logPath) throw new Error('Provide the isolated Django live-server log path.');
async function until(description, check, duration = 18000) {
    const end = Date.now() + duration;
    while (Date.now() < end) {
        const value = await check();
        if (value) return value;
        await new Promise(resolve => setTimeout(resolve, 120));
    }
    throw new Error(description);
}

const fixture = await until('isolated Django live server did not start', async () => {
    const log = await fs.readFile(logPath, 'utf8').catch(() => '');
    const prefix = 'UX03_READY=';
    const line = log.split('\n').find(value => value.includes(prefix));
    return line && JSON.parse(line.slice(line.indexOf(prefix) + prefix.length));
}, 150000);
const profile = await fs.mkdtemp('/tmp/packing-ux03-chrome-');
const chrome = spawn('google-chrome', [
    '--headless=new', '--no-sandbox', '--disable-dev-shm-usage', '--disable-background-networking',
    '--disable-component-update', '--no-first-run', '--disable-sync', '--disable-smooth-scrolling',
    '--remote-debugging-pipe',
    '--user-data-dir=' + profile,
], {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']});

const pending = new Map();
const errors = [];
const posts = [];
let session;
let completed = false;
let id = 0;
let buffer = '';
function send(method, params = {}, browser = false) {
    const key = ++id;
    const message = {id: key, method, params};
    if (!browser && session) message.sessionId = session;
    return new Promise((resolve, reject) => {
        pending.set(key, {resolve, reject});
        chrome.stdio[3].write(JSON.stringify(message) + '\0');
    });
}
chrome.stdio[4].on('data', chunk => {
    buffer += chunk;
    let end;
    while ((end = buffer.indexOf('\0')) >= 0) {
        const message = JSON.parse(buffer.slice(0, end));
        buffer = buffer.slice(end + 1);
        if (message.id) {
            const waiting = pending.get(message.id);
            pending.delete(message.id);
            if (message.error) waiting.reject(new Error(message.error.message));
            else waiting.resolve(message.result);
        } else if (message.method === 'Fetch.requestPaused') {
            const {request, requestId} = message.params;
            const allowed = request.url.startsWith(fixture.origin + '/');
            if (allowed && request.method === 'POST') posts.push({url: request.url, body: request.postData});
            void send(allowed ? 'Fetch.continueRequest' : 'Fetch.failRequest',
                allowed ? {requestId} : {requestId, errorReason: 'BlockedByClient'});
        } else if (message.method === 'Runtime.exceptionThrown') {
            errors.push(message.params.exceptionDetails.exception?.description || message.params.exceptionDetails.text);
        }
    }
});
chrome.on('exit', () => {
    for (const {reject} of pending.values()) reject(new Error('Chrome exited unexpectedly'));
});

const quote = JSON.stringify;
const select = selector => 'document.querySelector(' + quote(selector) + ')';
async function evaluate(expression) {
    const response = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true});
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description || response.exceptionDetails.text);
    return response.result.value;
}
async function waitFor(description, expression) {
    return until(description, () => evaluate(expression).catch(() => false));
}
async function click(selector) {
    const [x, y] = await waitFor('Control not clickable: ' + selector, `(() => {
        const target = ${select(selector)};
        if (!target || target.disabled) return false;
        target.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
        const rect = target.getBoundingClientRect();
        const x = rect.x + rect.width / 2;
        const y = rect.y + rect.height / 2;
        return target.contains(document.elementFromPoint(x, y)) && [x, y];
    })()`);
    await send('Input.dispatchMouseEvent', {type: 'mousePressed', x, y, button: 'left', clickCount: 1});
    await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x, y, button: 'left', clickCount: 1});
}
async function input(text) {
    await send('Input.insertText', {text});
}
async function selectAll() {
    await evaluate('document.activeElement.select()');
}
async function key(key, code, windowsVirtualKeyCode) {
    const params = {key, code, windowsVirtualKeyCode};
    // Blink activates a summary on the Enter keypress, which rawKeyDown omits.
    const down = key === 'Enter'
        ? {type: 'keyDown', text: '\r', unmodifiedText: '\r'}
        : {type: 'rawKeyDown'};
    await send('Input.dispatchKeyEvent', {...down, ...params});
    await send('Input.dispatchKeyEvent', {type: 'keyUp', ...params});
}
async function paste(text) {
    await evaluate(`(() => {
        const clipboardData = new DataTransfer();
        clipboardData.setData('text/plain', ${quote(text)});
        document.activeElement.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData}));
    })()`);
}
const modal = '#pk-comment-modal';
async function openComment(button) {
    await click(button);
    await waitFor('comment form not ready', `${select(modal + '.show [data-comment-form]:not([hidden])')} !== null`);
}
async function closeComment() {
    await click(modal + ' .btn-close');
    await waitFor('comment modal did not close', `${select(modal + '.show')} === null`);
}
async function selectFiles(names) {
    await evaluate(`(() => {
        const picker = ${select(modal + ' input[type="file"]')};
        const transfer = new DataTransfer();
        for (const name of ${quote(names)}) transfer.items.add(new File(['QA file'], name));
        picker.files = transfer.files;
        picker.dispatchEvent(new Event('change', {bubbles: true}));
    })()`);
}

async function postComment(button, text, withFiles = false) {
    await openComment(button);
    await click(modal + ' textarea');
    await input(text);
    const submit = modal + ' button[type="submit"]';
    const selection = modal + ' [data-selected-files]';
    if (withFiles) {
        const picker = modal + ' input[type="file"]';
        assert.equal(await evaluate(`${select(picker)}.multiple`), true);
        await selectFiles(['first.txt', 'wrong.pdf']);
        await selectFiles(['گزارش_' + 'آ'.repeat(42) + '.txt']);
        assert.equal(await evaluate(`${select(selection)}.children.length`), 3);
        const initial = posts.length;
        const busy = await evaluate(`(() => {
            const button = ${select(submit)};
            button.click();
            button.click();
            return button.disabled && ${select(picker)}.disabled;
        })()`);
        assert.equal(busy, true);
        await waitFor('invalid file error missing', `!${select(submit)}.disabled &&
            ${select(modal + ' [data-comment-status]')}.classList.contains('text-danger')`);
        assert.equal(posts.length, initial + 1);
        assert.equal(await evaluate(`${select(modal + ' textarea')}.value`), text);
        assert.equal(await evaluate(`${select(selection)}.children.length`), 3);
        await click(selection + ' li:nth-child(2) button');
        assert.equal(await evaluate(`${select(selection)}.children.length`), 2);
    }
    await click(submit);
    await waitFor('comment was not posted', `${select(modal + ' [data-comment-history] .pk-comment-text')}?.textContent === ${quote(text)}`);
    assert.equal(await evaluate(`${select(modal + ' .pk-comment-text')}.childElementCount`), 0);
    assert.equal(await evaluate(`${select(button + ' [data-comment-count]')}.textContent`), '1');
    if (withFiles) {
        const history = modal + ' [data-comment-history] article';
        assert.equal(await evaluate(`${select(selection)}.children.length`), 0);
        const links = await evaluate(`[...${select(history)}.querySelectorAll('a')].map(link => ({
            name: link.download, visible: link.querySelector('bdi').textContent,
            size: link.querySelector('small').textContent, icon: link.querySelector('i').className,
            media: link.pathname.startsWith('/media/'), accessible: link.getAttribute('aria-label').includes(link.download),
            fits: link.scrollWidth <= link.clientWidth + 1,
        }))`);
        assert.deepEqual(links.map(link => link.name), ['first.txt', 'گزارش_' + 'آ'.repeat(42) + '.txt']);
        assert.ok(links.every(link => link.visible === link.name && link.size === '7 B'
            && link.icon.includes('fa-file-alt') && link.media && link.accessible && link.fits));
    }
    await closeComment();
}
function row(pk) {
    return `[data-proposal="${pk}"]`;
}

async function checkProposalDisplay(selector, expected) {
    const values = await evaluate(`['total', 'remaining', 'capacity'].map(key =>
        ${select(selector)}.querySelector('[data-proposal-' + key + ']').textContent)`);
    assert.deepEqual(values, expected);
}

async function checkOtherPending(selector, total, expected) {
    const details = selector + ' .pk-other-proposals';
    const summary = details + ' summary';
    assert.equal(await evaluate(`${select(details)}.open`), false);
    assert.equal(await evaluate(`${select(details + ' [data-proposal-other-total]')}.textContent`), total);
    await evaluate(`${select(summary)}.focus()`);
    assert.equal(await evaluate(`document.activeElement === ${select(summary)}`), true,
        'Pending breakdown summary did not receive focus');
    await key('Enter', 'Enter', 13);
    await waitFor('pending breakdown did not open', `${select(details)}.open`);
    const entries = await evaluate(`[...${select(details)}.querySelectorAll('li')].map(entry =>
        [entry.querySelector('bdi')?.textContent, entry.querySelector('strong')?.textContent])`);
    assert.deepEqual(entries, expected);
    await key('Enter', 'Enter', 13);
    await waitFor('pending breakdown did not close', `!${select(details)}.open`);
}

async function checkProposalIdentity(data, fa, width) {
    const identity = await evaluate(`(() => {
        const row = ${select(row(data.pending))};
        const group = row.querySelector('.pk-proposal-identity');
        const fields = [...group.querySelectorAll('[data-proposal-order],[data-proposal-sku],[data-proposal-part]')];
        const rects = fields.map(field => field.getBoundingClientRect());
        const long = ${select(row(data.unchanged) + ' .pk-proposal-identity')};
        return {
            values: fields.map(field => field.textContent),
            tooltips: fields.map(field => field.title),
            direction: getComputedStyle(group).direction,
            inline: Math.max(...rects.map(rect => rect.top)) - Math.min(...rects.map(rect => rect.top)) < 8,
            longPart: long.querySelector('[data-proposal-part]').textContent,
            fits: [group, long, row].every(node => node.scrollWidth <= node.clientWidth + 1),
        };
    })()`);
    assert.deepEqual(identity.values, [data.number, data.pending_sku, data.part]);
    assert.deepEqual(identity.tooltips, identity.values);
    assert.equal(identity.direction, fa ? 'rtl' : 'ltr');
    assert.equal(identity.longPart, data.long_part);
    assert.equal(identity.fits, true);
    if (width === 1440) assert.equal(identity.inline, true);
}

async function checkProposalActions(selector, fa) {
    const layout = await evaluate(`(() => {
        const row = ${select(selector)};
        const actions = row.querySelector('.pk-proposal-actions');
        const decisions = actions.querySelector('.pk-proposal-decisions');
        const comment = actions.querySelector('.pk-comment-button');
        const group = decisions.getBoundingClientRect();
        const button = comment.getBoundingClientRect();
        const bounds = actions.getBoundingClientRect();
        return {
            direction: getComputedStyle(actions).direction,
            startAligned: Math.abs(${fa ? 'group.right - bounds.right' : 'group.left - bounds.left'}) < 2,
            endAligned: Math.abs(${fa ? 'button.left - bounds.left' : 'button.right - bounds.right'}) < 2,
            together: decisions.querySelectorAll('button').length === 2,
            fits: actions.scrollWidth <= actions.clientWidth + 1 && row.scrollWidth <= row.clientWidth + 1,
            accessible: comment.title === comment.getAttribute('aria-label') && comment.title !== comment.dataset.commentLabel,
        };
    })()`);
    assert.deepEqual(layout, {
        direction: fa ? 'rtl' : 'ltr', startAligned: true, endAligned: true,
        together: true, fits: true, accessible: true,
    });
}

async function checkReadinessFilter(data, verifySelection) {
    const table = 'jQuery("#quick-packing-list").DataTable()';
    const shipping = '#id_estimated_shipping_start_date';
    const enable = '#pk-ready-enable';
    const mode = '#pk-ready-mode';
    const include = '#pk-ready-gio';
    const target = '#row-' + data.order;
    const change = (selector, value) => `(() => {
        const field = ${select(selector)};
        field.value = ${quote(value)};
        field.dispatchEvent(new Event('change', {bubbles: true}));
    })()`;
    await waitFor('Picker did not initialize', `jQuery.fn.dataTable.isDataTable('#quick-packing-list')
        && !!${table}.ajax.json() && !!${select(target + ' .packing-readiness')}`);
    const original = await evaluate(`${table}.ajax.json().recordsFiltered`);
    const initialDraw = await evaluate(`${table}.ajax.json().draw`);
    const initial = await evaluate(`({
        disabled: ${select(enable)}.disabled, checked: ${select(enable)}.checked,
        missing: !${select('[data-key="pk_ready_missing"]')}.hidden,
        inputs: document.querySelectorAll(${quote(shipping)}).length
    })`);
    assert.deepEqual(initial, {disabled: true, checked: false, missing: true, inputs: 1});
    await evaluate(change(shipping, data.today));
    assert.equal(await evaluate(`${select(enable)}.disabled`), false);
    assert.equal(await evaluate(`${table}.ajax.json().draw`), initialDraw);

    async function redraw(action, present, active = true) {
        const draw = await evaluate(`${table}.ajax.json().draw`);
        await evaluate(action);
        await waitFor('Picker failed to redraw with the changed readiness filter', `
            ${table}.ajax.json().draw > ${draw} && !!${select(target)} === ${present}`);
        const params = await evaluate(`${table}.ajax.params()`);
        assert.equal(params.packing_ready_by, active ? await evaluate(`${select(shipping)}.value`) : undefined);
        if (active) {
            assert.equal(params.packing_ready_mode, await evaluate(`${select(mode)}.value`));
            assert.equal(params.packing_include_gio, await evaluate(`${select(include)}.checked ? "1" : "0"`));
        } else {
            assert.equal(await evaluate(`${table}.ajax.json().recordsFiltered`), original);
            assert.equal(params.packing_ready_mode, undefined);
            assert.equal(params.packing_include_gio, undefined);
        }
        if (verifySelection) await verifySelection();
    }

    await redraw(`${select(enable)}.click()`, true);
    assert.equal(await evaluate(`${select(mode)}.value`), 'partial');
    await redraw(change(mode, 'full'), false);
    await redraw(`${select(include)}.click()`, false);
    await redraw(change(shipping, data.cutoff), true);
    await redraw(`${select(include)}.click()`, false);
    await redraw(`${select(enable)}.click()`, true, false);
    assert.equal(await evaluate(`${select(shipping)}.value`), data.cutoff);
    await redraw(`${select(enable)}.click()`, true);
    assert.equal(await evaluate(`${select(mode)}.value`), 'partial');
    await redraw(change(shipping, data.past), true, false);
    assert.equal(await evaluate(`${select(enable)}.disabled && !${select('[data-key="pk_ready_past"]')}.hidden`), true);
    await evaluate(change(shipping, ''));
    assert.equal(await evaluate(`${select(enable)}.disabled && !${select('[data-key="pk_ready_missing"]')}.hidden`), true);
}

async function scenario(data) {
    const fa = data.lang === 'fa';
    const width = fa ? 375 : 1440;
    await send('Emulation.setDeviceMetricsOverride', {width, height: 900, deviceScaleFactor: 1, mobile: false});
    await send('Page.navigate', {url: fixture.origin + data.create_path + '?lang=' + data.lang});
    await waitFor('New draft filter missing', `location.pathname === ${quote(data.create_path)}
        && !!${select('#pk-ready-enable')}`);
    await checkReadinessFilter(data);
    assert.equal(posts.filter(post => post.url === fixture.origin + data.create_path).length, 0);
    await send('Page.navigate', {url: fixture.origin + data.path + '?lang=' + data.lang});
    const editor = row(data.pending) + ' .pk-numeric-editor';
    const canonical = row(data.pending) + ' [data-proposal-quantity]';
    await waitFor('Quick Packing editor did not appear', `${select(editor)} !== null`);
    await evaluate(`localStorage.setItem('Dason-language', ${quote(data.lang)})`);
    await waitFor('language did not apply', `getComputedStyle(document.getElementById("packing-form-panel")).direction === ${quote(fa ? 'rtl' : 'ltr')}`);
    const timeOrigin = await evaluate('performance.timeOrigin');
    await evaluate(`jQuery(document).on('ajaxError.packingUX03', (_, xhr, options) => {
        if (options.type === 'POST' && options.url === location.pathname) {
            window.packingSaveDiagnostic = {status: xhr.status, payload: xhr.responseJSON};
        }
    })`);
    assert.equal(await evaluate(`${select(editor)}.readOnly`), false);
    assert.equal(await evaluate(`!!${select(row(data.pending) + ' [data-action="edit"]')}`), false);
    await checkProposalDisplay(row(data.pending), ['30,000', '30,000', '22,000']);
    await checkProposalDisplay(row(data.unchanged), ['4,000', '4,000', '0']);
    await checkProposalIdentity(data, fa, width);
    const alternate = fa ? 1440 : 375;
    for (const viewport of [alternate, width]) {
        await send('Emulation.setDeviceMetricsOverride', {
            width: viewport, height: 900, deviceScaleFactor: 1, mobile: false,
        });
        await waitFor('viewport change', `window.innerWidth === ${viewport}`);
        await checkProposalIdentity(data, fa, viewport);
    }
    await checkOtherPending(row(data.pending), '1,435', [['QA-125', '1,234.5001'], [data.fallback, '200.4999']]);
    assert.equal(await evaluate(`${select(row(data.unchanged) + ' [data-proposal-other-total]')}.textContent`), '0');
    await checkProposalActions(row(data.pending), fa);

    await click(editor);
    await selectAll();
    for (const [char, expected] of [['1','1'], ['2','12'], ['3','123'], ['4','1,234']]) {
        await input(char);
        assert.equal(await evaluate('document.activeElement.value'), expected);
    }
    await evaluate('document.activeElement.setSelectionRange(2, 2)');
    await input('9');
    assert.deepEqual(await evaluate('[document.activeElement.value, document.activeElement.selectionStart]'), ['19,234', 2]);
    await key('Backspace', 'Backspace', 8);
    assert.equal(await evaluate('document.activeElement.value'), '1,234');
    await evaluate('document.activeElement.setSelectionRange(1, 1)');
    await key('Delete', 'Delete', 46);
    assert.equal(await evaluate('document.activeElement.value'), '134');

    await selectAll();
    await paste('12,34.5');
    assert.equal(await evaluate('document.activeElement.getAttribute("aria-invalid")'), 'true');
    await click('#packing-top-save');
    assert.equal(await evaluate('performance.timeOrigin'), timeOrigin);
    assert.equal(posts.filter(post => post.url === fixture.origin + data.path).length, 0);
    await click(editor);
    await selectAll();
    await paste(fa ? '۱٬۲۳۴٫۵۰۰۰' : '1,234.5000');
    assert.deepEqual(await evaluate(`[document.activeElement.value,${select(canonical)}.value,${select(editor)}.name]`),
        ['1,234.5000', '1234.5000', '']);
    await input('0');
    assert.equal(await evaluate('document.activeElement.getAttribute("aria-invalid")'), 'true');
    await key('Backspace', 'Backspace', 8);
    assert.equal(await evaluate(`${select(canonical)}.value`), '1234.5000');

    // Changing only zero padding must not stage another proposal edit.
    await click(row(data.unchanged) + ' .pk-numeric-editor');
    await selectAll();
    await paste('1234.5');
    assert.equal(await evaluate(`${select(row(data.unchanged) + ' [data-proposal-decision]')}.textContent`), '');
    await click(row(data.pending) + ' [data-proposal-note]');
    await input('Direct edit ' + data.lang);
    assert.equal(await evaluate(`${select(editor)}.value`), '1,234.5');
    await click(row(data.pending) + ' [data-action="confirm"]');
    await click(row(data.pending) + ' [data-action="undo"]');
    assert.equal(await evaluate(`${select(row(data.pending))}.dataset.decision`), undefined);

    await click('#quick-packing-list_wrapper input[type="search"]');
    await input(data.sku);
    await waitFor('Picker search did not settle', `jQuery('#quick-packing-list').DataTable().ajax.json().recordsFiltered === 1`);
    const add = `#row-${data.order} button[data-kind="actual"]`;
    await waitFor('actual Add button missing', `!!${select(add)}`);
    const propose = `#row-${data.order} button[data-kind="proposal"]`;
    const staged = `#pk-proposal-rows [data-order-id="${data.order}"]`;
    const actual = `#formset-container [data-order-id="${data.order}"]`;
    await click(propose);
    await checkProposalDisplay(staged, ['7,000', '5,749.75', '3,749.75']);
    await checkOtherPending(staged, '125.25', [['QA-125', '125.25']]);
    assert.equal(await evaluate(`${select(staged + ' [data-proposal-sku]')}.textContent`), data.sku);
    await click(staged + ' [data-action="remove"]');
    assert.equal(await evaluate(`!!${select(staged)}`), false);
    await click(propose);
    await click(add);
    const actualEditor = actual + ' .pk-quantity-box .pk-numeric-editor';
    await waitFor('Actual quantity editor missing', `!!${select(actualEditor)}`);
    await evaluate(`${select(actualEditor)}.focus()`);
    assert.equal(await evaluate(`document.activeElement === ${select(actualEditor)}`), true);
    await selectAll();
    await paste('2,000.25');
    assert.equal(await evaluate(`${select(actual + ' .packing-quantity')}.value`), '2000.25');
    await click(row(data.pending) + ' [data-action="confirm"]');
    const note = row(data.pending) + ' [data-proposal-note]';
    const state = () => evaluate(`({
        decision: ${select(row(data.pending))}.dataset.decision,
        note: ${select(note)}.value,
        quantity: ${select(canonical)}.value,
        staged: ${select(staged + ' [data-proposal-quantity]')}.value,
        actual: ${select(actual + ' .packing-quantity')}.value,
        search: ${select('#quick-packing-list_wrapper input[type="search"]')}.value,
        description: ${select('#id_description')}.value
    })`);
    await evaluate(`${select('#id_description')}.value = 'QA unsaved description'`);
    const savedState = await state();
    assert.equal(savedState.decision, 'confirm');
    await checkReadinessFilter(data, async () => assert.deepEqual(await state(), savedState));
    await click(row(data.pending) + ' [data-action="undo"]');
    await click(staged + ' [data-action="remove"]');

    const item = `[data-comment-url$="/comments/item/${data.item}/"]`;
    const proposal = `[data-comment-url$="/comments/proposal/${data.pending}/"]`;
    const document = `[data-comment-url$="/comments/packing/${data.packing}/"]`;
    await postComment(document, 'Document ' + data.lang);
    await postComment(item, 'Actual ' + data.lang);
    await postComment(proposal, '<b>Original ' + data.lang + '</b>', true);
    assert.equal(await evaluate('performance.timeOrigin'), timeOrigin);
    assert.equal(await evaluate(`${select(actual + ' .packing-quantity')}.value`), '2000.25');
    assert.equal(await evaluate(`${select(row(data.pending) + ' [data-proposal-note]')}.value`), 'Direct edit ' + data.lang);

    assert.equal(posts.filter(post => post.url === fixture.origin + data.path).length, 0);
    await click(row(data.pending) + ' [data-action="confirm"]');
    await click(row(data.rejected) + ' [data-action="cancel"]');
    await click('#packing-top-save');
    try {
        await waitFor('operational Save did not finish', `performance.timeOrigin !== ${timeOrigin}
            && !!${select(proposal)} && ${select(modal)}?.dataset.commentReady === 'true'`);
    } catch (error) {
        const details = await evaluate(`({
            feedback: document.querySelector('#ajax-response')?.textContent.trim(),
            toast: document.querySelector('#packing-toast-message')?.textContent.trim(),
            invalid: [...document.querySelectorAll('input:invalid, input[aria-invalid="true"]')].map(input =>
                [input.name, input.value, input.validationMessage]),
            decisions: [...document.querySelectorAll('[data-decision]')].map(row => row.dataset.decision),
            pathname: location.pathname, ajax: window.packingSaveDiagnostic
        })`);
        console.error('Quick Packing save diagnostics', details);
        throw error;
    }
    const saves = posts.filter(post => post.url === fixture.origin + data.path);
    assert.equal(saves.length, 1, 'Expected one operational Save POST');
    assert.match(saves[0].body, /name="form-1-quantity"\r\n\r\n2000\.25\r\n/);
    assert.match(saves[0].body, /"quantity":"1234\.5000"/);
    assert.equal(await evaluate(`${select(proposal)}.dataset.commentTitleKey`), 'pk_comment_original_proposal');
    assert.equal(await evaluate(`!!${select(row(data.rejected) + ' .pk-other-proposals')}`), false);
    assert.equal(await evaluate(`${select(row(data.unchanged) + ' [data-proposal-other-total]')}.textContent`), '0');
    await waitFor('confirmed row comment labels missing', `${select(proposal)}.title !== ${select(proposal)}.dataset.commentLabel`);
    const pair = await evaluate(`(() => {
        const original = ${select(proposal)};
        const actual = original.closest('.pk-comment-tools').querySelector('[data-comment-title-key="pk_comment_item"]');
        return {
            primary: actual.classList.contains('btn-light-primary'),
            accent: original.classList.contains('btn-light-warning'),
            colors: getComputedStyle(actual).color !== getComputedStyle(original).color,
            shapes: actual.querySelector('svg').innerHTML !== original.querySelector('svg').innerHTML,
            labels: actual.getAttribute('aria-label') !== original.getAttribute('aria-label'),
            counts: [actual, original].map(button => button.querySelector('[data-comment-count]').textContent),
        };
    })()`);
    assert.deepEqual(pair, {primary: true, accent: true, colors: true, shapes: true, labels: true, counts: ['0', '1']});
    assert.equal(await evaluate(`${select(proposal + ' [data-comment-count]')}.textContent`), '1');
    await click(proposal);
    await waitFor('closed proposal comment missing', `${select(modal + ' .pk-comment-text')}?.textContent === ${quote('<b>Original ' + data.lang + '</b>')}`);
    assert.equal(await evaluate(`${select(modal + ' [data-comment-form]')}.hidden`), true);
    assert.equal(await evaluate(`${select(modal + ' [data-comment-history] article')}.querySelectorAll('a').length`), 2);
    await closeComment();
    console.log(`PASS Chrome ${data.lang} ${width}px: readiness filters, proposal balances and actions, live editing, independent comments, attachments, mixed Save`);
}

try {
    const {targetId} = await send('Target.createTarget', {url: 'about:blank'}, true);
    ({sessionId: session} = await send('Target.attachToTarget', {targetId, flatten: true}, true));
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Fetch.enable', {patterns: [{urlPattern: '*'}]});
    await send('Network.setCookie', {name: fixture.cookie_name, value: fixture.cookie, url: fixture.origin + '/'});
    for (const data of fixture.fixtures) {
        await send('Page.addScriptToEvaluateOnNewDocument', {
            source: `try {localStorage.setItem('Dason-language', ${quote(data.lang)});} catch (_) {}`,
        });
        await scenario(data);
    }
    const regressions = errors.filter(error => !(
        error.includes('dueDate.flatpickr is not a function') && error.includes('new-target.js')
    ));
    assert.deepEqual(regressions, []);
    if (errors.length) console.log('Observed the deferred shared new-target.js flatpickr error.');
    assert.equal(await evaluate(`fetch('/_packing_ux03_test_done/', {
        method: 'POST', headers: {'X-CSRFToken': document.cookie.split('; ').find(x => x.startsWith('csrftoken='))?.split('=')[1] || ''}
    }).then(response => response.status)`), 204);
    completed = true;
} finally {
    if (session && !completed) {
        console.error('Browser POST paths:', posts.map(post => new URL(post.url).pathname));
        const status = await evaluate(`({
            pathname: location.pathname,
            commentModalShown: document.querySelector('#pk-comment-modal').classList.contains('show'),
            commentStatus: document.querySelector('[data-comment-status]').textContent
        })`).catch(() => null);
        if (status) console.error('Browser state:', status);
        const finishPath = '/_packing_ux03_test_done/';
        await evaluate(`location.origin === ${quote(fixture.origin)} && fetch(${quote(finishPath)}, {
            method: 'POST', headers: {'X-CSRFToken': document.cookie.split('; ').find(x => x.startsWith('csrftoken='))?.split('=')[1] || ''}
        }).then(response => response.status)`).catch(() => {});
    }
    await send('Browser.close', {}, true).catch(() => {});
    await fs.rm(profile, {recursive: true, force: true, maxRetries: 4}).catch(() => {});
}
