# Multi-condition sale — historical RMB rate

## Project Information
- Repository: https://github.com/mejomba/micmod_ai
- GitHub account: ranadanesh (authenticated, pull/push verified)
- Development branch: feature/multi-condition-sale-currency-rate
- Base: main @ 3e845028f552c3c58c904d5310fa9b89cd5a3b5c
- Main must not be changed, merged, or force-pushed without explicit user approval.
- This document is the handover reference. Update it in every subsequent development phase or fix, including actual tests, changed files, decisions, known issues and next action.

## Requirements (approved 2026-12-05)
- Display the portal RMB rate at the document's **own creation date** only, in the shared multi-condition sales editor of both Factor and Quotation. A Factor linked to a Quotation must not inherit the Quotation date/rate. Display RMB regardless of document currency.
- Source: `inquiry.CurrencyAmount.open_rate`, IRR per RMB. Identify the canonical currency by `Currency.title_en` (RMB, case-insensitive), never a numeric currency ID. No TGJU, MarketCurrencyDailyRate, CurrencyExchange, current operational document rate, Factor.currency_amount, or external network calls.
- Tehran calendar day (Asia/Tehran). Latest positive, non-deleted, timestamped RMB record on the requested calendar day, descending created_date and pk. If missing, use the latest valid earlier record and show its actual registration date plus fallback explanation. Never use a later day's rate or fabricate a rate of zero.
- Future date: pending and no historical rate substitution. Re-read on document reopening/reload, including after rates are added/corrected. No background job or persistent cache. For a date at or before today with no eligible record: unavailable. Saved document without creation date: missing_date. New unsaved document without creation date: Tehran today with provisional label, then actual creation date on reopening saved document. Read/format failure: log and display error, retain existing editor.
- Compact non-editable three-metric strip in the always-visible accordion header, above the system cash row: document creation date, RMB rate/unit, actual registration date. Persian Jalali / English Gregorian. Existing translation mechanism, responsive at narrow widths, readable grouped numeric values with Decimal precision, accessible text (not hover-only).
- Show in editable and read-only documents, including a change to multi-condition sale type before saving. Preserve the existing accordion, payment rows, calculators, validations, calendars, hidden JSON and quotation-to-factor transfer.
- No rate for cheque receipt, collection, next day, or any other payment row. Information only; never used for amounts, percentages, discounts, balances, operational exchange rates or pricing.

## Architecture
### Read-only historical rate service
`inquiry/historical_rmb.py` exports `historical_rmb_rate(day, today=None)` and `document_rmb_rate(document, today=None)`. Immutable HistoricalRMBRate result carries currency, unit, requested_date, rate_date, Decimal rate, status, is_provisional and is_fallback. Statuses: available/fallback/pending/unavailable/missing_date/error.
Reuses existing Tehran boundary and local-day helpers in inquiry/currency_history.py (unchanged). One bounded SELECT with currency title and positive/not-deleted/non-null timestamp filters, created_date strictly less than the next Tehran midnight, order_by('-created_date', '-pk'), values_list(...).first(). This selects the latest same-day observation or the nearest preceding day without loading a date range. Pending or missing date does not query. Case-insensitive RMB matches the existing portal's canonical English title; no alternate TGJU symbol lookup. No persistent caching, save, external call or mutation. Rates are day-level, not point-in-time at the hour of document creation, by design.

### Document integration
Both existing parent templates (factor/templates/factor/factor.html and micmod_base/templates/micmod-base/quotation/view.html) already include factor/templates/factor/partial/sale_conditions_editor.html. A new inclusion tag `sale_document_rmb_rate` reads only the already-authorized ModelForm instance. Existing editor presence guard is preserved. If the canonical multi-condition sale type (existing ID 53) is not selected and the sale type field is absent, skip the lookup; otherwise pre-render the strip once so the existing JS can reveal it immediately when the user changes sale type or when a disabled select has a multi-condition label. No new URL, AJAX, permissions or view modifications. Presentation exceptions are logged and rendered as an error state. Existing payment JS and validation are unchanged.

### UI / language
Read-only partial has no input fields, no name bindings and no hidden data added to form submission. CSS appended under #sac-root .sac-rmb-* only; previous CSS prefix is unchanged. At wide widths three columns fit on one row; on narrow screens date metrics wrap and rate becomes full-width. Existing payment editor has its own pre-existing narrow-screen horizontal scroll for payment rows; we intentionally did not redesign it. Server prepares both Jalali and Gregorian date strings. Existing assets/lang/fa.json and en.json receive 11 keys and translate via data-key. A small separate sale_rmb_display.js synchronizes date representation with existing Dason-language, html.lang and language menu; no network or form listeners. No use of float/JS Number to format the rate; grouping is directly from Decimal, trailing insignificant fractional zeros are removed.

## Development Constraints
No changes to models, migrations, stored values, JSON sale_type_multi_condition, price formulas, discount/tax calculations, payment amounts, percentages, system cash, calendar/validation, transfer, stock/reservation, Select2, unrelated pages, operational exchange rates, existing currency history or its access. No external API, new dependency, new scheduler/Celery task, public endpoint or permission changes. Existing authorized document views remain the access boundary. No direct main updates or merges. Ask approval for out-of-scope work.

## Implementation Roadmap
- [x] Phase 1 — branch from verified main and permanent documentation
- [x] Phase 2 — historical currency service and database test cases
- [x] Phase 3 — shared Factor/Quotation editor integration
- [x] Phase 4 — responsive strip, translations and language presentation
- [x] Phase 5 — available QA, new test cases and branch scope checks
- [x] Phase 6 — handover and final documentation
- [ ] Acceptance gate — actual Django/PostgreSQL checks and full portal browser/manual acceptance in the user's project environment; do not merge until confirmed.

## Files Changed (12 total against base)
| File | Purpose |
| --- | --- |
| docs/MULTI_CONDITION_SALE_CURRENCY_RATE.md | Permanent requirements, decisions, QA and handover |
| inquiry/historical_rmb.py | Shared read-only, one-query historical lookup |
| inquiry/test_historical_rmb.py | ORM service and error tests |
| factor/templatetags/sale_rmb_tags.py | Authorized form-instance read and presentation context |
| factor/templates/factor/partial/sale_document_rmb_rate.html | New non-editable strip and statuses |
| factor/templates/factor/partial/sale_conditions_editor.html | Include strip above system cash; add scoped assets |
| factor/static/factor/css/sale_conditions.css | Append responsive scoped strip styling |
| factor/static/factor/js/sale_rmb_display.js | Language/date presentation only |
| assets/lang/fa.json | 11 Persian translation keys |
| assets/lang/en.json | 11 English translation keys |
| factor/test_sale_document_rmb.py | Django shared template, JSON and payment regression tests |
| factor/tests_js/test_sale_rmb_display.cjs | Dependency-free language bridge tests |

## Test Results
### Actual executed checks in authoring environment
- GitHub authenticated as ranadanesh and verified read/write. Branch based on exact main SHA. Compare before final documentation: 5 commits ahead, 0 behind, 12 expected files, no model/migration/view/URL/financial code modifications.
- Exact committed service source copied to isolated Python runtime, verified FNV-1a ec28a9dc; compiled and executed **23 assertions passed** with simulated queryset (not real Django/SQL). Tested latest/tied, prior, invalid, later, missing, pending, provisional, Tehran midnight, changed rate, own document date, error and query-call count.
- Chromium isolated fixture: actual new partial (FNV-1a 55a9c027, rendered by Jinja2 with only syntax adaptations for yesno/None), actual scoped CSS suffix (ce32e2e9), actual language JS (14251d19); **37 layout cases passed** at widths 1366/800/390, Persian/English, six statuses and provisional. No strip overflow, no editable controls, exact decimals, language change, native accordion and zero added network requests. Desktop height ~32–50px, mobile ~90–110px in fixture. Mocked localStorage and translated labels, not real project page. Initial fixture failures from Jinja syntax and browser navigation restrictions were resolved using adapted syntax and page.set_content; final run passed.
- Node: exact committed test source verified FNV-1a 97c82dd6 and actual JS 14251d19; executed `node factor/tests_js/test_sale_rmb_display.cjs` in isolated copied directory; **passed** (stored preference, language changes, absent strip, duplicate binding guard, denied storage).
- V8 syntax check passed for new JS; both locale JSON files parsed; all 11 keys present in both. Existing payment JS, factor/sale_conditions.py, inquiry/currency_history.py byte-identical to base. Previous CSS content preserved as prefix. Existing parent templates and view permissions unchanged. No new migrations or model changes in diff.

### New executable tests (not yet run in full project)
- inquiry.test_historical_rmb: 9 test methods, including actual ORM filters/order, precision, fallback, future, refresh, UTC/Tehran boundary, own document date, provisional/missing dates, read-only/no network and failure.
- factor.test_sale_document_rmb: 8 test methods including full shared template rendering, factor/quotation and readonly/editable subtests, fallback/date labels, all missing states, unsaved sale-type switch readiness, skip hidden readonly editor, display exception, JSON/condition regression and translation/include checks.
- Full Django checks, ORM/template tests, existing regressions, access tests and actual browser test **not run**: git ls-remote in local authoring runtime failed DNS for github.com; Django and jdatetime are not installed. Connector can read/write GitHub but cannot provide the running application or its database. No claim these tests passed. No migrate command needed for this change; verify migration check in user's environment.
- Existing regression targets: inquiry.test_currency_history, factor.test_legal_profile_print, micmod_base.test_legal_profile_print. Existing tests may depend on local database/config. No dedicated existing sale_conditions test file was found on base; new condition validation regression covers the existing calculation contract but not full save flow.
- User-facing access and saving, pricing and payment calculations, actual translation behavior, real calendars and AJAX quotation-to-factor transfer still need manual verification. Static equality alone does not establish full regression success.

### Local commands
Run from the existing Django project root in the normal virtual environment and test database (not production):
```bash
git fetch origin
git switch feature/multi-condition-sale-currency-rate
git pull --ff-only origin feature/multi-condition-sale-currency-rate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test inquiry.test_historical_rmb factor.test_sale_document_rmb inquiry.test_currency_history factor.test_legal_profile_print micmod_base.test_legal_profile_print -v 2
node factor/tests_js/test_sale_rmb_display.cjs
```
If branch is not local yet, use `git switch --track origin/feature/multi-condition-sale-currency-rate` after fetch. Report actual output; fix only regressions caused by this branch. Existing unrelated migration drift is to be reported separately, not repaired automatically.

## Commit History
- [4089ee09eaa2ec5d2d56aca82026b4ef88ddb8df](https://github.com/mejomba/micmod_ai/commit/4089ee09eaa2ec5d2d56aca82026b4ef88ddb8df) — Phase 1: approved requirements.
- [760a959360b93c03c8999f5712dc08fa0fbb4de0](https://github.com/mejomba/micmod_ai/commit/760a959360b93c03c8999f5712dc08fa0fbb4de0) — Phase 2: lookup and ORM tests.
- [bd97ef10be4c4ad3b7e41a4d0e6635ca1a13e7c4](https://github.com/mejomba/micmod_ai/commit/bd97ef10be4c4ad3b7e41a4d0e6635ca1a13e7c4) — Phase 3: document integration.
- [5bd139fdf467c797f5675fb64a75d5a2bda5224d](https://github.com/mejomba/micmod_ai/commit/5bd139fdf467c797f5675fb64a75d5a2bda5224d) — Phase 4: compact bilingual UI.
- [4dc5b279bf5ebc06722147bb34673566f3b3ed9b](https://github.com/mejomba/micmod_ai/commit/4dc5b279bf5ebc06722147bb34673566f3b3ed9b) — Phase 5: rendering/regression tests and error fallback.
- [1baefcd64011369dca50dc3b24c0e0bf1881e2dd](https://github.com/mejomba/micmod_ai/commit/1baefcd64011369dca50dc3b24c0e0bf1881e2dd) — Phase 6: handover.
- Visibility fix: current commit; see branch HEAD.

## Known Issues / decisions
- Full project execution unavailable as described above; implementation ready for local acceptance, not certified production-ready.
- Chosen server-rendered inclusion tag instead of AJAX to keep authorization and save behavior unchanged. One query even for an editable but initially hidden editor is intentional so selecting multi-condition does not need another round trip. Skip non-multi editor only when there is no sale type field. A rendered disabled select can still be recognized as multi-condition by the existing JS.
- Existing canonical RMB title and multi-condition ID 53 retained; no numerical currency ID. Existing calendar conversion and translation mechanisms used. No new rate for cheque rows. No data snapshots or cached historical rates are stored.
- No full-page layout redesign; existing horizontal scrolling for payment rows on narrow screens remains. Standalone strip fixture is not a screenshot of the running portal.
- Actual DB index/query plan and permission behavior depend on deployment; one SELECT verified logically and test written, full database measurement pending.

## Current Status
User reported that the rate was not visible during local acceptance. Header visibility correction committed; requires repeat local acceptance. Available isolated validation successful; Django checks, ORM, real templates, project regressions and full browser/manual acceptance pending. Main unchanged at verified base before final docs commit. No merge performed.

## Next Steps
1. Fetch branch and run local commands above.
2. Execute manual acceptance checklist below in Factor and Quotation with representative existing and new documents; report any failures and actual logs.
3. For each fix, commit on this branch, update this document and record test results. Never merge before explicit user confirmation.

## Manual Acceptance Checklist
- [ ] Factor and Quotation show own creation date; linked Factor uses its own date, not the Quotation date.
- [ ] Exact day, multiple same-day rates/ties, fallback and actual date; exclude deleted/nonpositive/non-RMB/later rates; no valid rate and future/missing/provisional/error statuses.
- [ ] Tehran midnight crossing; refresh after historical rate update or after future date arrives; no TGJU/API request.
- [ ] Editable and read-only, new unsaved document, switch sale type to multi-condition without save; strip hidden in non-multi editor.
- [ ] Persian Jalali and English Gregorian, language switch, RTL/LTR, compact strip above cash row at desktop/mobile; no new overflow or console error, accordion and date pickers unchanged.
- [ ] Compare save/reopen JSON, amounts, percentages, cash balance, totals and discounts; add/remove cash/check/advance conditions; existing cheque date validation works.
- [ ] Transfer from Quotation to Factor preserves terms, not rate/date; rate unrelated to any payment rows.
- [ ] Authorized document users see strip; unauthorized users still cannot access documents; management/TGJU permissions and currency history page unchanged.
- [ ] Run Django check, dry-run migration check, tests and Node test; attach logs and user confirmation before merge.

## Follow-up — rate not visible (2026-12-05)
User reported the rate was not displayed in the multi-condition sale row. Source inspection confirms the previous rate strip was inside .sac-body, which is hidden when the native details is closed (default state). A separate tag guard could also omit the strip when the sale type select was disabled and the instance ID was not 53, although existing client code recognizes the selected title. Actual user's DOM and data are unavailable, so these are confirmed code-level visibility defects, not a confirmed reproduction of their specific page.
- Move the single rate inclusion into summary.sac-header, as a sibling of #sac-collapsed-summary. It stays visible with accordion closed/open, and is not overwritten by existing renderSummary() payment code. No duplicate lookup or AJAX.
- Add scoped compact header grid and CSS asset version rmb2. Preserve all existing payment styles, JS, JSON and calculation behavior.
- Relax guard for disabled sale type fields; still skip non-53 instance with no sale type field. This may incur one read-only lookup in a rendered non-multi disabled form; root visibility remains governed by existing editor.
- Extend render regression tests for default closed details, exact single strip, header placement and alternate sale-type ID with disabled field. Full Django execution remains pending.
- Local acceptance: pull branch, restart Django if necessary, hard-refresh; confirm rate/status appears without expanding conditions, remains visible when opened, survives changing payment values, and works on Factor/Quotation. If still absent, inspect page source for sac-rmb-strip and data-rmb-status and report exact URL type, status and whether branch is current. No merge or migration.

## Approved scope extension — cheque RMB (2026-12-06)
The user explicitly approved displaying historical RMB for each cheque payment row on this same branch. This supersedes only the earlier exclusion of cheque rates. Basis = one calendar day AFTER the selected Receipt Date (not Check Collection Date). Reuse CurrencyAmount.open_rate, same prior-rate fallback/actual registration date, future pending, missing/error states, read-only display, both Factor/Quotation. No financial or JSON changes. Update immediately when receipt date/type changes, including calendar selection/clear and new/removed/transferred rows. Keep document header rate unchanged.
- Architecture: bounded GET batch endpoint `factor:cheque-rmb-rates` accepts strictly ISO receipt days (max 101), computes +1 on server, deduplicates dates, reuses historical service. A user-bound signed 12-hour grant issued only from the actual rendered Factor/Quotation editor plus rechecked existing model permissions authorizes date-only rates; no document identifiers or private document data accepted/returned. No cache across requests, no external calls or writes. Client page cache will deduplicate repeated selected dates and reset on reopening.
- Also discovered that legacy FactorView and QuotationsView format self.object.created_date in place after creating form context. Capture original timestamp in sac_created_date before formatting and pass to header tag, preserving existing format/display.
- Phase A: backend, grant and header timestamp fix committed; client display and tests next. Django execution remains unavailable; no claims of passing unrun tests.

### Cheque phase B — client UI
- factor/static/factor/js/sale_cheque_rmb.js: observes only existing row additions/removals, payment type, and receipt data-gdate changes; separate from payment serialization and calculations. Batch unique dates, cache per page, deduplicate pending dates, handle error without retry loop. Each render reads the current date/type, so late results cannot overwrite another date or removed row. Missing date/type changes remove old information; read-only rows and pre-factor transfer supported. Locale labels use the existing translation dictionaries via the server's editor config, with no separate translation request.
- Shared template loads config and new JS; scoped CSS adds one compact line spanning only a cheque row's grid. Current document header and existing payment inputs remain unchanged. Five new keys per language. CSS version bumped.
- V8 syntax check for new JS and JSON parse of both locale files passed. Browser/Django acceptance and tests next.

### Cheque phase C — tests and handover
- Added `factor/test_cheque_rmb.py`: strict date validation, day/month/year/leap rollover, duplicate-date batching, exact decimal, grant/signature/account/permission/expiry restrictions, GET only, invalid batch, editor config, real ORM next-day/fallback/pending/unavailable and no external source checks.
- Added regression in `factor/test_sale_document_rmb.py` for original creation timestamp preserved before legacy view display conversion.
- Added optional `factor/browser_test_sale_cheque_rmb.py` for isolated browser testing against the committed assets. No dependency added to requirements.
- Actual authoring checks: copied exact GitHub JS (7800 bytes, FNV-1a 3bb54a35) and scoped CSS suffix (1056 bytes, f4cfc0fd) into isolated Chromium. Passed initial read-only/editable rows, deduplicated dates, token header, missing/non-check behavior, decimal preservation, fallback dates, unchanged amount/collection events, out-of-order response isolation, clear/type change, batch added and removed rows, future, error with no repeat, language switching, narrow strip layout and unchanged hidden JSON. Fixture initial navigation failed because authoring browser disallows external navigation; resolved by using set_content and a fixture-only URL base shim. Endpoint payload mocked, no actual Django/portal integration verified. New committed browser script uses equivalent fixture and full existing CSS; its exact script still needs local run.
- Current environment: confirmed git ls-remote DNS error, Django/jdatetime absent, Chromium and Node available. Django checks/tests not run; no success claim.
- Commits: backend/header date fix 07176fc3c4bb3fd5d5a9bcf0472ff850cc630313; UI 31230719cdf510f6976d0821e38734b4e21f0042; tests and handover current commit.
- Status: implementation ready for local acceptance; no main merge. No model/migration changes or modifications to payment JS, validation or serialized JSON. New scoped GET endpoint required for unsaved date selection. Grant permits arbitrary selected receipt dates for the authorized editor user within validation bounds, with no document data exposure and no permission to edit currency history; refresh page after 12h grant expiration or after rate changes. Read-only and editable forms supported. Rate cache lasts only for current page; future pending and corrected historical rates refresh on reopen.
- Local commands:
  `python manage.py check`
  `python manage.py makemigrations --check --dry-run`
  `python manage.py test factor.test_cheque_rmb factor.test_sale_document_rmb inquiry.test_historical_rmb inquiry.test_currency_history -v 2`
  `python factor/browser_test_sale_cheque_rmb.py` (optional existing Playwright setup, CHROMIUM_PATH if needed)
- Manual acceptance: restart Django (translation dictionary loaded at process startup), hard refresh, compare a saved cheque's receipt 1405/09/13 -> basis 1405/09/14, check same-day/fallback/actual registration date against CurrencyAmount; change receipt via calendar, select today, clear, switch payment type, add/remove and transfer rows, test two equal dates and simultaneous changes, future, read-only, save/reopen, both documents and both languages. Check that the header rate uses actual original creation timestamp and existing amounts/percent/JSON unchanged. Confirm no request on amount/percentage/collection-only change. Report actual tests before merge.

## Legacy factor layout follow-up (2026-12-08)
Rana requested moving the multi-condition sale editor above the item rows in the old FactorView UI. Previously factor.html included the editor after the complete item partial or AJAX result container. The new SafeFactorView layout already placed it before item headers.
- Move the shared editor include before the item column headers in factor_item.html and wh_factor_items.html, outside the height-limited/collapsible factor-header, but within the existing sticky header layout. Only render there when factor.html explicitly passes sac_inline=True for its existing-object branches (superuser, warehouse and other users).
- For the old quotation-selection/create branch, keep one persistent editor in factor.html before ajax_quotation_items. The existing AJAX get_quotation_items_for_factor renders factor_item.html without the flag, so it cannot produce a duplicate editor. No AJAX, permissions, form fields, rate services, JS, CSS or payment logic changes. New factor and quotation templates unchanged.
- Added Python/Django source-placement regression in factor.test_sale_document_rmb; checked equivalent structural assertions against the proposed source, including single include per template, opt-in and before item header/rows. Full Django/browser execution not performed in this environment. No Node.js required for this regression.
- Local acceptance: open old saved factor (normal and warehouse views), confirm editor after header controls and before column headings/rows, expand/collapse, check cheque rates and save behavior; select a quotation in the old create path and check there is exactly one sac-root; verify new factor and quotation pages unchanged. Run python manage.py test factor.test_sale_document_rmb factor.test_cheque_rmb -v 2. No migration or merge.

## Related Factor fixes

- [HOTFIX-001 — New Factor official status, tests and portal acceptance](HOTFIX-001.md)
