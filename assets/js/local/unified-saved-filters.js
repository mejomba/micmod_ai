/* Personalization transport and UI. Does not own filter state or perform table queries. */
(function(root){
    "use strict";
    const copy=v=>JSON.parse(JSON.stringify(v));
    const sizes=[10,20,50,-1];
    // ajax-datatable promotes id to pk; saved schema v1 keeps id.
    const canonicalName=(name,preservePk=false)=>!preservePk&&name==="pk"?"id":name;
    const safeName=(c,preservePk)=>canonicalName(typeof c?.name==="string"&&c.name?c.name:typeof c?.data==="string"?c.data:"",preservePk);
    const dtName=(c,preservePk)=>canonicalName(c.sName||(typeof c.mData==="string"?c.mData:""),preservePk);
    function captureNative(data,pageSizes=sizes,preservePk=false){
        const cols=Array.isArray(data.columns)?data.columns:[], order=[], columns={};
        const named=name=>/^[a-zA-Z][a-zA-Z0-9_]{0,127}$/.test(name);
        for(const row of Array.isArray(data.order)?data.order:[]){
            const col=cols[Number(row.column)],name=safeName(col,preservePk);
            if(!["asc","desc"].includes(row.dir))throw Error("invalid_table_sort");
            if(!named(name)||order.some(o=>o[0]===name))throw Error("incompatible_table");
            order.push([name,row.dir]);
        }
        for(const col of cols){
            const name=safeName(col,preservePk),value=col.search?.value;
            if(typeof value==="string"&&value){
                if(!named(name)||Object.prototype.hasOwnProperty.call(columns,name))throw Error("incompatible_table");
                columns[name]=value;
            }
        }
        const length=Number(data.length),start=Number(data.start);
        if(!pageSizes.includes(length)||!Number.isInteger(start)||start<0||start>100000||(length!==-1&&start%length))throw Error("invalid_table_pagination");
        return {search:String(data.search?.value||""),order,length,start:length===-1?0:start,columns};
    }
    function mapNative(native,columns,preservePk=false){
        const byName=new Map(),duplicates=new Set();
        columns.forEach((c,i)=>{const name=dtName(c,preservePk);if(!name)return;if(byName.has(name))duplicates.add(name);byName.set(name,i);});
        const order=native.order.map(([name,dir])=>{
            const index=byName.get(name);
            if(index===undefined||duplicates.has(name)||columns[index].bSortable===false)throw Error("incompatible_table");
            return [index,dir];
        });
        for(const name of Object.keys(native.columns)){
            const index=byName.get(name);
            if(index===undefined||duplicates.has(name)||columns[index].bSearchable===false)throw Error("incompatible_table");
        }
        return {order,searches:columns.map(c=>native.columns[dtName(c,preservePk)]||"")};
    }
    const searchState=value=>({search:value,smart:true,regex:false,caseInsensitive:true});
    function canonical(value){
        if(Array.isArray(value))return value.slice().sort();
        return value;
    }
    function sameFilters(a,b){
        if(!a||!b)return false;
        const sorted=x=>Object.fromEntries(Object.keys(x).sort().map(key=>[key,canonical(x[key])]));
        return JSON.stringify(sorted(a))===JSON.stringify(sorted(b));
    }
    function chooseInitial(initial,explicit,bypass,resume,filters){
        if(bypass||!initial)return null;
        if(resume&&initial.last&&sameFilters(initial.last.filters,filters))return {state:initial.last,source:"last"};
        if(explicit||!initial.state)return null;
        return {state:initial.state,source:initial.source,id:initial.id};
    }
    function makeTableState(native,columns,start=native.start,preservePk=false){
        const mapped=mapNative(native,columns,preservePk);
        return {time:Date.now(),start,length:native.length,order:mapped.order,
            search:searchState(native.search),columns:columns.map((c,i)=>({visible:c.bVisible!==false,search:searchState(mapped.searches[i])}))};
    }
    function applyNative(table,native,preservePk=false){
        const dt=table.DataTable(),cols=dt.settings()[0].aoColumns,mapped=mapNative(native,cols,preservePk);
        dt.search(native.search,false,true,true);
        dt.columns().every(function(index){this.search(mapped.searches[index],false,true,true);});
        dt.order(mapped.order);dt.page.len(native.length);
        return dt;
    }
    const labels={
        fa:{title:"فیلترهای ذخیره‌شده",choose:"انتخاب فیلتر ذخیره‌شده",name:"نام فیلتر",load:"اعمال فیلتر",duplicate:"ایجاد نسخه شخصی",create:"ذخیره فیلتر فعلی",update:"به‌روزرسانی با فیلتر فعلی",rename:"تغییر نام",default:"پیش‌فرض",favorite:"علاقه‌مندی",pin:"سنجاق",delete:"حذف",share_label:"اشتراک با نام‌های کاربری (جداشده با کاما)",share:"ثبت اشتراک‌گذاری",share_hint:"خالی کردن فهرست، دسترسی گیرندگان را لغو می‌کند.",save_hint:"فقط آخرین نتیجه معتبر جدول ذخیره می‌شود؛ انتخاب‌های اعمال‌نشده ذخیره نمی‌شوند.",retry:"تلاش مجدد",none:"انتخاب کنید",mine:"فیلترهای من",shared:"اشتراک‌گذاری‌شده با من",recent:"اخیر:",invalid:"ناسازگار با دسترسی یا نسخه فعلی",loading:"در حال دریافت فیلترها…",success:"تغییرات ثبت شد.",failed:"ذخیره یا دریافت فیلتر انجام نشد.",conflict:"نام تکراری یا تغییر همزمان؛ دوباره تلاش کنید.",forbidden:"دسترسی مجاز نیست یا تعریف فیلتر با دسترسی فعلی سازگار نیست.",invalid_request:"نام، تنظیمات یا گیرندگان معتبر نیستند.",invalid_filters:"شرایط فیلتر معتبر نیستند.",not_found:"فیلتر در دسترس نیست.",incompatible_table:"ستون‌های جدول با فیلتر ذخیره‌شده سازگار نیستند.",invalid_table_sort:"جهت مرتب‌سازی جدول معتبر نیست؛ مرتب‌سازی را تغییر دهید و دوباره تلاش کنید.",invalid_table_pagination:"اندازه صفحه یا موقعیت صفحه‌بندی جدول معتبر نیست.",confirm_delete:"این فیلتر حذف شود؟",confirm_load:"تغییرات اعمال‌نشده کنار گذاشته شوند؟",relative_forecast:"بازه پیش‌بینی هنگام فراخوانی دوباره محاسبه شود",relative_payment:"بازه پرداخت هنگام فراخوانی دوباره محاسبه شود",last:"آخرین وضعیت بازیابی شد",default_loaded:"فیلتر پیش‌فرض بازیابی شد",warning:"فیلتر قبلی ناسازگار بود و اعمال نشد.",remember_failed:"آخرین وضعیت ذخیره نشد؛ فیلتر جدول همچنان قابل استفاده است."},
        en:{title:"Saved filters",choose:"Choose a saved view",name:"Filter name",load:"Apply view",duplicate:"Duplicate to my views",create:"Save current view",update:"Update from current view",rename:"Rename",default:"Default",favorite:"Favorite",pin:"Pin",delete:"Delete",share_label:"Share with usernames (comma-separated)",share:"Save sharing",share_hint:"Clear the list to revoke recipients' access.",save_hint:"Only the last accepted table result is saved; unapplied edits are excluded.",retry:"Retry",none:"Select a view",mine:"My views",shared:"Shared with me",recent:"Recent:",invalid:"Incompatible with current permissions or version",loading:"Loading saved filters…",success:"Changes saved.",failed:"Could not save or load the view.",conflict:"Duplicate name or concurrent change. Try again.",forbidden:"Not permitted or incompatible with current access.",invalid_request:"Invalid name, settings or recipients.",invalid_filters:"Invalid filter conditions.",not_found:"View not available.",incompatible_table:"Saved columns are incompatible with this table.",invalid_table_sort:"Invalid table sort direction. Change the sorting and retry.",invalid_table_pagination:"Invalid table page size or position.",confirm_delete:"Delete this saved view?",confirm_load:"Discard unapplied changes?",relative_forecast:"Recalculate forecast range when applied",relative_payment:"Recalculate payment range when applied",last:"Last state restored",default_loaded:"Default view restored",warning:"An incompatible saved state was not applied.",remember_failed:"Last state could not be saved; table filtering is still available."}
    };
    // 6UX-1: one shared disclosure dock for the Order and schema-driven
    // workspaces. Reparent existing DOM; never recreate controls or state.
    // Keep label and count as distinct visual elements; preserve the
    // accessible text (including zero) and omit unavailable counts.
    function quickLabel(node,label,count,locale){
        const numeric=Number.isSafeInteger(count)&&count>=0;
        const countText=numeric?" ("+count.toLocaleString(locale)+")":"";
        node.classList.add("uof-quick-button");
        if(node.querySelector(".uof-quick-label")?.textContent===label&&
            (node.querySelector(".uof-facet-count")?.textContent||"")===countText)return;
        const name=document.createElement("span");
        name.className="uof-quick-label";name.textContent=label;
        node.replaceChildren(name);
        if(numeric){
            const value=document.createElement("span");
            value.className="uof-facet-count";value.textContent=countText;
            if(count===0)value.dataset.zero="";
            node.append(value);
        }
    }
    function mountDisclosure(workspace,filterToggle,filterPanel,onFilterChange){
        const toolbar=workspace.querySelector(".uof-toolbar");
        const saved=workspace.querySelector("#uofSaved");
        const savedToggle=saved&&!saved.hidden?saved.querySelector("#ufsToggle"):null;
        const savedPanel=savedToggle?saved.querySelector("#ufsPanel"):null;
        const dock=document.createElement("div");
        dock.className="uof-disclosure-dock";
        workspace.classList.add("uof-disclosure-workspace","uof-density-v2");
        toolbar.after(dock);dock.append(filterPanel);
        if(savedToggle&&savedPanel){
            savedToggle.classList.add("uof-toggle","uof-saved-toggle");
            savedToggle.setAttribute("aria-controls",savedPanel.id);
            savedPanel.classList.add("uof-disclosure-saved");
            savedPanel.setAttribute("role","region");
            savedPanel.setAttribute("aria-labelledby",savedToggle.id);
            if(!savedToggle.querySelector(".uof-chevron")){
                const icon=document.createElement("i");
                icon.className="fas fa-chevron-down uof-chevron";
                icon.setAttribute("aria-hidden","true");savedToggle.append(icon);
            }
            filterToggle.after(savedToggle);dock.append(savedPanel);
            saved.classList.add("uof-saved-shortcuts");
        }
        // One wrapping shortcuts row. Move original containers intact:
        // their delegated handlers, visibility and historical hrefs survive.
        const shortcuts=document.createElement("div");
        shortcuts.className="uof-shortcut-strip";
        const slots=[...workspace.children].filter(n=>n.matches(".uof-quick-actions")||n===saved&&!saved.hidden);
        if(slots.length){
            dock.after(shortcuts);
            for(const slot of slots)shortcuts.append(slot);
        }
        workspace.classList.add("uof-shortcuts-v3");
        let current=null,epoch=0;
        function set(next,focus=false){
            if(next==="saved"&&(!savedToggle||!savedPanel))return;
            if(next!==null&&next!=="filters"&&next!=="saved")return;
            const previous=current;
            current=next;
            if(previous!==next)epoch++;
            filterPanel.hidden=next!=="filters";
            filterToggle.setAttribute("aria-expanded",String(next==="filters"));
            if(savedPanel){
                savedPanel.hidden=next!=="saved";
                savedToggle.setAttribute("aria-expanded",String(next==="saved"));
            }
            if((previous==="filters")!==(next==="filters"))onFilterChange?.(next==="filters");
            if(focus){
                const button=(next||previous)==="saved"?savedToggle:filterToggle;
                button?.focus();
            }
        }
        filterToggle.addEventListener("click",()=>set(current==="filters"?null:"filters"));
        if(savedToggle&&savedPanel){
            // Supersede the manager's standalone toggle without touching
            // any CRUD or saved-state event handlers.
            savedToggle.onclick=()=>set(current==="saved"?null:"saved");
        }
        workspace.addEventListener("keydown",event=>{
            if(event.key!=="Escape"||event.defaultPrevented||!current)return;
            const popup=document.getElementById("tradePaymentCalendarPopup");
            if(popup&&!popup.hidden)return;
            const activePanel=current==="filters"?filterPanel:savedPanel;
            const activeToggle=current==="filters"?filterToggle:savedToggle;
            if(!activePanel?.contains(event.target)&&event.target!==activeToggle)return;
            event.preventDefault();set(null,true);
        });
        set(null);
        return Object.freeze({
            set,current:()=>current,
            applyToken:()=>current==="filters"?epoch:null,
            finishApply(token){
                if(token!==null&&token===epoch&&current==="filters")set(null,true);
            }
        });
    }
    async function prepare(host,config={}){
        const node=host.querySelector("#uofSaved");if(!node)return null;
        // The shared disclosure may move the toggle and settings panel
        // outside #uofSaved after initialization. Keep stable node handles.
        const elements=new Map([...node.querySelectorAll("[id]")].map(n=>[n.id,n]));
        const el=id=>elements.get(id),csrf=host.querySelector('input[name="csrfmiddlewaretoken"]').value;
        let lang=(document.documentElement.lang||"fa").startsWith("fa")?"fa":"en";
        try{lang=(localStorage.getItem("Dason-language")||lang).startsWith("fa")?"fa":"en";}catch(_){}
        const helpLabels={fa:{save_help:"راهنمای ذخیره",share_help:"راهنمای اشتراک‌گذاری"},en:{save_help:"Saving help",share_help:"Sharing help"}};
        const t=k=>helpLabels[lang][k]||labels[lang][k]||labels[lang].failed;
        let views=[],recent=[],initial=null,available=false,busy=false,accepted=null,ready=false,handle=null,selected="",current="",lastMessage="",error=false;
        let timer=null,queued=null,writing=false,lastRemember="",choiceSignature="",firstDraw=true;
        const relativeChecks={};
        function message(key,bad=false){lastMessage=key;error=bad;el("ufsStatus").textContent=key?t(key):"";el("ufsStatus").classList.toggle("uof-error-text",bad);}
        async function send(payload){
            const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),5000);
            try{
                const res=await fetch(node.dataset.url,{method:payload?"POST":"GET",credentials:"same-origin",cache:"no-store",
                    headers:payload?{"Content-Type":"application/json","X-CSRFToken":csrf}:{"Accept":"application/json"},
                    signal:controller.signal,...(payload?{body:JSON.stringify({version:1,...payload})}:{})});
                const data=await res.json();
                if(!res.ok||data.error)throw Error(data.error||"failed");
                return data;
            }finally{clearTimeout(timeout);}
        }
        function absorb(data){if(Array.isArray(data.views))views=data.views;if(Array.isArray(data.recent))recent=data.recent;}
        function row(){return views.find(v=>v.id===selected);}
        // Personal shortcuts for all saved-enabled pages. No implicit
        // pinning, default changes or business-filter mutations.
        function renderPersonal(){
            const target=el("ufsPersonal");
            if(!target)return;
            const personal=views.filter(v=>v.owned&&v.valid&&!v.pinned);
            target.hidden=!personal.length;
            target.replaceChildren();
            if(!personal.length)return;
            const heading=document.createElement("span");
            heading.className="uof-field-hint";heading.textContent=t("mine");
            target.append(heading);
            for(const v of personal){
                const btn=document.createElement("button");
                btn.type="button";btn.className="uof-secondary uof-view-shortcut";btn.textContent=v.name;
                btn.dataset.ufsPersonalId=v.id;btn.dataset.ufsShortcutId=v.id;
                btn.disabled=busy||!ready||!available;
                btn.addEventListener("click",()=>load(v.id));
                target.append(btn);
            }
        }
        function label(v){return (v.pinned?"📌 ":"")+(v.favorite?"★ ":"")+v.name+(v.default?" · "+t("default"):"")+(v.valid?"":" · "+t("invalid"));}
        function renderList(resetFields=false){
            const focused=document.activeElement?.dataset.ufsShortcutId;
            const select=el("ufsSelect"),signature=JSON.stringify([lang,views]);
            const total=el("ufsCount");
            if(total){
                // Count all authorized catalog entries, including invalid
                // definitions still visible in the selector. Do not present
                // a failed/unavailable catalog as an empty one.
                total.hidden=!available;
                total.textContent=available?views.length.toLocaleString(lang==="fa"?"fa-IR":"en-US"):"";
                el("ufsToggle").setAttribute("aria-label",t("title")+(available?" ("+total.textContent+")":""));
            }
            if(signature!==choiceSignature){
                select.replaceChildren();const blank=document.createElement("option");blank.value="";blank.textContent=t("none");select.append(blank);
                for(const [owned,key] of [[true,"mine"],[false,"shared"]]){
                    const group=document.createElement("optgroup");group.label=t(key);
                    for(const v of views.filter(v=>v.owned===owned)){
                        const option=document.createElement("option");option.value=v.id;option.textContent=label(v);group.append(option);
                    }
                    if(group.children.length)select.append(group);
                }
                choiceSignature=signature;
            }
            if(!row())selected="";
            select.value=selected;
            if(resetFields){el("ufsName").value=row()?.name||"";el("ufsRecipients").value=(row()?.recipients||[]).join(", ");}
            for(const [id,items] of [["ufsPinned",views.filter(v=>v.pinned&&v.valid)],["ufsRecent",recent.map(id=>views.find(v=>v.id===id)).filter(v=>v?.valid)]]){
                const target=el(id);target.replaceChildren();
                if(id==="ufsRecent"&&items.length){const span=document.createElement("span");span.textContent=t("recent");target.append(span);}
                for(const v of items){
                    const btn=document.createElement("button");btn.type="button";btn.className="uof-secondary uof-view-shortcut";btn.textContent=v.name;
                    btn.dataset.ufsShortcutId=v.id;
                    btn.disabled=busy||!ready||!available;btn.addEventListener("click",()=>load(v.id));target.append(btn);
                }
            }
            renderPersonal();
            if(focused){
                for(const id of ["ufsPinned","ufsPersonal","ufsRecent"]){
                    const match=[...(el(id)?.querySelectorAll("[data-ufs-shortcut-id]")||[])].find(b=>b.dataset.ufsShortcutId===focused&&!b.disabled&&b.getClientRects().length);
                    if(match){match.focus();break;}
                }
            }
            const v=row(),own=!!v?.owned,valid=!!v?.valid,enabled=available&&!busy;
            el("ufsManage").hidden=!own;
            el("ufsSelect").disabled=!enabled;
            el("ufsName").disabled=!enabled;
            el("ufsRecipients").disabled=!enabled||!own;
            for(const [id,flag] of [["ufsDefault","default"],["ufsFavorite","favorite"],["ufsPin","pinned"]]){
                const btn=el(id);btn.setAttribute("aria-pressed",String(!!v?.[flag]));btn.disabled=!enabled||!own||(!valid&&!v?.[flag]);
            }
            el("ufsLoad").disabled=!enabled||!ready||!valid;el("ufsDuplicate").disabled=!enabled||!valid;
            el("ufsCreate").disabled=!enabled||!accepted;el("ufsUpdate").disabled=!enabled||!accepted||!own;
            if(config.normalizeNativeData){
                const reason=!available?t("failed"):busy?t("loading"):!accepted?
                    (error&&lastMessage?t(lastMessage):lang==="fa"?"ابتدا یک نتیجه معتبر جدول دریافت کنید.":"Wait for a successful table result."):"";
                el("ufsCreate").title=reason;
                el("ufsUpdate").title=reason;
            }
            el("ufsRename").disabled=!enabled||!own;el("ufsDelete").disabled=!enabled||!own;el("ufsShare").disabled=!enabled||!own;
            el("ufsRetry").hidden=available;el("ufsRetry").disabled=busy;
            el("ufsCurrent").textContent=!available&&!busy?t("failed"):current==="last"?t("last"):current==="default"?t("default_loaded"):current||"";
        }
        function renderRelative(){
            const target=el("ufsRelative"),previous=Object.fromEntries(Object.entries(relativeChecks).map(([k,input])=>[k,input.checked]));target.replaceChildren();
            for(const key of Object.keys(relativeChecks))delete relativeChecks[key];
            for(const group of Object.keys(accepted?.relative||{})){
                const label=document.createElement("label");label.className="uof-choice";
                const input=document.createElement("input");input.type="checkbox";input.checked=previous[group]??true;
                const span=document.createElement("span");span.textContent=t("relative_"+group);label.append(input,span);target.append(label);relativeChecks[group]=input;
            }
        }
        function translate(){
            const texts=new Set([...node.querySelectorAll("[data-ufs-text]"),
                ...el("ufsToggle").querySelectorAll("[data-ufs-text]"),
                ...el("ufsPanel").querySelectorAll("[data-ufs-text]")]);
            texts.forEach(n=>n.textContent=t(n.dataset.ufsText));
            message(lastMessage,error);renderList();renderRelative();
        }
        function snapshot(){
            if(!accepted)throw Error("failed");
            const state=copy(accepted);
            for(const key of Object.keys(state.relative))if(!relativeChecks[key]?.checked)delete state.relative[key];
            return state;
        }
        async function refresh(startup=false){
            busy=true;message("loading");renderList();
            try{const data=await send();absorb(data);available=true;
                if(startup)initial=data.initial||null;
                message(data.initial?.warning?"warning":"");
                if(!startup&&queued)setTimeout(flush,0);
            }catch(_){available=false;message("failed",true);}
            finally{busy=false;renderList(true);}
        }
        async function action(action,payload={},apply){
            if(busy||!available)return;
            busy=true;message("loading");renderList();
            try{const result=await send({action,...payload});absorb(result);
                // A create/duplicate is successful only when its new ID is
                // represented in the current page's catalog. If the returned
                // catalog is incomplete, refresh once without repeating POST.
                if(action==="create"||action==="duplicate"){
                    if(!result.id||!views.some(v=>v.id===result.id&&v.owned)){
                        if(result.id)absorb(await send());
                        if(!result.id||!views.some(v=>v.id===result.id&&v.owned))throw Error("failed");
                    }
                }
                if(result.id)selected=result.id;
                if(apply&&await apply(result)===false){message("");return;}
                message("success");renderList(true);
            }catch(e){message(labels[lang][e.message]?e.message:"failed",true);}
            finally{busy=false;renderList();}
        }
        async function load(id){
            if(!ready||!handle)return;
            const confirmed=handle.dirty();
            if(confirmed&&!root.confirm(t("confirm_load")))return;
            await action("load",{id},result=>{
                if(!confirmed&&handle.dirty()&&!root.confirm(t("confirm_load")))return false;
                handle.restore(result.state);current=views.find(v=>v.id===id)?.name||"";renderList();
            });
        }
        function remember(state){
            const raw=copy(state);raw.relative={};const encoded=JSON.stringify(raw);
            if(encoded===lastRemember&&!writing){queued=null;clearTimeout(timer);return;}
            queued=raw;clearTimeout(timer);timer=setTimeout(flush,450);
        }
        async function flush(){
            if(writing||!queued||!available)return;
            const state=queued;queued=null;writing=true;
            try{await send({action:"remember",state});lastRemember=JSON.stringify(state);}
            catch(_){message("remember_failed",true);}
            finally{writing=false;if(queued)setTimeout(flush,0);}
        }
        el("ufsToggle").onclick=()=>{const p=el("ufsPanel");p.hidden=!p.hidden;el("ufsToggle").setAttribute("aria-expanded",String(!p.hidden));};
        el("ufsSelect").onchange=()=>{selected=el("ufsSelect").value;renderList(true);};
        el("ufsLoad").onclick=()=>load(selected);
        el("ufsCreate").onclick=()=>action("create",{name:el("ufsName").value,state:snapshot()});
        el("ufsUpdate").onclick=()=>action("update",{id:selected,name:el("ufsName").value,state:snapshot()});
        el("ufsRename").onclick=()=>action("rename",{id:selected,name:el("ufsName").value});
        el("ufsDuplicate").onclick=()=>action("duplicate",{id:selected,name:el("ufsName").value});
        for(const [id,act,flag] of [["ufsDefault","default","default"],["ufsFavorite","favorite","favorite"],["ufsPin","pin","pinned"]])
            el(id).onclick=()=>action(act,{id:selected,enabled:!row()?.[flag]});
        el("ufsDelete").onclick=()=>{if(root.confirm(t("confirm_delete")))action("delete",{id:selected});};
        el("ufsShare").onclick=()=>action("share",{id:selected,recipients:el("ufsRecipients").value.split(/[,،]/).map(s=>s.trim()).filter(Boolean)});
        el("ufsRetry").onclick=()=>refresh();
        document.addEventListener("dason:language-changed",e=>{lang=String(e.detail?.language||"fa").startsWith("fa")?"fa":"en";translate();});
        translate();await refresh(true);
        return {
            initial,
            // No saved names, filter values, user IDs, CSRF or stock data.
            diagnostics(){return {available,ready,busy,accepted:!!accepted,reason:lastMessage||null};},
            connect(value){handle=value;},
            initialized(){ready=true;renderList();},
            useInitial(options,choice,onIncompatible){
                if(!choice?.state)return;
                const {state,source,id}=choice;
                current=source;
                if(source==="default"&&id){selected=id;renderList(true);}
                options.stateSave=true;options.stateDuration=0;
                options.stateSaveCallback=()=>{}; // no DataTables localStorage cross-user state
                options.stateLoadCallback=settings=>{
                    try{return makeTableState(state.native,settings.aoColumns,source==="default"?0:state.native.start,config.preservePk);}
                    catch(_){current="";onIncompatible?.();message("incompatible_table",true);return null;}
                };
                renderList();
            },
            pending(){accepted=null;if(!firstDraw)current="";renderRelative();renderList();},
            accepted(filters,data,relative){
                firstDraw=false;
                try{
                    const source=config.normalizeNativeData?config.normalizeNativeData(data):data;
                    const native=captureNative(source,config.pageSizes||sizes,config.preservePk);
                    if(config.validateNative&&!config.validateNative(native))throw Error("incompatible_table");
                    accepted={filters:copy(filters),native,relative:copy(relative)};
                    if(["incompatible_table","invalid_table_sort","invalid_table_pagination"].includes(lastMessage))message("");
                    renderRelative();renderList();remember(accepted);
                }catch(error){accepted=null;renderRelative();renderList();
                    const reason=["invalid_table_sort","invalid_table_pagination"].includes(error.message)?error.message:"incompatible_table";
                    message(reason,true);}
            },
        };
    }
    root.PortalSavedFilters=Object.freeze({prepare,captureNative,mapNative,makeTableState,applyNative,chooseInitial,sameFilters,mountDisclosure,quickLabel});
})(window);
