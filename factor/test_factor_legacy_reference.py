"""Frozen Factor list queryset from 3e845028f552c3c58c904d5310fa9b89cd5a3b5c; test-only reference."""
from django.db.models import Q
from django.utils import timezone
from factor.views import WH_FACTOR_STATES


def legacy_initial_queryset(self, request=None):
    q = request.POST.get('q')
    qs = self.model.get_qs(self.request, lst=False)

    if self.request.user.base_group == 'accounting':
        qf = Q()
        f = dict()
        if q == 'all':
            return self.model.objects.all()
        else:
            qf = Q(last_work_flow__current_state_name='تخصیص کارشناس انبار') | Q(last_work_flow__current_state_name='جمع‌‌آوری') | Q(last_work_flow__current_state_name='چک نهایی')
            f = {"need_financial_approval": True, "accounting_confirm": False}
        qs = qs.filter(qf, **f)

    if q == 'include_bazar':
        qs = self.model.objects.filter(factoritem__is_bazar=True).distinct()
        return qs.distinct()
    elif q == 'include_trade':
        qs = self.model.objects.filter(Q(factoritem__supply_locations__is_bazar=False) & Q(factoritem__supply_locations__is_wh=False)).distinct()
        return qs.distinct()
    elif q == 'all_wh':
        qs = (self.model.objects
              .filter(factoritem__isnull=False, last_work_flow__current_state_name__in=['مرحله نهایی', 'تایید تحویل'])
              .exclude(factoritem__supply_locations__sepidar_wh_code__isnull=True)
              .distinct())
        return qs.distinct()
    elif q == 'today':
        user = request.user
        user_groups_name = user.groups.values_list('name', flat=True) if hasattr(request,'user') else request.groups.values_list('name', flat=True)
        if 'sales_admin' in user_groups_name:
            qs = self.model.objects.filter(created_date__date=timezone.now()).distinct()
        elif 'sales_user' in user_groups_name:
            qs = self.model.objects.filter(creator_user=user, created_date__date=timezone.now()).distinct()
            return qs
    elif q == 'not_delivered_items':
        qs = self.model.objects.filter(is_official=True, last_work_flow__current_state_name='چک نهایی',
                                       official_factor_for_this_factor__isnull=True)
    elif q == 'without_accounting_confirm':
        qs = self.model.objects.filter(accounting_confirm=False, last_work_flow__current_state_name__in=WH_FACTOR_STATES)
    elif q == 'not_delivered':
        qs = self.model.objects.filter(accounting_confirm=True, last_work_flow__current_state_name__in=[
                                        "تخصیص کارشناس انبار", "جمع‌‌آوری", "چک نهایی", "ارسال یا تحویل",
                                    ])

    return qs.distinct()
