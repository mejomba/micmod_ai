"""Full-filter exports for the main order table only (no table redraw)."""
import csv
import io
import json
import logging
import re
from math import isfinite
from html.parser import HTMLParser
from itertools import islice
from tempfile import SpooledTemporaryFile

from django.http import FileResponse, JsonResponse
from django.db.models import Prefetch, OuterRef, Subquery, Sum
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from .order_list_access import (
    ORDER_PRICE_COLUMNS, PAYMENT_COLUMNS, can_view_order_payments, can_view_order_prices, restricted_payment_request,
)
from .datatable_export_rows import ExportRowMixin

logger = logging.getLogger(__name__)


class ExportParameterError(ValueError):
    """Safe, user-facing validation message (never raw database errors)."""


BATCH_SIZE = 200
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
        and (col['name'] not in ORDER_PRICE_COLUMNS or can_view_order_prices(user))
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


FORECAST_COLUMNS = {'estimated_arrive_date', 'forecast_source_code',
                    'forecast_status_code', 'forecast_delay', 'forecast_initial_at'}


def filtered_queryset(view, request, columns):
    from comments.models import Comments
    from workflow.models import WorkFlow
    from .models import GIOItem, PackingItem

    params = validated_parameters(view, request.POST)
    names = {col['name'] for col in columns}
    view._export_column_names = names
    # Keep annotations required by filters/sorting even if omitted from output.
    sort_names = {order.get_order_mode().lstrip('-') for order in params['orders']}
    view._export_skip_forecasts = not (
        (names | sort_names) & FORECAST_COLUMNS
        or any(request.POST.get(key) for key in ('forecast_status', 'forecast_from', 'forecast_to'))
    )
    view._export_skip_payment_rows = not bool(names & PAYMENT_COLUMNS)
    qs = view.get_initial_queryset(request)
    if getattr(view, 'payment_filter_error', ''):
        raise ValueError(view.payment_filter_error)
    # The complete schema is required for global search, column search and sort.
    qs = view.prepare_queryset(params, qs)
    # Only now project the row renderer and queryset optimizations.
    view.column_specs = columns
    view.disable_queryset_optimization_only = True
    qs = view.optimize_queryset(qs)
    related = set()
    for prefix in ('item', 'item_trade', 'customer_party_id', 'last_work_flow', 'creator_user', 'trade_user'):
        if prefix in names or any(name.startswith(prefix + '__') for name in names):
            related.add(prefix)
    if 'currency' in names:
        related.add('currency')
    if names & {'item__purchase_group'}:
        related.update(('item__purchase_group', 'item_trade__purchase_group'))
    if names & {'weight', 'item__batch_count'}:
        related.update(('item', 'item_trade'))
    if names & {'qi', 'qi__quotation', 'qi__quotation__id', 'customer_party_id'}:
        related.update(('qi__quotation__customer_party_id', 'customer_party_id'))
    if names & {'order_status_icon', 'work_day'}:
        related.add('last_work_flow')
    if related:
        qs = qs.select_related(*sorted(related))
    if names & {'comments', 'order_status_icon'}:
        qs = qs.prefetch_related(Prefetch(
            'comments', queryset=Comments.objects.filter(comment_title='R'),
            to_attr='_export_errors',
        ))
    if names & {'gio', 'gio_quantity', 'order_status_icon'}:
        qs = qs.prefetch_related(Prefetch(
            'gio_items', queryset=GIOItem.objects.select_related('gio').only(
                'id', 'order_id', 'quantity', 'gio_id', 'gio__id'),
            to_attr='_export_gio',
        ))
    if names & {'packing', 'packing_quantity', 'order_status_icon'}:
        qs = qs.prefetch_related(Prefetch(
            'packing_item_order', queryset=PackingItem.objects.select_related('packing').only(
                'id', 'order_id', 'quantity', 'packing_id',
                'packing__id', 'packing__packing_number', 'packing__is_deleted'),
            to_attr='_export_packing',
        ))
    if 'delay_reason__description' in names:
        qs = qs.prefetch_related('delay_reason')
    # Fetch only one workflow timestamp per order instead of every workflow row.
    if names & {'co_conf', 'trade_state_time'}:
        from django.contrib.contenttypes.models import ContentType
        workflow = WorkFlow.objects.filter(
            content_type=ContentType.objects.get_for_model(qs.model),
            object_id=OuterRef('pk'),
        )
        if 'co_conf' in names:
            qs = qs.annotate(_export_engineer_at=Subquery(
                workflow.filter(current_state_name='تایید مهندس').values('created_date')[:1],
            ))
        if 'trade_state_time' in names:
            qs = qs.annotate(_export_trade_at=Subquery(
                workflow.filter(state='تایید مدیر فروش', wf_status=3).order_by('id').values('created_date')[:1],
            ))
    return qs


def prepare_export_batch(view, batch):
    """Reuse receipt totals in the status icon; fall back for special cases."""
    if 'order_status_icon' not in view._export_column_names:
        return
    from .models import PackingItem
    # The standard packing_info property aggregates the same active rows and
    # truncates to int. Preserve its special handling of dependent and bazar
    # orders, zero/nonfinite quantities, and unexpected numeric data.
    ordinary = [obj for obj in batch if not obj.cancel and not obj.is_bazar
                and obj.final_quantity and isfinite(obj.final_quantity)]
    if not ordinary:
        return
    totals = dict(PackingItem.objects.filter(order_id__in=[obj.pk for obj in ordinary])
                  .order_by().values('order_id').annotate(total=Sum('wh_receipt_quantity'))
                  .values_list('order_id', 'total'))
    for obj in ordinary:
        total = totals.get(obj.pk) or 0
        if isfinite(total) and isfinite(total / obj.final_quantity * 100):
            obj._export_receipt_info = (int(total), obj.final_quantity)


def iter_rows(view, request, qs, columns):
    objects = qs.iterator(chunk_size=BATCH_SIZE)
    try:
        while True:
            batch = list(islice(objects, BATCH_SIZE))
            if not batch:
                break
            prepare_export_batch(view, batch)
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
    if not can_view_order_payments(request.user) and restricted_payment_request(request.POST, request.user):
        return JsonResponse({'error': 'دسترسی مجاز نیست.'}, status=403)
    kind = request.POST.get('export_format')
    if kind not in ('copy', 'excel', 'csv', 'pdf'):
        return JsonResponse({'error': 'نوع خروجی نامعتبر است.'}, status=400)

    # Import lazily to avoid a views/urls import cycle.
    from .views import OrderDataTableListView
    try:
        class ExportView(ExportRowMixin, OrderDataTableListView):
            pass

        view = ExportView()
        view.setup(request)
        view.initialize(request)
        columns = selected_export_columns(view, request.user, request.POST)
        if not columns:
            raise ValueError('ستونی برای خروجی وجود ندارد.')
        qs = filtered_queryset(view, request, columns)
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
