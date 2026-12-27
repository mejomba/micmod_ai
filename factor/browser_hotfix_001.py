"""Run the actual import handler and price functions in headless Chrome on a local DOM fixture."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parent
templates = root / 'templates/factor'
create = (templates / 'safe_factor_create.html').read_text()
items = (templates / 'safe_factor_item_create.html').read_text()
handler = create[create.index('var PF ='):create.index('var SUPPLY_FRAGMENT_URL')]
prices = items[items.index('function factor_calculate_price_all_rows'):items.index('window.setTimeout(factor_calculate_price_all_rows')]
jquery = (root.parent / 'assets/libs/jquery/dist/jquery.min.js').read_text()
select2 = (root.parent / 'assets/libs/select2/dist/js/select2.min.js').read_text()
init = create[create.index('function initSelect2(scope)'):create.index('$(function () { initSelect2(document);')]
payments = (root / 'static/factor/js/sale_conditions.js').read_text()
html = """<!doctype html><meta name="description" content="metadata">
<form id="main-form"><textarea name="description" id="id_description"></textarea>
<input type="hidden" name="sale_type_multi_condition">
<section id="sac-root" data-editable="1" data-document-type="factor">
<div id="sac-error"></div><div id="sac-rows"></div><div id="sac-summary"></div>
<div id="sac-collapsed-summary"></div><div id="sac-base-total"></div>
<div id="sac-system-row"><span data-sac-system="amount"></span><span data-sac-system="percent"></span></div>
</section>
<script id="sac-initial-data" type="application/json">[]</script>
<select name="q" class="select2" data-on-select="prefactorSelected" data-detail-url="/factor/prefactor/0/json/"><option></option><option>1</option><option>2</option></select>
<select name="payment_method"><option value=""></option><option>0,Cash</option>
<option selected>6,2 Month</option><option>9,3 Month</option></select>
<input name="is_official" id="id_is_official" type="checkbox">
<input name="official_value" value="0"><input name="self_discount">
<select name="currency_ref" id="id_currency_ref"></select>
<select name="customer_party_id"></select><select name="sale_type"></select>
<input id="id_tax"><input id="id_addition"><input id="id_total_price">
<span class="factor_total_price"></span><input id="id_factoritem_set-TOTAL_FORMS">
<div id="sortable-container"></div><template id="factor-item-empty-template">
<div class="factor_item_self"><input name="factoritem_set-__prefix__-quantity">
<input name="factoritem_set-__prefix__-price"><input name="factoritem_set-__prefix__-discount_per_item">
<span class="row-total-price"></span></div></template></form>
<script>""" + jquery + "\n" + select2 + "\n" + init + "\n" + payments + "\n</script><script>" + handler + re.sub(r'{#.*?#}', '', prices) + """
function loadSupplyFragment(){}
function numberWithCommas(n){return String(n)}
window.confirm=()=>true;
let schedule;
window.addEventListener('sac:prefactor-loaded',e=>schedule=e.detail.conditions);
window.fetch=async url=>({ok:true,json:async()=>({
 payment_method:url.includes('/1/')?'0,Cash':'9,3 Month',
 description:url.includes('/1/')?'Alpha':'',
 is_official:url.includes('/1/'),customer_party_id:7,currency_ref:1,sale_type:53,sale_type_name:'چندشرطی',
 self_discount:5,sale_type_multi_condition:[{type:'cash',amount:'0.25',input_mode:'percent',input_value:'25','Receipt Date':'2027-01-15T00:00:00Z'}],
 rows:[{quantity:2,price:1000,discount_per_item:50}]
})});
initSelect2(document);
document.addEventListener('DOMContentLoaded',()=>{(async()=>{
 for(const id of ['1','2','1']){
   $('[name=q]').select2('open');
   $('.select2-results__option').filter((_,el)=>el.textContent===id).trigger('mouseup');
   await new Promise(resolve=>setTimeout(resolve,10));
   const official=id==='1', box=document.querySelector('#id_is_official');
   const check=(ok,name)=>{if(!ok)throw Error(name+' '+id)};
   const description=document.querySelector('#id_description');
   const expected=official?'Alpha':'';
   check(description.value===expected && description.offsetWidth>0,'visible description');
   check(new FormData(document.forms[0]).get('description')===expected,'description POST');
   description.value='manual';
   const pricing=official?'0,Cash':'9,3 Month';
   check(document.forms[0].elements.payment_method.value===pricing,'pricing');
   check(new FormData(document.forms[0]).get('payment_method')===pricing,'pricing POST');
   check(box.checked===official,'checked');
   check(new FormData(document.forms[0]).get('is_official')===(official?'on':null),'POST');
   check(document.querySelector('#id_total_price').value===(official?'1980':'1800'),'tax');
   check(document.forms[0].dispatchEvent(new Event('submit',{cancelable:true})),'submit');
   const terms=JSON.parse($('[name=sale_type_multi_condition]').val());
   check(terms.length===2 && terms[1]['Receipt Date']==='2027-01-15T00:00:00Z' && terms[0].is_system && +terms[1].amount===0.25,'schedule');
   check(+terms[1].payment_amount===(official?495:450),'payment amount');
   check(schedule[0].type==='cash' && document.querySelectorAll('.factor_item_self').length===1,'import');
   check($('[name=customer_party_id]').val()==='7' && $('[name=sale_type]').val()==='53','select');
 }
 const box=document.querySelector('#id_is_official');
 box.click();
 if(box.checked || document.querySelector('#id_total_price').value!=='1800') throw Error('manual');
 box.disabled=true;
 setSimple('is_official',true);
 if(box.checked) throw Error('disabled');
 const field=document.querySelector('#id_description');
 for(const prop of ['readOnly','disabled']){
   field[prop]=true;
   setSimple('description','forbidden');
   if(field.value!=='manual') throw Error(prop);
   field[prop]=false;
 }
 const pricing=document.forms[0].elements.payment_method;
 pricing.disabled=true;
 setSimple('payment_method','9,3 Month');
 if(pricing.value!=='0,Cash') throw Error('disabled pricing');
 pricing.disabled=false;
 setSimple('payment_method','');
 if(pricing.value!=='' || pricing.selectedIndex!==0) throw Error('empty pricing');
 document.title='PASS';
})().catch(error=>document.title=String(error));});
</script>"""
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp) / 'test.html'
    page.write_text(html)
    result = subprocess.run([os.environ.get('CHROME', 'google-chrome'), '--headless',
                             '--disable-background-networking', '--user-data-dir=' + tmp,
                             '--virtual-time-budget=1500', '--dump-dom', page.as_uri()],
                            capture_output=True, text=True, timeout=30, check=True)
    title = re.search('<title>(.*?)</title>', result.stdout)
    assert title and title[1] == 'PASS', title[1] if title else result.stderr[-500:]
    print('PASS official → unofficial → official, POST, totals, rows and schedule')
