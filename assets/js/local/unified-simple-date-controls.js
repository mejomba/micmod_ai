/* Attach the existing dual-calendar picker to a shared simple-list state. */
(function(root){
    "use strict";
    function mount(host,state,labels,language,keys=["created_from","created_to"]){
        const workspace=host.hasAttribute("data-simple-workspace");
        const fields=keys.map(key=>{
            const input=host.querySelector('[data-uf-field="'+key+'"]');
            if(!input)throw Error("Missing date field");
            const display=document.createElement("button"),equivalent=document.createElement("small");
            display.type="button";display.className=workspace?"uof-date-button":"uf-input";
            display.setAttribute("aria-label",labels[key][language]);
            equivalent.className=workspace?"uof-date-equivalent":"text-muted";input.after(display,equivalent);
            if(workspace){display.setAttribute("aria-haspopup","dialog");display.setAttribute("aria-expanded","false");input.dir="ltr";equivalent.dir="ltr";}
            return {input,display,equivalent};
        });
        const dates=document.createElement("div");dates.className=workspace?"uof-calendar-choice uof-simple-calendar":"uf-toolbar";
        const segment=document.createElement("div");segment.className="uof-segment";
        const buttons=["jalali","gregorian"].map(mode=>{
            const button=document.createElement("button");button.type="button";button.className=workspace?"":"uf-button";
            button.dataset.paymentCalendar=mode;
            button.textContent=mode==="jalali"?(language==="fa"?"شمسی":"Jalali"):(language==="fa"?"میلادی":"Gregorian");
            (workspace?segment:dates).append(button);return button;
        });
        const hint=document.createElement("small");hint.textContent=language==="fa"?"بازه نسبی یا تاریخ ثابت را انتخاب کنید؛ نه هر دو.":"Choose a relative period or fixed dates, not both.";
        if(workspace){dates.append(segment,hint);host.querySelector("[data-simple-date-group] .uof-fields").before(dates);}
        else{dates.append(hint);host.querySelector(".uf-fields").before(dates);}
        const calendar=TradePaymentCalendar.setup(()=>{},{
            fields,buttons,language:()=>language,
            today:()=>{
                const parts=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Tehran",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(p=>[p.type,p.value]));
                return parts.year+"-"+parts.month+"-"+parts.day;
            }
        });
        if(workspace){document.getElementById("tradePaymentCalendarPopup")?.classList.add("uf-order-calendar");
            host.addEventListener("portal:filter-panel-close",()=>calendar.close());}
        state.subscribe(()=>calendar.sync());
        return Object.assign(calendar,{translate(next){
            calendar.close();language=next;
            fields.forEach(({display},index)=>display.setAttribute("aria-label",labels[keys[index]][language]));
            buttons.forEach(button=>button.textContent=button.dataset.paymentCalendar==="jalali"?(language==="fa"?"شمسی":"Jalali"):(language==="fa"?"میلادی":"Gregorian"));
            hint.textContent=language==="fa"?"بازه نسبی یا تاریخ ثابت را انتخاب کنید؛ نه هر دو.":"Choose a relative period or fixed dates, not both.";
            calendar.sync();
        }});
    }
    const choices={
        today:{fa:"امروز",en:"Today"},yesterday:{fa:"دیروز",en:"Yesterday"},
        last7:{fa:"۷ روز گذشته",en:"Last 7 days"},last30:{fa:"۳۰ روز گذشته",en:"Last 30 days"},
        week_jalali:{fa:"هفته جاری (شمسی)",en:"Current week (Jalali)"},
        month_jalali:{fa:"ماه جاری (شمسی)",en:"Current month (Jalali)"},
        previous_month_jalali:{fa:"ماه قبل (شمسی)",en:"Previous month (Jalali)"},
        year_jalali:{fa:"سال جاری (شمسی)",en:"Current year (Jalali)"},
        week_gregorian:{fa:"هفته جاری (میلادی)",en:"Current week (Gregorian)"},
        month_gregorian:{fa:"ماه جاری (میلادی)",en:"Current month (Gregorian)"},
        previous_month_gregorian:{fa:"ماه قبل (میلادی)",en:"Previous month (Gregorian)"},
        year_gregorian:{fa:"سال جاری (میلادی)",en:"Current year (Gregorian)"}
    };
    function validate(values){
        if(values.created_period&&(values.created_from||values.created_to))return {created_period:"conflicting_date_range"};
        if(values.created_from&&values.created_to&&values.created_from>values.created_to)return {created_to:"reversed_range"};
        return {};
    }
    function validateQuotation(values){
        const errors=validate(values);
        if(values.expiration_period&&(values.expiration_from||values.expiration_to))errors.expiration_period="conflicting_date_range";
        if(values.expiration_from&&values.expiration_to&&values.expiration_from>values.expiration_to)errors.expiration_to="reversed_range";
        if(values.expiration_presence==="no_expiration"&&(values.expiration_period||values.expiration_from||values.expiration_to))
            errors.expiration_presence="conflicting_date_range";
        return errors;
    }
    root.PortalSimpleDateControls=Object.freeze({mount,choices,validate,validateQuotation});
})(window);
