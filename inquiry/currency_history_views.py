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
from translator import get_text as _

from micmod_base.base import Currency
from .currency_history import (DEFAULT_MARKET_RATE, MARKET_RATE_FIELDS, compare_history,
                               market_today, sync_history)
from .tgju_history import HISTORY_URL, HistoryError, jalali, parse_date, symbol_for


class HistoryDateField(forms.CharField):
    def clean(self, value):
        value = super().clean(value)
        try:
            return parse_date(value)
        except (ValueError, TypeError):
            raise forms.ValidationError(_('currency_history_enter_a_valid_jalali_or_gregorian_date'))


def history_jalali_widget(placeholder):
    # A plain input is intentional: AdminJalaliDateWidget adds its own
    # auto-initialized picker in the master layout, causing two calendars.
    # HistoryDateField still validates and converts both date formats.
    return forms.TextInput(attrs={
        'class': 'form-control form-control-sm history-jalali-picker',
        'dir': 'ltr', 'placeholder': placeholder, 'autocomplete': 'off',
    })


class CurrencyPairField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return '%s / IRR' % (obj.title_en or obj.title or str(obj))


MARKET_RATE_LABELS = {field: 'currency_history_market_rate_' + field for field in MARKET_RATE_FIELDS}


class CurrencyHistoryForm(forms.Form):
    currency = CurrencyPairField(queryset=Currency.objects.all().order_by('title', 'pk'),
                                      label=_('currency_history_pair'), widget=forms.Select(attrs={'class': 'form-select form-select-sm'}))
    start = HistoryDateField(label=_('currency_history_from_date'), max_length=10,
                             widget=history_jalali_widget('1405/01/01'))
    end = HistoryDateField(label=_('currency_history_to_date'), max_length=10,
                           widget=history_jalali_widget('1405/01/31'))
    basis = forms.ChoiceField(label=_('currency_history_portal_rate'), choices=[('actual', _('currency_history_recorded_dates_only')),
                             ('effective', _('currency_history_last_recorded_rate_carried_forward'))],
                             widget=forms.Select(attrs={'class': 'form-select form-select-sm'}))

    market_rate = forms.ChoiceField(
        label=_('currency_history_market_rate'),
        choices=[(field, _(key)) for field, key in MARKET_RATE_LABELS.items()],
        initial=DEFAULT_MARKET_RATE,
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}))

    def __init__(self, data=None, *args, **kwargs):
        # Old links and clients without a market_rate retain the high default.
        # Explicit invalid values must fail validation rather than silently fall back.
        if data is not None and 'market_rate' not in data:
            data = data.copy()
            data['market_rate'] = DEFAULT_MARKET_RATE
        super().__init__(data, *args, **kwargs)
        for name, key in [('currency', 'currency_history_pair'),
                          ('start', 'currency_history_from_date'),
                          ('end', 'currency_history_to_date'),
                          ('basis', 'currency_history_portal_rate'),
                          ('market_rate', 'currency_history_market_rate')]:
            self.fields[name].widget.attrs['aria-label'] = _(key)

    def clean(self):
        data = super().clean()
        start, end = data.get('start'), data.get('end')
        if start and end and (start > end or end > market_today() or (end - start).days > 1826):
            raise forms.ValidationError(_('currency_history_choose_a_valid_date_range_of_up_to_five_years_ending_no_later_than_today'))
        return data


def can_sync(user):
    return user.is_superuser or user.groups.filter(name='accounting_user').exists()


@login_required
@require_http_methods(['GET', 'POST'])
def currency_history_view(request):
    allowed = can_sync(request.user)
    # Enforce read and write access before querying or exposing any rates.
    if not allowed:
        raise PermissionDenied
    today = market_today()
    default_end = today - timedelta(days=1)
    default_currency = Currency.objects.filter(title_en__iexact='rmb').order_by('pk').first()
    if not default_currency:
        default_currency = next((c for c in Currency.objects.order_by('pk') if symbol_for(c)), None)
    defaults = {'currency': default_currency.pk if default_currency else '',
                'start': jalali(default_end - timedelta(days=29)), 'end': jalali(default_end), 'basis': 'actual',
                'market_rate': DEFAULT_MARKET_RATE}
    form = CurrencyHistoryForm(request.POST if request.method == 'POST' else (request.GET or defaults))
    context = {'form': form, 'can_sync': allowed}
    if form.is_valid():
        data = form.cleaned_data
        currency, start, end = data['currency'], data['start'], data['end']
        symbol = symbol_for(currency)
        market_rate = data['market_rate']
        context.update(currency=currency, symbol=symbol,
                       market_rate_label_key=MARKET_RATE_LABELS[market_rate],
                       market_rate_label=_(MARKET_RATE_LABELS[market_rate]),
                       chart_market_series=[(field, MARKET_RATE_LABELS[field], _(MARKET_RATE_LABELS[field]))
                                            for field in MARKET_RATE_FIELDS],
                       chart_periods=[(7, '7D'), (30, '1M'), (90, '3M'), (180, '6M'), (365, '1Y')],
                       source_url=HISTORY_URL.format(symbol) if symbol else None)
        if request.method == 'POST':
            mode = request.POST.get('mode')
            if not symbol or mode not in ('missing', 'refresh'):
                messages.error(request, _('currency_history_invalid_source_or_synchronization_mode'))
            else:
                # A short shared-cache throttle prevents repeated network calls.
                key = 'currency-history-sync:%s' % currency.pk
                if not cache.add(key, 1, 180):
                    messages.warning(request, _('currency_history_a_synchronization_was_recently_requested_try_again_shortly'))
                else:
                    try:
                        counts = sync_history(currency, symbol, start, end, mode)
                        messages.success(request, _('currency_history_tgju_created_s_inserted_updated_s_refreshed_unchanged_s_preserved') % counts)
                    except HistoryError as exc:
                        messages.error(request, _('currency_history_unable_to_retrieve_tgju_history_saved_rates_were_not_changed') + ' ' + str(exc))
            query = urlencode({'currency': currency.pk, 'start': jalali(start),
                               'end': jalali(end), 'basis': data['basis'], 'market_rate': market_rate})
            return redirect(reverse('inquiry:currency_history') + '?' + query)
        context.update(compare_history(currency, symbol or '', start, end, data['basis'] == 'effective',
                                       market_rate=market_rate))
        context['sync_fields'] = {'currency': currency.pk, 'start': jalali(start),
                                  'end': jalali(end), 'basis': data['basis'], 'market_rate': market_rate}
    return render(request, 'inquiry/currency_history.html', context,
                  status=400 if request.method == 'POST' else 200)
