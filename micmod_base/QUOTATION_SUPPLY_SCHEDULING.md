# Phase 12B — quotation supply scheduling

> Current documentation index, development requirements and test matrix: [Scheduling documentation](../docs/scheduling/README.md). This file preserves phase-specific context; later phases may supersede historical limitations. Update this document whenever its contract changes, together with the central documentation.

Read-only saved quotation rows. The compact summary is always visible,
independent of pointer hover. Details are collapsed initially and expand on
click using the shared invoice loader and native disclosure interaction.
Invoice-only hover behavior remains unchanged. FA/EN and Jalali/Gregorian
formatting follow the existing scheduling language setting. No print-template
changes.

- Quotation scope and view/change permission are mandatory. Only row IDs
  belonging to the quotation are returned. Linked invoice data is aggregated
  without source IDs, customer names, prices or links. Matching item and
  customer are required. No cross-customer quantities are credited.
- The central warehouse local stock snapshot is gross recorded stock, not free
  stock. A valid reservation is a separately reconciled explicit invoice
  allocation. The same stock snapshot can appear on multiple rows and must not
  be summed. No Sepidar calls.
- Actual order allocations via FactorItem.qi and FactorItemSupplyLocation reuse
  phase 12A evidence, including converted-source, receipt and current forecast
  reconciliation. Invoice quantities greater than the quotation, posted or
  unreconciled linked rows withhold the aggregate.
- Order.qi is an association, not an explicit reserved quantity. Related
  direct orders not already represented in an invoice allocation are shown
  separately with whole-order quantity and current stored complete forecast
  where available; they are never credited as allocated or supplied. No
  duplicate warehouse and order supply. Queued or invalid forecasts are unknown.
- For unallocated quantity without a related order, use a selected active
  matching foreign price inquiry, or the trade inquiry when no selection exists.
  Explicit expiry is checked; zero lead is valid. Exact days or explicit day/week
  ranges are accepted (upper end); ambiguous text/months are unknown.
  One recognized method is required from the inquiry's transport FK or JSON
  choices. No inference from quotation delivery text. A single compiled
  published order policy per batch drives the general engine from order entry
  today to central warehouse exit. Missing policy, ambiguous scenario, lead or
  method produces unknown; policy assumptions are disclosed.
- Scenario dates never update the existing allocation projection and never
  create Order, GIO, Packing, invoice, reserve, forecast history, queue or
  Sepidar records. Receipt date is not customer delivery.
- No migration or policy seed is required. Existing quotation data entry and
  invoice operational behavior are unchanged. Only saved rows are evaluated.

## Validation

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python -m unittest micmod_base.test_quotation_supply_math -v
    python manage.py test micmod_base.test_quotation_supply factor.test_supply_schedule -v 2

Run on the actual PostgreSQL test environment; verify the UI in both languages
and inspect actual inquiry data formats. Direct associations without explicit
allocation intentionally remain unverified. No new-order scenario is generated
when any related order already exists.

## SUPPLY-API-02

The [Shop tracking boundary and acceptance record](../factor/SUPPLY_SCHEDULING.md#supply-api-02) keeps direct associated Orders informational and limits customer readiness to verified central reservations. Tracking skips hypothetical quotation scenarios. Existing quotation projection and portal permissions remain unchanged. The owner reported 68/68 passing in 15.545 seconds with dedicated PostgreSQL teardown. Manual and Shop acceptance remain pending.

## SUPPLY-API-03

[Tracking availability and manual acceptance](../factor/SUPPLY_SCHEDULING.md#supply-api-03) reuse compose_quote for invoice coverage checks. Authorized invoices retain individual portions and unknown remainders. Cancelled quotations give no parent credit. Multiple invoiced quotation documents under a request remain separate alternatives. A posted or unverified invoice withholds the quotation aggregate. No hypothetical scenario, lead-time substitution, customer delivery estimate or change to the staff preview. [Owner technical PASS](../docs/scheduling/TEST_MATRIX.md#supply-api-03) for the pre-integration patch.

## SUPPLY-API-05

The [Shop integration](../factor/SUPPLY_SCHEDULING.md#supply-api-05) preserves alternative quotation handling, the staff preview and quotation-to-safe-invoice navigation. Invoice evidence now accounts for competing legacy warehouse claims alongside modern reservations. Verify that insufficient backing withholds readiness consistently on the invoice and its linked quotation. The earlier 138-test owner pass predates this integration. [Owner-reported technical passes](../docs/scheduling/TEST_MATRIX.md#supply-api-06) cover the 206-test integration before the role amendment and six focused cases afterwards. Quotation UI and Shop consumer acceptance remain pending.
