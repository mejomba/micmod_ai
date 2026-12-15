/* Keep the stock HTML5 formatters, but use the complete accepted server filter. */
const OrderListFullExport = (() => {
    function buttons(table, url, extraData) {
        let snapshot = null;
        let busy = false;
        table.on('preXhr.dt', () => { snapshot = null; });
        table.on('draw.dt', () => {
            const dt = table.DataTable();
            const params = dt.ajax.params();
            if (params && Number(params.draw) === dt.settings()[0].iDraw) {
                snapshot = $.extend(true, {}, params, extraData);
            }
        });
        return ['copyHtml5', 'excelHtml5', 'csvHtml5', 'pdfHtml5'].map(kind => ({
            extend: kind,
            exportOptions: { columns: ':visible' },
            action: function(event, dt, node, config) {
                if (busy || !snapshot) return;
                const button = this;
                const settings = dt.settings()[0];
                const indices = dt.columns(':visible').indexes().toArray().filter(i => {
                    const col = settings.aoColumns[i];
                    return col.sName && typeof col.mData === 'string';
                });
                if (!indices.length) return;
                const payload = $.extend(true, {}, snapshot, {start: 0, length: -1});
                const headers = dt.buttons.exportData({columns: indices});
                busy = true;
                button.processing(true);
                $.ajax({
                    type: 'POST', url, data: payload, dataType: 'json', cache: false,
                    headers: {'X-CSRFToken': $('#orderListExportCsrf input').val()}
                }).then(response => {
                    if (Number(response.draw) !== Number(payload.draw) ||
                        !Array.isArray(response.data) ||
                        response.data.length !== Number(response.recordsFiltered) ||
                        (response.payment_summary && response.payment_summary.error)) {
                        throw new Error('Incomplete or invalid export');
                    }
                    const strip = $.fn.dataTable.Buttons.stripData;
                    headers.body = response.data.map(row => indices.map(i => {
                        const value = row[settings.aoColumns[i].mData];
                        let result = strip(value == null ? '' : value, {
                            stripHtml: true, stripNewlines: true, decodeEntities: true, trim: true
                        });
                        // CSV can execute spreadsheet formulas when opened in Excel.
                        if (kind === 'csvHtml5' && typeof result === 'string' &&
                            /^[\\s]*[=+@-]/.test(result) && !/^-?\\d+(\\.\\d+)?$/.test(result)) {
                            result = "'" + result;
                        }
                        return result;
                    }));
                    const original = dt.buttons.exportData;
                    try {
                        dt.buttons.exportData = () => headers;
                        $.fn.dataTable.ext.buttons[kind].action.call(button, event, dt, node, config);
                    } finally {
                        dt.buttons.exportData = original;
                    }
                }).then(null, () => {
                    alert('تهیه خروجی ناموفق بود. فیلترها و داده‌ها را بررسی کنید.');
                }).always(() => {
                    busy = false;
                    button.processing(false);
                });
            }
        }));
    }
    return {buttons};
})();
