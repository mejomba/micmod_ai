# Unified Filter System — Portal Development

## Project Overview
هدف: بازطراحی یکپارچه، فشرده و کاربرپسند فیلترهای پرتال Django/Metronic بدون تغییر قواعد تجاری، دسترسی‌ها یا نتایج فعلی. این سند مرجع ادامه توسعه است. تاریخ شروع: 2026-12-05.
وضعیت فعلی: **Phase 5B — AWAITING TEST**. Phase 5A accepted (106/106 tests per user); facet engine/API implemented for order-list pilot, UI not yet connected. Benchmark gate remains open.

## Repository and Branch Information
- Repository: mejomba/micmod_ai
- Account: ranadanesh (pull/push permission verified)
- Base: main
- Development: feature/unified-filter-system
- Base Commit SHA: `3e845028f552c3c58c904d5310fa9b89cd5a3b5c`
- Base tree: `53199c5323952c3d82f8bf2ca78c937ec27c25a6`
- Branch created from exact SHA on 2026-12-05; no changes or merge to main authorized.
- All code observations below are against the pinned base SHA, not other development branches.
- Source links use https://github.com/mejomba/micmod_ai/blob/3e845028f552c3c58c904d5310fa9b89cd5a3b5c/ followed by the path.

## Approved Decisions
- Phase 0 documentation/audit only. Each subsequent phase requires explicit user approval; do not merge main without explicit approval.
- Keep existing filters, role/row visibility, business rules (stock/reserve, pricing, payment, scheduling, supply), existing list/table/export/print capabilities.
- Shared Filter UI, State Manager, Registry, Engine/adapters, Permissions, Saved Filter Manager and Integration Layer. Reuse existing Django/Metronic libraries; no unnecessary dependency or refactor.
- Compact toolbar, search where available, filter count, removable active chips, clear/reset, result count, sorting, quick filters, saved views. Inline expandable filter workspace above the list (revised at user's request during Phase 2, superseding side drawer), compact grouped fields, shared apply/reset, dirty state, Escape/focus, no modal/select2 conflicts, mobile responsive.
- Text/searchable & AJAX select/multi-select/checkbox/radio/boolean/number/range/date/range/dependent select/operator inputs; translated UI, RTL/LTR and existing themes, loading/empty/error/invalid/unapplied states; preserve pending values on network error.
- Smart dates: today/yesterday/last 7/30 days/current week/month/previous month/current year/next 3/7 days/custom/has date/no date; Jalali and Gregorian, direct month/year selection; relative presets evaluated at reuse.
- Personal saved views persisted per user/page in DB, create/edit/delete/duplicate/favorite/pin/default/recent; authorized sharing, versioned schema. Restore search, filters, sort, page/page size when returning; reset page when conditions change.
- Facets/counts, dependent options, clickable stat cards, column filters; one shared state, counts within authorized scope, query cost controls.
- Advanced builder later: AND/OR/nesting/negation, allowlisted typed operators (equals/not, contains/not, starts/ends, gt/lt, between, in/not in, null/not null), limits for complexity, authorized organizational presets.

## Existing Architecture (verified initial static audit)
- Recursive Git tree returned 11,961 entries, not truncated. This is a repository tree count, NOT a count of pages. Assets, migrations and vendor files are included.
- Root URL configuration: `_keenthemes/urls.py`; apps include order, factor, micmod_base, extra_data, inquiry, inventory, payment, pcba, dw, workflow/scheduling, sepidar, IMEI, accounts, transportation, guides, tlg, comments, dashboards and others.
- `requirements.txt` lines 26–48, 61, 69–70: Django 4.2, django-ajax-datatable 4.4.5, django-select2 8.1.2, django-jalali 6.0.1, django-jalali-date 2.0.0, jdatetime 4.1.1, openpyxl 3.1.2, pandas 2.0.3. No new dependency proposed.
- Many list templates use `AjaxDatatableViewUtils.initialize_table`, `bFilter: true`, URL query q, and local DataTables/buttons scripts with excelHtml5. Some pages have bespoke extraData, some use GET forms or JSON endpoints. Verify runtime JS versions (multiple variants present) before adding scripts.
- Shared candidates: `core/templates/core/partial/list_base.html` (currently binds inquiry SKU endpoint, not a general filter shell), `_core/templates/_core/partial/list_base.html` (tree only), `_templates/partials/base.html` (tree only), `core/views.py` (BaseCustomView, BaseCustomListView, CustomAjaxDataTable, Select2BaseSearch), `tools/datatable.py` (CustomAjaxDatatableView extends AjaxDatatableView and overrides row detail), `_core/views.py` (older generic classes; active routing must be verified).
- Existing local assets: assets/js/local/jqury.dataTables.min.js, jquery_datatable_1.10.22.js, dataTables.buttons.2.4.1.min.js, assets/js/local/jalali_1.1.0.js, assets/js/jalali.js, assets/js/extra/select2_for_new_form_perm.js; _keenthemes/src/js/vendors/plugins/datatables.init.js and select2.init.js; _keenthemes/src/sass/vendors/plugins/_datatables.scss and _select2.scss. Existence confirmed; do not assume all are loaded on each page.
- Existing Forms paths inventoried via tree: order/forms.py, factor/forms.py, micmod_base/forms.py, inquiry/forms.py, extra_data/forms.py, inventory/forms.py, payment/forms.py, pcba/forms.py, core/forms.py, workflow/forms.py and others. order/forms.py and core/forms.py opened for initial review, not exhaustive.
- Translation directory `_locale/` exists; current data-key approach observed on forecast labels, Persian literals in other controls. Verify translation pipeline before Phase 1.

## Existing Filters Inventory
Status legend: S = source of list/endpoint inspected; R = routes/tree or partial view inspected, further trace needed. S does not imply runtime test or complete field audit. All pages below have implementation NOT STARTED; no filter added/removed. Template paths are relative to repo. Inline JS is indicated where reviewed; otherwise asset mapping is pending. URLs listed are actual path patterns (including trailing slash where defined), not assumed routes.

| Module/page | URL(s) | Template / backend | Existing contract and migration note | Audit |
|---|---|---|---|---|
| Orders — pilot | /order/list/, /order/list/datatable/, /order/list/trade-excel/ | order/templates/order/list.html; order/views.py OrderListView, OrderDataTableListView, trade_order_excel | GET q to POST extraData; filter_type/value/stage, forecast_status/from/to, payment_filter/start/end; native table search, sort, export; preserve all via adapter | S |
| Bazar | /order/bazar/list/, /order/bazar/list/datatable/, /order/bazar/list/datatable/buy_factor/, /order/new_bazar/list/datatable/ | order/templates/order/bazar_list.html; order/views.py BazarOrderListView, BazarOrderDataTableListView, BazarOrderForBuyFactorDataTableListView, NewBazarOrderDataTableListView | separate business scope/selection; trace forms and filters independently; do not conflate with trade | R |
| Packing list | /order/packing/list/, /order/packing/list/datatable/ | order/templates/order/packing_list.html; order/views.py PackingListView, PackingDataTableListView | inline DataTables q, bFilter, Excel button; trace server handling of q before migration | S |
| Quick packing / transport | /order/quick_packing/, /order/quick_packing_datatable/, /order/packing/transport-schedule/ | order/templates/order/packing/quick_packing_create.html, quick_packing_update.html, transport_schedule.html; QuickPackingView, QuickPackingDataTableListView, PackingTransportScheduleView | eligibility/selection constraints; annotation-heavy queryset around lines 5514+; trace all controls, forecast/transport before migrating | R |
| GIO list | /order/gio/list/, /order/gio/list/datatable/ | order/templates/order/gio_list.html; order/views.py GIOListView, GIODataTableListView | q POST, inline DataTables + Excel | S |
| Quick GIO | /order/quick_gio/, /order/quick_gio_datatable/ | order/templates/order/gio/quick_gio_create.html, quick_gio_update.html; order/views.py QuickGIOView, QuickGIODataTableListView | get_initial_queryset annotates quantities using GIO items; preserve eligible order selection and quantity limits | R |
| Order payments / ACNT | /order/payment/list/, /order/payment/list/datatable/, /order/payment_item/list/datatable/, /order/acnt/list/, /order/acnt/list/datatable/ | order/templates/order/payment_list.html, payment_item_list.html, acnt_list.html; PaymentDataTableListView, PaymentItemDataTableListView, ACNTDataTableListView | payment item q is payment PK, not generic status. Inspect page-specific parameters | R |
| Warehouse packing | /order/wh_packing_view/ and variants | order/templates/order/wh_packing_list.html; order/views.py wh_packing_view, wh_packing_view2 | separate processing screens; identify actual filters without changing warehouse flows | R |
| Invoices | /factor/list/, /factor/factor/list/datatable/, /factor/search/ | factor/templates/factor/partial/list_datatable.html; factor/views.py FactorsList, FactorListDatatable, search_factor_view | GET/POST q, q=all/include_bazar/include_trade/all_wh/today/not_delivered_items/without_accounting_confirm/not_delivered; search q/search_by; bulk print and Excel must persist; inline DataTables | S |
| Delivery / warehouse factor | /factor/delivery/, /factor/delivery/datatable/, /factor/wh/packing/ | factor/views.py DeliveryList, DeliveryDatatableView, WhPacking | trace template/parameters and permissions; no fulfillment changes | R |
| Quotations | /micmod_base/quotations/list, /micmod_base/quotation/list/datatable | micmod_base/templates/micmod-base/quotation/list_datatable.html; micmod_base/views.py QuotationsList, QuotationListDatatable | q from URL, inline DataTables/Excel, Quotation.get_qs(request) except trade path, inquiry timing annotations; bulk print | S |
| Quotation pending / sales history / reports | /micmod_base/quotationitem/list/pending/, /micmod_base/quotationitem/list/form/pending/, /micmod_base/quotationitem/list/form/item_in_china/, /micmod_base/quotationitem/past/quotationitems, /micmod_base/quotationitem/sales_history, /micmod_base/quotationitem/inquiry/report/, /micmod_base/sale_user_report/ | micmod_base/templates/micmod-base/quotation/{pending_list,form_pending_list2,sales_history_list_datatable}.html and partial/{form_pending_filter,inquiry_report_filter,sale_user_report}.html; micmod_base/views.py QuotationItemFormPending2, QuotationSalesHistoryDatatable, inquiry_report, sale_user_report | sales history POST q; sale_user_report GET from_time/to_time; distinct reports and date semantics, remaining controls pending | R |
| Customer requests | /micmod_base/customer_request/list/, /micmod_base/customer_request/list/datatable | micmod_base/templates/micmod-base/customer_request/list_datatable.html; CustomerRequestList, CustomerRequestDatatableView | q GET/POST | R |
| Currency exchange | /micmod_base/currency/exchange/, /micmod_base/currency_exchange_list_datatable/ | micmod_base/templates/micmod-base/currency_exchange_list_or_create.html; CurrencyExchangeView, CurrencyExchangeDataTableView | POST sku observed; trace actual UI | R |
| Products/SKU | /extra_data/item/list/, /inquiry/sku_list_datatable/, /extra_data/item/list/json/ | extra_data/templates/extra_data/sku_list.html; extra_data/views.py SkuListView/item_list_json; inquiry/views.py SkuListDataTableView | cross-app endpoint; q, JSON status_array, get_access_object(user), weight/part number special cases; inline DataTables; don't redefine stock/reservation | S |
| Product metadata / customers | /extra_data/item_weight/view/, /extra_data/purchasegroup/list/, /extra_data/hs/list/, /extra_data/customer/list/, /extra_data/item_package/list_or_create/, /extra_data/accounting_user/, /extra_data/customer_group_user/ | extra_data/templates/extra_data/{item_weight_list_or_create,purchase_group_list,hs_list,customer_list,item_package_list_or_create}.html; extra_data/views.py corresponding *DataTableView classes | weight POST sku, customer get_initial_queryset; others trace options, scope and templates | R |
| Inventory receipts | /inventory/receipt/list/, /inventory/receipt/list/json/, /inventory/receipt_detail/list/ | inventory/templates/inventory/{receipt_list,receipt_detail_list}.html; inventory/views.py ReceiptList, ReceiptDetailList, receipt_list_json | JSON endpoint GET q; distinguish from AJAX DataTables | R |
| Price inquiry results | /inquiry/inquiryresult/list/, /inquiry/inquiryresult/view/, /inquiry/inquiryresult_list_datatable/ | inquiry/templates/inquiry/inquiry_result_list_or_create.html; inquiry/views.py InquiryResultListView, InquiryResultDataTableView | URL sku to POST sku, model.inquiry_list_datatable(user=..., param=...), part number/purchase group annotation, native search; do not change price calculation | S |
| Inquiry files / sales / suppliers / prices | /inquiry/priceinquiryfile/list/, /inquiry/inquiryresult/forsale/, /inquiry/inquiryresult/forsale/list/, /inquiry/supplier/view/, /inquiry/all_prices/, /inquiry/trade_all_prices/, /inquiry/bazar_all_prices/ | inquiry/templates/inquiry/{price_inquiry_file_list,supplier_list_or_create}.html, partial/inquiry_result_sales_list.html; inquiry/views.py PriceInquiryFileListView, SupplierDataTableView, InquiryResultSaleListView, etc. | selection/price workflows may be distinct from lists; full trace pending | R |
| Currency history | /inquiry/currency_amount/history/, /inquiry/currency_amount/, /inquiry/currency_amount/datatable/ | inquiry/templates/inquiry/{currency_history,currency_amount}.html; inquiry/currency_history_views.py CurrencyHistoryForm, currency_history_view, can_sync; inquiry/views.py CurrencyAmountList, CurrencyAmountDatatableView; assets/js/custom/currency_history*.js, assets/css/currency_history.css | GET/POST form, HistoryDateField, history_jalali_widget, accounting_user/superuser check in can_sync; preserve chart/table synchronization; verify complete access flow | S/R |
| Accounting local payments | /payment/local/payment/list/, /payment/local/payment/datatable/, /payment/generic/payment/list/, /payment/generic/payment/list/datatable/, /payment/local/crdit_card/ | payment/templates/payment/{payment_local_list,generic_payment_list}.html; payment/views.py PaymentOrderDatatableView, GenericPaymentDataTableListView, CreditCardDatatableView | local q GET/POST and inline DataTables; remaining filters/permissions pending | S/R |
| Contracts | /pcba/contracts/list/, /pcba/contract/list/datatable | pcba/templates/pcba/partial/list_datatable.html; pcba/views.py ContractsList, ContractListDatatable | q=all/active/finish; finish boolean, inline DataTables and Excel | S |
| PCBA other | /pcba/customer/item/receipt/list/, /pcba/project/item/list/, /pcba/production/day/activities/list/ | pcba/templates/pcba/partial/{item_customer_receipt_list,project_item_list_datatable,project_item_list_ajax}.html, pcba/project_item_list.html; pcba/views.py CustomerItemReceiptListDatatable, ProjectItemListView, ProductionDayActivityListDatatable | production q and from_time/to_time, project pk; trace corresponding templates and totals | R |
| Workflow scheduling | /workflow/scheduling/ | workflow/templates/workflow/scheduling/index.html; workflow/scheduling/urls.py (index) and views module | verified route for rule-set scheduling administration; do not assume a separate Scheduling Center route on main; inventory any center/forecast pages before Phase 6I | R |
| DW | /dw/order_list, /dw/cargo_list | dw/templates/dw/{order_list,cargo_list}.html; dw/views.py OrderListDatatable, CargoListDatatable | order inline DataTables; cargo POST q; verify reporting scope | S/R |
| Sepidar | /sepidar/sales_history/, /sepidar/ajax/sales_history/, /sepidar/buy_history/, /sepidar/dl/accounting, /sepidar/customers_list | sepidar/views.py, sepidar/ajax_datatable_views.py (AjaxSalesHistory), sepidar/urls.py | candidate; preserve Sepidar data source, existing sales history filtering test; templates/parameters pending | R |
| IMEI | /imei/imei_list_reg/, /imei/imei_ntsw_reg/, /imei/imei_sale_reg/, /imei/imei_err_reg/, /imei/imei_all_list/, /imei/imei_reg_datatable/<id>/ | IMEI/views.py, IMEI/templates/IMEI/*list*.html | candidate; inventory registration/search/export separately | R |
| Transportation | /transportation/trade_transportation_method/view, /transportation/trade_transportation_calender/view and datatable endpoints | transportation/views.py, transportation/urls.py | candidate; discover template mapping; preserve calendar definitions | R |
| TLG | /tlg/message/list/, /tlg/receiver/list/ | tlg/templates/tlg/{message_list,receiver_list}.html; tlg/views.py MessageListDatatableView, ReceiverListDatatableView | candidate; route-level only | R |
| Accounts / comments / guides | /accounts/permission/view/, /accounts/permission/list/datatable/, /comments/list/, /comments/list_datatable/, /guides/guides/, /guides/guides/datatable/ | accounts/views.py PermissionDataTableView, comments/views.py CommentListDatatableView, guides/views.py GuidesDatatableView | candidate; administrative permissions and templates to trace | R |
| Dashboards / other | /dashboards/bi/report/<pk>/, /dashboards/work-items/<user_id>/, /changelog/, /apps/ tasks/ecommerce/contact lists | dashboards/urls.py, apps/urls.py, changelog/urls.py; dashboards/templates/dashboards/bi_report.html | distinguish live business pages from Metronic demos; verify menu reachability and filters before migration | R |

## Pilot: Order list — source evidence
Selected exact pilot: URL name order:order.list, /order/list/; table order:order.list.datatable.
- `order/views.py:659-669`: visible_order_filters(user), can_view_order_payments(user), EXPORT_FIELDS in context.
- `order/views.py:775+`: base group scoping (superuser/sales/mac/trade/bazar), q modes, trade user/stage filters. q modes observed include all, active, dependent, need_sale_admin_confirmation, bazar_user, not_complete, is_wh, is_trade, quantity_difference, has_delay, has_error, my_orders. Full branch enumeration and permitted modes per role still pending. Important: q=my_orders uses creator_user (line 961) whereas filter_type=my_orders uses trade_user (964); do not merge their meanings.
- `order/templates/order/list.html:24-90,107-239`: separate my-orders block, forecast status/date controls, expert/stage controls, q quick links, optional payment filter and export partials, inline mutable extraData, AJAX reload handlers. Stage option line 59 contains suspicious literal «تایید نهایی بازرگانیelled»; check real workflow state before correcting in approved phase. q links reload page; extraData is initialized on page load. Persistence across navigation is not established by this inspection.
- `order/views.py:1002-1040`: payment permission, apply_payment_filter, error handling, date, summary derived from paginator.object_list, annotate_order_forecasts + filter_order_forecasts. Keep payment/forecast predicates and existing semantics.
- `order/trade_payment_filters.py`, `order/forecast_presentation.py` existing helper modules; reuse rather than clone.
- `order/templates/order/partial/trade_payment_filters.html`, trade_payment_summary.html, trade_order_export.html; `assets/js/local/trade-payment-filters.js`, `assets/css/local/trade-payment-filters.css`. Payment JS already manages pending/applied modes, validation, same-draw response summary and CSRF. Preserve these behaviors; ensure adapter does not double-initialize DataTable or issue duplicate reload.
- `order/views.py:1450-1500` trade_order_excel: explicit payment permission, selected_fields allowlist, same view initialization/read_parameters/get_initial_queryset/prepare_queryset; iterator chunk_size=500. Preserve all filtered records rather than just current page, and current error/permission behavior.
- Existing tests discovered: order/test_trade_payment_filters.py, order/test_trade_payment_schedule.py, order/test_trade_payment_schedule_orm.py, order/test_forecast_history.py, tools/test_trade_payment_calendar.js. They are candidates for regression, not executed or asserted passing.

## Proposed Architecture (initial, not implemented)
1. Registry: page id, field ids/type/operators/options/labels/defaults/group/quick preset/role rule/dependency, explicit legacy parameter mapping. Do not put ORM expressions in browser payload.
2. State manager: canonical applied vs draft state, explicit reset/remove, legacy URL hydration; separate general DataTables search/sort/page from business filters; no global shared mutable state across pages. Initial legacy adapter forwards existing q/filter_type/filter_value/filter_stage/forecast/payment keys unchanged.
3. UI: shared partial and scoped JS/CSS, integrate via opt-in page wrapper. Do not globally replace list_base or attach another calendar/listener. Use existing theme/translation conventions after verification.
4. Integration: DataTables adapter owns one initialization + one request per apply; preserve native draw/order/columns/search/CSRF. Prevent stale response, keep existing summary/export/print contracts; alternate adapter for GET forms/JSON reports. Keep page-level quick filters with incompatible meanings mutually exclusive unless business rules support combination.
5. Engine: validate allowlisted typed params server-side, delegate existing view/helpers, start from authorized queryset; no new model or migration before Phase 4. Saved view versioning and ownership later. Facet counts based on authorized scope, define same-field exclusion explicitly in Phase 5.
6. Initial design choice: use existing libraries and adapters rather than introducing a new filtering framework. Exact new file paths and JS/API interface must be approved/defined in Phase 1 based on completed audit.

## UI/UX Standards
Compact toolbar + removable chips, grouping and drawer, translations, keyboard focus/Escape, no duplicate Select2/calendar initialization, responsive/RTL/LTR, existing theme support. Show pending changes and explicit apply; no unnecessary vertical space. Preserve visible distinctions for creator vs trade expert and permission-restricted payment panel. Quick filters per module are proposals until exact business definitions verified: order mine/late/follow-up, invoices payment/reserve, quotations expired/unconverted, products availability/negative reserve, inquiry valid/missing price, packing/GIO readiness, finance due, schedule overdue/unscheduled, contracts active/near expiry.

## Business Rules and Constraints
No functional code edits in Phase 0. Keep existing filters and outcomes; do not alter payment, inventory, reservation, scheduling, pricing, business workflows, print or supply rules. Do not introduce dependencies or indexes without evidence. Export scope and user access must be equivalent to list scope, except explicitly authorized existing all-data workflows; preserve CSRF and pagination/sort.

## Security and Permissions
Static review flags (not verified vulnerabilities; no remediation in Phase 0):
- `factor/views.py:638-682` some q branches construct fresh model.objects querysets, including all; verify effective middleware, role rules and direct endpoint access before making them generic.
- `core/views.py:948-980` generic download_excel obtains app/model/header from GET and uses model.objects.all().values_list; audit authorization, field allowlist, and intended export scope; don't reuse as a universal filtered export blindly.
- `core/views.py:1172+` generic request-to-query building and `Select2BaseSearch:1530+` need explicit validation/authorization review. `tools/datatable.py:19` row details retrieves by PK; verify effective scope.
- Many list shells use LoginRequiredMixin while DataTables class declarations vary; inspect dispatch, middleware and model managers. Do not claim access leak based solely on inheritance.
- Apply role/row scopes before filtering, including facets/counts/options/exports/row details; validate types/values/operators, escape labels, prevent XSS, SQL injection, CSRF, saved-view IDOR. No raw ORM lookup or arbitrary model/field input in shared interface.

## Development Roadmap
| Phase | Status | Deliverable / acceptance |
|---|---|---|
| 0 | COMPLETED | User reported baseline Django tests OK and approved Phase 1; Node.js unavailable; residual page-specific audit and unmeasured runtime baseline carried to each migration |
| 1 | COMPLETED | User reported all Django tests OK, offline browser 8 passed / 0 failed, and explicitly approved Phase 2 |
| 2 | COMPLETED | User reported all tests OK and approved continuation on 2026-12-06 |
| 3 | COMPLETED | User reported 84/84 Django tests in 8.185s, browser tests PASS, approved continuation on 2026-12-07 |
| 4 | COMPLETED | User reported tests OK after CSRF regression correction and requested next phase design; browser/visual retest evidence not separately supplied |
| 5 | IN PROGRESS — 5B AWAITING TEST | 5A accepted (106 tests); 5B backend/API implemented; 5C–5E not started; performance verification pending |
| 6A–6K | NOT STARTED | Orders, invoices, quotations, products/inventory, inquiry, packing, GIO, accounting, scheduling, contracts, other; each separately tested and approved |
| 7 | NOT STARTED | Advanced typed operators + AND/OR/negation/nesting, org presets, security/complexity tests |
| 8 | NOT STARTED | Regression/performance/security/RTL/LTR/accessibility/export review, user/dev docs, PR preparation; explicit merge approval |

## Module Implementation Status
Only Order list is activated in Phase 2 (AWAITING TEST). Other business-page integrations NOT STARTED. No URL, model, migration, global layout, or database change. Residual page-specific review remains before each migration.

## Implementation Log
2026-12-05: verified ranadanesh access; read main and confirmed feature branch absent; created branch at pinned SHA. Read full tree, URL configs, selected view/template/helper/form sources and requirements. Initial inventory and source risks recorded. Documentation-only commit.

## Changed Files
- docs/UNIFIED_FILTER_SYSTEM.md — new project tracking document.
- No operational files changed.

## Test Plan
- Phase 0: no runtime code change; verify documentation-only diff and branch ancestry; baseline on local environment with test fixtures.
- Pilot baseline: compare authorized order PK sets/counts for each q and group, creator vs trade expert, stage, forecast and payment combinations, native search/order/page, payment summaries, dedicated Excel full filtered set, forbidden access. Capture query counts and durations on same dataset; no production writes.
- Subsequent phases: unit/state/validation, integration, permissions, regression, query-count, AJAX stale response and failure, date/calendar boundaries, saved-view ownership/relative dates, exports, UI keyboard/responsive/RTL/LTR. Run existing tests before and after each relevant phase.
- Candidate local commands from repo root (verify settings/dependencies and test DB first): `python manage.py check`; `python manage.py test order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_forecast_history`; `node tools/test_trade_payment_calendar.js`. Do not run against production DB. Additional tests: extra_data/test_customer_contract_filters.py, sepidar/test_sales_history_filtering.py, inquiry/test_currency_history.py and inquiry/tests_js/test_currency_history_interaction.cjs, test_currency_history_table.cjs.
- No test result may be claimed without actual run.

## Test Results
GitHub reads and branch creation succeeded. Application tests NOT RUN (connector static source review only; no configured application/DB/browser environment verified). No code changes require migration. Runtime baseline and manual validation pending.

## Manual UI Testing
Pending on local portal: capture current pilot screenshots per role; exercise each q, expert/stage, forecast, payment range, search, pagination, sorting, export; check date picker and Select2, switching/reset, opening details then back. Compare identical scenarios after pilot implementation. Other modules need respective scenarios. No visual result claimed.

## Performance Reports
No measured latency or query counts. Static candidates: order not_complete branch and quotation queryset PK materialization; inspect on representative test data before proposing changes. Use query count and timing baseline, not speculation. Server-side pagination, debounce, one request/apply, request cancellation/stale-response guard, select_related/prefetch_related/annotations as needed; cache only with correct authorization scope.

## Known Issues
- Audit coverage is initial, not exhaustive: R rows and remaining filter branches/fields, form/widget config, asset versions/loading, translations, middleware/access scope, model helpers, menu reachability, exports must be fully traced.
- Order q=my_orders vs filter_type=my_orders semantic distinction; preserve. Suspicious stage literal flagged for verification.
- Existing DataTables excelHtml5 buttons coexist with dedicated server export. Verify scope of each; do not promise full filtered export for legacy buttons until tested.
- No local runtime/browser/DB measurements. Scheduling Center separate route not verified at base SHA.
- Potential permission/validation risk locations above need review, not declared security bugs.

## Pending Tasks
1. Run baseline checks from closure assessment on a configured test environment; document actual results and role-specific visible row sets.
2. Verify residual static risks: exact workflow stage literal, direct endpoint authorization, legacy client Excel scope, dynamically generated controls and inherited forms/manager hooks. Full per-page audit coverage not guaranteed by the source marker scan.
3. Before migration of each non-pilot page, reconcile the source index and exact runtime filter contract, included assets and business predicates; do not activate unverified pages. This staged completion is a proposed refinement, subject to user approval.
4. Obtain explicit approval of the remaining gate and Phase 1; never edit main or deploy automatically.

## Acceptance Criteria
Phase 0: documented complete reachable filter inventory, actual contracts/permissions, shared infrastructure and exact pilot, baseline or explicit unmeasured limitation, no operational changes, docs on feature branch. Current status: expanded project-level static inventory and pilot acceptance basis recorded; runtime baseline not measured and exhaustive per-page/runtime coverage not established. See final closure assessment.
Each later phase requires all existing behavior preserved, new tests and actual results recorded, manual validation, file/commit log, known issues and user approval before COMPLETED. If tests cannot run, use AWAITING TEST; no passing claim. If blocked, record blocker and next action.

## Continuation Guide
Use ranadanesh, repo and feature branch above. Fetch latest branch and compare to base, read this document and real commits. Read Supplements B–E and the closure assessment, perform pending baseline checks, and obtain approval before Phase 1. Do not repeat completed source census. Update document after every work step, changed files, tests, performance, risks, approval and commits. Never overwrite branch, merge or edit main without explicit approval. For each phase report objective, before/after, files, frontend/backend, migrations, tests/commands/results/manual cases, risks, decisions, doc updates, commit SHA, status and next phase. Use small focused commits.

## Changelog
- 2026-12-05 — v0.1: created development branch and documented approved roadmap, initial source-backed inventory, pilot and pending audit. Phase 0 IN PROGRESS.


## Phase 0 — Supplement B: detailed server contracts and access review (2026-12-05)
All evidence below is from base 3e845028f552c3c58c904d5310fa9b89cd5a3b5c. No runtime code changed.

### Pilot order registry — verified source
- order/order_list_access.py:3–40: payment panel and financial fields allowed for superuser or base_group=trade. Superuser sees union of ORDER_FILTER_LABELS. Trade toolbar: all, active, is_force_order, cancel_request, gio_complete, gio_incomplete, packing_complete, packing_incomplete, payment_complete, payment_incomplete, has_customer_prepaid. Sales toolbar: all, quantity_difference, need_sale_admin_confirmation, has_error, pcb_item, back, is_sample, is_force_order, cancel_denied, cancel, has_customer_prepaid, duplicated_codes, my_orders. Other roles have no keys from visible_order_filters.
- order/views.py:775–968: complete q branch inventory (including legacy/deep-link keys absent from toolbar): all, active, dependent, need_sale_admin_confirmation, bazar_user, not_complete, is_wh, is_trade, quantity_difference, has_delay, has_error, pcb_item, back, is_sample, is_force_order, cancel_request, cancel, cancel_denied, gio_complete, gio_incomplete, payment_complete, payment_incomplete, packing_complete, packing_incomplete, has_customer_prepaid, duplicated_codes, commitment_date_difference, my_orders. Preserve URL compatibility; do not make all keys visible to every role. q=my_orders is creator_user; filter_type=my_orders is trade_user. specific_expert uses trade_user_id and optional exact workflow stage. expert_list_api:6252 lists active users whose base_group is trade; verify endpoint permission separately.
- Base order scope: superuser all; sales excludes deleted/cancelled/bazar/automatic orders; mac uses buy_operator/pay_operator/apply_mac and excludes deleted; trade excludes deleted/cancelled/bazar/automatic/draft; bazar is_bazar=True; other base_group defaults to model.objects.all(). Preserve existing predicates during UX-only migration; explicitly test fallback roles and direct endpoint access before new capabilities. Do not equate role-specific toolbar visibility with server allowlist.
- forecast_presentation.py:17–19,73–88: forecast_status = estimated/provisional/incomplete/declared/actual/cancelled/missing, missing checks null; forecast_from/to ISO dates inclusive on estimated_arrive_date__date; malformed/unknown values ignored currently. Preserve date semantics; show validation without silently changing old URLs.
- trade_payment_filters.py:20–50: strict ISO date parser; payment_filter = scheduled (future), overdue (past unpaid), today, due_until (unpaid <= end), date_range (inclusive, start <= end), blank no filter. Existing predicate uses Exists over nondeleted payment items, not order-level totals. Invalid input results in empty qs and explicit error through existing view. Summary aggregates matching order IDs by currency; keep same-draw semantics. trade_order_excel is POST/CSRF protected and checks authentication + payment permission, reuses table's filtered queryset, all matching rows rather than current page.
- Existing old UI literal stage typo still needs workflow state verification; no speculative correction.
- Phase 1 must not change q predicates, payment summary, forecast filters, native column search/order/pagination, row detail, export or permissions. Core must support single exclusive q mode and independent applied/draft groups.

### Module-specific server contract additions
| Page / source | Verified contract and migration requirement |
|---|---|
| Customer list — extra_data/views.py:553–556, extra_data/customer_contract_filters.py:9–59 | contract-financial_type (rial/foreign/unknown), contract-currency and contract-delay (yes/no/unknown), currency_min/max, delay_percent, delay_days, validity (valid/expired), all prefixed contract-. Decimal/int typed bounds, invalid fails closed, lower <= upper, all conditions must match SAME nondeleted contract via Exists. Preserve zero/unknown vs empty, validity localdate. GET or POST accepted. Reuse form/helper. |
| Quotation — micmod_base/models.py:375–422, core/models.py:86–145 | POST q via BaseManager.get_access_object; excludes is_direct, special is_inquiry checks active/pending local/foreign item inquiry via Exists, not an arbitrary status. Manager direct access for superuser/public/direct group/permission; else creator/editor/workflow targets. Existing q active/not_over/sales_admin_confirm are scoped; active quotations further require no Sepidar number and not cancelled. Preserve trade view's separate branch and bulk-print scope. |
| Factor — factor/models.py:271–300; factor/views.py:638–682 | WH workflow states or assigned WH user; accounting workflow/checker and need_financial_approval; sales uses get_access_object; trade/bazar/office/superuser use existing role branches. Several q branches rebuild queryset; verify authorization tests, no generic all expansion. |
| Inquiry — inquiry/models.py:169–179 | PriceInquiryResult.inquiry_list_datatable: superuser/total_admin all matching param; bazar group -> bazar inquiry type; trade group or add_priceinquiryresult perm -> trade type; otherwise none. Preserve SKU selector/filter and model method. |
| Packing/GIO — order/views.py:4006–4025,5514+ | Quick GIO eligible orders: nondeleted, not warehouse, workflow payment/PACKING/GIO, effective qty (MAC positive > trade positive > original positive > zero) > sum nondeleted GIO item qty. Quick Packing has annotated quantities, effective SKU/part and correlated subqueries; preserve eligibility and ordering, not a generic all orders filter. GIO list q=all or need_sku_approval (GIO item no order and nonnull part number), otherwise same base. |
| Order payment item — order/views.py:2503–2509 | q digit => payment PK, otherwise all. Missing q may cause isdigit on None; test before any behavior correction. |
| Payment local — payment/views.py:207–214 | POST q, groups starting payment__, get_access_object, materializes PKs, q=pay additionally is_paid. CreditCardDatatableView:362 returns parent queryset. |
| Inventory — inventory/views.py:118–138 | GET q pack_number icontains, JSON items and total_count; preserve payload, search-only contract; no DataTable assumption. |
| PCBA production — pcba/views.py:338–354 | q=delivery restricts activity DELIVERY and factor_number None; AJAX POST from_time/to_time parse Jalali YYYY-MM-DD to Gregorian datetime and apply created_date bounds when both supplied. Verify inclusive end-of-day semantics before changing. Contract list q all/active/finish separate from customer contract filters. |
| DW — dw/views.py:67–69,115–118 | Order select_all(), Cargo select_all(q stripped slash). External data-source adapter; don't apply arbitrary Django ORM fields to both. |
| Currency history — inquiry/currency_history_views.py:39–90 | currency ModelChoice, start/end custom date field, basis actual/effective; valid range <=1826 days and no future end; default RMB if available, past 30 days ending yesterday. GET allowed for logged-in user in this source; POST denied unless accounting_user/superuser. This differs from a page-wide restricted policy if intended; record and seek separate authorization for fix, do not broaden access. Preserve chart/table and sync. |
| Sepidar sales — sepidar/views.py:423–579; sales_history_service.py, sales_history_summary.py | GET customer_code,item_code,part,g_p,doc_type,fisicalyearref,date_from,date_to,col_N,all_dates; default latest seven days incl today if no search; active chips; separate source pagination sep_offset/portal_offset (bounded <=3000), summary sh_summary; 90s cache keyed by user and filters. Existing services combine Portal/Sepidar sources; reuse, not replace with simple DataTables. Legacy AjaxSalesHistory.get_initial_queryset uses SalesHistory.get_sales_history_list(); test direct route separately. |
| Sepidar purchase — sepidar/views.py:582–594 | GET customer_code,item_code,part,g_p,doc_type -> InventoryPurchaseInvoice.get_buy_history_list(request.GET); preserve source-specific predicates. Supplier account report: q -> Dl.get_accounting_list, has_groups trade_user/accounting_user. |
| IMEI — IMEI/views.py:114,207,424,507,513–537,590–623 | ListViews for registration/NT SW/sale/error; IMEIAllListShowView and TestAjaxDatatableView use q default submit stripped slash, model.get_all(q); detail ImeiRegDatatableView by route id -> get_related(obj), search separator +, length menu includes all. Keep parent ID scope and registration actions separate. |
| Transportation — transportation/views.py:71–73,146–148 | methods table is_public=True, is_deleted=False; calendar is_deleted=False. Templates transportation/templates/trade_transportation_method.html and trade_transportation_calender.html. |
| Telegram — tlg/views.py:97–98,140–152 | message all, receiver q default all/empty, no_phone, new; unknown => none. Templates tlg/message_list and receiver_list. |
| Accounts permission — accounts/views.py:51–85 | permissions.html, PermissionDataTableView returns Permission.objects.all(); audit direct access; not a normal business record list. |
| Comments — comments/views.py:87–102 | requires comments.change_comments, q for_sku/for_customer/sku_customer, active and flags; excludes comment_title Q; unauthorized -> none. comments/templates/list.html. |
| Guides — guides/views.py:83–97 | POST type=shenasname_farayand => same section; else section list quotation/payment_order/inquiry/factor/order. guides/templates/guides/view.html. |
| Scheduling editor — workflow/scheduling/editor_views.py:72–83 | login + VIEW permission; GET workflow exact workflow_key; page 30; workflow options from policies. History uses page/revision. Root order URLs/tree contain no separate scheduling-center implementation on pinned base. Do not import code from different branch. |
| Operational dashboard — dashboards/views.py:30–112 | setting OPERATIONAL_DASHBOARD_ENABLED; GET days(default 30), user_id; SalesWorkItemsView uses visible_users and get_object_or_404, type=factor/quotation fallback factor, page 20, days clamped. Use dashboard adapter, not forced DataTables. BI report separate. |

### Security, settings and menu
- _keenthemes/settings.py:138–157: CSRF, AuthenticationMiddleware, OTP/2FA, HistoryRequestMiddleware, timing and InternalIPRestrictionMiddleware are active; UserRoleMiddleware commented out. IP restriction is not row authorization. No universal group guard established by this list.
- core/permissions.py HasGroupPermission is DRF helper, not a guarantee of application-wide enforcement. core/models.py:86–145 BaseManager uses public/direct access or target users/workflow. accounts/models.py:42–62 base_group priority office > trade > bazar > sales > wh > store > accounting > mac; other users None. Multi-role test must cover priority.
- Menu _templates/layout/partials/sidebar-layout/sidebar/_menu.html checks has_one_group_or_permission, definitions in _menu.json. Menu visibility not authorization. Relevant menu entries: order list sales_user/trade_user/sales_admin/mac/accounting_user; invoice factor.view_factor; packing order.view_packing; GIO order.view_gio; local payments base_user; inquiry add_priceinquiryresult; SKU base_user; customer customer_editors/total_admin; PCBA pcba_user/pcba_admin; Sepidar sales sales_user; IMEI IMEI.view_imeilistreg; TLG sales_admin; transport trade_user; comments comment_admin + comments.change_comments; guides view_guides or view_guides_shenasname_farayand. Menu also has generic payment, ACNT, purchase history, supplier, purchase group, HS, item weight/package, customer group user and currency entries. Use named URL, not path_key (some path_key values repeated).
- Settings LANGUAGE_CODE=en-us, TIME_ZONE=Asia/Tehran, USE_TZ=True, LOCALE_PATHS. Forecast labels support portal_scheduling_language cookie; use localdate (not browser clock/UTC day) for server-relative dates. Translation mechanisms vary; preserve gettext and data-key.
- order/select2.py uses SELECT2_SOURCES allowlist, required filter mapping, q split by +, page default 1, default page size 20, more indicator; factor/select2.py has analogous mapping. Reuse pattern but verify actual per-source scope, page type errors and max query lengths before enabling on new pages.
- Risk register: generic export model/header from GET; order fallback scope and hidden q; factor queryset reset; row details PK lookup; direct GET currency history; option endpoints; native Excel export scope. These are static review findings, not tested vulnerabilities. No permission policy change authorized in this phase.

### Acceptance and baseline plan amendment
Prioritize exact pilot contract for Phase 1; create regression fixtures for each visible AND legacy q, unknown role, multi-role priority, direct POST permissions, forecast malformed/empty dates, payment date boundaries, search/order/pagination, dedicated export row counts. Preserve server scoping and current business rules. For other modules finish each page's detailed asset/option/permission/export trace before migration; record excluded demo or mutation forms explicitly. Runtime check, UI and performance measurement remain unexecuted; no claim of pass. This supplement extends earlier inventory rather than replacing it.


## Phase 0 — Supplement C1: template source census — order, factor, quotation
Pinned base: 3e845028f552c3c58c904d5310fa9b89cd5a3b5c. Static literal marker scan, 17/18 selected templates read. Form names may be mutation inputs; only confirmed read-filter keys may enter a registry. Comments/unused branches may appear. This is not a runtime verification. Inline scripts are part of each template. Generic vendor assets are listed in Existing Architecture, not duplicated here. All implementation remains NOT STARTED.

| Template | Source lines | Literal controls/query keys | Named routes (selection/list/export) | Custom asset references | UI markers |
|---|---:|---|---|---|---|
| `order/templates/order/list.html` | 259 | `q` | `order:order.list`, `order:order.list.datatable`, `order:expert_list_api` | `css/local/trade-payment-filters.css`, `js/local/trade-payment-calendar.js`, `js/local/trade-payment-filters.js`, `js/local/trade-order-export.js` | date/calendar marker, translation marker, extraData marker, Excel/export, AJAX DataTable, DataTable API, custom request |
| `order/templates/order/packing_list.html` | 111 | `q` | `micmod_base:quotations.list`, `order:packing.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export |
| `order/templates/order/gio_list.html` | 119 | `q` | `micmod_base:quotations.list`, `order:gio.list`, `order:order.list`, `order:gio.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export |
| `order/templates/order/packing/quick_packing_create.html` | 7568 | `warehouse_destination` | `order:packing.list`, `order:quick_packing.datatable` | `js/local/quick_packing_date_calendar.js` | date/calendar marker, translation marker, Excel/export, custom request, DataTable API, AJAX DataTable |
| `order/templates/order/packing/quick_packing_update.html` | 867 | `packing_id`, `name_change_log`, `draft`, `next`, `back`, `q` | `order:quick_packing.datatable` | — | date/calendar marker, Select2 marker, translation marker, AJAX DataTable, Excel/export, extraData marker, custom request |
| `order/templates/order/gio/quick_gio_create.html` | 2 | — | — | — | — |
| `order/templates/order/gio/quick_gio_update.html` | 1182 | `gio_id`, `name_change_log`, `gio_saved`, `gio_reviewed`, `gio_review_group`, `gio_manual_saved`, `gio_manual_group`, `gio_send_notice`, `gio_send_group`, `q` | `order:quick_gio.datatable` | — | date/calendar marker, Select2 marker, DataTable API, AJAX DataTable, custom request, extraData marker |
| `order/templates/order/packing/transport_schedule.html` | 478 | `q`, `method`, `status`, `date_from`, `date_to` | `order:packing.list` | — | GET form, date/calendar marker |
| `order/templates/order/payment_list.html` | 115 | `q` | `order:order.payment.list`, `order:order.payment.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export |
| `order/templates/order/payment_item_list.html` | 100 | `q` | `order:order.payment.list`, `order:order.payment_item.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `order/templates/order/acnt_list.html` | 112 | `q` | `order:order.payment.list`, `order:acnt.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `order/templates/order/wh_packing_list.html` | 208 | — | `order:packing.list` | `js/extra/formset.js` | date/calendar marker, Select2 marker, custom request |
| `factor/templates/factor/partial/list_datatable.html` | 324 | `q` | `factor:factor.list`, `factor:factor.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker, DataTable API, custom request |
| `micmod_base/templates/micmod-base/quotation/list_datatable.html` | 256 | `q` | `micmod_base:quotations.list`, `micmod_base:sale_user_report`, `micmod_base:quotation.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker, custom request |
| `micmod_base/templates/micmod-base/quotation/form_pending_list2.html` | 382 | — | `micmod_base:inquiry_report` | `js/extra/quotation_inquiry.js`, `js/extra/formset.js` | date/calendar marker, Select2 marker, custom request |
| `micmod_base/templates/micmod-base/quotation/pending_list.html` | 121 | — | `micmod_base:quotations.list` | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `micmod_base/templates/micmod-base/quotation/sales_history_list_datatable.html` | 174 | `q` | `micmod_base:quotationitem.list.sales.history`, `micmod_base:quotations.list`, `micmod_base:sale_user_report`, `micmod_base:quotationitem.sales.history.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker, custom request |

Read failures:
- order/templates/order/bazar_list.html: UNKNOWN: Error code: UNKNOWN; Error: ReadTimeout: 


## Phase 0 — Supplement C2: template source census — products, inquiries, inventory, payments
Same marker methodology and caveats as C1. 16/16 selected templates read.

| Template | Source lines | Literal controls/query keys | Named routes (selection/list/export) | Custom asset references | UI markers |
|---|---:|---|---|---|---|
| `order/templates/order/bazar_list.html` | 153 | `q` | `order:order.list`, `order:bazar.order.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `extra_data/templates/extra_data/sku_list.html` | 341 | `part_number_`, `sales_group_`, `purchase_group_`, `package_`, `kala`, `sea`, `air`, `express`, `pk_values`, `q` | `extra_data:sku.list`, `extra_data:sku.create`, `extra_data:update_from_sepidar`, `inquiry:sku.list.datatable` | — | date/calendar marker, extraData marker, custom request, AJAX DataTable, Excel/export |
| `extra_data/templates/extra_data/customer_list.html` | 167 | `contract-financial_type`, `contract-currency`, `contract-delay`, `contract-validity`, `contract-currency_min`, `contract-currency_max`, `contract-delay_percent`, `contract-delay_days`, `q` | `extra_data:sku.list`, `extra_data:customer.create`, `extra_data:customer_document.create`, `extra_data:customer.datatable` | — | date/calendar marker, extraData marker, DataTable API, AJAX DataTable, Excel/export |
| `extra_data/templates/extra_data/hs_list.html` | 102 | `q` | `extra_data:sku.list`, `extra_data:hs.create`, `extra_data:hs.datatable` | — | date/calendar marker, extraData marker, AJAX DataTable, Excel/export |
| `extra_data/templates/extra_data/purchase_group_list.html` | 99 | `q` | `extra_data:sku.list`, `extra_data:purchase_group.datatable` | — | date/calendar marker, extraData marker, AJAX DataTable, Excel/export |
| `extra_data/templates/extra_data/item_package_list_or_create.html` | 103 | `base_group`, `title` | `extra_data:item_package_list_or_create.view`, `extra_data:item_package.datatable` | `css/modal.css` | date/calendar marker, Select2 marker, extraData marker, AJAX DataTable, Excel/export |
| `extra_data/templates/extra_data/item_weight_list_or_create.html` | 232 | `next`, `sku`, `item` | `extra_data:item_weight.list`, `inquiry:inquiry_result.list.datatable`, `extra_data:item_weight.list.datatable` | `css/modal.css` | Select2 marker, extraData marker, custom request, AJAX DataTable, Excel/export |
| `inquiry/templates/inquiry/inquiry_result_list_or_create.html` | 495 | `obj_pk`, `sku`, `submit` | `inquiry:inquiry_result.list.datatable` | `css/modal.css` | date/calendar marker, Select2 marker, translation marker, custom request, AJAX DataTable, Excel/export, extraData marker |
| `inquiry/templates/inquiry/price_inquiry_file_list.html` | 97 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `inquiry/templates/inquiry/supplier_list_or_create.html` | 205 | `base_group`, `options`, `title` | `inquiry:supplier.datatable` | `css/modal.css` | date/calendar marker, Select2 marker, AJAX DataTable, Excel/export, extraData marker, custom request |
| `inquiry/templates/inquiry/partial/inquiry_result_sales_list.html` | 89 | — | `inquiry:ajax_inquiry_result_sale_list` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `inquiry/templates/inquiry/currency_amount.html` | 156 | `obj_pk` | `inquiry:currency_history`, `inquiry:currency_amount.datatable` | `css/modal.css`, `js/base_define.js` | date/calendar marker, Select2 marker, translation marker, AJAX DataTable, Excel/export |
| `inquiry/templates/inquiry/currency_history.html` | 233 | `mode` | — | `css/currency_history.css`, `js/custom/currency_history_calendar.js`, `js/custom/currency_history_table.js`, `js/custom/currency_history.js` | date/calendar marker, translation marker, GET form |
| `inventory/templates/inventory/receipt_list.html` | 94 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `inventory/templates/inventory/receipt_detail_list.html` | 95 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `payment/templates/payment/payment_local_list.html` | 110 | `q` | `payment:local.payment.list`, `payment:local.payment.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |

All selected template reads succeeded.


## Phase 0 — Supplement C3: template source census — accounting, PCBA, DW, Sepidar, scheduling
Same marker methodology and caveats as C1. 16/16 selected templates read.

| Template | Source lines | Literal controls/query keys | Named routes (selection/list/export) | Custom asset references | UI markers |
|---|---:|---|---|---|---|
| `payment/templates/payment/generic_payment_list.html` | 100 | `q` | `order:order.payment.list`, `payment:generic.payment.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `payment/templates/payment/credit_card.html` | 128 | `obj_pk`, `sku` | `payment:credit_card.datatable` | `css/modal.css`, `js/base_define.js` | date/calendar marker, Select2 marker, translation marker, AJAX DataTable, Excel/export, extraData marker |
| `micmod_base/templates/micmod-base/customer_request/list_datatable.html` | 117 | `q` | `micmod_base:quotations.list`, `micmod_base:sale_user_report`, `micmod_base:customer_request.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `micmod_base/templates/micmod-base/currency_exchange_list_or_create.html` | 136 | `sku` | `micmod_base:currency_exchange.list.datatable` | `css/modal.css` | Select2 marker, AJAX DataTable, Excel/export, extraData marker |
| `pcba/templates/pcba/partial/list_datatable.html` | 109 | `q` | `pcba:contracts.list`, `pcba:contract.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `pcba/templates/pcba/partial/customer_list_datatable.html` | 96 | `q` | `pcba:customer.item.receipt.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `pcba/templates/pcba/partial/project_item_list_datatable.html` | 96 | `q` | `pcba:customer.item.receipt.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `pcba/templates/pcba/project_item_list.html` | 82 | — | `pcba:project.item.list` | — | Select2 marker, date/calendar marker |
| `pcba/templates/pcba/partial/item_customer_receipt_list.html` | 93 | `name_change_log` | — | — | date/calendar marker |
| `dw/templates/dw/order_list.html` | 134 | — | `dw:order_list.datatable` | `js/extra/quotation.js` | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `dw/templates/dw/cargo_list.html` | 181 | `q` | `dw:cargo.list`, `dw:cargo_list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `sepidar/templates/sepidar/sales_history.html` | 1821 | `customer_code`, `item_code`, `part`, `g_p`, `fisicalyearref`, `doc_type`, `all_dates` | — | — | date/calendar marker, GET form, DataTable API, Excel/export, custom request |
| `sepidar/templates/sepidar/buy_history.html` | 155 | `creator_code`, `item_code`, `part`, `g_p`, `doc_type` | — | `js/pages/datatables.init.js` | date/calendar marker, GET form, translation marker, DataTable API |
| `sepidar/templates/sepidar/suppliers_accounting.html` | 101 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `workflow/templates/workflow/scheduling/index.html` | 18 | `workflow` | — | — | GET form |
| `dashboards/templates/dashboards/bi_report.html` | 47 | — | — | — | date/calendar marker |

All selected template reads succeeded.


## Phase 0 — Supplement C4: template source census — administration and auxiliary lists
Same marker methodology and caveats as C1. 17/17 selected templates read.

| Template | Source lines | Literal controls/query keys | Named routes (selection/list/export) | Custom asset references | UI markers |
|---|---:|---|---|---|---|
| `IMEI/templates/IMEI/IMEI_list.html` | 101 | — | `IMEI:imei_list_reg.view` | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `IMEI/templates/IMEI/IMEI_intsw_list.html` | 99 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `IMEI/templates/IMEI/IMEI_sale_list.html` | 103 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `IMEI/templates/IMEI/IMEI_err_list.html` | 97 | — | — | `js/pages/datatables.init.js` | date/calendar marker, translation marker |
| `IMEI/templates/IMEI/imei_all_list.html` | 154 | `q` | `IMEI:imei_all_list`, `IMEI:test_ajax_datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `IMEI/templates/IMEI/IMEI_list_reg.html` | 190 | — | `IMEI:imei_reg_datatable.view` | `js/extra/formset.js` | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `transportation/templates/trade_transportation_method.html` | 113 | `base_group`, `title` | `transportation:trade_transportation_method.list.datatable` | `css/modal.css`, `js/comment.js` | date/calendar marker, Select2 marker, AJAX DataTable, Excel/export, extraData marker |
| `transportation/templates/trade_transportation_calender.html` | 118 | `title` | `transportation:transportation_calender.list.datatable` | `css/modal.css`, `js/comment.js` | date/calendar marker, Select2 marker, AJAX DataTable, Excel/export, extraData marker |
| `tlg/templates/tlg/message_list.html` | 96 | `q` | `tlg:receiver.list`, `tlg:message.list.datatable` | `js/image_gallery_slider.js` | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `tlg/templates/tlg/receiver_list.html` | 98 | `q` | `tlg:receiver.list`, `IMEI:imei_all_list`, `tlg:receiver.list.datatable` | — | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `accounts/templates/permissions.html` | 91 | `q` | `accounts:permissions.datatable` | `css/modal.css` | date/calendar marker, AJAX DataTable, Excel/export, extraData marker |
| `comments/templates/list.html` | 104 | `q` | `comments:comment.list`, `extra_data:hs.create`, `comments:comment.list.datatable` | — | date/calendar marker, extraData marker, AJAX DataTable, Excel/export |
| `guides/templates/guides/view.html` | 159 | `obj_pk`, `type` | `guides:guides.datatable` | `css/modal.css`, `js/base_define.js` | date/calendar marker, Select2 marker, translation marker, AJAX DataTable, Excel/export, extraData marker |
| `micmod_base/templates/micmod-base/quotation/partial/form_pending_filter.html` | 271 | — | — | — | GET form |
| `micmod_base/templates/micmod-base/quotation/partial/inquiry_report_filter.html` | 49 | — | — | — | — |
| `micmod_base/templates/micmod-base/quotation/partial/sale_user_report.html` | 99 | — | — | — | — |
| `_templates/pages/dashboards/index.html` | 283 | `days`, `user_id` | — | — | GET form |

All selected template reads succeeded.


## Phase 0 — Supplement D: server-side source index
Automated static extraction from 16/16 source modules at pinned base. Class/function and literal request keys, template strings and mode comparisons below are navigation aids, not an authorization guarantee. Nonliteral keys, inherited methods, helper predicates and mutations inside mixed views are not proven by this index. Do not copy all request keys into a read-only registry. Line is declaration line. 

| Source / declaration | Query/context hooks | Literal request keys | Literal mode comparisons | Template strings |
|---|---|---|---|---|
| `order/views.py:659` OrderListView | get_context_data | — | — | `order/list.html` |
| `order/views.py:672` OrderDataTableListView | get_initial_queryset | `POST:q`, `POST:filter_value`, `POST:filter_type`, `POST:filter_stage`, `POST:payment_filter`, `POST:payment_start`, `POST:payment_end` | `all`, `active`, `dependent`, `need_sale_admin_confirmation`, `bazar_user`, `not_complete`, `is_wh`, `is_trade`, `quantity_difference`, `has_delay`, `has_error`, `pcb_item`, `back`, `is_sample`, `is_force_order`, `cancel_request`, `cancel`, `cancel_denied`, `gio_complete`, `gio_incomplete`, `payment_complete`, `payment_incomplete`, `packing_complete`, `packing_incomplete`, `has_customer_prepaid`, `duplicated_codes`, `commitment_date_difference`, `my_orders`, `specific_expert` | `sku_list_detail.html` |
| `order/views.py:1504` BazarOrderForBuyFactorDataTableListView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `order/views.py:1547` BazarOrderDataTableListView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `order/views.py:1643` NewBazarOrderDataTableListView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `order/views.py:1687` TradeOrderDataTableListView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `order/views.py:1759` BazarOrderListView | — | — | — | `order/bazar_list.html` |
| `order/views.py:1863` packing_list_form | get_context_data | `POST:packing`, `GET:pk` | — | `order/packing_item_form.html` |
| `order/views.py:1942` PackingListView | — | — | — | `order/packing_list.html` |
| `order/views.py:1951` PackingDataTableListView | — | — | — | `sku_list_detail.html` |
| `order/views.py:2130` GIOListView | — | — | — | `order/gio_list.html` |
| `order/views.py:2143` GIODataTableListView | get_initial_queryset | `POST:q` | `all`, `need_sku_approval` | `sku_list_detail.html` |
| `order/views.py:2384` PaymentListView | — | — | — | `order/payment_list.html` |
| `order/views.py:2397` PaymentDataTableListView | — | — | — | `order_payment_list_detail.html` |
| `order/views.py:2455` PaymentItemListView | — | — | — | `order/payment_item_list.html` |
| `order/views.py:2468` PaymentItemDataTableListView | get_initial_queryset | `POST:q` | — | `sku_list_detail.html` |
| `order/views.py:3480` ACNTListView | — | — | — | `order/acnt_list.html` |
| `order/views.py:3493` ACNTDataTableListView | — | — | — | `sku_list_detail.html` |
| `order/views.py:3828` QuickGIOView | get_context_data | — | — | `order/gio/quick_gio_update.html` |
| `order/views.py:3983` QuickGIODataTableListView | get_initial_queryset | — | — | — |
| `order/views.py:4048` QuickPackingView | — | `POST:warehouse_destination`, `POST:form-TOTAL_FORMS`, `POST:workflow_action`, `POST:workflow_user_id`, `GET:audit_scope`, `GET:audit_item_id`, `GET:export_excel`, `GET:volume_preview`, `GET:quantity`, `GET:size`, `GET:carton_quantity`, `GET:order_id`, `GET:packing_autocomplete`, `GET:q` | — | `order/packing/quick_packing_create.html` |
| `order/views.py:5370` QuickPackingDataTableListView | dispatch, get_initial_queryset | — | — | `sku_list_detail.html` |
| `order/views.py:6252` expert_list_api | — | — | — | — |
| `order/views.py:6262` my_orders | — | — | — | — |
| `factor/views.py:460` search_factor_view | — | `GET:q`, `GET:search_by` | — | — |
| `factor/views.py:579` FactorsList | — | `GET:q` | — | `factor/partial/list_datatable.html` |
| `factor/views.py:592` FactorListDatatable | get_initial_queryset | `POST:q` | `all`, `include_bazar`, `include_trade`, `all_wh`, `today`, `not_delivered_items`, `without_accounting_confirm`, `not_delivered` | `sku_list_detail.html` |
| `factor/views.py:1077` DeliveryList | get_context_data | — | — | `factor/delivery.html` |
| `factor/views.py:1100` DeliveryDatatableView | — | — | — | `sku_list_detail.html` |
| `factor/views.py:1202` show_accounting_confirm_factor | — | — | — | — |
| `micmod_base/views.py:150` QuotationsList | — | `GET:q` | — | `micmod-base/quotation/list_datatable.html` |
| `micmod_base/views.py:694` CurrencyExchangeView | get_context_data | — | — | `micmod-base/currency_exchange_list_or_create.html` |
| `micmod_base/views.py:708` CurrencyExchangeDataTableView | get_initial_queryset | `POST:sku` | — | `sku_list_detail.html` |
| `micmod_base/views.py:1217` QuotationListDatatable | get_initial_queryset | — | — | `sku_list_detail.html` |
| `micmod_base/views.py:1378` inquiry_report | — | — | — | — |
| `micmod_base/views.py:1421` sale_user_report | — | `GET:from_time`, `GET:to_time` | — | — |
| `micmod_base/views.py:1541` QuotationsSalesHistoryList | — | `GET:q` | — | `micmod-base/quotation/sales_history_list_datatable.html` |
| `micmod_base/views.py:1553` QuotationSalesHistoryDatatable | get_initial_queryset | `POST:q` | — | `sku_list_detail.html` |
| `micmod_base/views.py:1657` get_customer_accounting_info | — | `GET:party_id` | — | — |
| `micmod_base/views.py:2064` CustomerRequestList | — | `GET:q` | — | `micmod-base/customer_request/list_datatable.html` |
| `micmod_base/views.py:2071` CustomerRequestDatatableView | get_initial_queryset | `POST:q` | — | `sku_list_detail.html` |
| `micmod_base/views.py:2303` get_quotation_sales_history | — | — | — | `sepidar/sales_history_factor_quotation.html` |
| `extra_data/views.py:105` SkuListView | — | — | — | `extra_data/sku_list.html` |
| `extra_data/views.py:243` item_list_json | — | `GET:q` | — | — |
| `extra_data/views.py:286` ItemWeightDataTableView | get_initial_queryset | `POST:sku` | — | `sku_list_detail.html` |
| `extra_data/views.py:342` PurchaseGroupListView | — | — | — | `extra_data/purchase_group_list.html` |
| `extra_data/views.py:351` PurchaseGroupDataTableView | — | — | — | `sku_list_detail.html` |
| `extra_data/views.py:408` HsListView | — | — | — | `extra_data/hs_list.html` |
| `extra_data/views.py:414` HsDataTableView | — | — | — | `sku_list_detail.html` |
| `extra_data/views.py:494` CustomerListView | — | — | — | `extra_data/customer_list.html` |
| `extra_data/views.py:500` CustomerDataTableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `extra_data/views.py:833` ItemPackageDatatableView | — | — | — | `sku_list_detail.html` |
| `extra_data/views.py:873` ItemPackageWeightSearchView | — | `GET:package` | — | — |
| `extra_data/views.py:900` AccountingUserView | get_context_data | — | — | `extra_data/accounting_user.html` |
| `extra_data/views.py:923` AccountingUserDatatableView | — | — | — | `sku_list_detail.html` |
| `extra_data/views.py:995` CustomerGroupUserDatatableView | — | — | — | `sku_list_detail.html` |
| `inquiry/views.py:100` PriceInquiryFileListView | — | — | — | `inquiry/price_inquiry_file_list.html` |
| `inquiry/views.py:186` SkuListDataTableView | get_initial_queryset | `POST:status_array`, `POST:q` | `sales_user`, `not_confirm`, `weight_percentage`, `partnumber_diff` | `inquiry_detail_on_item_list.html` |
| `inquiry/views.py:404` sku_list | — | — | — | — |
| `inquiry/views.py:427` InquiryResultListView | get_context_data | `GET:sku`, `POST:obj_pk`, `GET:pk`, `GET:qi_id`, `POST:submit_for_qi` | — | `inquiry/inquiry_result_list_or_create.html` |
| `inquiry/views.py:607` InquiryResultDataTableView | get_initial_queryset | `POST:sku` | — | `sku_list_detail.html` |
| `inquiry/views.py:1867` SupplierDataTableView | get_initial_queryset | — | — | `inquiry/supplier_list_or_create.html` |
| `inquiry/views.py:1917` AjaxInquiryResultListData | — | `GET:sku` | — | — |
| `inquiry/views.py:1962` get_price_list | — | — | — | — |
| `inquiry/views.py:1977` InquiryResultSaleListView | — | — | — | `inquiry/partial/inquiry_result_sales_list.html` |
| `inquiry/views.py:1982` SalesPriceInqueryLogDataTableView | — | — | — | `inquiry_result_sales_list.html` |
| `inquiry/views.py:2025` trade_all_prices | — | `GET:sku`, `GET:q` | — | — |
| `inquiry/views.py:2061` bazar_all_prices | — | `GET:sku`, `GET:q` | — | — |
| `inquiry/views.py:2098` all_prices | — | `GET:sku`, `GET:q` | — | — |
| `inquiry/views.py:2310` CurrencyAmountList | get_context_data | — | — | `inquiry/currency_amount.html` |
| `inquiry/views.py:2340` CurrencyAmountDatatableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `inquiry/views.py:2402` get_items_by_list | — | `GET:q`, `GET:party_id`, `GET:id_currency_ref`, `GET:price_setting`, `GET:quantity` | — | — |
| `inventory/views.py:53` ReceiptList | — | — | — | `inventory/receipt_list.html` |
| `inventory/views.py:112` ReceiptDetailList | — | — | — | `inventory/receipt_detail_list.html` |
| `inventory/views.py:118` receipt_list_json | — | `GET:q` | — | — |
| `payment/views.py:169` PaymentOrderListView | — | — | — | `payment/payment_local_list.html` |
| `payment/views.py:174` PaymentOrderDatatableView | get_initial_queryset | `POST:q` | `pay` | `sku_list_detail.html` |
| `payment/views.py:323` CreditCardDatatableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `payment/views.py:457` GenericPaymentListView | — | — | — | `payment/generic_payment_list.html` |
| `payment/views.py:469` GenericPaymentDataTableListView | — | — | — | `sku_list_detail.html` |
| `pcba/views.py:23` ContractsList | — | `GET:q` | — | `pcba/partial/list_datatable.html` |
| `pcba/views.py:32` ContractListDatatable | get_initial_queryset | `POST:q` | `all`, `active`, `finish` | `sku_list_detail.html` |
| `pcba/views.py:211` CustomerItemReceiptList | — | `GET:q` | — | `pcba/partial/customer_list_datatable.html` |
| `pcba/views.py:220` CustomerItemReceiptListDatatable | — | — | — | `sku_list_detail.html` |
| `pcba/views.py:252` ProjectItemListView | get_context_data | `GET:pk` | — | `pcba/project_item_list.html`, `pcba/partial/project_item_list_ajax.html` |
| `pcba/views.py:291` ProductionDayActivityList | — | `GET:q` | — | `pcba/partial/production_day_activities_datatable.html` |
| `pcba/views.py:301` ProductionDayActivityListDatatable | get_initial_queryset | `POST:q`, `POST:from_time`, `POST:to_time` | `all`, `delivery` | `sku_list_detail.html` |
| `dw/views.py:36` OrderList | — | — | — | `dw/order_list.html` |
| `dw/views.py:41` OrderListDatatable | get_initial_queryset | — | — | `order_list_detail.html` |
| `dw/views.py:72` CargoList | — | — | — | `dw/cargo_list.html` |
| `dw/views.py:83` CargoListDatatable | get_initial_queryset | `POST:q` | — | `cargo_list_detail.html` |
| `sepidar/views.py:376` SuppliersAccountingList | — | `GET:q` | — | `pages/pages-404.html`, `sepidar/suppliers_accounting.html` |
| `sepidar/views.py:423` SalesHistory | — | `GET:all_dates`, `GET:sh_summary` | — | `sepidar/sales_history.html` |
| `sepidar/views.py:582` BuyHistory | — | — | — | `sepidar/buy_history.html` |
| `sepidar/views.py:613` DeviceList | — | — | — | `sepidar/device_list.html` |
| `sepidar/views.py:618` BaseList | get_initial_queryset | — | — | `sepidar/device_list.html` |
| `IMEI/views.py:63` IMEIListRegView | — | `POST:action`, `POST:id` | — | `IMEI/IMEI_list_reg.html` |
| `IMEI/views.py:114` IMEIListRegShowView | — | — | — | `IMEI/IMEI_list.html` |
| `IMEI/views.py:513` IMEIAllListShowView | — | `GET:q` | — | `IMEI/imei_all_list.html` |
| `IMEI/views.py:563` TestAjaxDatatableView | get_initial_queryset | `POST:q` | — | `imei_all_search_detail.html` |
| `IMEI/views.py:603` ImeiRegDatatableView | get_initial_queryset | — | — | — |
| `transportation/views.py:32` TradeTransportationMethodDataTableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `transportation/views.py:104` TransportationCalenderViewDataTableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `tlg/views.py:73` MessageList | — | — | — | `tlg/message_list.html` |
| `tlg/views.py:78` MessageListDatatableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `tlg/views.py:110` ReceiverListView | — | — | — | `tlg/receiver_list.html` |
| `tlg/views.py:117` ReceiverListDatatableView | get_initial_queryset | `POST:q` | `all`, `no_phone`, `new` | `sku_list_detail.html` |
| `accounts/views.py:68` PermissionDataTableView | get_initial_queryset | — | — | `sku_list_detail.html` |
| `comments/views.py:41` CommentListView | — | — | — | `list.html` |
| `comments/views.py:62` CommentListDatatableView | get_initial_queryset | `POST:q` | `for_sku`, `for_customer`, `sku_customer` | `sku_list_detail.html` |
| `guides/views.py:18` GuidesList | get_context_data | `GET:type` | — | `guides/view.html` |
| `guides/views.py:44` GuidesDatatableView | get_initial_queryset | `POST:type` | `shenasname_farayand` | `sku_list_detail.html` |

All selected source modules read successfully.


## Phase 0 — Supplement E: shared assets, transport and regression inventory
- order/packing_transport_schedule.py:172–312 and order/templates/order/packing/transport_schedule.html: GET q (trim, max 100), method, status default all, date_from/date_to, page. Restricts nondeleted Packing, search/shipment method, visible_schedule_packings(user, queryset), overlap and status checks, Paginator 50. Python row materialization is a performance measurement candidate; preserve overlap of timeline, not a generic exact-date filter. Existing order/test_packing_transport_schedule.py covers overlap/undated rows, authorized documents, workflow milestones and timeline.
- order/templates/order/packing/quick_packing_create.html contains custom JS and asset js/local/quick_packing_date_calendar.js; quick_gio_create.html is a very short wrapper, follow included update template for actual controls. Quick forms may mix selection and mutation; keep only read-only table controls in filter registry.
- assets/js/local/trade-payment-calendar.js: isolated calendar (Jalali/Gregorian), canonical ISO Gregorian, localStorage tradePaymentCalendar. assets/js/local/quick_packing_date_calendar.js: uses ISO date input, localStorage quickPackingDateCalendar and Dason-language. assets/js/custom/currency_history_calendar.js: separate picker, parsing/format, keyboard/accessibility-related controls. All reuse bundled jalaali-js v1.1.0 conversion routines. Do not load multiple pickers onto same inputs; propose common canonical date contract first, UI consolidation in Phase 3 after regression.
- assets/js/local/trade-order-export.js: captures accepted server-side draw, separate from standard DT export buttons. Keep snapshot of applied filter/table state rather than pending edits. Verify current-page/native export scope locally.
- assets/js/custom/currency_history.js: viewport/zoom/pan/period, form state via URLSearchParams, series visibility; assets/js/custom/currency_history_table.js: typed filter/sort, Persian digit normalization and debounce; Node exports for pure function tests. Keep chart and table coordinated; do not replace with generic list.
- assets/js/pages/datatables.init.js: document-ready table initialization; avoid second initializer on migrated pages. Legacy Bootstrap 4.6.2 and multiple DataTables assets coexist; exact loaded versions per layout must be checked in browser, not inferred from filenames.
- Additional confirmed templates: extra_data/templates/extra_data/accounting_user.html and customer_group_user.html (URL sku, inline AjaxDatatableViewUtils, js/base_define.js, Excel; obj_pk mutation not a filter); factor/templates/factor/delivery.html (URL sku, delivery.datatable, js/base_define.js, Excel; preserve guide and modal); pcba/templates/pcba/partial/production_day_activities_datatable.html (q all/delivery/time_filter, Jalali admin JS, DataTable and Excel); _templates/pages/dashboards/sales_work_items.html (server paginator from view, no DataTable marker found).
- Supplement C1–C4: 66 successful template reads (17+16+16+17). C1 bazar template timeout resolved by C2. Supplement D: 16 view modules, 112 declaration candidates indexed. Five additional templates above were opened separately. These are counts of inspected source candidates, not distinct pages or validated filters.
- Exclude auth/account login and password forms, POST mutation fields, static design examples, vendor assets and admin internals from the general filter registry unless a real read-only business list is identified. /apps/ template-demo routes remain candidates only; confirm actual use/menu before including, do not modify demo pages blindly.
- Existing regression sources: order/test_order_list_access.py checks trade/sales filters, superuser union, other roles, payment tool visibility; order/test_order_list_access_orm.py checks payment columns exactly once, partial visibility, calendar. order/test_packing_transport_schedule.py checks authorized row scope and date overlap. Additional candidates verified by tree: order/test_quick_packing_brand_datatable.py, test_quick_packing_document_permissions.py, test_quick_packing_i18n.py, test_quick_packing_dates.py, test_scheduling_portal.py; extra_data/test_customer_contract_filters.py and test_customer_contract_financial_conditions.py; sepidar/test_sales_history_defaults.py, test_sales_history_filtering.py, test_sales_history_financial.py, test_sales_history_summary.py, test_sales_history_ui.py; inquiry/test_currency_history.py and tests_js/test_currency_history_interaction.cjs, test_currency_history_table.cjs; dashboards/test_dashboard_bypass.py. Test source existence is not a pass.

## Phase 0 — Closure assessment and handoff (2026-12-05)
Status: AWAITING TEST. Source-level project inventory expanded substantially and exact order pilot contract recorded. No UI/Backend/DB/migration change. No tests have been executed in a configured Django/DB/browser environment. No claim that every dynamic template include, third-party library runtime version, actual role visibility, every export or embedded selection form has been exhaustively audited. The initial request for exhaustive inventory is therefore not fully verified. For efficient development, propose closing the remaining non-pilot detail audits immediately before each corresponding Phase 6 migration, while keeping Phase 1 strictly opt-in and non-operational. This scope adjustment requires user approval; do not treat it as already approved.

### Local baseline commands (from project root with manage.py; use isolated test DB)
```bash
python manage.py check
python manage.py test order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_forecast_history order.test_packing_transport_schedule
node tools/test_trade_payment_calendar.js
```
Other module regression tests listed above should be run when relevant; record actual output and environment. No new migration required. If local environment lacks Node or DB, document that exact blocker, not a passing result.

### Manual acceptance baseline
1. Order list: compare visible q modes and row counts/PKs for sales, trade, superuser, mac, bazar and unexpected groups; test direct endpoints using same roles, legacy hidden q, creator vs trade expert distinction, stage values, search, pagination, sorting.
2. Payment/forecast: empty, valid and invalid dates, reversed range, missing forecast, combined q + payment + forecast, same-draw summary, dedicated XLSX row count across pages vs ordinary Excel button; no changes to payment or forecast rules.
3. UI baseline: screen at desktop/mobile, RTL/LTR, Select2/calendar opening, navigation back, clear/reset, network errors. Record query count/response latency with identical dataset; no production DB writes.
4. Confirm other module pages at migration: especially Sepidar cross-source/default dates, customer contract same-record Exists, transport overlap, currency history GET/POST access. Security findings require separate authorization for behavioral fixes.

### Phase 1 proposed implementation boundary
Create standalone registry, typed validation, state manager and adapters with pure/unit tests only; no global JS injection, no production template replacement, no database models or migrations, no new dependencies. Pilot opt-in in Phase 2. Schema should distinguish exclusive preset q, independent typed filters, native search/sort/page, draft/applied snapshots and legacy URL mapping. Preserve role-specific visibility, explicit server access checks and existing calendar/export semantics. Start only after user approves Phase 0 gate.

### Implementation log / changelog continuation
- 2026-12-05 v0.2 — supplements B–E added, detailed server contracts, source indices, permission findings, calendar/export dependencies, regression plan and pilot boundary recorded.
- Documentation commits preceding this final update: 81b9cfa5cba584eea66ebe6fecc2729de21d570b, 3416daabe9543043fbef1f5d9c4dadb4dee4cfc4, 82d58f5b365bde06329aa5e5855129460fc9764c, ba878b5fd0beb2fa2ffab0ad4101baaaddec2a70, 8514824a8a240b113704b7374e370c82ef8b8041, c98851beaba92782ec6fb6178a21898f91d57cf8. Use Git history for current head.


## Phase 1 — Unified Filter Core (2026-12-06)
**Status: AWAITING TEST.** User explicitly approved this phase, reported Phase 0 Django baseline tests OK (no raw test log provided), and stated Node.js cannot be installed on their machine. The development workflow uses Django and browser verification without requiring Node.js, npm, React, Vue, new package dependencies or build tools. Existing JS baseline command not executed on user's machine; manual browser verification replaces the local Node requirement. This is not a claim that the historical JS test passed. User accepted continuing with residual audit before each page migration.

### Files and behavior
| File | Purpose |
|---|---|
| core/unified_filters.py | Immutable field/page definitions, explicit registry, authenticated page/field allowlists, typed validation, range check helper, canonical/legacy parameter adapter, optional trusted Q-only filtering of a caller-supplied scoped queryset |
| core/test_unified_filters.py | Eleven independent unittest methods runnable via Django test runner; invalid inputs, permission, scope composition, registry isolation, QueryDict/array encoding, range and bounds |
| assets/js/local/unified-filter-core.js | Standalone state and URL/DataTables adapters (explicit mount/attach only) |
| assets/js/local/unified-filter-ui.js | Opt-in base controls, labels, active chips, draft marker, Apply, clear draft, discard, field error display and teardown |
| assets/css/local/unified-filters.css | Scoped component styles, logical CSS properties, theme tokens, responsive base layout |
| core/templates/core/partial/unified_filters.html | Empty translated mount host, never included by any active page |
| tools/test_unified_filters_browser.html | Offline local browser demonstration and eight automated browser test groups, including a simulated DataTables API and DOM/XSS-safe text rendering |
| docs/UNIFIED_FILTER_SYSTEM.md | Phase log, test status, contracts and migration gate |

### Contract v1 and integration boundary
- Schema is {page, version: 1, preset, fields}; fields carry key, kind, label, choices, maxLength and maxValues. Server builds schema per request from authenticated and authorized page/field policies. Never trust a client-supplied schema, permission, ORM path or predicate. For role-dependent choices (e.g. order q), the pilot must derive an explicit role-aware choice allowlist from reviewed server policies, not blindly expose every historical q. No order registry is activated in Phase 1.
- Supported scalar kinds: text, integer, decimal, boolean (literal true/false strings), date (strict Gregorian YYYY-MM-DD), choice and multichoice (bounded repeated strings). Blank is absence; zero and false are real values. Python converts to int, Decimal, bool, date and tuples. Decimal/ID values remain strings in JS, not JS Number. Bounds and cross-field checks are server-authoritative; ISO date syntax on both sides. Jalali display/conversion and smart ranges remain Phase 3, with existing calendar code untouched.
- Canonical namespaced GET/POST keys uf.<field>, repeated values for multichoice, jQuery bracket-array alias accepted only for multichoice; ambiguous mixed encodings and duplicate scalars rejected. Explicit legacy mapping (e.g. mode -> q) reads only mapped parameters; frontend refuses active values without a mapping, retains unrelated URL/native table keys. No generic arbitrary request-to-ORM mapping. Unknown/forbidden values fail validation; future owning endpoint must convert FilterAccessError to 403 and FilterValidationError to 400 with a structured error response, never return an unfiltered queryset on error. No new endpoint in this phase.
- Registry is explicit and instance-local; page/field access policy must be checked on every request. PageSpec.apply_predicates accepts only trusted nonempty Django Q predicates ANDed onto the existing scoped queryset supplied by caller; it does not replace existing scoping or enforce row authorization by itself. Complex same-related-row rules, existing order payment/forecast/business helpers should stay in dedicated adapters, not be translated blindly into generic Q predicates.
- Browser state has applied/draft snapshots, dirty flag, apply/discard/clearDraft, restore, removeApplied and unsubscribe. Draft edits never request data. Apply commits only structurally valid values; chip removal commits only that chip, not unrelated pending edits. Server validation and request failure/retry handling must be integrated with pilot (Phase 2/3). Applied here means requested/committed filter state, not server-confirmed draw; preserve accepted-draw export semantics in pilot. No persistence yet.
- URL adapter read/write is pure, caller controls history updates. DataTables attach adds one table-local preXhr handler, rejects duplicate attachment, injects only explicitly mapped applied values, preserves draw/start/length/search/order/columns, refresh resets page, destroy detaches only its handler. On integration remove competing writers of owned keys; ensure DataTables version, request serialization and default q/legacy missing-value semantics on actual table. Do not initialize or destroy native table; native sort/search/page and existing export stay untouched.
- Base UI is intentionally a scoped inline expandable component, not the finished pilot drawer. Mount requires empty host and onApply callback. UI options accept translated labels and choice/error labels; base template uses Django gettext. Full FA/EN catalogs, final drawer/focus, Select2/calendar, count from server, quick presets, advanced builder, saved filters, persistence, async race/failure behavior are deferred to their original phases. No new global scripts, URL, model, migration, production view/template edit or package dependency.
- Example use in future opt-in page (not active code): build PageSpec from current user policies, pass schema safely via Django json_script; create state, createParameterAdapter(schema, explicitLegacyMap), attachDataTables(existingTable,state,adapter,jQuery), mount(emptyHost,state,{onApply:()=>handle.refresh()}); keep first request initialization, defaults, permission checks, old q and filters, CSRF, same-draw summaries/export in the pilot integration. Destroy on teardown. Browser test fixture uses sample schema, not actual order logic.

### Test results and instructions
- Phase 0 Django tests: OK per user report; historical node test not executed, user environment lacks Node.js.
- Standalone browser core: initial ten assertions passed before mapping hardening. Re-fetched and executed the exact final JS core from commit 71b31c4e48b9d65bd2b15d34dc0e5274bab6ebaa: 10 test groups passed, 0 failed in isolated JavaScript runtime. Coverage: draft/apply isolation, false/zero, invalid atomicity, leap dates, decimal precision and defensive copies, chip removal, unknown fields, URL roundtrip, multichoice array alias/duplicate scalar/mixed encoding, unmapped active input and reserved mapping guard, DataTables native keys and attach/reload/detach. URLSearchParams and DataTables were simulated; no browser DOM or live plugin tested. The offline fixture still needs local browser execution.
- New Django tests NOT RUN here: execution environment has no Django and direct repository access from container fails DNS; GitHub connector read/write is available. Tests are committed for user's configured local Django runner.
- Offline browser test page NOT RUN here. It contains eight grouped checks; DataTables is stubbed for contract tests, not actual plugin. Open tools/test_unified_filters_browser.html from checked-out branch in Chrome/Edge/Firefox by double click (or File > Open). Expected 8 passed, 0 failed; report actual result, not expected result. No server, npm or Node installation required.
- Local commands (directory containing manage.py):
```bash
python manage.py check
python manage.py test core.test_unified_filters
```
- Repeat relevant existing Django baseline if desired; no model/migration changes. Manual fixture: open, edit without request, apply, remove one chip with another pending, clear and Apply, discard, check invalid date/integer, toggle RTL/LTR, narrow window, keyboard access, no console error. The preview is sample request data; no production request.
- Performance: no measured query counts or page timing (not activated); module imports/standalone logic add no runtime page requests until explicitly wired. Measure actual order page in Phase 2 before/after. No claim of browser regression pass.
- Phase 1 acceptance gate: local Django suite and offline browser check results, confirm no operational files changed, then explicit approval for Phase 2. Phase 2 connects order list only; do not activate other modules. Residual audit, role-specific q authorization, exact stage values and legacy default semantics, request/error/draw and export checks remain as documented.

### Implementation log / changelog v0.3
- 67ff391bd9a73352adb2793a44f434836be3f391: typed backend registry and tests.
- f287454cef7231d215f44ef10878ac829ddbf639: frontend state and opt-in URL/DataTables adapters; jQuery array support.
- cee27289f6e85cfe280c550887b6ab2d1988635d: scoped base UI, CSS, optional template and offline browser verification.
- 71b31c4e48b9d65bd2b15d34dc0e5274bab6ebaa: stricter mapping/alias safety and phase documentation. Follow-up documentation records the final isolated JS checks; use branch history for the latest SHA.
- Phase 0 closure assessment above is historical (2026-12-05); current status and decisions are in this section and the top-level status/roadmap. No main changes or merge.


## Phase 2 — Order List pilot (2026-12-06)
**Status: AWAITING TEST.** User confirmed Phase 1 backend tests all OK and offline browser 8 passed, 0 failed (stub DataTables) and explicitly approved continuing original roadmap. No Node/npm dependency. Database models/saved filters remain Phase 4.

### Implementation and scope
- Order list only: /order/list/, existing /order/list/datatable/ and /order/list/trade-excel/ endpoints. Existing order table initialization, native global/column search, pagination, sorting, length menu, row detail, standard export buttons, trade export panel and My Orders widget retained. No route changes.
- order/unified_order_filters.py: PageSpec/registry/legacy ParameterAdapter; schema exposed through json_script; quick q options use existing visible_order_filters; legacy q allowlist contains existing hidden/deep-link modes to preserve previous results in existing row scope. Distinguish q=my_orders (created by me) and filter_type=my_orders (assigned to me). Existing server role scope and q predicates are unchanged. Stage typo in old UI verified against order/scheduling_rules.py final_trade_approval; corrected option value to actual "تایید نهایی بازرگانی", retain old literal as accepted legacy value (old link semantics unchanged).
- order/views.py: attach schema to list context; new UI marks payload uf_order_version=1. Validate new payload before existing business logic (strict date/ID/choice/range/dependency, reject payment for nontrade/nonsuperuser and forecast for bazar UI). On invalid marked payload use scoped empty queryset and filter_errors in draw response; dedicated Excel rejects with 400. Existing non-marked clients preserve previous behavior; this is not a global authorization remediation. No new queryset predicates for valid payloads, and no new DB model.
- order/templates/order/list.html: remove competing old filter event handlers, include new partial, one DataTable initialization. New drawer groups status, expert/stage, forecast dates and existing payment mode/calendar controls. Single Apply; quick q changes just q; grouped chips remove only group; clear/reset/discard distinct; active group count and server recordsFiltered count; responsive side drawer, logical direction, focus return/keyboard trap, legacy q deep links, URL replacement after accepted draw. URL restores valid filter keys only, no persistent saved state yet. Invalid links show notice; preserve valid q when possible. Native table search/sort/length not persisted yet (future original phase). The old summary and export remain.
- assets/js/local/unified-filter-core.js: atomic commitFields for quick presets/grouped chip removal preserving other drafts. assets/js/local/unified-order-filters.js: schema-driven state, adapter owns legacy request keys, dependent controls, lazy existing expert API (cached in page; safe text options), role-aware controls, filter count, same draw response/error handling and retry. Existing DataTable initializes once; no preXhr competing writer. Nontrade uses same POST/CSRF/draw contract as existing trade; both send one reload on Apply and reset page. On network failure, applied selection/draft retained, show retry; table is empty on failed draw as existing trade behavior. URL does not claim unaccepted draw.
- assets/js/local/trade-payment-filters.js: optional bridge for new state; existing standalone mode preserved; when bridge active legacy payment button handlers disabled, existing dual calendar and summary renderer reused. Keep accepted payload snapshot for trade export, reject stale/error/invalid draw. Payment popup moved into drawer to participate in focus management; no second calendar. No changes to payment computation, forecast service or XLSX generation.
- assets/css/local/unified-order-filters.css: page-scoped responsive toolbar/drawer/chips, theme tokens; no global layout modifications. New UI FA/EN via local labels and Dason language event; forecast labels retain data-key. Existing summary/calendar strings retain prior translations (some Persian); complete shared date controls and translation refinement remain Phase 3.
- No new global dependencies, URLs, migrations, data writes, main changes or merge.

### Regression / test gate
- New order/test_unified_order_filters.py: six methods (role schema, legacy q, combined filters, invalid/dependent fields, forbidden fields, version/auth, template visibility).
- Extended order/test_trade_payment_filters.py with three ORM regression methods comparing marked/legacy PK sets and payment totals, invalid request fail closed and unauthorized financial fields. Existing tests retained.
- Browser fixture tools/test_unified_filters_browser.html extended with grouped commit and dependency checks; expected 10 passed, 0 failed, DataTables still stubbed.
- Run from directory containing manage.py:
```bash
python manage.py check
python manage.py test core.test_unified_filters order.test_unified_order_filters order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_forecast_history
```
- No Django runtime available in assistant environment; new ORM/Django tests NOT RUN here. Actual browser/portal integration not verified here. User's Phase 1 results are not Phase 2 results.
- Open offline fixture in browser (no Node), then actual /order/list/ for sales, trade, superuser, mac and bazar. Compare pre/post PKs/counts under each visible q and legacy q link. Verify q=my_orders vs assigned_to_me, expert selection/stage, forecast/missing, combined payment dates, role restrictions, stale request/failure/retry, reset to original default, pagination reset, native search/sort/page size, row detail, existing My Orders refresh, summary and Excel row counts from same accepted full draw. Use Network: one DataTable POST on Apply (expert lookup and My Orders separate); no table request during draft; inspect payload marker and old keys; verify CSRF. Check both RTL/LTR, keyboard Escape, calendar popup and mobile. Compare actual query count/timing on same dataset before/after; not measured here.
- Phase 2 must pass new/local regression and manual live table testing before approval for Phase 3. No implementation of saved filters/models or other modules.

### Implementation log / changelog v0.4
- 14ab8ffd55649e52603aa7e9e9ee0635fcd69d22: pilot server contract and validation.
- dd9f9f0f3b135686a7e25e31064a382119c37f97: drawer template/styles and shared subset state, optional payment bridge.
- ad6f63beb85009eea4dd3175b4790a6f142c80e8: live order list controller and integration.
- 48749b4ebfd305ddbb68bd9241312d476d7c4830: pilot hardening, nine Django regression methods, expanded offline test fixture, and phase documentation.

### Phase 2 execution verification
- Re-fetched exact committed JS sources and HTML fixture at 48749b4ebfd305ddbb68bd9241312d476d7c4830. Executed 10 isolated groups successfully (0 failed): quick q subset, grouped chip, invalid subset atomicity, required/positive 64-bit expert ID, dependent stage, required payment dates, reversed ranges, valid combined conditions, legacy adapter native parameter/marker preservation, and fixture script parse/10 groups. These are logic/syntax checks, not 10 browser/DOM tests. Parsed trade-payment script successfully. No real DataTables, database or HTTP requests were exercised.
- Environment verification: Python Django import fails (ModuleNotFoundError); git ls-remote directly from container fails DNS for github.com. GitHub connector can read/write the repository. No local Django/ORM test execution possible here, and actual portal/browser UI not tested. No timing/query measurement claimed.
- Phase 2 acceptance remains AWAITING TEST. User should run the documented Django commands and offline fixture (expected 10/0), then test actual order list, including all pre-existing capabilities. Explicit approval needed for Phase 3.


## Phase 2 — Inline UX revision (2026-12-06)
User rejected the prior appearance and side drawer; requested a fresh user-friendly filter interface at the top of the page. This supersedes the earlier drawer decision for the pilot and intended reusable visual pattern (subject to approval). Stay in Phase 2. No change to business logic, access policies, registry, request keys, model/migration, other pages or main.

- Replace fixed side drawer, backdrop, body scroll lock and focus trap with non-modal inline disclosure in normal page flow, above the table; keyboard Tab follows document order, Escape within panel collapses and returns focus. No auto-close on outside click. Collapsed by default to maximize table space; Apply collapses, unsaved edits survive manual collapse/reopen. Pending indicator stays in toolbar. Quick q only visible when collapsed; full q draft control shown in expanded panel to avoid duplicate status selectors. Quick selection still applies only q.
- New compact header, separate applied row (removable group chips, count and clear), responsive auto-fit grid, grouped fields, neutral surface/theme variables, clear action hierarchy, normal wrapping on narrow screens. New labels in Persian/English; retain existing forecast translation hooks and role visibility.
- Replace legacy payment button strip with one select and reveal only required date inputs; new pilot-only template unified_order_payment_controls.html. Calendar retains same field IDs, date conversion and preferences, mounted once on body; preserve CSRF token within tradePaymentPanel for existing AJAX transport. Legacy standalone payment partial untouched. Existing summary/Excel code untouched. Group chips and Draft/Applied logic unchanged. Existing calendar's internal Persian labels remain until Phase 3.
- Added one Django template regression method checking inline region/no overlay, new single payment selector, all payment choices and unique calendar IDs; not executed here. Re-run Phase 2 suite and offline fixture (expected 10/0; stub), then actual local page. Verify compact collapsed/expanded states at desktop/mobile, no body scroll lock, regular tab navigation, Escape/calendar behavior, preserved drafts on collapse, quick preset visibility, payment dropdown modes and date changes, no premature reload, Apply one request, chip removal, sales/trade/admin role visibility, summary and Excel.
- User-facing visual acceptance remains pending; no claim of actual rendering or live table test in this environment. No move to Phase 3 until user accepts the revision.

- Final placement: filter workspace is the first section in the order list content block, above the My Orders widget and payment summary (both retained).
- Re-fetched exact sources at e88f445e995cbfde149d6a21588d69f0c6472a0e: 10/10 isolated source/contract checks passed (script parsing, unique IDs, literal ID references, calendar API IDs, nonmodal layout/no scroll lock, payment dropdown/one apply, CSRF root, DataTables init/native exports, dependency rules, draft isolation). No real browser layout, live plugin, Django or ORM tests performed. Existing offline fixture remains 10 groups, not re-executed in a real browser here. Visual review remains required.
- UX revision commit: e88f445e995cbfde149d6a21588d69f0c6472a0e; follow-up placement and verification recorded in Git history. Prior phase-2 drawer descriptions are historical, not the current layout.


## Phase 2 — Approved UI/UX redesign specification (2026-12-06)

- Approved requirements: [UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md](UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md).
- Status: approved specification implemented in the additional UX revision; Phase 2 remains AWAITING TEST / user acceptance; do not begin Phase 3.
- The approved specification governs the next UI/UX revision, including readability, inline layout, specific-expert selection, compatibility, regression tests and visual acceptance.


## Phase 2 — Modern readable workspace and specific-expert correction (2026-12-06)

Scope: [approved specification](UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md). Only order-list pilot; no changes to business QuerySet, permissions, registry, workflow rules, payment/forecast calculations, XLSX generator, URLs, database, migrations or main.

### Diagnosis
Source audit at ea4a567ad060313177ae3a446904fc86336fa3b8: specific_expert existed as the third option of the nested filterType select. The actual picker and stage were hidden until a change event; API fetch was lazy and feedback was in a shared error box, with no search/loading/no-results state. The whole disclosure was disabled until DataTables init. These are concrete discoverability and availability weaknesses; source alone does not reproduce the user's reported disappearance, and the live portal/API was not accessible to verify an exact runtime cause. No evidence that the registry, legacy predicate or API removed the capability. Existing API returns active users whose base_group is trade (existing group precedence); unchanged.

### Design and behavior decisions
- Clear top-of-page non-modal disclosure. Shared opt-in `uf-workspace` design layer: 18px title, 16px groups, 14px labels/inputs/actions, 44px main controls, 13px chips/hints, 8–24px spacing. Explicit pixel values avoid small portal rem base and Bootstrap small controls. Flat responsive grid without nested bordered cards, restrained accents, dark tokens for both data-layout-mode and data-bs-theme, focus outlines and reduced motion. Order-specific expert/calendar CSS separate. No other module activated.
- Specific expert shortcut always visible when collapsed. Three explicit native radio choices inside panel (all, assigned to me, specific expert); no ambiguous hidden mode select. Open/edit even before table init; table-changing actions wait for ready. Searchable native select via reusable PortalFilterControls (local substring/token search with Persian/Arabic character normalization, safe text, retain selected option while searching, deduplicate IDs). Chosen native controls over Select2 to avoid plugin lifecycle/overlay conflicts and new dependencies. Same filter_type/filter_value/filter_stage wire fields, same validation and queryset.
- Lazy cached existing expert API; load on specific choice or valid restored expert deep link. Inline loading, empty, no matches, failure and retry; search is UI-only, no table request. API response does not overwrite draft; optional stage; dependent keys cleared when switching mode. Retain legacy valid ID if absent in active API results (display ID fallback); do not change legacy row-scope rules. Restore selected value/label after collapse, discard and URL load.
- Existing one Apply, clear/reset/discard, quick subset and grouped chip semantics preserved; same payment bridge, dual-calendar IDs/CSRF, accepted draw/Excel and stale guard. Nontrade now guards null response. No extra DB queries introduced by UI logic; existing API implementation unchanged. First-load deep link may perform one existing expert GET for resolving label.
- Forecast controls translate in the workspace on language change, retaining existing data-key hooks. Anchored payment calendar uses pilot-only larger text/day controls and dark styling; calendar conversion and other pages unchanged. Prior calendar/summary internal Persian strings are not fully translated in this revision.

### Capability comparison (source-level; real portal acceptance pending)
| Previous capability | Revised pilot |
|---|---|
| Role-specific status q + quick | Existing role options and legacy q adapter; same predicates |
| Created by me (q=my_orders) | Explicit label; same creator filter |
| Assigned to me (filter_type=my_orders) | Native radio; same trade_user filter |
| Specific expert and optional stage | Visible shortcut, explicit radio, searchable API options, retry; same IDs and stage keys |
| Forecast status and from/to | Same fields and role conditions |
| Payment modes and dual dates | Same five modes, dependent controls, existing calendar |
| Native search/sort/column filters/page/length/row details | Existing DataTables initialization retained |
| My Orders widget, payment summary, normal/Trade Excel | Existing includes and accepted-draw transport retained |
| Legacy URL and role scope | Same schema/adapter and marked validation; unchanged unmarked requests |
| Apply/clear/discard/quick/chips/error retry | Same shared state; improved presentation and expert feedback |
| FA/EN, RTL/LTR, light/dark | New workspace labels and scoped theme tokens; pre-existing calendar/summary text retained |

### Tests and acceptance
- order/test_unified_order_filters.py: added template test for shortcut/radio/search/optional-stage controls and role rendering.
- order/test_unified_order_experts_orm.py: four tests for existing active-trade API and precedence, old/new PK/number equivalence for expert/stage/forecast and creator vs assignee, marked dedicated Excel and missing expert rejection.
- tools/test_unified_filters_browser.html: shared search regression added (expected 11 groups; existing stub).
- tools/test_unified_order_filters_browser.html + .js: offline DOM fixture derived from pilot templates, uses production JS/core/controls/calendar/payment bridge, bundled jQuery/Bootstrap, simulated expert API and table transport. Main suite exercises panel before init, shortcut/failed API/retry, search/text safety, stage and collapse, combined Apply, quick/discard, chip dependency, dual dates, error/retry, stale draw and language/theme/clear (expected 11 groups). Open directly with no query for main suite; optional query filter_type=specific_expert&filter_value=7&filter_stage=... for deep-link check. No real DataTables server/DB. Verify actual page before approval.
- Local run:
```bash
python manage.py check
python manage.py test core.test_unified_filters order.test_unified_order_filters order.test_unified_order_experts_orm order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_forecast_history
```
- Browser/visual manual: desktop/laptop/mobile, both directions/themes, collapsed/expanded, multiple chips, specific expert with search and stage, dates and popup, API failure and retry, compare actual filtered rows, same accepted draw count/summary/XLSX, one POST per Apply, no new requests during draft, keyboard focus, no clipping. Compare query counts/latency on same fixtures; no performance measurement here.
- Implementation commit 7f1c5f15da0cb8c600773b91616b527a24ff6c56; tests e9b0ccd95ac7b33a55f90cda30525e1d8f8da48a; subsequent hardening/verification in Git history. Do not start Phase 3 without explicit user acceptance.

### Verification of the final modern UX revision
- Commit c63e25b6c5543b790eacc491bb700dc2bb3f5d31: shared picker hardening, localized forecast labels, native select readability, pilot-only calendar theme and documentation.
- Re-fetched exact committed sources at that SHA: 15/15 isolated checks passed (syntax, fixture counts, DOM IDs and calendar contract, inline styling and theme, script order and preserved native table/export, search normalization/selection retention, validation, production controller mount with simulated sales DOM, expert shortcut before table init and API failure/retry, search/text safety, stage and draft preservation + one Apply with legacy payload, quick/discard isolation, group removal, network retry, expert deep-link restoration). These are source-level and simulated DOM/transport checks, NOT real browser tests, live API, real DataTables, database tests, or rendered visual acceptance. The independent browser fixtures have not been executed here.
- Environment check: Chromium/Playwright installed, but git ls-remote directly from container fails to resolve github.com; GitHub connector can inspect/commit, cannot mount repository in that browser runtime. Django unavailable. No claim of ORM, full browser fixture or portal visual pass.
- Expected offline local results: tools/test_unified_filters_browser.html 11 passed / 0 failed; tools/test_unified_order_filters_browser.html 11 passed / 0 failed with no URL query (optional deep-link mode 2 groups). These are expected results, not executed results. Actual real table, permissions, financial summary/export, calendar/theme and visual acceptance remain required.
- Status: Phase 2 AWAITING TEST. Do not mark complete or begin Phase 3 without explicit acceptance. No main modifications or merge.


## Phase 3 — Essential filters (2026-12-06)
- Phase 2 accepted: user reported “all of the test were OK” and requested the next phase; no independent local test log received. Phase 3 started on c395eca49c8752495d04a764e974c59345821aac. No Phase 4 or main changes.
- Introduce role-authorized quick status buttons from existing choices, not new business meanings. Multi-select is enabled for forecast status using a distinct validated repeated wire key forecast_statuses (OR within group, AND with other filters; missing = NULL status). Legacy scalar forecast_status unchanged and mutually exclusive with multi; reject ambiguous inputs. Date existence is separate from forecast status, using estimated_arrive_date IS NULL or NOT NULL; no_date cannot be combined with range. Bazar role denied new fields, existing row scope retained. Marked client only; legacy untouched.
- Shared smart date presets convert to concrete inclusive ISO civil dates in Asia/Tehran. Last N includes today; next N excludes today; current week Saturday–Friday in Jalali mode, Monday–Sunday in Gregorian; current month/year are whole calendar periods, not month-to-date. Relative selections materialize at selection time and are saved as absolute bounds in URL/draw/export. Phase 4 relative saved-view semantics not implemented. Payment presets only for existing date_range mode (do not change unpaid due_until or payment-status meanings). Date presence limited to forecast; payment undated semantics require separate domain decision.
- Reuse existing calendar conversion and one popup for both forecast and payment in the pilot (optional calendar config; standalone legacy unchanged). Direct Jalali month/year selects; native Gregorian date inputs; local preference shared in pilot; FA/EN labels, including calendar navigation. Old summary text remains unchanged. No new dependency.
- State remains shared; draft-only checkbox/search/date changes, quick subset and grouped chip removal. Empty state, loading aria-busy, reentrant draw guard before summary/export; no global Ajax handlers. Real browser and ORM tests pending.

- Added Phase 3 backend template/validation tests and a separate ORM module using real forecast rows (estimated, actual, incomplete with null date, missing, excluded deleted/bazar); verifies OR/AND, date presence, legacy opt-in and full trade export. Browser fixture regenerated from revised pilot template; 4 additional DOM groups and 2 civil-date groups in shared fixture. Non-financial order users receive scoped calendar CSS. 

### Phase 3 final verification and acceptance gate
- 15d0b33bfa4242d0472f216dfce69e62bd18da18: Phase 3 implementation (forecast multichoice/date presence, smart dates, one shared pilot calendar, role quick actions and draw guards).
- 2ed2aa04c243d9f61c0e84e13817f459b3c90933: regressions, role calendar CSS and updated offline fixtures.
- Re-fetched exact code at 2ed2aa04c243d9f61c0e84e13817f459b3c90933. 20/20 isolated logic/source checks passed: syntax, inclusive recent ranges, future ranges, yesterday/year transition, Gregorian leap/nonleap boundaries, whole month/year, calendar week boundaries, Jalali Nowruz and month/year rollover, Tehran midnight, invalid date/preset, conflicting inputs, repeated/array URL encoding, mixed/invalid values, draft and grouped removal, array/native transport, template IDs/calendar contract, marked backend/null predicates, reentrant stale response guard and fixture counts. No actual DOM, live browser, DataTables, API, Django/ORM or rendered acceptance here. These are not the new offline fixture execution results.
- Local command (existing tests retained):
```bash
python manage.py check
python manage.py test core.test_unified_filters order.test_unified_order_filters order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_forecast_history
```
- Open tools/test_unified_filters_browser.html (expected 13/0) and tools/test_unified_order_filters_browser.html without query parameters (expected 15/0). API and table are stubs. Test real portal as sales, trade, superuser and bazar: multi status OR vs single, date presence vs missing forecast, combined conditions and actual row counts, date bounds and selected calendar mode, direct Jalali month/year, exactly one popup, native Gregorian picker (browser-dependent), quick choices scoped by role, preserve uncommitted changes, reset/remove, empty/loading/error/retry, stale draws, summary and full Excel same accepted filters, FA/EN and dark/light. No new Node/npm dependencies. Payment summary's legacy Persian strings remain; calendar localization and workspace labels updated. Performance not benchmarked. No new models or migrations.
- Explicit design decisions: single vs multi is mutually exclusive; UI selection clears the other mode. Forecast group removal clears both statuses, presence, and dates. Date presets store absolute ranges rather than relative policy until saved-view Phase 4. Payment date existence is not added because existing payment-row semantics differ; payment date presets apply only to date_range. No arbitrary multi-status OR across incompatible order q/payment modes. No Phase 4 work yet. Phase 3 AWAITING TEST and explicit approval; no main modifications or merge.


## Phase 4 — Saved filters & personalization (2026-12-07)
Phase 3 accepted: 84 tests OK in 8.185 seconds; user subsequently reported browser tests PASS and explicitly approved next phase. Six pre-existing Django warnings and caught ExtraData/_scheduling_old log messages remain outside scope. Base 82ebdcc81d11f5ecb0a7c29d935562eb31a594b1.
- Private owner/page models in core, migration 0011_saved_filters. Explicit named recipient sharing (read/apply/copy only, owner edits/revokes); no public or role-wide shares. Up to 50 owned views/page and 20 recipients/view, one default per owner/page enforced by DB. Separate last accepted state and recent IDs per user/page. No operational data copied; only validated filter and native table settings. Schema v1; incompatible definitions not applied; owner can delete/rename invalid views. Recipient permissions revalidated on list/load/share/update. No arbitrary ORM expressions; existing order endpoint still authoritative. Saved q limited to current visible presets plus all, legacy direct links unchanged.
- Relative policies resolved server-side using Asia/Tehran and existing jdatetime conversion; absolute ISO bounds retained for compatibility. Recent page state is concrete. API explicit registered page order_list only, CSRF, private no-cache, owner-scoped writes, strict JSON limits, transactional per-owner lock. No other module activation or main merge.

- UI: inline saved-view manager under order filter toolbar, private catalog and shared views, pin quick actions, recent list, create/update from last accepted draw, rename, duplicate, delete confirmation, default/favorite/pin, explicit username sharing/revocation. Bootstrap GET before DataTables initialization (5-second timeout fallback; no localStorage state). Explicit URL filter keys or uf_restore override automatic state; otherwise valid personal default wins over last concrete state. Default loads page 1; last state restores page/size/search/order/column searches. Restore by actual stable column names using DataTables stateLoadCallback or API; reject incompatible column searches/sorts. Native preferences validated against actual role-specific order definitions. A saved view's Apply resets pagination and draws once. User must confirm discard of dirty draft. Relative policy is offered at save when accepted range matches a chosen preset (checkbox may switch to fixed); server recalculates on load. Accepted draws are remembered with 450ms debounce and serialized requests; browser close before request may lose most recent state. No table-query mutation or generic ORM access. No saved API invocation in previous standalone fixture unless explicitly mounted.

- Hardened native restoration: no silent dropped column search/sort if browser columns differ; fallback to original unfiltered page instead of partially applying incompatible startup definition. Validate native columns against actual role-specific order definitions. Clamp a stale restored page to first page on an accepted draw if it no longer exists. Saved manager remembers only accepted snapshots, disables saving during pending/failing draws, and permits fixed vs relative policy. Existing browser fixture tests real order controller with simulated saved manager and native table API; separate saved-manager fixture with mock API. 

- Privacy hardening: new private models and auto-through table excluded from existing dynamic core model-name routes (generic Excel, Select2, delete, forms, comments/payment/changelog lookup); guard related ORM paths for generic Excel/query construction; no reverse public accessor on accounts.User, no default CRUD permissions. This is a narrow protection for the newly added models, not a general remediation of existing generic route security. Test direct legacy bypass attempts and null-byte invalid inputs. Browser history entry marks the portal's own accepted URL; on refresh use last concrete native state only when validated filters match it. Explicit external links or uf_restore bypass automatic restore; default wins on clean entry. Sharing copies and recipient's already-applied personal state are independent of later revocation. No actual order rows are stored in the new tables.


### Phase 4 verification and acceptance gate
- Commits: c61c198c695f0f3c71f3b0d59a139b0160e0f35f (models, migration, API and date policies); 9ba109dab1a174e162f5de85388a26af9c6676c9 (inline manager, native state restoration and role validation); 91868843c8103fb2c0afc01b6088301c906fd472 (backend and offline tests, fallback, page correction); 4dc5e7ee20100dcc0ff039bbdd37c3d1e557ed6d (generic route guard, private reverse relations, refresh precedence); final guard pre-lookup and documentation in subsequent commit.
- Re-fetched exact sources at 4dc5e7ee20100dcc0ff039bbdd37c3d1e557ed6d. 25/25 independent checks passed: JS syntax, native capture/order mapping, page reset, incompatible/duplicate/unnamed columns, length and start, default/link/history priority, one native apply without draw, model/migration source consistency, ownership/transaction/CSRF source contract, role-aware validation, legacy route guard, fixture count/IDs and accepted-draw hook, production saved manager with simulated DOM/API (create fixed or relative, load, pin/favorite/default, share/revoke, pending and debounce, update/duplicate/rename/delete, dirty cancellation, mutation error/retry, bootstrap failure/retry). These checks are not execution of Django, migrations, real DataTables, PostgreSQL, actual Chromium fixtures or a live visual acceptance. Final pre-lookup private label check reviewed separately and added one regression method.
- No Django or jdatetime installed in the assistant runtime; direct checkout unavailable in prior phases. No actual migration applied. New model definitions and migration 0011 reviewed for field and constraint consistency, but run migration checks locally. No new Python or frontend dependency.
- Local sequence (on development DB, verify target DB before running migrate; no automatic production migration):
```bash
git checkout feature/unified-filter-system
git pull origin feature/unified-filter-system
python manage.py makemigrations core --check --dry-run
python manage.py showmigrations core
python manage.py migrate core
python manage.py check
python manage.py test core.test_unified_filters core.test_saved_filters order.test_unified_order_filters order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_forecast_history
```
- 14 new backend test methods in core.test_saved_filters. Expected browser fixture counts (not run in actual browser here): tools/test_unified_filters_browser.html 16/0, tools/test_unified_order_filters_browser.html 17/0 (no query), tools/test_saved_filters_browser.html 5/0. Stub API/DataTables. Real portal check two accounts and an incompatible role; create/update/rename/duplicate/delete, default one per page, pin/favorite, recent, share and revoke, receiver copy and no owner mutation, role change/invalid version, CSRF, direct generic route denial, absolute and relative date reload after day boundary, actual native search/column search/order/page/length UI and request payload, refresh and clean-entry precedence, explicit deep link (including uf_restore), out-of-range restored page, one table draw per saved apply, accepted summary/export matches, pending draft/failed draw not saved, API unavailable fallback, RTL/LTR/dark/light/mobile. No performance benchmark; debounce reduces writes but bootstrap GET and remember POST add non-table traffic.
- Decisions: share by exact active username, no public or role-wide share, max 50 own/page and 20 recipients/view; only current visible presets can be persisted (legacy URL semantics unchanged). Named view definition v1, no automatic upgrade of incompatible schema; fixed or relative date policies with original calendar, evaluated in server Tehran civil time when applied. Default and explicit apply reset page; last concrete state restores page when possible. Last accepted settings persisted after debounce; browser close before flush may lose latest state; multiple tabs are last-writer-wins. Revoking a share removes access to source, not a recipient's already-copied independent definition or already-applied personal state. No generic access to private models added; narrowly guarded existing core dynamic endpoints, no broad security audit/remediation for other generic models. No Phase 5, no merge/main changes. Phase 4 AWAITING TEST and explicit approval.

### Phase 4 — CSRF / HTTP method regression correction (2026-12-07)
- User's local run: 98 tests in 12.938s, one failure in `core.test_saved_filters.SavedFilterApiTests.test_csrf_authentication_and_http_method`: PUT without a CSRF token returned 403 instead of the expected 405. The other 97 tests passed.
- Root cause: configured global Django CsrfViewMiddleware rejects unsafe requests without a token before the view's require_http_methods decorator can return 405. The observed 403 is correct. Do not exempt the endpoint or change production middleware/decorator behavior.
- Test-only commit 07b652669117eb59c240df22ed0b21b06c7339bd: retain anonymous GET and tokenless POST denial, assert tokenless PUT 403, generate a matching CSRF cookie/header using Django get_token, assert valid-token PUT 405 and Allow GET/POST, assert valid-token POST remember 200. No production code, migrations, dependencies, or main branch changes.
- Re-run the targeted test and the full 98-test suite locally; runtime Django/database execution is not verified by this correction. Phase 4 remains AWAITING TEST and explicit acceptance; no Phase 5 work.

## Phase 5 — Intelligent & contextual filters: proposed design (2026-12-07)
- Phase 4: user reported “tests were OK” after commits 07b6526 and 3c6714d and requested design of next phase. Backend test acceptance recorded; no separate browser/visual or migration output received in this turn. Phase 5 design only, awaiting explicit approval. No main merge or operational code changes.
- Pilot remains order_list. Reviewed current order/views.py (role scope, q/expert/forecast/payment predicates, role-specific get_column_defs, paginator and export), order/unified_order_filters.py, order/order_list_access.py, order/forecast_presentation.py, order/trade_payment_filters.py, core/saved_filters.py and existing unified order controller. Keep all legacy/unmarked behavior, roles, export, summary, forecasts, payments, quantities, stock and scheduling unchanged.
- Semantics: distinct authorized order PK counts over all matching rows, before pagination, including global and native column search. For a facet omit only its own predicate (forecast scalar and multi keys together; forecast date presence/range remain separate unless invalid dependency; q replacement; expert mode/id/stage dependency handled together when counting alternate experts, stage removed independently for selected expert; retain native searches even if semantically related, with UI explaining this). q choices and payment modes can overlap; counts do not sum to total. Forecast missing = NULL per existing helper, not missing date. Native column search continues existing semantics; no new operators or schema migration. No arbitrary ORM keys.
- Proposed initial facets: forecast status, date presence, expert and expert-dependent stage, role-visible cheap quick q presets; payment order counts for existing scheduled/overdue/today modes only when allowed. Heavy GIO/packing/payment completion q presets lazy or deferred until benchmark, reuse original predicates, never substitute new rules. Existing financial summary is payment-row counts/amounts by currency, NOT order counts; today/scheduled summary predicates differ from existing order filters. Keep summary non-clickable unless exact semantics later approved; use separate order-count controls. No unapproved independent stage filter: existing filter_stage requires specific_expert; options remain within that contract. Keep zero counts, selected unavailable values, and no silent changes.
- UI: compact inline controls reuse current layout, small role-based stat buttons + counts on options, no new side drawer or duplicate table. Quick actions use current applied state and confirm before discarding dirty drafts; preserve other groups; q single replace, forecast multiselect OR, AND across groups. Column filter indicator/chip and remove/clear synchronized with native DataTables search; one draw per accepted apply, reset page, save only accepted filter/native snapshots. Keep v1 saved views; counters are transient, not persisted. Preserve explicit URL/default/last state precedence.
- Proposed technical design: extract/reuse authorized queryset and existing predicate pipeline with explicit skip groups, preserving exact legacy q branch order/annotations, native search via existing DataTables preparation (verify package contract in local environment). Count grouped values by distinct PK with ordering stripped, avoid join multiplication and N+1, fixed/allowlisted groups, bounded expert search, same authorized scope for options. Use separate read-only POST with CSRF, explicit page registry and validated business/native state, no mutation or generic model exposure; request on accepted draw if relevant state changed, optional debounced draft preview when open. No facet query on page/sort-only changes if same filter/search signature; abort/ignore stale responses with sequence and signature; errors show unavailable/retry not zero, do not affect table. Avoid shared caches until isolation proven. Separate table and facet payloads, no extra table draw. Counts reflect DB at facet query time (not guaranteed atomic with table). Limit payload/query fan-out and profile before final thresholds. No automatic broad data-scope/security changes for other endpoints.
- Proposed work: 5A baseline and reuse scope/predicate/native search with parity tests; 5B facet service and security/query tests; 5C dependent/quick controls and draft/stale handling; 5D native column integration and saved views/export parity; 5E browser, ORM, benchmark and documentation acceptance. Existing 98 tests must remain green; add roles/IDOR, missing/zero, OR/AND, native searches, unique PK, legacy q branches, payment semantics, no extra draw, stale/failure, saved restore, and query/performance tests. Proposed benchmark: compare baseline vs same data after change, measure cold/warm p50/p95 table and facet response, SQL count/time and payload; target bounded group queries independent of rows, no material table regression (proposed <=10% warm p95, verify with representative local data). No claimed benchmark or implementation at design stage.

### Phase 5A — Query architecture (2026-12-07)
- User explicitly approved the Phase 5 design and requested development. Base commit: 8b83309e7dadf61f1a9da1b159e7046bab400b1f. Pilot only. 5A acceptance gate before 5B; no new visible facets or frontend changes yet.
- e5d4a4ebde5e444372a5bfe500f25fffe8054b5b: split OrderDataTableListView.get_initial_queryset into existing validation/orchestration, _order_scope, _apply_order_preset, _apply_order_expert and _apply_order_payment. Preserve the original role branch, all 28 elif q branches plus all, expert/stage rules, payment annotations/prefetch/error metadata, forecast annotations/filtering, order of operations and class initial-order behavior. Duplicate-code queryset is still lazy; construction moved into preset method. Do not treat legacy fallback scopes as new authorization policy. Existing native DataTables read_parameters/prepare_queryset and trade_order_excel unchanged, intentionally reuse rather than clone their search semantics. For future facet call sites use a fresh initialized view with a validated projected request, the same native preparation, and distinct PK counts with ordering cleared; verify native column allowlists, authorized facet availability and role-visible q choices before exposing API. No new endpoint in 5A.
- 0b2309f53c888b8c21dd4e77d4b8985b53802cac: internal project_order_filter_data validates the complete marked payload before any exclusion and again after projection, rejects unknown groups, anonymous callers and unavailable fields, copies QueryDict and preserves native keys/repeated values. Explicit groups: q, expert (mode/id/stage), stage alone, forecast status (scalar/multi/alias), forecast date presence (retain date bounds), payment (mode/date bounds). This is not a public endpoint or complete facet authorization policy; 5B must enforce facet/option visibility and active account/page policy. No data migration.
- acd78d80a09f866ff1964bfcf6527a5c27b49cb4 and 33b7c0cd7f304de2a687bda83c5988a8fd649b67: eight new tests in order.test_order_query_architecture (3 SimpleTestCase, 5 ORM TestCase). Coverage: projection preserves unrelated conditions/native searches/repeated values, dependent fields, validation before exclusion, role restrictions, role scopes marked/unmarked, original q/expert/payment intersections including two payment rows for one order, invalid marked filters remain empty, projected query parity and native/global/column search with XLSX. Existing 98 + 8 = 106 expected tests. No runtime test result claimed.
- f3ea4440d18d539fb78299a853b3e96e3cab512c: tools/benchmark_order_filter_query.py, read-only queryset benchmark using actual active user's scope and existing native preparation. Prints first sample and warm p50/p95, SQL count/time, match count and bounded page size; no sessions, model writes or row data in output. Measures query preparation + count + first 20 PKs, NOT HTTP/table rendering/payment summary/facets. Default uses order_number native column only; optional form-encoded marked payload for representative filters/search. Compare same user/DB/payload before/after, with no concurrent data changes; the first sample is not guaranteed cold DB cache. For baseline run the identical script against detached worktree at 8b83309 with same local dependencies/config and development DB, copying only the benchmark script there. Full browser HTTP p95 remains a 5E gate. Eight default repeats provide coarse p95; increase to 20–50 for comparisons. No performance number measured here.
- Re-fetched exact sources at 33b7c0c; 10/10 source checks passed: unchanged code outside refactored method, role/preset/expert/payment/forecast source blocks preserved, unchanged previous filter contract, full validation before and after projection, benchmark contains no model write calls. These are source comparisons, not Python/Django/ORM/browser execution. Runtime has no Django, jdatetime or ajax_datatable installed; run tests and benchmark locally. Existing Phase 4 migration unchanged, no new dependencies, no main modifications. 5A AWAITING TEST and explicit approval; 5B–5E not started.

Local gate (development/test DB only):
```bash
git pull origin feature/unified-filter-system
python manage.py test order.test_order_query_architecture
python manage.py test core.test_unified_filters core.test_saved_filters order.test_unified_order_filters order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_forecast_history order.test_order_query_architecture
python manage.py shell -c "from tools.benchmark_order_filter_query import run; run('YOUR_USERNAME', repeats=20)"
```
- Replace YOUR_USERNAME with an existing active development user (prefer trade role for payment paths). Optional payload argument is the form-urlencoded DataTables POST string, without secrets. Do not run broad unfiltered benchmarks against production; no migration is needed. Actual test count, results and timings to be recorded from the user's local output.

### Phase 5A — local regression corrections (2026-12-07)
- User ran the 8 new tests in 0.941s; reported 2 failed subtests (marked/unmarked superuser scope) and 1 error (native global search); six existing system-check warnings. The superuser test expected a soft-deleted order, but Order inherits BaseManager whose get_queryset filters is_deleted=False for all roles. Preserve the existing manager and scope; test the deleted fixture exists via full_queryset and is absent from ordinary objects, and expect only the six non-deleted rows for superuser.
- Native global search raised FieldError for work_day: trade column was implicitly searchable/orderable but customize_row supplies a Python-computed value from Order.trade_work_day, not a database field/annotation. Commit db476af489e4582b01c13f1ed797060894dc4265 makes only this column display-only (searchable=False, orderable=False); visibility, label and value computation unchanged. This corrects a pre-existing definition; no new search semantics, no change to other columns, scope, forecast, payment or query predicates. Saved view validation already consults actual role-specific column flags. A saved search/sort using the previously invalid work_day is no longer accepted by existing validation rather than silently ignored.
- Commit 4aa434caef652b8b90e5bd095cb3a2c356d38704 corrects the test expectation and keeps the original global+column regression. Expanded within the same test to check display-only flags, global search against order title, conflicting global/column searches, multiple matches with page length 1, and Excel parity for both marked and legacy paths. Still 8 new test methods / expected 106 full regression tests. No Django execution here; rerun the same commands from the 5A local gate. No migration, no main changes; 5A remains AWAITING TEST, 5B not started. No performance numbers received yet.
- Follow-up edfb43175653f63295e7be6f147e228fabe5d65f removes an accidental duplicate comma in the column declaration caught during post-commit inspection. Retest the final branch head, not intermediate db476af. Re-fetched corrected declaration; runtime test still pending.

### Phase 5A — full regression follow-up (2026-12-07)
- User ran all 106 tests in 13.924s; one failure in PaymentScheduleWiringTests.test_prefetch_and_render_use_same_rows, all other tests passed. The earlier soft-delete and work_day corrections no longer produced failures in this run.
- Root cause: source-level regression test still inspected get_initial_queryset for the payment permission guard and prefetch details, which were moved unchanged into _apply_order_payment in the approved 5A refactor. Commit fd76182c1d886bcbe5dd0a2eaa91c00dc25c8a00 updates only the test: asserts the main pipeline assigns the result of _apply_order_payment, then checks the helper for the original permission, annotation, prefetch and related currency requirements; existing rendering assertions remain. All 11 textual assertions were checked against current repository method bodies; this is source verification, not a local Django run. No production code, migrations or main branch changes.
- Rerun the targeted wiring test and the complete 106-test regression command above. 5A remains AWAITING TEST; no performance results supplied and 5B has not started.

### Phase 5B — Facet engine and read-only API (2026-12-07)
- User explicitly confirmed all 106 tests OK and requested continuation. 5A functional acceptance recorded; baseline benchmark was not supplied, so performance verification remains open. Base commit 331de9e5aae161969d279fdb38370171ae8b492a. 5B only; no UI wiring or changes to existing table/export implementation, main, schema or dependencies.
- 359d033: core/filter_facets.py provides unsliced distinct PK projection, membership subquery and grouped count helpers. No client-controlled ORM paths. Re-group on a unique member queryset to prevent duplicated related rows and preserve existing predicate/HAVING restrictions. 5B is exact counts for current data, not cached/precomputed. Counts reflect separate DB queries, not a transactionally consistent snapshot across groups or with the table; UI must ignore stale responses in 5C.
- e8db386 + 98f3f91: order/order_facets.py adapter and explicit handler registry. Reuse 5A get_initial_queryset and AjaxDatatable filter_queryset after initialize/read_parameters on an independent copied request. No pagination or ordering in counts. Preserve global and named native column searches in every projected group. JSON validation uses saved-filter wire schema and actual role-specific searchable column flags; no client-supplied lookup paths, regex, order or indexes. Only active authenticated users and existing order_list scope. Existing fallback role scopes not broadened. Non-visible legacy q presets cannot be submitted to new facet API (400); existing list, deep links and exports remain unchanged. Current allowed heavy q is respected while computing other facets.
- Explicit groups: q, expert, stage (only specific_expert), forecast_status, forecast_date_presence, payment (trade/superuser). Forecast missing uses SQL NULL, not a forecast with no arrival date; range bounds retained, so no_date count is zero with active bounds, and UI must require removal of date bounds before choosing no_date. Scalar/multi statuses and expert dependent fields use existing validated projection groups. q counts overlap. Eager q alternatives restricted to role-visible all/active/is_force_order/cancel_request/has_error/has_customer_prepaid/my_orders/need_sale_admin_confirmation; other visible q keys returned in deferred, not as zero counts. Deferred alternatives are not implemented for on-demand counting yet (benchmark before adding). Payment count options scheduled/overdue/today use the existing apply_payment_filter and count orders, not payment rows or amounts; today/scheduled include paid rows as in existing table semantics. Financial summary unchanged; date-range/due-until remain existing filter inputs, not new facet options.
- Expert catalog: only active trade-role users assigned to at least one order in the existing authorized base scope, excludes office-precedence users. Counts reflect other active filters; eligible zero-count choices retained. Search by username/valid numeric ID, cap 50 results plus selected authorized expert when outside search window; has_more indicates additional options, refine search to see them. selected_unavailable flags selected noncatalog IDs without revealing labels; UI must preserve valid selected values and not silently drop. No per-expert query; grouped count of bounded catalog. Existing expert-list API unchanged.
- a01f48f + 57bc102: order/order_facet_views.py and order/urls.py explicit POST /order/list/facets/ (reverse order:order.list.facets). CSRF, never_cache, auth, active account, strict JSON (duplicate keys rejected), 32 KiB limit; errors are 400 invalid filters/payload, 403 forbidden, 405 invalid method when CSRF permits, 413 oversized, 503 facet_unavailable for database/field errors (not false zero). Payload {version:1, filters:{...}, native:{search:string,columns:{name:search}}, groups:[...], expert_search?:string}. Required version/filters/native/groups; 1–6 unique known groups, only role-available groups. Response {version:1,page:'order_list',as_of:ISO date,matched_count,available_groups,facets:{group:{options:[{value,count}], ...metadata}}}. Expert options also have label; expert metadata all_count/assigned_to_me_count/has_more/limit/selected_unavailable; q metadata deferred. No writes or saved state persistence. Client must send concrete applied/draft date values, not relative policy or saved IDs; no request yet from UI.
- 109e7b5 + 08c7c6c: 11 new tests in order.test_order_facets, expected regression count 117. Covers self-exclusion, OR, missing vs date presence, role restrictions, stage dependencies, scoped expert zero and unavailable options, bounded expert search and query growth, heavy active GIO predicates/HAVING, distinct related joins, payment order count and paid-date semantics, global/column search, strict payload and auth/CSRF/method/size checks, cache headers, failure handling. Existing 106 must remain green. Re-fetched sources and checked 13/13 static source conditions (route, auth, registry, CSRF, native reuse, projections, distinct IDs, membership, bounded experts, deferred q, existing payment predicate, absence of write calls and embedded NUL). These checks are NOT execution, SQL validation or test results; local runtime lacks Django/ajax_datatable/jdatetime. 
- 153419a: tools/benchmark_order_facets.py measures first/warm p50/p95, SQL count/time, JSON response bytes and match count for selected groups with actual development user; no HTTP middleware or browser, no writes. Run with same role/filters/search on development DB. No measured performance numbers yet. Phase 5B AWAITING TEST and explicit acceptance; 5C frontend, stale-response/debounce handling, 5D integration and 5E optimization pending. No migration needed.

Local gate:
```bash
git pull origin feature/unified-filter-system
python manage.py test order.test_order_facets
python manage.py test core.test_unified_filters core.test_saved_filters order.test_unified_order_filters order.test_unified_order_experts_orm order.test_unified_forecast_filters_orm order.test_order_list_access order.test_order_list_access_orm order.test_trade_payment_filters order.test_trade_payment_schedule order.test_trade_payment_schedule_orm order.test_trade_order_excel order.test_trade_order_excel_orm order.test_forecast_history order.test_order_query_architecture order.test_order_facets
python manage.py shell -c "from tools.benchmark_order_filter_query import run; run('YOUR_USERNAME', repeats=20)"
python manage.py shell -c "from tools.benchmark_order_facets import run; run('YOUR_USERNAME', groups=['forecast_status','forecast_date_presence','expert','payment','q'], repeats=20)"
```
Use an active trade user in a representative development database for the last two commands; run the facet benchmark with smaller group lists as needed to isolate expensive groups. Stage group requires specific_expert filter. No broad production benchmark. Record actual test results and timings before enabling UI.
