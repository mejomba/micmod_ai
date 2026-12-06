/* Opt-in browser core. No automatic mounting, network requests or global event handlers. */
(function (root) {
    root.PortalUnifiedFilters = (function createUnifiedFilters() {
    "use strict";
    const own = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
    const validKey = key => typeof key === "string" && /^[a-z][a-z0-9_]{0,63}$/.test(key) && !/\s/.test(key);
    const kinds = new Set(["text", "integer", "decimal", "boolean", "date", "choice", "multichoice"]);
    const nativeKeys = new Set(["draw", "start", "length", "search", "order", "columns"]);
    const clone = obj => Object.fromEntries(Object.entries(obj).map(([k,v]) => [k, Array.isArray(v) ? v.slice() : v]));
    const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b);
    class ValidationError extends Error {
        constructor(errors) { super("Invalid filter parameters"); this.errors = Object.assign(Object.create(null), errors); }
    }
    function fieldsOf(schema) {
        if (!schema || !validKey(schema.page) || schema.version !== 1 || !Array.isArray(schema.fields) || schema.fields.length > 64) throw new Error("Invalid schema");
        const fields = new Map();
        for (const f of schema.fields) {
            if (!validKey(f.key) || !kinds.has(f.kind) || fields.has(f.key)) throw new Error("Invalid field");
            if (!Number.isInteger(f.maxLength) || f.maxLength < 1 || f.maxLength > 1024 ||
                !Number.isInteger(f.maxValues) || f.maxValues < 1 || f.maxValues > 100) throw new Error("Invalid limits");
            const choices = Array.isArray(f.choices) ? f.choices.slice() : [];
            if (["choice","multichoice"].includes(f.kind) && (!choices.length || choices.some(v => typeof v !== "string" || !v || v.length > f.maxLength) || new Set(choices).size !== choices.length)) throw new Error("Invalid choices");
            fields.set(f.key, Object.freeze({...f,choices:Object.freeze(choices)}));
        }
        if (schema.preset != null && (!fields.has(schema.preset) || fields.get(schema.preset).kind !== "choice")) throw new Error("Invalid preset");
        return fields;
    }
    function validDate(s) {
        if (s.length !== 10 || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(s)) return false;
        const [y,m,d] = s.split("-").map(Number);
        if (!y || m < 1 || m > 12 || d < 1) return false;
        const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
        return d <= [31,leap?29:28,31,30,31,30,31,31,30,31,30,31][m-1];
    }
    function scalarError(f,v) {
        if (typeof v !== "string") return "type";
        if (Array.from(v).length > f.maxLength) return "too_long";
        if (f.kind === "integer" && (!/^-?[0-9]+$/.test(v) || /\s/.test(v))) return "integer";
        if (f.kind === "decimal" && (!/^-?[0-9]+(?:\.[0-9]+)?$/.test(v) || /\s/.test(v))) return "decimal";
        if (f.kind === "boolean" && !["true","false"].includes(v)) return "boolean";
        if (f.kind === "date" && !validDate(v)) return "date";
        if (["choice","multichoice"].includes(f.kind) && !f.choices.includes(v)) return "choice";
        return null;
    }
    // Wire values stay strings, including decimals and IDs; server checks bounds, cross-field rules and permissions.
    function normalize(fields,raw) {
        if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new ValidationError({_:"type"});
        const errors = Object.create(null), result = {};
        Object.keys(raw).forEach(k => { if (!fields.has(k)) errors[k] = "unknown_filter"; });
        fields.forEach((f,k) => {
            if (!own(raw,k)) return;
            const v = raw[k];
            if (f.kind === "multichoice") {
                if (!Array.isArray(v)) { errors[k]="type"; return; }
                if (v.length > f.maxValues) { errors[k]="too_many_values"; return; }
                if (!v.length) return;
                const err = v.map(x => x === "" ? "empty_choice" : scalarError(f,x)).find(Boolean);
                if (err) errors[k]=err;
                else result[k]=f.choices.filter(x => v.includes(x));
            } else if (v !== "") {
                const err = scalarError(f,v);
                if (err) errors[k]=err; else result[k]=v;
            }
        });
        if (Object.keys(errors).length) throw new ValidationError(errors);
        return result;
    }
    function createState(schema,initial={}) {
        const fields=fieldsOf(schema), page=schema.page, preset=schema.preset || null;
        let applied=normalize(fields,initial), draft=clone(applied);
        const listeners=new Set();
        function snapshot() { return {page,applied:clone(applied),draft:clone(draft),dirty:!equal(applied,draft)}; }
        function notify() { const s=snapshot(); listeners.forEach(fn=>fn(snapshot())); return s; }
        function setDraft(key,value) {
            if (!fields.has(key)) throw new ValidationError({[key]:"unknown_filter"});
            const f=fields.get(key);
            if (f.kind==="multichoice") {
                if (!Array.isArray(value) || value.some(v=>typeof v!=="string")) throw new ValidationError({[key]:"type"});
                if (value.length) draft[key]=value.slice(); else delete draft[key];
            } else {
                if (typeof value!=="string") throw new ValidationError({[key]:"type"});
                if (value!=="") draft[key]=value; else delete draft[key];
            }
            draft=Object.fromEntries([...fields.keys()].filter(k=>own(draft,k)).map(k=>[k,draft[k]]));
            return notify();
        }
        function apply() {
            const next=normalize(fields,draft), changed=!equal(applied,next);
            applied=next; draft=clone(next); notify();
            return {changed,applied:clone(applied)};
        }
        // Atomic subset commit: quick presets and grouped chips must not apply unrelated drafts.
        function commitFields(keys, patch) {
            const next = clone(applied);
            for (const key of keys) {
                if (!fields.has(key)) throw new ValidationError({[key]:"unknown_filter"});
                delete next[key];
                if (own(patch,key)) next[key]=patch[key];
            }
            const normalized=normalize(fields,next), changed=!equal(applied,normalized);
            applied=normalized;
            for (const key of keys) {
                delete draft[key];
                if (own(applied,key)) draft[key]=Array.isArray(applied[key])?applied[key].slice():applied[key];
            }
            draft=Object.fromEntries([...fields.keys()].filter(k=>own(draft,k)).map(k=>[k,draft[k]]));
            notify();
            return {changed,applied:clone(applied)};
        }
        function removeApplied(key) {
            if (!fields.has(key)) throw new ValidationError({[key]:"unknown_filter"});
            const changed=own(applied,key);
            delete applied[key]; delete draft[key]; notify();
            return {changed,applied:clone(applied)};
        }
        return Object.freeze({
            schema:()=>({page,version:1,preset,fields:[...fields.values()].map(f=>({...f,choices:[...f.choices]}))}),
            snapshot,setDraft,apply,removeApplied,commitFields,
            clearDraft(){draft={};return notify();},
            discard(){draft=clone(applied);return notify();},
            restore(raw){applied=normalize(fields,raw);draft=clone(applied);return notify();},
            subscribe(fn){listeners.add(fn);return ()=>listeners.delete(fn);}
        });
    }
    function createParameterAdapter(schema,legacy=null) {
        const fields=fieldsOf(schema);
        const map=new Map(legacy===null?[...fields.keys()].map(k=>[k,"uf."+k]):Object.entries(legacy));
        if (new Set(map.values()).size!==map.size) throw new Error("Duplicate wire key");
        map.forEach((wire,key)=>{
            if (!fields.has(key)||typeof wire!=="string"||!/^[A-Za-z][A-Za-z0-9_.-]{0,127}$/.test(wire)||/\s/.test(wire)||nativeKeys.has(wire)||["constructor","prototype"].includes(wire)) throw new Error("Invalid mapping");
        });
        function read(params) {
            const raw={},errors=Object.create(null);
            const recognized=new Set(map.values());
            map.forEach((wire,key)=>{if(fields.get(key).kind==="multichoice")recognized.add(wire+"[]");});
            if(legacy===null) for(const key of params.keys()) if(key.startsWith("uf.")&&!recognized.has(key)) errors[key]="unknown_filter";
            map.forEach((wire,key)=>{
                let values=params.getAll(wire);
                const aliases=params.getAll(wire+"[]");
                if(aliases.length){
                    if(values.length||fields.get(key).kind!=="multichoice"){errors[key]="ambiguous_encoding";return;}
                    values=aliases;
                }
                if(!values.length)return;
                if(fields.get(key).kind==="multichoice") raw[key]=values.length===1&&values[0]===""?[]:values;
                else if(values.length!==1)errors[key]="multiple_values";
                else raw[key]=values[0];
            });
            if(Object.keys(errors).length)throw new ValidationError(errors);
            return normalize(fields,raw);
        }
        function mappedValues(applied) {
            const values=normalize(fields,applied);
            const errors=Object.create(null);
            Object.keys(values).forEach(key=>{if(!map.has(key))errors[key]="unmapped_filter";});
            if(Object.keys(errors).length)throw new ValidationError(errors);
            return values;
        }
        function write(params,applied) {
            const next=new URLSearchParams(params), values=mappedValues(applied);
            map.forEach((wire,key)=>{
                next.delete(wire);next.delete(wire+"[]");
                if(own(values,key))(Array.isArray(values[key])?values[key]:[values[key]]).forEach(v=>next.append(wire,v));
            });
            return next;
        }
        function inject(data,applied) {
            const values=mappedValues(applied);
            map.forEach((wire,key)=>{
                delete data[wire];delete data[wire+"[]"];
                if(own(values,key))data[wire]=Array.isArray(values[key])?values[key].slice():values[key];
            });
            return data;
        }
        return Object.freeze({read,write,inject,page:schema.page});
    }
    const attached=new WeakMap();
    function attachDataTables(table,state,adapter,$) {
        if(state.schema().page!==adapter.page)throw new Error("Page mismatch");
        const node=table.table().node();
        if(attached.has(node))throw new Error("Filter adapter already attached");
        const target=$(node),event="preXhr.dt.portalUnifiedFilters";
        const handler=(_event,_settings,data)=>adapter.inject(data,state.snapshot().applied);
        target.on(event,handler);
        const handle=Object.freeze({
            refresh(){if(attached.get(node)===handle)table.ajax.reload(null,true);},
            destroy(){if(attached.get(node)===handle){target.off(event,handler);attached.delete(node);}}
        });
        attached.set(node,handle);
        return handle;
    }
    return Object.freeze({ValidationError,createState,createParameterAdapter,attachDataTables});
})();
})(window);
