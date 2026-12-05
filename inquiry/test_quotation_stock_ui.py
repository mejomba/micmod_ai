import json
from pathlib import Path
from django.conf import settings
from django.test import SimpleTestCase


class QuotationStockUITests(SimpleTestCase):
    def setUp(self):
        root = Path(settings.BASE_DIR)
        self.js = (root / 'assets/js/extra/quotation1.js').read_text(encoding='utf-8')
        self.ui = (root / 'assets/js/extra/quotation-stock-select2.js').read_text(encoding='utf-8')
        self.css = (root / 'assets/css/quotation-stock-select2.css').read_text(encoding='utf-8')
        self.view = (root / 'micmod_base/templates/micmod-base/quotation/view.html').read_text(encoding='utf-8')
        self.item = (root / 'micmod_base/templates/micmod-base/quotation/item3.html').read_text(encoding='utf-8')
        self.factor = (root / 'factor/templates/factor/direct_factor.html').read_text(encoding='utf-8')
        self.locales = [json.loads((root / ('assets/lang/' + lang + '.json')).read_text(encoding='utf-8')) for lang in ('fa','en')]

    def test_assets_opt_in_only_on_quotation(self):
        self.assertIn('quotation-stock-select2.js', self.view)
        self.assertIn('quotation-stock-select2.css', self.view)
        self.assertNotIn('quotation-stock-select2', self.factor)
        self.assertEqual(self.js.count('{include_stock_details: 1}'), 1)
        self.assertEqual(self.js.count('{include_stock_details: 1, alternative_only: 1}'), 1)
        self.assertIn('data.items[item].f_fee_cust', self.js)

    def test_safe_render_and_previous_data(self):
        for field in ('id', 'text', 'moq', 'parent_sku', 'parent_part_number', 'stock_qty', 'stock_qty_res', 'f_date_cust', 'f_qty_cust', 'f_fee_cust', 'q_date_cust', 'q_qty_cust', 'q_fee_cust', 'max_price', 'avg_price', 'rial_final_price', 'rmb_final_price', 'goods_price_market', 'goods_market_date', 'price_update_date'):
            self.assertIn('repo.' + field, self.ui)
        self.assertNotIn('innerHTML', self.ui)
        self.assertIn('textContent', self.ui)
        self.assertIn('Number.isFinite', self.ui)

    def test_compact_scoped_style(self):
        self.assertIn('max-height: 150px', self.css)
        self.assertIn('width: min(85vw, calc(100% - 16px))', self.css)
        self.assertIn('max-height: var(--qgs-available-height, 78vh)', self.css)
        self.assertIn('top: var(--qgs-anchor-top, 0px) !important', self.css)
        self.assertIn('transform: translateX(-50%)', self.css)
        self.assertNotIn('translate(-50%, -50%)', self.css)
        self.assertIn('position: fixed !important', self.css)
        self.assertIn('max-height: none !important', self.css)
        self.assertIn('overscroll-behavior-y: auto', self.css)
        self.assertNotIn('1120px', self.css)
        self.assertNotIn('min(62vh, 500px)', self.css)
        self.assertIn('quotation-goods-select2', self.css)

    def test_scoped_positioning_and_nested_scroll(self):
        self.assertIn("instance?.dropdown?.$dropdownContainer?.[0]", self.ui)
        self.assertIn("state.selection.getBoundingClientRect()", self.ui)
        self.assertIn("instance.dropdown._attachPositioningHandler = function () {}", self.ui)
        self.assertIn("state.spacer?.remove()", self.ui)
        self.assertIn("window.removeEventListener('scroll', state.schedule, true)", self.ui)
        self.assertIn("wrapper.classList.add('qgs-viewport-dropdown')", self.ui)
        self.assertIn("protectWarehouseScroll(scroll)", self.ui)
        self.assertIn("scroll.addEventListener('wheel'", self.ui)
        self.assertIn("event.deltaY < 0 && scroll.scrollTop > 0", self.ui)
        self.assertIn("event.deltaY > 0 && remaining > 1", self.ui)
        self.assertIn("{passive: true}", self.ui)
        self.assertIn("scroll.addEventListener('mouseup', event => event.stopPropagation())", self.ui)
        self.assertIn("window.removeEventListener('resize', state.resize)", self.ui)
        self.assertIn("window.QuotationStockSelect2.bind(mainProducts.add(alternativeProducts))", self.js)

    def test_translation_keys(self):
        for key in ('stock', 'reserved', 'free', 'warehouse', 'unavailable', 'error', 'last_sale', 'last_quote', 'details'):
            for locale in self.locales:
                self.assertIn('quotation_stock_' + key, locale)

    def test_details_are_lazy_and_do_not_select(self):
        self.assertIn("button.addEventListener('mouseup', event => event.stopPropagation())", self.ui)
        self.assertIn("event.stopImmediatePropagation()", self.ui)
        self.assertIn("$(state.select).select2('close')", self.ui)
        self.assertIn("data: {format: 'json'}", self.ui)
        self.assertIn("request.abort()", self.ui)
        self.assertIn("can_view_documents", self.ui)

    def test_modal_uses_loaded_bootstrap_and_restores_context(self):
        self.assertIn("js/bootstrap.bundle.min.js", self.view)
        self.assertIn("new LegacyModal(dialog", self.ui)
        self.assertIn("plugin?.Constructor?.VERSION", self.ui)
        self.assertIn("Modal?.VERSION", self.ui)
        self.assertIn("$dialog.data('bs.modal', controller)", self.ui)
        self.assertIn("show: () => controller.show(), hide: () => controller.hide()", self.ui)
        self.assertIn("on: (event, handler) => $dialog.on(event + '.qgsReserve', handler)", self.ui)
        self.assertIn("modalController.on('hidden.bs.modal'", self.ui)
        self.assertIn("state.instance.trigger('query', {term: state.term})", self.ui)
        self.assertIn("state.select.value !== state.value", self.ui)
        self.assertIn("results.scrollTop = state.scrollTop", self.ui)
        self.assertIn("state.warehouseScroll.get(card.dataset.qgsItemId)", self.ui)
        self.assertIn("instance.results.loadMore()", self.ui)
        self.assertIn("reportReserveFailure()", self.ui)

    def test_compact_stock_and_commercial_columns(self):
        for cls in ('qgs-stock-summary', 'qgs-has-warehouses', 'qgs-commercial',
                    'qgs-actions', 'qgs-stats', 'qgs-inquiry'):
            self.assertIn(cls, self.ui)
            self.assertIn(cls, self.css)
        self.assertIn('summaryPanel.append(summary)', self.ui)
        self.assertIn('stock.append(scroll)', self.ui)
        self.assertIn('grid-row: 1 / 3', self.css)

    def test_product_pickers_and_hidden_form_fields_are_separate(self):
        self.assertIn('select.goods_code_alt', self.js)
        self.assertIn('select.goods_code', self.js)
        self.assertIn('input[name$="-goods_code_alt"]', self.js)
        self.assertIn('input[name$="-goods_code"]', self.js)
        self.assertIn("trigger('change.select2')", self.js)
        self.assertIn('writeQuotationProductFields(row, true, data.id, data.text)', self.js)
        self.assertIn('id="goods_code-{{ form_s.prefix }}"', self.item)
        self.assertIn('id="goods_code_alt-{{ form_s.prefix }}"', self.item)
        self.assertIn('form_s.goods_name_alt.value', self.item)
        self.assertIn('for hidden in form_s.hidden_fields', self.item)
