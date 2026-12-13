/* Order list pilot. A single shared draft/applied state owns all filter keys.
 * The current server-side DataTable, business rules and export endpoint remain.
 */
(function (root) {
    "use strict";
    const own=(obj,key)=>Object.prototype.hasOwnProperty.call(obj,key);
    const groups={
        q:["q"], expert:["filter_type","filter_value","filter_stage"],
        forecast:["forecast_status","forecast_statuses","forecast_date_presence","forecast_from","forecast_to"],
        payment:["payment_filter","payment_start","payment_end"]
    };
    const allKeys=Object.values(groups).flat();
    const dated=mode=>["date_range","due_until"].includes(mode);
    const validId=value=>typeof value==="string"&&/^[0-9]+$/.test(value)&&
        !/^0+$/.test(value)&& (value.replace(/^0+/,"").length<19||
            (value.replace(/^0+/,"").length===19&&value.replace(/^0+/,"")<="9223372036854775807"));
    function validateDraft(values){
        const errors={};
        if(values.filter_type==="specific_expert"){
            if(!validId(values.filter_value))errors.filter_value="select_expert";
        }else if(values.filter_value||values.filter_stage)errors.filter_type="invalid";
        if(values.forecast_status&&(values.forecast_statuses||[]).length)errors.forecast_statuses="conflicting_status";
        if(values.forecast_date_presence==="no_date"&&(values.forecast_from||values.forecast_to))errors.forecast_date_presence="conflicting_dates";
        if(values.forecast_from&&values.forecast_to&&values.forecast_from>values.forecast_to)errors.forecast_to="range_error";
        const mode=values.payment_filter;
        if(mode==="date_range"&&!values.payment_start)errors.payment_start="required_date";
        if(dated(mode)&&!values.payment_end)errors.payment_end="required_date";
        if(mode!=="date_range"&&values.payment_start)errors.payment_start="invalid";
        if(!dated(mode)&&values.payment_end)errors.payment_end="invalid";
        if(values.payment_start&&values.payment_end&&values.payment_start>values.payment_end)errors.payment_end="range_error";
        return errors;
    }
    const labels={
        fa:{filters:"فیلترها",quick:"فیلتر سریع",default_mode:"بدون شرط وضعیت",pending:"تغییرات اعمال‌نشده",clear_all:"پاک کردن فیلترها",retry:"تلاش مجدد",order_status:"وضعیت سفارش",expert:"کارشناس بازرگانی",expert_mode:"نوع فیلتر کارشناس",any:"همه",assigned_to_me:"تخصیص‌یافته به من",specific_expert:"کارشناس خاص",select_expert:"انتخاب کارشناس",stage:"مرحله",forecast:"پیش‌بینی رسید",payment:"پرداخت‌ها",clear_payment:"پاک کردن شرط پرداخت",apply:"اعمال فیلترها",clear_draft:"پاک کردن",discard:"لغو تغییرات",close:"بستن",remove:"حذف",no_filters:"هیچ فیلتر فعالی وجود ندارد",loading:"در حال دریافت نتایج…",results:"سفارش منطبق",failed:"خطا در دریافت نتایج؛ فیلترهای انتخابی حفظ شده‌اند.",invalid:"مقادیر فیلتر معتبر نیستند.",range_error:"تاریخ شروع نباید بعد از تاریخ پایان باشد.",required_date:"تاریخ مورد نیاز را انتخاب کنید.",bad_url:"برخی پارامترهای لینک معتبر نبودند و اعمال نشدند.",experts_failed:"دریافت کارشناسان انجام نشد.",legacy:"فیلتر قدیمی",expert_loading:"در حال دریافت کارشناسان…",all:"همه"},
        en:{filters:"Filters",quick:"Quick filter",default_mode:"No status filter",pending:"Unapplied changes",clear_all:"Clear filters",retry:"Retry",order_status:"Order status",expert:"Trade expert",expert_mode:"Expert filter",any:"Any",assigned_to_me:"Assigned to me",specific_expert:"Specific expert",select_expert:"Select an expert",stage:"Stage",forecast:"Arrival forecast",payment:"Payments",clear_payment:"Clear payment condition",apply:"Apply filters",clear_draft:"Clear draft",discard:"Discard changes",close:"Close",remove:"Remove",no_filters:"No active filters",loading:"Loading results…",results:"matching orders",failed:"Could not load results. Selected filters were retained.",invalid:"Invalid filter values.",range_error:"The start date must not be after the end date.",required_date:"Select the required date.",bad_url:"Some link parameters were invalid and were not applied.",experts_failed:"Could not load experts.",legacy:"Legacy filter",expert_loading:"Loading experts…",all:"All"}
    };
    Object.assign(labels.fa,{filter_subtitle:"شرایط نمایش سفارشات",applied:"شروط فعال",show_filters:"نمایش فیلترها",hide_filters:"جمع کردن فیلترها",status_choice:"وضعیت موردنظر",payment_mode:"شرط پرداخت",calendar_type:"تقویم",date_from:"از تاریخ",date_to:"تا تاریخ",apply_hint:"شرایط را انتخاب کنید و سپس اعمال کنید.",clear_draft:"پاک کردن انتخاب‌ها",clear_all:"پاک کردن همه"});
    Object.assign(labels.en,{filter_subtitle:"Refine the order list",applied:"Active filters",show_filters:"Show filters",hide_filters:"Collapse filters",status_choice:"Order status",payment_mode:"Payment condition",calendar_type:"Calendar",date_from:"From date",date_to:"To date",apply_hint:"Choose conditions, then apply them.",clear_draft:"Clear selections",clear_all:"Clear all"});
    Object.assign(labels.fa,{all_experts:"همه کارشناسان",search_expert:"جستجوی کارشناس",search_placeholder:"نام یا شناسه کارشناس",optional_stage:"مرحله گردش کار (اختیاری)",no_experts:"کارشناس فعالی پیدا نشد.",no_matches:"کارشناسی مطابق جستجو نیست.",expert_count:"کارشناس",expert_unknown:"کارشناس با شناسه",table_waiting:"در انتظار آماده شدن جدول…",clear_all:"پاک کردن همه"});
    Object.assign(labels.en,{all_experts:"All experts",search_expert:"Search experts",search_placeholder:"Expert name or ID",optional_stage:"Workflow stage (optional)",no_experts:"No active experts found.",no_matches:"No experts match your search.",expert_count:"experts",expert_unknown:"Expert ID",table_waiting:"Waiting for the table…",clear_all:"Clear all"});
    Object.assign(labels.fa,{multi_status:"انتخاب چند وضعیت",search_options:"جستجوی گزینه‌ها",clear_selection:"پاک کردن انتخاب چندگانه",date_presence:"وجود تاریخ",has_date:"دارای تاریخ",no_date:"بدون تاریخ",date_preset:"بازه‌های آماده",custom_range:"انتخاب بازه آماده",date_today:"امروز",date_yesterday:"دیروز",date_last7:"۷ روز اخیر",date_last30:"۳۰ روز اخیر",date_week:"هفته جاری",date_month:"ماه جاری",date_previous_month:"ماه قبل",date_year:"سال جاری",date_next3:"۳ روز آینده",date_next7:"۷ روز آینده",conflicting_status:"انتخاب تکی و چندگانه همزمان مجاز نیست.",conflicting_dates:"بدون تاریخ با بازه تاریخ قابل ترکیب نیست.",empty_results:"هیچ سفارش منطبقی پیدا نشد",no_matches_options:"گزینه‌ای پیدا نشد"});
    Object.assign(labels.en,{multi_status:"Select multiple statuses",search_options:"Search options",clear_selection:"Clear multiple selection",date_presence:"Date availability",has_date:"Has date",no_date:"No date",date_preset:"Date presets",custom_range:"Choose a preset",date_today:"Today",date_yesterday:"Yesterday",date_last7:"Last 7 days",date_last30:"Last 30 days",date_week:"This week",date_month:"This month",date_previous_month:"Previous month",date_year:"This year",date_next3:"Next 3 days",date_next7:"Next 7 days",conflicting_status:"Choose single or multiple statuses, not both.",conflicting_dates:"No date cannot be combined with a date range.",empty_results:"No matching orders",no_matches_options:"No matching options"});
    Object.assign(labels.fa,{facet_loading:"در حال محاسبه تعداد سفارشات…",facet_ready:"تعداد سفارشات با حفظ سایر شروط",facet_preview:"پیش‌نمایش تعداد بر اساس انتخاب‌های فعلی",facet_error:"شمارنده‌ها در دسترس نیستند.",facet_more:"تعداد کارشناسان محدود به نتایج جستجو است؛ جستجو را دقیق‌تر کنید.",facet_unavailable:"کارشناس منتخب خارج از فهرست شمارنده‌هاست؛ انتخاب حفظ شد.",facet_payment:"تعداد سفارشات بر اساس شرط پرداخت",facet_dirty:"انتخاب‌های اعمال‌نشده این گروه جایگزین شوند؟",facet_hint:"عددها تعداد سفارش هستند، نه ردیف پرداخت. گزینه بدون عدد یعنی شمارش نشده است."});
    Object.assign(labels.en,{facet_loading:"Calculating order counts…",facet_ready:"Order counts with other conditions retained",facet_preview:"Preview counts for current selections",facet_error:"Counts are unavailable.",facet_more:"Expert counts are limited; refine the search.",facet_unavailable:"Selected expert is outside the count catalog; selection retained.",facet_payment:"Orders by payment condition",facet_dirty:"Replace unapplied selections in this group?",facet_hint:"Counts represent orders, not payment rows. An option without a number has not been counted."});
    Object.assign(labels.fa,{clear_all_confirm:"همه شروط فعال و تغییرات اعمال‌نشده پاک شوند؟"});
    Object.assign(labels.en,{clear_all_confirm:"Clear all active filters and unapplied changes?"});
    Object.assign(labels.fa,{facet_refresh:"به‌روزرسانی شمارنده‌ها",facet_received:"آخرین دریافت"});
    Object.assign(labels.en,{facet_refresh:"Refresh counts",facet_received:"Last received"});
    const qLabels={
        all:["همه","All"],active:["در جریان","Active"],cancel_request:["درخواست کنسلی","Cancellation request"],
        gio_complete:["GIO کامل","GIO complete"],gio_incomplete:["GIO ناقص","GIO incomplete"],
        packing_complete:["Packing کامل","Packing complete"],packing_incomplete:["Packing ناقص","Packing incomplete"],
        payment_complete:["پرداخت کامل","Payment complete"],payment_incomplete:["پرداخت ناقص","Payment incomplete"],
        quantity_difference:["تغییرات تعدادی","Quantity difference"],need_sale_admin_confirmation:["نیاز به تایید مدیر فروش","Sales admin approval needed"],
        has_error:["خطا دارد","Has error"],pcb_item:["PCB","PCB"],back:["عودتی‌ها","Returns"],is_sample:["نمونه‌ها","Samples"],
        is_force_order:["سفارش فوری","Urgent order"],cancel_denied:["رد کنسلی","Cancellation denied"],cancel:["کنسل","Cancelled"],
        has_customer_prepaid:["پیش‌پرداخت","Customer prepayment"],commitment_date_difference:["اختلاف تاریخ تعهد","Commitment date difference"],
        duplicated_codes:["کد مشابه","Duplicate code"],my_orders:["ایجادشده توسط من","Created by me"],
        dependent:["وابسته","Dependent"],bazar_user:["بازار","Bazar"],not_complete:["تکمیل نشده","Incomplete"],
        is_wh:["انبار","Warehouse"],is_trade:["بازرگانی","Trade"],has_delay:["دارای تأخیر","Delayed"]
    };
    const forecastLabels={estimated:["پیش‌بینی‌شده","Estimated"],provisional:["مشروط","Provisional"],incomplete:["ناقص","Incomplete"],declared:["اعلامی","Declared"],actual:["رسیده","Arrived"],cancelled:["لغوشده","Cancelled"],missing:["بدون پیش‌بینی","No forecast"]};
    const payLabels={scheduled:["برنامه‌ریزی شده","Scheduled"],overdue:["منقضی شده","Overdue"],today:["سررسید امروز","Due today"],due_until:["تا سررسید تاریخ خاص","Due through date"],date_range:["بازه زمانی خاص","Date range"]};
    const stageLabels={"پیش نویس":"Draft","تایید مدیر فروش":"Sales admin approval","تایید بازرگانی":"Trade approval","تایید مهندس":"Engineer approval","ارسال به تامین کننده":"Sent to supplier","تایید تامین کننده":"Supplier approval","تایید نهایی بازرگانی":"Final trade approval","تایید نهایی بازرگانیelled":"Final trade approval (legacy)","پرداخت / PACKING / GIO":"Payment / PACKING / GIO","مرحله نهایی":"Final stage"};
    function mount(host,table,options,saved=null){
        if(!host||host.dataset.uofMounted)throw new Error("Order filters already mounted or host missing");
        host.dataset.uofMounted="1";
        const api=root.PortalUnifiedFilters;
        const schema=JSON.parse(document.getElementById("order-filter-schema").textContent);
        const keys=new Set(schema.fields.map(f=>f.key));
        const adapter=api.createParameterAdapter(schema,Object.fromEntries([...keys].map(k=>[k,k])));
        const el=id=>document.getElementById(id);
        const controls=new Map([...host.querySelectorAll("[data-uof-field]")].map(input=>[input.dataset.uofField,input]));
        const panel=el("uofPanel"),openButton=el("uofOpen"),quick=el("uofQuick");
        const paymentMode=el("uofPaymentMode");
        const expert=el("expertSelect"),paymentPanel=el("tradePaymentPanel");
        const expertSearch=el("uofExpertSearch"),expertMode=el("uofExpertMode");
        let compactSelects=null,disclosure=null,applyIntent=null;
        const searchable=root.PortalFilterControls;
        if(!searchable)throw new Error("Missing shared filter controls");
        let language="fa";
        try{language=(localStorage.getItem("Dason-language")||document.documentElement.lang||"fa").startsWith("fa")?"fa":"en";}catch(_){}
        const t=key=>labels[language][key]||labels.fa[key]||key;
        const pair=(dict,key)=>dict[key]?dict[key][language==="fa"?0:1]:key;
        let initial={},initialWarning=false;
        try{
            const params=new URLSearchParams(location.search);
            if(allKeys.some(k=>!keys.has(k)&&(params.has(k)||params.has(k+"[]"))))throw new Error("Forbidden link field");
            initial=adapter.read(params);
            if(Object.keys(validateDraft(initial)).length)throw new Error("Invalid link");
        }catch(_){
            const q=new URLSearchParams(location.search).get("q");
            initial=q&&schema.fields.find(f=>f.key==="q").choices.includes(q)?{q}:{};
            initialWarning=true;
        }
        const paramsForRestore=new URLSearchParams(location.search);
        const explicit=allKeys.some(k=>paramsForRestore.has(k)||paramsForRestore.has(k+"[]"));
        let initialSaved=null;
        const choice=saved&&!initialWarning&&root.PortalSavedFilters.chooseInitial(saved.initial,explicit,paramsForRestore.has("uf_restore"),history.state?.portalOrderFilters===true,initial);
        if(choice){
            try{
                const candidate=choice.state;
                api.createState(schema,candidate.filters);
                if(Object.keys(validateDraft(candidate.filters)).length)throw Error("Invalid saved state");
                initial=candidate.filters;initialSaved=candidate;
                saved.useInitial(options,choice,()=>{
                    // If the actual browser table cannot map native columns, do not
                    // apply the saved filter with silently dropped column conditions.
                    state.restore({});relativeCandidates.forecast.clear();relativeCandidates.payment.clear();
                    adapter.inject(extraData,state.snapshot().applied);
                });
            }catch(_){initialWarning=true;}
        }
        const state=api.createState(schema,initial);
        const relativeCandidates={forecast:new Map(),payment:new Map()};
        const dateKeys={forecast:["forecast_from","forecast_to"],payment:["payment_start","payment_end"]};
        function rememberPolicy(group,filters,policy){
            const [a,b]=dateKeys[group];if(!filters[a]||!filters[b])return;
            const map=relativeCandidates[group],key=JSON.stringify([filters[a],filters[b]]);
            map.delete(key);map.set(key,policy);
            if(map.size>10)map.delete(map.keys().next().value);
        }
        function policiesFor(filters){
            const out={};
            for(const [group,[a,b]] of Object.entries(dateKeys)){
                if(group==="payment"&&filters.payment_filter!=="date_range")continue;
                const policy=relativeCandidates[group].get(JSON.stringify([filters[a],filters[b]]));
                if(policy&&filters[a]&&filters[b])out[group]=policy;
            }
            return out;
        }
        if(initialSaved)for(const [group,policy] of Object.entries(initialSaved.relative||{}))rememberPolicy(group,initialSaved.filters,policy);
        const multiHost=el("uofForecastChoices"),multiSearch=el("uofForecastSearch");
        const multiField=schema.fields.find(f=>f.key==="forecast_statuses");
        const quickActions=el("uofQuickActions");
        const calendarFields=["forecast-from","forecast-to","tradePaymentStart","tradePaymentEnd"].map(id=>({
            input:el(id),display:el(id+"Jalali"),equivalent:el(id+"Equivalent")
        })).filter(f=>f.input&&f.display&&f.equivalent);
        const dateTools=root.PortalFilterDates;
        const calendarConfig=dateTools&&calendarFields.length?{
            fields:calendarFields,buttons:[...host.querySelectorAll("[data-payment-calendar]")],
            language:()=>language,today:()=>dateTools.today()
        }:undefined;
        const extraData={uf_order_version:"1"};
        adapter.inject(extraData,state.snapshot().applied);
        let calendar=null,loadedExperts=false,loadingExperts=false,expertFailed=false,ready=false,latestDraw=0,lastCount=null,pending=false,failed=false,errorKey="";
        let latestRequest={...state.snapshot().applied},latestNative=null,latestPolicies={},resetPageOnInit=false,correctedPage=false;
        const expertNames=new Map();
        const facets=root.PortalOrderFacets;
        const nativeFilters=facets&&root.PortalOrderNativeFilters?.create(table,facets.nativeSearch);
        let facetView={phase:"idle",result:null},acceptedFilters=null,acceptedNative=null,facetPreview=false,facetUnavailable=false;
        const facetController=facets?.create({
            send:async(payload,signal)=>{
                const response=await fetch(host.dataset.facetsUrl,{method:"POST",credentials:"same-origin",signal,
                    headers:{"Content-Type":"application/json","X-CSRFToken":host.querySelector('input[name="csrfmiddlewaretoken"]').value},
                    body:JSON.stringify(payload)});
                if(!response.ok)throw Error("HTTP");
                return response.json();
            },
            onChange:view=>{facetView=view;renderFacetCounts();}
        });
        function refreshFacets(){
            if(!facetController)return;
            const snapshot=state.snapshot();
            if(!acceptedNative||!acceptedFilters||facets.signature(snapshot.applied)!==facets.signature(acceptedFilters)){
                facetUnavailable=false;facetController.clear();renderFacetCounts();return;
            }
            facetUnavailable=false;
            const expanded=!panel.hidden;
            let filters=expanded?{...snapshot.draft}:acceptedFilters;
            facetPreview=expanded&&snapshot.dirty;
            // A specific-expert picker can preview alternatives before the
            // user has chosen an ID. Do not send an invalid dependency.
            if(expanded&&filters.filter_type==="specific_expert"&&!validId(filters.filter_value)){
                filters={...filters};delete filters.filter_type;delete filters.filter_value;delete filters.filter_stage;
                facetPreview=true;
            }
            if(Object.keys(validateDraft(filters)).length){facetController.clear();renderFacetCounts();return;}
            try{
                api.createState(schema,filters);
                const payload=facets.payloadFor(schema,filters,acceptedNative,expanded,
                    expanded?expertSearch.value:"");
                facetUnavailable=!payload&&!!filters.q&&filters.q!=="all"&&!(schema.quickChoices||[]).includes(filters.q);
                facetController.update(payload);
            }catch(_){facetController.clear();}
            renderFacetCounts();
        }
        function renderFacetCounts(){
            if(!facets){compactSelects?.refresh();return;}
            const result=facetView.result,locale=language==="fa"?"fa-IR":"en-US";
            const withCount=(label,count)=>Number.isSafeInteger(count)&&count>=0?
                label+" ("+count.toLocaleString(locale)+")":label;
            const count=(group,value)=>facets.count(result,group,value);
            // Avoid unnecessary option mutation/MutationObserver work on
            // pagination, language/state sync and unchanged count responses.
            const setText=(node,value)=>{if(node.textContent!==value)node.textContent=value;};
            const decorate=(select,group,label)=>{
                if(!select)return;
                for(const option of select.options)if(option.value)setText(option,withCount(label(option),count(group,option.value)));
            };
            const qLabel=o=>(o.dataset.uofTemporary?t("legacy")+": ":"")+pair(qLabels,o.value);
            decorate(quick,"q",qLabel);decorate(controls.get("q"),"q",qLabel);
            decorate(el("forecast-status"),"forecast_status",o=>pair(forecastLabels,o.value));
            decorate(el("uofForecastPresence"),"forecast_date_presence",o=>t(o.value));
            decorate(el("stageSelect"),"stage",o=>language==="en"?(stageLabels[o.value]||o.value):o.value);
            decorate(paymentMode,"payment",o=>pair(payLabels,o.value));
            decorate(expert,"expert",o=>expertNames.get(o.value)||t("expert_unknown")+" "+o.value);
            const expertResult=result?.facets?.expert;
            for(const option of expertMode.options){
                const mode=option.value;
                setText(option,withCount(t(mode==="my_orders"?"assigned_to_me":mode==="specific_expert"?"specific_expert":"all_experts"),
                    mode==="my_orders"?expertResult?.assigned_to_me_count:mode===""?expertResult?.all_count:undefined));
            }
            if(multiHost)for(const input of multiHost.querySelectorAll("[data-uof-multi]")){
                const span=input.parentElement.querySelector("span");
                if(span)setText(span,withCount(pair(forecastLabels,input.value),count("forecast_status",input.value)));
            }
            if(quickActions)for(const btn of quickActions.children){
                const key=btn.dataset.uofQuick;
                root.PortalSavedFilters.quickLabel(btn,pair(qLabels,key),count("q",key),locale);
            }
            const paymentActions=el("uofPaymentFacetActions");
            if(paymentActions){
                paymentActions.hidden=!panel.hidden;
                const applied=state.snapshot().applied;
                for(const btn of paymentActions.querySelectorAll("[data-uof-payment-facet]")){
                    const mode=btn.dataset.uofPaymentFacet;
                    root.PortalSavedFilters.quickLabel(btn,pair(payLabels,mode),count("payment",mode),locale);
                    btn.disabled=!ready;btn.setAttribute("aria-pressed",String(applied.payment_filter===mode));
                }
            }
            const info=el("uofFacetStatus"),retry=el("uofFacetRetry"),refresh=el("uofFacetRefresh"),stamp=el("uofFacetTimestamp");
            if(info){
                let message=facetView.phase==="loading"?t("facet_loading"):
                    facetView.phase==="error"?t("facet_error"):
                    facetView.phase==="ready"?t(facetPreview?"facet_preview":"facet_ready")+" — "+t("facet_hint"):
                    facetUnavailable?t("facet_error"):"";
                if(expertResult?.has_more)message+=" "+t("facet_more");
                if(expertResult?.selected_unavailable)message+=" "+t("facet_unavailable");
                setText(info,message);
                info.classList.toggle("uof-error-text",facetView.phase==="error");
            }
            if(retry)retry.hidden=facetView.phase!=="error";
            if(refresh)refresh.hidden=facetView.phase!=="ready";
            if(stamp){
                stamp.hidden=facetView.phase!=="ready"||!Number.isFinite(facetView.receivedAt);
                setText(stamp,stamp.hidden?"":t("facet_received")+": "+
                    new Date(facetView.receivedAt).toLocaleTimeString(locale,{hour:"2-digit",minute:"2-digit",second:"2-digit"}));
            }
            compactSelects?.refresh();
        }
        function quickCommit(group,patch){
            const snapshot=state.snapshot();
            const subset=values=>Object.fromEntries(groups[group].filter(k=>own(values,k)).map(k=>[k,values[k]]));
            if(JSON.stringify(subset(snapshot.draft))!==JSON.stringify(subset(snapshot.applied))&&
                !root.confirm(t("facet_dirty"))){sync(snapshot);return;}
            commitSubset(group,patch);
        }
        function ensureOption(select,value,label,temporary=false){
            if(!select||!value||[...select.options].some(o=>o.value===value))return;
            const option=document.createElement("option");option.value=value;option.textContent=label;
            if(temporary)option.dataset.uofTemporary="1";
            select.append(option);
        }
        function renderExperts(draft){
            const specific=draft.filter_type==="specific_expert";
            el("uofExpertFields").hidden=!specific;
            expertMode.value=draft.filter_type||"";
            if(!specific)expertSearch.value="";
            const rows=[...expertNames].map(([value,label])=>({value,label}));
            const result=searchable.renderSearchableSelect(expert,rows,expertSearch.value,draft.filter_value||"",{
                placeholder:t("select_expert"),missing:id=>t("expert_unknown")+" "+id
            });
            expertSearch.disabled=loadingExperts||!loadedExperts||!result.total;
            expert.disabled=loadingExperts||(!loadedExperts&&!draft.filter_value)||(!result.total&&!draft.filter_value);
            el("uofExpertRetry").hidden=!expertFailed;
            el("uofExpertStatus").textContent=loadingExperts?t("expert_loading"):
                expertFailed?t("experts_failed"):!loadedExperts?"":!result.total?t("no_experts"):
                !result.matchCount?t("no_matches"):result.matchCount.toLocaleString(language==="fa"?"fa-IR":"en-US")+" "+t("expert_count");
            el("uofExpertStatus").classList.toggle("uof-error-text",expertFailed);
            el("uofExpertFields").setAttribute("aria-busy",String(loadingExperts));
            compactSelects?.refresh();
        }
        let hadMultiSelection=false;
        function renderMulti(draft){
            if(!multiHost||!multiField)return;
            const selected=draft.forecast_statuses||[];
            const query=multiSearch.value;
            const rows=multiField.choices.map(value=>({value,label:pair(forecastLabels,value)}));
            const matches=searchable.searchOptions(rows,query,"").visible;
            // Keep selected options visible even when the search does not match.
            const visible=rows.filter(row=>selected.includes(row.value)||matches.some(m=>m.value===row.value));
            const focused=document.activeElement?.dataset?.uofMulti;
            multiHost.replaceChildren();
            for(const row of visible){
                const label=document.createElement("label");label.className="uof-choice";
                const input=document.createElement("input");input.type="checkbox";input.value=row.value;input.dataset.uofMulti=row.value;input.checked=selected.includes(row.value);
                const span=document.createElement("span");span.textContent=row.label;label.append(input,span);multiHost.append(label);
                if(focused===row.value)input.focus();
            }
            if(!visible.length){const empty=document.createElement("span");empty.textContent=t("no_matches_options");multiHost.append(empty);}
            if(selected.length&&!hadMultiSelection)el("uofForecastMulti").open=true;
            hadMultiSelection=!!selected.length;
            el("uofForecastClear").disabled=!selected.length;
        }
        function renderQuick(applied){
            if(!quickActions)return;
            const choices=(schema.quickChoices||[]).filter(key=>["all","active","my_orders","is_force_order","cancel_request","has_error","has_customer_prepaid"].includes(key));
            if(!quickActions.children.length){
                for(const key of choices){const btn=document.createElement("button");btn.type="button";btn.className="uof-secondary";btn.dataset.uofQuick=key;quickActions.append(btn);}
            }
            for(const btn of quickActions.children){
                const key=btn.dataset.uofQuick;
                root.PortalSavedFilters.quickLabel(btn,pair(qLabels,key),undefined,language);
                btn.disabled=!ready;btn.setAttribute("aria-pressed",String((applied.q||"all")===key));
            }
        }
        function status(key){
            errorKey=key||"";
            el("uofStatus").textContent=errorKey?t(errorKey):(initialWarning?t("bad_url"):"");
            el("uofRetry").hidden=!failed;
        }
        function countResult(){
            el("uofResult").textContent=pending?t("loading"):lastCount===null?(!ready&&!failed?t("table_waiting"):"—"):
                lastCount===0?t("empty_results"):lastCount.toLocaleString(language==="fa"?"fa-IR":"en-US")+" "+t("results");
            host.setAttribute("aria-busy",String(pending));
        }
        function errors(values={}){
            const first=Object.values(values)[0];
            el("uofPanelError").textContent=first?t(labels[language][first]?first:"invalid"):"";
            controls.forEach((input,key)=>{if(own(values,key))input.setAttribute("aria-invalid","true");else input.removeAttribute("aria-invalid");});
            if(multiHost){if(own(values,"forecast_statuses"))multiHost.setAttribute("aria-invalid","true");else multiHost.removeAttribute("aria-invalid");}
            // Expert mode is a regular data-uof-field, handled above.
            if(paymentPanel){
                [["payment_filter","uofPaymentMode"],["payment_start","tradePaymentStart"],["payment_start","tradePaymentStartJalali"],["payment_end","tradePaymentEnd"],["payment_end","tradePaymentEndJalali"]].forEach(([key,id])=>{
                    if(own(values,key))el(id).setAttribute("aria-invalid","true");else el(id).removeAttribute("aria-invalid");
                });
            }
        }
        function updateLabels(){
            host.dir=language==="fa"?"rtl":"ltr";
            host.querySelectorAll("[data-uof-text]").forEach(node=>{node.textContent=t(node.dataset.uofText);});
            el("uofToggleText").textContent=t(panel.hidden?"show_filters":"hide_filters");
            el("uofChips").setAttribute("aria-label",t("applied"));
            el("uofQuickActions")?.setAttribute("aria-label",t("quick"));
            el("uofPaymentFacetActions")?.setAttribute("aria-label",t("facet_payment"));
            expertSearch.placeholder=t("search_placeholder");
            const forecast=el("forecast-status");
            if(forecast){
                const translations={
                    forecast_status_label:["وضعیت پیش‌بینی","Forecast status"],
                    forecast_all:["همه وضعیت‌ها","All statuses"],
                    forecast_from:["از تاریخ میلادی","From (Gregorian)"],
                    forecast_to:["تا تاریخ میلادی","To (Gregorian)"]
                };
                // Forecast labels are owned by this controller, not the
                // asynchronous global translation JSON handler.
                host.querySelectorAll("[data-uof-text]").forEach(node=>{
                    const key=node.dataset.uofText;if(translations[key])node.textContent=pair(translations,key);
                });
                [...forecast.options].filter(o=>o.value).forEach(o=>{o.textContent=pair(forecastLabels,o.value);});
            }
            [quick,controls.get("q")].filter(Boolean).forEach(select=>{
                [...select.options].filter(o=>o.value).forEach(o=>{o.textContent=(o.dataset.uofTemporary?t("legacy")+": ":"")+pair(qLabels,o.value);});
            });
            [...el("stageSelect").options].filter(o=>o.value).forEach(o=>{o.textContent=language==="en"?(stageLabels[o.value]||o.value):o.value;});
            [["forecast-from","date_from"],["forecast-to","date_to"]].forEach(([id,key])=>{
                el(id)?.setAttribute("aria-label",t(key));
                el(id+"Jalali")?.setAttribute("aria-label",t(key)+(language==="fa"?" (شمسی)":" (Jalali)"));
            });
            host.querySelectorAll(".uof-calendar-choice[role=group]").forEach(node=>node.setAttribute("aria-label",t("calendar_type")));
            host.querySelectorAll("[data-payment-calendar]").forEach(btn=>{btn.textContent=language==="en"?(btn.dataset.paymentCalendar==="jalali"?"Jalali":"Gregorian"):(btn.dataset.paymentCalendar==="jalali"?"شمسی":"میلادی");});
            if(paymentPanel){
                paymentPanel.dir=host.dir;
                [...paymentMode.options].filter(o=>o.value).forEach(o=>{o.textContent=pair(payLabels,o.value);});
                paymentPanel.querySelectorAll("[data-payment-calendar]").forEach(btn=>{btn.textContent=language==="en"?(btn.dataset.paymentCalendar==="jalali"?"Jalali":"Gregorian"):(btn.dataset.paymentCalendar==="jalali"?"شمسی":"میلادی");});
                [["tradePaymentStart","date_from"],["tradePaymentEnd","date_to"]].forEach(([id,key])=>{
                    el(id).setAttribute("aria-label",t(key));
                    el(id+"Jalali").setAttribute("aria-label",t(key)+(language==="fa"?" (شمسی)":" (Jalali)"));
                });
            }
            status(errorKey);countResult();
        }
        function dateDisplay(value){
            if(!value)return "";
            // Payment calendar keeps its existing dual-date display; chip wire values remain ISO.
            const formatted=calendar&&calendar.mode()==="jalali"?TradePaymentCalendar.format(value):"";
            return formatted||value;
        }
        function renderChips(applied){
            const container=el("uofChips");container.replaceChildren();
            const chips=[];
            if(applied.q&&applied.q!=="all")chips.push(["q",t("order_status")+": "+pair(qLabels,applied.q)]);
            if(applied.filter_type){
                const name=applied.filter_type==="my_orders"?t("assigned_to_me"):(expertNames.get(applied.filter_value)||applied.filter_value||t("specific_expert"));
                chips.push(["expert",t("expert")+": "+name+(applied.filter_stage?" | "+(language==="en"?(stageLabels[applied.filter_stage]||applied.filter_stage):applied.filter_stage):"")]);
            }
            if(applied.forecast_status||(applied.forecast_statuses||[]).length||applied.forecast_date_presence||applied.forecast_from||applied.forecast_to)
                chips.push(["forecast",t("forecast")+": "+[applied.forecast_status&&pair(forecastLabels,applied.forecast_status),...(applied.forecast_statuses||[]).map(v=>pair(forecastLabels,v)),applied.forecast_date_presence&&t(applied.forecast_date_presence),dateDisplay(applied.forecast_from),dateDisplay(applied.forecast_to)].filter(Boolean).join(" | ")]);
            if(applied.payment_filter)
                chips.push(["payment",t("payment")+": "+[pair(payLabels,applied.payment_filter),dateDisplay(applied.payment_start),dateDisplay(applied.payment_end)].filter(Boolean).join(" | ")]);
            const nativeChips=nativeFilters?.chips(language)||[];
            chips.forEach(([group,label])=>{
                const btn=document.createElement("button");btn.type="button";btn.className="uof-chip";btn.dataset.uofRemove=group;
                const text=document.createElement("span");text.textContent=label;
                const cross=document.createElement("span");cross.className="uof-chip-x";cross.textContent="×";cross.setAttribute("aria-hidden","true");
                btn.append(text,cross);btn.setAttribute("aria-label",t("remove")+" "+label);container.append(btn);
            });
            for(const chip of nativeChips){
                const btn=document.createElement("button");btn.type="button";btn.className="uof-chip uof-native-chip";
                btn.dataset.uofNativeRemove=chip.kind;btn.dataset.uofNativeName=chip.name;
                const text=document.createElement("span");text.textContent=chip.label+": "+chip.value;
                const cross=document.createElement("span");cross.className="uof-chip-x";cross.textContent="×";cross.setAttribute("aria-hidden","true");
                btn.append(text,cross);btn.setAttribute("aria-label",t("remove")+" "+text.textContent);
                btn.disabled=!ready;container.append(btn);
            }
            const total=chips.length+nativeChips.length;
            if(!total){const empty=document.createElement("small");empty.className="text-muted";empty.textContent=t("no_filters");container.append(empty);}
            el("uofCount").textContent=String(total);
            el("uofClear").disabled=!ready||(!Object.keys(applied).length&&!nativeChips.length);
        }
        function renderPayment(draft,applied){
            if(!paymentPanel)return;
            const mode=draft.payment_filter||"";
            el("tradePaymentDateControls").classList.toggle("d-none",!dated(mode));
            el("tradePaymentStartWrap").classList.toggle("d-none",mode!=="date_range");
            el("tradePaymentEndWrap").classList.toggle("d-none",!dated(mode));
            const start=el("tradePaymentStart"),end=el("tradePaymentEnd");
            if(start.value!==(draft.payment_start||""))start.value=draft.payment_start||"";
            if(end.value!==(draft.payment_end||""))end.value=draft.payment_end||"";
            if(el("uofPaymentPresetWrap"))el("uofPaymentPresetWrap").hidden=mode!=="date_range";
            paymentMode.value=mode;
            paymentMode.disabled=false;
            const hints={
                scheduled:["حداقل یک ردیف با تاریخ آینده، با هر وضعیت پرداخت.","At least one future-dated payment, any payment status."],
                overdue:["حداقل یک ردیف پرداخت‌نشده قبل از امروز.","At least one unpaid payment before today."],
                today:["حداقل یک ردیف با سررسید امروز، با هر وضعیت پرداخت.","At least one payment due today, any payment status."],
                due_until:["سررسیدهای پرداخت‌نشده تا تاریخ انتخابی، شامل خود تاریخ.","Unpaid payments through the selected date, inclusive."],
                date_range:["سررسید بین دو تاریخ، شامل ابتدا و انتها، با هر وضعیت پرداخت.","Payments within the inclusive date range, any payment status."]
            };
            el("tradePaymentFilterHelp").textContent=mode?pair(hints,mode):"";
            if(calendar)calendar.sync();
        }
        function sync(snapshot){
            const {draft,applied,dirty}=snapshot;
            controls.forEach((input,key)=>{
                const value=draft[key]||"";
                if(key==="q"){
                    [...input.options].filter(o=>o.dataset.uofTemporary&&o.value!==value).forEach(o=>o.remove());
                    ensureOption(input,value,t("legacy")+": "+pair(qLabels,value),true);
                }
                if(key==="filter_value")return; // populated by the shared searchable select below
                if(key==="filter_stage")ensureOption(input,value,language==="en"?(stageLabels[value]||value):value,true);
                if(input.value!==value)input.value=value;
            });
            if(quick){
                [...quick.options].filter(o=>o.dataset.uofTemporary&&o.value!==applied.q).forEach(o=>o.remove());
                ensureOption(quick,applied.q,t("legacy")+": "+pair(qLabels,applied.q),true);
                quick.value=applied.q||"";
                quick.disabled=!ready;
            }
            renderExperts(draft);
            renderMulti(draft);renderQuick(applied);
            if(el("uofForecastDates"))el("uofForecastDates").hidden=draft.forecast_date_presence==="no_date";
            if(calendar)calendar.sync();
            el("uofDirty").hidden=!dirty;
            el("uofApply").disabled=!ready||!dirty;
            el("uofDiscard").disabled=!dirty;
            // Editing and disclosure do not depend on a successful first table draw.
            openButton.disabled=false;
            renderPayment(draft,applied);
            renderChips(applied);
            refreshFacets();
            if(!facetController)renderFacetCounts();
        }
        function loadExperts(){
            if(loadedExperts||loadingExperts)return;
            loadingExperts=true;expertFailed=false;renderExperts(state.snapshot().draft);
            return fetch(host.dataset.expertsUrl,{credentials:"same-origin",headers:{"X-Requested-With":"XMLHttpRequest"}})
                .then(response=>{if(!response.ok)throw Error("HTTP");return response.json();})
                .then(rows=>{
                    if(!Array.isArray(rows))throw Error("Invalid experts");
                    expertNames.clear();
                    for(const row of rows){
                        if(!row)continue;
                        const id=String(row.id);
                        if(validId(id)&&typeof row.username==="string"&&row.username.trim())expertNames.set(id,row.username);
                    }
                    loadedExperts=true;
                }).catch(()=>{expertFailed=true;})
                .finally(()=>{loadingExperts=false;sync(state.snapshot());});
        }
        function chooseExpertMode(mode){
            if(!["","my_orders","specific_expert"].includes(mode))return;
            errors();
            if(state.snapshot().draft.filter_type!==mode)expertSearch.value="";
            state.setDraft("filter_type",mode);
            if(mode!=="specific_expert"){
                state.setDraft("filter_value","");state.setDraft("filter_stage","");
            }else loadExperts();
        }
        function onFilterVisibility(show){
            compactSelects?.close();
            if(!show&&calendar)calendar.close();
            el("uofToggleText").textContent=t(show?"hide_filters":"show_filters");
            // One visible status selector at a time: quick when collapsed, draft when expanded.
            if(quick)el("uofQuickWrap").hidden=show;
            if(quickActions)quickActions.hidden=show;
             if(show&&state.snapshot().draft.filter_type==="specific_expert")loadExperts();
            refreshFacets();
        }
        function showPanel(show,returnFocus=false){
            if(show)disclosure.set("filters",returnFocus);
            else if(disclosure.current()==="filters")disclosure.set(null,returnFocus);
        }
        function reload(){
            if(!ready)return;
            initialWarning=false;
            adapter.inject(extraData,state.snapshot().applied);
            table.DataTable().ajax.reload(null,true);
        }
        function commitSubset(group,patch){
            errors();
            const fields=groups[group].filter(k=>keys.has(k));
            const result=state.commitFields(fields,patch);
            if(result.changed)reload();
        }
        function edit(input){
            const key=input.dataset.uofField;if(!key||!keys.has(key))return;
            if(key==="filter_type"){chooseExpertMode(input.value);return;}
            errors();
            state.setDraft(key,input.value);
            if(key==="forecast_status"&&multiField&&input.value)state.setDraft("forecast_statuses",[]);
            if(key==="forecast_date_presence"&&input.value==="no_date"){
                if(calendar)calendar.close();
                state.setDraft("forecast_from","");state.setDraft("forecast_to","");
            }
         }
        function dateChanged(){
            const snapshot=state.snapshot();
            if(!paymentPanel)return;
            const mode=snapshot.draft.payment_filter;
            const start=el("tradePaymentStart").value,end=el("tradePaymentEnd").value;
            if(mode==="date_range"&&start!==(snapshot.draft.payment_start||""))state.setDraft("payment_start",start);
            if(dated(mode)&&end!==(snapshot.draft.payment_end||""))state.setDraft("payment_end",end);
            renderChips(state.snapshot().applied);
            errors();
        }
        function inject(data){
            // The library may have copied the first extraData object. Remove all
            // owned keys before applying the current authoritative state.
            allKeys.forEach(k=>{delete data[k];delete data[k+"[]"];});
            adapter.inject(data,state.snapshot().applied);data.uf_order_version="1";
            latestNative=JSON.parse(JSON.stringify(data));
            if(nativeFilters){
                nativeFilters.capture(latestNative);
                nativeFilters.sync(false,language);
                renderChips(state.snapshot().applied);
            }
            if(facetController&&acceptedNative){
                try{
                    if(facets.signature(facets.nativeSearch(data))!==facets.signature(acceptedNative)){
                        acceptedNative=null;facetController.clear();
                    }
                }catch(_){acceptedNative=null;facetController.clear();}
            }
        }
        function requestStarted(draw){
            latestDraw=draw;latestRequest=state.snapshot().applied;latestNative=null;latestPolicies=policiesFor(latestRequest);
            if(applyIntent&&applyIntent.signature!==JSON.stringify(latestRequest))applyIntent=null;
            if(saved)saved.pending();
            pending=true;failed=false;lastCount=null;status("");countResult();
        }
        function requestFailed(draw){
            if(draw!==latestDraw)return;
            pending=false;failed=true;lastCount=null;status("failed");countResult();
            acceptedFilters=null;acceptedNative=null;facetController?.clear();
        }
        function requestAccepted(draw,response){
            if(draw!==latestDraw)return;
            if(response.filter_errors||response.error||(response.payment_summary&&response.payment_summary.error)){
                pending=false;failed=true;lastCount=null;status("invalid");countResult();
                acceptedFilters=null;acceptedNative=null;facetController?.clear();
                if(response.filter_errors){showPanel(true);errors(response.filter_errors);}
                return;
            }
            pending=false;failed=false;
            const count=Number(response.recordsFiltered);
            lastCount=Number.isFinite(count)&&count>=0?count:null;
            status("");countResult();
            if(facetController){
                try{acceptedNative=facets.nativeSearch(latestNative);acceptedFilters=JSON.parse(JSON.stringify(latestRequest));}
                catch(_){acceptedNative=null;acceptedFilters=null;}
                refreshFacets();
            }
            if(saved&&latestNative){
                const start=Number(latestNative.start);
                if(lastCount!==null&&start>0&&start>=lastCount&&!correctedPage){
                    correctedPage=true;
                    if(ready){
                        const staleDraw=draw;
                        root.setTimeout(()=>{if(latestDraw===staleDraw)table.DataTable().page("first").draw("page");},0);
                    }else resetPageOnInit=true;
                    return;
                }
                if(start===0)correctedPage=false;
                saved.accepted(latestRequest,latestNative,latestPolicies);
            }
            if(applyIntent){
                if(lastCount!==null&&!state.snapshot().dirty)disclosure.finishApply(applyIntent.token);
                applyIntent=null;
            }
            try{
                const url=new URL(location.href);
                allKeys.forEach(k=>{url.searchParams.delete(k);url.searchParams.delete(k+"[]");});
                url.search=adapter.write(url.searchParams,latestRequest).toString();
                history.replaceState(saved?{...(history.state||{}),portalOrderFilters:true}:history.state,"",url);
            }catch(_){}
        }
        const bridge={inject,dateChanged,requestStarted,requestAccepted,requestFailed,calendarConfig};
        if(paymentPanel){
            TradeOrderExport.setup(table);
            calendar=TradePaymentFilters.setup(table,extraData,options,host.dataset.tableUrl,bridge).calendar;
            const popup=el("tradePaymentCalendarPopup");if(popup)popup.classList.add("uf-order-calendar");
            // The calendar remains attached to body, anchored to its date button.
            paymentMode.addEventListener("change",()=>{
                const mode=paymentMode.value;
                if(calendar)calendar.close();
                state.setDraft("payment_filter",mode);
                if(mode!=="date_range")state.setDraft("payment_start","");
                if(!dated(mode))state.setDraft("payment_end","");
                errors();
            });
        }else{
            if(calendarConfig){
                calendar=TradePaymentCalendar.setup(()=>{renderChips(state.snapshot().applied);},calendarConfig);
                const popup=el("tradePaymentCalendarPopup");if(popup)popup.classList.add("uf-order-calendar");
            }
            options.ajax=function(data,callback){
                const draw=Number(data.draw);
                requestStarted(draw);
                data.date_from=$(this).data("date_from");data.date_to=$(this).data("date_to");
                inject(data);
                return $.ajax({type:"POST",url:host.dataset.tableUrl,data,dataType:"json",cache:false,
                    headers:{"X-CSRFToken":host.querySelector('input[name="csrfmiddlewaretoken"]').value}})
                    .done(response=>{
                        if(draw!==latestDraw)return;
                        if(!response||Number(response.draw)!==draw||response.error){
                            requestFailed(draw);callback({draw,recordsTotal:0,recordsFiltered:0,data:[]});return;
                        }
                        callback(response);if(draw===latestDraw)requestAccepted(draw,response);
                    }).fail((_xhr,reason)=>{
                        if(draw!==latestDraw||reason==="abort")return;
                        requestFailed(draw);callback({draw,recordsTotal:0,recordsFiltered:0,data:[]});
                    });
            };
        }
        controls.forEach(input=>input.addEventListener("change",()=>edit(input)));
        if(multiHost&&multiField){
            multiHost.addEventListener("change",event=>{
                const input=event.target;
                if(!input.dataset.uofMulti||!multiField.choices.includes(input.value))return;
                const current=state.snapshot().draft.forecast_statuses||[];
                const next=input.checked?[...new Set([...current,input.value])]:current.filter(v=>v!==input.value);
                if(next.length)state.setDraft("forecast_status","");
                state.setDraft("forecast_statuses",next);errors();
            });
            multiSearch.addEventListener("input",()=>{renderMulti(state.snapshot().draft);renderFacetCounts();});
            el("uofForecastClear").addEventListener("click",()=>{state.setDraft("forecast_statuses",[]);multiSearch.value="";renderMulti(state.snapshot().draft);errors();});
        }
        function chooseRange(select,prefix){
            if(!select.value||!dateTools)return;
            if(prefix==="payment"&&state.snapshot().draft.payment_filter!=="date_range"){select.value="";return;}
            if(prefix==="forecast"&&state.snapshot().draft.forecast_date_presence==="no_date"){select.value="";return;}
            try{
                if(calendar)calendar.close();
                const mode=calendar?calendar.mode():"gregorian",preset=select.value;
                const [from,to]=dateTools.range(preset,dateTools.today(),mode,TradePaymentCalendar);
                const [a,b]=dateKeys[prefix];
                rememberPolicy(prefix,{[a]:from,[b]:to},{preset,calendar:mode});
                state.setDraft(a,from);state.setDraft(b,to);
                errors();
            }catch(_){errors({_: "invalid"});}
            select.value="";
        }
        for(const [id,prefix] of [["uofForecastPreset","forecast"],["uofPaymentPreset","payment"]]){
            const select=el(id);if(select)select.addEventListener("change",()=>chooseRange(select,prefix));
        }
        if(quickActions)quickActions.addEventListener("click",event=>{
            const btn=event.target.closest("[data-uof-quick]");
            if(btn&&(schema.quickChoices||[]).includes(btn.dataset.uofQuick)){
                const key=btn.dataset.uofQuick,current=state.snapshot().applied.q||"all";
                quickCommit("q",key===current&&key!=="all"?{}:{q:key});
            }
        });
        const paymentActions=el("uofPaymentFacetActions");
        if(paymentActions)paymentActions.addEventListener("click",event=>{
            const btn=event.target.closest("[data-uof-payment-facet]");
            if(!btn||!["scheduled","overdue","today"].includes(btn.dataset.uofPaymentFacet))return;
            const mode=btn.dataset.uofPaymentFacet;
            quickCommit("payment",state.snapshot().applied.payment_filter===mode?{}:{payment_filter:mode});
        });
        el("uofFacetRetry")?.addEventListener("click",()=>facetController?.retry());
        el("uofFacetRefresh")?.addEventListener("click",()=>facetController?.refresh());
        disclosure=root.PortalSavedFilters.mountDisclosure(host,openButton,panel,onFilterVisibility);
         expertSearch.addEventListener("input",()=>{renderExperts(state.snapshot().draft);refreshFacets();renderFacetCounts();});
         if(quick)quick.addEventListener("change",()=>quickCommit("q",quick.value?{q:quick.value}:{}));
        el("uofChips").addEventListener("click",event=>{
            const nativeButton=event.target.closest("[data-uof-native-remove]");
            if(nativeButton&&ready&&nativeFilters){
                if(nativeFilters.remove(nativeButton.dataset.uofNativeRemove,nativeButton.dataset.uofNativeName)){
                    reload();nativeFilters.sync(true,language);openButton.focus();
                }
                return;
            }
            const button=event.target.closest("[data-uof-remove]");
            if(button&&groups[button.dataset.uofRemove]){commitSubset(button.dataset.uofRemove,{});openButton.focus();}
        });
        el("uofClear").addEventListener("click",()=>{
            if(!ready)return;
            if(state.snapshot().dirty&&!root.confirm(t("clear_all_confirm")))return;
            errors();expertSearch.value="";if(multiSearch)multiSearch.value="";
            state.clearDraft();const businessChanged=state.apply().changed;
            const nativeChanged=nativeFilters?.clearAll()||false;
            if(businessChanged||nativeChanged){reload();nativeFilters?.sync(true,language);}
        });
        el("uofReset").addEventListener("click",()=>{expertSearch.value="";if(multiSearch)multiSearch.value="";state.clearDraft();errors();});
        el("uofDiscard").addEventListener("click",()=>{expertSearch.value="";if(multiSearch)multiSearch.value="";state.discard();errors();});
        el("uofExpertRetry").addEventListener("click",loadExperts);
        el("uofRetry").addEventListener("click",reload);
        el("uofApply").addEventListener("click",()=>{
            const draft=state.snapshot().draft,invalid=validateDraft(draft);
            for(const [key,input] of controls)if(input.type==="date"&&!input.checkValidity())invalid[key]="invalid";
            if(paymentPanel){
                if(draft.payment_filter==="date_range"&&!el("tradePaymentStart").checkValidity())invalid.payment_start="invalid";
                if(dated(draft.payment_filter)&&!el("tradePaymentEnd").checkValidity())invalid.payment_end="invalid";
            }
            if(Object.keys(invalid).length){
                errors(invalid);
                const first=Object.keys(invalid)[0],input=controls.get(first);
                if(input&&!input.disabled){if(compactSelects)compactSelects.focus(input);else input.focus();}
                return;
            }
            try{
                const result=state.apply();errors();
                if(result.changed){
                    applyIntent={signature:JSON.stringify(result.applied),token:disclosure.applyToken()};
                    reload();
                }else showPanel(false,true);
            }catch(error){errors(error.errors||{_:"invalid"});}
        });
         document.addEventListener("dason:language-changed",event=>{
            language=String(event.detail?.language||"fa").startsWith("fa")?"fa":"en";
            compactSelects?.close();calendar?.close();
            updateLabels();sync(state.snapshot());nativeFilters?.sync(false,language);
        });
        if(saved)saved.connect({
            dirty:()=>state.snapshot().dirty,
            restore(definition){
                if(!ready)throw Error("failed");
                api.createState(schema,definition.filters);
                if(Object.keys(validateDraft(definition.filters)).length)throw Error("invalid_filters");
                const dt=root.PortalSavedFilters.applyNative(table,definition.native);
                relativeCandidates.forecast.clear();relativeCandidates.payment.clear();
                for(const [group,policy] of Object.entries(definition.relative||{}))rememberPolicy(group,definition.filters,policy);
                state.restore(definition.filters);errors();showPanel(false);
                if(definition.filters.filter_type==="specific_expert")loadExperts();
                dt.draw(); // one draw, page reset when applying a saved view
                nativeFilters?.sync(true,language);
            }
        });
        table.one("init.dt",()=>{
            ready=true;sync(state.snapshot());nativeFilters?.sync(true,language);countResult();if(saved)saved.initialized();
            if(resetPageOnInit){resetPageOnInit=false;table.DataTable().page("first").draw("page");}
        });
        compactSelects=root.PortalOrderCompactSelects?.mount(host)||null;
        state.subscribe(sync);updateLabels();sync(state.snapshot());onFilterVisibility(false);
        if(state.snapshot().applied.filter_type==="specific_expert")loadExperts();
        return {extraData};
    }
    root.PortalOrderFilters=Object.freeze({mount,validateDraft});
})(window);
