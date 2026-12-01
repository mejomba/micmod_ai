"""Optional real-browser regression test for quotation Select2.

Run from the repository root with:
    pip install playwright
    python -m playwright install chromium
    python inquiry/browser_test_quotation_stock_select2.py

No Django, database, or Sepidar connection is required. Uses the repository's
actual Select2 distribution, quotation renderer and CSS with fixture data.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(page, html_path):
    page.goto(html_path.as_uri())
    page.add_style_tag(path=ROOT / 'assets/libs/select2/dist/css/select2.min.css')
    page.add_style_tag(path=ROOT / 'assets/css/quotation-stock-select2.css')
    page.add_script_tag(path=ROOT / 'assets/libs/jquery/dist/jquery.min.js')
    page.add_script_tag(path=ROOT / 'assets/libs/select2/dist/js/select2.full.min.js')
    page.add_script_tag(path=ROOT / 'assets/js/extra/quotation-stock-select2.js')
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

    for selector, offset in [('#main', 0), ('#middle', 500), ('#alt', 1600)]:
        page.evaluate('(y) => window.scrollTo(0, y)', offset)
        open_select(selector)
        geometry(1366, 768)
        assert drop.bounding_box()['height'] >= 768 * .70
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
        for width, height in ((1920, 1080), (390, 640), (900, 400), (1366, 768)):
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_timeout(100)
            geometry(width, height)
        search.focus()
        search.fill('Product 3')
        page.wait_for_timeout(100)
        assert results.locator('.qgs-card').count() > 0
        search.press('ArrowDown')
        search.press('Enter')
        assert page.evaluate('selected') == before + 1
        drop.wait_for(state='hidden')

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
        with sync_playwright() as playwright:
            executable = os.environ.get('CHROMIUM_PATH')
            browser = playwright.chromium.launch(
                executable_path=executable or None,
                args=['--disable-features=OverlayScrollbar'])
            try:
                page = browser.new_page(viewport={'width': 1366, 'height': 768})
                run(page, path)
            finally:
                browser.close()
