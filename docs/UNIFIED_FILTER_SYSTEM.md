# Unified Filter System — Portal Development

## Project Overview
هدف: بازطراحی یکپارچه، فشرده و کاربرپسند فیلترهای پرتال Django/Metronic بدون تغییر قواعد تجاری، دسترسی‌ها یا نتایج فعلی. این سند مرجع ادامه توسعه است. تاریخ شروع: 2026-12-05.
وضعیت فعلی: **Phase 0 — IN PROGRESS (initial static audit documented; remaining inventory and baseline verification pending)**. هیچ فاز توسعه عملیاتی شروع نشده است.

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
- Compact toolbar, search where available, filter count, removable active chips, clear/reset, result count, sorting, quick filters, saved views. Drawer opens right for RTL and appropriate side for LTR, sticky apply/reset, internal scroll, collapsible/searchable groups, dirty state, Escape/focus, no modal/select2 conflicts, mobile responsive.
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
| 0 | IN PROGRESS | Branch, documentation, static inventory started; complete per-page audit, access and baseline plan before approval |
| 1 | NOT STARTED | Shared core, registry/state/validation/adapter, opt-in and unit tests, no regressions |
| 2 | NOT STARTED | Order pilot toolbar/drawer/chips/count, old/new result equivalence, UI/role/table tests |
| 3 | NOT STARTED | Quick/multi/date/search/reset/error states, request concurrency; date & combination tests |
| 4 | NOT STARTED | DB saved filters, owner/default/pin/recent/share/state, migration and access tests |
| 5 | NOT STARTED | Facets, dependent/column filters, clickable stats, count/query tests |
| 6A–6K | NOT STARTED | Orders, invoices, quotations, products/inventory, inquiry, packing, GIO, accounting, scheduling, contracts, other; each separately tested and approved |
| 7 | NOT STARTED | Advanced typed operators + AND/OR/negation/nesting, org presets, security/complexity tests |
| 8 | NOT STARTED | Regression/performance/security/RTL/LTR/accessibility/export review, user/dev docs, PR preparation; explicit merge approval |

## Module Implementation Status
All modules NOT STARTED for implementation, see inventory for audit coverage. Pilot selected; user approval for Phase 1 not requested until Phase 0 remaining coverage reviewed. No UI, backend, database or migration changes.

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
1. Finish Phase 0 on pinned base: for every inventory row open exact view/template, included partials, forms, JS/CSS and model helper; record exact keys, types, q choices, roles, default behavior, search/sort/pagination/export, test paths and per-page migration.
2. Discover remaining reachable list/filter pages including embedded selection tables, dashboard reports, comments, permissions, transport, IMEI and Sepidar; distinguish examples/demos and write exclusions with reasons. Verify workflow Scheduling Center existence on branch; don't import unrelated branches.
3. Trace full role/middleware/manager access and export scope, exact library versions and translations; verify pilot stage literal and full q modes.
4. Establish local baseline and tests where feasible; report actual results or explicit limitation. Update doc to AWAITING APPROVAL only when Phase 0 inventory/acceptance is ready. Do not begin Phase 1 without user approval.

## Acceptance Criteria
Phase 0: documented complete reachable filter inventory, actual contracts/permissions, shared infrastructure and exact pilot, baseline or explicit unmeasured limitation, no operational changes, docs on feature branch. Current status: partial acceptance (branch, pilot, initial audit), full inventory not done.
Each later phase requires all existing behavior preserved, new tests and actual results recorded, manual validation, file/commit log, known issues and user approval before COMPLETED. If tests cannot run, use AWAITING TEST; no passing claim. If blocked, record blocker and next action.

## Continuation Guide
Use ranadanesh, repo and feature branch above. Fetch latest branch and compare to base, read this document and real commits. Continue remaining Phase 0 tasks, not Phase 1. Update document after every work step, changed files, tests, performance, risks, approval and commits. Never overwrite branch, merge or edit main without explicit approval. For each phase report objective, before/after, files, frontend/backend, migrations, tests/commands/results/manual cases, risks, decisions, doc updates, commit SHA, status and next phase. Use small focused commits.

## Changelog
- 2026-12-05 — v0.1: created development branch and documented approved roadmap, initial source-backed inventory, pilot and pending audit. Phase 0 IN PROGRESS.
