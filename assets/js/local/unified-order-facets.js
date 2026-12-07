/* Phase 5C: transient, request-local facet snapshots. No table or saved-state writes. */
(function(root){
    "use strict";
    const canonical=value=>Array.isArray(value)?value.map(canonical):
        value&&typeof value==="object"?Object.fromEntries(Object.keys(value).sort().map(k=>[k,canonical(value[k])])):value;
    const signature=value=>JSON.stringify(canonical(value));
    function nativeSearch(data){
        if(!data||typeof data!=="object")throw Error("missing_native");
        const columns=Object.create(null);
        for(const col of Array.isArray(data.columns)?data.columns:[]){
            const value=col.search?.value;
            if(typeof value!=="string"||!value)continue;
            const name=col.name||col.data;
            if(typeof name!=="string"||! /^[A-Za-z][A-Za-z0-9_]{0,127}$/.test(name)||
                Object.prototype.hasOwnProperty.call(columns,name))throw Error("invalid_column");
            columns[name]=value;
        }
        return {search:String(data.search?.value||""),columns};
    }
    function payloadFor(schema,filters,native,expanded,expertSearch=""){
        const fields=new Set(schema.fields.map(f=>f.key));
        const values=JSON.parse(JSON.stringify(filters));
        // Existing legacy q links still work in the table; do not silently
        // remove an unauthorized q just to make the facet endpoint succeed.
        if(values.q&&values.q!=="all"&&!(schema.quickChoices||[]).includes(values.q))return null;
        const groups=[];
        if((schema.quickChoices||[]).length)groups.push("q");
        if(fields.has("payment_filter"))groups.push("payment");
        if(expanded){
            groups.push("expert");
            if(values.filter_type==="specific_expert"&&values.filter_value)groups.push("stage");
            if(fields.has("forecast_status"))groups.push("forecast_status","forecast_date_presence");
        }
        if(!groups.length)return null;
        if(!values.q)values.q="all";
        const payload={version:1,filters:values,native,groups};
        if(expanded&&expertSearch.trim())payload.expert_search=expertSearch.trim().slice(0,100);
        return payload;
    }
    function create({send,onChange,delay=350,setTimer=root.setTimeout.bind(root),clearTimer=root.clearTimeout.bind(root)}){
        let key=null,wanted=null,timer=null,controller=null,sequence=0,phase="idle",result=null;
        const notify=()=>onChange({phase,result});
        function cancel(){
            sequence++;
            if(timer!==null){clearTimer(timer);timer=null;}
            if(controller){controller.abort();controller=null;}
        }
        function update(payload,force=false){
            const next=payload?signature(payload):null;
            if(!force&&next===key)return;
            cancel();key=next;wanted=payload;result=null;
            phase=payload?"loading":"idle";notify();
            if(!payload)return;
            const id=sequence;
            timer=setTimer(async()=>{
                timer=null;const aborter=new AbortController();controller=aborter;
                try{
                    const response=await send(payload,aborter.signal);
                    if(id!==sequence)return;
                    if(!response||response.version!==1||response.page!=="order_list"||
                        !Number.isSafeInteger(response.matched_count)||response.matched_count<0||
                        !response.facets||payload.groups.some(g=>!Array.isArray(response.facets[g]?.options)||
                        response.facets[g].options.some(o=>typeof o.value!=="string"||!Number.isSafeInteger(o.count)||o.count<0)))
                        throw Error("invalid_response");
                    result=response;phase="ready";notify();
                }catch(_){
                    if(id!==sequence)return;
                    result=null;phase="error";notify();
                }finally{if(id===sequence)controller=null;}
            },delay);
        }
        return {update,retry(){if(wanted)update(wanted,true);},clear(){update(null);}};
    }
    function count(result,group,value){
        const row=result?.facets?.[group]?.options?.find(o=>o.value===String(value));
        return row?.count;
    }
    root.PortalOrderFacets=Object.freeze({signature,nativeSearch,payloadFor,create,count});
})(typeof window==="undefined"?globalThis:window);
