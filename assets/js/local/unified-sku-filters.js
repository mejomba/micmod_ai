/* SKU page adapter: shared workspace/state + legacy DataTables/CEO controls.
 * Stock conditions and facets are read-only; saved views use the common API.
 */
(function(root){
    "use strict";
    const marker="uf_sku_version", modeKey="legacy_mode", packageMode="package_weight_percentage";
    const labels={
        sku:{fa:"کد کالا",en:"SKU"},part_number:{fa:"پارت نامبر",en:"Part number"},
        parent_sku:{fa:"کد کالای والد",en:"Parent SKU"},brand:{fa:"برند",en:"Brand"},
        sale_group:{fa:"گروه فروش",en:"Sales group"},purchase_group:{fa:"گروه خرید",en:"Purchase group"},
        package:{fa:"پکیج",en:"Package"},package2:{fa:"پکیج تعریف‌شده",en:"Catalog package"},
        sepidar_id:{fa:"شناسه سپیدار",en:"Sepidar ID"},technical_confirmed:{fa:"تأیید فنی",en:"Technical confirmation"},
        legacy_mode:{fa:"حالت لیست",en:"List mode"},created_period:{fa:"بازه نسبی تاریخ ایجاد",en:"Creation period"},
        created_from:{fa:"تاریخ ایجاد از",en:"Created from"},created_to:{fa:"تاریخ ایجاد تا",en:"Created through"},
        stock_warehouse:{fa:"انبار",en:"Warehouse"},stock_sepidar:{fa:"موجودی سپیدار",en:"Sepidar stock"},
        stock_free:{fa:"موجودی آزاد",en:"Free stock"},stock_reserved:{fa:"رزرو پرتال",en:"Portal reservation"},
        stock_presence:{fa:"وضعیت اطلاعات موجودی",en:"Stock data"},stock_any_negative:{fa:"موجودی آزاد منفی در حداقل یک انبار",en:"Negative free stock in any warehouse"}
    };
    const stockFields=["stock_warehouse","stock_sepidar","stock_free","stock_reserved","stock_presence","stock_any_negative"];
    const stockChoices={
        positive:{fa:"مثبت",en:"Positive"},zero:{fa:"صفر",en:"Zero"},negative:{fa:"منفی",en:"Negative"},
        reserved:{fa:"دارای رزرو",en:"Reserved"},unreserved:{fa:"بدون رزرو",en:"Unreserved"},
        known:{fa:"دارای اطلاعات",en:"Represented"},unknown:{fa:"فاقد اطلاعات قابل محاسبه",en:"Not represented"}
    };
    const stockErrors={
        invalid_draw:{fa:"شماره درخواست جدول نامعتبر است؛ صفحه را دوباره بارگذاری کنید.",en:"Invalid table draw. Reload the page."},
        invalid_pagination:{fa:"اندازه صفحه یا موقعیت صفحه‌بندی معتبر نیست.",en:"Invalid table pagination."},
        invalid_native:{fa:"جستجو یا مرتب‌سازی جدول با ستون‌های مجاز سازگار نیست.",en:"Invalid or incompatible table search/sort."},
        stock_unavailable:{fa:"اطلاعات موجودی در حافظه معتبر نیست. شروط موجودی را پاک کنید تا لیست عادی بارگذاری شود، سپس دوباره اعمال کنید.",en:"Stock cache unavailable. Clear stock conditions to load the normal list, then apply again."},
        stock_limit:{fa:"دامنه فیلتر موجودی بیش از حد بزرگ است؛ ابتدا مشخصات کالا را محدود کنید.",en:"Stock filter scope is too large; narrow product conditions first."},
        conflicting_stock_conditions:{fa:"فاقد اطلاعات با شروط عددی موجودی یا رزرو قابل ترکیب نیست.",en:"Not represented cannot be combined with numeric stock or reservation conditions."}
    };
    const modeLabels={
        "":{fa:"همه",en:"All"},sales_user:{fa:"کارشناس فروش",en:"Sales expert"},
        not_confirm:{fa:"تأیید نشده‌ها",en:"Not confirmed"},
        weight_percentage:{fa:"اختلاف وزن (+۱۰٪)",en:"Weight difference (>10%)"},
        package_weight_percentage:{fa:"اختلاف وزن پکیج",en:"Package weight difference"}
    };
    function language(){
        let value=document.documentElement.lang||"fa";
        try{value=localStorage.getItem("Dason-language")||value;}catch(_){}
        return value.startsWith("fa")?"fa":"en";
    }
    const nativeColumns=new Set(["id","sku_int","part_number","parent","brand","sale_group","purchase_group","package","package2","created_date","sepidar_id_0"]);
    function normalizeNativeData(data){
        // Some DataTables initializations report the structural row-tools
        // column as their default order even though it cannot be sorted.
        // Ignore ONLY an explicitly non-orderable row-tools entry. Never
        // remove an actual business-column sort or normalize invalid directions.
        if(!Array.isArray(data?.order)||!Array.isArray(data.columns))return data;
        return {...data,order:data.order.filter(row=>{
            const col=data.columns[Number(row.column)];
            const structural=col&&(col.name==="row_tools"||col.data==="row_tools"||
                (col.name===""&&(col.data===""||col.data===0||col.data==="0")));
            return !(structural&&(col.orderable===false||col.orderable==="false")&&
                ["asc","desc"].includes(row.dir));
        })};
    }
    function savedConfig(){
        return {pageSizes:[10,25,50,100,500],validateNative,normalizeNativeData};
    }
    function validateNative(native){
        return !!native&&Array.isArray(native.order)&&native.order.every(([key])=>nativeColumns.has(key))&&
            Object.keys(native.columns||{}).every(key=>key!=="id"&&nativeColumns.has(key));
    }
    function supports(schema,href){
        const params=new URL(href).searchParams,modes=schema.fields.find(f=>f.key===modeKey)?.choices||[];
        return params.getAll("q").length<=1&&(!params.get("q")||modes.includes(params.get("q")));
    }
    function facetNative(data){
        const result=root.PortalOrderFacets.nativeSearch(data);
        for(const key of ["date_from","date_to"])if(data[key])result[key]=String(data[key]);
        return result;
    }
    function facetGroups(filters,schema){
        if(filters[modeKey]==="weight_percentage")return [];
        const technical=schema.fields.some(f=>f.key==="technical_confirmed")?["technical_confirmed"]:[];
        if(stockFields.some(k=>filters[k]))return [...technical,...stockFields];
        return technical;
    }
    function schemaChanges(from,to){return (from===packageMode)!==(to===packageMode);}
    function modeUrl(href,schema,applied){
        const url=new URL(href);
        for(const key of [...url.searchParams.keys()])if(key.startsWith("uf."))url.searchParams.delete(key);
        url.search=root.PortalUnifiedFilters.createParameterAdapter(schema).write(url.searchParams,applied).toString();
        url.searchParams.delete("q");
        if(applied[modeKey])url.searchParams.set("q",applied[modeKey]);
        if(Object.keys(applied).some(key=>key!==modeKey))url.searchParams.set(marker,"1");
        else url.searchParams.delete(marker);
        return url;
    }
    function mount(host,table,schema,config={}){
        const lang=language(),params=new URLSearchParams(location.search);
        const modes=schema.fields.find(f=>f.key===modeKey)?.choices||[];
        const q=params.get("q")||"";
        // Preserve historical direct URLs outside the approved role menu.
        if(!supports(schema,location.href)){
            host.hidden=true;
            return null;
        }
        for(const field of schema.fields)field.label=labels[field.key][lang];
        const warehouseLabels=Object.fromEntries(Object.entries(schema.warehouseLabels||{}).map(([key,name])=>[key,{fa:String(name),en:String(name)+" ("+key.slice(3)+")"}]));
        let calendar,initialMode=q;
        const rebuild=history.state?.portalSkuRebuild;
        const reload=(applied,draft,native)=>{
            config.onSchemaReload?.();
            const target=modeUrl(location.href,schema,applied);
            const state={...history.state,portalSkuRebuild:{url:target.href,draft,...(native?{native,filters:applied}:{})}};
            (config.reload||((url,nextState)=>{
                history.replaceState(nextState,"",url);location.reload();
            }))(target.href,state);
            return false;
        };
        const scopeHint=host.querySelector("[data-simple-scope-hint]");
        function translateScope(next){
            scopeHint.textContent=next==="fa"?
                "شروط جدید فقط‌خواندنی هستند. جستجوی ستون‌ها و کنترل‌های قبلی مستقل باقی می‌مانند. برای ثبت گروهی، شروط جدید را پاک کنید. تغییر حالت اختلاف وزن پکیج جدول را بازسازی می‌کند. فیلتر موجودی از حافظه ۱۲۰ ثانیه‌ای سپیدار استفاده می‌کند؛ انبار فاقد ردیف غیرصفر، موجودی صفر محسوب نمی‌شود. انتخاب انبار به‌تنهایی یعنی وجود ردیف معتبر در آن انبار. شمارنده موجودی پس از اعمال شرط موجودی فعال می‌شود.":
                "New conditions are read-only. Native searches and existing controls remain independent. Clear new conditions for bulk edits. Package weight mode rebuilds the table. Stock uses the existing 120-second cache; absent or zero-only rows are not represented. A warehouse alone requires a represented row. Stock counts activate after applying a stock condition.";
        }
        translateScope(lang);
        const controller=root.PortalSimpleListFilters.mount(host,table,schema,{
            marker,markerWhenFiltered:true,urlState:true,language:lang,
            saved:config.saved,options:config.options,
            initialChoice:initial=>{
                if(rebuild?.url===location.href&&rebuild.native&&validateNative(rebuild.native)&&
                    root.PortalSavedFilters.sameFilters(rebuild.filters,initial))
                    return {state:{filters:initial,native:rebuild.native,relative:{}},source:"rebuild"};
                return null;
            },
            facets:config.facetsUrl?{url:config.facetsUrl,groups:filters=>facetGroups(filters,schema),quick:[],
                nativeSearch:facetNative,manualRefresh:true,maxAgeMs:120000,
                readyLabel:{fa:"شمارش گزینه‌ها بر اساس آخرین درخواست مستقل",en:"Counts from the last separate request"}}:null,
            beforeRestore:value=>{
                if(!validateNative(value.native))throw Error("incompatible_table");
                const next=value.filters[modeKey]||"";
                if(!schemaChanges(initialMode,next))return true;
                return reload(value.filters,value.filters,{...value.native,start:0});
            },
            fieldLabels:labels,nativeDates:true,legacyModeField:modes.length?modeKey:null,
            legacyLinks:config.legacyLinks,interactiveLegacyLinks:!!modes.length,
            subtitle:{fa:"شرایط نمایش محصولات",en:"Product conditions"},
            extraGroups:[{key:"stock",label:{fa:"موجودی و رزرو",en:"Stock and reservation"},icon:"fa-warehouse",fields:stockFields}],
            errorLabel:(code,key,next)=>stockErrors[code]?.[next],
            emptyChoiceLabels:{legacy_mode:modeLabels[""],stock_warehouse:{fa:"مجموع تمام انبارها",en:"All warehouses"}},
            choices:{...modeLabels,...stockChoices,...warehouseLabels,yes:{fa:"بله",en:"Yes"},no:{fa:"خیر",en:"No"},
                ...root.PortalSimpleDateControls.choices},
            legacyLabels:modeLabels,
            validate:values=>{
                const errors=root.PortalSimpleDateControls.validate(values);
                if(values.stock_presence==="unknown"&&["stock_sepidar","stock_free","stock_reserved","stock_any_negative"].some(k=>values[k]))
                    errors.stock_presence="conflicting_stock_conditions";
                for(const [key,value] of Object.entries(values))
                    if(typeof value==="string"&&(!value.trim()||value.includes("\x00")))errors[key]="invalid_text";
                if(values.sepidar_id&&(!/^\d+$/.test(values.sepidar_id)||BigInt(values.sepidar_id)<1n||
                    BigInt(values.sepidar_id)>9223372036854775807n))errors.sepidar_id="integer";
                return errors;
            },
            columnLabels:{sku_int:["کد کالا","SKU"],part_number:["پارت نامبر","Part number"],
                parent:["کالای والد","Parent"],brand:["برند","Brand"],sale_group:["گروه فروش","Sales group"],
                purchase_group:["گروه خرید","Purchase group"],package:["پکیج","Package"],package2:["پکیج تعریف‌شده","Catalog package"],
                sepidar_id_0:["شناسه سپیدار","Sepidar ID"]},
            onLanguageChange:next=>{translateScope(next);calendar?.translate(next);},
            beforeDraw:snapshot=>{
                const next=snapshot.applied[modeKey]||"";
                if(!schemaChanges(initialMode,next))return true;
                // Ordinary mode changes retain the historic native reset.
                // Saved restores separately carry their validated native state.
                return reload(snapshot.applied,snapshot.draft);
            }
        });
        initialMode=controller.state.snapshot().applied[modeKey]||"";
        if(rebuild?.url===location.href){
            const next={...history.state};delete next.portalSkuRebuild;
            history.replaceState(next,"",location.href);
            if(rebuild.draft&&typeof rebuild.draft==="object"){
                for(const field of schema.fields){
                    const value=rebuild.draft[field.key]??"";
                    if(typeof value==="string")controller.state.setDraft(field.key,value);
                }
            }
        }
        calendar=root.PortalSimpleDateControls.mount(host,controller.state,labels,lang);
        return controller;
    }
    function createBulkGuard(doc){
        const pk=doc.getElementById("pk_values"),button=doc.getElementById("skuBulkSubmit");
        const hint=doc.getElementById("skuBulkFilterHint");
        let latest=null,marked=false,ready=false,blocked=false,acceptedIds="";
        function render(){
            if(!pk||!button)return;
            pk.value=ready?acceptedIds:"";
            button.classList.toggle("disabled",!ready);
            button.setAttribute("aria-disabled",String(!ready));
            if(hint){
                hint.hidden=!marked;
                hint.textContent=language()==="fa"?"برای ثبت گروهی، شروط جدید را پاک کنید.":"Clear new conditions for bulk edits.";
            }
        }
        function clear(){ready=false;acceptedIds="";render();}
        function invalidate(){blocked=true;clear();}
        function begin(data,pendingEdit=false){
            latest=Number(data.draw);marked=data[marker]!==undefined;
            blocked=pendingEdit;clear();
        }
        function accept(json){
            if(!json||Number(json.draw)!==latest)return false;
            clear();
            if(json.error||json.filter_errors||!Number.isSafeInteger(json.recordsFiltered)||json.recordsFiltered<0)return false;
            // Do not re-enable a response if an input changed after its draw.
            // Never accept mutation IDs on a marked response.
            const ids=String(json.pk_values??"");
            if(!blocked&&!marked&&json.sku_bulk_available!==false&&ids&&/^[1-9]\d*(,[1-9]\d*)*$/.test(ids)){
                acceptedIds=ids;ready=true;
            }
            render();return true;
        }
        function canSubmit(){return !!(ready&&pk&&button&&pk.value===acceptedIds&&acceptedIds);}
        doc.addEventListener("dason:language-changed",render);
        render();
        return {begin,accept,invalidate,canSubmit};
    }
    function bindLegacy(table,bulk,doc){
        const fields=[...doc.querySelectorAll("#mohandes_search > input")];
        const selectors=[".part_number_search>input",".sale_group_search>input",".purchase_group_search>input",".package_search>input"];
        const names=["part_number","sale_group","purchase_group","package"];
        const toggled=input=>!!input?.previousElementSibling?.firstElementChild?.classList.contains("text-danger");
        const pending=new Map(),dirty=new Set();
        let latestColumns=[];
        const header=index=>doc.querySelector(selectors[index]);
        function bind(){
            fields.forEach((input,index)=>{
                if(input.dataset.skuSearchBound)return;
                input.dataset.skuSearchBound="1";
                input.addEventListener("input",()=>{dirty.add(input);bulk.invalidate();});
                input.addEventListener("change",()=>{
                    dirty.add(input);bulk.invalidate();
                    root.clearTimeout(pending.get(input));
                    const value=input.value.replace(/^\|/,"");
                    const target=header(index);
                    if(!target)return;
                    target.value=value&&toggled(input)?"|"+value:value;
                    pending.set(input,root.setTimeout(()=>{
                        pending.delete(input);dirty.delete(input);
                        target.dispatchEvent(new Event("change",{bubbles:true}));
                    },500));
                });
            });
        }
        // Native search typing invalidates the last accepted bulk selection
        // even before the debounced DataTables request starts.
        doc.addEventListener("input",event=>{
            if(event.target.closest?.("#sku_list_wrapper .dataTables_filter, #sku_list .datatable-column-filter-row"))
                bulk.invalidate();
        });
        table.on("init.dt.portalSkuLegacy",bind);
        table.on("preXhr.dt.portalSkuLegacy",(_event,_settings,data)=>{
            data.status_array=JSON.stringify(fields.map(toggled));
            latestColumns=data.columns||[];
            bulk.begin(data,dirty.size>0||pending.size>0);
        });
        table.on("search.dt.portalSkuLegacy",()=>{const el=doc.getElementById("search_load");if(el)el.textContent="search.....";});
        table.on("xhr.dt.portalSkuLegacy",(_event,_settings,json)=>{
            if(!bulk.accept(json))return;
            const avg=json.avg||{};
            for(const [id,key] of [["kala_","kala_avg"],["sea_","sea_avg"],["air_","air_avg"],["express_","express_avg"]]){
                const el=doc.getElementById(id);if(el)el.textContent=avg[key]??"";
            }
            const count=doc.getElementById("count");if(count)count.textContent=json.count??json.recordsFiltered;
            const loading=doc.getElementById("search_load");if(loading)loading.textContent="";
            // Clearing/removing native chips must also update the independent
            // CEO inputs, but not overwrite an unapplied user edit.
            fields.forEach((input,index)=>{
                if(dirty.has(input)||pending.has(input))return;
                const column=latestColumns.find(c=>(c.name||c.data)===names[index]);
                if(!column)return;
                const value=String(column.search?.value||"");
                input.value=value.replace(/^\|/,"");
                if(value){
                    const icon=input.previousElementSibling?.firstElementChild;
                    icon?.classList.toggle("text-danger",value.startsWith("|"));
                    icon?.classList.toggle("ki-toggle-off-circle",value.startsWith("|"));
                    icon?.classList.toggle("ki-toggle-on-circle",!value.startsWith("|"));
                }
            });
        });
    }
    root.PortalSkuFilters=Object.freeze({mount,schemaChanges,modeUrl,createBulkGuard,bindLegacy,supports,validateNative,normalizeNativeData,savedConfig,facetGroups,facetNative});
})(window);
