"""Optional isolated real-browser regression; no Django server or network.

Run: python factor/browser_test_sale_cheque_rmb.py
Requires Playwright Chromium already installed; set CHROMIUM_PATH if necessary.
"""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
JS = ROOT / 'static/factor/js/sale_cheque_rmb.js'
CSS = ROOT / 'static/factor/css/sale_conditions.css'
keys = ('sac_cheque_rmb_title', 'sac_cheque_rmb_basis', 'sac_rmb_recorded_date',
        'sac_rmb_unit', 'sac_rmb_pending', 'sac_rmb_unavailable', 'sac_rmb_error',
        'sac_cheque_rmb_missing', 'sac_cheque_rmb_loading', 'sac_cheque_rmb_fallback')
labels = {lang: {key: lang + ' ' + key for key in keys} for lang in ('fa', 'en')}
config = json.dumps({'url': '/rates', 'token': 'fixture', 'labels': labels})
fixture = """<html lang="fa"><body><form>
<input type="hidden" name="sale_type_multi_condition" value='[{"type":"check"}]'>
<section id="sac-root"><div id="sac-rows"></div></section></form>
<button class="language" data-lang="en">EN</button>
<script id="sac-cheque-rmb-config" type="application/json">""" + config + "</script></body></html>"
setup = """() => {
 const NativeURL=URL;
 window.URL=class extends NativeURL {
   constructor(url,base){super(url,base==='null'?'https://portal.test':base)}
 };
 window.calls=[];window.responses=[];
 window.fetch=(url,options)=>new Promise(resolve=>{
   calls.push({dates:new URL(url).searchParams.getAll('receipt'),options});responses.push(resolve);
 });
 window.answer=(i,values,ok=true)=>responses[i]({ok,status:ok?200:500,json:async()=>({rates:values})});
 window.add=(id,type,day,disabled=false)=>{
   const row=document.createElement('div');row.id=id;row.className='sac-row';
   row.innerHTML='<div class="sac-v6-grid"><select data-sac="type"><option value="check">Check</option><option value="cash">Cash</option><option value="advance">Advance</option></select><input data-sac="percent" value="10"><input data-sac="collection" data-gdate="2026-11-28"><input data-sac="receipt" data-gdate=""><input data-sac="payment_amount" value="100"></div>';
   row.querySelector('[data-sac=type]').value=type;row.querySelector('[data-sac=receipt]').dataset.gdate=day;
   row.querySelectorAll('input,select').forEach(el=>el.disabled=disabled);
   document.querySelector('#sac-rows').append(row);
 };
 window.rate=(status,value,day)=>({status,rate:value,basis:{fa:'FA '+day,en:'EN '+day},
                                  recorded:value?{fa:'FA old',en:'EN old'}:null});
 add('a','check','2026-11-30');add('b','check','2026-11-30',true);
 add('c','cash','2026-11-29');add('d','check','');
}"""


def run(page):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_content(fixture)
    page.evaluate(setup)
    page.add_style_tag(path=str(CSS))
    page.add_script_tag(path=str(JS))

    def wait(expr):
        page.wait_for_function(expr, timeout=5000)

    def check(expr):
        assert page.evaluate(expr), expr

    wait('calls.length===1')
    check('calls[0].dates.length===1 && calls[0].dates[0]==="2026-11-30"')
    check('calls[0].options.headers["X-SAC-RMB-Token"]==="fixture"')
    check('document.querySelector("#d .sac-cheque-rmb").dataset.rmbStatus==="missing_date" && !document.querySelector("#c .sac-cheque-rmb")')
    page.evaluate('answer(0,{"2026-11-30":rate("fallback","461,300.1254","2026-12-01")})')
    wait('document.querySelector("#a .sac-cheque-rmb").dataset.rmbStatus==="fallback"')
    check('document.querySelector("#a .sac-cheque-rmb").textContent.includes("461,300.1254") && document.querySelector("#b .sac-cheque-rmb").textContent.includes("461,300.1254")')
    check('document.querySelector("#a .sac-cheque-rmb").textContent.includes("2026-12-01") && document.querySelector("#a .sac-cheque-rmb").textContent.includes("FA old")')
    check('!document.querySelector(".sac-cheque-rmb input,.sac-cheque-rmb select")')
    page.evaluate('document.querySelector("#a [data-sac=percent]").dispatchEvent(new Event("input",{bubbles:true}));document.querySelector("#a [data-sac=collection]").dataset.gdate="2026-11-29"')
    page.wait_for_timeout(50)
    check('calls.length===1')
    page.evaluate('document.querySelector("#a [data-sac=receipt]").dataset.gdate="2026-12-02"')
    wait('calls.length===2')
    check('!document.querySelector("#a .sac-cheque-rmb").textContent.includes("461,300")')
    page.evaluate('document.querySelector("#a [data-sac=receipt]").dataset.gdate="2026-12-03"')
    wait('calls.length===3')
    page.evaluate('answer(2,{"2026-12-03":rate("available","500,000","2026-12-04")})')
    wait('document.querySelector("#a .sac-cheque-rmb").textContent.includes("500,000")')
    page.evaluate('answer(1,{"2026-12-02":rate("available","499,000","2026-12-03")})')
    page.wait_for_timeout(50)
    check('document.querySelector("#a .sac-cheque-rmb").textContent.includes("500,000")')
    page.evaluate('document.querySelector("#a [data-sac=receipt]").dataset.gdate=""')
    wait('document.querySelector("#a .sac-cheque-rmb").dataset.rmbStatus==="missing_date"')
    page.evaluate('document.querySelector("#a [data-sac=receipt]").dataset.gdate="2026-12-03"')
    wait('document.querySelector("#a .sac-cheque-rmb").textContent.includes("500,000")')
    check('calls.length===3')
    page.evaluate('const t=document.querySelector("#a [data-sac=type]");t.value="cash";t.dispatchEvent(new Event("change",{bubbles:true}))')
    wait('!document.querySelector("#a .sac-cheque-rmb")')
    page.evaluate('add("e","check","2027-01-01");add("f","check","2026-12-05")')
    wait('calls.length===4')
    check('calls[3].dates.length===2')
    page.evaluate('document.querySelector("#f").remove();answer(3,{"2027-01-01":rate("pending",null,"2027-01-02"),"2026-12-05":rate("available","600,000","2026-12-06")})')
    wait('document.querySelector("#e .sac-cheque-rmb").dataset.rmbStatus==="pending"')
    check('!document.querySelector("#f")')
    page.evaluate('add("g","check","2026-12-06")')
    wait('calls.length===5')
    page.evaluate('answer(4,{},false)')
    wait('document.querySelector("#g .sac-cheque-rmb").dataset.rmbStatus==="error"')
    page.wait_for_timeout(50)
    check('calls.length===5')
    page.click('.language')
    wait('document.querySelector("#b .sac-cheque-rmb").textContent.includes("en sac_cheque_rmb_title")')
    check('calls.length===5')
    page.set_viewport_size({'width':390,'height':844})
    check('Array.from(document.querySelectorAll(".sac-cheque-rmb")).every(el=>el.scrollWidth<=el.clientWidth+1)')
    assert page.locator('[name=sale_type_multi_condition]').input_value() == '[{"type":"check"}]'
    assert not errors, errors


if __name__ == '__main__':
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'), args=['--no-sandbox'])
        run(browser.new_page(viewport={'width':1366,'height':768}))
        browser.close()
    print('Cheque RMB browser regression passed')
