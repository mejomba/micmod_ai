/* Browser-only geometry/contrast checks at actual viewport sizes.
 * Run after the functional fixture; not a screenshot or real portal test. */
(function(root){
    "use strict";
    const visible=n=>!!n?.getClientRects().length;
    const rect=n=>n.getBoundingClientRect();
    function require(ok,msg){if(!ok)throw Error(msg);}
    // Bootstrap enables smooth scrolling by default. Geometry assertions must
    // run after the target is actually in view, not during an animation.
    async function centerControl(node){
        node.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
        await new Promise(resolve=>root.requestAnimationFrame(resolve));
        const r=rect(node);
        require(r.top>=-2&&r.bottom<=root.innerHeight+2,
            "control outside viewport after scroll: "+node.id+" "+JSON.stringify(r.toJSON()));
    }
    function popupGeometry(trigger,popup){
        const vv=root.visualViewport;
        return JSON.stringify({trigger:rect(trigger).toJSON(),
            anchor:rect(trigger.parentElement).toJSON(),popup:rect(popup).toJSON(),
            viewport:{width:root.innerWidth,height:root.innerHeight,
                offsetTop:vv?.offsetTop,heightVisual:vv?.height},scrollY:root.scrollY});
    }
    function rgb(value){
        const nums=value.match(/[\d.]+/g)?.slice(0,3).map(Number);
        require(nums?.length===3,"unexpected color "+value);
        return nums.map(c=>{const x=c/255;return x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4;});
    }
    const lum=value=>rgb(value).reduce((a,c,i)=>a+c*[.2126,.7152,.0722][i],0);
    const contrast=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);};
    function install(workspace,drawCount){
        root.portalVisualMatrix=async(lang,theme)=>{
            const before=drawCount();
            const filter=workspace.querySelector(".uof-toggle:not(.uof-saved-toggle)");
            const saved=workspace.querySelector(".uof-saved-toggle");
            const panel=workspace.querySelector(".uof-panel");
            const savedPanel=workspace.querySelector("#ufsPanel");
            const assertFits=region=>{
                const b=rect(region);
                for(const node of region.querySelectorAll("button,a,input:not([type=hidden]),select,summary")){
                    if(!visible(node))continue;
                    const r=rect(node);
                    require(r.left>=b.left-2&&r.right<=b.right+2,"horizontal overflow: "+(node.id||node.textContent.slice(0,50)));
                }
            };
            const switcher=document.querySelector('.language[data-lang="'+lang+'"]');
            require(switcher,"missing real language menu");
            switcher.click();
            document.body.removeAttribute("data-layout-mode");
            document.documentElement.setAttribute("data-bs-theme",theme);
            require(getComputedStyle(workspace).direction===(lang==="fa"?"rtl":"ltr"),"wrong direction");
            const styles=getComputedStyle(workspace);
            require(styles.backgroundColor===(theme==="dark"?"rgb(32, 43, 61)":"rgb(255, 255, 255)"),"wrong theme");
            require(contrast(styles.color,styles.backgroundColor)>=4.5,"workspace text contrast");
            const fg=getComputedStyle(filter).color;
            require(contrast(fg,getComputedStyle(filter).backgroundColor)>=4.5,"toggle contrast");
            if(!panel.hidden)filter.click();
            if(savedPanel&&!savedPanel.hidden)saved.click();
            assertFits(workspace);
            require(rect(workspace).width<=root.innerWidth+2,"workspace wider than viewport");
            // Exercise the toolbar quick dropdown in the collapsed workspace,
            // separately from the draft selector in the open filter panel.
            const quickTrigger=workspace.querySelector(".uof-toolbar .uof-quick .uof-select-trigger");
            if(quickTrigger){
                require(visible(quickTrigger)&&!quickTrigger.disabled,"quick toolbar selector unavailable");
                await centerControl(quickTrigger);
                quickTrigger.click();
                const list=document.getElementById(quickTrigger.getAttribute("aria-controls"));
                require(visible(list),"quick toolbar dropdown not visible");
                const r=rect(list),fits=r.top>=-2&&r.bottom<=root.innerHeight+2&&r.left>=-2&&r.right<=root.innerWidth+2;
                const geometry=fits?"":popupGeometry(quickTrigger,list);
                quickTrigger.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
                require(list.hidden&&panel.hidden,"quick Escape changed disclosure");
                require(fits,"quick toolbar dropdown overflow: "+geometry);
            }else if(workspace.querySelector("[data-simple-quick-select]"))require(false,"quick compact selector missing");
            filter.click();
            require(!panel.hidden,"filter panel hidden");
            assertFits(workspace);
            const select=[...panel.querySelectorAll(".uof-select-trigger")].find(n=>visible(n)&&!n.disabled);
            if(select){
                await centerControl(select);
                select.click();
                const list=document.getElementById(select.getAttribute("aria-controls"));
                require(visible(list),"dropdown not visible");
                const r=rect(list);
                const fits=r.top>=-2&&r.bottom<=root.innerHeight+2;
                const geometry=fits?"":popupGeometry(select,list);
                select.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
                require(list.hidden&&!panel.hidden,"Escape closed wrong panel");
                require(fits,"dropdown vertical overflow: "+geometry);
            }
            // Simple fixtures always have a calendar; Order's dependent date
            // controls may be hidden according to its current applied draft.
            const jalali=[...panel.querySelectorAll('[data-payment-calendar="jalali"]')].find(visible);
            let calendarChecked=false;
            if(jalali){
                const gregorian=[...panel.querySelectorAll('[data-payment-calendar="gregorian"]')].find(visible);
                const wasJalali=jalali.getAttribute("aria-pressed")==="true";
                if(!wasJalali)jalali.click();
                const date=[...panel.querySelectorAll(".uof-date-button")].find(visible);
                require(date,"Jalali field missing");
                await centerControl(date);date.click();
                const popup=document.getElementById("tradePaymentCalendarPopup");
                require(visible(popup),"calendar not visible");
                const r=rect(popup);
                require(r.left>=-2&&r.right<=root.innerWidth+2&&r.top>=-2&&r.bottom<=root.innerHeight+2,"calendar viewport overflow");
                require(getComputedStyle(popup).direction===(lang==="fa"?"rtl":"ltr"),"calendar direction");
                const previous=popup.querySelector('[data-calendar-step="-12"]');
                const next=popup.querySelector('[data-calendar-step="12"]');
                require(lang==="fa"?rect(previous).left>rect(next).left:rect(previous).left<rect(next).left,"calendar arrow sides");
                document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
                require(popup.hidden&&document.activeElement===date,"calendar Escape focus");
                if(!wasJalali)gregorian?.click();
                calendarChecked=true;
            }else require(!workspace.closest("[data-simple-workspace]"),"simple calendar absent");
            if(saved&&savedPanel){
                saved.click();require(panel.hidden&&!savedPanel.hidden,"disclosure exclusivity");
                assertFits(workspace);
                saved.focus();
                saved.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
                require(savedPanel.hidden&&document.activeElement===saved,"saved Escape focus");
            }else filter.click();
            require(drawCount()===before,"visual change drew table");
            return {language:lang,theme,width:root.innerWidth,height:root.innerHeight,closedHeight:Math.round(rect(workspace).height),calendarChecked};
        };
    }
    root.PortalFilterVisualMatrix=Object.freeze({install});
})(window);
