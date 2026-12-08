"""Optional Chromium smoke test of the actual template JS with isolated DOM/AJAX fixtures.

Run from repository root: python tools/customer_contract_browser_smoke.py
Requires Playwright and its Chromium (or set CHROMIUM_EXECUTABLE).
No Django, database, network or production data is used. Not an end-to-end test.
"""
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / 'extra_data/templates/extra_data'


def script(name):
    source = (TEMPLATES / name).read_text(encoding='utf-8')
    return re.search(r'<script(?: language="javascript")?>\s*([\s\S]*?)</script>', source).group(1)


def run():
    form_js = script('customer_contract.html')
    list_js = script('customer_list.html').replace("{% url 'extra_data:customer.datatable' %}", '/datatable/')
    jquery = ROOT / 'assets/libs/jquery/dist/jquery.min.js'
    css = '<style>.d-none{display:none!important}</style>'

    def choices(name, values):
        return '<select name="' + name + '">' + ''.join(
            '<option value="' + val + '">' + val + '</option>' for val in values) + '</select>'

    def number(name, minimum, step):
        return f'<input type="number" name="{name}" min="{minimum}" step="{step}">'

    form = (css + '<form id="customer-contract-form" action="/save" method="POST" dir="rtl">'
            + choices('has_currency_adjustment', ['', 'True', 'False'])
            + '<div data-dependent="currency">' + number('currency_change_percent', .01, .01)
            + '<div id="currency-hint"></div></div>'
            + choices('has_delay_adjustment', ['', 'True', 'False'])
            + '<div data-dependent="delay">' + number('delay_change_percent', .01, .01)
            + number('delay_days', 1, 1) + '<div id="delay-hint"></div></div>'
            + '<div id="contract-errors" class="d-none"></div><button type="submit">Save</button></form>')
    # Use the actual static filter panel from the Django template.
    source = (TEMPLATES / 'customer_list.html').read_text(encoding='utf-8')
    panel = re.search(r'<details\b[\s\S]*?id="contract-filters"[\s\S]*?</details>', source).group(0)
    listing = css + panel + '<table id="customer_list"></table>'
    passed = []

    def ok(name):
        passed.append(name)
        print('PASS:', name)

    with sync_playwright() as p:
        executable = os.environ.get('CHROMIUM_EXECUTABLE')
        browser = p.chromium.launch(**({'executable_path': executable} if executable else {}))
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.set_content(form)
        page.add_script_tag(path=str(jquery))
        page.evaluate("""() => {
            window.posts = []; window.reply = false;
            $.ajax = function(options) {
                posts.push(Object.fromEntries(options.data));
                setTimeout(() => {
                    if (reply) options.success({res: true});
                    else options.error({responseJSON: {res:false, errors:{
                        currency_change_percent:[{message:'Invalid percent'}]}}});
                    options.complete();
                }, 10);
            };
        }""")
        page.add_script_tag(content=form_js)

        def field(name):
            return page.locator('[name="' + name + '"]')

        expect(page.locator('[data-dependent=currency]')).to_be_hidden()
        expect(field('currency_change_percent')).to_be_disabled()
        expect(page.locator('[data-dependent=delay]')).to_be_hidden()
        ok('unknown clauses hidden and disabled')
        field('has_currency_adjustment').select_option('True')
        expect(field('currency_change_percent')).to_be_visible()
        expect(field('currency_change_percent')).to_have_attribute('required', '')
        field('currency_change_percent').fill('10.25')
        expect(page.locator('#currency-hint')).to_contain_text('10.25')
        ok('currency activation and dynamic hint')
        field('has_delay_adjustment').select_option('True')
        field('delay_change_percent').fill('2.5')
        field('delay_days').fill('30')
        expect(page.locator('#delay-hint')).to_contain_text('30')
        expect(page.locator('#delay-hint')).to_contain_text('2.5')
        ok('delay activation and dynamic hint')
        field('delay_days').fill('1.5')
        page.locator('[type=submit]').click()
        assert page.evaluate('posts.length') == 0
        field('delay_days').fill('30')
        ok('browser blocks fractional days')
        field('has_delay_adjustment').select_option('False')
        expect(page.locator('[data-dependent=delay]')).to_be_hidden()
        page.locator('[type=submit]').click()
        expect(page.locator('#contract-errors')).to_contain_text('Invalid percent')
        expect(page.locator('[type=submit]')).to_be_enabled()
        assert page.evaluate('posts.length') == 1
        assert 'delay_days' not in page.evaluate('posts[0]')
        ok('mocked AJAX error keeps form and omits disabled inputs')
        page.add_script_tag(content=form_js)
        page.locator('[type=submit]').click()
        expect(page.locator('[type=submit]')).to_be_enabled()
        assert page.evaluate('posts.length') == 2
        ok('reinitialization does not duplicate listeners')
        page.evaluate('reply=true')
        page.locator('[type=submit]').click()
        expect(page.locator('#customer-contract-form')).to_have_count(0)
        ok('mocked AJAX success reloads page')

        page.set_content(listing)
        page.add_script_tag(path=str(jquery))
        page.evaluate("""() => {
            window.requests=[]; let ready=false; let extra={};
            $.fn.dataTable={isDataTable:()=>ready};
            function reload() {
                const data={search:{value:'existing search'}, ...extra};
                $('#customer_list').trigger('preXhr.dt',[{},data]);
                requests.push(data);
                $('#customer_list').trigger('processing.dt',[{},true]);
            }
            $.fn.DataTable=function(){return {ajax:{reload}}};
            window.AjaxDatatableViewUtils={initialize_table(table,url,opts,params){
                extra=params; ready=true; reload();
            }};
        }""")
        page.add_script_tag(content=list_js)
        page.wait_for_function('requests.length===1')
        page.locator('summary').click()
        expect(page.locator('#contract-filters')).to_be_visible()
        ok('filter panel opens and initial request issued')
        field('contract-financial_type').select_option('foreign')
        field('contract-currency').select_option('yes')
        field('contract-currency_min').fill('10')
        field('contract-currency_max').fill('5')
        page.locator('#contract-filters [type=submit]').click()
        expect(page.locator('#contract-filter-error')).not_to_be_empty()
        assert page.evaluate('requests.length') == 1
        ok('inverted range rejected without reload')
        field('contract-currency_max').fill('15')
        page.locator('#contract-filters [type=submit]').click()
        assert page.evaluate('requests.length') == 2
        assert page.evaluate('requests[1]["contract-financial_type"]') == 'foreign'
        assert page.evaluate('requests[1]["contract-currency"]') == 'yes'
        assert page.evaluate('requests[1].search.value') == 'existing search'
        expect(page.locator('#contract-filter-loading')).to_be_visible()
        page.evaluate("$('#customer_list').trigger('processing.dt',[{},false])")
        expect(page.locator('#contract-filter-loading')).to_be_hidden()
        ok('apply merges filters with existing search and loading state')
        page.evaluate("$('#customer_list').DataTable().ajax.reload()")
        assert page.evaluate('requests[2]["contract-currency"]') == 'yes'
        ok('filters survive subsequent table reload')
        page.locator('#clear-contract-filters').click()
        assert 'contract-currency' not in page.evaluate('requests[3]')
        expect(field('contract-currency')).to_have_value('')
        ok('clear resets form and submitted filters')
        assert not errors, errors
        ok('no uncaught browser JavaScript errors')
        browser.close()
    print(f'{len(passed)} browser smoke scenarios passed.')


if __name__ == '__main__':
    run()
