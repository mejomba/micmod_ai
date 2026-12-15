/* Main order table only. Leave DataTables' shared AJAX and buttons untouched. */
const OrderDatatableExport = (() => {
    function setup(table, options, url) {
        const status = $('#orderFullExportStatus');
        const csrf = $('#orderFullExportToken input[name="csrfmiddlewaretoken"]').val();
        const hasPaymentPanel = !!document.getElementById('tradePaymentPanel');
        let pendingDraw = null, acceptedResponse = null, snapshot = null, busy = false;

        function message(text, error = false) {
            status.toggleClass('text-danger', error).text(text);
        }
        function sync() {
            if ($.fn.dataTable.isDataTable(table[0])) {
                table.DataTable().buttons('.order-full-export').enable(!!snapshot && !busy);
            }
        }
        table.on('preXhr.dt.orderFullExport', (event, settings, data) => {
            pendingDraw = Number(data.draw);
            acceptedResponse = null;
            snapshot = null;
            sync();
        });
        table.on('xhr.dt.orderFullExport', (event, settings, json) => {
            // The trade AJAX handler may emit an empty synthetic draw on failure.
            if (!json || Number(json.draw) !== pendingDraw || json.error ||
                !Array.isArray(json.data) || !Number.isSafeInteger(Number(json.recordsFiltered)) ||
                Number(json.recordsFiltered) < 0 ||
                (hasPaymentPanel && (!json.payment_summary || json.payment_summary.error))) return;
            acceptedResponse = json;
        });
        table.on('draw.dt.orderFullExport', (event, settings) => {
            if (!acceptedResponse || Number(settings.iDraw) !== pendingDraw) return;
            const api = new $.fn.dataTable.Api(settings);
            // The library appends extraData/date filters in its ajax function, after preXhr.
            // ajax.params() is the actual request object, not just the preXhr subset.
            const data = api.ajax.params();
            if (!data || Number(data.draw) !== pendingDraw) return;
            snapshot = {data: $.extend(true, {}, data), count: Number(acceptedResponse.recordsFiltered)};
            sync();
        });

        function download(blob, filename) {
            const href = URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = href;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            link.remove();
            setTimeout(() => URL.revokeObjectURL(href), 1000);
        }
        function tsvCell(value) {
            let text = String(value == null ? '' : value).replace(/[\t\r\n]+/g, ' ');
            if (typeof value === 'string' && /^[\s]*[=+\-@]/.test(text)) text = "'" + text;
            return text;
        }
        async function copy(data) {
            const text = [data.headers, ...data.rows].map(row => row.map(tsvCell).join('\t')).join('\n');
            if (navigator.clipboard && window.isSecureContext) {
                try { await navigator.clipboard.writeText(text); return; } catch (_) {}
            }
            const input = document.createElement('textarea');
            input.value = text;
            input.style.position = 'fixed';
            input.style.opacity = '0';
            document.body.appendChild(input);
            input.select();
            try {
                if (!document.execCommand('copy')) throw new Error('کپی در مرورگر مجاز نیست؛ از CSV استفاده کنید.');
            } finally { input.remove(); }
        }
        async function pdf(data) {
            if (!window.pdfMake) throw new Error('کتابخانه PDF بارگذاری نشده است.');
            const body = [data.headers.map(text => ({text: String(text), bold: true})),
                ...data.rows.map(row => row.map(value => String(value == null ? '' : value)))];
            const doc = {pageOrientation: 'landscape', pageSize: 'A3',
                defaultStyle: {fontSize: 7}, content: [
                    {table: {headerRows: 1, widths: data.headers.map(() => '*'), body: body},
                     layout: 'lightHorizontalLines'}
                ]};
            const blob = await new Promise((resolve, reject) => {
                try { window.pdfMake.createPdf(doc).getBlob(resolve); } catch (error) { reject(error); }
            });
            download(blob, 'orders.pdf');
        }
        async function run(kind) {
            if (!snapshot || busy) return;
            const selected = snapshot;
            if ((kind === 'copy' || kind === 'pdf') && selected.count > 5000 &&
                !window.confirm('خروجی شامل ' + selected.count + ' سفارش است و ممکن است پردازش مرورگر طولانی شود. ادامه می‌دهید؟')) return;
            busy = true;
            sync();
            message('در حال تهیه خروجی ' + selected.count + ' سفارش بر اساس فیلتر انتخاب‌شده…');
            try {
                const payload = $.extend(true, {}, selected.data, {export_format: kind});
                const response = await fetch(url, {
                    method: 'POST', credentials: 'same-origin',
                    headers: {'X-CSRFToken': csrf, 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'},
                    body: $.param(payload)
                });
                if (!response.ok) {
                    let msg = 'تهیه خروجی ناموفق بود؛ دوباره تلاش کنید.';
                    try { const error = await response.json(); if (error.error) msg = error.error; } catch (_) {}
                    throw new Error(msg);
                }
                const type = response.headers.get('content-type') || '';
                if (kind === 'excel' || kind === 'csv') {
                    if (!type.includes(kind === 'excel' ? 'spreadsheetml' : 'text/csv')) throw new Error('پاسخ خروجی معتبر نیست.');
                    download(await response.blob(), kind === 'excel' ? 'orders.xlsx' : 'orders.csv');
                } else {
                    if (!type.includes('application/json')) throw new Error('پاسخ خروجی معتبر نیست.');
                    const data = await response.json();
                    if (!Array.isArray(data.headers) || !data.headers.length || !Array.isArray(data.rows)) throw new Error('پاسخ خروجی معتبر نیست.');
                    if (kind === 'copy') await copy(data);
                    else await pdf(data);
                }
                message('خروجی فیلتر انتخاب‌شده آماده شد.');
            } catch (error) {
                message(error.message || 'خطا در تهیه خروجی.', true);
            } finally {
                busy = false;
                sync();
            }
        }
        options.buttons = ['copy', 'excel', 'csv', 'pdf'].map(kind => ({
            extend: kind + 'Html5',
            className: 'order-full-export',
            enabled: false,
            action: function () { run(kind); }
        }));
    }
    return {setup};
})();
