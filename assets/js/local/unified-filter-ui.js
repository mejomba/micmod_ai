/* Standalone accessible base controls. Mount explicitly on an empty host.
 * No document-level handlers, auto-init, network or framework dependency.
 * The final responsive drawer, Select2/calendar integrations and translated
 * page labels are introduced by the pilot/essential-feature phases.
 */
(function (root) {
    "use strict";
    const mounted = new WeakMap();
    let sequence = 0;
    const defaults = {
        filters: "Filters", apply: "Apply", reset: "Clear draft", discard: "Discard",
        pending: "Unapplied changes", empty: "No active filters", any: "Any",
        yes: "Yes", no: "No", remove: "Remove", invalid: "Check the filter values.",
        failed: "Unable to apply filters."
    };
    function element(doc, tag, className, value) {
        const node = doc.createElement(tag);
        if (className) node.className = className;
        if (value !== undefined) node.textContent = value;
        return node;
    }
    function button(doc, label, action) {
        const node = element(doc, "button", "uf-button", label);
        node.type = "button";
        node.dataset.ufAction = action;
        return node;
    }
    function mount(host, state, options = {}) {
        if (mounted.has(host) || host.childElementCount) throw new Error("Use an empty, unmounted filter host");
        if (typeof options.onApply !== "function") throw new Error("onApply is required");
        const doc = host.ownerDocument, prefix = "uf-" + (++sequence) + "-";
        const labels = {...defaults};
        Object.keys(defaults).forEach(key => {
            const attr = "uf" + key[0].toUpperCase() + key.slice(1);
            if (host.dataset[attr]) labels[key] = host.dataset[attr];
        });
        Object.assign(labels, options.labels || {});
        const choiceLabel = options.choiceLabel || ((_field, value) => value);
        const schema = state.schema();
        const fields = new Map(schema.fields.map(f => [f.key, f]));
        const controls = new Map();
        const panel = element(doc, "div", "uf-core");
        const toolbar = element(doc, "div", "uf-toolbar");
        const details = element(doc, "details", "uf-details");
        const summary = element(doc, "summary", "uf-summary", labels.filters);
        const count = element(doc, "span", "uf-count", "0");
        summary.append(" ", count);
        const pending = element(doc, "span", "uf-pending", labels.pending);
        pending.hidden = true;
        const chips = element(doc, "div", "uf-chips");
        const form = element(doc, "div", "uf-fields");
        const actions = element(doc, "div", "uf-actions");
        const apply = button(doc, labels.apply, "apply");
        const reset = button(doc, labels.reset, "reset");
        const discard = button(doc, labels.discard, "discard");
        const status = element(doc, "div", "uf-status");
        status.setAttribute("role", "status");
        status.setAttribute("aria-live", "polite");
        actions.append(apply, reset, discard);
        details.append(summary, form, actions);
        toolbar.append(pending, chips);
        panel.append(toolbar, details, status);

        function option(select, value, label) {
            const node = element(doc, "option", "", label);
            node.value = value;
            select.append(node);
        }
        for (const field of schema.fields) {
            const wrapper = element(doc, "div", "uf-field");
            const label = element(doc, "label", "uf-label", field.label);
            const id = prefix + field.key;
            let input;
            if (["choice", "multichoice", "boolean"].includes(field.kind)) {
                input = element(doc, "select", "uf-input");
                input.multiple = field.kind === "multichoice";
                if (!input.multiple) option(input, "", options.emptyChoiceLabel?.(field) || labels.any);
                if (field.kind === "boolean") {
                    option(input, "true", labels.yes);
                    option(input, "false", labels.no);
                } else for (const value of field.choices) option(input, value, choiceLabel(field, value));
            } else {
                input = element(doc, "input", "uf-input");
                input.type = field.kind === "date" && options.nativeDates ? "date" : "text";
                input.maxLength = field.maxLength;
                if (field.kind === "date") input.placeholder = "YYYY-MM-DD";
                if (field.kind === "integer") input.inputMode = "numeric";
                if (field.kind === "decimal") input.inputMode = "decimal";
            }
            input.id = id;
            input.dataset.ufField = field.key;
            label.htmlFor = id;
            const error = element(doc, "div", "uf-field-error");
            error.id = id + "-error";
            input.setAttribute("aria-describedby", error.id);
            wrapper.append(label, input, error);
            form.append(wrapper);
            controls.set(field.key, {input, error});
        }

        function showErrors(errors = {}) {
            controls.forEach(({input,error}, key) => {
                const code = Object.prototype.hasOwnProperty.call(errors, key) ? errors[key] : "";
                error.textContent = code ? (options.errorLabel ? options.errorLabel(code, key) : labels.invalid) : "";
                if (code) input.setAttribute("aria-invalid", "true");
                else input.removeAttribute("aria-invalid");
            });
            status.textContent = Object.keys(errors).length ? labels.invalid : "";
        }
        let lastApplied = null;
        function sync(snapshot) {
            pending.hidden = !snapshot.dirty;
            apply.disabled = !snapshot.dirty;
            discard.disabled = !snapshot.dirty;
            controls.forEach(({input}, key) => {
                const value = snapshot.draft[key];
                if (input.multiple) {
                    const values = Array.isArray(value) ? value : [];
                    Array.from(input.options).forEach(o => { o.selected = values.includes(o.value); });
                } else {
                    const next = value === undefined ? "" : value;
                    if (input.value !== next) input.value = next;
                }
            });
            const signature = JSON.stringify(snapshot.applied);
            if (signature !== lastApplied) {
                lastApplied = signature;
                chips.replaceChildren();
                const keys = Object.keys(snapshot.applied);
                count.textContent = String(keys.length);
                if (!keys.length) chips.append(element(doc, "span", "uf-empty", labels.empty));
                keys.forEach(key => {
                    const field = fields.get(key), value = snapshot.applied[key];
                    const display = v => field.kind === "boolean" ? (v === "true" ? labels.yes : labels.no) :
                        ["choice","multichoice"].includes(field.kind) ? choiceLabel(field,v) : v;
                    const text = field.label + ": " + (Array.isArray(value) ? value.map(display).join(", ") : display(value));
                    const chip = button(doc, text + " ×", "remove");
                    chip.classList.add("uf-chip");
                    chip.dataset.ufKey = key;
                    chip.setAttribute("aria-label", labels.remove + " " + text);
                    chips.append(chip);
                });
            }
        }
        function edit(event) {
            const input = event.target;
            const key = input.dataset && input.dataset.ufField;
            if (!key || !controls.has(key) || controls.get(key).input !== input) return;
            showErrors();
            const value = input.multiple ? Array.from(input.selectedOptions).map(o => o.value) : input.value;
            state.setDraft(key, value);
        }
        function request(result) {
            if (result.changed) options.onApply(result.applied);
        }
        function click(event) {
            const action = event.target.closest("[data-uf-action]");
            if (!action || !panel.contains(action)) return;
            showErrors();
            try {
                switch (action.dataset.ufAction) {
                    case "apply": {
                        const errors=options.validate?.(state.snapshot().draft)||{};
                        if(Object.keys(errors).length){showErrors(errors);break;}
                        request(state.apply());break;
                    }
                    case "reset": state.clearDraft(); break;
                    case "discard": state.discard(); break;
                    case "remove": request(state.removeApplied(action.dataset.ufKey)); summary.focus(); break;
                }
            } catch (error) {
                if (error.errors) showErrors(error.errors);
                else status.textContent = labels.failed;
            }
        }
        panel.addEventListener("input", edit);
        panel.addEventListener("change", edit);
        panel.addEventListener("click", click);
        host.append(panel);
        const unsubscribe = state.subscribe(sync);
        sync(state.snapshot());
        const handle = Object.freeze({
            showErrors,
            setFacetCounts(result) {
                controls.forEach(({input},key)=>{
                    const field=fields.get(key);
                    if(field.kind!=="choice"&&field.kind!=="multichoice")return;
                    for(const option of input.options){
                        if(!option.value)continue;
                        const count=result?.facets?.[key]?.options?.find(o=>o.value===option.value)?.count;
                        option.textContent=choiceLabel(field,option.value)+(Number.isSafeInteger(count)?" ("+count.toLocaleString(options.locale||"en")+")":"");
                    }
                });
            },
            setStatus(message) { status.textContent = message || ""; },
            destroy() {
                if (mounted.get(host) !== handle) return;
                unsubscribe();
                panel.removeEventListener("input", edit);
                panel.removeEventListener("change", edit);
                panel.removeEventListener("click", click);
                panel.remove();
                mounted.delete(host);
            }
        });
        mounted.set(host, handle);
        return handle;
    }
    root.PortalUnifiedFilterUI = Object.freeze({mount});
})(window);
