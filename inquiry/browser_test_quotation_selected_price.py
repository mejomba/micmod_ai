"""Browser regression for real quotation1.js pricing and stock Select2.

Run: python inquiry/browser_test_quotation_selected_price.py
Requires Playwright/Chromium, not Django, PostgreSQL, or Sepidar.
HTTP responses are fixtures; actual Select2, pricing handlers, price method
selection, and quotation calculation functions are not replaced.
"""
import functools
import os
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def fixture_row(index, sku, quantity, initial):
    prefix = f'quotation-{index}'
    return f'''
    <div class="item" id="row-{index}" data-form-index="{index}">
      <span class="counter">{index + 1}</span>
      <select class="goods_code" id="goods_code_{index}"><option>{sku}</option></select>
      <select class="goods_code_alt" id="goods_code_alt_{index}"><option></option></select>
      <select class="selected_price_code" id="selected_price_code_{index}"><option></option></select>
      <input type="hidden" name="{prefix}-customer_goods_code" value="CUSTOMER-{index}">
      <input type="hidden" name="{prefix}-customer_goods_name" value="Customer name">
      <input type="hidden" id="id_{prefix}-goods_code_alt" name="{prefix}-goods_code_alt">
      <input type="hidden" id="id_{prefix}-goods_code" name="{prefix}-goods_code" value="{sku}">
      <input type="hidden" id="id_{prefix}-goods_code_fk" name="{prefix}-goods_code_fk">
      <input type="hidden" name="{prefix}-goods_name">
      <textarea name="-goods_name_lbl" disabled></textarea>
      <input type="hidden" name="{prefix}-goods_name_alt">
      <textarea name="-goods_name_alt_lbl" disabled></textarea>
      <input name="{prefix}-selected_price_code">
      <div id="selected_price_code_data" data-selected_price_code_inquiry_type=""></div>
      <span id="moq"></span><span id="moq_box"></span><span id="moq_main_box"></span>
      <span id="all_price_count"></span>
      <div name="box-alt-goods"></div>
      <div data-previous_price_method="express"></div>
      <textarea name="{prefix}-price_json">[{{"type":"express","unique_title":"express","value":{initial},"title":"Express"}}]</textarea>
      <div id="id_display_price_container"></div><div id="customer-last-sales"></div>
      <div class="diff_price_alert"></div><div id="id_price_method_container"></div>
      <input id="id_{prefix}-quantity" name="{prefix}-quantity" value="{quantity}">
      <input id="id_{prefix}-final_price" name="{prefix}-final_price" value="{initial}">
      <input name="{prefix}-discount_per_item" value="0">
      <input name="{prefix}-final_amount" value="0">
      <span name="-total_price"></span><span name="MAC"></span>
      <span name="tax_value"></span><span name="discount_value"></span>
    </div>'''


def price_row(sku, value):
    return {'id': sku, 'itemid': int(sku), 'text': 'Fixture product ' + sku,
            'f_fee_cust': 1, 'f_date_cust': '1404-10-11', 'f_qty_cust': 3,
            'q_date_cust': '1404-10-11', 'q_qty_cust': 2, 'q_fee_cust': 2,
            'moq': 1, 'moq_box': 10, 'moq_main_box': 100,
            'stock_qty': 10, 'stock_qty_res': 2,
            'stock_details': {'status': 'available', 'total_stock': 10,
                              'total_portal_reserved': 2, 'total_free': 8,
                              'portal_item_pk': int(sku), 'can_view_documents': True,
                              'warehouses': [{'warehouse_code': 2, 'warehouse_name': 'Central',
                                              'stock': 10, 'portal_reserved': 2, 'free': 8}]},
            'price_list': [{'type': 'express', 'unique_title': 'express', 'value': value,
                            'title': 'Express', 'access_type': None},
                           {'type': 'sale', 'unique_title': 'goods_last_price', 'value': 1,
                            'title': 'Invoice', 'quantity': 3, 'jdate': '1404-10-11'},
                           {'type': 'quote', 'unique_title': 'goods_q_last_price', 'value': 2,
                            'title': 'Quotation', 'quantity': 2, 'jdate': '1404-10-11'}]}


def run(page, url):
    errors, requests, reserve_requests = [], [], []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def all_prices(route):
        params = parse_qs(urlparse(route.request.url).query)
        sku = params.get('sku', [''])[0]
        route.fulfill(json={'total_count': 2, 'items': [
            {'id': '101', 'sku': sku, 'inquiry_type': 'Condition A',
             'inquiry_type_detector': 1, 'last_update_date': '1404-10-11',
             'editor_user': 'Tester', 'variants_json': {}},
            {'id': '102', 'sku': sku, 'inquiry_type': 'Condition B',
             'inquiry_type_detector': 1, 'last_update_date': '1404-10-11',
             'editor_user': 'Tester', 'variants_json': {}},
        ]})

    def selected_price(route):
        params = parse_qs(urlparse(route.request.url).query)
        requests.append(params)
        sku = params['q'][0]
        code = params['trade_price_code'][0]
        value = {'101': 120, '102': 280}[code]
        if params['id_currency_ref'][0] == '2':
            value /= 100
        item = price_row(sku, value)
        # Repricing a main product without customer history must preserve its
        # explicitly selected alternative and the alternative's saved history.
        if sku == '123':
            item['f_fee_cust'] = 0
            item['price_list'] = [entry for entry in item['price_list']
                                  if entry['unique_title'] == 'express']
        route.fulfill(json={'total_count': 1, 'items': [item]})

    def product_search(route):
        params = parse_qs(urlparse(route.request.url).query)
        assert params.get('include_stock_details') == ['1']
        term = params.get('q', [''])[0]
        assert params.get('alternative_only') == (['1'] if term in ('Alternative', 'SecondAlternative', 'NoAlternative') else None)
        if term == 'NoAlternative':
            route.fulfill(json={'total_count': 0, 'items': []})
            return
        sku = {'Alternative': '00789', 'SecondAlternative': '00987'}.get(term, '123')
        item = price_row(sku, 100)
        if term == 'SecondAlternative':
            item.update(f_date_cust=None, q_date_cust=None, q_fee_cust=None, q_qty_cust=None)
        excluded = price_row('00000', 100)
        excluded['f_fee_cust'] = 0
        items = [item, excluded] if term in ('Alternative', 'SecondAlternative') else [item]
        route.fulfill(json={'total_count': len(items), 'items': items})

    def reservations(route):
        reserve_requests.append(route.request.url)
        route.fulfill(json={'rows': [{'creator_user': 'Test expert', 'warehouse': 'Central',
                                      'quantity': 2, 'factor': 12, 'row_index': 1,
                                      'source': 'order_link'}]})

    page.route(re.compile(r'/inquiry/all_prices/?(?:\?|$)'), all_prices)
    page.route(re.compile(r'/inquiry/item_list/?(?:\?|$)'), selected_price)
    page.route(re.compile(r'/inquiry/items_list/?(?:\?|$)'), product_search)
    page.route('**/order/portal_reserve/**', reservations)
    page.route('**/inquiry/ajax/count/**', lambda route: route.fulfill(json={'res': 2}))
    page.goto(url)
    page.evaluate("localStorage.setItem('Dason-language', 'en')")
    for path in ('assets/libs/bootstrap/dist/css/bootstrap.min.css',
                 'assets/libs/select2/dist/css/select2.min.css',
                 'assets/css/quotation-stock-select2.css'):
        page.add_style_tag(path=ROOT / path)
    for path in ('assets/js/jquery-3.6.0.js', 'assets/js/bootstrap.bundle.min.js',
                 'assets/libs/select2/dist/js/select2.full.min.js',
                 'assets/js/extra/quotation-stock-select2.js', 'assets/js/jalali.js'):
        page.add_script_tag(path=ROOT / path)
    # Load the actual formatting helpers without unrelated Metronic widgets.
    base = (ROOT / 'assets/js/base.js').read_text(encoding='utf-8')
    page.add_script_tag(content=base[base.index('function addCommaSeperator('):
                                     base.index('function shomare_kart(')])
    page.add_script_tag(content=base[base.index('function removeCommaSeperator('):
                                     base.index('const main_container =')])
    # The legacy extra stock panel is unrelated to the selected-price path.
    page.evaluate("() => { window.get_sepidar_stock_info = () => {}; }")
    page.add_script_tag(path=ROOT / 'assets/js/extra/quotation1.js')
    page.wait_for_function("() => $('#row-1 .selected_price_code').data('select2') && document.querySelectorAll('#id_price_method_container select').length === 2")

    row = page.locator('#row-0')
    other = page.locator('#row-1')
    assert row.locator('input[name$="-goods_code"]').input_value() == '111'
    page.evaluate("() => { window.qgsPricingShown = 0; $(document).on('shown.bs.modal.pricingProbe', '#qgs-reserve-modal', () => qgsPricingShown++); }")
    page.evaluate("() => $('#goods_code_0').select2('open')")
    drop = page.locator('.qgs-viewport-dropdown .quotation-goods-select2')
    drop.locator('.select2-search__field').fill('Fixture')
    for cycle in range(2):
        drop.locator('.qgs-details-button').click()
        modal = page.locator('#qgs-reserve-modal')
        modal.get_by_text('Test expert').wait_for()
        page.wait_for_function('n => qgsPricingShown === n', arg=cycle + 1)
        modal.locator('.modal-header button').click()
        modal.wait_for(state='hidden')
        drop.wait_for(state='visible')
    assert len(reserve_requests) == 2
    drop.locator('.qgs-name').click()
    drop.wait_for(state='hidden')
    assert row.locator('input[name$="-goods_code"]').input_value() == '123'
    assert row.locator('input[name$="-goods_code_fk"]').input_value() == '123'

    # Exercise the alternative product callback in the same row.
    page.evaluate("() => $('#goods_code_alt_0').select2('open')")
    drop.locator('.select2-search__field').fill('NoAlternative')
    drop.locator('.select2-results__message').filter(has_text='No results found').wait_for()
    assert drop.locator('.qgs-card').count() == 0
    drop.locator('.select2-search__field').fill('Alternative')
    drop.locator('.qgs-details-button').click()
    modal.get_by_text('Test expert').wait_for()
    page.wait_for_function('qgsPricingShown === 3')
    assert '/789/' in reserve_requests[-1]
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    drop.wait_for(state='visible')
    drop.locator('.qgs-name').click()
    drop.wait_for(state='hidden')
    assert row.locator('input[name$="-goods_code_alt"]').input_value() == '00789'
    assert row.locator('input[name$="-goods_name_alt"]').input_value() == 'Fixture product 00789'
    assert row.locator('textarea[name="-goods_name_alt_lbl"]').input_value() == 'Fixture product 00789'
    assert row.locator('#select2-goods_code_alt_0-container').inner_text() == '00789'
    assert row.locator('input[name$="-goods_code"]').input_value() == '123'
    assert row.locator('input[name$="-goods_name"]').input_value() == 'Fixture product 123'
    assert row.locator('input[name$="-customer_goods_code"]').input_value() == 'CUSTOMER-0'
    assert other.locator('input[name$="-goods_code_alt"]').input_value() == ''

    def choose_alternative(index, term, code):
        item = page.locator(f'#row-{index}')
        # A first-time alternative can have no corresponding history elements.
        page.evaluate("(index) => document.querySelector('#row-' + index + ' #customer-last-sales').replaceChildren()", index)
        page.evaluate("(index) => $('#goods_code_alt_' + index).select2('open')", index)
        drop.locator('.select2-search__field').fill(term)
        drop.locator('.qgs-card[data-qgs-item-id="' + code + '"]').wait_for()
        assert drop.locator('.qgs-card[data-qgs-item-id="00000"]').count() == 0
        drop.locator('.qgs-name').click()
        drop.wait_for(state='hidden')
        assert item.locator('input[name$="-goods_code_alt"]').input_value() == code
        assert item.locator('input[name$="-goods_name_alt"]').input_value() == 'Fixture product ' + code
        assert item.locator('#select2-goods_code_alt_' + str(index) + '-container').inner_text() == code
        assert page.evaluate("(index) => new FormData(document.querySelector('form')).get('quotation-' + index + '-goods_code_alt')", index) == code

    choose_alternative(0, 'SecondAlternative', '00987')
    assert row.locator('#id_goods_last_price').count() == 1
    assert row.locator('#id_goods_q_last_price').count() == 0
    assert row.locator('input[name$="-goods_code"]').input_value() == '123'
    choose_alternative(1, 'Alternative', '00789')
    assert other.locator('input[name$="-goods_code"]').input_value() == '456'
    assert row.locator('input[name$="-goods_code_alt"]').input_value() == '00987'

    def select_price(index, title, code, expected, quantity, currency, payment):
        item = page.locator(f'#row-{index}')
        before = len(requests)
        page.evaluate("(index) => $('#selected_price_code_' + index).select2('open')", index)
        page.locator('.all_price_select2 .select2-results__option').filter(has_text=title).click()
        assert len(requests) == before + 1
        query = requests[-1]
        assert query['q'] == [item.locator('input[name$="-goods_code"]').input_value()]
        assert query['trade_price_code'] == [code]
        assert query['quantity'] == [quantity]
        assert query['id_currency_ref'] == [currency]
        assert query['id_payment_method'] == [payment]
        assert query['id_customer_grade'] == ['0,4']
        assert query['id_market_grade'] == ['5']
        assert item.locator('input[name$="-selected_price_code"]').input_value() == code
        assert float(item.locator('input[name$="-final_price"]').input_value()) == expected

    # Reinitializing the same row must not multiply callbacks.
    page.evaluate("set_item_classes(document.querySelector('#row-0'), 0)")
    select_price(0, 'Condition A', '101', 120, '5', '1', '0,2')
    assert other.locator('input[name$="-final_price"]').input_value() == '200'
    page.locator('#id_payment_method').fill('0,3')
    row.locator('input[name$="-quantity"]').fill('10')
    select_price(0, 'Condition B', '102', 280, '10', '1', '0,3')
    select_price(0, 'Condition A', '101', 120, '10', '1', '0,3')
    assert row.locator('input[name$="-goods_code_alt"]').input_value() == '00987'
    assert row.locator('#select2-goods_code_alt_0-container').inner_text() == '00987'
    assert row.locator('#id_goods_last_price').count() == 1
    assert row.locator('#id_goods_q_last_price').count() == 0
    # The legacy calculate_price listener runs on input. Keep this explicit:
    # selecting an inquiry alone has never guaranteed a new total in main.
    row.locator('input[name$="-quantity"]').dispatch_event('input')
    assert float(row.locator('input[name$="-final_amount"]').input_value()) == 1200
    select_price(1, 'Condition B', '102', 280, '3', '1', '0,3')
    assert row.locator('input[name$="-final_price"]').input_value() == '120'
    page.locator('#id_currency_ref').fill('2')
    select_price(1, 'Condition A', '101', 1.2, '3', '2', '0,3')
    other.locator('select[name$="-price_method"]').select_option('sales_admin')
    manual = other.locator('input[name$="-final_price"]')
    assert not manual.evaluate('el => el.readOnly')
    manual.fill('7')
    assert float(other.locator('input[name$="-final_amount"]').input_value()) == 21
    # Newly inserted rows must have their own legacy price selector.
    page.evaluate("""html => {
        document.querySelector('form').insertAdjacentHTML('beforeend', html);
        const row = document.querySelector('#row-2');
        set_item_classes(row, 2);
        init_front_prices(row);
        init_price_method(row, 2);
    }""", fixture_row(2, '999', 4, 3))
    choose_alternative(2, 'SecondAlternative', '00987')
    assert page.locator('#row-2 input[name$="-goods_code"]').input_value() == '999'
    select_price(2, 'Condition B', '102', 2.8, '4', '2', '0,3')
    assert manual.input_value() == '7'
    assert not errors, errors
    print('PASS: real quotation pricing callbacks, reservation coexistence and row isolation')


if __name__ == '__main__':
    with TemporaryDirectory() as temp:
        html = '''<!doctype html><meta charset="utf-8">
        <style>.item{padding:10px;margin-bottom:20px}select{width:180px}</style>
        <input id="id_currency_ref" value="1"><input id="id_payment_method" value="0,2">
        <input id="id_market_grade" value="5"><input id="id_customer_grade" value="0,4">
        <input id="id_q_price_setting" value="-1"><span id="customer_pid">1</span>
        <input name="customer_code" value="1"><select id="customer_code"><option>1</option></select>
        <input name="self_discount" value="0"><input id="id_addition" value="0"><input id="id_tax" value="0">
        <div class="vertical-loading-inner"><span id="vertical-loading-value"></span></div>
        <div id="expire_inquiry_error" class="d-none"><span id="expire_inquiry_row_number"></span></div>
        <form>
        ''' + fixture_row(0, '111', 5, 100) + fixture_row(1, '456', 3, 200) + '</form>'
        (Path(temp) / 'fixture.html').write_text(html, encoding='utf-8')
        server = ThreadingHTTPServer(('127.0.0.1', 0),
                                     functools.partial(SimpleHTTPRequestHandler, directory=temp))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None)
                try:
                    page = browser.new_page(viewport={'width': 1366, 'height': 768})
                    run(page, f'http://127.0.0.1:{server.server_port}/fixture.html')
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
