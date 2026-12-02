"""Optional real-browser regression test for quotation Select2.

Run from the repository root with:
    pip install playwright
    python -m playwright install chromium
    python inquiry/browser_test_quotation_stock_select2.py

No Django, database, or Sepidar connection is required. Uses the repository's
actual Select2 distribution, quotation renderer and CSS with fixture data.
"""
import os
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(page, url, mixed_bootstrap=False):
    page.goto(url)
    page.evaluate("localStorage.setItem('Dason-language', 'en')")
    page.add_style_tag(path=ROOT / 'assets/libs/bootstrap/dist/css/bootstrap.min.css')
    page.add_style_tag(path=ROOT / 'assets/libs/select2/dist/css/select2.min.css')
    page.add_style_tag(path=ROOT / 'assets/css/modal.css')
    page.add_style_tag(path=ROOT / 'assets/css/quotation-stock-select2.css')
    page.add_script_tag(path=ROOT / 'assets/js/jquery-3.6.0.js')
    if mixed_bootstrap:
        page.add_script_tag(path=ROOT / 'assets/libs/bootstrap/dist/js/bootstrap.bundle.min.js')
        page.evaluate("() => { window.qgsBootstrap5Plugin = $.fn.modal; }")
    page.add_script_tag(path=ROOT / 'assets/js/bootstrap.bundle.min.js')
    if mixed_bootstrap:
        # Reproduce the possible DOMContentLoaded registration order: native
        # constructor is Bootstrap 4, but the jQuery plugin belongs to 5.
        page.evaluate("() => { $.fn.modal = window.qgsBootstrap5Plugin; }")
    page.add_script_tag(path=ROOT / 'assets/libs/select2/dist/js/select2.full.min.js')
    page.add_script_tag(path=ROOT / 'assets/js/extra/quotation-stock-select2.js')
    assert page.evaluate('bootstrap.Modal.VERSION') == '4.6.2'
    expected_plugin = '5.1.3' if mixed_bootstrap else '4.6.2'
    assert page.evaluate('$.fn.modal.Constructor.VERSION') == expected_plugin
    page.evaluate("""() => {
        window.qgsShown = 0;
        window.qgsHidden = 0;
        $(document).on('shown.bs.modal.qgsProbe', '#qgs-reserve-modal', () => qgsShown++);
        $(document).on('hidden.bs.modal.qgsProbe', '#qgs-reserve-modal', () => qgsHidden++);
    }""")
    assert not page.evaluate('Boolean(bootstrap.Modal.getOrCreateInstance)')
    page.evaluate("""() => {
        window.selected = 0;
        window.makeItems = (count) => Array.from({length: count}, (_, i) => ({
            id: String(i + 1), text: 'Product ' + (i + 1),
            moq: 10, stock_qty: 200, stock_qty_res: 20,
            stock_details: {
                status: 'available', total_stock: 200, total_portal_reserved: 20,
                total_free: 180, portal_item_pk: i + 1, can_view_documents: true,
                warehouses: Array.from({length: 30}, (_, j) => ({
                    warehouse_name: 'Warehouse ' + (j + 1),
                    stock: 10, portal_reserved: 1, free: 9
                }))
            }
        }));
        window.initialize = (count) => {
            $('.goods_code, .goods_code_alt').each(function() {
                if ($(this).data('select2')) $(this).select2('destroy');
                $(this).empty().append(new Option('', ''));
                $(this).select2({
                    data: makeItems(count), dropdownAutoWidth: true,
                    dropdownCssClass: 'goods_select2 quotation-goods-select2',
                    templateResult: QuotationStockSelect2.render
                });
            });
            QuotationStockSelect2.bind($('.goods_code, .goods_code_alt'));
            $('.goods_code, .goods_code_alt').off('select2:select.probe')
                .on('select2:select.probe', () => window.selected++);
        };
        initialize(16);
        $('#unrelated').select2();
    }""")
    drop = page.locator('.qgs-viewport-dropdown .quotation-goods-select2')
    search = drop.locator('.select2-search__field')
    results = drop.locator('.select2-results > .select2-results__options')
    warehouse = drop.locator('.qgs-warehouses').first

    def scroll_top(locator):
        return locator.evaluate('(el) => el.scrollTop')

    def wheel(locator, delta):
        # Use a visible part of the inner scroller, even if the outer list
        # has already moved. Browser wheel events are asynchronous.
        box = locator.bounding_box()
        viewport = results.bounding_box()
        y = (max(box['y'], viewport['y']) +
             min(box['y'] + box['height'], viewport['y'] + viewport['height'])) / 2
        page.mouse.move(box['x'] + box['width'] / 2, y)
        page.mouse.wheel(0, delta)
        page.wait_for_timeout(200)

    def open_select(selector):
        page.evaluate('(selector) => $(selector).select2("open")', selector)
        drop.wait_for(state='visible')
        page.wait_for_timeout(100)

    def close_select(selector):
        page.evaluate('(selector) => $(selector).select2("close")', selector)
        drop.wait_for(state='hidden')

    def geometry(width, height):
        box = drop.bounding_box()
        client_width = page.evaluate('document.documentElement.clientWidth')
        expected = min(width * .85, client_width - 16) if width > 850 else client_width - 16
        assert abs(box['width'] - expected) < 3, box
        assert abs(box['x'] + box['width'] / 2 - client_width / 2) < 3, box
        assert box['height'] <= height * .78 + 2, box
        assert box['x'] >= 0 and box['x'] + box['width'] <= width + 1, box
        assert box['y'] >= 0 and box['y'] + box['height'] <= height + 1, box
        anchor = page.locator('.select2.select2-container--open .select2-selection').bounding_box()
        assert abs(box['y'] - (anchor['y'] + anchor['height'])) < 2, (box, anchor)

    for selector, offset in [('#main', 0), ('#middle', 500), ('#alt', 1600)]:
        page.evaluate('(y) => window.scrollTo(0, y)', offset)
        open_select(selector)
        geometry(1366, 768)
        assert drop.bounding_box()['height'] >= 768 * .55
        assert search.is_visible()
        close_select(selector)

    open_select('#main')
    before = page.evaluate('selected')
    drop.locator('.qgs-card').filter(has_text='Product 1').first.locator('.qgs-header').click()
    assert page.evaluate('selected') == before + 1
    assert page.evaluate("$('#main').val()") == '1'
    drop.wait_for(state='hidden')

    for language in ('fa', 'en'):
        page.evaluate("$('#alt').val('').trigger('change')")
        page.evaluate("""(language) => document.dispatchEvent(
            new CustomEvent('dason:language-changed', {detail: {language}}))""", language)
        open_select('#alt')
        assert warehouse.evaluate('(el) => el.clientHeight') <= 150
        assert warehouse.evaluate('(el) => el.scrollHeight > el.clientHeight')
        search_y = search.bounding_box()['y']
        # Scroll the outer list from a non-warehouse part of a card.
        header = drop.locator('.qgs-card').filter(has_text='Product 1').first.locator('.qgs-header')
        wheel(header, 100)
        assert scroll_top(results) > 0
        results.evaluate('(el) => el.scrollTop = 0')
        for _ in range(3):
            results.evaluate('(el) => el.scrollTop = 0')
            warehouse.evaluate('(el) => el.scrollTop = 0')
            wheel(warehouse, 100)
            assert scroll_top(warehouse) > 0
            before = scroll_top(warehouse)
            wheel(warehouse, -100)
            assert scroll_top(warehouse) < before
            assert scroll_top(results) == 0
        warehouse.evaluate('(el) => el.scrollTop = el.scrollHeight')
        wheel(warehouse, 100)
        assert scroll_top(results) > 0, 'lower boundary must scroll outer list'
        results.evaluate('(el) => el.scrollTop = 35')
        warehouse.evaluate('(el) => el.scrollTop = 0')
        wheel(warehouse, -100)
        assert scroll_top(results) == 0, 'upper boundary must scroll outer list'
        assert abs(search.bounding_box()['y'] - search_y) < 1
        before = page.evaluate('selected')
        warehouse.click(position={'x': 35, 'y': 35})
        assert page.evaluate('selected') == before and drop.is_visible()
        # Native scrollbar thumb drag, when the platform exposes a scrollbar.
        warehouse.evaluate('(el) => el.scrollTop = 0')
        box = warehouse.bounding_box()
        gutter = warehouse.evaluate('(el) => el.offsetWidth - el.clientWidth')
        if gutter >= 6:
            x = box['x'] + gutter / 2 if language == 'fa' else box['x'] + box['width'] - gutter / 2
            page.mouse.move(x, box['y'] + 12)
            page.mouse.down()
            page.mouse.move(x, box['y'] + box['height'] - 12, steps=10)
            page.mouse.up()
            page.wait_for_timeout(100)
            assert scroll_top(warehouse) > 0, 'native scrollbar drag failed'
            assert page.evaluate('selected') == before and drop.is_visible()
        else:
            print('SKIP native scrollbar drag: overlay scrollbar has no measurable gutter')
        for width, height in ((1920, 1080), (390, 640), (900, 400), (1024, 768), (1366, 768)):
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_timeout(100)
            geometry(width, height)
            sample = drop.locator('.qgs-card').first
            assert sample.evaluate('(el) => el.scrollWidth <= el.clientWidth + 2')
            if width >= 1024:
                summary = sample.locator('.qgs-stock-summary').bounding_box()
                wh = sample.locator('.qgs-warehouses').bounding_box()
                assert abs(summary['y'] - wh['y']) < 2, (summary, wh)
                assert abs(summary['x'] - wh['x']) > 20
            if os.environ.get('QGS_SCREENSHOT_DIR'):
                target = Path(os.environ['QGS_SCREENSHOT_DIR'])
                target.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=target / f'qgs-{language}-{width}x{height}-mixed-{mixed_bootstrap}.png')
        search.focus()
        search.fill('Product 3')
        page.wait_for_timeout(100)
        assert results.locator('.qgs-card').count() > 0
        search.press('ArrowDown')
        search.press('Enter')
        assert page.evaluate('selected') == before + 1
        drop.wait_for(state='hidden')

    # Exercise the actual Bootstrap 4 integration, not a mock modal.
    requests = []
    pending_routes = []
    scenario = {'status': 200, 'rows': [{'creator_user': 'Test expert',
                 'warehouse': 'Central', 'quantity': 7, 'factor': 456,
                 'row_index': 2, 'source': 'order_link'}]}
    def reserve_route(route):
        requests.append(route.request.url)
        if scenario.get('delay'):
            pending_routes.append(route)
            return
        route.fulfill(status=scenario['status'], json={'rows': scenario['rows']})

    page.route('**/order/portal_reserve/**', reserve_route)
    page.evaluate("$('#alt').val('').trigger('change')")
    open_select('#alt')
    search.fill('Product')
    page.wait_for_timeout(100)
    card = drop.locator('.qgs-card[data-qgs-item-id="3"]')
    card.locator('.qgs-details-button').scroll_into_view_if_needed()
    card.locator('.qgs-warehouses').evaluate('(el) => el.scrollTop = 90')
    card.locator('.qgs-details-button').hover()
    original_scroll = scroll_top(results)
    original_value = page.evaluate("$('#alt').val()")
    before = page.evaluate('selected')
    assert not requests
    card.locator('.qgs-details-button').click()
    modal = page.locator('#qgs-reserve-modal')
    modal.wait_for(state='visible')
    modal.get_by_text('Test expert').wait_for()
    assert len(requests) == 1 and '/3/?' in requests[-1] and 'format=json' in requests[-1]
    assert page.evaluate('selected') == before
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    drop.wait_for(state='visible')
    page.wait_for_function("""() => document.querySelector(
        '.qgs-viewport-dropdown .select2-search__field')?.value === 'Product'""")
    page.wait_for_timeout(150)
    assert page.evaluate("$('#alt').val()") == original_value
    assert page.evaluate('selected') == before
    assert abs(scroll_top(results) - original_scroll) < 3
    assert scroll_top(card.locator('.qgs-warehouses')) == 90
    geometry(1366, 768)

    # Real repeated clicks with both Bootstrap registration orders. An
    # invisible backdrop, stale modalState or focus trap must fail this test.
    for cycle in range(10):
        old_shown, old_hidden = page.evaluate('[qgsShown, qgsHidden]')
        old_requests = len(requests)
        button = card.locator('.qgs-details-button')
        button.scroll_into_view_if_needed()
        assert button.evaluate("""el => {
            const r = el.getBoundingClientRect();
            return el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
        }""")
        button.click()
        modal.wait_for(state='visible')
        page.wait_for_function('n => qgsShown === n', arg=old_shown + 1)
        modal.get_by_text('Test expert').wait_for()
        assert len(requests) == old_requests + 1
        assert modal.count() == 1
        if cycle == 8:
            page.keyboard.press('Escape')
        elif cycle == 9:
            page.mouse.click(5, 5)
        else:
            modal.locator('.modal-header button').click()
        page.wait_for_function('n => qgsHidden === n', arg=old_hidden + 1)
        modal.wait_for(state='hidden')
        drop.wait_for(state='visible')
        assert page.locator('.modal-backdrop').count() == 0
        assert not page.locator('body').evaluate("el => el.classList.contains('modal-open')")
        assert search.input_value() == 'Product'
        assert page.evaluate('selected') == before
    # Empty and denied responses must be visible and allow restoration.
    for status in (200, 403, 500):
        scenario.update(status=status, rows=[])
        card.locator('.qgs-details-button').click()
        modal.wait_for(state='visible')
        if status == 200:
            modal.get_by_text('No accessible reservation documents').wait_for()
        else:
            modal.locator('.qgs-reserve-results .text-danger').wait_for()
        modal.locator('.modal-header button').click()
        modal.wait_for(state='hidden')
        drop.wait_for(state='visible')
        page.wait_for_timeout(100)
    # Closing while the request is in flight must not render stale documents.
    scenario.update(status=200, rows=[], delay=True)
    card.locator('.qgs-details-button').click()
    modal.wait_for(state='visible')
    modal.locator('.qgs-reserve-results .text-muted').wait_for()
    assert pending_routes, 'reservation request must be sent'
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    drop.wait_for(state='visible')
    try:
        pending_routes.pop().fulfill(status=200, json={'rows': [
            {'creator_user': 'Stale expert'}]})
    except PlaywrightError:
        pass  # The XHR was aborted on modal hide.
    assert modal.get_by_text('Stale expert').count() == 0
    scenario.update(delay=False, status=200, rows=[])

    # Keyboard shortcut must use the highlighted result, and a disabled
    # origin must not be reopened after the modal closes.
    card.locator('.qgs-details-button').hover()
    search.focus()
    search.press('Alt+r')
    modal.wait_for(state='visible')
    modal.get_by_text('No accessible reservation documents').wait_for()
    assert '/3/?' in requests[-1]
    page.evaluate("$('#alt').prop('disabled', true)")
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    assert drop.count() == 0
    page.evaluate("$('#alt').prop('disabled', false)")
    open_select('#alt')
    search.fill('Product')
    page.wait_for_timeout(100)

    # A missing original row must not reopen an invalid selector.
    scenario.update(status=200, rows=[])
    card.locator('.qgs-details-button').click()
    modal.wait_for(state='visible')
    page.evaluate("$('#alt').select2('destroy').remove()")
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    assert drop.count() == 0
    assert page.evaluate('selected') == before

    # Real Select2 AJAX search and pagination: restore the prior term and
    # previously fetched pages without a redundant empty-search request.
    ajax_calls = []
    items = page.evaluate('makeItems(12)')
    def items_route(route):
        params = parse_qs(urlparse(route.request.url).query)
        term = params.get('q', [''])[0]
        number = int(params.get('page', ['1'])[0])
        ajax_calls.append((term, number))
        matching = [item for item in items if term.lower() in item['text'].lower()]
        route.fulfill(json={'results': matching[(number-1)*4:number*4],
                            'pagination': {'more': number*4 < len(matching)}})

    page.route('**/qgs-fixture-items*', items_route)
    page.evaluate("""() => {
        $('body').append('<div id="nested-scroll" style="height:300px;overflow-y:auto">'
            + '<div style="height:650px"></div><select id="ajax" class="goods_code_alt"></select></div>');
        $('#ajax').select2({
            ajax: {
                url: '/qgs-fixture-items',
                data: p => ({q: p.term || '', page: p.page || 1}),
                processResults: data => data
            },
            minimumInputLength: 1, dropdownAutoWidth: true,
            dropdownCssClass: 'goods_select2 quotation-goods-select2',
            templateResult: QuotationStockSelect2.render
        });
        QuotationStockSelect2.bind($('#ajax'));
    }""")
    open_select('#ajax')
    geometry(1366, 768)
    search.fill('Product')
    drop.locator('.qgs-card[data-qgs-item-id="4"]').wait_for(state='attached')
    results.evaluate('(el) => el.scrollTop = el.scrollHeight')
    ajax_card = drop.locator('.qgs-card[data-qgs-item-id="6"]')
    ajax_card.wait_for(state='attached')
    ajax_card.locator('.qgs-details-button').hover()
    ajax_scroll = scroll_top(results)
    ajax_before = len(ajax_calls)
    ajax_card.locator('.qgs-details-button').click()
    modal.wait_for(state='visible')
    modal.get_by_text('No accessible reservation documents').wait_for()
    modal.locator('.modal-header button').click()
    modal.wait_for(state='hidden')
    drop.wait_for(state='visible')
    ajax_card.wait_for(state='attached')
    page.wait_for_timeout(200)
    assert ajax_calls[ajax_before:].count(('Product', 1)) == 1
    assert ('Product', 2) in ajax_calls[ajax_before:]
    assert all(term == 'Product' for term, _ in ajax_calls[ajax_before:])
    assert search.input_value() == 'Product'
    assert abs(scroll_top(results) - ajax_scroll) < 3
    assert page.evaluate("$('#ajax').val()") is None
    geometry(1366, 768)
    close_select('#ajax')
    page.evaluate("$('#ajax').select2('destroy'); $('#nested-scroll').remove()")

    # A dynamically added last row must still open below its own input.
    page.evaluate("""() => {
        $('body').append('<div style="height:600px"></div><select id="last" class="goods_code"></select>');
        initialize(16);
    }""")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    open_select('#last')
    geometry(1366, 768)
    assert drop.bounding_box()['height'] >= 150
    close_select('#last')

    page.evaluate('initialize(1)')
    open_select('#main')
    assert drop.bounding_box()['height'] < 768 * .78
    close_select('#main')
    page.evaluate("$('#unrelated').select2('open')")
    assert page.locator('.qgs-viewport-dropdown').count() == 0
    page.evaluate("$('#unrelated').select2('close')")
    print('PASS: actual Select2 layout, scrolling, selection and isolation')


if __name__ == '__main__':
    with TemporaryDirectory() as temp:
        path = Path(temp) / 'fixture.html'
        path.write_text("""<!doctype html><meta charset="utf-8">
            <style>body{min-height:2400px;margin:0}select{width:180px}</style>
            <select id="main" class="goods_code"></select>
            <div style="height:600px"></div>
            <select id="middle" class="goods_code"></select>
            <div style="height:1000px"></div>
            <select id="alt" class="goods_code_alt"></select>
            <select id="unrelated"><option>Unrelated</option></select>
            """, encoding='utf-8')
        handler = functools.partial(SimpleHTTPRequestHandler, directory=temp)
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        with sync_playwright() as playwright:
            executable = os.environ.get('CHROMIUM_PATH')
            browser = playwright.chromium.launch(
                executable_path=executable or None,
                args=['--disable-features=OverlayScrollbar'])
            try:
                for mixed_bootstrap in (False, True):
                    page = browser.new_page(viewport={'width': 1366, 'height': 768})
                    try:
                        run(page, f'http://127.0.0.1:{server.server_port}/fixture.html', mixed_bootstrap)
                    finally:
                        page.close()
            finally:
                browser.close()
                server.shutdown()
                server.server_close()
                thread.join()
