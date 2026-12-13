(async function(){
    "use strict";
    const el=id=>document.getElementById(id), output=el("results"), rows=[];
    let passed=0,failed=0,apiCalls=0,draw=0,reloads=0,failExpert=true,accepted=null;
    const pending=[], requests=[], options={}, table=$("#fixture-table");
    let restoredNative={search:"sample",order:[],length:10,start:0,columns:{}},savedAccepted=null,savedHandle=null;
    const saved={initial:null,connect(handle){savedHandle=handle;},initialized(){},pending(){savedAccepted=null;},accepted(filters,data,relative){savedAccepted={filters:JSON.parse(JSON.stringify(filters)),native:PortalSavedFilters.captureNative(data),relative};}};
    const names=[{id:7,username:"علی رضایی"},{id:8,username:"Sara"},{id:9,username:"<img src=x onerror=alert(1)>"}];
    const assert=(condition,message="assertion failed")=>{if(!condition)throw Error(message);};
    async function test(name,fn){try{await fn();rows.push("PASS "+name);passed++;}catch(e){rows.push("FAIL "+name+": "+e.message);failed++;}output.textContent=rows.join("\n");}
    const flush=()=>new Promise(resolve=>setTimeout(resolve,0));
    const change=(id,value)=>{const n=el(id);n.value=value;n.dispatchEvent(new Event("change",{bubbles:true}));};
    const input=(id,value)=>{const n=el(id);n.value=value;n.dispatchEvent(new Event("input",{bubbles:true}));};
    const chooseCompact=(id,value)=>{
        const select=el(id),trigger=el(id+"-compact"),list=el(id+"-options");
        assert(trigger&&!trigger.disabled,"Missing or disabled compact select "+id);
        if(list.hidden)trigger.click();
        const index=[...select.options].findIndex(o=>o.value===value);
        assert(index>=0,"Missing option "+value);
        list.querySelector('[data-option-index="'+index+'"]').click();
    };
    const selectMode=mode=>chooseCompact("uofExpertMode",mode);
    const open=()=>{if(el("uofPanel").hidden)el("uofOpen").click();};
    const close=()=>{if(!el("uofPanel").hidden)el("uofOpen").click();};
    const payload=()=>requests[requests.length-1];
    const facetCalls=[],heldFacets=[];
    let holdFacet=false,failFacet=false;
    const facetWait=()=>new Promise(resolve=>setTimeout(resolve,450));
    const fixtureFacetResponse=p=>{
        const option=(value,count)=>({value,count});
        const data={
            q:{options:[option("all",20),option("active",4),option("is_force_order",0)],deferred:["gio_complete"]},
            payment:{options:[option("scheduled",3),option("overdue",0),option("today",2)]},
            expert:{options:[option("7",3),option("8",0)],all_count:3,assigned_to_me_count:2},
            stage:{options:[option("تایید بازرگانی",2)]},
            forecast_status:{options:[option("estimated",p.filters.forecast_status==="missing"?9:7),option("missing",0)]},
            forecast_date_presence:{options:[option("has_date",3),option("no_date",0)]}
        };
        return {ok:true,json:async()=>({version:1,page:"order_list",matched_count:2,
            facets:Object.fromEntries(p.groups.map(g=>[g,data[g]]))})};
    };
    window.fetch=async (url,options)=>{
        if(url==="/stub/facets/"){
            const p=JSON.parse(options.body);facetCalls.push(p);
            assert(options.method==="POST"&&options.headers["X-CSRFToken"]==="stub-token");
            if(failFacet){failFacet=false;return {ok:false};}
            if(holdFacet){holdFacet=false;return new Promise(resolve=>heldFacets.push(()=>resolve(fixtureFacetResponse(p))));}
            return fixtureFacetResponse(p);
        }
        if(url!=="/stub/experts/")throw Error("Unexpected fetch "+url);
        apiCalls++;
        if(failExpert){failExpert=false;return {ok:false};}
        return {ok:true,json:async()=>names};
    };
    $.ajax=spec=>{
        const d=$.Deferred(), data=JSON.parse(JSON.stringify(spec.data));
        requests.push(data);pending.push({data,d});return d.promise();
    };
    const summary=()=>({order_count:2,as_of:"2026-12-06",filter_label:"2026-12-06",totals:{paid:[],overdue:[],today:[],scheduled:[],undated:[]}});
    const respond=(item=pending.shift(),extra={})=>{
        assert(item,"No pending request");
        item.d.resolve({draw:item.data.draw,recordsTotal:20,recordsFiltered:2,data:[],payment_summary:summary(),...extra});
    };
    const dtColumns=[
        {sName:"order_number",bSearchable:true,bSortable:true,nTh:el("fixture-order-heading")},
        {sName:"pk",bSearchable:true,bSortable:true,bVisible:false},
        {sName:"order_title",bSearchable:true,bSortable:false,nTh:el("fixture-title-heading")},
        {sName:"work_day",bSearchable:false,bSortable:false,nTh:el("fixture-work-heading")}
    ];
    function request(reset=true){
        const cols=dtColumns.map(c=>({name:c.sName,searchable:c.bSearchable,orderable:c.bSortable,search:{value:restoredNative.columns[c.sName]||""}}));
        options.ajax.call(table[0],{draw:++draw,start:reset?0:20,length:restoredNative.length,search:{value:restoredNative.search},order:restoredNative.order.map(([name,dir])=>({column:dtColumns.findIndex(c=>c.sName===name),dir})),columns:cols},()=>{},{});
    }
    const dt={
        ajax:{reload:(_cb,reset)=>{assert(reset===true,"Apply must reset page");reloads++;request(reset);}},
        settings:()=>[{aoColumns:dtColumns}],
        search(value){if(value===undefined)return restoredNative.search;restoredNative.search=value;return dt;},
        column(index){const name=dtColumns[index].sName;return {search(value){if(value===undefined)return restoredNative.columns[name]||"";restoredNative.columns[name]=value;return this;}};},
        columns(){return {every(fn){dtColumns.forEach((_c,index)=>fn.call(dt.column(index),index));}};},
        order(order){restoredNative.order=order.map(([i,dir])=>[dtColumns[i].sName,dir]);return dt;},
        page:{len(value){restoredNative.length=value;return dt;}},
        draw(){reloads++;request();return dt;}
    };
    table.DataTable=()=>dt;
    // Simulate the unchanged native library handler (v4.4.5: data-index,
    // column.search(value).draw()). No new filtering logic in the fixture.
    for(const input of table[0].querySelectorAll(".datatable-column-filter-row input[data-index]")){
        input.addEventListener("change",()=>{const c=dt.column(Number(input.dataset.index));if(c.search()!==input.value){c.search(input.value);dt.draw();}});
    }
    el("fixture-global").addEventListener("change",()=>{if(dt.search()!==el("fixture-global").value){dt.search(el("fixture-global").value);dt.draw();}});
    table.on("tradeExportPending",()=>{accepted=null;});
    table.on("tradeExportReady",(_event,data,total)=>{accepted={data,total};});
    try{localStorage.setItem("Dason-language","fa");localStorage.setItem("tradePaymentCalendar","gregorian");}catch(_){}
    try{
        const initialDeepLink=new URLSearchParams(location.search).get("filter_type")==="specific_expert";
        const pilot=PortalOrderFilters.mount(el("unifiedOrderFilters"),table,options,saved);
        await test("inline panel can be opened even before table initialization",()=>{
            assert(el("uofPanel").hidden);open();assert(!el("uofPanel").hidden&&el("uofApply").disabled);
            assert(document.body.style.overflow!=="hidden");close();
        });
        request();respond();table.trigger("init.dt");
        if(initialDeepLink){
            await flush();await test("valid expert deep link keeps selected ID and stage",()=>{
                open();assert(!el("uofExpertFields").hidden);
                assert(el("expertSelect").value===new URLSearchParams(location.search).get("filter_value"));
                assert(pilot.extraData.filter_type==="specific_expert");
            });
            output.textContent=rows.join("\n")+"\n"+passed+" passed, "+failed+" failed (deep-link mode; stub transport).";return;
        }
        await test("integrated expert mode, API failure and retry without collapsing",async()=>{
            const before=reloads;
            assert(!el("uofExpertShortcut")&&!el("filterType"));
            open();assert(el("uofPanel").contains(el("uofExpertMode")));
            selectMode("specific_expert");
            assert(!el("uofPanel").hidden&&!el("uofExpertFields").hidden);
            assert(el("uofExpertMode").value==="specific_expert");
            await flush();assert(apiCalls===1&&!el("uofExpertRetry").hidden);
            el("uofExpertRetry").click();await flush();
            assert(apiCalls===2&&el("uofExpertRetry").hidden&&!el("expertSelect").disabled);
            assert(reloads===before,"Expert lookup must not reload the table");
        });
        await test("native expert search, safe option text, and selected value retention",()=>{
            input("uofExpertSearch","علي");assert([...el("expertSelect").options].some(o=>o.value==="7"));
            assert(![...el("expertSelect").options].some(o=>o.value==="8"));
            chooseCompact("expertSelect","7");assert(!el("uofPanel").hidden);input("uofExpertSearch","Sara");
            assert(el("expertSelect").value==="7"&&[...el("expertSelect").options].some(o=>o.value==="8"));
            input("uofExpertSearch","");assert(!el("expertSelect").querySelector("img"));
            assert([...el("expertSelect").options].some(o=>o.value==="9"&&o.textContent.startsWith("<img")));
        });
        await test("optional stage, collapse/reopen, validation without a draw",()=>{
            change("stageSelect","تایید بازرگانی");const before=reloads;
            close();open();assert(el("expertSelect").value==="7"&&el("stageSelect").value==="تایید بازرگانی");
            change("expertSelect","");el("uofApply").click();assert(reloads===before&&!el("uofPanel").hidden);
            assert(el("expertSelect").getAttribute("aria-invalid")==="true");
            assert(el("expertSelect-compact").getAttribute("aria-invalid")==="true");
            chooseCompact("expertSelect","7");
        });
        await test("combined status/expert/stage/forecast/payment sends one applied request",()=>{
            change("uofMode","active");change("forecast-status","missing");
            change("uofPaymentMode","date_range");change("tradePaymentStart","2026-12-01");change("tradePaymentEnd","2026-12-06");
            const before=reloads;el("uofApply").click();assert(reloads===before+1&&!el("uofPanel").hidden);
            const p=payload();assert(p.filter_type==="specific_expert"&&p.filter_value==="7"&&p.filter_stage==="تایید بازرگانی");
            assert(p.q==="active"&&p.forecast_status==="missing"&&p.payment_filter==="date_range"&&p.payment_start==="2026-12-01"&&p.payment_end==="2026-12-06");
            assert(p.search.value==="sample"&&p.start===0&&p.uf_order_version==="1"&&accepted===null);
            respond();assert(accepted&&accepted.data.filter_value==="7"&&accepted.total===2);
            assert(el("uofPanel").hidden&&el("uofChips").textContent.includes("علی رضایی"));
        });
        await test("quick preset preserves unapplied expert edits; discard restores applied",()=>{
            open();selectMode("my_orders");assert(el("uofExpertFields").hidden);
            close();change("uofQuick","all");assert(payload().q==="all"&&payload().filter_value==="7");respond();
            open();assert(el("uofExpertMode").value==="my_orders");
            el("uofDiscard").click();assert(el("expertSelect").value==="7"&&!el("uofExpertFields").hidden);
            assert(apiCalls===2,"Expert list must be cached");
        });
        await test("group chip removes expert and stage only; unrelated draft stays pending",()=>{
            change("forecast-status","actual");close();
            el("uofChips").querySelector('[data-uof-remove="expert"]').click();
            assert(!("filter_type" in payload())&&!("filter_value" in payload())&&!("filter_stage" in payload()));
            assert(payload().forecast_status==="missing");respond();open();assert(el("forecast-status").value==="actual");
            el("uofDiscard").click();
        });
        await test("payment calendar and dependency changes, no premature reload",()=>{
            const before=reloads;
            change("uofPaymentMode","due_until");assert(el("tradePaymentStartWrap").classList.contains("d-none"));
            document.querySelector('[data-payment-calendar="jalali"]').click();
            el("tradePaymentEndJalali").click();assert(!el("tradePaymentCalendarPopup").hidden);
            el("tradePaymentCalendarPopup").querySelector(".tp-day").click();
            assert(/^\d{4}-\d{2}-\d{2}$/.test(el("tradePaymentEnd").value));
            change("uofPaymentMode","overdue");assert(el("tradePaymentDateControls").classList.contains("d-none")&&el("tradePaymentEnd").value==="");
            assert(reloads===before);el("uofApply").click();assert(payload().payment_filter==="overdue"&&!("payment_end" in payload()));respond();
        });
        await test("network failure, retry and accepted export snapshot",()=>{
            open();change("forecast-status","actual");el("uofApply").click();
            const p=pending.shift();p.d.reject({},"error");
            assert(!el("uofRetry").hidden&&accepted===null&&!el("uofPanel").hidden);el("uofRetry").click();
            assert(payload().forecast_status==="actual");respond();assert(el("uofRetry").hidden&&accepted.data.forecast_status==="actual");
        });
        await test("stale response cannot replace newer accepted export snapshot",()=>{
            change("uofQuick","active");change("uofQuick","all");
            const old=pending.shift(),latest=pending.shift();respond(latest);respond(old);
            assert(accepted.data.draw===latest.data.draw&&accepted.data.q==="all");
        });
        await test("language direction, dark theme and clear draft/all",()=>{
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"en"}}));
            assert(el("unifiedOrderFilters").dir==="ltr"&&el("uofExpertSearch").placeholder==="Expert name or ID");
            assert([...el("forecast-status").options].find(o=>o.value==="missing").textContent==="No forecast");
            document.body.dataset.layoutMode="dark";
            assert(parseFloat(getComputedStyle(el("uofOpen")).fontSize)>=14&&el("uofOpen").getBoundingClientRect().height>=40);
            open();const before=reloads;el("uofReset").click();assert(reloads===before);el("uofDiscard").click();
            close();el("uofClear").click();assert(!("q" in payload())&&!("payment_filter" in payload())&&!("forecast_status" in payload()));respond();
            document.body.dataset.layoutMode="light";document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"fa"}}));
        });
        await test("multi status search, OR payload, single/multi exclusion and independent group reset",()=>{
            open();const before=reloads;
            el("uofForecastMulti").open=true;
            const toggle=value=>el("uofForecastChoices").querySelector('[data-uof-multi="'+value+'"]').click();
            toggle("estimated");toggle("missing");
            input("uofForecastSearch","no-such-option");
            assert(el("uofForecastChoices").querySelector('[data-uof-multi="estimated"]').checked);
            assert(el("uofForecastChoices").querySelector('[data-uof-multi="missing"]').checked);
            assert(el("forecast-status").value===""&&reloads===before);
            el("uofApply").click();assert(reloads===before+1);
            assert(payload().forecast_statuses.join(",")==="estimated,missing"&&!("forecast_status" in payload()));
            respond();assert(accepted.data.forecast_statuses.length===2);
            open();change("forecast-status","actual");el("uofApply").click();
            assert(payload().forecast_status==="actual"&&!("forecast_statuses" in payload()));respond();
        });
        await test("forecast presets and no-date clear dependent range",()=>{
            open();const before=reloads;
            change("uofForecastPreset","last7");
            const expected=PortalFilterDates.range("last7",PortalFilterDates.today());
            assert(el("forecast-from").value===expected[0]&&el("forecast-to").value===expected[1]&&reloads===before);
            change("uofForecastPresence","no_date");
            assert(el("uofForecastDates").hidden&&el("forecast-from").value===""&&el("forecast-to").value==="");
            el("uofApply").click();assert(payload().forecast_date_presence==="no_date"&&!("forecast_from" in payload()));respond();
        });
        await test("one dual calendar with direct month/year selection, payment presets",()=>{
            open();change("uofForecastPresence","has_date");
            document.querySelector('[data-payment-calendar="jalali"]').click();
            el("forecast-fromJalali").click();const popup=el("tradePaymentCalendarPopup");
            assert(!popup.hidden&&popup.querySelectorAll("select").length===2);
            const year=popup.querySelectorAll("select")[1];year.value="1405";year.dispatchEvent(new Event("change",{bubbles:true}));
            const month=popup.querySelector("select");month.value="1";month.dispatchEvent(new Event("change",{bubbles:true}));
            popup.querySelector(".tp-day").click();assert(el("forecast-from").value===TradePaymentCalendar.iso(1405,1,1));
            change("uofPaymentMode","date_range");change("uofPaymentPreset","next3");
            const expected=PortalFilterDates.range("next3",PortalFilterDates.today());
            assert(el("tradePaymentStart").value===expected[0]&&el("tradePaymentEnd").value===expected[1]);
            assert(document.querySelectorAll("#tradePaymentCalendarPopup").length===1);
            el("uofApply").click();assert(payload().payment_start===expected[0]&&payload().forecast_date_presence==="has_date");respond();
        });
        await test("quick role buttons preserve drafts; empty results and filter group removal",()=>{
            open();change("forecast-status","missing");close();
            const btn=el("uofQuickActions").querySelector('[data-uof-quick="active"]');btn.click();
            assert(payload().q==="active"&&payload().forecast_status==="actual");
            respond(undefined,{recordsFiltered:0,payment_summary:{...summary(),order_count:0}});
            assert(el("uofResult").textContent.includes("هیچ"));
            open();assert(el("forecast-status").value==="missing");close();
            el("uofChips").querySelector('[data-uof-remove="forecast"]').click();
            for(const key of ["forecast_status","forecast_statuses","forecast_date_presence","forecast_from","forecast_to"])assert(!(key in payload()));
            respond();
        });
        await test("saved view restoration uses one draw, stable native settings and accepted filters only",()=>{
            const before=reloads;
            savedHandle.restore({filters:{q:"active",forecast_statuses:["actual","missing"]},native:{search:"UF",order:[["order_number","desc"]],length:20,start:40,columns:{order_number:"A"}},relative:{}});
            assert(reloads===before+1&&savedAccepted===null);
            assert(payload().search.value==="UF"&&payload().length===20&&payload().start===0&&payload().order[0].dir==="desc"&&payload().columns[0].search.value==="A");
            assert(payload().forecast_statuses.join(",")==="actual,missing");respond();
            assert(savedAccepted.filters.q==="active"&&savedAccepted.native.order[0][0]==="order_number");
            open();change("forecast-status","missing");
            assert(savedAccepted.filters.forecast_statuses.length===2);el("uofDiscard").click();close();
        });
        await test("relative preset policy is captured with accepted bounds, not draft",()=>{
            open();change("uofForecastPreset","last7");assert(!savedAccepted.relative.forecast);
            el("uofApply").click();respond();
            assert(savedAccepted.relative.forecast.preset==="last7");
            assert(savedAccepted.filters.forecast_from===PortalFilterDates.range("last7",PortalFilterDates.today())[0]);
        });
        await test("facet counts on accepted table, zero retained, page and sort do not refetch",async()=>{
            close();await facetWait();
            const p=facetCalls[facetCalls.length-1];
            assert(p.groups.join(",")==="q,payment"&&p.native.search==="UF"&&p.native.columns.order_number==="A");
            const zero=el("uofQuickActions").querySelector('[data-uof-quick="is_force_order"] .uof-facet-count');
            assert(zero&&zero.textContent.includes("(۰)")&&zero.hasAttribute("data-zero"),"zero count styling");
            const before=facetCalls.length,draws=reloads;
            restoredNative.order=[["order_number","asc"]];request(false);
            respond(undefined,{recordsFiltered:100});await facetWait();
            assert(facetCalls.length===before&&reloads===draws,"page/sort caused extra facet or table request");
        });
        await test("draft previews preserve selected filters, ignore stale response and retry independently",async()=>{
            open();await facetWait();
            assert(facetCalls[facetCalls.length-1].groups.includes("forecast_status"));
            const before=reloads;
            holdFacet=true;change("forecast-status","actual");await facetWait();
            assert(heldFacets.length===1);
            change("forecast-status","missing");await facetWait();
            const estimated=()=>[...el("forecast-status").options].find(o=>o.value==="estimated").textContent;
            assert(estimated().includes("(۹)"));
            heldFacets.shift()();await flush();
            assert(estimated().includes("(۹)")&&reloads===before,"stale preview replaced latest counts");
            failFacet=true;change("forecast-status","actual");await facetWait();
            assert(!el("uofFacetRetry").hidden&&!estimated().includes("("));
            el("uofFacetRetry").click();await facetWait();
            assert(el("uofFacetRetry").hidden&&estimated().includes("(۷)")&&reloads===before);
            el("uofDiscard").click();close();
        });
        await test("payment order shortcuts toggle, preserve unrelated draft and protect dirty group",()=>{
            open();change("forecast-status","missing");close();
            const btn=el("uofPaymentFacetActions").querySelector('[data-uof-payment-facet="overdue"]');
            const before=reloads;btn.click();assert(reloads===before+1&&payload().payment_filter==="overdue");respond();
            btn.click();assert(reloads===before+2&&!("payment_filter" in payload()));respond();
            open();assert(el("forecast-status").value==="missing");
            change("uofPaymentMode","scheduled");close();
            const oldConfirm=window.confirm;let prompted=false;
            try{window.confirm=()=>{prompted=true;return false;};btn.click();
                assert(prompted&&reloads===before+2);
                open();assert(el("uofPaymentMode").value==="scheduled");
            }finally{window.confirm=oldConfirm;}
            el("uofDiscard").click();close();
        });
        await test("compact rounded scrollable dropdowns keep panel height and handle keyboard Escape",()=>{
            open();const trigger=el("uofMode-compact"),list=el("uofMode-options"),panel=el("uofPanel");
            const before=panel.getBoundingClientRect().height,draws=reloads;
            trigger.click();assert(!list.hidden&&trigger.getAttribute("aria-expanded")==="true");
            assert(list.getBoundingClientRect().height<=225,"Dropdown exceeds compact height");
            assert(list.scrollHeight>list.clientHeight,"Long list must scroll");
            assert(parseFloat(getComputedStyle(list).borderRadius)>=9);
            assert(Math.abs(panel.getBoundingClientRect().height-before)<2,"Dropdown changed panel height");
            const key=value=>trigger.dispatchEvent(new KeyboardEvent("keydown",{key:value,bubbles:true,cancelable:true}));
            key("End");assert(trigger.getAttribute("aria-activedescendant")===list.lastElementChild.id);
            key("Escape");assert(list.hidden&&!panel.hidden&&reloads===draws,"Escape closed entire panel");
            trigger.click();key("Home");key("ArrowDown");key("Enter");
            assert(el("uofMode").value==="all"&&list.hidden&&!panel.hidden&&reloads===draws);
            el("uofDiscard").click();close();
        });
        await test("expert selection and dropdown Facet labels apply once with dependencies preserved",async()=>{
            open();selectMode("specific_expert");chooseCompact("expertSelect","7");
            chooseCompact("stageSelect","تایید بازرگانی");await facetWait();
            assert(!el("uofPanel").hidden&&el("expertSelect").value==="7");
            assert(el("expertSelect-compact").textContent.includes("(۳)"));
            const before=reloads;
            el("uofApply").click();assert(reloads===before+1);
            assert(payload().filter_type==="specific_expert"&&payload().filter_value==="7"&&payload().filter_stage==="تایید بازرگانی");
            respond();assert(el("uofChips").textContent.includes("علی رضایی"));
            open();selectMode("my_orders");assert(el("uofExpertFields").hidden&&!el("uofPanel").hidden);
            el("uofApply").click();assert(reloads===before+2&&payload().filter_type==="my_orders");
            assert(!("filter_value" in payload())&&!("filter_stage" in payload()));respond();
        });
        const nativeChip=(kind,name="")=>[...el("uofChips").querySelectorAll("[data-uof-native-remove]")]
            .find(btn=>btn.dataset.uofNativeRemove===kind&&btn.dataset.uofNativeName===name);
        await test("native header searches and global search share chips and facet snapshot",async()=>{
            const before=reloads;
            change("fixture-order-search","UF5D");respond();
            change("fixture-title-search","<img src=x onerror=alert(1)>");respond();
            change("fixture-global","native");respond();
            assert(reloads===before+3&&payload().columns[2].search.value.includes("<img"));
            assert(nativeChip("global")&&nativeChip("column","order_number")&&nativeChip("column","order_title"));
            assert(nativeChip("column","order_title").textContent.includes("<img")&&!nativeChip("column","order_title").querySelector("img"));
            assert(el("fixture-title-search").classList.contains("uof-native-active"));
            assert(el("fixture-title-heading").classList.contains("uof-native-active-heading"));
            assert(!el("fixture-work-heading").classList.contains("uof-native-active-heading"));
            assert(Number(el("uofCount").textContent)===el("uofChips").querySelectorAll("button").length);
            await facetWait();const p=facetCalls.at(-1);
            assert(p.native.search==="native"&&p.native.columns.order_number==="UF5D"&&p.native.columns.order_title.includes("<img"));
            assert(savedAccepted.native.columns.order_title.includes("<img")&&accepted.data.columns[2].search.value.includes("<img"));
        });
        await test("remove one column or global chip, preserve other searches and draft, exactly one draw",async()=>{
            open();change("forecast-status","missing");
            const before=reloads;nativeChip("column","order_title").click();
            assert(reloads===before+1&&payload().start===0&&payload().columns[2].search.value==="");
            assert(payload().columns[0].search.value==="UF5D"&&payload().search.value==="native"&&el("forecast-status").value==="missing");
            assert(el("fixture-title-search").value===""&&!el("fixture-title-heading").classList.contains("uof-native-active-heading"));
            respond();assert(!nativeChip("column","order_title")&&!savedAccepted.native.columns.order_title);
            nativeChip("global").click();assert(reloads===before+2&&payload().search.value===""&&payload().columns[0].search.value==="UF5D");
            respond();assert(el("fixture-global").value===""&&!nativeChip("global"));
            el("uofDiscard").click();close();await facetWait();
            assert(facetCalls.at(-1).native.search===""&&facetCalls.at(-1).native.columns.order_number==="UF5D");
        });
        await test("saved restoration synchronizes native controls, language and all-filter clear in one draw",()=>{
            const before=reloads;
            savedHandle.restore({filters:{q:"active"},native:{search:"restored",order:[["order_number","desc"]],length:20,start:0,columns:{id:"7",order_title:"beta"}},relative:{}});
            assert(reloads===before+1&&el("fixture-global").value==="restored"&&el("fixture-title-search").value==="beta");
            respond();assert(nativeChip("column","pk")&&nativeChip("column","order_title")&&!nativeChip("column","order_number"));
            assert(savedAccepted.native.columns.id==="7"&&!savedAccepted.native.columns.pk);
            assert(payload().columns[1].name==="pk"&&payload().columns[1].search.value==="7");
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"en"}}));
            assert(nativeChip("column","order_title").textContent.includes("Order title")&&nativeChip("global").textContent.includes("Global search"));
            open();change("forecast-status","missing");
            const oldConfirm=window.confirm;let prompted=false;
            try{window.confirm=()=>{prompted=true;return false;};el("uofClear").click();assert(prompted&&reloads===before+1);
                window.confirm=()=>true;el("uofClear").click();
            }finally{window.confirm=oldConfirm;}
            assert(reloads===before+2&&payload().start===0&&payload().length===20&&payload().order[0].dir==="desc");
            assert(!("q" in payload())&&!payload().search.value&&payload().columns.every(c=>!c.search.value));
            assert(!el("fixture-global").value&&!el("fixture-title-search").value&&!el("fixture-title-heading").classList.contains("uof-native-active-heading"));
            respond();assert(el("uofCount").textContent==="0"&&el("uofClear").disabled&&Object.keys(savedAccepted.native.columns).length===0);
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"fa"}}));close();
        });
        await test("failed or stale native draw never saves the wrong state; retry preserves requested search",()=>{
            change("fixture-title-search","old");change("fixture-title-search","latest");
            const old=pending.shift(),latest=pending.shift();respond(latest);respond(old);
            assert(nativeChip("column","order_title").textContent.includes("latest")&&savedAccepted.native.columns.order_title==="latest");
            change("fixture-title-search","retry");const failed=pending.shift();failed.d.reject({},"error");
            assert(nativeChip("column","order_title").textContent.includes("retry")&&savedAccepted===null&&accepted===null);
            el("uofRetry").click();assert(payload().columns[2].search.value==="retry");
            respond();assert(savedAccepted.native.columns.order_title==="retry"&&accepted.data.columns[2].search.value==="retry");
        });
        await test("manual count refresh is independent, deduplicated and preserves draft",async()=>{
            open();change("forecast-status","missing");await facetWait();
            const btn=el("uofFacetRefresh"),stamp=el("uofFacetTimestamp");
            assert(!btn.hidden&&!stamp.hidden&&stamp.textContent.length>0);
            const before=reloads,calls=facetCalls.length,savedBefore=savedAccepted,exportBefore=accepted;
            btn.click();btn.click();assert(btn.hidden&&stamp.hidden);
            await facetWait();
            assert(facetCalls.length===calls+1&&reloads===before);
            assert(facetCalls.at(-1).filters.forecast_status==="missing"&&el("forecast-status").value==="missing");
            assert(savedAccepted===savedBefore&&accepted===exportBefore);
            assert(!btn.hidden&&!stamp.hidden);el("uofDiscard").click();close();
        });
        await test("shared disclosure dock keeps saved and filter panels adjacent, exclusive and draft-safe",()=>{
            const root=el("unifiedOrderFilters"),toolbar=root.querySelector(".uof-toolbar"),dock=toolbar.nextElementSibling;
            assert(dock.classList.contains("uof-disclosure-dock")&&el("uofPanel").parentNode===dock&&el("ufsPanel").parentNode===dock);
            assert(el("uofOpen").nextElementSibling===el("ufsToggle"));
            const before=reloads;
            open();change("forecast-status","actual");
            el("ufsToggle").click();
            assert(el("uofPanel").hidden&&!el("ufsPanel").hidden&&el("uofOpen").getAttribute("aria-expanded")==="false");
            assert(el("ufsToggle").getAttribute("aria-expanded")==="true"&&el("ufsToggle").querySelector(".uof-chevron"));
            el("fixtureSavedName").value="Keep this name";
            el("uofOpen").click();
            assert(!el("uofPanel").hidden&&el("ufsPanel").hidden&&el("forecast-status").value==="actual");
            el("ufsToggle").click();assert(el("fixtureSavedName").value==="Keep this name");
            el("fixtureSavedName").dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
            assert(el("ufsPanel").hidden&&document.activeElement===el("ufsToggle")&&reloads===before);
            open();el("uofDiscard").click();close();
        });
        await test("compact Order fields preserve paired forecast/payment dates and readable controls",()=>{
            const root=el("unifiedOrderFilters"),oldWidth=root.style.width;
            const before=reloads;
            open();el("uofForecastMulti").open=false;
            change("uofPaymentMode","date_range");
            change("uofForecastPresence","has_date");
            const forecast=el("forecast-from").closest(".uof-date-pair");
            const payment=el("tradePaymentStart").closest(".uof-date-pair");
            assert(root.classList.contains("uof-density-v2")&&forecast.contains(el("forecast-to"))&&payment.contains(el("tradePaymentEnd")),"date pairs");
            const wide=Math.min(1180,document.documentElement.clientWidth-32);
            root.style.width=wide+"px";
            assert(parseFloat(getComputedStyle(el("uofOpen")).fontSize)>=14&&el("uofOpen").getBoundingClientRect().height>=40,"header readability");
            for(const pair of [forecast,payment]){
                assert(pair.getBoundingClientRect().width>0,"date pair hidden");
                const children=[...pair.children].filter(n=>n.getClientRects().length);
                assert(children.length===2&&children.every(n=>n.getBoundingClientRect().width<=pair.getBoundingClientRect().width+1),"wide pair overflow");
            }
            root.style.width="340px";
            for(const pair of [forecast,payment]){
                const r=pair.getBoundingClientRect();
                assert([...pair.children].every(n=>{const b=n.getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1;}),"narrow pair overflow");
            }
            root.style.width=oldWidth;
            assert(reloads===before,"layout drew table");
            el("uofDiscard").click();close();
        });
        await test("shared shortcut strip keeps quick, payment and saved actions together without extra table draws",async()=>{
            close();await facetWait();
            const root=el("unifiedOrderFilters"),strip=root.querySelector(".uof-shortcut-strip"),before=reloads;
            assert(root.classList.contains("uof-shortcuts-v3")&&strip.previousElementSibling.classList.contains("uof-disclosure-dock"));
            assert(el("uofQuickActions").parentNode===strip&&el("uofPaymentFacetActions").parentNode===strip&&el("uofSaved").parentNode===strip);
            const zero=el("uofQuickActions").querySelector('[data-uof-quick="is_force_order"] .uof-facet-count');
            assert(zero&&zero.hasAttribute("data-zero"),"zero hidden");
            const active=el("uofQuickActions").querySelector('[aria-pressed="true"]');
            assert(active&&active.querySelector(".uof-quick-label"),"active quick label");
            const width=root.style.width;root.style.width="350px";
            const bounds=strip.getBoundingClientRect();
            for(const btn of strip.querySelectorAll("button")){
                if(!btn.getClientRects().length)continue;
                const r=btn.getBoundingClientRect();assert(r.left>=bounds.left-1&&r.right<=bounds.right+1,"shortcut overflow");
            }
            root.style.width=width;assert(reloads===before,"layout drew table");
        });
        await test("real language menu updates Order labels without table draw",async()=>{
            get_translation_data=async()=>({});
            localStorage.setItem("Dason-language","fa");get_translate();
            const n=reloads;
            document.querySelector('.language[data-lang="en"]').click();
            assert(el("unifiedOrderFilters").dir==="ltr"&&el("uofExpertSearch").placeholder==="Expert name or ID");
            await flush();
            assert(el("forecast-status").options[0].textContent==="All statuses","async generic translation overwrote forecast label");
            document.querySelector('.language[data-lang="fa"]').click();
            assert(el("unifiedOrderFilters").dir==="rtl"&&reloads===n,"language draw or direction");
        });
        PortalFilterVisualMatrix.install(el("unifiedOrderFilters"),()=>reloads);
        output.textContent=rows.join("\n")+"\n"+passed+" passed, "+failed+" failed. Production DOM/controller; Expert/facet APIs and DataTables stubbed.";
        el("theme").onclick=()=>document.body.dataset.layoutMode=document.body.dataset.layoutMode==="dark"?"light":"dark";
        el("language").onclick=()=>document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:el("unifiedOrderFilters").dir==="rtl"?"en":"fa"}}));
        el("show").onclick=open;
    }catch(error){output.textContent=rows.join("\n")+"\nFATAL "+error.stack;throw error;}
})();
