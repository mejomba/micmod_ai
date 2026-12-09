"""Civil-date policies shared by saved-view resolution. Inclusive ISO bounds."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo
import jdatetime
from django.utils import timezone

PRESETS = ("today", "yesterday", "last7", "last30", "week", "month", "previous_month", "year", "next3", "next7")


def portal_today():
    return timezone.localdate(timezone=ZoneInfo("Asia/Tehran"))


def date_range(preset, today, calendar):
    if preset not in PRESETS or calendar not in ("jalali", "gregorian"):
        raise ValueError("invalid_date_policy")
    def shift(days):
        return today + timedelta(days=days)
    if preset == "today":
        return today, today
    if preset == "yesterday":
        return shift(-1), shift(-1)
    if preset in ("last7", "last30"):
        return shift(-6 if preset == "last7" else -29), today
    if preset in ("next3", "next7"):
        return shift(1), shift(3 if preset == "next3" else 7)
    if preset == "week":
        offset = (today.weekday() + (2 if calendar == "jalali" else 0)) % 7
        return shift(-offset), shift(6 - offset)
    current = jdatetime.date.fromgregorian(date=today) if calendar == "jalali" else today
    def month_start(index):
        year, month = divmod(index, 12)
        value = (jdatetime.date if calendar == "jalali" else date)(year, month + 1, 1)
        return value.togregorian() if calendar == "jalali" else value
    index = current.year * 12 + current.month - 1
    if preset == "year":
        first, end = month_start(current.year * 12), month_start((current.year + 1) * 12)
    elif preset == "previous_month":
        first, end = month_start(index - 1), month_start(index)
    else:
        first, end = month_start(index), month_start(index + 1)
    return first, end - timedelta(days=1)



# Shared creation-date field contract for simple lists. Values stay ISO
# Gregorian; Jalali affects period boundaries, not persisted fixed dates.
PAST_PERIODS = ("today", "yesterday", "last7", "last30", "week_jalali",
                "month_jalali", "previous_month_jalali", "year_jalali",
                "week_gregorian", "month_gregorian", "previous_month_gregorian", "year_gregorian")


def civil_datetime_predicate(model_field, value, *, upper=False):
    from datetime import datetime, time
    from django.db.models import Q
    if upper and value == date.max:
        return Q(**{model_field + "__isnull": False})
    boundary = value + timedelta(days=1) if upper else value
    instant = datetime.combine(boundary, time.min, tzinfo=ZoneInfo("Asia/Tehran"))
    return Q(**{model_field + ("__lt" if upper else "__gte"): instant})


def period_datetime_predicate(model_field, value, today=None):
    if value not in PAST_PERIODS:
        raise ValueError("invalid_date_policy")
    if value.endswith(("_jalali", "_gregorian")):
        preset, calendar = value.rsplit("_", 1)
    else:
        preset, calendar = value, "jalali"
    low, high = date_range(preset, today if today is not None else portal_today(), calendar)
    return (civil_datetime_predicate(model_field, low)
            & civil_datetime_predicate(model_field, high, upper=True))


def creation_date_check(values):
    if values.get("created_period") and (values.get("created_from") or values.get("created_to")):
        return {"created_period": "conflicting_date_range"}
    return {}
