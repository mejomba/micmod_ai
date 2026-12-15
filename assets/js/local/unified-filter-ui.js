/* Shared schema-driven controls. Production simple lists opt into the
 * accepted Phase 2 inline workspace; the original bare renderer remains
 * available for the base component fixture. State and events are shared. */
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
        const workspace=options.workspace;
        let compact=null;
        const panel = element(doc, "div", workspace?"uof uf-workspace":"uf-core");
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
        let toggleText, clearAll, workspaceEmpty, focusTarget=summary;
        let groups=null,disclosure=null,scopeSummary=null;
        const dateRows=new Map();
        if(workspace){
            // Same visual vocabulary and hierarchy as the accepted order pilot.
            // Reuse the same input nodes, state and event handlers.
            toolbar.className="uof-toolbar";
            const heading=element(doc,"div","uof-heading");
            const headingIcon=element(doc,"span","uof-heading-icon");
            headingIcon.setAttribute("aria-hidden","true");
            headingIcon.append(element(doc,"i","fas fa-sliders-h"));
            const headingText=element(doc,"div");
            headingText.append(element(doc,"h3","uof-title",labels.filters),
                element(doc,"span","uof-heading-sub",workspace.subtitle));
            heading.append(headingIcon,headingText);
            const toolbarActions=element(doc,"div","uof-toolbar-actions");
            const toggle=button(doc,"","toggle");
            toggle.className="uof-toggle";toggle.id=prefix+"toggle";
            toggle.setAttribute("aria-expanded","false");
            toggle.setAttribute("aria-controls",prefix+"panel");
            toggleText=element(doc,"span","",workspace.show);
            count.className="uof-count";
            const chevron=element(doc,"i","fas fa-chevron-down uof-chevron");
            chevron.setAttribute("aria-hidden","true");
            toggle.append(toggleText,count,chevron);
            if(workspace.quickControl)toolbarActions.append(workspace.quickControl);
            toolbarActions.append(toggle);
            toolbar.replaceChildren(heading,toolbarActions);
            const applied=element(doc,"div","uof-applied-row");
            const chipRow=element(doc,"div","uof-chips");
            chipRow.setAttribute("aria-label",workspace.applied);
            chips.className="uof-simple-business-chips";
            workspaceEmpty=element(doc,"small","",labels.empty);
            clearAll=button(doc,workspace.clearAll,"clear-all");
            clearAll.className="uof-text-action";clearAll.disabled=true;
            pending.className="uof-dirty";
            chipRow.append(chips,workspace.nativeChips,workspaceEmpty);
            applied.append(element(doc,"span","uof-applied-label",workspace.applied),chipRow,
                clearAll,workspace.nativeClear,pending,workspace.result);
            workspace.result.className="uof-result";
            workspace.nativeCount.hidden=true;
            workspace.nativeClear.className="uof-text-action";
            workspace.nativeClear.hidden=true;
            // Native and business chips share the same applied row; retain
            // the actual native-chip host for the existing controller.
            workspace.nativeChips.className="uof-simple-native-chips";
            workspace.nativeChips.hidden=true;
            workspace.retry.className="uof-secondary uof-retry";
            const body=element(doc,"div","uof-panel");
            body.id=prefix+"panel";body.hidden=true;
            body.setAttribute("role","region");body.setAttribute("aria-labelledby",toggle.id);
            form.className="uof-panel-grid uof-simple-grid";
            groups=new Map();
            function group(key,title,icon){
                const box=element(doc,"fieldset","uof-group");
                const legend=element(doc,"legend");
                const mark=element(doc,"i","fas "+icon);mark.setAttribute("aria-hidden","true");
                legend.append(mark,element(doc,"span","",title));
                const grid=element(doc,"div","uof-fields");
                box.append(legend,grid);form.append(box);groups.set(key,{box,grid});
                return box;
            }
            group("conditions",workspace.conditions,"fa-layer-group");
            for(const extra of workspace.extraGroups||[]){
                if(schema.fields.some(f=>extra.fields.includes(f.key)))group(extra.key,workspace[extra.key],extra.icon);
            }
            if(schema.fields.some(f=>f.kind==="date")){
                const box=group("dates",workspace.dates,"fa-calendar-alt");
                box.dataset.simpleDateGroup="";
            }
            actions.className="uof-footer-actions";
            apply.className="uof-primary";
            const tick=element(doc,"i","fas fa-check");tick.setAttribute("aria-hidden","true");
            apply.prepend(tick);
            reset.className="uof-secondary";discard.className="uof-text-action";
            actions.replaceChildren(discard,reset,apply);
            const footer=element(doc,"div","uof-panel-footer");
            footer.append(element(doc,"div","uof-footer-hint",workspace.hint),actions);
            status.className="uof-error";status.setAttribute("role","alert");
            body.append(form,status,footer);
            panel.replaceChildren(toolbar);
            if(workspace.legacyLinks){
                workspace.legacyLinks.className="uof-quick-actions uof-simple-legacy";
                panel.append(workspace.legacyLinks);
            }
            if(workspace.quick){
                workspace.quick.className="uof-quick-actions";panel.append(workspace.quick);
            }
            if(workspace.facetFeedback){
                workspace.facetFeedback.className="uof-facet-feedback uof-simple-feedback";
                panel.append(workspace.facetFeedback);
            }
            panel.append(applied,workspace.retry);
            if(workspace.warning){workspace.warning.className="uof-error";panel.append(workspace.warning);}
            if(workspace.scopeHint){
                // Keep the full explanation in the DOM, accessible with a
                // native keyboard-operable disclosure. Never hide errors.
                const scope=element(doc,"details","uof-inline-help uof-scope-help");
                scope.hidden=workspace.scopeHint.hidden;
                scopeSummary=element(doc,"summary","",workspace.help||"Access and filter help");
                workspace.scopeHint.className="uof-field-hint uof-simple-scope";
                scope.append(scopeSummary,workspace.scopeHint);applied.append(scope);
            }
            if(workspace.saved)panel.append(workspace.saved);
            panel.append(body);
            // Keep the focus target and expansion state accessible without
            // making the entire workspace a nested, collapsible details.
            focusTarget=toggle;
            function visibility(show){
                toggleText.textContent=show?workspace.hide:workspace.show;
                compact?.close();
                if(workspace.quickControl)workspace.quickControl.hidden=show;
                if(!show)workspace.onClose?.();
            }
            if(root.PortalSavedFilters?.mountDisclosure){
                disclosure=root.PortalSavedFilters.mountDisclosure(panel,toggle,body,visibility);
            }else{
                // Bare component consumers without personalization script.
                toolbar.after(body);
                toggle.addEventListener("click",()=>{
                    const show=body.hidden;body.hidden=!show;
                    toggle.setAttribute("aria-expanded",String(show));visibility(show);
                });
            }
        }

        function option(select, value, label) {
            const node = element(doc, "option", "", label);
            node.value = value;
            select.append(node);
        }
        for (const field of schema.fields) {
            const wrapper = element(doc, "div", workspace?"uof-simple-field":"uf-field");
            const label = element(doc, "label", workspace?"form-label":"uf-label", field.label);
            const id = prefix + field.key;
            let input;
            if (["choice", "multichoice", "boolean"].includes(field.kind)) {
                input = element(doc, "select", workspace?"form-select":"uf-input");
                input.multiple = field.kind === "multichoice";
                if (!input.multiple) option(input, "", options.emptyChoiceLabel?.(field) || labels.any);
                if (field.kind === "boolean") {
                    option(input, "true", labels.yes);
                    option(input, "false", labels.no);
                } else for (const value of field.choices) option(input, value, choiceLabel(field, value));
            } else {
                input = element(doc, "input", workspace?"form-control":"uf-input");
                input.type = field.kind === "date" && options.nativeDates ? "date" : "text";
                input.maxLength = field.maxLength;
                if (field.kind === "date") input.placeholder = "YYYY-MM-DD";
                if (field.kind === "integer") input.inputMode = "numeric";
                if (field.kind === "decimal") input.inputMode = "decimal";
            }
            input.id = id;
            input.dataset.ufField = field.key;
            label.htmlFor = id;
            const error = element(doc, "div", workspace?"uof-error-text uof-field-hint":"uf-field-error");
            error.id = id + "-error";
            input.setAttribute("aria-describedby", error.id);
            wrapper.append(label, input, error);
            if(groups){
                const extra=workspace.extraGroups?.find(g=>g.fields.includes(field.key)&&groups.has(g.key));
                const key=extra?extra.key:groups.has("dates")&&(field.kind==="date"||field.key.endsWith("_period"))?"dates":"conditions";
                const grid=groups.get(key).grid;
                // Pair the existing controls by date family. This changes
                // presentation only: IDs, state keys and events stay intact.
                const match=key==="dates"?field.key.match(/^(.+)_(period|from|to)$/):null;
                if(match){
                    const [,family,part]=match;
                    if(!dateRows.has(family)){
                        const row=element(doc,"div","uof-date-range");
                        row.dataset.dateFamily=family;
                        const period=element(doc,"div","uof-date-period");
                        const pair=element(doc,"div","uof-date-pair");
                        row.append(period,pair);grid.append(row);
                        dateRows.set(family,{row,period,pair});
                        grid.classList.add("uof-date-grid");
                    }
                    const range=dateRows.get(family);
                    wrapper.dataset.datePart=part;
                    (part==="period"?range.period:range.pair).append(wrapper);
                }else grid.append(wrapper);
            }else form.append(wrapper);
            controls.set(field.key, {input, error});
        }

        function showErrors(errors = {}) {
            lastErrors=errors||{};
            controls.forEach(({input,error}, key) => {
                const code = Object.prototype.hasOwnProperty.call(errors, key) ? errors[key] : "";
                error.textContent = code ? (options.errorLabel ? options.errorLabel(code, key) : labels.invalid) : "";
                if (code) input.setAttribute("aria-invalid", "true");
                else input.removeAttribute("aria-invalid");
            });
            status.textContent = errors._ && options.errorLabel ? options.errorLabel(errors._,"_") :
                Object.keys(errors).length ? labels.invalid : "";
        }
        let lastApplied = null, nativeCount=0, lastErrors={}, lastFacetResult=null;
        function syncSummary(){
            if(!workspace)return;
            const n=Object.keys(state.snapshot().applied).length;
            count.textContent=String(n+nativeCount);
            chips.hidden=!n;workspace.nativeChips.hidden=!nativeCount;
            workspaceEmpty.hidden=!!(n+nativeCount);
            workspace.nativeClear.hidden=!nativeCount;
            clearAll.disabled=!(n+nativeCount);
        }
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
                if (!keys.length&&!workspace) chips.append(element(doc, "span", "uf-empty", labels.empty));
                keys.forEach(key => {
                    const field = fields.get(key), value = snapshot.applied[key];
                    const display = v => field.kind === "boolean" ? (v === "true" ? labels.yes : labels.no) :
                        ["choice","multichoice"].includes(field.kind) ? choiceLabel(field,v) : v;
                    const text = field.label + ": " + (Array.isArray(value) ? value.map(display).join(", ") : display(value));
                    const chip = button(doc, text + " ×", "remove");
                    if(workspace){
                        chip.className="uof-chip";
                        const cross=element(doc,"span","uof-chip-x","×");cross.setAttribute("aria-hidden","true");
                        chip.replaceChildren(element(doc,"span","",text),cross);
                    }else chip.classList.add("uf-chip");
                    chip.dataset.ufKey = key;
                    chip.setAttribute("aria-label", labels.remove + " " + text);
                    chips.append(chip);
                });
            }
            syncSummary();compact?.refresh();
        }
        function edit(event) {
            const input = event.target;
            const key = input.dataset && input.dataset.ufField;
            if (!key || !controls.has(key) || controls.get(key).input !== input) return;
            showErrors();
            const value = input.multiple ? Array.from(input.selectedOptions).map(o => o.value) : input.value;
            state.setDraft(key, value);
        }
        function request(result, action) {
            if (result.changed) options.onApply(result.applied, action);
        }
        function click(event) {
            const action = event.target.closest("[data-uf-action]");
            if (!action || !panel.contains(action) || action.dataset.ufAction==="toggle") return;
            showErrors();
            try {
                switch (action.dataset.ufAction) {
                    case "apply": {
                        const errors=options.validate?.(state.snapshot().draft)||{};
                        if(Object.keys(errors).length){showErrors(errors);break;}
                        request(state.apply(),"apply");break;
                    }
                    case "clear-all": workspace?.onClearAll();break;
                    case "reset": state.clearDraft(); break;
                    case "discard": state.discard(); break;
                    case "remove": request(state.removeApplied(action.dataset.ufKey)); focusTarget.focus(); break;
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
        if(workspace)compact=root.PortalOrderCompactSelects?.mount(panel,"select[data-uf-field].form-select, select[data-simple-quick-select]");
        const handle = Object.freeze({
            showErrors,
            refreshCompact:()=>compact?.refresh(),
            applyToken:()=>disclosure?.applyToken()??null,
            finishApply(token){disclosure?.finishApply(token);},
            setNativeCount(value){nativeCount=value;syncSummary();},
            // Re-label existing controls, never remount or touch filter state.
            translate(newLabels, presentation, fieldLabels, locale) {
                compact?.close();
                Object.assign(labels,newLabels);
                options.locale=locale;
                if(workspace){
                    Object.assign(workspace,presentation);
                    panel.querySelector(".uof-title").textContent=labels.filters;
                    panel.querySelector(".uof-heading-sub").textContent=workspace.subtitle;
                    toggleText.textContent=focusTarget.getAttribute("aria-expanded")==="true"?workspace.hide:workspace.show;
                    panel.querySelector(".uof-applied-label").textContent=workspace.applied;
                    panel.querySelector(".uof-applied-row .uof-chips").setAttribute("aria-label",workspace.applied);
                    clearAll.textContent=workspace.clearAll;
                    workspaceEmpty.textContent=labels.empty;
                    for(const [key,group] of groups)group.box.querySelector("legend span").textContent=workspace[key];
                    panel.querySelector(".uof-footer-hint").textContent=workspace.hint;
                    if(scopeSummary)scopeSummary.textContent=workspace.help||"Access and filter help";
                    apply.lastChild.textContent=labels.apply;
                }else{summary.firstChild.textContent=labels.filters;apply.textContent=labels.apply;}
                reset.textContent=labels.reset;discard.textContent=labels.discard;pending.textContent=labels.pending;
                controls.forEach(({input},key)=>{
                    const field=fields.get(key);
                    if(fieldLabels?.[key])field.label=fieldLabels[key];
                    input.labels[0].textContent=field.label;
                    if(input.tagName==="SELECT"){
                        for(const option of input.options){
                            if(!option.value)option.textContent=options.emptyChoiceLabel?.(field)||labels.any;
                            else if(field.kind==="boolean")option.textContent=option.value==="true"?labels.yes:labels.no;
                        }
                    }
                });
                handle.setFacetCounts(lastFacetResult);
                lastApplied=null;sync(state.snapshot());showErrors(lastErrors);
            },
            setFacetCounts(result) {
                lastFacetResult=result;
                controls.forEach(({input},key)=>{
                    const field=fields.get(key);
                    if(field.kind!=="choice"&&field.kind!=="multichoice")return;
                    for(const option of input.options){
                        if(!option.value)continue;
                        const count=result?.facets?.[key]?.options?.find(o=>o.value===option.value)?.count;
                        option.textContent=choiceLabel(field,option.value)+(Number.isSafeInteger(count)?" ("+count.toLocaleString(options.locale||"en")+")":"");
                    }
                });
                compact?.refresh();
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
