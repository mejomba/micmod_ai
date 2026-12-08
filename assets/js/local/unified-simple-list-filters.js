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
        const language=config.language==="en"?"en":"fa",t=text[language];
        const api=root.PortalUnifiedFilters;
        const adapter=api.createParameterAdapter(schema);
        const state=api.createState(schema);
        let latest=null,ready=false,accepted=false;
        const controls=host.querySelector("[data-simple-fields]");
        const status=host.querySelector("[data-simple-status]");
        const chips=host.querySelector("[data-simple-chips]");
        const clear=host.querySelector("[data-simple-clear]");
        const retry=host.querySelector("[data-simple-retry]");
        const count=host.querySelector("[data-simple-native-count]");
        clear.textContent=t.clear;retry.textContent=t.retry;
        const native=root.PortalOrderNativeFilters.create(table,root.PortalOrderFacets.nativeSearch,config.columnLabels);
        function draw(){
            if(!ready)return;
            table.DataTable().ajax.reload(null,true);
        }
        const ui=root.PortalUnifiedFilterUI.mount(controls,state,{
            labels:t,choiceLabel:(field,value)=>config.choices[value]?.[language]||value,
            onApply:draw
        });
        function showNative(){
            const values=native.chips(language);
            chips.replaceChildren();
            count.textContent=t.native+" ("+values.length+")";
            for(const item of values){
                const button=document.createElement("button");
                button.type="button";button.className="uf-button uf-chip";
                button.textContent=item.label+": "+item.value+" ×";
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
        }
        function pending(){
            accepted=false;retry.hidden=true;status.textContent=t.loading;
        }
        table.on("preXhr.dt.portalSimpleFilters",(_event,_settings,data)=>{
            adapter.inject(data,state.snapshot().applied);
            data[config.marker]="1";
            latest=Number(data.draw);
            native.capture(data);pending();showNative();
        });
        table.on("xhr.dt.portalSimpleFilters",(_event,settings,json)=>{
            if(!json){
                // DataTables may report a failed older XHR without a draw.
                // Do not replace a successfully accepted result with that error.
                if(!accepted&&Number(settings.iDraw)===latest){
                    status.textContent=t.failed;retry.hidden=false;
                }
                return;
            }
            if(Number(json.draw)!==latest)return;
            if(json.filter_errors){
                ui.showErrors(json.filter_errors);status.textContent=t.invalid;
                retry.hidden=false;return;
            }
            if(!Number.isSafeInteger(json.recordsFiltered)||json.recordsFiltered<0){
                status.textContent=t.failed;retry.hidden=false;return;
            }
            accepted=true;ui.showErrors();status.textContent=t.ready+json.recordsFiltered.toLocaleString(language);
            retry.hidden=true;
        });
        table.on("init.dt.portalSimpleFilters",()=>{
            ready=true;host.disabled=false;showNative();native.sync(true,language);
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
        const handle={state};
        mounted.set(host,handle);
        return handle;
    }
    root.PortalSimpleListFilters=Object.freeze({mount});
})(window);
