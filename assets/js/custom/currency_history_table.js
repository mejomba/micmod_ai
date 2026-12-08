'use strict';

// Pure filter/sort functions shared by the browser and the dependency-free Node tests.
function normalizeDigits(value) {
    return String(value == null ? '' : value)
        .replace(/[۰-۹]/g, c => String(c.charCodeAt(0) - 1776))
        .replace(/[٠-٩]/g, c => String(c.charCodeAt(0) - 1632))
        .replace(/[\u200e\u200f\u061c]/g, '')
        .replace(/\u2212/g, '-').trim();
}

function decimal(value) {
    const s = normalizeDigits(value).replace(/[٬,\s]/g, '').replace(/٫/g, '.').replace(/[%٪]$/, '');
    const m = /^([+-]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))$/.exec(s);
    if (!m) return null;
    const whole = (m[2] || '0').replace(/^0+(?=\d)/, '');
    const fraction = (m[3] || m[4] || '').replace(/0+$/, '');
    return {negative: m[1] === '-' && (whole !== '0' || fraction !== ''), whole, fraction};
}

function compareDecimal(a,b) {
    if (a.negative !== b.negative) return a.negative ? -1 : 1;
    let cmp = a.whole.length - b.whole.length;
    if (!cmp) cmp = a.whole < b.whole ? -1 : a.whole > b.whole ? 1 : 0;
    if (!cmp) {
        const len = Math.max(a.fraction.length,b.fraction.length);
        const x = a.fraction.padEnd(len,'0'), y = b.fraction.padEnd(len,'0');
        cmp = x < y ? -1 : x > y ? 1 : 0;
    }
    return cmp === 0 ? 0 : (a.negative ? -cmp : cmp);
}

function sortNumeric(a,b,direction) {
    const x=decimal(a),y=decimal(b);
    if (!x || !y) return x ? -1 : y ? 1 : 0;
    return direction * compareDecimal(x,y);
}

function dateKey(value,kind) {
    const m=/^(\d{4})[/-](\d{1,2})[/-](\d{1,2})$/.exec(normalizeDigits(value));
    if (!m) return null;
    const [y,mo,d]=m.slice(1).map(Number);
    if (mo<1 || mo>12 || d<1 || d>31) return null;
    if (kind==='gregorian') {
        if (y<1900 || y>=2200) return null;
        const day=new Date(Date.UTC(y,mo-1,d));
        if (day.getUTCMonth()!==mo-1 || day.getUTCDate()!==d) return null;
    } else if (y<1300 || y>=1600 || (mo>6 && d>30)) return null;
    return [m[1],String(mo).padStart(2,'0'),String(d).padStart(2,'0')].join('-');
}

function compileFilter(value,kind) {
    const raw=normalizeDigits(value);
    if (!raw) return {valid:true,match:()=>true};
    if (kind!=='number') {
        const key=dateKey(raw,kind);
        return {valid:key!==null,match:v=>key!==null && dateKey(v,kind)===key};
    }
    const parts=/^(>=|<=|>|<|=)?\s*(.+)$/.exec(raw);
    const target=parts && decimal(parts[2]);
    if (!target) return {valid:false,match:()=>false};
    const op=parts[1] || '=';
    return {valid:true,match:v=>{
        const parsed=decimal(v);
        if (!parsed) return false;
        const c=compareDecimal(parsed,target);
        return op==='>'?c>0:op==='<'?c<0:op==='>='?c>=0:op==='<='?c<=0:c===0;
    }};
}

function rowMatches(values,filters) {return filters.every((f,i)=>f.match(values[i]));}

if (typeof module === 'object' && module.exports) {
    module.exports = {normalizeDigits, decimal, compareDecimal, sortNumeric, dateKey, compileFilter, rowMatches};
} else {
    document.addEventListener('DOMContentLoaded', initHistoryPage);
}

function initHistoryPage() {
    const page=document.getElementById('currency-history-page');
    if (!page) return;
    const $table=window.currencyHistoryTableJQuery || window.jQuery;
    const strings=document.getElementById('history-ui-strings');
    const t=key=>strings.querySelector('[data-key="'+key+'"]').textContent.trim();
    const byId=id=>document.getElementById(id);
    const filters=Array.from(page.querySelectorAll('.history-filter'));
    const tableNode=byId('history-details-table');
    const pickerClear=new Map(), pickerOpen=new Map();
    const calendarWarning=byId('history-calendar-warning');
    let table=null, compiled=[];
    let filterTimer;
    function applyFilters() {
        compiled=filters.map(input=>{
            const f=compileFilter(input.value,input.dataset.kind);
            input.classList.toggle('is-invalid',!f.valid);
            input.setAttribute('aria-invalid',String(!f.valid));
            if (!f.valid) input.title=t('currency_history_invalid_filter');
            else input.removeAttribute('title');
            return f;
        });
        if (table) table.draw();
    }
    function scheduleFilter() {
        clearTimeout(filterTimer);
        filterTimer=setTimeout(applyFilters,120);
    }
    function changed(input) {
        input.dispatchEvent(new Event('change',{bubbles:true}));
    }
    // The portal reloads jQuery after django-jalali. Reuse Quick Packing's
    // calendar conversion routines in an isolated, dependency-free popup.
    const jalali=window.CurrencyHistoryCalendar && window.CurrencyHistoryCalendar.createPicker(page,t);
    page.querySelectorAll('.history-jalali-picker').forEach(input=>{
        if(!jalali){calendarWarning.hidden=false;return;}
        const picker=jalali.attach(input);
        pickerClear.set(input,picker.clear);
        pickerOpen.set(input,picker.open);
    });
    page.querySelectorAll('.history-gregorian-picker').forEach(input=>{
        try {
            if (typeof window.flatpickr!=='function') throw Error('Gregorian picker unavailable');
            input.addEventListener('focus',()=>{if(jalali)jalali.close();});
            const fp=window.flatpickr(input,{dateFormat:'Y-m-d',allowInput:true,disableMobile:true,
                onChange:()=>changed(input)});
            pickerClear.set(input,()=>fp.clear(false));
            pickerOpen.set(input,()=>fp.open());
        } catch (error) {
            calendarWarning.hidden=false;
            console.warn('Currency history Gregorian picker:',error);
        }
    });
    page.querySelectorAll('.history-calendar-open').forEach(button=>{
        button.addEventListener('click',event=>{
            event.stopPropagation();
            const input=byId(button.dataset.for);
            input.focus();
            if (pickerOpen.has(input)) pickerOpen.get(input)();
        });
    });
    function clearInput(input) {
        if (pickerClear.has(input)) pickerClear.get(input)();
        input.value='';
    }
    function translateControls() {
        page.querySelectorAll('[data-history-label]').forEach(node=>{
            const label=t(node.dataset.historyLabel);
            node.setAttribute('aria-label',label);
            if (node.tagName==='BUTTON') node.title=label;
        });
        page.querySelectorAll('[data-history-placeholder]').forEach(node=>{node.placeholder=t(node.dataset.historyPlaceholder);});
        const basis=byId('id_basis');
        if (basis) {
            const actual=page.querySelector('[data-key="currency_history_recorded_dates_only"]');
            const effective=page.querySelector('[data-key="currency_history_last_recorded_rate_carried_forward"]');
            if(actual && effective) {
                basis.querySelector('option[value="actual"]').textContent=actual.textContent;
                basis.querySelector('option[value="effective"]').textContent=effective.textContent;
            }
        }
        const marketRate=byId('id_market_rate');
        if(marketRate) Array.from(marketRate.options).forEach(option=>{
            option.textContent=t('currency_history_market_rate_'+option.value);
        });
        if (table) {
            const lang=table.settings()[0].oLanguage;
            lang.sZeroRecords=t('currency_history_no_matching_rows');
            lang.sEmptyTable=t('currency_history_empty_table');
            // Refresh empty-state wording without changing filter or page.
            table.draw(false);
        }
    }
    translateControls();
    new MutationObserver(translateControls).observe(strings,{subtree:true,childList:true,characterData:true});
    if (!tableNode) return;
    const controls=byId('history-table-controls');
    if (!$table || !$table.fn || !$table.fn.dataTable) {
        byId('history-table-warning').hidden=false;
        controls.hidden=true;
        filters.forEach(input=>{input.disabled=true;});
        page.querySelectorAll('.history-clear-one, #history-clear-all, .history-filter-row .history-calendar-open').forEach(button=>{button.disabled=true;});
        return;
    }
    const ext=$table.fn.dataTable.ext;
    ext.type.order['currency-history-decimal-asc']=(a,b)=>sortNumeric(a,b,1);
    ext.type.order['currency-history-decimal-desc']=(a,b)=>sortNumeric(a,b,-1);
    compiled=filters.map(input=>compileFilter('',input.dataset.kind));
    const predicate=(settings,data,index)=>{
        if(settings.nTable!==tableNode) return true;
        const row=settings.aoData[index].nTr;
        if(!row) return false;
        return rowMatches(Array.from(row.cells,cell=>cell.dataset.filterValue || cell.dataset.order || ''),compiled);
    };
    ext.search.push(predicate);
    table=$table(tableNode).DataTable({
        dom:'t',paging:true,pageLength:25,searching:true,ordering:true,orderCellsTop:true,
        autoWidth:false,order:[[0,'desc']],stateSave:false,
        columnDefs:[
            {targets:[0,1],type:'string',className:'text-center align-middle'},
            {targets:[2,3,4,5],type:'currency-history-decimal',className:'text-center align-middle'}
        ],
        language:{emptyTable:t('currency_history_empty_table'),zeroRecords:t('currency_history_no_matching_rows')}
    });
    $table(tableNode).on('destroy.dt',()=>{
        const i=ext.search.indexOf(predicate);
        if(i!==-1) ext.search.splice(i,1);
    });
    function updateCount() {
        const info=table.page.info();
        byId('history-match-count').textContent=info.recordsDisplay.toLocaleString();
        byId('history-total-count').textContent=info.recordsTotal.toLocaleString();
        byId('history-page-number').textContent=info.pages? (info.page+1)+' / '+info.pages:'0 / 0';
        byId('history-prev').disabled=info.page===0;
        byId('history-next').disabled=info.page+1>=info.pages;
    }
    table.on('draw.dt',updateCount);
    updateCount();
    // Only the title row orders columns; interacting with a filter never sorts.
    page.querySelector('.history-filter-row').addEventListener('click',e=>e.stopPropagation());
    filters.forEach(input=>{
        input.addEventListener('input',scheduleFilter);
        input.addEventListener('change',()=>{clearTimeout(filterTimer);applyFilters();});
        input.addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();clearTimeout(filterTimer);applyFilters();}});
    });
    page.querySelectorAll('.history-clear-one').forEach(button=>{
        button.addEventListener('click',e=>{e.stopPropagation();clearInput(byId(button.dataset.for));clearTimeout(filterTimer);applyFilters();});
    });
    byId('history-clear-all').addEventListener('click',()=>{
        filters.forEach(clearInput);clearTimeout(filterTimer);applyFilters();
    });
    byId('history-page-size').addEventListener('change',e=>table.page.len(Number(e.target.value)).draw());
    byId('history-prev').addEventListener('click',()=>table.page('previous').draw('page'));
    byId('history-next').addEventListener('click',()=>table.page('next').draw('page'));
}
