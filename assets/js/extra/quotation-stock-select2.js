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
    const initialized = new WeakSet();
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
        field(legacy, 'legacy_main', repo.stock_qty, true);
        field(legacy, 'legacy_other', repo.stock_qty_res, true);
        stock.append(legacy);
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
        window.requestAnimationFrame(fitDropdown);
        return $(card);
    }
    function fitDropdown() {
        const dropdown = document.querySelector('.select2-container--open .quotation-goods-select2');
        if (!dropdown) return;
        const wrapper = dropdown.closest('.select2-container--open');
        if (!wrapper) return;
        const bounds = dropdown.getBoundingClientRect();
        const width = document.documentElement.clientWidth;
        const dx = bounds.right > width - 8 ? width - 8 - bounds.right : bounds.left < 8 ? 8 - bounds.left : 0;
        if (dx) {
            const left = parseFloat(wrapper.style.left);
            if (Number.isFinite(left)) wrapper.style.left = (left + dx) + 'px';
        }
    }
    function bind(selects) {
        selects.off('.quotationStock').on('select2:open.quotationStock', function () {
            window.requestAnimationFrame(fitDropdown);
        });
    }
    document.addEventListener('dason:language-changed', function (event) {
        language = event.detail.language === 'fa' ? 'fa' : 'en';
        translations = event.detail.translations || {};
        document.querySelectorAll('.qgs-card').forEach(card => { card.dir = language === 'fa' ? 'rtl' : 'ltr'; });
    });
    window.addEventListener('resize', () => window.requestAnimationFrame(fitDropdown));
    window.QuotationStockSelect2 = {
        render, bind, fitDropdown, tr,
        markRow(row) {
            if (initialized.has(row)) return false;
            initialized.add(row);
            return true;
        }
    };
})(window, document, jQuery);
