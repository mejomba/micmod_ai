"""Bounded read-only scheduling centre autocomplete.

The caller has already checked document-kind permissions. Sales choices
are scoped by the same independently authorized sales documents as the report,
not by the global Customer or Item tables.
"""
from django.db.models import Case, CharField, F, Q, When
from django.db.models.functions import Cast, Coalesce
from django.http import JsonResponse
from .scheduling_center import document_queryset
from .scheduling_center_invoice import candidate_lines
from .scheduling_center_sales import visible_invoices, visible_quotations

LIMIT = 20
LOOKUPS = {'order': ('customer','sku','factor_id','quotation_id'),
           'invoice': ('customer','sku','factor_id'), 'packing': ()}


def customer_rows(qs, invoice, term):
    if invoice:
        qs = qs.annotate(choice_id=Coalesce('customer_party_id_id','q__customer_party_id_id'),
            choice_name=Case(When(customer_party_id__isnull=False,then=F('customer_party_id__title')),
                default=F('q__customer_party_id__title'),output_field=CharField()))
    else:
        qs = qs.annotate(choice_id=F('customer_party_id_id'),choice_name=F('customer_party_id__title'))
    qs = qs.annotate(choice_text=Cast('choice_id',CharField())).filter(choice_id__isnull=False)
    return list(qs.filter(Q(choice_name__icontains=term)|Q(choice_text__startswith=term))
        .order_by('choice_name','choice_id').values_list('choice_id','choice_name').distinct()[:LIMIT+1])


def lookup_response(request,kind):
    field = request.GET.get('lookup')
    term = (request.GET.get('term') or '').strip()
    if field not in LOOKUPS[kind] or len(term)>150:
        return JsonResponse({'error':'Invalid lookup'},status=400)
    if len(term)<(1 if field in ('factor_id','quotation_id') else 2):
        return JsonResponse({'results':[],'more':False})
    user = request.user
    # SKU/quotation queries do not need an unrelated invoice scope lookup.
    if field in ('customer','factor_id'):
        invoices = visible_invoices(user)
        if kind=='invoice':
            invoices = invoices.filter(sepidar_id__isnull=True)
    rows = []
    more = False
    if field=='customer':
        candidates = customer_rows(invoices,True,term)
        if kind=='order':
            candidates += customer_rows(visible_quotations(user),False,term)
            candidates += customer_rows(document_queryset(user,'order',{}),False,term)
        merged = {}
        for ident,name in candidates:
            merged[str(ident)] = str(name or ident)
        ordered = sorted(merged.items(),key=lambda row:(row[1].casefold(),row[0]))
        more = len(ordered)>LIMIT
        rows = [(ident,name+' · '+ident) for ident,name in ordered[:LIMIT]]
    elif field=='sku':
        if kind=='order':
            qs = document_queryset(user,'order',{}).annotate(choice_sku=F('final_sku'),choice_part=F('final_part'))
        else:
            qs = candidate_lines(user,{}).annotate(choice_sku=F('goods_code__sku'),choice_part=F('goods_code__part_number'))
        qs = qs.filter(choice_sku__isnull=False).exclude(choice_sku='').filter(
            Q(choice_sku__icontains=term)|Q(choice_part__icontains=term))
        candidates = list(qs.order_by('choice_sku','choice_part').values_list('choice_sku','choice_part').distinct()[:LIMIT+1])
        more = len(candidates)>LIMIT
        rows = [(str(sku), ' / '.join(str(v) for v in (sku,part) if v)) for sku,part in candidates[:LIMIT]]
    else:
        qs = invoices if field=='factor_id' else visible_quotations(user)
        if not term.isascii() or not term.isdecimal() or len(term)>18:
            return JsonResponse({'results':[],'more':False})
        ids = list(qs.annotate(choice_text=Cast('pk',CharField())).filter(choice_text__startswith=term)
                   .order_by('pk').values_list('pk',flat=True).distinct()[:LIMIT+1])
        more = len(ids)>LIMIT
        rows = [(str(pk),str(pk)) for pk in ids[:LIMIT]]
    return JsonResponse({'results':[{'value':value,'label':title} for value,title in rows], 'more':more})
