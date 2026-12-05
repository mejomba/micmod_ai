# Multi-condition sale — historical RMB rate

## Project Information
- Repository: https://github.com/mejomba/micmod_ai
- GitHub account: ranadanesh
- Branch: feature/multi-condition-sale-currency-rate
- Base: main @ 3e845028f552c3c58c904d5310fa9b89cd5a3b5c
- No merge, force push or changes to main without explicit approval.

## Requirements
Display only the portal RMB rate at the document's own created_date in Factor and Quotation multi-condition sale editor, including read-only mode and unsaved sale-type changes. CurrencyAmount.open_rate only; identify RMB by established currency name, not numeric PK. IRR per RMB. Tehran calendar date, latest positive non-deleted timestamped record on or before that day, descending created_date and pk; show actual rate date and fallback notice. Never use later dates. Future: pending, refresh upon reopening; no historical rate: unavailable; missing saved date: missing_date; unsaved without date: Tehran today with provisional label; query failure: error and log, without affecting save. Preserve precision. Persian Jalali / English Gregorian display. Compact responsive three-part strip above system cash row, no editable inputs or hover-only details. Preserve accordion, all existing functions and translations.

## Architecture
Plan: independent historical-rate service reusing existing portal date and validity semantics, with a server-rendered shared template tag/partial in the existing sale conditions editor. No AJAX, caching across requests or repeated per-row requests. Respect current document view permissions; no standalone public rate endpoint. A rendered but hidden editor must have the rate available when switching sale type without saving. Inspect actual integration and translation conventions before coding.

## Development Constraints
No rates for cheque receipt, collection, next day, or other payment rows. No changes to pricing, amounts, discounts, JSON sale_type_multi_condition, payment validation, calculation, transfer, inventory, Select2, operational rates, currency history permissions, models or migrations. No writes to CurrencyAmount or document fields; no TGJU/external calls, scheduler or dependencies. Existing document access controls unchanged. Ask approval for out-of-scope work.

## Implementation Roadmap
- [x] Phase 1 — branch and documentation
- [ ] Phase 2 — historical currency service and tests
- [ ] Phase 3 — document integration
- [ ] Phase 4 — responsive UI and translations
- [ ] Phase 5 — QA and regression checks
- [ ] Phase 6 — final documentation and handover

## Files Changed
- docs/MULTI_CONDITION_SALE_CURRENCY_RATE.md: permanent requirements and progress log.

## Test Results
GitHub authentication and repository pull/push permissions verified. Base SHA verified before branch creation. Local git ls-remote failed DNS resolution (Could not resolve host: github.com); Django is not installed in authoring runtime. No Django or browser tests executed yet; report actual results only.

## Commit History
- Phase 1: initial development specification (this commit).

## Known Issues
Full local application environment is unavailable in authoring runtime. Must execute Django checks/regressions and real browser acceptance in project environment. No claim of passing unexecuted tests.

## Current Status
Phase 1 complete; implementation not started.

## Next Steps
Inspect CurrencyAmount fields and RMB convention; build a bounded single-query service. Add service and integration tests. Update this document at every phase and every subsequent change.

## Manual Acceptance Checklist
- Factor and Quotation: own creation dates, including linked Factor/Quotation, exact day and fallback with actual date; last rate in day and tie-break; non-RMB/deleted/nonpositive excluded; future, missing, provisional, error states; Tehran boundary; refresh after rate change.
- Editable/read-only and new document; switch to multi-condition without save; Persian and English, mobile and desktop; compact strip above system cash; accordion/calendar unchanged; no console error or extra HTTP calls.
- Save and reopen; compare JSON, payments, totals, discounts, cash balance, cheque date validation and quotation-to-factor transfer before/after. Verify currency history page unchanged and document access controls intact.
- Run manage.py check, makemigrations --check --dry-run, new and existing Django tests, applicable JS/browser tests. No merge until user approval.
