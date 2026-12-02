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
    let modalController = null;
    let modalState = null;
    let restoreState = null;
    let layout = null;
    let openGeneration = 0;
    const configured = new WeakSet();
    const loadedPages = new WeakMap();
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
        card.dataset.qgsItemId = String(repo.id);
        card.dir = language === 'fa' ? 'rtl' : 'ltr';
        const header = node('div', 'qgs-header');
        const code = node('bdi', 'qgs-code', valueText(repo.id));
        const name = node('bdi', 'qgs-name', valueText(repo.text));
        name.dir = 'auto';
        const moq = node('div', 'qgs-moq');
        field(moq, 'moq', repo.moq, true);
        const identity = node('div', 'qgs-identity');
        identity.append(code, name);
        header.append(identity, moq);
        if (present(repo.parent_sku)) {
            const parent = node('div', 'qgs-parent');
            parent.append(label('parent'), node('bdi', '', valueText(repo.parent_sku)), node('bdi', '', valueText(repo.parent_part_number)));
            header.append(parent);
        }
        card.append(header);
        const grid = node('div', 'qgs-grid');
        const stock = node('div', 'qgs-stock-group');
        grid.append(stock);
        const summaryPanel = group(stock, 'total');
        summaryPanel.classList.add('qgs-stock-summary');
        const details = repo.stock_details;
        if (details && details.status === 'available') {
            const summary = node('div', 'qgs-totals');
            field(summary, 'stock', details.total_stock, true);
            field(summary, 'reserved', details.total_portal_reserved, true, 'qgs-reserved');
            field(summary, 'free', details.total_free, true, freeClass(details.total_free));
            summaryPanel.append(summary);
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
                table.append(thead, tbody); scroll.append(table);
                stock.classList.add('qgs-has-warehouses');
                stock.append(scroll);
            } else {
                summaryPanel.append(label('zero', 'div', 'qgs-status'));
            }
        } else {
            const state = details?.status;
            summaryPanel.append(label(['not_registered', 'error'].includes(state) ? state : 'unavailable', 'div', 'qgs-status'));
        }
        const legacy = node('div', 'qgs-legacy');
        field(legacy, 'legacy_main', repo.stock_qty, true).title = '2, 40';
        field(legacy, 'legacy_other', repo.stock_qty_res, true).title = '50, 51, 53, 54, 60, 61, 28, 84, 73, 74, 75, 76, 77, 78, 85';
        summaryPanel.append(legacy);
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
            const actions = node('div', 'qgs-actions');
            actions.append(button, label('detail_hint', 'small', 'qgs-detail-hint'));
            summaryPanel.append(actions);
        }
        const commercial = node('div', 'qgs-commercial');
        grid.append(commercial);
        const sale = group(commercial, 'last_sale');
        sale.classList.add('qgs-sale');
        field(sale, 'date', repo.f_date_cust);
        field(sale, 'qty', repo.f_qty_cust, true);
        field(sale, 'fee', repo.f_fee_cust, true);
        const quote = group(commercial, 'last_quote');
        quote.classList.add('qgs-quote');
        field(quote, 'date', repo.q_date_cust);
        field(quote, 'qty', repo.q_qty_cust, true);
        field(quote, 'fee', repo.q_fee_cust, true);
        const stats = group(commercial, 'stats');
        stats.classList.add('qgs-stats');
        field(stats, 'max', repo.max_price, true);
        field(stats, 'avg', repo.avg_price, true);
        const inquiry = group(commercial, 'inquiry');
        inquiry.classList.add('qgs-inquiry');
        const currency = document.getElementById('id_currency_ref');
        const currencyCode = currency?.value === '1' ? 'IRR' : currency?.value === '2' ? 'CNY' : currency?.selectedOptions?.[0]?.textContent;
        if (currencyCode) inquiry.querySelector('.qgs-group-title').append(node('bdi', 'qgs-currency', currencyCode));
        const prices = repo.rmb_final_price || repo.rial_final_price || {};
        ['express','air','sea'].forEach(key => field(inquiry, key, priceValue(prices[key]), true));
        field(inquiry, 'updated', repo.price_update_date);
        field(inquiry, 'market', repo.goods_price_market, true);
        field(inquiry, 'date', repo.goods_market_date);
        card.append(grid);
        return $(card);
    }
    function viewportHeight() {
        return document.documentElement.clientHeight || window.innerHeight;
    }
    function owningInstance(select = activeSelect) {
        return select && $(select).data('select2');
    }
    function isCurrent(state) {
        return !!state && state.select.isConnected && !state.select.disabled &&
            owningInstance(state.select) === state.instance;
    }
    function scrollHost(selection) {
        for (let parent = selection.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
            if (/(auto|scroll|overlay)/.test(window.getComputedStyle(parent).overflowY) &&
                parent.scrollHeight > parent.clientHeight) return parent;
        }
        return document.body;
    }
    function revealAnchor(state) {
        const height = viewportHeight();
        const desired = Math.min(height * .78, Math.max(100, height - 90));
        const selection = state.selection;
        const margin = Math.min(96, Math.round(height * .12));
        let rect = selection.getBoundingClientRect();
        if (rect.top >= margin && height - rect.bottom - 8 >= desired - 1) return;
        // Scroll once per opening (and resize), not on every result update.
        // Leave space for the portal's sticky header.
        const oldMargin = selection.style.scrollMarginTop;
        selection.style.scrollMarginTop = margin + 'px';
        try {
            selection.scrollIntoView({block: 'start', inline: 'nearest', behavior: 'instant'});
            rect = selection.getBoundingClientRect();
            const deficit = Math.ceil(desired - (height - rect.bottom - 8));
            // Last rows may be at the end of their scroll container. A temporary
            // spacer allows them to move upward without placing results above them.
            if (deficit > 2 && rect.top > margin + 2) {
                if (!state.spacer) {
                    state.spacer = node('div', 'qgs-scroll-room');
                    state.spacer.setAttribute('aria-hidden', 'true');
                    scrollHost(selection).append(state.spacer);
                }
                state.spacer.style.height = (state.spacer.offsetHeight + deficit + 8) + 'px';
                selection.scrollIntoView({block: 'start', inline: 'nearest', behavior: 'instant'});
            }
        } finally {
            selection.style.scrollMarginTop = oldMargin;
        }
    }
    function fitDropdown() {
        const state = layout;
        if (!state) return;
        if (!isCurrent(state) || !state.selection.isConnected) {
            stopLayout();
            if (activeSelect === state.select) activeSelect = null;
            return;
        }
        if (!state.wrapper.isConnected) return;
        const rect = state.selection.getBoundingClientRect();
        const height = viewportHeight();
        const available = Math.max(0, Math.min(height * .78, height - rect.bottom - 8));
        // Never flip above the input or leave an orphaned dropdown when the
        // user deliberately scrolls the active input out of the viewport.
        if (rect.top < 0 || rect.top >= height || available < 44) {
            $(state.select).select2('close');
            return;
        }
        state.wrapper.style.setProperty('--qgs-anchor-top', rect.bottom + 'px');
        state.wrapper.style.setProperty('--qgs-available-height', available + 'px');
        state.instance.dropdown.$dropdown.removeClass('select2-dropdown--above').addClass('select2-dropdown--below');
        state.instance.$container.removeClass('select2-container--above').addClass('select2-container--below');
    }
    function startLayout(select, instance) {
        stopLayout();
        const wrapper = instance?.dropdown?.$dropdownContainer?.[0];
        const selection = instance?.$selection?.[0];
        if (!wrapper?.querySelector('.quotation-goods-select2') || !selection) return;
        wrapper.classList.add('qgs-viewport-dropdown');
        const state = {select, instance, selection, wrapper, frame: 0, spacer: null};
        layout = state;
        state.schedule = () => {
            if (layout !== state || state.frame) return;
            state.frame = window.requestAnimationFrame(() => {
                state.frame = 0;
                if (layout === state) fitDropdown();
            });
        };
        state.resize = () => {
            if (layout !== state || !isCurrent(state)) return;
            revealAnchor(state);
            state.schedule();
        };
        revealAnchor(state);
        fitDropdown();
        if (layout !== state) return;
        window.addEventListener('scroll', state.schedule, true);
        window.addEventListener('resize', state.resize);
        if (window.ResizeObserver) {
            state.resizeObserver = new ResizeObserver(state.schedule);
            state.resizeObserver.observe(selection);
            if (selection.closest('.item')) state.resizeObserver.observe(selection.closest('.item'));
        }
        // Row insertion/removal or expansion above this row may change its
        // coordinates without changing the selection's own dimensions.
        if (window.MutationObserver) {
            state.observer = new MutationObserver(state.schedule);
            state.observer.observe(document.body, {childList: true, subtree: true});
        }
    }
    function stopLayout() {
        const state = layout;
        if (!state) return;
        layout = null;
        window.removeEventListener('scroll', state.schedule, true);
        window.removeEventListener('resize', state.resize);
        if (state.frame) window.cancelAnimationFrame(state.frame);
        state.resizeObserver?.disconnect();
        state.observer?.disconnect();
        state.spacer?.remove();
    }
    function captureDropdown() {
        const select = activeSelect, instance = owningInstance(select);
        if (!instance?.isOpen()) return null;
        const results = instance.results.$results[0];
        const highlighted = results.querySelector('.select2-results__option--highlighted .qgs-card');
        const warehouseScroll = new Map();
        results.querySelectorAll('.qgs-card').forEach(card => {
            const warehouse = card.querySelector('.qgs-warehouses');
            if (warehouse?.scrollTop) warehouseScroll.set(card.dataset.qgsItemId, warehouse.scrollTop);
        });
        return {select, instance, generation: openGeneration, value: select.value,
            term: instance.dropdown.$search?.val() || '',
            highlighted: highlighted?.dataset.qgsItemId, scrollTop: results.scrollTop,
            warehouseScroll, pages: loadedPages.get(instance) || 1};
    }
    function restoreDropdown(state) {
        if (!isCurrent(state) || state.select.value !== state.value ||
            openGeneration !== state.generation || activeSelect ||
            document.querySelector('.select2.select2-container--open')) return;
        // Do not steal focus from another selector opened in the meantime.
        state.instance.$selection?.[0]?.focus();
        restoreState = state;
        // A single query opens Select2 AND requests the previous term.
        // Calling open() then input.trigger('input') would send two queries.
        state.instance.dropdown.$search?.val(state.term);
        state.instance.trigger('query', {term: state.term});
        if (!state.instance.isOpen()) {
            restoreState = null;
            return;
        }
        state.instance.dropdown.$search?.val(state.term).trigger('focus');
    }
    function finishRestoration(instance, event) {
        const state = restoreState;
        if (!state || state.instance !== instance || !instance.isOpen() ||
            String(event.query?.term || '') !== state.term) return;
        const page = Number(event.query?.page || 1);
        // Replay only previously loaded pages, using Select2's normal
        // pagination and fresh server results; never reuse stale product data.
        if (page < state.pages && event.data?.pagination?.more && typeof instance.results.loadMore === 'function') {
            if (!instance.results.loading) instance.results.loadMore();
            return;
        }
        window.requestAnimationFrame(() => {
            if (restoreState !== state || !isCurrent(state) || !instance.isOpen()) return;
            const results = instance.results.$results[0];
            const cards = Array.from(results.querySelectorAll('.qgs-card'));
            const highlighted = cards.find(card => card.dataset.qgsItemId === state.highlighted);
            if (highlighted) $(highlighted.closest('.select2-results__option')).trigger('mouseenter');
            cards.forEach(card => {
                const warehouse = card.querySelector('.qgs-warehouses');
                if (warehouse && state.warehouseScroll.has(card.dataset.qgsItemId)) {
                    warehouse.scrollTop = state.warehouseScroll.get(card.dataset.qgsItemId);
                }
            });
            results.scrollTop = state.scrollTop;
            restoreState = null;
        });
    }
    function bind(selects) {
        selects.each(function () {
            const instance = owningInstance(this);
            if (!instance || configured.has(instance)) return;
            configured.add(instance);
            // Select2 4.0.13 otherwise freezes scrollable ancestors on open.
            // Replace those positioning hooks only on this enhanced instance;
            // our active-layout listeners handle scroll and resize instead.
            instance.dropdown._attachPositioningHandler = function () {};
            instance.dropdown._detachPositioningHandler = function () {};
            const select = this;
            const destroy = instance.destroy;
            instance.destroy = function () {
                if (layout?.instance === instance) stopLayout();
                if (activeSelect === select) activeSelect = null;
                if (restoreState?.instance === instance) restoreState = null;
                $(select).off('.quotationStock');
                return destroy.apply(this, arguments);
            };
            for (const eventName of ['results:all', 'results:append']) {
                instance.on(eventName, event => {
                    loadedPages.set(instance, Number(event.query?.page || 1));
                    if (layout?.instance === instance) layout.schedule();
                    finishRestoration(instance, event);
                });
            }
            instance.on('results:message', () => {
                if (restoreState?.instance === instance) restoreState = null;
                if (layout?.instance === instance) layout.schedule();
            });
            instance.on('query', event => {
                if (restoreState?.instance === instance && String(event.term || '') !== restoreState.term) restoreState = null;
            });
            // Cancel a replay immediately if the user starts a new search.
            instance.dropdown.$search?.on('input.quotationStock', () => {
                if (restoreState?.instance === instance) restoreState = null;
            });
        });
        selects.off('.quotationStock')
            .on('select2:open.quotationStock', function () {
                if (activeSelect && activeSelect !== this) $(activeSelect).select2('close');
                activeSelect = this;
                openGeneration++;
                if (restoreState && restoreState.select !== this) restoreState = null;
                startLayout(this, owningInstance(this));
            })
            .on('select2:close.quotationStock', function () {
                if (layout?.select === this) stopLayout();
                if (restoreState?.select === this) restoreState = null;
                if (activeSelect === this) activeSelect = null;
            });
    }
    function makeModalController(dialog) {
        // Metronic and the quotation template can load different Bootstrap
        // versions. The global constructor and jQuery plugin need not agree
        // (Bootstrap 5 registers its jQuery plugin on DOMContentLoaded).
        // Bootstrap 4 emits jQuery events even when constructed directly.
        const plugin = $.fn.modal;
        const Modal = window.bootstrap?.Modal;
        const LegacyModal = /^4\./.test(plugin?.Constructor?.VERSION || '') ? plugin.Constructor :
            (/^4\./.test(Modal?.VERSION || '') ? Modal : null);
        if (typeof LegacyModal === 'function') {
            const $dialog = $(dialog);
            // Pin this instance for the entire reservation lifecycle. Calling
            // $dialog.modal() later could invoke a different Bootstrap plugin.
            const controller = new LegacyModal(dialog, {backdrop: true, keyboard: true, focus: true, show: false});
            $dialog.data('bs.modal', controller);
            return {show: () => controller.show(), hide: () => controller.hide(),
                on: (event, handler) => $dialog.on(event + '.qgsReserve', handler)};
        }
        if (typeof Modal === 'function') {
            const controller = Modal.getOrCreateInstance ? Modal.getOrCreateInstance(dialog) :
                (Modal.getInstance?.(dialog) || new Modal(dialog));
            return {show: () => controller.show(), hide: () => controller.hide(),
                on: (event, handler) => dialog.addEventListener(event, handler)};
        }
        if (typeof plugin === 'function') {
            const $dialog = $(dialog);
            plugin.call($dialog, {show: false});
            return {show: () => plugin.call($dialog, 'show'), hide: () => plugin.call($dialog, 'hide'),
                on: (event, handler) => $dialog.on(event + '.qgsReserve', handler)};
        }
        throw new Error('No compatible Bootstrap Modal API');
    }
    function reportReserveFailure() {
        const search = owningInstance()?.dropdown?.$dropdown?.[0]?.querySelector('.select2-search--dropdown');
        if (search?.isConnected) {
            search.querySelector('.qgs-reserve-open-error')?.remove();
            const error = label('detail_error', 'div', 'qgs-reserve-open-error');
            error.setAttribute('role', 'alert');
            search.append(error);
        } else {
            window.alert(tr('detail_error'));
        }
    }
    function reserveModal() {
        if (modal && modalController) return modal;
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
        close.addEventListener('click', () => modalController?.hide());
        close.append(label('close'));
        header.append(title, close);
        const body = node('div', 'modal-body');
        body.append(label('detail_note', 'p', 'text-muted'));
        const results = node('div', 'qgs-reserve-results');
        results.setAttribute('aria-live', 'polite');
        body.append(results);
        content.append(header, body); dialog.append(content); modal.append(dialog);
        document.body.append(modal);
        try {
            modalController = makeModalController(modal);
        } catch (error) {
            modal.remove();
            modal = null;
            throw error;
        }
        modalController.on('hide.bs.modal', () => {
            if (pendingReserve) {
                const request = pendingReserve;
                pendingReserve = null;
                request.abort();
            }
        });
        modalController.on('hidden.bs.modal', () => {
            results.replaceChildren();
            const state = modalState;
            modalState = null;
            if (state) restoreDropdown(state);
        });
        return modal;
    }
    function openReserve(pk) {
        if (!/^\d+$/.test(String(pk)) || modalState) return;
        const state = captureDropdown();
        if (!state) return;
        let dialog;
        // Initialize before closing the current dropdown, so a missing
        // modal API does not silently discard the user's search.
        try {
            dialog = reserveModal();
        } catch (error) {
            console.error('Quotation reservation modal initialization failed', error);
            reportReserveFailure();
            return;
        }
        dialog.dir = language === 'fa' ? 'rtl' : 'ltr';
        const result = dialog.querySelector('.qgs-reserve-results');
        result.replaceChildren(label('loading', 'div', 'text-muted'));
        modalState = state;
        try {
            $(state.select).select2('close');
            modalController.show();
        } catch (error) {
            console.error('Quotation reservation modal opening failed', error);
            modalState = null;
            reportReserveFailure();
            restoreDropdown(state);
            return;
        }
        const xhr = $.ajax({
            type: 'GET', url: '/order/portal_reserve/' + encodeURIComponent(pk) + '/',
            data: {format: 'json'}, dataType: 'json', cache: false
        });
        pendingReserve = xhr;
        xhr.done(data => {
            if (pendingReserve !== xhr) return;
            result.replaceChildren();
            if (!Array.isArray(data?.rows)) {
                result.append(label('detail_error', 'div', 'text-danger'));
                return;
            }
            const rows = data.rows;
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
        if (!event.altKey || event.key.toLowerCase() !== 'r' || !activeSelect || modalState) return;
        const button = owningInstance()?.results.$results[0].querySelector('.select2-results__option--highlighted [data-reserve-pk]');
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
