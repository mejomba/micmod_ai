/* Reusable opt-in adapter for a simple DataTables list.
 * Existing library owns transport, row detail, export and native searching.
 * Only the marked filter payload and presentation are added here.
 */
(function(root){
    "use strict";
    const mounted=new WeakMap();
    const text={
        fa:{filters:"فیلترها",apply:"اعمال",reset:"پاک کردن پیش‌نویس",discard:"انصراف",
            pending:"تغییرات اعمال‌نشده",empty:"بدون فیلتر فعال",any:"همه",remove:"حذف",
            invalid:"مقادیر فیلتر معتبر نیست.",failed:"دریافت جدول ناموفق بود؛ دوباره تلاش کنید.",
            loading:"در حال دریافت جدول…",ready:"تعداد نتایج: ",native:"جستجوهای فعال",
            clear:"پاک کردن جستجوها",retry:"تلاش مجدد",global:"جستجوی عمومی"},
        en:{filters:"Filters",apply:"Apply",reset:"Clear draft",discard:"Discard",
            pending:"Unapplied changes",empty:"No active filters",any:"All",remove:"Remove",
            invalid:"Invalid filter values.",failed:"Table request failed. Retry.",
            loading:"Loading table…",ready:"Results: ",native:"Active searches",
            clear:"Clear searches",retry:"Retry",global:"Global search"}
    };
    function mount(host,table,schema,config){
        if(mounted.has(host))throw Error("Already mounted");
        let language=config.language==="en"?"en":"fa",t=text[language];
        const api=root.PortalUnifiedFilters;
        const adapter=api.createParameterAdapter(schema);
        const saved=config.saved, personalization=root.PortalSavedFilters;
        let initial={},invalidLink=false;
        const modeField=config.legacyModeField;
        const mode=filters=>modeField?(filters[modeField]||""):null;
        const marked=filters=>!config.markerWhenFiltered||Object.keys(filters).some(key=>key!==modeField);
        const params=config.urlState?new URLSearchParams(location.search):null;
        if(params){
            try{
                if(params.has(config.marker)&&
                    (params.getAll(config.marker).length!==1||params.get(config.marker)!=="1"))throw Error("Version");
                initial=adapter.read(params);
                if(modeField){
                    const q=params.getAll("q");
                    if(q.length>1)throw Error("Mode");
                    if(q[0]&&initial[modeField]&&q[0]!==initial[modeField])throw Error("Mode conflict");
                    if(q[0])initial[modeField]=q[0];
                    initial=api.createState(schema,initial).snapshot().applied;
                }
            }catch(_){
                initial={};invalidLink=true;
                const q=params.get("q");
                if(modeField&&q&&schema.fields.find(f=>f.key===modeField)?.choices.includes(q))initial[modeField]=q;
            }
        }
        if(config.validate&&Object.keys(config.validate(initial)).length){initial=modeField&&initial[modeField]?{[modeField]:initial[modeField]}:{};invalidLink=true;}
        const explicit=params&&(params.has(config.marker)||(modeField&&params.has("q"))||[...params.keys()].some(k=>k.startsWith("uf.")));
        const choice=saved&&!invalidLink&&(config.initialChoice?.(initial)||personalization.chooseInitial(saved.initial,explicit,
            params?.has("uf_restore"),history.state?.portalSimplePage===schema.page,initial));
        const state=api.createState(schema,initial);
        if(choice){
            try{
                state.restore(choice.state.filters);
                saved.useInitial(config.options,choice,()=>state.restore(initial));
            }catch(_){state.restore(initial);}
        }
        let latest=null,latestData=null,latestFilters=null,ready=false,accepted=false,resetPageOnInit=false;
        let applyIntent=null;
        let acceptedMode=modeField?(params?.get("q")||""):null;
        const controls=host.querySelector("[data-simple-fields]");
        const status=host.querySelector("[data-simple-status]");
        const warning=host.querySelector("[data-simple-link-warning]");
        if(warning&&invalidLink){warning.hidden=false;warning.textContent=language==="fa"?"لینک فیلتر معتبر نبود؛ شروط آن اعمال نشد.":"Invalid filter link; its conditions were not applied.";}
        const chips=host.querySelector("[data-simple-chips]");
        const clear=host.querySelector("[data-simple-clear]");
        const retry=host.querySelector("[data-simple-retry]");
        const count=host.querySelector("[data-simple-native-count]");
        clear.textContent=t.clear;retry.textContent=t.retry;
        const native=root.PortalOrderNativeFilters.create(table,root.PortalOrderFacets.nativeSearch,config.columnLabels);
        function draw(applied,action){
            if(!ready)return;
            // A schema-sensitive page may rebuild instead of drawing stale columns.
            if(config.beforeDraw?.(state.snapshot(),action)===false)return;
            if(action==="apply")applyIntent={signature:JSON.stringify(applied),token:ui.applyToken()};
            table.DataTable().ajax.reload(null,true);
        }
        const workspace=host.hasAttribute("data-simple-workspace");
        if(workspace)host.dir=language==="fa"?"rtl":"ltr";
        // Optional external server-rendered links stay usable until the
        // workspace mounts. Only an opted-in page intercepts ordinary clicks.
        const legacyLinks=config.legacyLinks||host.querySelector("[data-simple-legacy]");
        const modeChoices=schema.fields.find(f=>f.key===modeField)?.choices||[];
        let facetResult=null;
        const facetConfig=config.facets;
        // Match the Order toolbar: a direct applied-mode selector where the
        // existing list exposes a real, authorized legacy mode. For Bazar
        // (historical q is a no-op) and roles without mode choices, offer the
        // existing real quick actions instead. Never invent a filter predicate.
        const quickMode=!!(config.interactiveLegacyLinks&&modeField&&modeChoices.length);
        const quickItems=facetConfig?.quick||[];
        const quickControl=workspace&&(quickMode||quickItems.length)?document.createElement("div"):null;
        let quickSelect=null,quickTitle=null;
        if(quickControl){
            quickControl.className="uof-quick";
            quickControl.dataset.simpleQuickControl="";
            quickTitle=document.createElement("label");
            quickSelect=document.createElement("select");
            quickSelect.id=host.id+"-quick-select";
            quickSelect.className="form-select";
            quickSelect.dataset.simpleQuickSelect="";
            quickSelect.disabled=true;
            quickTitle.htmlFor=quickSelect.id;
            quickControl.append(quickTitle,quickSelect);
        }
        function commitMode(value){
            if(!ready||!quickMode||(value!==""&&!modeChoices.includes(value)))return;
            // Keep the same request/accepted-mode contract as the legacy links.
            const result=state.commitFields([modeField],value?{[modeField]:value}:{});
            if(result.changed||!accepted)draw();
        }
        function renderToolbarQuick(){
            if(!quickSelect)return;
            quickTitle.textContent=language==="fa"?"فیلتر سریع":"Quick filter";
            const applied=state.snapshot().applied;
            const fragment=document.createDocumentFragment();
            function add(value,label,count){
                const option=document.createElement("option");
                option.value=value;
                option.textContent=label+(Number.isSafeInteger(count)?" ("+count.toLocaleString(language)+")":"");
                fragment.append(option);
            }
            if(quickMode){
                add("",config.emptyChoiceLabels?.[modeField]?.[language]||(language==="fa"?"حالت پیش‌فرض":"Default mode"));
                for(const value of modeChoices){
                    const label=config.legacyLabels?.[value]?.[language]||config.choices[value]?.[language]||value;
                    const count=facetConfig?.legacyGroup?root.PortalOrderFacets.count(facetResult,facetConfig.legacyGroup,value):undefined;
                    add(value,label,count);
                }
            }else{
                // This is an action picker, not another mutually-exclusive
                // filter field. Independent active conditions remain in chips.
                add("",language==="fa"?"انتخاب شرط سریع":"Choose a quick condition");
                for(const item of quickItems){
                    const active=applied[item.field]===item.value;
                    const label=item.label?.[language]||config.choices[item.value]?.[language]||item.value;
                    const count=root.PortalOrderFacets.count(facetResult,item.field,item.value);
                    add(item.field+":"+item.value,(active?(language==="fa"?"حذف: ":"Remove: "):"")+label,count);
                }
            }
            // Keep stable option nodes when a draft-only edit or repeated
            // render leaves labels/counts unchanged.
            const same=quickSelect.options.length===fragment.childNodes.length&&
                [...quickSelect.options].every((option,i)=>option.value===fragment.childNodes[i].value&&
                    option.textContent===fragment.childNodes[i].textContent);
            if(!same)quickSelect.replaceChildren(fragment);
            quickSelect.value=quickMode?(applied[modeField]||""):"";
            quickSelect.disabled=!ready;
            ui.refreshCompact();
        }
        function renderLegacy(q){
            for(const link of legacyLinks?.querySelectorAll("[data-simple-mode]")||[]){
                const selected=link.dataset.simpleMode===q;
                link.setAttribute("aria-current",String(selected));
                link.classList.toggle("active",selected);
                const label=config.legacyLabels?.[link.dataset.simpleMode]?.[language];
                if(label){
                    const group=config.facets?.legacyGroup;
                    const count=group?root.PortalOrderFacets.count(facetResult,group,link.dataset.simpleMode):undefined;
                    if(workspace&&personalization?.quickLabel)personalization.quickLabel(link,label,count,language);
                    else link.textContent=label+(Number.isSafeInteger(count)?" ("+count.toLocaleString(language)+")":"");
                }
            }
        }
        renderLegacy(acceptedMode??(params?.get("q")||""));
        const uiLabels=()=>workspace?{...t,apply:language==="fa"?"اعمال فیلترها":"Apply filters",reset:language==="fa"?"پاک کردن انتخاب‌ها":"Clear draft",discard:language==="fa"?"لغو تغییرات":"Discard changes"}:t;
        const presentation=()=>({
            subtitle:config.subtitle?.[language]||t.filters,
            show:language==="fa"?"نمایش فیلترها":"Show filters",hide:language==="fa"?"بستن فیلترها":"Hide filters",
            applied:language==="fa"?"شروط فعال":"Active filters",clearAll:language==="fa"?"پاک کردن همه":"Clear all",
            conditions:language==="fa"?"وضعیت و مشخصات":"Status and details",dates:language==="fa"?"تاریخ‌ها":"Dates",
            ...Object.fromEntries((config.extraGroups||[]).map(g=>[g.key,g.label[language]])),
            help:language==="fa"?"راهنمای دسترسی و فیلترها":"Access and filter help",
            hint:language==="fa"?"شرایط را انتخاب کنید و سپس اعمال کنید.":"Choose conditions, then apply filters."
        });
        const ui=root.PortalUnifiedFilterUI.mount(controls,state,{
            labels:uiLabels(),choiceLabel:(field,value)=>config.choices[value]?.[language]||value,
            emptyChoiceLabel:field=>config.emptyChoiceLabels?.[field.key]?.[language],
            errorLabel:config.errorLabel?(code,key)=>config.errorLabel(code,key,language)||t.invalid:undefined,
            onApply:draw,nativeDates:config.nativeDates,validate:config.validate,locale:language,
            workspace:workspace?{
                ...presentation(),extraGroups:config.extraGroups,
                result:status,retry,warning,nativeChips:chips,nativeCount:count,nativeClear:clear,
                quickControl,quick:host.querySelector("[data-simple-quick]"),facetFeedback:host.querySelector("[data-simple-facet-feedback]"),
                saved:host.querySelector("#uofSaved"),scopeHint:host.querySelector("[data-simple-scope-hint]"),
                legacyLinks,
                onClose:()=>host.dispatchEvent(new Event("portal:filter-panel-close")),
                onClearAll:()=>{if(!ready)return;const changed=Object.keys(state.snapshot().applied).length>0;
                    const nativeChanged=native.clearAll();state.restore({});if(changed||nativeChanged){draw();native.sync(true,language);}}
            }:null
        });
        if(config.interactiveLegacyLinks&&legacyLinks&&modeField&&modeChoices.length){
            legacyLinks.addEventListener("click",event=>{
                const link=event.target.closest("[data-simple-mode]");
                if(!link||!legacyLinks.contains(link)||!ready||event.defaultPrevented||
                    event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
                const value=link.dataset.simpleMode;
                if(value!==""&&!modeChoices.includes(value))return;
                event.preventDefault();
                // Only commit the mode. Other applied conditions and unrelated
                // draft edits survive; the same preXhr owns q and the marker.
                commitMode(value);
            });
        }
        const facetApi=root.PortalOrderFacets;
        let facetKey=null,facetPayload=null,facetPhase="idle",facetReceivedAt=null;
        const quick=host.querySelector("[data-simple-quick]");
        const facetStatus=host.querySelector("[data-simple-facet-status]");
        const facetRetry=host.querySelector("[data-simple-facet-retry]");
        function commitQuick(item){
            if(!ready||!quickItems.includes(item))return;
            const active=state.snapshot().applied[item.field]===item.value;
            const next={...state.snapshot().applied};
            if(active)delete next[item.field];else next[item.field]=item.value;
            if(config.validateQuick&&Object.keys(config.validateQuick(next)).length){
                ui.showErrors(config.validateQuick(next));resultPhase="invalid";renderStatus();return;
            }
            if(state.commitFields([item.field],active?{}:{[item.field]:item.value}).changed)draw();
        }
        quickSelect?.addEventListener("change",()=>{
            if(!ready)return;
            const value=quickSelect.value;
            if(quickMode)commitMode(value);
            else{
                const item=quickItems.find(item=>item.field+":"+item.value===value);
                if(item)commitQuick(item);
            }
            renderToolbarQuick();
        });
        function renderQuick(){
            renderToolbarQuick();
            if(!quick||!facetConfig)return;
            const applied=state.snapshot().applied;
            const focused=quick.contains(document.activeElement)?document.activeElement?.dataset.quickKey:null;
            quick.replaceChildren();
            for(const item of facetConfig.quick){
                const button=document.createElement("button");
                button.type="button";button.className=workspace?"uof-secondary":"uf-button uf-chip";button.dataset.quickKey=item.field+":"+item.value;
                const active=applied[item.field]===item.value;
                const count=facetApi.count(facetResult,item.field,item.value);
                const label=item.label?.[language]||config.choices[item.value]?.[language]||item.value;
                if(workspace&&personalization?.quickLabel)personalization.quickLabel(button,label,count,language);
                else button.textContent=label+(Number.isSafeInteger(count)?" ("+count.toLocaleString(language)+")":"");
                button.setAttribute("aria-pressed",String(active));button.classList.toggle("active",active);
                button.disabled=!ready;
                button.onclick=()=>commitQuick(item);
                quick.append(button);
                if(focused===button.dataset.quickKey&&!button.disabled)button.focus();
            }
        }
        const facetController=facetConfig&&facetApi.create({page:schema.page,
            send:async(payload,signal)=>{
                const response=await root.fetch(facetConfig.url,{method:"POST",credentials:"same-origin",signal,
                    headers:{"Content-Type":"application/json","X-CSRFToken":host.querySelector('[name="csrfmiddlewaretoken"]').value},
                    body:JSON.stringify(payload)});
                if(!response.ok)throw Error("facet_request");
                return response.json();
            },
            onChange({phase,result,receivedAt}){
                facetPhase=phase;facetReceivedAt=receivedAt;facetResult=result;ui.setFacetCounts(result);renderQuick();renderFacetStatus();
                if(facetConfig.legacyGroup)renderLegacy(acceptedMode??(params?.get("q")||""));
            }
        });
        function renderFacetStatus(){
            if(!facetConfig)return;
            facetStatus.textContent=facetPhase==="ready"&&facetConfig.readyLabel?facetConfig.readyLabel[language]:facetPhase==="loading"?(language==="fa"?"در حال شمارش گزینه‌ها…":"Loading counts…"):
                facetPhase==="error"?(language==="fa"?"شمارش گزینه‌ها در دسترس نیست.":"Counts unavailable."):"";
            const refresh=!!facetConfig.manualRefresh&&facetPhase==="ready";
            facetRetry.hidden=facetPhase!=="error"&&!refresh;
            facetRetry.textContent=refresh?(language==="fa"?"به‌روزرسانی شمارنده‌ها":"Refresh counts"):t.retry;
        }
        if(facetController){
            facetRetry.textContent=t.retry;
            facetRetry.onclick=()=>facetPhase==="ready"&&facetConfig.manualRefresh?
                facetController.refresh():facetController.retry();
        }
        if(facetController||quickSelect){state.subscribe(renderQuick);renderQuick();}
        function prepareFacets(data){
            if(!facetController)return;
            try{
                const groups=typeof facetConfig.groups==="function"?facetConfig.groups(latestFilters):facetConfig.groups;
                if(!groups?.length){facetPayload=null;facetKey=null;facetController.clear();return;}
                facetPayload={version:1,filters:latestFilters,
                    native:facetConfig.nativeSearch?facetConfig.nativeSearch(data):facetApi.nativeSearch(data),groups};
                const key=facetApi.signature(facetPayload);
                if(key!==facetKey){facetController.clear();facetKey=key;}
            }catch(_){facetPayload=null;facetKey=null;facetController.clear();}
        }
        function showNative(){
            const values=native.chips(language);
            chips.replaceChildren();
            count.textContent=t.native+" ("+values.length+")";
            for(const item of values){
                const button=document.createElement("button");
                button.type="button";button.className=workspace?"uof-chip uof-native-chip":"uf-button uf-chip";
                const label=item.label+": "+item.value;
                if(workspace){const span=document.createElement("span"),cross=document.createElement("span");
                    span.textContent=label;cross.className="uof-chip-x";cross.textContent="×";cross.setAttribute("aria-hidden","true");button.append(span,cross);}
                else button.textContent=label+" ×";
                button.disabled=!ready;
                button.setAttribute("aria-label",t.remove+" "+item.label);
                button.addEventListener("click",()=>{
                    if(ready&&native.remove(item.kind,item.name)){
                        draw();native.sync(true,language);
                    }
                });
                chips.append(button);
            }
            clear.disabled=!ready||!values.length;
            ui.setNativeCount(values.length);
        }
        let resultPhase="loading",resultCount=0,resultError=null;
        function renderStatus(){
            status.textContent=resultPhase==="ready"?t.ready+resultCount.toLocaleString(language):
                (resultError&&config.errorLabel?.(resultError,"_",language))||t[resultPhase];
        }
        function pending(){
            accepted=false;retry.hidden=true;resultPhase="loading";resultError=null;renderStatus();
        }
        table.on("preXhr.dt.portalSimpleFilters",(_event,_settings,data)=>{
            latestFilters=state.snapshot().applied;
            if(applyIntent&&applyIntent.signature!==JSON.stringify(latestFilters))applyIntent=null;
            adapter.inject(data,latestFilters);
            if(modeField)data.q=mode(latestFilters);
            latestData=saved?JSON.parse(JSON.stringify(data)):null;
            prepareFacets(data);
            saved?.pending();
            if(!marked(latestFilters))delete data[config.marker];
            else data[config.marker]="1";
            latest=Number(data.draw);
            native.capture(data);pending();showNative();
        });
        table.on("xhr.dt.portalSimpleFilters",(_event,settings,json)=>{
            if(!json){
                // DataTables may report a failed older XHR without a draw.
                // Do not replace a successfully accepted result with that error.
                if(!accepted&&Number(settings.iDraw)===latest){
                    resultPhase="failed";renderStatus();retry.hidden=false;facetController?.clear();
                }
                return;
            }
            if(Number(json.draw)!==latest)return;
            if(json.filter_errors||json.error){
                ui.showErrors(json.filter_errors);resultPhase="invalid";resultError=json.filter_errors?._||null;renderStatus();
                retry.hidden=false;facetController?.clear();return;
            }
            if(!Number.isSafeInteger(json.recordsFiltered)||json.recordsFiltered<0){
                resultPhase="failed";renderStatus();retry.hidden=false;facetController?.clear();return;
            }
            accepted=true;ui.showErrors();resultPhase="ready";resultCount=json.recordsFiltered;renderStatus();
            retry.hidden=true;
            const oldCounts=facetPhase==="ready"&&facetReceivedAt!==null&&facetConfig?.maxAgeMs&&
                Date.now()-facetReceivedAt>=facetConfig.maxAgeMs;
            facetController?.update(facetPayload,!!oldCounts);
            if(modeField&&acceptedMode!==mode(latestFilters)){
                acceptedMode=mode(latestFilters);
                renderLegacy(acceptedMode);
                config.onModeAccepted?.(acceptedMode);
            }
            if(saved&&latestData){
                const start=Number(latestData.start);
                if(start>0&&start>=json.recordsFiltered){
                    if(ready){const draw=latest;root.setTimeout(()=>{if(latest===draw)table.DataTable().page("first").draw("page");},0);}
                    else resetPageOnInit=true;
                    return;
                }
                saved.accepted(latestFilters,latestData,{});
            }
            if(applyIntent){
                if(!state.snapshot().dirty)ui.finishApply(applyIntent.token);
                applyIntent=null;
            }
            if(params){
                try{
                    const url=new URL(location.href);
                    for(const k of [...url.searchParams.keys()])if(k.startsWith("uf."))url.searchParams.delete(k);
                    url.search=adapter.write(url.searchParams,latestFilters).toString();
                    if(modeField){
                        url.searchParams.delete("q");
                        if(mode(latestFilters))url.searchParams.set("q",mode(latestFilters));
                    }
                    if(!marked(latestFilters))url.searchParams.delete(config.marker);
                    else url.searchParams.set(config.marker,"1");
                    history.replaceState({...history.state,portalSimplePage:schema.page},"",url);
                }catch(_){}
            }
        });
        table.on("init.dt.portalSimpleFilters",()=>{
            ready=true;host.disabled=false;showNative();native.sync(true,language);renderQuick();
            saved?.initialized();
            if(resetPageOnInit){resetPageOnInit=false;const draw=latest;root.setTimeout(()=>{if(latest===draw)table.DataTable().page("first").draw("page");},0);}
        });
        table.on("draw.dt.portalSimpleFilters",()=>{
            if(ready){showNative();native.sync(false,language);}
        });
        clear.addEventListener("click",()=>{
            if(ready&&native.clearAll()){draw();native.sync(true,language);}
        });
        retry.addEventListener("click",draw);
        status.textContent=t.loading;
        showNative();
        const handle={state,language:()=>language};
        // Opt in per page. Translation is presentation-only: no table draw,
        // saved restore, facet refresh or draft mutation.
        if(config.fieldLabels)document.addEventListener("dason:language-changed",event=>{
            const next=String(event.detail?.language||"fa").startsWith("fa")?"fa":"en";
            if(next===language)return;
            language=next;t=text[language];
            if(workspace)host.dir=language==="fa"?"rtl":"ltr";
            ui.translate(uiLabels(),presentation(),Object.fromEntries(Object.entries(config.fieldLabels).map(([key,pair])=>[key,pair[language]])),language);
            clear.textContent=t.clear;retry.textContent=t.retry;
            if(facetRetry)facetRetry.textContent=t.retry;
            if(warning&&invalidLink)warning.textContent=language==="fa"?"لینک فیلتر معتبر نبود؛ شروط آن اعمال نشد.":"Invalid filter link; its conditions were not applied.";
            renderLegacy(acceptedMode??(params?.get("q")||""));renderQuick();renderFacetStatus();renderStatus();
            showNative();native.sync(false,language);
            config.onLanguageChange?.(language);
        });
        saved?.connect({
            dirty:()=>state.snapshot().dirty,
            restore(value){
                api.createState(schema,value.filters);
                if(config.validate&&Object.keys(config.validate(value.filters)).length)throw Error("invalid_filters");
                if(config.beforeRestore?.(value)===false)return;
                const dt=personalization.applyNative(table,value.native,config.preservePk);
                state.restore(value.filters);
                if(warning)warning.hidden=true;
                dt.page("first").draw();native.sync(true,language);
            }
        });
        mounted.set(host,handle);
        return handle;
    }
    root.PortalSimpleListFilters=Object.freeze({mount});
})(window);
