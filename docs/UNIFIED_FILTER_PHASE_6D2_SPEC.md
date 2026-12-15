# Phase 6D-2 — SKU unified backend / staged opt-in
Date: 2026-12-14. Status: automated PASS; live/browser acceptance pending. Branch feature/unified-filter-system.
Baseline source e7b22278db1e06578f03435b580a184aa4d0b235; accepted 6D-1 test SHA dd2a04cd949874cb6e9dbb10f6b587dc29272b5c; implementation parent b0aef288e8d507adc5a0c0405a405950957ffa7c.
References: [6D audit](UNIFIED_FILTER_PHASE_6D_AUDIT.md), [6UX](UNIFIED_FILTER_PHASE_6UX_SPEC.md), [rollout gate](UNIFIED_FILTER_ROLLOUT_GATE.md). User approved all seven 6D-2 rules in the current conversation.

## Approved constraints
1. Keep all existing product-list filters, columns, widgets and functionality.
2. Do not change business rules or existing access policy in 6D-2.
3. No change to CEO bulk cost update or Sepidar sync.
4. Reuse shared registry, validation and predicates; no independent filter engine.
5. Preserve stock/reserve helpers; no parallel calculation.
6. Review and resolve security findings by separate approval before final acceptance.
7. Receipt and ReceiptDetail are separate scopes after main SKU list.

## Implementation boundary
The existing sku.list.datatable route and template still use their original transport, q modes, native search, rendering and operations. The only change in SkuListDataTableView is extraction of the unchanged q/annotation/order body to _legacy_initial_queryset(q, qs); original get_initial_queryset retains POST status_array parsing and scope, and calls the helper. New endpoints do not invoke legacy table get(), customize_row(), qty_str(), bulk or stock APIs. A staged read-only preview is chosen instead of enabling new predicates on the existing table response, because the legacy response exposes all matching pk_values and cost aggregates and is consumed by a mutation widget. This protects the approved no-mutation boundary. Preview is not the final DataTables transport, and must not be used as a bulk update source. The UI/native sorting/column-mode rebuild, approved access checks and actual table integration remain 6D-3; no live rollout until the applicable blockers are resolved. Existing risks remain tracked; none is declared fixed or waived.

## Wire contract
- GET inquiry:sku.filter.schema (/inquiry/sku/filter/schema/) authenticated active users only; schema from shared PageSpec and local FilterRegistry; no ORM paths exposed; no saved-filter registration. Response includes marker uf_sku_version, default_mode "", and page_sizes [10,25,50,100,500].
- POST inquiry:sku.filter.preview (/inquiry/sku/filter/preview/) authenticated active users only, CSRF protected, no-store. Form encoded marker exactly one uf_sku_version=1. q optional default empty; technical_admin or superuser may use original sales_user/not_confirm/weight_percentage/package_weight_percentage. uf.legacy_mode if present must match q (empty default is represented by absent/empty). Other users may use default mode; no new grants. q=partnumber_diff is deliberately not exposed (legacy inactive link and external API). Legacy endpoint behavior unchanged. Foreign version markers, unknown uf.*, duplicates, invalid types, overlength, invalid ranges fail before querying. Unrelated native wire values not interpreted by preview. Error JSON filter_errors 400 or 403; method mismatch 405.
- Filter schema: sku (10), part_number (350), parent_sku (10), brand (100), sale_group (100), purchase_group (100), package (100), package2 (255): literal case-insensitive substring on fixed fields/titles, no + / | syntax; new conditions are independent of native CEO search which stays unchanged. sepidar_id positive signed 64-bit exact integer. technical_confirmed yes/no only for technical menu roles. created_from/to inclusive Tehran civil dates and created_period shared PAST_PERIODS; conflicting/reversed ranges rejected. AND intersection with existing authorized scope, not replace; empty filters return legacy mode. q=package_weight_percentage remains a display mode with no row predicate. No financial, inventory, reserve or computed weight fields introduced.
- Preview start integer 0..1000000 default 0, length allowlist default 25. Returns count, start, length, mode, rows (sku, part_number, parent__sku, brand__title, sale_group__title, purchase_group__title, package, package2__title, sepidar_id_0). Explicit existing visible columns, no pk_values or avg. Same legacy total_quantity ordering, with pk tie break for deterministic preview paging only. No stock refresh; legacy ItemStockSummary annotation still used for ordering. No model changes or extra API calls. Empty matches return count=0 and rows=[].
- This is limited to SKU metadata and authorized mode preview. The legacy weight mode is reused without formula or SQL rewrite; known null/zero/multi-weight and performance edge cases still need characterization, no claim of hardened legacy weight behavior. No broad scope expansion. The legacy table's unmarked requests ignore new fields; not connected to preview.

## Verification
15 new tests: role schema, inactive/anonymous, version and wire validation, mode permission and conflict, literal text and relation filters, native expression isolation, existing mode IDs incl weight threshold and package no-predicate, mandatory scope, dates and period, bounds, preview payload/no stock calls, invalid requests before scope, route/method/CSRF, unmarked legacy compatibility. 12 original SKU tests retained; old four-page runner unchanged except addition of module and minimum 274. Browser/visual counts remain 92/64 plus Facet. Actual Django and browser run by user pending.
```powershell
python manage.py test inquiry.test_unified_sku_filters
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
python -m unittest tools.test_unified_filter_acceptance -v
```
No live Sepidar/production writes. Pending actual local tests, live UI, role policy decision, integration of main-only reserve badge/XLSX and stock filtering semantics. No merge or deploy.

### 6D-2 — user-supplied automated acceptance (2026-12-14)
Tested SHA `243ac478318e96833655dcca7873254c4312d6f3`. Dedicated 15/15 OK (0.890s), Django 274/274 OK (38.432s), tooling 16/16 OK (0.007s). Django report timestamp 2026-12-14T09:30:15.917615+00:00; clean tracked worktree before/after, same revision, suite django, status PASS, returncode 0, browser NOT_RUN. Isolated test database destroyed. No independent live/HTTP/browser acceptance inferred. Automated 6D-2 gate PASS; approved seven constraints remain in force. User requested continuation to 6D-3 after GitHub connection was restored.
