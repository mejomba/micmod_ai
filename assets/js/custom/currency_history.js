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
    const count=Math.max(Math.min(total,2),Math.min(total,Math.round(v.count*factor)));
    const at=Math.max(0,Math.min(1,anchor));
    return viewport(total,v.start+at*(v.count-count),count);
}
function pan(total,v,delta){return viewport(total,v.start+delta,v.count);}
function period(total,days){const count=days==='all'?total:Math.min(total,Number(days));return viewport(total,total-count,count);}
function number(value){if(value===null||value===undefined||value==='')return null;const n=Number(value);return Number.isFinite(n)?n:null;}
function paths(rows,key,x,y){
    let d='',started=false;const dots=[];
    rows.forEach((row,i)=>{
        const value=number(row[key]);
        if(value===null){started=false;return;}
        const px=x(i),py=y(value);
        d+=(started?' L ':' M ')+px+' '+py;started=true;dots.push({x:px,y:py});
    });
    return {d,dots};
}
if(typeof module==='object'&&module.exports){module.exports={viewport,zoom,pan,period,number,paths};return;}
function init(){
    const host=document.getElementById('history-chart'),data=document.getElementById('history-data');
    if(!host||!data)return;
    const rows=JSON.parse(data.textContent),info=document.getElementById('history-hover'),range=document.getElementById('history-chart-range');
    const strings=document.getElementById('history-ui-strings');
    const t=k=>strings.querySelector('[data-key="'+k+'"]').textContent.trim();
    const pair=document.getElementById('history-chart-pair'),form=document.getElementById('history-range-form');
    pair.addEventListener('change',()=>{
        // Use the existing GET flow: chart, summary and table all switch
        // together. This cannot initiate TGJU synchronization.
        const params=new URLSearchParams(new FormData(form));
        params.set('currency',pair.value);
        window.location.assign(window.location.pathname+'?'+params.toString());
    });
    const total=rows.length;
    let v=period(total,'all'),hover=null,drag=null,frame=0,activePeriod='all';
    const series=[{key:'portal',color:'#3699ff',label:()=>t('currency_history_portal')},{key:'market',color:'#0a996e',label:()=> 'TGJU'}];
    const visible=new Set(series.map(s=>s.key));
    const fmt=n=>n===null?'—':new Intl.NumberFormat(undefined,{maximumFractionDigits:4}).format(n);
    const ns='http://www.w3.org/2000/svg';
    let svg=null,plot=null,geo=null;
    function el(tag,attrs,parent){
        const n=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([k,val])=>n.setAttribute(k,val));parent.append(n);return n;
    }
    function drawHover(i){
        if(!geo||!plot||i===null||i<0||i>=v.count)return;
        const row=rows[v.start+i],px=geo.x(i);
        geo.cursor.setAttribute('x1',px);geo.cursor.setAttribute('x2',px);geo.cursor.setAttribute('opacity','.65');
        info.textContent=row.jalali+' | '+t('currency_history_portal')+': '+fmt(number(row.portal))+
            (row.carried?' ('+t('currency_history_chart_carried')+')':'')+' | TGJU: '+fmt(number(row.market))+
            ' | Δ: '+(number(row.percent)===null?'—':fmt(number(row.percent))+'%');
    }
    function render(){
        frame=0;host.replaceChildren();geo=null;plot=null;svg=null;
        const subset=rows.slice(v.start,v.start+v.count);
        range.textContent=subset.length?t('currency_history_chart_range_label')+': '+subset[0].jalali+' — '+subset[subset.length-1].jalali:'';
        document.querySelectorAll('[data-history-period]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.historyPeriod===activePeriod)));
        const values=subset.flatMap(row=>series.filter(s=>visible.has(s.key)).map(s=>number(row[s.key]))).filter(n=>n!==null);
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
            el('path',{d:p.d,fill:'none',stroke:s.color,'stroke-width':2,'stroke-linejoin':'round'},svg);
            // Retain isolated samples even at long zoom levels.
            p.dots.forEach(dot=>el('circle',{cx:dot.x,cy:dot.y,r:subset.length>160?1.2:2.6,fill:s.color},svg));
        });
        const cursor=el('line',{x1:left,x2:left,y1:top,y2:h-bottom,stroke:'currentColor',opacity:0,'stroke-dasharray':'4 4'},svg);
        plot=el('rect',{x:left,y:top,width:pw,height:ph,fill:'transparent',class:'history-plot-hit'},svg);
        geo={left,pw,x,cursor};
        if(hover!==null)drawHover(Math.min(v.count-1,hover));
        // Pointer handlers live on the stable host so rerendering during drag
        // cannot lose pointer capture.
    }
    function requestDraw(){if(!frame)frame=requestAnimationFrame(render);}
    function setView(next,preset=null){v=next;activePeriod=preset;hover=null;info.textContent='';requestDraw();}
    function position(e){
        if(!svg||!geo)return null;
        const matrix=svg.getScreenCTM();if(!matrix)return null;
        const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;
        const x=p.matrixTransform(matrix.inverse()).x;
        return Math.max(0,Math.min(1,(x-geo.left)/geo.pw));
    }
    host.addEventListener('wheel',e=>{
        if(!e.target.closest('.history-plot-hit')||total<2)return;
        e.preventDefault();const p=position(e);if(p!==null)setView(zoom(total,v,e.deltaY<0?.8:1.25,p));
    },{passive:false});
    host.addEventListener('pointerdown',e=>{
        if(!e.target.closest('.history-plot-hit')||e.button!==0||!geo)return;
        drag={id:e.pointerId,x:e.clientX,view:{...v},width:plot.getBoundingClientRect().width||1};
        host.setPointerCapture(e.pointerId);
    });
    host.addEventListener('pointermove',e=>{
        if(drag&&drag.id===e.pointerId){
            setView(pan(total,drag.view,-(e.clientX-drag.x)/drag.width*Math.max(1,drag.view.count-1)));return;
        }
        if(!e.target.closest('.history-plot-hit'))return;
        const p=position(e);if(p===null||!v.count)return;hover=Math.round(p*(v.count-1));drawHover(hover);
    });
    function end(e){if(drag&&drag.id===e.pointerId){drag=null;if(host.hasPointerCapture(e.pointerId))host.releasePointerCapture(e.pointerId);}}
    host.addEventListener('pointerup',end);host.addEventListener('pointercancel',end);host.addEventListener('lostpointercapture',()=>{drag=null;});
    host.addEventListener('pointerleave',()=>{if(!drag){hover=null;if(geo)geo.cursor.setAttribute('opacity','0');}});
    const bind=(id,fn)=>document.getElementById(id).addEventListener('click',fn);
    bind('history-zoom-in',()=>setView(zoom(total,v,.8)));
    bind('history-zoom-out',()=>setView(zoom(total,v,1.25)));
    bind('history-pan-back',()=>setView(pan(total,v,-Math.max(1,v.count/4))));
    bind('history-pan-forward',()=>setView(pan(total,v,Math.max(1,v.count/4))));
    bind('history-chart-reset',()=>setView(period(total,'all'),'all'));
    document.querySelectorAll('[data-history-period]').forEach(b=>b.addEventListener('click',()=>setView(period(total,b.dataset.historyPeriod),b.dataset.historyPeriod)));
    document.querySelectorAll('.history-series-toggle').forEach(input=>input.addEventListener('change',()=>{
        if(input.checked)visible.add(input.dataset.series);
        else if(visible.size>1)visible.delete(input.dataset.series);
        else{input.checked=true;info.textContent=t('currency_history_chart_select_one');return;}
        hover=null;info.textContent='';requestDraw();
    }));
    new MutationObserver(requestDraw).observe(strings,{subtree:true,characterData:true,childList:true});
    if(typeof ResizeObserver==='function')new ResizeObserver(entries=>{
        const width=entries[0].contentRect.width;
        if(width!==host._historyWidth){host._historyWidth=width;requestDraw();}
    }).observe(host);
    else window.addEventListener('resize',requestDraw);
    render();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})(typeof window==='undefined'?null:window);
