(async function(){
    const el=id=>document.getElementById(id),output=el("results"),logs=[],calls=[];
    let passed=0,failed=0,views=[],recent=[],stored={},next=1,restored=null,dirty=false;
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
            el("ufsName").value="My view";
            el("ufsRelative").querySelector("input").checked=false;
            await click("ufsCreate");assert(stored["1"].filters.q==="active"&&!stored["1"].relative.forecast);
            assert(el("ufsSelect").value==="1");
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
        output.textContent=logs.join("\n")+"\n"+passed+" passed, "+failed+" failed. Saved API stub only.";
    }catch(error){output.textContent=logs.join("\n")+"\nFATAL "+error.stack;throw error;}
})();
