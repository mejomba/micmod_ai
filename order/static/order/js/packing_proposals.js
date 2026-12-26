// Format presentation only: never round, coerce or rewrite a submitted value.
function packingNumericDisplay(raw) {
    const value = String(raw ?? '').trim();
    const normalized = value.replace(/[۰-۹٠-٩٫]/g, char =>
        char === '٫' ? '.' : String(char.charCodeAt(0) & 15));
    const match = /^([+-]?)([0-9]*)(?:\.([0-9]*))?(?:e([+-]?[0-9]+))?$/i.exec(normalized);
    if (!match) return value;
    const [, sign, whole, decimals = '', exponent = '0'] = match;
    const digits = whole + decimals;
    const shift = Number(exponent);
    if (!digits || Math.abs(shift) > 400) return value;

    const point = whole.length + shift;
    const integer = (point <= 0 ? '0' : digits.slice(0, point).padEnd(point, '0'))
        .replace(/^0+(?=\d)/, '').replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    const fraction = (point <= 0 ? '0'.repeat(-point) + digits : digits.slice(point))
        .replace(/0+$/, '');
    return (sign === '-' ? sign : '') + integer + (fraction ? '.' + fraction : '');
}

// The named native input is the canonical value and validation control.
// The nameless editor only handles presentation, selection and localized digits.
const packingNumericEditors = new WeakMap();
const packingNormalizeDigits = value => value.replace(/[۰-۹٠-٩٫٬]/g, char =>
    char === '٫' ? '.' : char === '٬' ? ',' : String(char.charCodeAt(0) & 15));
const packingNumberSyntax = /^-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:e[+-]?[0-9]+)?$/i;

function packingNumericToken(text, generatedGrouping = false) {
    const normalized = packingNormalizeDigits(text);
    if (!generatedGrouping && normalized.includes(',')
        && !/^-?\d{1,3}(?:,\d{3})+(?:\.\d*)?(?:e[+-]?\d+)?$/i.test(normalized)) {
        return null;
    }
    return normalized.replace(/,/g, '');
}

function packingGroupWhileTyping(value) {
    return value.replace(/^-?\d+/, whole => whole.replace(/\B(?=(\d{3})+(?!\d))/g, ','));
}

function packingCaretOffset(value, position) {
    return value.slice(0, position).replace(/,/g, '').length;
}

function packingCaretPosition(value, offset) {
    let position = 0;
    while (offset > 0 && position < value.length) {
        if (value[position++] !== ',') offset--;
    }
    return position;
}

function packingProposalQuantityFits(raw) {
    if (!packingNumberSyntax.test(raw) || raw.length > 64) return false;
    const [digits, exponent = '0'] = raw.toLowerCase().split('e');
    const scale = (digits.split('.')[1]?.length || 0) - Number(exponent);
    return scale <= 4;
}

function packingProposalQuantityKey(raw) {
    return packingProposalQuantityFits(raw) ? packingNumericDisplay(raw) : raw;
}

function syncPackingNumericInput(input) {
    if (!input) return;
    let state = packingNumericEditors.get(input);
    if (!state) {
        const wrapper = document.createElement('span');
        wrapper.className = 'pk-numeric-control';
        const editor = document.createElement('input');
        editor.type = 'text';
        editor.className = 'form-control pk-numeric-editor';
        if (input.classList.contains('form-control-sm')) editor.classList.add('form-control-sm');
        editor.inputMode = input.inputMode || 'decimal';
        editor.dir = 'ltr';
        editor.autocomplete = 'off';
        editor.spellcheck = false;
        for (const attr of ['aria-label', 'aria-labelledby', 'aria-describedby', 'placeholder']) {
            if (input.hasAttribute(attr)) editor.setAttribute(attr, input.getAttribute(attr));
        }
        if (input.id && input.labels.length) {
            editor.id = input.id + '-numeric-editor';
            for (const label of input.labels) if (label.htmlFor) label.htmlFor = editor.id;
        }
        if (input.required) editor.setAttribute('aria-required', 'true');
        input.before(wrapper);
        wrapper.append(editor, input);
        input.tabIndex = -1;
        input.setAttribute('aria-hidden', 'true');

        state = {editor, canonical: input.value, invalid: false, grouped: true};
        packingNumericEditors.set(input, state);

        function apply(text, start, end, generatedGrouping, direction = 'none') {
            editor.setCustomValidity('');
            const raw = packingNumericToken(text, generatedGrouping);
            const syntax = raw === '' || (raw !== null && packingNumberSyntax.test(raw)
                && Number.isFinite(Number(raw)));
            const proposal = input.hasAttribute('data-proposal-quantity');
            state.invalid = !syntax || (proposal && raw !== '' && !packingProposalQuantityFits(raw));
            const intermediate = raw !== null
                && /^-?(?:\d*(?:\.\d*)?|\d+(?:\.\d+)?e[+-]?)$/i.test(raw);
            state.grouped = raw !== null && (syntax || intermediate);
            if (state.grouped) {
                const grouped = packingGroupWhileTyping(raw);
                editor.value = grouped;
                editor.setSelectionRange(
                    packingCaretPosition(grouped, packingCaretOffset(text, start)),
                    packingCaretPosition(grouped, packingCaretOffset(text, end)),
                    direction,
                );
            }
            if (!state.invalid) {
                input.value = raw;
                state.invalid = raw !== '' && input.value === '';
                state.canonical = input.value;
                if (!state.invalid) input.dispatchEvent(new Event('input', {bubbles: true}));
            }
            editor.setAttribute('aria-invalid', String(state.invalid || !input.validity.valid));
        }

        function replaceSelection(insert, malformed = false) {
            const {value, selectionStart: start, selectionEnd: end} = editor;
            const before = state.grouped ? value.slice(0, start).replace(/,/g, '') : value.slice(0, start);
            const after = state.grouped ? value.slice(end).replace(/,/g, '') : value.slice(end);
            editor.value = before + insert + after;
            if (malformed) {
                state.invalid = true;
                state.grouped = false;
                editor.setSelectionRange(before.length + insert.length, before.length + insert.length);
                editor.setAttribute('aria-invalid', 'true');
                return;
            }
            apply(editor.value, before.length + insert.length, before.length + insert.length, false);
        }

        editor.addEventListener('beforeinput', event => {
            const {value, selectionStart: start, selectionEnd: end} = editor;
            state.generatedGrouping = state.grouped && !/[٬,]/.test(event.data ?? '');
            if (!state.grouped || start !== end || !event.cancelable) return;
            // Delete the digit across a generated comma rather than reinsert the comma.
            if (event.inputType === 'deleteContentBackward' && value[start - 1] === ',') {
                event.preventDefault();
                editor.setSelectionRange(start - 2, start);
                replaceSelection('');
            } else if (event.inputType === 'deleteContentForward' && value[start] === ',') {
                event.preventDefault();
                editor.setSelectionRange(start, start + 2);
                replaceSelection('');
            }
        });
        editor.addEventListener('input', event => {
            if (event.isComposing) return;
            apply(editor.value, editor.selectionStart, editor.selectionEnd, !!state.generatedGrouping,
                editor.selectionDirection);
            state.generatedGrouping = false;
        });
        editor.addEventListener('compositionend', () => {
            apply(editor.value, editor.selectionStart, editor.selectionEnd, state.grouped);
        });
        editor.addEventListener('paste', event => {
            const pasted = event.clipboardData?.getData('text');
            if (pasted === undefined) return;
            event.preventDefault();
            const token = packingNumericToken(pasted.trim());
            replaceSelection(token ?? pasted, token === null);
        });
        editor.addEventListener('focus', () => { state.focusValue = input.value; });
        editor.addEventListener('blur', () => {
            if (state.invalid) return;
            editor.value = packingNumericDisplay(input.value);
            if (state.focusValue !== input.value) {
                input.dispatchEvent(new Event('change', {bubbles: true}));
            }
        });
        input.addEventListener('focus', () => {
            editor.disabled = input.disabled;
            editor.focus();
        });
        input.addEventListener('change', () => syncPackingNumericInput(input));
        new MutationObserver(() => syncPackingNumericInput(input)).observe(input, {
            attributes: true, attributeFilter: ['disabled', 'readonly', 'class', 'value', 'min', 'max', 'step'],
        });
        editor.value = packingNumericDisplay(input.value);
    }
    const {editor} = state;
    if (input.value !== state.canonical || input.disabled) {
        state.canonical = input.value;
        state.invalid = false;
        state.grouped = true;
        editor.value = packingNumericDisplay(input.value);
    }
    editor.disabled = input.disabled;
    editor.readOnly = input.readOnly;
    editor.classList.toggle('border-danger', input.classList.contains('border-danger'));
}

function validatePackingNumericInputs(root, message) {
    for (const input of root.querySelectorAll('input[type="number"]')) {
        const state = packingNumericEditors.get(input);
        if (!state || input.disabled || input.readOnly
            || input.closest('.is-pending-delete')
            || input.closest('[data-decision="cancel"]')) continue;
        const {valid, rangeOverflow, rangeUnderflow, stepMismatch} = input.validity;
        // Hold existing operational amounts when only row metadata is edited.
        const existingQuantity = input.matches('.packing-existing-quantity') && rangeOverflow
            && !rangeUnderflow && !stepMismatch && Number(input.value) === Number(input.defaultValue);
        if (state.invalid || (!valid && !existingQuantity)) {
            state.editor.setAttribute('aria-invalid', 'true');
            state.editor.setCustomValidity(state.invalid ? message : input.validationMessage);
            state.editor.addEventListener('input', () => state.editor.setCustomValidity(''), {once: true});
            state.editor.focus();
            state.editor.reportValidity();
            return false;
        }
    }
    return true;
}

function syncPackingNumericDisplays(root) {
    if (!root) return;
    root.querySelectorAll('input[type="number"]').forEach(syncPackingNumericInput);
    root.querySelectorAll('[data-pk-number]').forEach(node => {
        node.textContent = packingNumericDisplay(node.textContent);
    });
}

function packingProposalRows(root, template, translate, refresh) {
    const rows = () => [...root.querySelectorAll('[data-packing-row="proposal"]')];
    const fields = row => ({
        quantity: row.querySelector('[data-proposal-quantity]'),
        note: row.querySelector('[data-proposal-note]'),
    });
    function command(row) {
        const {quantity, note} = fields(row);
        if (!quantity) return null;
        const values = {quantity: quantity.value, note: note.value.trim()};
        if (!row.dataset.proposal) return {action: 'add', order: row.dataset.orderId, ...values};
        const changed = packingProposalQuantityKey(values.quantity) !== packingProposalQuantityKey(quantity.defaultValue)
            || values.note !== note.defaultValue.trim();
        const action = row.dataset.decision || (changed ? 'edit' : '');
        if (!action) return null;
        return {
            action, proposal: row.dataset.proposal, revision: row.dataset.revision,
            ...(action === 'edit' || (action === 'confirm' && changed) ? values : {}),
        };
    }

    function showDecision(row) {
        const staged = command(row);
        const decision = row.querySelector('[data-proposal-decision]');
        if (!decision) return;
        const labels = {edit: 'pk_stage_edit', confirm: 'pk_stage_confirm', cancel: 'pk_stage_reject'};
        decision.textContent = staged ? translate(labels[staged.action]) : '';
        row.querySelector('[data-action="undo"]').hidden = !row.dataset.decision;
        row.querySelector('[data-action="confirm"]').setAttribute('aria-pressed', String(row.dataset.decision === 'confirm'));
        row.querySelector('[data-action="cancel"]').setAttribute('aria-pressed', String(row.dataset.decision === 'cancel'));
    }

    root.addEventListener('input', event => {
        const row = event.target.closest('[data-packing-row="proposal"]');
        if (row) showDecision(row);
    });
    root.addEventListener('click', event => {
        const action = event.target.closest('button[data-action]')?.dataset.action;
        if (!action) return;
        const row = event.target.closest('[data-packing-row="proposal"]');
        if (!row) return;
        if (action === 'remove') {
            row.remove();
            refresh();
            return;
        }
        if (action === 'undo') {
            delete row.dataset.decision;
        } else {
            row.dataset.decision = action;
        }
        showDecision(row);
    });

    function pendingOrderIds() {
        return rows().filter(row => row.dataset.status === 'pending').map(row => row.dataset.orderId);
    }

    function stage(data) {
        if (!template || pendingOrderIds().includes(data.orderId)) return;
        const row = template.content.firstElementChild.cloneNode(true);
        row.dataset.orderId = data.orderId;
        row.dataset.saveRow = 'proposal-new-' + data.orderId;
        if (data.orderPrices) {
            const prices = document.createElement('span');
            prices.className = 'order-prices';
            prices.textContent = data.orderPrices;
            row.querySelector('.pk-proposal-identity').appendChild(prices);
        }
        for (const [key, value] of [
            ['order', data.orderNumber || data.orderId], ['sku', data.sku], ['part', data.partNumber],
        ]) {
            const field = row.querySelector('[data-proposal-' + key + ']');
            field.title = value || '';
            field.textContent = value || '—';
        }
        for (const [selector, source] of [
            ['[data-proposal-stage]', data.stage],
            ['[data-proposal-reason]', data.reason],
        ]) {
            if (source) Object.assign(row.querySelector(selector).dataset, source.dataset);
        }
        row.querySelector('[data-proposal-capacity]').textContent = data.capacity;
        row.querySelector('[data-proposal-total]').textContent = data.totalQuantity;
        row.querySelector('[data-proposal-remaining]').textContent = data.remainingInOrder;
        const other = data.otherPending;
        if (other?.packings.length) {
            row.querySelector('[data-proposal-other-total]').textContent = other.total;
            const list = row.querySelector('[data-proposal-other-list]');
            list.replaceChildren();
            for (const entry of other.packings) {
                const line = document.createElement('li');
                const number = document.createElement('bdi');
                number.textContent = entry.number;
                const quantity = document.createElement('strong');
                quantity.setAttribute('data-pk-number', '');
                quantity.textContent = entry.quantity;
                line.append(number, quantity);
                list.append(line);
            }
        }
        root.insertBefore(row, [...root.children].find(candidate => candidate.dataset.status !== 'pending') || null);
        syncPackingNumericDisplays(row);
        refresh(row);
        fields(row).quantity.focus();
        row.scrollIntoView({behavior: 'smooth', block: 'nearest'});
    }

    return {
        commands: () => rows().map(command).filter(Boolean),
        pendingOrderIds,
        stage,
        translateDecisions: () => rows().forEach(showDecision),
        setBusy: busy => { root.inert = busy; },
    };
}
