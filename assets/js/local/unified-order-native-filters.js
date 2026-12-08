/* Phase 5D: presentation and mutation of the existing DataTables searches.
 * No second filter state, custom ORM predicates, network or draw here.
 * The wire snapshot is read-only and uses the same parser as the facet API.
 */
(function(root){
    "use strict";
    const own=(object,key)=>Object.prototype.hasOwnProperty.call(object,key);
    const nameOf=column=>column?.name||column?.data||"";
    const dtName=column=>column?.sName||(typeof column?.mData==="string"?column.mData:"");
    const names={
        id:["شناسه","ID"],pk:["شناسه","ID"],order_number:["شماره سفارش","Order number"],
        order_title:["عنوان سفارش","Order title"],title:["عنوان","Title"],
        last_work_flow:["وضعیت گردش کار","Workflow status"],comments:["خطای بازرگانی","Trade error"],
        item:["کالا (فروش)","Sales SKU"],item__part_number:["پارت نامبر (فروش)","Sales part number"],
        item_trade:["کالا (بازرگانی)","Trade SKU"],item_trade__part_number:["پارت نامبر (بازرگانی)","Trade part number"],
        customer_party_id:["مشتری","Customer"],creator_user:["ایجادکننده","Creator"],
        trade_user:["کارشناس بازرگانی","Trade expert"],sales_user:["کارشناس فروش","Sales expert"],
        qi__quotation__id:["پیش‌فاکتور","Quotation"],qi__quotation__customer_party_id:["مشتری پیش‌فاکتور","Quotation customer"],
        quantity:["تعداد (فروش)","Sales quantity"],quantity_trade:["تعداد (بازرگانی)","Trade quantity"],
        transportation_method:["روش حمل","Transport"],description_sale:["توضیحات فروش","Sales description"],
        order_type:["نوع سفارش","Order type"],po_number_mac:["شماره PO مک","MAC PO number"],
        po_number_trade:["شماره PO بازرگانی","Trade PO number"],item__purchase_group:["گروه خرید","Purchase group"],
        delay_reason__description:["دلیل تأخیر","Delay reason"],created_date:["تاریخ ایجاد","Created date"],
        pay_operator_date:["تاریخ عملیات پرداخت","Payment operator date"],buy_operator_date:["تاریخ عملیات خرید","Buy operator date"],
        is_kasri:["کسری انبار","Stock shortage"],is_force_order:["سفارش فوری","Urgent order"]
    };
    function create(table,parseSearch,customLabels={}){
        const element=table[0];
        let wireColumns=[],snapshot={search:"",columns:Object.create(null)};
        function capture(data){
            wireColumns=Array.isArray(data?.columns)?data.columns.slice():[];
            try{snapshot=parseSearch(data);}
            catch(_){snapshot={search:String(data?.search?.value||""),columns:Object.create(null)};}
        }
        function getTable(){return table.DataTable();}
        function label(name,language){
            if(own(customLabels,name))return customLabels[name][language==="fa"?0:1];
            if(own(names,name))return names[name][language==="fa"?0:1];
            // Only use headers of columns in the actual table, never HTML.
            const index=wireColumns.findIndex(c=>nameOf(c)===name);
            const head=element?.tHead?.rows?.[0]?.cells;
            let title="";
            try{
                const column=getTable().settings()[0].aoColumns[index];
                title=column?.nTh?.textContent?.trim()||"";
            }catch(_){}
            return title||((head?.length===wireColumns.length&&index>=0)?head[index]?.textContent?.trim():"")||name;
        }
        function chips(language){
            const result=[];
            if(snapshot.search)result.push({kind:"global",name:"",label:language==="fa"?"جستجوی عمومی":"Global search",value:snapshot.search});
            for(const [name,value] of Object.entries(snapshot.columns))
                result.push({kind:"column",name,label:label(name,language),value});
            return result;
        }
        function sync(writeValues=false,language="fa"){
            if(!element)return;
            const wrapper=element.closest(".dataTables_wrapper");
            if(wrapper)wrapper.classList.add("uof-native-table");
            element.classList.add("uof-native-table-body");
            // django-ajax-datatable 4.4.5 generates data-index on each
            // searchable header control. Index is the full column index,
            // not its visible position (hidden columns may precede it).
            for(const control of element.tHead?.querySelectorAll(".datatable-column-filter-row [data-index]")||[]){
                const index=Number(control.dataset.index);
                const column=Number.isInteger(index)?wireColumns[index]:null;
                if(!column)continue;
                const name=nameOf(column),value=String(column.search?.value||"");
                const active=value!=="";
                control.classList.toggle("uof-native-active",active);
                control.closest("th")?.classList.toggle("uof-native-active-cell",active);
                if(writeValues&&control.value!==value)control.value=value;
                control.setAttribute("aria-label",(language==="fa"?"جستجوی ستون ":"Search column ")+label(name,language));
            }
            // Also highlight the actual title header, including search
            // controls which are hidden or recreated by DataTables.
            if(wrapper){
                const row=element.tHead?.rows?.[0];
                for(const cell of row?.cells||[])cell.classList.remove("uof-native-active-heading");
                try{
                    const cols=getTable().settings()[0].aoColumns;
                    cols.forEach((column,index)=>{
                        const name=dtName(column)||nameOf(wireColumns[index]);
                        column.nTh?.classList.toggle("uof-native-active-heading",own(snapshot.columns,name));
                    });
                }catch(_){}
                for(const input of wrapper.querySelectorAll(".dataTables_filter input[type=search], .dataTables_filter input[type=text]")){
                    if(input.closest(".dataTables_wrapper")!==wrapper)continue;
                    input.classList.toggle("uof-native-active",snapshot.search!=="");
                    if(writeValues&&input.value!==snapshot.search)input.value=snapshot.search;
                }
            }
        }
        function remove(kind,name){
            const dt=getTable();
            if(kind==="global"){
                if(!dt.search())return false;
                dt.search("",false,true,true);return true;
            }
            if(kind!=="column"||!own(snapshot.columns,name))return false;
            const cols=dt.settings()[0].aoColumns;
            const matches=cols.map((column,index)=>({column,index})).filter(row=>dtName(row.column)===name);
            // Do not guess by visible index or remove a different column.
            if(matches.length!==1)return false;
            const column=dt.column(matches[0].index);
            if(!column.search())return false;
            column.search("",false,true,true);return true;
        }
        function clearAll(){
            const dt=getTable();
            let changed=false;
            if(dt.search()){dt.search("",false,true,true);changed=true;}
            dt.columns().every(function(){
                if(this.search()){this.search("",false,true,true);changed=true;}
            });
            return changed;
        }
        return {capture,chips,sync,remove,clearAll};
    }
    root.PortalOrderNativeFilters=Object.freeze({create});
})(typeof window==="undefined"?globalThis:window);
