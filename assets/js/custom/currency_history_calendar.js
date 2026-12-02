/* Conversion routines reused from quick_packing_date_calendar.js (bundled jalaali-js v1.1.0, MIT). */
(function (scope) {
'use strict';
function toJalaali(a,i,d){return"[object Date]"===Object.prototype.toString.call(a)&&(d=a.getDate(),i=a.getMonth()+1,a=a.getFullYear()),d2j(g2d(a,i,d))}function toGregorian(a,i,d){return d2g(j2d(a,i,d))}function isValidJalaaliDate(a,i,d){return a>=-61&&a<=3177&&i>=1&&i<=12&&d>=1&&d<=jalaaliMonthLength(a,i)}function isLeapJalaaliYear(a){return 0===jalCal(a).leap}function jalaaliMonthLength(a,i){return i<=6?31:i<=11||isLeapJalaaliYear(a)?30:29}function jalCal(a){var i,d,t,l,r,n,e=[-61,9,38,199,426,686,756,818,1111,1181,1210,1635,2060,2097,2192,2262,2324,2394,2456,3178],o=e.length,v=a+621,g=-14,u=e[0];if(a<u||a>=e[o-1])throw new Error("Invalid Jalaali year "+a);for(n=1;n<o&&(d=(i=e[n])-u,!(a<i));n+=1)g=g+8*div(d,33)+div(mod(d,33),4),u=i;return g=g+8*div(r=a-u,33)+div(mod(r,33)+3,4),4===mod(d,33)&&d-r==4&&(g+=1),l=20+g-(div(v,4)-div(3*(div(v,100)+1),4)-150),d-r<6&&(r=r-d+33*div(d+4,33)),-1===(t=mod(mod(r+1,33)-1,4))&&(t=4),{leap:t,gy:v,march:l}}function j2d(a,i,d){var t=jalCal(a);return g2d(t.gy,3,t.march)+31*(i-1)-div(i,7)*(i-7)+d-1}function d2j(a){var i,d=d2g(a).gy,t=d-621,l=jalCal(t);if((i=a-g2d(d,3,l.march))>=0){if(i<=185)return{jy:t,jm:1+div(i,31),jd:mod(i,31)+1};i-=186}else t-=1,i+=179,1===l.leap&&(i+=1);return{jy:t,jm:7+div(i,30),jd:mod(i,30)+1}}function g2d(a,i,d){var t=div(1461*(a+div(i-8,6)+100100),4)+div(153*mod(i+9,12)+2,5)+d-34840408;return t=t-div(3*div(a+100100+div(i-8,6),100),4)+752}function d2g(a){var i,d,t,l;return i=(i=4*a+139361631)+4*div(3*div(4*a+183187720,146097),4)-3908,d=5*div(mod(i,1461),4)+308,t=div(mod(d,153),5)+1,l=mod(div(d,153),12)+1,{gy:div(i,1461)-100100+div(8-l,6),gm:l,gd:t}}function div(a,i){return~~(a/i)}function mod(a,i){return a-~~(a/i)*i}

const pad=n=>String(n).padStart(2,'0');
function format(j){return [j.jy,pad(j.jm),pad(j.jd)].join('/');}
function parse(value){
    const digits=String(value||'').replace(/[۰-۹]/g,c=>String(c.charCodeAt(0)-1776)).replace(/[٠-٩]/g,c=>String(c.charCodeAt(0)-1632)).trim();
    const m=/^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$/.exec(digits);
    if(!m)return null;
    const [y,mo,d]=m.slice(1).map(Number);
    if(y>=1900&&y<2200){
        const date=new Date(Date.UTC(y,mo-1,d));
        if(date.getUTCMonth()!==mo-1||date.getUTCDate()!==d)return null;
        return toJalaali(y,mo,d);
    }
    return y>=1200&&y<=1600&&isValidJalaaliDate(y,mo,d)?{jy:y,jm:mo,jd:d}:null;
}
function monthOffset(y,m){
    const g=toGregorian(y,m,1);
    return (new Date(Date.UTC(g.gy,g.gm-1,g.gd)).getUTCDay()+1)%7;
}
function shift(y,m,delta){
    const n=y*12+m-1+delta;
    return {jy:Math.floor(n/12),jm:n%12+1};
}
function createPicker(page,t){
    // Only one popup per page, even if an initializer is called twice.
    if(page._historyJalaliPicker)return page._historyJalaliPicker;
    const popup=document.createElement('div');
    popup.id='history-jalali-popup';
    popup.className='history-jalali-popup';
    popup.setAttribute('role','dialog');
    popup.hidden=true;
    document.body.appendChild(popup);
    let active=null,shown=null;
    const inputs=new Set();
    function today(){
        const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Tehran',year:'numeric',month:'numeric',day:'numeric'}).formatToParts(new Date());
        const n=k=>Number(parts.find(p=>p.type===k).value);
        return toJalaali(n('year'),n('month'),n('day'));
    }
    function close(){
        if(active)active.setAttribute('aria-expanded','false');
        active=null;popup.hidden=true;
    }
    function place(){
        if(!active)return;
        const r=active.getBoundingClientRect(),w=popup.offsetWidth,h=popup.offsetHeight;
        popup.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left))+'px';
        popup.style.top=Math.max(8,Math.min(innerHeight-h-8,r.bottom+h+6>innerHeight?r.top-h-6:r.bottom+6))+'px';
    }
    function choose(j){
        if(!active)return;
        const input=active;
        input.value=j?format(j):'';
        close();
        input.dispatchEvent(new Event('input',{bubbles:true}));
        input.dispatchEvent(new Event('change',{bubbles:true}));
    }
    function button(parent,label,aria,fn){
        const b=document.createElement('button');b.type='button';b.textContent=label;b.setAttribute('aria-label',aria);b.addEventListener('click',fn);parent.append(b);return b;
    }
    function move(delta){
        const next=shift(shown.jy,shown.jm,delta);
        if(next.jy>=1200&&next.jy<=1600){shown=next;render();}
    }
    function render(){
        popup.replaceChildren();
        const english=document.documentElement.lang==='en'||localStorage.getItem('Dason-language')==='en';
        const months=english?['Farvardin','Ordibehesht','Khordad','Tir','Mordad','Shahrivar','Mehr','Aban','Azar','Dey','Bahman','Esfand']:['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند'];
        popup.dir=english?'ltr':'rtl';
        popup.setAttribute('aria-label',t('currency_history_open_calendar'));
        const header=document.createElement('div');header.className='history-calendar-head';
        button(header,'‹',t('currency_history_prev_month'),()=>move(-1));
        const month=document.createElement('select');
        month.className='form-select form-select-sm history-calendar-month';
        month.setAttribute('aria-label',t('currency_history_calendar_month'));
        months.forEach((name,index)=>{
            const option=document.createElement('option');
            option.value=String(index+1);option.textContent=name;month.append(option);
        });
        month.value=String(shown.jm);
        const year=document.createElement('select');
        year.className='form-select form-select-sm history-calendar-year';
        year.setAttribute('aria-label',t('currency_history_calendar_year'));
        // Keep the entire supported calendar range directly selectable.
        for(let y=1600;y>=1200;y--){
            const option=document.createElement('option');
            option.value=String(y);option.textContent=String(y);year.append(option);
        }
        year.value=String(shown.jy);
        function selectPeriod(){
            const focused=document.activeElement===year?'history-calendar-year':'history-calendar-month';
            shown={jy:Number(year.value),jm:Number(month.value)};
            render();
            popup.querySelector('.'+focused).focus();
        }
        month.addEventListener('change',selectPeriod);
        year.addEventListener('change',selectPeriod);
        header.append(month,year);
        button(header,'›',t('currency_history_next_month'),()=>move(1));
        popup.append(header);
        const grid=document.createElement('div');grid.className='history-calendar-grid';
        (english?['Sa','Su','Mo','Tu','We','Th','Fr']:['ش','ی','د','س','چ','پ','ج']).forEach(day=>{const s=document.createElement('span');s.textContent=day;grid.append(s);});
        for(let i=0;i<monthOffset(shown.jy,shown.jm);i++)grid.append(document.createElement('span'));
        const selected=parse(active.value),current=today();
        for(let d=1;d<=jalaaliMonthLength(shown.jy,shown.jm);d++){
            const j={jy:shown.jy,jm:shown.jm,jd:d};
            const b=button(grid,String(d),format(j),()=>choose(j));
            if(selected&&format(selected)===format(j)){b.classList.add('is-selected');b.setAttribute('aria-pressed','true');}
            if(format(current)===format(j))b.classList.add('is-today');
        }
        popup.append(grid);
        const foot=document.createElement('div');foot.className='history-calendar-foot';
        button(foot,t('currency_history_clear_filter'),t('currency_history_clear_filter'),()=>choose(null));
        button(foot,t('currency_history_today'),t('currency_history_today'),()=>choose(today()));
        popup.append(foot);popup.hidden=false;place();
    }
    function open(input){
        if(input.disabled)return;
        if(active===input&&!popup.hidden){place();return;}
        close();active=input;shown=parse(input.value)||today();
        input.setAttribute('aria-expanded','true');render();
    }
    document.addEventListener('pointerdown',e=>{
        if(!popup.hidden&&!popup.contains(e.target)&&!inputs.has(e.target)&&!e.target.closest('.history-calendar-open'))close();
    });
    document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
    window.addEventListener('resize',place);
    window.addEventListener('scroll',place,true);
    const picker={
        attach(input){
            if(inputs.has(input))return {open:()=>open(input),clear:()=>{if(active===input)close();input.value='';}};
            inputs.add(input);input.setAttribute('aria-haspopup','dialog');input.setAttribute('aria-controls',popup.id);input.setAttribute('aria-expanded','false');
            input.addEventListener('focus',()=>open(input));input.addEventListener('click',()=>open(input));
            return {open:()=>open(input),clear:()=>{if(active===input)close();input.value='';}};
        },
        close
    };
    page._historyJalaliPicker=picker;
    return picker;
}
const api={parse,format,monthOffset,shift,monthLength:jalaaliMonthLength,createPicker};
if(typeof module==='object'&&module.exports)module.exports=api;
else scope.CurrencyHistoryCalendar=api;
})(typeof window==='undefined'?null:window);
