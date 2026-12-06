/* Reusable, dependency-free native select search. Query text is presentation
 * only; selected filter values remain in PortalUnifiedFilters state.
 */
(function(root){
    "use strict";
    const normalize=value=>String(value??"").normalize("NFKC").toLowerCase().replace(/[يى]/g,"ی").replace(/ك/g,"ک").trim();
    function searchOptions(rows,query,selected){
        const needle=normalize(query), unique=new Map();
        for(const row of rows){
            if(!row||typeof row.value!=="string"||!row.value||typeof row.label!=="string"||unique.has(row.value))continue;
            unique.set(row.value,row);
        }
        const tokens=needle.split(/\s+/).filter(Boolean);
        const matches=[...unique.values()].filter(row=>tokens.every(token=>normalize(row.label+" "+row.value).includes(token)));
        const chosen=unique.get(selected);
        const visible=chosen&&!matches.some(row=>row.value===selected)?[chosen,...matches]:matches;
        return {visible,matchCount:matches.length,total:unique.size};
    }
    const signatures=new WeakMap();
    function renderSearchableSelect(select,rows,query,selected,labels){
        const result=searchOptions(rows,query,selected);
        const visible=result.visible.slice();
        if(selected&&!visible.some(row=>row.value===selected))visible.unshift({value:selected,label:labels.missing(selected)});
        const options=[{value:"",label:labels.placeholder},...visible];
        const signature=JSON.stringify(options);
        if(signatures.get(select)!==signature){
            const fragment=select.ownerDocument.createDocumentFragment();
            for(const row of options){
                const option=select.ownerDocument.createElement("option");
                option.value=row.value;option.textContent=row.label;fragment.append(option);
            }
            select.replaceChildren(fragment);signatures.set(select,signature);
        }
        if(select.value!==selected)select.value=selected;
        return result;
    }
    root.PortalFilterControls=Object.freeze({searchOptions,renderSearchableSelect});
})(window);
