(async function(){
    const el=id=>document.getElementById(id),output=el("results"),logs=[],calls=[];
    let passed=0,failed=0,views=[],recent=[],stored={},next=1,restored=null,dirty=false,omitCatalogOnce=false;
    const assert=(v,m="assertion failed")=>{if(!v)throw Error(m)};
    const flush=()=>new Promise(resolve=>setTimeout(resolve,0));
    const wait=()=>new Promise(resolve=>setTimeout(resolve,500));
    async function test(name,fn){try{await fn();logs.push("PASS "+name);passed++;}catch(e){logs.push("FAIL "+name+": "+e.message);failed++;}output.textContent=logs.join("\n");}
    const clone=v=>JSON.parse(JSON.stringify(v));
    window.fetch=async (url,options)=>{
        assert(url==="/stub/saved/");
        if(options.method==="GET")return {ok:true,json:async()=>({version:1,views:clone(views),recent:clone(recent),initial:{state:null}})};
        const p=JSON.parse(options.body);calls.push(p);assert(options.headers["X-CSRFToken"]==="stub"&&p.version===1);
        let id=p.id,v=views.find(v=>v.id===id),result={};
        if(p.action==="create"||p.action==="duplicate"){
            id=String(next++);stored[id]=clone(p.action==="create"?p.state:stored[p.id]);
            views.push({id,name:p.name,owned:true,valid:true,pinned:false,favorite:false,default:false,recipients:[]});
        }else if(p.action==="load"){recent=[id];result.state=clone(stored[id]);}
        else if(p.action==="update"){stored[id]=clone(p.state);v.name=p.name;}
        else if(p.action==="rename")v.name=p.name;
        else if(p.action==="share")v.recipients=p.recipients;
        else if(p.action==="delete"){views=views.filter(v=>v.id!==id);delete stored[id];id=undefined;}
        else if(p.action==="remember")return {ok:true,json:async()=>({ok:true})};
        else v[p.action==="pin"?"pinned":p.action]=p.enabled;
        if(omitCatalogOnce&&(p.action==="create"||p.action==="duplicate")){
            omitCatalogOnce=false;return {ok:true,json:async()=>({id})};
        }
        return {ok:true,json:async()=>clone({id,views,recent,...result})};
    };
    const click=async id=>{el(id).click();await flush();};
    try{
        const manager=await PortalSavedFilters.prepare(el("host"));
        manager.connect({dirty:()=>dirty,restore:value=>{restored=value;}});
        manager.initialized();el("ufsToggle").click();
        await test("save disabled until accepted draw; relative candidate is offered",()=>{
            assert(el("ufsCreate").disabled);
            manager.accepted({q:"active",forecast_from:"2026-11-30",forecast_to:"2026-12-06"},{draw:1,start:0,length:10,search:{value:"x"},order:[],columns:[]},{forecast:{preset:"last7",calendar:"gregorian"}});
            assert(!el("ufsCreate").disabled&&el("ufsRelative").querySelector("input").checked);
        });
        await test("realistic main-list default sort with row tools; invalid sort and pagination errors recover",()=>{
            const data={draw:1,start:0,length:10,search:{value:""},order:[{column:1,dir:"desc"}],columns:[
                {name:"row_tools",search:{value:""}},{name:"created_date",search:{value:""}},{name:"pk",search:{value:""}}]};
            manager.accepted({q:"active"}, {...data,order:[{column:1,dir:"des"}]}, {});
            assert(el("ufsCreate").disabled&&el("ufsStatus").classList.contains("uof-error-text"),"invalid sort");
            manager.accepted({q:"active"}, {...data,length:25}, {});
            assert(el("ufsCreate").disabled&&el("ufsStatus").classList.contains("uof-error-text"),"invalid page size");
            manager.accepted({q:"active",forecast_from:"2026-11-30",forecast_to:"2026-12-06"},data,{forecast:{preset:"last7",calendar:"gregorian"}});
            assert(!el("ufsCreate").disabled&&!el("ufsStatus").textContent,"valid state did not recover");
            assert(!el("ufsSelect").value,"first save should not require existing view");
        });
        await test("create from accepted state; fixed-date checkbox",async()=>{
            assert(el("ufsCount").textContent==="0"&&!el("ufsCount").hidden,"initial count");
            el("ufsName").value="My view";
            el("ufsRelative").querySelector("input").checked=false;
            await click("ufsCreate");assert(stored["1"].filters.q==="active"&&!stored["1"].relative.forecast);
            assert(el("ufsSelect").value==="1");
            assert(el("ufsCount").textContent==="1"&&el("ufsPersonal").querySelector('[data-ufs-personal-id="1"]'),"personal shortcut on Order manager");
        });
        await test("load, pin, favorite, default, share and revoke",async()=>{
            await click("ufsLoad");assert(restored.filters.q==="active");
            await click("ufsPin");await click("ufsFavorite");await click("ufsDefault");
            assert(views[0].pinned&&views[0].favorite&&views[0].default&&el("ufsPinned").children.length===1);
            el("ufsRecipients").value="peer, teammate";await click("ufsShare");assert(views[0].recipients.join(",")==="peer,teammate");
            el("ufsRecipients").value="";await click("ufsShare");assert(!views[0].recipients.length);
        });
        await test("pending draw disables saving and latest accepted state remembered concrete",async()=>{
            manager.pending();assert(el("ufsCreate").disabled&&el("ufsUpdate").disabled);
            manager.accepted({q:"all"},{draw:2,start:20,length:20,search:{value:"new"},order:[],columns:[]},{});
            await wait();const remembered=calls.filter(x=>x.action==="remember").at(-1);assert(remembered.state.filters.q==="all"&&remembered.state.native.start===20&&!Object.keys(remembered.state.relative).length);
        });
        await test("update, duplicate, rename, delete",async()=>{
            await click("ufsUpdate");assert(stored["1"].filters.q==="all");
            el("ufsName").value="Copy";await click("ufsDuplicate");assert(stored["2"].filters.q==="all");
            el("ufsName").value="Renamed";await click("ufsRename");assert(views.find(v=>v.id==="2").name==="Renamed");
            window.confirm=()=>true;await click("ufsDelete");assert(!stored["2"]);
        });
        await test("quotation personal view appears immediately without pin, loads and follows rename/delete",async()=>{
            const data={draw:3,start:0,length:6,search:{value:""},order:[{column:3,dir:"desc"}],columns:[
                {name:"row_tools",search:{value:""}},{name:"bulk_select",search:{value:""}},
                {name:"factor_create",search:{value:""}},{name:"pk",search:{value:""}},
                {name:"id",search:{value:""}},{name:"description_sales",search:{value:"text"}}]};
            // Reopen the real manager on a new host to exercise quotation's
            // actual page sizes/preservePk, without altering old tests.
            const original=el("host"),host=original.cloneNode(true);
            original.remove();document.body.append(host);
            host.querySelector("#ufsPanel").hidden=true;
            const quotation=await PortalSavedFilters.prepare(host,{pageSizes:[6,10,15,50,-1],preservePk:true});
            quotation.connect({dirty:()=>false,restore:value=>{restored=value;}});
            quotation.initialized();quotation.accepted({legacy_mode:"active",expiration_period:"next7"},data,{});
            // Test actual saved manager after its nodes move into the dock.
            const toolbar=document.createElement("div");toolbar.className="uof-toolbar";
            const actions=document.createElement("div");actions.className="uof-toolbar-actions";
            const filterToggle=document.createElement("button");filterToggle.type="button";filterToggle.textContent="Filters";
            const filterPanel=document.createElement("div");filterPanel.hidden=true;
            actions.append(filterToggle);toolbar.append(actions);host.prepend(toolbar,filterPanel);
            PortalSavedFilters.mountDisclosure(host,filterToggle,filterPanel);
            el("ufsToggle").click();
            assert(el("ufsPanel").parentNode===toolbar.nextElementSibling&&!el("ufsPanel").hidden,"manager disclosure not moved");
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"fa"}}));
            assert(el("ufsToggle").textContent.includes("فیلترهای ذخیره‌شده")&&el("ufsCreate").textContent==="ذخیره فیلتر فعلی","moved labels");
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"en"}}));
            assert(!el("ufsCreate").disabled,"quotation create unavailable");
            const before=calls.filter(x=>x.action==="create").length;
            el("ufsName").value="My quotation";omitCatalogOnce=true;
            await click("ufsCreate");
            const id=el("ufsSelect").value;
            assert(id&&stored[id].native.order[0][0]==="pk"&&stored[id].native.length===6,"wrong quotation state");
            assert(calls.filter(x=>x.action==="create").length===before+1,"duplicate POST on catalog refresh");
            const shortcut=()=>el("ufsPersonal").querySelector('[data-ufs-personal-id="'+id+'"]');
            assert(!el("ufsPersonal").hidden&&shortcut()?.textContent==="My quotation","personal view missing");
            assert(!views.find(v=>v.id===id).pinned,"implicitly pinned");
            el("ufsToggle").click();shortcut().click();await flush();
            assert(restored.filters.legacy_mode==="active"&&restored.filters.expiration_period==="next7","shortcut did not load");
            el("ufsToggle").click();
            el("ufsName").value="Renamed quotation";await click("ufsRename");
            assert(shortcut()?.textContent==="Renamed quotation","rename not reflected");
            await click("ufsPin");assert(!shortcut()&&[...el("ufsPinned").children].some(b=>b.textContent==="Renamed quotation"),"duplicate pinned shortcut");
            await click("ufsPin");assert(shortcut(),"unpin lost personal shortcut");
            await click("ufsDelete");assert(!shortcut()&&!stored[id],"deleted view remains");
        });
        await test("saved guidance stays accessible and translated in compact disclosure",()=>{
            const panel=el("ufsPanel");
            if(panel.hidden)el("ufsToggle").click();
            const help=panel.querySelector('[data-ufs-text="save_help"]'),details=help.closest("details"),text=details.querySelector('[data-ufs-text="save_hint"]');
            const before=calls.length;
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"fa"}}));
            assert(help.textContent==="راهنمای ذخیره","Persian summary");
            details.open=false;
            assert(help.getClientRects().length>0&&!text.getClientRects().length,"compact help");
            help.click();assert(details.open&&text.getClientRects().length>0&&text.textContent.includes("اعمال‌نشده"),"full guidance");
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"en"}}));
            assert(help.textContent==="Saving help"&&text.textContent.includes("unapplied edits"),"English guidance");
            help.click();assert(!details.open&&calls.length===before,"guidance sent a request");
        });
        await test("saved count follows catalog CRUD, pinning and locale without extra requests",async()=>{
            if(el("ufsPanel").hidden)el("ufsToggle").click();
            const count=el("ufsCount"),initial=views.length;
            assert(Number(count.textContent)===initial&&!count.hidden,"catalog count");
            el("ufsName").value="Counted personal";await click("ufsCreate");
            const id=el("ufsSelect").value;
            assert(Number(count.textContent)===initial+1&&el("ufsPersonal").querySelector('[data-ufs-personal-id="'+id+'"]'),"create count");
            await click("ufsPin");
            assert(Number(count.textContent)===initial+1&&!el("ufsPersonal").querySelector('[data-ufs-personal-id="'+id+'"]'),"pin changed total");
            await wait();
            const n=calls.length;
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"fa"}}));
            assert(count.textContent===(initial+1).toLocaleString("fa-IR"),"localized count");
            document.dispatchEvent(new CustomEvent("dason:language-changed",{detail:{language:"en"}}));
            assert(calls.length===n&&Number(count.textContent)===initial+1,"language requested catalog");
            await click("ufsDelete");assert(Number(count.textContent)===initial,"delete count");
            assert(el("ufsToggle").getAttribute("aria-label").endsWith("("+initial+")"),"accessible total");
        });
        output.textContent=logs.join("\n")+"\n"+passed+" passed, "+failed+" failed. Saved API stub only.";
    }catch(error){output.textContent=logs.join("\n")+"\nFATAL "+error.stack;throw error;}
})();
