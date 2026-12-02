/* Currency history viewport; no extra chart or network dependency. */
(function(scope){
'use strict';
function viewport(total,start,count){
    if(total<=0)return {start:0,count:0};
    count=Math.max(1,Math.min(total,Math.round(count)));
    start=Math.max(0,Math.min(total-count,Math.round(start)));
    return {start,count};
}
function zoom(total,v,factor,anchor=.5){
    // Rounding must not trap a two/three-day window at the same size.
    const desired=factor<1?Math.floor(v.count*factor):Math.ceil(v.count*factor);
    const count=Math.max(Math.min(total,2),Math.min(total,desired));
    const at=Math.max(0,Math.min(1,anchor));
    return viewport(total,v.start+at*(v.count-count),count);
}
function pan(total,v,delta){return viewport(total,v.start+delta,v.count);}
function period(total,days){const count=days==='all'?total:Math.min(total,Number(days));return viewport(total,total-count,count);}
function visibleDates(rows,v){
    if(!v.count||!rows.length)return null;
    const first=rows[v.start],last=rows[v.start+v.count-1];
    return first&&last?{start:first.jalali,end:last.jalali}:null;
}
function presetStart(end,days){
    if(!Number.isInteger(days)||days<1||!weekdayKey(end))return null;
    const date=new Date(end+'T00:00:00Z');
    date.setUTCDate(date.getUTCDate()-days+1);
    return date.toISOString().slice(0,10);
}
function number(value){if(value===null||value===undefined||value==='')return null;const n=Number(value);return Number.isFinite(n)?n:null;}
const SERIES=[
    {key:'portal',color:'#3699ff',dash:'',labelKey:'currency_history_portal'},
    {key:'opening',color:'#9061d6',dash:'5 3',labelKey:'currency_history_market_rate_opening'},
    {key:'low',color:'#e05b55',dash:'2 3',labelKey:'currency_history_market_rate_low'},
    {key:'high',color:'#0a996e',dash:'',labelKey:'currency_history_market_rate_high'},
    {key:'closing',color:'#d18b16',dash:'8 3',labelKey:'currency_history_market_rate_closing'}
];
function normalizeVisible(keys){
    const allowed=Array.isArray(keys)?SERIES.filter(s=>keys.includes(s.key)).map(s=>s.key):[];
    return allowed.length?allowed:SERIES.map(s=>s.key);
}
function seriesValues(rows,visible){
    return rows.flatMap(row=>SERIES.filter(s=>visible.has(s.key)).map(s=>number(row[s.key]))).filter(n=>n!==null);
}
function paths(rows,key,x,y){
    let d='',started=false;const dots=[];
    rows.forEach((row,i)=>{
        const value=number(row[key]);
        if(value===null){started=false;return;}
        const px=x(i),py=y(value);
        const isolated=!started&&(i===rows.length-1||number(rows[i+1][key])===null);
        d+=(started?' L ':' M ')+px+' '+py;started=true;dots.push({x:px,y:py,isolated});
    });
    return {d,dots};
}
// ISO calendar dates must not be interpreted in the browser's local timezone.
function weekdayKey(day){
    if(typeof day!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(day))return null;
    const date=new Date(day+'T00:00:00Z');
    if(!Number.isFinite(date.getTime())||date.toISOString().slice(0,10)!==day)return null;
    return 'currency_history_chart_'+['sunday','monday','tuesday','wednesday','thursday','friday','saturday'][date.getUTCDay()];
}
function tooltipPosition(bounds,size,point){
    const margin=8,gap=14;
    const right=point.x+gap,left=point.x-size.width-gap;
    const x=right+size.width<=bounds.width-margin?right:left;
    const y=point.y+gap+size.height<=bounds.height-margin?point.y+gap:point.y-size.height-gap;
    return {left:Math.max(margin,Math.min(x,bounds.width-size.width-margin)),
            top:Math.max(margin,Math.min(y,bounds.height-size.height-margin))};
}
function signedPercent(value,format){
    const n=number(value);
    return n===null?'—':(n>0?'+':'')+format(n)+'%';
}
if(typeof module==='object'&&module.exports){module.exports={viewport,zoom,pan,period,number,paths,weekdayKey,tooltipPosition,signedPercent,visibleDates,presetStart,SERIES,normalizeVisible,seriesValues};return;}
function init(){
    const host=document.getElementById('history-chart'),data=document.getElementById('history-data');
    if(!host||!data)return;
    const rows=JSON.parse(data.textContent),info=document.getElementById('history-hover'),range=document.getElementById('history-chart-range');
    const stage=document.getElementById('history-chart-stage'),tip=document.getElementById('history-chart-tooltip');
    const notice=document.getElementById('history-chart-notice');
    const byId=id=>document.getElementById(id);
    const tipFields={weekday:byId('history-tip-weekday'),jalali:byId('history-tip-jalali'),gregorian:byId('history-tip-gregorian'),
        portal:byId('history-tip-portal'),market:byId('history-tip-market'),percent:byId('history-tip-percent'),carried:byId('history-tip-carried')};
    const strings=document.getElementById('history-ui-strings');
    const t=k=>strings.querySelector('[data-key="'+k+'"]').textContent.trim();
    const pair=document.getElementById('id_currency'),form=document.getElementById('history-range-form');
    const startInput=byId('id_start'),endInput=byId('id_end'),basisInput=byId('id_basis');
    function submitRange(){
        // Native GET only; the synchronization POST remains separate and explicit.
        form.requestSubmit();
    }
    pair.addEventListener('change',submitRange);
    basisInput.addEventListener('change',submitRange);
    byId('id_market_rate').addEventListener('change',submitRange);
    const marketLabel=()=> 'TGJU — '+t(host.dataset.marketLabelKey);
    const total=rows.length;
    let v=period(total,'all'),hover=null,hoverY=null,drag=null,frame=0,activePeriod='all';
    const series=SERIES.map(s=>({...s,label:()=>t(s.labelKey)}));
    const storageKey='currency-history-visible-series-v1';
    let saved=null;
    try{saved=JSON.parse(sessionStorage.getItem(storageKey));}catch(e){/* optional storage */}
    const visible=new Set(normalizeVisible(saved));
    const toggles=Array.from(document.querySelectorAll('.history-series-toggle'));
    const tipRows=Object.fromEntries(series.map(s=>[s.key,{
        row:tip.querySelector('[data-tip-series="'+s.key+'"]'),
        value:byId('history-tip-'+s.key)
    }]));
    function syncToggles(){
        toggles.forEach(input=>{input.checked=visible.has(input.dataset.series);});
        try{sessionStorage.setItem(storageKey,JSON.stringify([...visible]));}catch(e){/* optional storage */}
    }
    syncToggles();
    const fmt=n=>n===null?'—':new Intl.NumberFormat(undefined,{maximumFractionDigits:4}).format(n);
    const ns='http://www.w3.org/2000/svg';
    let svg=null,plot=null,geo=null;
    function el(tag,attrs,parent){
        const n=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,val])=>n.setAttribute(k,val));parent.append(n);return n;
    }
    function hideHover(){
        tip.hidden=true;hover=null;hoverY=null;info.textContent='';
        if(geo){
            geo.cursor.setAttribute('opacity','0');
            geo.horizontal.setAttribute('opacity','0');
            Object.values(geo.markers).forEach(marker=>marker.setAttribute('visibility','hidden'));
        }
    }
    function drawHover(i){
        if(!geo||!plot||i===null||i<0||i>=v.count)return;
        const row=rows[v.start+i],px=geo.x(i);
        geo.cursor.setAttribute('x1',px);geo.cursor.setAttribute('x2',px);geo.cursor.setAttribute('opacity','.65');
        if(hoverY!==null){
            const py=Math.max(geo.top,Math.min(geo.bottom,hoverY));
            geo.horizontal.setAttribute('y1',py);geo.horizontal.setAttribute('y2',py);geo.horizontal.setAttribute('opacity','.35');
        }
        series.forEach(s=>{
            const marker=geo.markers[s.key],value=number(row[s.key]);
            if(!visible.has(s.key)||value===null){marker.setAttribute('visibility','hidden');return;}
            marker.setAttribute('cx',px);marker.setAttribute('cy',geo.y(value));marker.setAttribute('visibility','visible');
        });
        const dayKey=weekdayKey(row.day);
        const weekday=dayKey?t(dayKey):'';
        tipFields.weekday.textContent=weekday;
        tipFields.jalali.textContent=row.jalali;
        tipFields.gregorian.textContent=row.day;
        series.forEach(s=>{
            tipRows[s.key].row.hidden=!visible.has(s.key);
            tipRows[s.key].value.textContent=fmt(number(row[s.key]));
        });
        tipFields.market.textContent=fmt(number(row.market));
        tipFields.carried.hidden=!visible.has('portal')||!row.carried;
        tipFields.percent.textContent=signedPercent(row.percent,fmt);
        const pct=number(row.percent);
        tipFields.percent.classList.toggle('history-percent-positive',pct!==null&&pct>0);
        tipFields.percent.classList.toggle('history-percent-negative',pct!==null&&pct<0);
        tip.dir=/^en/i.test(document.documentElement.lang||'')?'ltr':'rtl';
        tip.hidden=false;
        const rect=stage.getBoundingClientRect(),matrix=svg.getScreenCTM();
        if(matrix){
            const point=svg.createSVGPoint();point.x=px;point.y=hoverY===null?geo.top:Math.max(geo.top,Math.min(geo.bottom,hoverY));
            const client=point.matrixTransform(matrix);
            const pos=tooltipPosition({width:rect.width,height:rect.height},{width:tip.offsetWidth,height:tip.offsetHeight},{x:client.x-rect.left,y:client.y-rect.top});
            tip.style.left=pos.left+'px';tip.style.top=pos.top+'px';
        }
        info.textContent=weekday+' '+row.jalali+' | '+series.filter(s=>visible.has(s.key)).map(s=>
            s.label()+': '+tipRows[s.key].value.textContent+
            (s.key==='portal'&&row.carried?' ('+t('currency_history_chart_carried')+')':'')).join(' | ')+
            ' | '+marketLabel()+': '+tipFields.market.textContent+' | '+t('currency_history_chart_difference')+': '+tipFields.percent.textContent;
    }
    function render(){
        frame=0;host.replaceChildren();geo=null;plot=null;svg=null;tip.hidden=true;
        const subset=rows.slice(v.start,v.start+v.count);
        range.textContent=subset.length?t('currency_history_chart_range_label')+': '+subset[0].jalali+' — '+subset[subset.length-1].jalali:'';
        document.querySelectorAll('[data-history-period]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.historyPeriod===activePeriod)));
        const values=seriesValues(subset,visible);
        const w=Math.max(460,host.clientWidth||900),h=360,left=18,right=106,top=18,bottom=40,pw=w-left-right,ph=h-top-bottom;
        svg=el('svg',{viewBox:'0 0 '+w+' '+h,role:'img','aria-label':pair.options[pair.selectedIndex].text+' — '+t('currency_history_chart_range_label')},host);
        const min=values.length?Math.min(...values):0,max=values.length?Math.max(...values):1;
        const padding=Math.max((max-min)*.08,max*.005,1);
        const lo=Math.max(0,min-padding),hi=max+padding;
        const x=i=>left+(subset.length===1?.5:i/Math.max(1,subset.length-1))*pw;
        const y=n=>top+(hi-n)/(hi-lo)*ph;
        if(values.length){
            for(let i=0;i<=5;i++){
                const val=lo+(hi-lo)*i/5,py=y(val);
                el('line',{x1:left,x2:w-right,y1:py,y2:py,stroke:'currentColor',opacity:.12},svg);
                el('text',{x:w-right+8,y:py+4,fill:'currentColor','font-size':11},svg).textContent=fmt(Math.round(val));
            }
        }else{
            el('text',{x:w/2,y:h/2,'text-anchor':'middle',fill:'currentColor','font-size':13},svg).textContent=t('currency_history_chart_no_values');
        }
        const ticks=Math.min(Math.max(2,Math.floor(pw/104)),subset.length);
        for(let i=0;i<ticks;i++){
            const index=ticks===1?0:Math.round(i*(subset.length-1)/(ticks-1));
            const px=x(index);
            el('line',{x1:px,x2:px,y1:top,y2:h-bottom,stroke:'currentColor',opacity:.08},svg);
            el('text',{x:px,y:h-13,'text-anchor':'middle',fill:'currentColor','font-size':11},svg).textContent=subset[index].jalali;
        }
        series.filter(s=>visible.has(s.key)).forEach(s=>{
            const p=paths(subset,s.key,x,y);
            el('path',{d:p.d,fill:'none',stroke:s.color,'stroke-width':2,'stroke-linejoin':'round','stroke-dasharray':s.dash},svg);
            // Retain isolated samples even at long zoom levels.
            // Avoid thousands of SVG nodes for multi-year data while
            // retaining a point for each isolated observation.
            p.dots.forEach(dot=>{
                if(subset.length<=160||dot.isolated)
                    el('circle',{cx:dot.x,cy:dot.y,r:subset.length>160?1.8:2.6,fill:s.color},svg);
            });
        });
        const cursor=el('line',{x1:left,x2:left,y1:top,y2:h-bottom,stroke:'currentColor',opacity:0,'stroke-dasharray':'4 4'},svg);
        const horizontal=el('line',{x1:left,x2:w-right,y1:top,y2:top,stroke:'currentColor',opacity:0,'stroke-dasharray':'4 4'},svg);
        const markers={};
        series.forEach(s=>{markers[s.key]=el('circle',{r:5,fill:s.color,stroke:'var(--bs-body-bg, #fff)','stroke-width':2,visibility:'hidden'},svg);});
        plot=el('rect',{x:left,y:top,width:pw,height:ph,fill:'transparent',class:'history-plot-hit'},svg);
        geo={left,pw,x,y,cursor,horizontal,markers,top,bottom:h-bottom};
        if(hover!==null)drawHover(Math.min(v.count-1,hover));
        // Pointer handlers live on the stable host so rerendering during drag
        // cannot lose pointer capture.
    }
    function requestDraw(){if(!frame)frame=requestAnimationFrame(render);}
    function updateRangeFields(){
        const dates=visibleDates(rows,v);
        if(!dates)return;
        // Update only when the chart's actual viewport changes, never on a
        // resize, translation, hover or redraw while the user is typing.
        startInput.value=dates.start;
        endInput.value=dates.end;
    }
    function setView(next,preset=null){
        v=next;activePeriod=preset;updateRangeFields();hideHover();notice.hidden=true;requestDraw();
    }
    function position(e){
        if(!svg||!geo)return null;
        const matrix=svg.getScreenCTM();if(!matrix)return null;
        const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;
        const local=p.matrixTransform(matrix.inverse());
        return {fraction:Math.max(0,Math.min(1,(local.x-geo.left)/geo.pw)),y:local.y};
    }
    host.addEventListener('wheel',e=>{
        if(!e.target.closest('.history-plot-hit')||total<2)return;
        e.preventDefault();const p=position(e);if(p!==null)setView(zoom(total,v,e.deltaY<0?.8:1.25,p.fraction));
    },{passive:false});
    host.addEventListener('pointerdown',e=>{
        if(!e.target.closest('.history-plot-hit')||e.button!==0||!geo)return;
        hideHover();drag={id:e.pointerId,x:e.clientX,view:{...v},width:plot.getBoundingClientRect().width||1};
        host.setPointerCapture(e.pointerId);
    });
    host.addEventListener('pointermove',e=>{
        if(drag&&drag.id===e.pointerId){
            setView(pan(total,drag.view,-(e.clientX-drag.x)/drag.width*Math.max(1,drag.view.count-1)));return;
        }
        if(!e.target.closest('.history-plot-hit')){hideHover();return;}
        const p=position(e);if(p===null||!v.count)return;
        hover=Math.round(p.fraction*(v.count-1));hoverY=p.y;drawHover(hover);
    });
    function end(e){if(drag&&drag.id===e.pointerId){drag=null;if(host.hasPointerCapture(e.pointerId))host.releasePointerCapture(e.pointerId);}}
    host.addEventListener('pointerup',end);host.addEventListener('pointercancel',end);host.addEventListener('lostpointercapture',()=>{drag=null;});
    host.addEventListener('pointerleave',()=>{if(!drag)hideHover();});
    const bind=(id,fn)=>document.getElementById(id).addEventListener('click',fn);
    bind('history-zoom-in',()=>setView(zoom(total,v,.8)));
    bind('history-zoom-out',()=>setView(zoom(total,v,1.25)));
    bind('history-pan-back',()=>setView(pan(total,v,-Math.max(1,v.count/4))));
    bind('history-pan-forward',()=>setView(pan(total,v,Math.max(1,v.count/4))));
    bind('history-chart-reset',()=>setView(period(total,'all'),'all'));
    document.querySelectorAll('[data-history-period]').forEach(b=>b.addEventListener('click',()=>{
        const selected=b.dataset.historyPeriod,days=Number(selected);
        if(selected!=='all'&&days>total&&total){
            // A longer preset must actually load that many saved calendar
            // days instead of silently showing the original shorter range.
            const end=rows[total-1],start=presetStart(end.day,days);
            if(start){
                const calendar=window.CurrencyHistoryCalendar;
                const j=calendar&&calendar.parse(start);
                startInput.value=j?calendar.format(j):start;
                endInput.value=end.jalali;
                submitRange();
                return;
            }
        }
        setView(period(total,selected),selected);
    }));
    toggles.forEach(input=>input.addEventListener('change',()=>{
        if(input.checked)visible.add(input.dataset.series);
        else if(visible.size>1)visible.delete(input.dataset.series);
        else{input.checked=true;notice.textContent=t('currency_history_chart_select_one');notice.hidden=false;return;}
        syncToggles();hideHover();notice.hidden=true;requestDraw();
    }));
    bind('history-series-all',()=>{
        series.forEach(s=>visible.add(s.key));
        syncToggles();hideHover();notice.hidden=true;requestDraw();
    });
    new MutationObserver(requestDraw).observe(strings,{subtree:true,characterData:true,childList:true});
    if(typeof ResizeObserver==='function')new ResizeObserver(entries=>{
        const width=entries[0].contentRect.width;
        if(width!==host._historyWidth){host._historyWidth=width;requestDraw();}
    }).observe(host);
    else window.addEventListener('resize',requestDraw);
    updateRangeFields();
    render();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})(typeof window==='undefined'?null:window);
