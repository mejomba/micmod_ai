/* Only loaded on the quotation view. All returned strings are inserted as text. */
(function (window, document, $) {
    'use strict';
    const prefix = 'quotation_stock_';
    const labels = {
  "code": [
    "کد",
    "Code"
  ],
  "moq": [
    "حداقل تعداد",
    "MOQ"
  ],
  "parent": [
    "کد مادر",
    "Parent item"
  ],
  "stock": [
    "موجودی",
    "Stock"
  ],
  "reserved": [
    "رزرو پرتال",
    "Portal reserved"
  ],
  "free": [
    "آزاد",
    "Free"
  ],
  "warehouse": [
    "انبار",
    "Warehouse"
  ],
  "total": [
    "مجموع همه انبارها",
    "All warehouses"
  ],
  "legacy_main": [
    "سپیدار: مرکزی + انبار ۵",
    "Sepidar: central + warehouse 5"
  ],
  "legacy_other": [
    "سپیدار: سایر انبارهای منتخب",
    "Sepidar: other selected warehouses"
  ],
  "last_sale": [
    "آخرین فروش مشتری",
    "Last customer sale"
  ],
  "last_quote": [
    "آخرین پیش‌فاکتور مشتری",
    "Last customer quotation"
  ],
  "date": [
    "تاریخ",
    "Date"
  ],
  "qty": [
    "تعداد",
    "Qty"
  ],
  "fee": [
    "قیمت واحد",
    "Unit price"
  ],
  "stats": [
    "آمار قیمت فروش",
    "Sales price statistics"
  ],
  "max": [
    "بیشترین",
    "Max"
  ],
  "avg": [
    "میانگین",
    "Average"
  ],
  "inquiry": [
    "قیمت استعلام",
    "Inquiry price"
  ],
  "express": [
    "اکسپرس",
    "Express"
  ],
  "air": [
    "هوایی",
    "Air"
  ],
  "sea": [
    "دریایی",
    "Sea"
  ],
  "updated": [
    "بروزرسانی",
    "Updated"
  ],
  "market": [
    "بازار",
    "Market"
  ],
  "unavailable": [
    "اطلاعات موجودی در دسترس نیست",
    "Stock information unavailable"
  ],
  "not_registered": [
    "در سپیدار ثبت نشده",
    "Not registered in Sepidar"
  ],
  "error": [
    "خطا در دریافت موجودی",
    "Stock retrieval failed"
  ],
  "zero": [
    "موجودی و رزرو همه انبارها صفر است",
    "All warehouse stock and reservations are zero"
  ],
  "details": [
    "جزئیات رزرو",
    "Reservation details"
  ],
  "detail_hint": [
    "برای نتیجه برجسته: Alt+R",
    "Highlighted result: Alt+R"
  ],
  "loading": [
    "در حال دریافت اطلاعات…",
    "Loading…"
  ],
  "no_results": [
    "کالایی یافت نشد",
    "No items found"
  ],
  "search_error": [
    "خطا در جستجوی کالا",
    "Item search failed"
  ],
  "search_hint": [
    "کد یا نام کالا را وارد کنید",
    "Enter item code or name"
  ],
  "detail_note": [
    "جزئیات اسناد شامل WhReserve نیز هست؛ مجموع آن لزوماً با رزرو محاسباتی برابر نیست.",
    "Documents may include WhReserve; their total can differ from the calculated reservation."
  ],
  "detail_error": [
    "دریافت جزئیات رزرو ناموفق بود.",
    "Could not load reservation details."
  ],
  "close": [
    "بستن",
    "Close"
  ]
};
    Object.assign(labels, {
  "no_documents": [
    "سند رزرو قابل مشاهده‌ای وجود ندارد",
    "No accessible reservation documents"
  ],
  "expert": [
    "کارشناس",
    "Expert"
  ],
  "factor": [
    "فاکتور",
    "Invoice"
  ],
  "row": [
    "ردیف",
    "Row"
  ],
  "source": [
    "منبع",
    "Source"
  ],
  "order_link": [
    "ارتباط سفارش",
    "Linked order"
  ],
  "received_order": [
    "سفارش رسیدشده",
    "Received order"
  ],
  "wh_reserve": [
    "رزرو انبار (WhReserve)",
    "Warehouse reserve (WhReserve)"
  ]
});
    const initialized = new WeakSet();
    let activeSelect = null;
    let pendingReserve = null;
    let modal = null;
    let modalFocus = null;
    let translations = {};
    let language = localStorage.getItem('Dason-language') === 'en' ? 'en' : 'fa';
    const langIndex = () => language === 'fa' ? 0 : 1;
    const tr = key => translations[prefix + key] || labels[key]?.[langIndex()] || key;
    function node(tag, cls, value) {
        const el = document.createElement(tag);
        if (cls) el.className = cls;
        if (value !== undefined && value !== null) el.textContent = String(value);
        return el;
    }
    function label(key, tag = 'span', cls = '') {
        const el = node(tag, cls, tr(key));
        el.dataset.key = prefix + key;
        return el;
    }
    function present(value) {
        return value !== undefined && value !== null && value !== '';
    }
    function amount(value) {
        if (!present(value) || !Number.isFinite(Number(value))) return '—';
        return Number(value).toLocaleString('en-US', {maximumFractionDigits: 8});
    }
    function valueText(value, numeric = false) {
        return numeric ? amount(value) : present(value) ? String(value) : '—';
    }
    function field(parent, key, value, numeric = false, cls = '') {
        const line = node('div', 'qgs-field ' + cls);
        line.append(label(key, 'span', 'qgs-label'), node('bdi', 'qgs-value', valueText(value, numeric)));
        parent.append(line);
        return line;
    }
    function group(parent, key) {
        const el = node('section', 'qgs-group');
        el.append(label(key, 'div', 'qgs-group-title'));
        parent.append(el);
        return el;
    }
    function freeClass(value) {
        if (!present(value) || !Number.isFinite(Number(value))) return '';
        return Number(value) > 0 ? 'qgs-positive' : Number(value) < 0 ? 'qgs-negative' : 'qgs-zero';
    }
    function priceValue(price) {
        return price && typeof price === 'object' ? price.price : price;
    }
    function protectWarehouseScroll(scroll) {
        // Select2 4.0.13 handles mousewheel on the outer results list and
        // cancels the native wheel at its own boundaries, even when the
        // event originated in a nested scroller. Keep native scrolling
        // while the warehouse list has room; let it chain at the boundary.
        scroll.addEventListener('wheel', event => {
            if (!event.deltaY || event.ctrlKey) return;
            const remaining = scroll.scrollHeight - scroll.clientHeight - scroll.scrollTop;
            if ((event.deltaY < 0 && scroll.scrollTop > 0) ||
                (event.deltaY > 0 && remaining > 1)) {
                event.stopPropagation();
            }
        }, {passive: true});
        // The warehouse table is an inspection area. Select2 selects on
        // delegated mouseup; never turn a scrollbar interaction into a selection.
        scroll.addEventListener('mousedown', event => event.stopPropagation());
        scroll.addEventListener('mouseup', event => event.stopPropagation());
    }
    function render(repo) {
        if (repo.loading) return repo.text;
        const card = node('div', 'qgs-card');
        card.dir = language === 'fa' ? 'rtl' : 'ltr';
        const header = node('div', 'qgs-header');
        const code = node('bdi', 'qgs-code', valueText(repo.id));
        const name = node('bdi', 'qgs-name', valueText(repo.text));
        name.dir = 'auto';
        const moq = node('div', 'qgs-moq');
        field(moq, 'moq', repo.moq, true);
        header.append(code, name, moq);
        card.append(header);
        if (present(repo.parent_sku)) {
            const parent = node('div', 'qgs-parent');
            parent.append(label('parent'), node('bdi', '', valueText(repo.parent_sku)), node('bdi', '', valueText(repo.parent_part_number)));
            card.append(parent);
        }
        const grid = node('div', 'qgs-grid');
        const stock = group(grid, 'total');
        stock.classList.add('qgs-stock-group');
        const details = repo.stock_details;
        if (details && details.status === 'available') {
            const summary = node('div', 'qgs-totals');
            field(summary, 'stock', details.total_stock, true);
            field(summary, 'reserved', details.total_portal_reserved, true, 'qgs-reserved');
            field(summary, 'free', details.total_free, true, freeClass(details.total_free));
            stock.append(summary);
            const warehouses = Array.isArray(details.warehouses) ? details.warehouses : [];
            if (warehouses.length) {
                const scroll = node('div', 'qgs-warehouses');
                protectWarehouseScroll(scroll);
                const table = node('table', 'qgs-table');
                const thead = node('thead');
                const headRow = node('tr');
                ['warehouse','stock','reserved','free'].forEach(key => {
                    const th = label(key, 'th'); th.scope = 'col'; headRow.append(th);
                });
                thead.append(headRow);
                const tbody = node('tbody');
                warehouses.forEach(row => {
                    const tr = node('tr');
                    const title = node('th', 'qgs-warehouse-name', row.warehouse_name || row.warehouse_code);
                    title.scope = 'row';
                    tr.append(title, node('td', '', amount(row.stock)), node('td','qgs-reserved', amount(row.portal_reserved)), node('td',freeClass(row.free), amount(row.free)));
                    tbody.append(tr);
                });
                table.append(thead, tbody); scroll.append(table); stock.append(scroll);
            } else {
                stock.append(label('zero', 'div', 'qgs-status'));
            }
        } else {
            const state = details?.status;
            stock.append(label(['not_registered', 'error'].includes(state) ? state : 'unavailable', 'div', 'qgs-status'));
        }
        const legacy = node('div', 'qgs-legacy');
        field(legacy, 'legacy_main', repo.stock_qty, true).title = '2, 40';
        field(legacy, 'legacy_other', repo.stock_qty_res, true).title = '50, 51, 53, 54, 60, 61, 28, 84, 73, 74, 75, 76, 77, 78, 85';
        stock.append(legacy);
        if (details?.can_view_documents && /^\d+$/.test(String(details.portal_item_pk))) {
            const button = node('button', 'qgs-details-button');
            button.type = 'button';
            button.tabIndex = -1;
            button.dataset.reservePk = String(details.portal_item_pk);
            button.append(label('details'));
            button.setAttribute('aria-keyshortcuts', 'Alt+R');
            button.title = tr('detail_hint');
            // Select2 selects on mouseup on its delegated result handler.
            button.addEventListener('mousedown', event => { event.preventDefault(); event.stopPropagation(); });
            button.addEventListener('mouseup', event => event.stopPropagation());
            button.addEventListener('click', event => {
                event.preventDefault(); event.stopPropagation();
                openReserve(button.dataset.reservePk);
            });
            stock.append(button);
            stock.append(label('detail_hint', 'small', 'qgs-detail-hint'));
        }
        const sale = group(grid, 'last_sale');
        field(sale, 'date', repo.f_date_cust);
        field(sale, 'qty', repo.f_qty_cust, true);
        field(sale, 'fee', repo.f_fee_cust, true);
        const quote = group(grid, 'last_quote');
        field(quote, 'date', repo.q_date_cust);
        field(quote, 'qty', repo.q_qty_cust, true);
        field(quote, 'fee', repo.q_fee_cust, true);
        const stats = group(grid, 'stats');
        field(stats, 'max', repo.max_price, true);
        field(stats, 'avg', repo.avg_price, true);
        const inquiry = group(grid, 'inquiry');
        const currency = document.getElementById('id_currency_ref');
        const currencyCode = currency?.value === '1' ? 'IRR' : currency?.value === '2' ? 'CNY' : currency?.selectedOptions?.[0]?.textContent;
        if (currencyCode) inquiry.querySelector('.qgs-group-title').after(node('bdi', 'qgs-currency', currencyCode));
        const prices = repo.rmb_final_price || repo.rial_final_price || {};
        ['express','air','sea'].forEach(key => field(inquiry, key, priceValue(prices[key]), true));
        field(inquiry, 'updated', repo.price_update_date);
        field(inquiry, 'market', repo.goods_price_market, true);
        field(inquiry, 'date', repo.goods_market_date);
        card.append(grid);
        return $(card);
    }
    function fitDropdown() {
        // Use the owning Select2 instance, not a document-wide open dropdown.
        // CSS handles sizing, centering, result growth and viewport resizing.
        const instance = activeSelect && $(activeSelect).data('select2');
        const wrapper = instance?.dropdown?.$dropdownContainer?.[0];
        if (wrapper?.querySelector('.quotation-goods-select2')) {
            wrapper.classList.add('qgs-viewport-dropdown');
        }
    }
    function bind(selects) {
        selects.off('.quotationStock')
            .on('select2:open.quotationStock', function () {
                activeSelect = this;
                fitDropdown();
            })
            .on('select2:close.quotationStock', function () {
                if (activeSelect === this) activeSelect = null;
            });
    }
    function reserveModal() {
        if (modal) return modal;
        modal = node('div', 'modal fade qgs-reserve-modal');
        modal.id = 'qgs-reserve-modal';
        modal.tabIndex = -1;
        modal.setAttribute('aria-labelledby', 'qgs-reserve-title');
        const dialog = node('div', 'modal-dialog modal-lg modal-dialog-scrollable');
        const content = node('div', 'modal-content');
        const header = node('div', 'modal-header');
        const title = label('details', 'h5', 'modal-title');
        title.id = 'qgs-reserve-title';
        const close = node('button', 'btn btn-sm btn-secondary');
        close.type = 'button';
        close.dataset.bsDismiss = 'modal';
        close.append(label('close'));
        header.append(title, close);
        const body = node('div', 'modal-body');
        body.append(label('detail_note', 'p', 'text-muted'));
        const results = node('div', 'qgs-reserve-results');
        results.setAttribute('aria-live', 'polite');
        body.append(results);
        content.append(header, body); dialog.append(content); modal.append(dialog);
        document.body.append(modal);
        modal.addEventListener('hide.bs.modal', () => {
            if (pendingReserve) {
                pendingReserve.abort();
                pendingReserve = null;
            }
        });
        modal.addEventListener('hidden.bs.modal', () => {
            results.replaceChildren();
            if (modalFocus?.isConnected) modalFocus.focus();
            modalFocus = null;
        });
        return modal;
    }
    function openReserve(pk) {
        if (!/^\d+$/.test(String(pk)) || !window.bootstrap?.Modal) return;
        const selected = activeSelect;
        const instance = selected && $(selected).data('select2');
        modalFocus = instance?.$selection?.[0] || selected;
        if (selected) $(selected).select2('close');
        const dialog = reserveModal();
        dialog.dir = language === 'fa' ? 'rtl' : 'ltr';
        const result = dialog.querySelector('.qgs-reserve-results');
        if (pendingReserve) pendingReserve.abort();
        result.replaceChildren(label('loading', 'div', 'text-muted'));
        window.bootstrap.Modal.getOrCreateInstance(dialog).show();
        const xhr = $.ajax({
            type: 'GET', url: '/order/portal_reserve/' + encodeURIComponent(pk) + '/',
            data: {format: 'json'}, dataType: 'json', cache: false
        });
        pendingReserve = xhr;
        xhr.done(data => {
            if (pendingReserve !== xhr) return;
            result.replaceChildren();
            const rows = Array.isArray(data.rows) ? data.rows : [];
            if (!rows.length) {
                result.append(label('no_documents', 'div', 'text-muted'));
                return;
            }
            const table = node('table', 'table table-sm table-bordered qgs-reserve-table');
            const head = node('thead'), tr = node('tr');
            ['expert','warehouse','qty','factor','row','source'].forEach(key => {
                const th = label(key, 'th'); th.scope = 'col'; tr.append(th);
            });
            head.append(tr);
            const body = node('tbody');
            rows.forEach(row => {
                const line = node('tr');
                line.append(node('td', '', valueText(row.creator_user)),
                    node('td', '', valueText(row.warehouse)), node('td', '', amount(row.quantity)),
                    node('td', '', valueText(row.factor)), node('td', '', valueText(row.row_index)),
                    ['order_link','received_order','wh_reserve'].includes(row.source)
                        ? label(row.source, 'td') : node('td', '', '—'));
                body.append(line);
            });
            table.append(head, body); result.append(table);
        });
        xhr.fail((_, status) => {
            if (pendingReserve === xhr && status !== 'abort') {
                result.replaceChildren(label('detail_error', 'div', 'text-danger'));
            }
        });
        xhr.always(() => { if (pendingReserve === xhr) pendingReserve = null; });
    }
    document.addEventListener('keydown', function (event) {
        if (!event.altKey || event.key.toLowerCase() !== 'r' || !activeSelect) return;
        const button = document.querySelector('.quotation-goods-select2 .select2-results__option--highlighted [data-reserve-pk]');
        if (!button) return;
        event.preventDefault(); event.stopImmediatePropagation();
        openReserve(button.dataset.reservePk);
    }, true);
    document.addEventListener('dason:language-changed', function (event) {
        language = event.detail.language === 'fa' ? 'fa' : 'en';
        translations = event.detail.translations || {};
        document.querySelectorAll('.qgs-card, .qgs-reserve-modal').forEach(card => { card.dir = language === 'fa' ? 'rtl' : 'ltr'; });
    });
    window.QuotationStockSelect2 = {
        render, bind, fitDropdown, tr,
        select2Language: {
            noResults: () => tr('no_results'),
            searching: () => tr('loading'),
            errorLoading: () => tr('search_error'),
            inputTooShort: () => tr('search_hint')
        },
        markRow(row) {
            if (initialized.has(row)) return false;
            initialized.add(row);
            return true;
        }
    };
})(window, document, jQuery);
