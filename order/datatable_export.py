"""Full-filter exports for the main order table only (no table redraw)."""
import csv
import io
import json
import logging
import re
from html.parser import HTMLParser
from itertools import islice
from tempfile import SpooledTemporaryFile

from django.http import FileResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from .order_list_access import can_view_order_payments

logger = logging.getLogger(__name__)


class ExportParameterError(ValueError):
    """Safe, user-facing validation message (never raw database errors)."""


BATCH_SIZE = 200
PAYMENT_COLUMNS = {'payment', 'future_payments', 'past_payments'}
XLSX_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
INVALID_XML = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')


class CellText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        elif not self.hidden and tag in ('br', 'hr', 'p', 'div', 'li'):
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in ('p', 'div', 'li'):
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_cell(value):
    if value is None:
        return ''
    if isinstance(value, (int, float, bool)):
        return value
    if isinstance(value, (tuple, list)):
        return '\n'.join(str(plain_cell(v)) for v in value)
    parser = CellText()
    parser.feed(str(value))
    parser.close()
    return INVALID_XML.sub('', ''.join(parser.parts)).strip()


def spreadsheet_cell(value):
    # CSV and clipboard can be opened in spreadsheets. Do not execute user text.
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


def export_columns(view, user):
    return [
        col for col in view.column_specs
        if col['name'] and col.get('visible')
        and (col['name'] not in PAYMENT_COLUMNS or can_view_order_payments(user))
    ]


def selected_export_columns(view, user, post):
    """Project the output only; the full table schema still drives filters/order."""
    allowed = export_columns(view, user)
    # Older callers without a selection keep the original all-columns behavior.
    if 'export_columns' not in post:
        return allowed
    try:
        if len(post.getlist('export_columns')) != 1:
            raise ValueError
        selected = json.loads(post['export_columns'])
    except (ValueError, TypeError):
        raise ExportParameterError('انتخاب ستون‌های خروجی معتبر نیست.') from None
    if not isinstance(selected, list) or not selected:
        raise ExportParameterError('حداقل یک ستون برای خروجی انتخاب کنید.')
    allowed_names = {col['name'] for col in allowed}
    if (len(selected) > len(allowed_names)
            or any(not isinstance(name, str) or name not in allowed_names for name in selected)
            or len(set(selected)) != len(selected)):
        raise ExportParameterError('یک یا چند ستون انتخاب‌شده مجاز نیست.')
    # Never trust client-supplied ordering, titles or visibility.
    names = set(selected)
    return [col for col in allowed if col['name'] in names]


def validated_parameters(view, post):
    """Use only the server-defined column order, searchability and sortability."""
    data = post.copy()
    for i, col in enumerate(view.column_specs):
        prefix = 'columns[%d]' % i
        if data.get(prefix + '[name]') != col['name']:
            raise ExportParameterError('ستون‌های جدول تغییر کرده‌اند؛ صفحه را دوباره بارگذاری کنید.')
        data[prefix + '[data]'] = col['name']
        data[prefix + '[searchable]'] = 'true' if col['searchable'] else 'false'
        data[prefix + '[orderable]'] = 'true' if col['orderable'] else 'false'
        if not col['searchable']:
            data[prefix + '[search][value]'] = ''
    # Reject extra columns and invalid sort indices/directions rather than trusting POST.
    for key in data:
        match = re.match(r'^columns\[(\d+)\]', key)
        if match and int(match.group(1)) >= len(view.column_specs):
            raise ExportParameterError('ستون نامعتبر است.')
        match = re.fullmatch(r'order\[(\d+)\]\[column\]', key)
        if match:
            try:
                i = int(data[key])
            except (TypeError, ValueError):
                raise ExportParameterError('مرتب‌سازی نامعتبر است.') from None
            if not 0 <= i < len(view.column_specs) or not view.column_specs[i]['orderable']:
                raise ExportParameterError('مرتب‌سازی نامعتبر است.')
            direction_key = 'order[%s][dir]' % match.group(1)
            direction = data.get(direction_key)
            # OrderDataTableListView.get_initial_order uses legacy "des" and
            # "dsc". DataTables 1.13 forwards them unchanged; ajax_datatable
            # treats both as descending. Preserve the table's actual ordering.
            direction = {'des': 'desc', 'dsc': 'desc'}.get(direction, direction)
            if direction not in ('asc', 'desc'):
                raise ExportParameterError('مرتب‌سازی نامعتبر است.')
            data[direction_key] = direction
    data['start'], data['length'] = '0', '-1'
    return view.read_parameters(data)


def filtered_queryset(view, request):
    params = validated_parameters(view, request.POST)
    qs = view.get_initial_queryset(request)
    if getattr(view, 'payment_filter_error', ''):
        raise ValueError(view.payment_filter_error)
    # Row customization needs full model fields, not the library's deferred only().
    # Retain its normal relation optimizations and the payment prefetch.
    view.disable_queryset_optimization_only = True
    qs = view.optimize_queryset(qs)
    qs = qs.select_related(
        'item__brand', 'item__purchase_group', 'item_trade__brand',
        'item_trade__purchase_group', 'qi__quotation__customer_party_id',
        'customer_party_id', 'last_work_flow', 'currency', 'creator_user',
        'trade_user',
    ).prefetch_related('delay_reason')
    return view.prepare_queryset(params, qs)


def iter_rows(view, request, qs, columns):
    objects = qs.iterator(chunk_size=BATCH_SIZE)
    try:
        while True:
            batch = list(islice(objects, BATCH_SIZE))
            if not batch:
                break
            for row in view.prepare_results(request, batch):
                # customize_row may add non-table keys: never serialize them.
                yield [plain_cell(row.get(col['name'])) for col in columns]
    finally:
        objects.close()


def file_export(kind, headers, rows):
    output = SpooledTemporaryFile(max_size=4 * 1024 * 1024, mode='w+b')
    try:
        if kind == 'excel':
            workbook = Workbook(write_only=True)
            sheet = workbook.create_sheet('Orders')
            def append(values):
                cells = []
                for value in values:
                    if isinstance(value, str):
                        if len(value) > 32767:
                            raise ValueError('محتوای یکی از سلول‌ها بیش از ظرفیت Excel است.')
                        cell = WriteOnlyCell(sheet, value=value)
                        cell.data_type = 's'
                        cells.append(cell)
                    else:
                        cells.append(value)
                sheet.append(cells)
            append(headers)
            for row in rows:
                append(row)
            workbook.save(output)
            content_type, filename = XLSX_TYPE, 'orders.xlsx'
        else:
            output.write(b'\xef\xbb\xbf')
            buffer = io.StringIO(newline='')
            writer = csv.writer(buffer)
            def append(values):
                writer.writerow([spreadsheet_cell(value) for value in values])
                output.write(buffer.getvalue().encode('utf-8'))
                buffer.seek(0)
                buffer.truncate(0)
            append(headers)
            for row in rows:
                append(row)
            content_type, filename = 'text/csv; charset=utf-8', 'orders.csv'
        output.seek(0)
        return FileResponse(output, as_attachment=True, filename=filename, content_type=content_type)
    except BaseException:
        output.close()
        raise
    finally:
        rows.close()


@require_POST
@csrf_protect
def order_datatable_export(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'دسترسی مجاز نیست.'}, status=403)
    kind = request.POST.get('export_format')
    if kind not in ('copy', 'excel', 'csv', 'pdf'):
        return JsonResponse({'error': 'نوع خروجی نامعتبر است.'}, status=400)

    # Import lazily to avoid a views/urls import cycle.
    from .views import OrderDataTableListView
    try:
        view = OrderDataTableListView()
        view.setup(request)
        view.initialize(request)
        columns = selected_export_columns(view, request.user, request.POST)
        if not columns:
            raise ValueError('ستونی برای خروجی وجود ندارد.')
        qs = filtered_queryset(view, request)
        headers = [str(plain_cell(col['title'])) for col in columns]
        rows = iter_rows(view, request, qs, columns)
        if kind in ('excel', 'csv'):
            response = file_export(kind, headers, rows)
        else:
            # Browser Clipboard/PDF generation uses only the permitted plain cells.
            response = JsonResponse({'headers': headers, 'rows': list(rows)})
    except ExportParameterError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except (ValueError, KeyError, AssertionError, IndexError, TypeError):
        # Keep tracebacks in server logs, not in the user-facing response.
        logger.exception('Order DataTable export failed (format=%s)', kind)
        return JsonResponse({'error': 'تهیه خروجی ناموفق بود. فیلترها و داده‌ها را بررسی کنید.'}, status=400)
    response['Cache-Control'] = 'private, no-store'
    return response
