from datetime import timedelta
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.core.cache import cache
from django.utils.translation import gettext as _

from micmod_base.base import Currency
from .currency_history import compare_history, market_today, sync_history
from .tgju_history import HISTORY_URL, HistoryError, jalali, parse_date, symbol_for


class HistoryDateField(forms.CharField):
    def clean(self, value):
        value = super().clean(value)
        try:
            return parse_date(value)
        except (ValueError, TypeError):
            raise forms.ValidationError(_('Enter a valid Jalali or Gregorian date.'))


class CurrencyHistoryForm(forms.Form):
    currency = forms.ModelChoiceField(queryset=Currency.objects.all().order_by('title', 'pk'),
                                      label=_('Currency'), widget=forms.Select(attrs={'class': 'form-select'}))
    start = HistoryDateField(label=_('From date'), max_length=10,
                             widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '1405/01/01'}))
    end = HistoryDateField(label=_('To date'), max_length=10,
                           widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '1405/01/31'}))
    basis = forms.ChoiceField(label=_('Portal rate'), choices=[('actual', _('Recorded dates only')),
                             ('effective', _('Last recorded rate carried forward'))],
                             widget=forms.Select(attrs={'class': 'form-select'}))

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and end and (start > end or end > market_today() or (end - start).days > 1826):
            raise forms.ValidationError(_('Choose a valid date range of up to five years, ending no later than today.'))
        return data


def can_sync(user):
    return user.is_superuser or user.groups.filter(name='accounting_user').exists()


@login_required
@require_http_methods(['GET', 'POST'])
def currency_history_view(request):
    allowed = can_sync(request.user)
    if request.method == 'POST' and not allowed:
        raise PermissionDenied
    today = market_today()
    default_currency = Currency.objects.filter(title_en__iexact='rmb').order_by('pk').first()
    if not default_currency:
        default_currency = next((c for c in Currency.objects.order_by('pk') if symbol_for(c)), None)
    defaults = {'currency': default_currency.pk if default_currency else '',
                'start': jalali(today - timedelta(days=29)), 'end': jalali(today), 'basis': 'actual'}
    form = CurrencyHistoryForm(request.POST if request.method == 'POST' else (request.GET or defaults))
    context = {'form': form, 'can_sync': allowed}
    if form.is_valid():
        data = form.cleaned_data
        currency, start, end = data['currency'], data['start'], data['end']
        symbol = symbol_for(currency)
        context.update(currency=currency, symbol=symbol,
                       source_url=HISTORY_URL.format(symbol) if symbol else None)
        if request.method == 'POST':
            mode = request.POST.get('mode')
            if not symbol or mode not in ('missing', 'refresh'):
                messages.error(request, _('Invalid source or synchronization mode.'))
            else:
                # A short shared-cache throttle prevents repeated network calls.
                key = 'currency-history-sync:%s' % currency.pk
                if not cache.add(key, 1, 180):
                    messages.warning(request, _('A synchronization was recently requested. Try again shortly.'))
                else:
                    try:
                        counts = sync_history(currency, symbol, start, end, mode)
                        messages.success(request, _('TGJU: %(created)s inserted, %(updated)s refreshed, %(unchanged)s preserved.') % counts)
                    except HistoryError as exc:
                        messages.error(request, _('Unable to retrieve TGJU history. Saved rates were not changed.') + ' ' + str(exc))
            query = urlencode({'currency': currency.pk, 'start': jalali(start),
                               'end': jalali(end), 'basis': data['basis']})
            return redirect(reverse('inquiry:currency_history') + '?' + query)
        context.update(compare_history(currency, symbol or '', start, end, data['basis'] == 'effective'))
        context['sync_fields'] = {'currency': currency.pk, 'start': jalali(start),
                                  'end': jalali(end), 'basis': data['basis']}
    return render(request, 'inquiry/currency_history.html', context,
                  status=400 if request.method == 'POST' else 200)
