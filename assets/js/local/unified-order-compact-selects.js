/* Order workspace only. The original select remains the single value/option
 * source, and every user selection emits at most one native change event.
 * No table, facet or saved-state requests originate in this component. */
(function(root){
    "use strict";
    function mount(host,selector="#uofQuick, #uofPanel select.form-select"){
        if(!host||!root.MutationObserver)return {refresh(){},close(){},focus(select){select?.focus();}};
        const doc=host.ownerDocument,entries=new Map();
        let opened=null;
        const make=(tag,cls)=>{const node=doc.createElement(tag);node.className=cls;return node;};
        function close(){
            if(!opened)return;
            const entry=opened;opened=null;
            entry.list.hidden=true;entry.button.setAttribute("aria-expanded","false");
            entry.button.removeAttribute("aria-activedescendant");
            entry.wrap.classList.remove("uof-select-open");
            entry.active=-1;entry.typed="";
        }
        function position(entry){
            if(!entry.wrap.getClientRects().length){close();return;}
            const rect=entry.button.getBoundingClientRect();
            const viewport=root.visualViewport;
            const top=viewport?.offsetTop||0,bottom=top+(viewport?.height||root.innerHeight);
            const below=Math.max(0,bottom-rect.bottom-12),above=Math.max(0,rect.top-top-12);
            const up=below<224&&above>below;
            const room=up?above:below;
            if(room<24){close();return;}
            entry.wrap.classList.toggle("uof-select-up",up);
            entry.list.style.setProperty("--uof-options-height",Math.min(224,Math.floor(room))+"px");
        }
        function disabled(option){return option.disabled||(option.parentElement?.tagName==="OPTGROUP"&&option.parentElement.disabled);}
        function highlight(entry,index,scroll=true){
            const options=[...entry.select.options];
            if(index<0||index>=options.length||disabled(options[index]))return;
            entry.active=index;entry.activeValue=options[index].value;
            [...entry.list.children].forEach((row,i)=>row.classList.toggle("is-active",i===index));
            const row=entry.list.children[index];
            if(!row)return;
            entry.button.setAttribute("aria-activedescendant",row.id);
            if(scroll){
                // Scroll only the popup, never the outer panel or page.
                const a=row.offsetTop,b=a+row.offsetHeight;
                if(a<entry.list.scrollTop)entry.list.scrollTop=a;
                else if(b>entry.list.scrollTop+entry.list.clientHeight)entry.list.scrollTop=b-entry.list.clientHeight;
            }
        }
        function refreshOne(entry){
            const {select,button,list,label,value,wrap}=entry;
            const options=[...select.options];
            const selected=select.selectedIndex;
            value.textContent=options[selected]?.textContent||"—";
            button.disabled=select.disabled||!options.length;
            const invalid=select.getAttribute("aria-invalid");
            if(invalid)button.setAttribute("aria-invalid",invalid);else button.removeAttribute("aria-invalid");
            const described=select.getAttribute("aria-describedby");
            if(described)button.setAttribute("aria-describedby",described);else button.removeAttribute("aria-describedby");
            if(label)button.setAttribute("aria-labelledby",label.id+" "+value.id);
            else button.setAttribute("aria-labelledby",value.id);
            if(opened===entry&&(button.disabled||!wrap.getClientRects().length)){close();return;}
            const signature=JSON.stringify(options.map((o,i)=>[o.value,o.textContent,disabled(o),i===selected]));
            if(signature!==entry.signature){
                const previous=entry.activeValue;
                entry.signature=signature;
                const fragment=doc.createDocumentFragment();
                options.forEach((option,index)=>{
                    const row=make("div","uof-select-option");
                    row.id=list.id+"-"+index;row.dataset.optionIndex=String(index);
                    row.setAttribute("role","option");
                    row.setAttribute("aria-selected",String(index===selected));
                    if(disabled(option))row.setAttribute("aria-disabled","true");
                    row.textContent=option.textContent;fragment.append(row);
                });
                list.replaceChildren(fragment);
                if(opened===entry){
                    let index=options.findIndex(o=>o.value===previous&&!disabled(o));
                    if(index<0)index=selected>=0&&!disabled(options[selected])?selected:options.findIndex(o=>!disabled(o));
                    highlight(entry,index);
                }
            }
        }
        function open(entry){
            if(entry.button.disabled)return;
            if(opened===entry){close();return;}
            close();opened=entry;entry.list.hidden=false;
            entry.wrap.classList.add("uof-select-open");
            entry.button.setAttribute("aria-expanded","true");
            refreshOne(entry);if(opened!==entry)return;
            position(entry);if(opened!==entry)return;
            const options=[...entry.select.options];
            const selected=entry.select.selectedIndex;
            const index=selected>=0&&!disabled(options[selected])?selected:options.findIndex(o=>!disabled(o));
            entry.activeValue=options[index]?.value;highlight(entry,index);
        }
        function move(entry,step,edge){
            const options=[...entry.select.options];
            let index=edge==="first"?-1:edge==="last"?options.length:entry.active;
            do{index+=step;}while(index>=0&&index<options.length&&disabled(options[index]));
            if(index>=0&&index<options.length){entry.activeValue=options[index].value;highlight(entry,index);}
        }
        function choose(entry,index){
            const option=entry.select.options[index];
            if(!option||disabled(option)||entry.select.disabled)return;
            const changed=entry.select.selectedIndex!==index;
            close();
            if(changed){
                entry.select.selectedIndex=index;
                entry.select.dispatchEvent(new root.Event("change",{bubbles:true}));
            }
            refreshOne(entry);
            if(entry.wrap.getClientRects().length&&!entry.button.disabled)entry.button.focus({preventScroll:true});
        }
        for(const select of host.querySelectorAll(selector)){
            if(!select.id||select.multiple||select.size>1||select.dataset.uofCompact)continue;
            const wrap=make("div","uof-select-shell");
            const button=make("button","uof-select-trigger form-select");button.type="button";
            button.id=select.id+"-compact";button.setAttribute("role","combobox");
            button.setAttribute("aria-haspopup","listbox");button.setAttribute("aria-expanded","false");
            const value=make("span","uof-select-value");value.id=button.id+"-value";
            const arrow=make("span","uof-select-arrow");arrow.setAttribute("aria-hidden","true");
            button.append(value,arrow);
            const list=make("div","uof-select-options");list.id=select.id+"-options";
            list.setAttribute("role","listbox");list.hidden=true;
            button.setAttribute("aria-controls",list.id);
            const label=select.labels?.[0]||null;
            if(label){if(!label.id)label.id=select.id+"-label";list.setAttribute("aria-labelledby",label.id);}
            else list.setAttribute("aria-labelledby",value.id);
            select.before(wrap);wrap.append(select,button,list);
            select.dataset.uofCompact="1";select.hidden=true;select.tabIndex=-1;select.setAttribute("aria-hidden","true");
            const entry={select,wrap,button,list,label,value,signature:null,active:-1,activeValue:null,typed:"",typedAt:0};
            entries.set(select,entry);
            if(label)label.addEventListener("click",event=>{
                if(wrap.contains(event.target))return;
                event.preventDefault();button.focus();
            });
            button.addEventListener("click",event=>{event.preventDefault();event.stopPropagation();open(entry);});
            button.addEventListener("keydown",event=>{
                const key=event.key;
                if(key==="Escape"&&opened===entry){
                    event.preventDefault();event.stopPropagation();close();return;
                }
                if(key==="Tab"){if(opened===entry)close();return;}
                if(["ArrowDown","ArrowUp","Home","End","Enter"," "].includes(key)){
                    event.preventDefault();event.stopPropagation();
                    if(opened!==entry){open(entry);return;}
                    if(key==="Enter"||key===" "){choose(entry,entry.active);return;}
                    move(entry,key==="ArrowUp"||key==="End"?-1:1,key==="Home"?"first":key==="End"?"last":null);
                }else if(key.length===1&&!event.ctrlKey&&!event.altKey&&!event.metaKey){
                    event.preventDefault();event.stopPropagation();
                    if(opened!==entry)open(entry);
                    if(opened!==entry)return;
                    const now=Date.now();entry.typed=(now-entry.typedAt<650?entry.typed:"")+key.toLocaleLowerCase();
                    entry.typedAt=now;
                    const options=[...select.options],index=options.findIndex(o=>!disabled(o)&&o.textContent.trim().toLocaleLowerCase().startsWith(entry.typed));
                    if(index>=0){entry.activeValue=options[index].value;highlight(entry,index);}
                }
            });
            list.addEventListener("mousedown",event=>event.preventDefault());
            list.addEventListener("click",event=>{
                event.stopPropagation();
                const row=event.target.closest("[data-option-index]");
                if(row&&list.contains(row))choose(entry,Number(row.dataset.optionIndex));
            });
            button.addEventListener("blur",event=>{
                // Touch option clicks may temporarily move focus to the body
                // without a relatedTarget. Outside pointerdown and Tab
                // already close the list; don't swallow a touch selection.
                if(opened===entry&&event.relatedTarget&&!wrap.contains(event.relatedTarget))close();
            });
            select.addEventListener("change",()=>refreshOne(entry));
            // Option text/counts, dynamic expert choices and disabled state are
            // mirrored automatically; programmatic value assignments use refresh().
            new root.MutationObserver(()=>refreshOne(entry)).observe(select,{
                subtree:true,childList:true,characterData:true,attributes:true,
                attributeFilter:["disabled","selected","label","value","aria-invalid","aria-describedby"]
            });
            refreshOne(entry);
        }
        doc.addEventListener("pointerdown",event=>{if(opened&&!opened.wrap.contains(event.target))close();},true);
        const reposition=()=>{if(opened)position(opened);};
        root.addEventListener("resize",reposition);
        root.visualViewport?.addEventListener("resize",reposition);
        root.visualViewport?.addEventListener("scroll",reposition);
        doc.addEventListener("scroll",event=>{if(opened&&!opened.list.contains(event.target))position(opened);},true);
        return {refresh(){for(const entry of entries.values())refreshOne(entry);},close,
            focus(select){const entry=entries.get(select);if(entry){refreshOne(entry);entry.button.focus();}else select?.focus();}};
    }
    root.PortalOrderCompactSelects=Object.freeze({mount});
})(window);
