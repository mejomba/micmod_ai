"""Pure quotation supply input normalization and composition."""
import re
from factor.services.supply_schedule import ZERO, quantity, project_line


def lead_days(value):
    """Accept an exact nonnegative number of days or explicit day/week range.
    Use the upper end of a range, never interpret customer delivery text or
    ambiguous months as a production duration.
    """
    if value is None or isinstance(value, bool):
        return None
    match = re.fullmatch(r'\s*(\d{1,5})(?:\s*[-–]\s*(\d{1,5}))?\s*(days?|weeks?|روز|هفته)?\s*',
                         str(value), re.IGNORECASE)
    if not match:
        return None
    low, high, unit = match.groups()
    low = int(low)
    high = int(high) if high is not None else low
    if high < low or (match.group(2) is not None and not unit):
        return None
    days = high * (7 if unit and unit.lower() in ('week', 'weeks', 'هفته') else 1)
    return days if days <= 32767 else None


def compose_quote(required, invoice_rows, today):
    """Re-project exact allocation identities; no inferred allocation of stock.
    Invoice quantities may not exceed the quotation quantity. Any inconsistent
    or posted invoice withholds the aggregate, rather than silently dropping it.
    """
    required = quantity(required)
    if required <= ZERO:
        return None, 'invalid_quantity'
    total = ZERO
    allocations = []
    for line_quantity, entry in invoice_rows:
        total += quantity(line_quantity)
        result = entry['result']
        if result is None or result.status == 'discrepancy':
            return None, 'unverified_invoice'
        allocations.extend(detail['allocation'] for detail in entry['details'])
    if total > required:
        return None, 'allocation_discrepancy'
    result = project_line(required, allocations, today)
    return result, None
