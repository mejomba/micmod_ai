# Phase 12A — invoice-line supply scheduling

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Saved invoice rows display required quantity, allocations by source, confirmed readiness, outstanding/unknown quantities, next conditional portion, and complete conditional availability. Expand details to inspect source and evidence. This is warehouse supply readiness, **not** a delivery promise to the customer.

- GET only; scoped invoice view/change permission and object access. Source links require their own object and model access. Cross-invoice evidence is used for reconciliation only and is not included in the response.
- Uses persisted current forecasts, never runs the engine in GET, never refreshes Sepidar stock, never modifies allocations, forecasts or queue. AJAX requests are sequential and batched up to 100 saved row IDs. Both normal and safe invoice templates use the same fragment.
- Warehouse readiness requires an active matching reservation and the last local stock snapshot sufficient for all competing active unposted claims. A partial explicitly attributed receipt caps readiness, including converted market/foreign allocations. Stock age is displayed; it is not live Sepidar stock.
- Foreign partial receipts are credited only when explicitly attributed to the row and reconciled with successful central transfers with matching final item code and no packing over-receipt. Complete-order forecast dates are conditional bounds only when pending claims fit unreceived quantity and current forecast quantities reconcile; unattributed shared receipts do not imply readiness. A queued refresh, overdue date or incomplete coverage withholds a forecast.
- Market orders have no invented lead time. No FIFO is guessed by this read model. Source conversions are not separate allocations. Malformed or overallocated quantities fail closed.
- Legacy-only supply_locations/OrderOrder rows, cancelled and posted invoices are explicitly unsupported for current readiness until their evidence can be reconciled. Existing operational allocation and conversion logic is unchanged. Unsaved row edits are not evaluated. No migration or policy seed is required.
- Local read batches are not transaction-wide immutable snapshots; concurrent operational changes and stock age should be checked when validating on production-like data.

## Validation

    python -m unittest factor.test_supply_schedule_math -v
    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test factor.test_supply_schedule -v 2

Run with configured Django/PostgreSQL test database; also exercise both invoice screens manually in FA/EN and rerun phase 11 scheduling tests. Review real legacy rows and converted/posted invoice cases before accepting phase 12A.
