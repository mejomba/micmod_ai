# Portal completion Phase 1A acceptance

**Status — accepted by the owner on 2026-12-23.** PH1A-CLOSE-01 closes Phase 1A and authorizes entry into Phase 1B design. The PH1A-FIX-01 through PH1A-FIX-04 entries below are historical.

The owner accepted Phase 0 and granted the A1.3c T09 browser exception. The earlier `portal_test` audit recorded missing effective order and Packing policies, zero current forecasts, zero pending/retrying/delayed jobs and nine checked guard tables. Live activation requires its own gate.

## PH1A-CLOSE-01 — Final owner evidence

| Gate | Owner report |
| --- | --- |
| PostgreSQL with `--keepdb` | Six focused modules **PASS** and ten Phase 1A modules **PASS**. |
| Clean PostgreSQL test DB | Both the six- and ten-module suites **PASS**. |
| Portal T01–T09 | **PASS**. |
| T10 Sepidar preview | Resolved. GIO 18's linked order lacked currency. Its original and trade items and both Sepidar mappings existed, with no persisted group or legacy registration. The original sales item remains the accounting reference. |
| T11 manual weight | Resolved. Manual zero and automatic reset **PASS**. |
| Final approval | Phase 1A accepted. Entry into Phase 1B and the independent PackingProposal design with D1–D6 approved. [Approved design and verified checkpoint](DESIGN_PORTAL_PHASE1B.md). |

These are owner-reported results for the accepted local Phase 1A worktree on branch `feature/workflow-scheduling-engine`, HEAD `6e157818e2b782dc4dab0cb60a73b27e59ea0822` and owner-verified pre-phase backup `99f984cbbccae203461f59c479312c59222aa973`. Test counts, durations and raw output for the final successful runs were not supplied. Codex did not run fresh Django, database or browser checks for closure. Prior Django checks separately reported six warnings, zero errors, no migration changes and no pending migrations. These earlier checks have not been rerun in PH1A-CLOSE-01. The historical failures and earlier Codex **NOT RUN** entries remain as execution history.

**PH1A-CHECKPOINT-01:** The owner authorized one local commit of the accepted worktree and approved Phase 1B design and a matching local backup branch, without push or active-branch switch. Codex reported a read-only `.git/index.lock` filesystem error before staging. That stop was superseded when the owner created `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` and `backup/pre-portal-completion-phase1b-20261223-aeb74313`. Codex independently verified their equality. See [Phase 1B](ACCEPTANCE_PORTAL_PHASE1B.md). No new product or runtime verification was performed in this documentation-only preparation. Phase 1A owner acceptance remains unchanged.

## Scope

Actual GIO registration is available at six stages from Trade approval through Payment / PACKING / GIO. Actual Packing requires the existing physical stage and sufficient active GIO. Returns preserve existing allocations. New allocations and increases requalify against current stage and scope. Quantity, duplicate, document locks and separate write permissions still apply in Quick and legacy GIO/Packing. Planning and consolidation continue using the existing physical-stage projections.

## PH1A-FIX-01 evidence (2026-12-22)

- Branch `feature/workflow-scheduling-engine`, repository `mejomba/micmod_ai`, HEAD `6e157818e2b782dc4dab0cb60a73b27e59ea0822` and parent `99f984cbbccae203461f59c479312c59222aa973` were verified locally. The owner verified that GitHub backup `backup/pre-portal-completion-phase1-20261222-99f984cb` points to the exact parent SHA.
- The owner ran the ten modules below with `--keepdb` at HEAD on PostgreSQL 19.0. The portal DB was `portal_test`, the dedicated test DB `test_portal_test`, active test DB sessions at preflight were 0, external integrations were isolated and automatic scheduling was disabled. The owner reported `Ran 171 tests in 23.220s` and `FAILED (failures=2, errors=2)`. This is the recorded pre-fix run. The earlier Phase 1A note that database results were awaiting the first owner run is superseded. Earlier static verification comprised 12 compiled Python sources and nine extracted pure assertions at implementation time.
- All four failing test methods have the same source behavior at HEAD and HEAD^. `get_initial_queryset`, `customize_row`, `QuickGIOView.get`, `can_plan` and `can_change_gio_weight` are also unchanged. Phase 1A changes `ready_orders` from physical readiness to `gio_registration_eligible`, keeping `scoped_orders` and the picker relations. `remaining_gio` and `selection_capacity` existed in the parent. Phase 1A adds explanatory markup before the planning include. The parent test suite was not run.

| Owner result | Cause and regression assertion |
| --- | --- |
| Error in `test_ajax_datatable_queryset_does_not_force_deferred_foreign_keys` | A bare view had no `request` and mocked a legacy unscoped manager chain. The test sets up an authorized request, checks `ready_orders(user)`, retains `select_related('item', 'item_trade', 'currency')`, checks `disable_queryset_optimization_only` and compiles a sliced queryset. The existing HTTP POST test covers two pages with a non-superuser, a visible trade-approved and a visible payment-stage order, an in-scope sales-stage exclusion and an eligible out-of-scope exclusion. |
| Error in `test_datatable_quantities_have_thousand_separators_but_picker_values_remain_raw` | The fixture supplied `quantity_in_gio` where the renderer reads both annotations. It checks display of `1,234,567.5` and `1,234,000.25`, raw `data-max-qty="1234000.25"`, and display/raw output of the lower `selection_capacity` when it differs. |
| Failure in `test_panels_outside_operational_layouts` | The regex expected adjacent template tags where Phase 1A inserts a paragraph. Rendered HTML verifies that Planning and Consolidation follow the operational grid as siblings, both Phase 1A explanations render in Persian and English, and a user lacking forecast permission sees neither panel nor its gated explanation. The existing Packing layout assertion is retained. |
| Failure in `test_get_uses_planned_groups_for_header_and_persisted_success_for_badge` | The mock expected only the weight permission. The view first checks `order.view_order` and checks `workflow.view_workflowforecast` only if that succeeds. The test also checks the independent `order.change_gio` call, the planning, lock and weight flags, and preserves assertions for partial status, one persisted successful group and the effective weight. |

Test files in the patch are `order/test_gio_redesign.py`, `order/test_consolidation.py` and `order/test_gio_planning.py`. The acceptance document, scheduling README, TEST_MATRIX and ROADMAP record this increment. Product code, templates, schema and runtime settings are outside the patch. No migration, seed, worker/beat, backfill, policy, forecast or queue change is required. Architecture and operations contracts were reviewed and still apply.

Assistant verification is limited to source comparison, Python syntax compilation and patch/whitespace checks. Docker returned `operation not permitted` on `/var/run/docker.sock`. The corrected four-test run, ten-module regression, clean database run and browser checks are **NOT RUN**. The access error is separate from the owner's reported Django failures. The same test method count is expected because the additional cases use subtests. The technical gate requires the four methods and ten modules to finish with zero failures/errors and no PostgreSQL-specific skip, followed by the final clean database run and applicable checks. The browser gate requires separate owner observations and explicit approval.

## PH1A-FIX-02 evidence

- After applying PH1A-FIX-01 locally, the owner reported `Ran 171 tests in 24.254s` with zero failures and three errors. All three are subtests of `ConsolidationIntegrationTests.test_panels_outside_operational_layouts` and raise `KeyError: 'body'` in the theme template tag. This supersedes the earlier owner-run status. The base HEAD and the owner-verified backup SHA above still apply.
- `QuickGIOView.get` rendered the full portal template without initializing its layout. The inherited sidebar logo calls `getHtmlAttribute('body', 'data-kt-app-layout')`, which directly indexes the class-level `KTTheme.htmlAttributes`. The default layout bootstrap populates that value through `KTLayout.init(context)`. Before the correction, a previous portal request could leave the necessary theme state in the process. The scheduling editor and scheduling centre already use explicit layout initialization for full-page rendering.
- `order/views.py` now passes the existing context through `KTLayout.init(context)` immediately before Quick GIO rendering. This covers the create and saved-document GET routes. Planning permissions, weight and header logic, allocation eligibility, write paths and template layout are outside the product change. There is no migration, seed, worker, backfill, forecast, queue or configuration change.
- `order/test_consolidation.py` empties the theme registries before each direct HTTP GET, checks the rendered body marker and restores the original shared theme state at cleanup. It retains the Persian and English, permission, panel placement and Packing checks. `order/test_gio_redesign.py` restores theme state after its existing GIO header/permissions test, which also executes the initializer.
- Syntax compilation and diff review are separate from runtime evidence. Access to the Docker socket at `/var/run/docker.sock` was denied with `operation not permitted` during preflight. The assistant could not recheck the live test DB and isolation or run the targeted tests, ten-module suite, clean PostgreSQL run, schema checks or browser acceptance. Each is **NOT RUN** for PH1A-FIX-02. Phase 1A remains open pending technical evidence and explicit owner acceptance.

## PH1A-FIX-03 evidence

- After PH1A-FIX-01 and PH1A-FIX-02, the owner reported PASS for the targeted tests, the ten-module regression, the clean database run and manual P1A-T01–T09. The owner reported six warnings and zero errors from Django check, no changes detected by makemigrations and no planned operations from migrate --plan. Counts and durations for those successful runs were not supplied. These results supersede the earlier pending owner status for T01–T09. They precede the two subsequent manual failures.
- **P1A-T10 initially FAIL (owner)**. After saving a GIO, the preview showed `Every GIO row needs an order, currency and item.` That exact branch is reached only if an active GIO row has no linked order, the order has no currency, or `Order.item` is missing. A missing Sepidar mapping follows a different branch. The failed document's input has not been independently observed. A synthetic trade-only row reproduces this input condition while retaining a valid `Order.final_item` for operations. `plan_gio_groups` now reports which prerequisite is missing. Existing `order/GIO_WEIGHT.md` and the snapshot and invoice builder identify the original sales item as the accounting item. Preview shows the operational SKU, which can differ. The accounting item selection, payload fields, group snapshots/states, supplier/currency grouping, validation and retry protections retain their existing contract. Changing the accounting item or the policy for prepared groups requires an explicit owner decision. Preview remains read-only.
- **P1A-T11 initially FAIL (owner)**. Both weight buttons are named `action`. In the browser they shadow `form.action`, so the old JS passes a form-control collection instead of the URL to fetch. The JS now reads the literal form action and uses the existing multipart body and CSRF field. Distinct bilingual messages cover invalid input, permission, scope, lock and an otherwise rejected request. The browser Network status and persistence for the originally reported attempt were not available. The related scoped-user failure is also confirmed in code: the access manager returns a list by default for ordinary scoped roles, but the weight helper calls `.filter()`. Asking for `lst=False` preserves the same object scope using a queryset. The write transaction, lock, role checks and weight math require no policy change.
- Product edits are in `order/gio_sepidar.py`, `order/gio_weight_views.py`, `order/templates/order/gio/weight_panel.html` and `order/templates/order/gio/quick_gio_update.html`. The real HTTP regressions are in `order/test_gio_sepidar.py` and `order/test_gio_weight_db.py`. The module guide `order/GIO_WEIGHT.md` and the four Phase 1A scheduling documents record the gate. There is no migration, seed, worker, backfill, forecast, queue or configuration change.
- The assistant ran a simulated-DOM/network JavaScript check that reproduced the shadowed URL and checked the corrected endpoint, manual and zero outcomes, automatic reset and error feedback. Docker socket access was denied during that preflight. The assistant's Django, database and browser checks for PH1A-FIX-03 were **NOT RUN**. The subsequent owner results are recorded below.

## PH1A-FIX-04 evidence

- At local HEAD `6e157818e2b782dc4dab0cb60a73b27e59ea0822` on `feature/workflow-scheduling-engine`, with PH1A-FIX-03 applied, the owner reported `Ran 95 tests in 9.069s` and `FAILED (errors=2)`. PostgreSQL raised `NotNullViolation` on `extra_data_item.purchase_group_id` during fixture insertion in the two methods listed below. The base and owner-verified backup above still apply.
- Each test now creates its own synthetic `PurchaseGroup` and assigns it to every bulk-created item using the pattern from `order/test_consolidation.py`. The model requires this foreign key. The remaining fixture inputs were reviewed against the item, weight, currency, supplier, order, GIO and workflow models. Both methods retain all assertions, including the five preview cases, original accounting item and snapshot/payload assertions, and weight, permission, CSRF, reset and lock checks.
- The owner confirmed that the linked order on GIO 18 lacked currency. The original and trade items and both Sepidar item mappings existed. The document had no persisted Sepidar groups or legacy registration. The owner later reported that the preview and manual weight issues were resolved. These observations supersede the earlier pending diagnosis. The original accounting item remains the sales item. No accounting decision is pending for this defect.
- Code edits are confined to the two test modules. Product code, schema, constraints, environment settings and isolation are unchanged. This test fixture repair requires no migration, seed, worker, backfill, forecast, queue or external integration action.
- The assistant performed syntax and diff checks and verified that the two test bodies are otherwise unchanged. The Docker socket denied access, so the two-method run, six focused modules, ten-module regression, clean DB verification and any further browser checks after this patch are **NOT RUN**. The owner-reported manual resolutions are separate from post-fix automated evidence. Phase 1A remains open.

## Recorded verification procedure in the isolated Docker environment

Confirm the existing `dc` wrapper targets the `portal-test` project and web mounts the corrected source. Inspect `dc top web` and confirm no other test runner is active. The read-only preflight below verifies the dedicated PostgreSQL target, migrations, isolated integration settings and current test DB sessions. Stop if a check fails. Run the test commands in order and save the complete summaries.

```sh
dc ps
dc top web
dc exec -T web python manage.py shell <<'PY'
import os
from django.conf import settings
from django.db import connection

cfg = connection.settings_dict
test_db = connection.creation._get_test_db_name()
assert (cfg["ENGINE"], cfg["HOST"], cfg["NAME"], test_db) == (
    "django.db.backends.postgresql", "db", "portal_test", "test_portal_test",
), "Unexpected database target"
assert cfg["TEST"]["MIGRATE"] and None not in settings.MIGRATION_MODULES.values()
assert not settings.WORKFLOW_SCHEDULING_AUTO_ENABLED
for prefix in ("SEPIDAR_CUSTOM_API", "SHOP", "PRODUCT_API"):
    assert (os.getenv(f"{prefix}_HOST"), os.getenv(f"{prefix}_PORT")) == ("127.0.0.1", "9"), prefix
assert os.getenv("SHOP_URL") == "http://127.0.0.1:9/"
assert (os.getenv("SE_HOST"), os.getenv("SE_NAME")) == ("127.0.0.1", "disabled")
with connection.cursor() as cursor:
    cursor.execute(
        "SELECT current_database(), current_setting('server_version'), "
        "(SELECT count(*) FROM pg_stat_activity WHERE datname = %s)",
        [test_db],
    )
    portal_db, version, sessions = cursor.fetchone()
assert portal_db == "portal_test" and sessions == 0, (portal_db, test_db, sessions)
print(f"PostgreSQL {version}, portal={portal_db}, test={test_db}, active test sessions={sessions}")
PY
```

The four original PH1A-FIX-02 targets are retained here to identify the earlier owner-reported acceptance run.

```sh
dc exec web python manage.py test \
  order.test_consolidation.ConsolidationIntegrationTests.test_panels_outside_operational_layouts \
  order.test_gio_redesign.GIORedesignTemplateTests.test_ajax_datatable_queryset_does_not_force_deferred_foreign_keys \
  order.test_gio_redesign.GIORedesignTemplateTests.test_datatable_quantities_have_thousand_separators_but_picker_values_remain_raw \
  order.test_gio_redesign.GIOHeaderPresentationTests.test_get_uses_planned_groups_for_header_and_persisted_success_for_badge \
  --keepdb -v 2
```

For PH1A-FIX-04, run the two previously failing methods first.

```sh
dc exec web python manage.py test \
  order.test_gio_weight_db.GioWeightDatabaseTests.test_quick_gio_weight_form_for_scoped_editor \
  order.test_gio_sepidar.GIOSepidarPreviewTests.test_preview_after_quick_save_keeps_original_accounting_item \
  --keepdb -v 2
```

After both pass, run the six focused integration and weight modules.

```sh
dc exec web python manage.py test \
  order.test_gio_weight_db order.test_gio_weight_math order.test_gio_sepidar \
  order.test_gio_redesign order.test_gio_manual_review order.test_gio_manual_documents \
  --keepdb -v 2
```

Then run the same ten Phase 1A modules.

```sh
dc exec web python manage.py test \
  order.test_gio_planning order.test_gio_registration_concurrency \
  order.test_packing_planning order.test_consolidation order.test_scheduling_milestones \
  order.test_allocation_milestones order.test_quick_packing_workflow_row_edit \
  order.test_gio_sepidar order.test_gio_redesign order.test_scheduling_center_trade \
  --keepdb -v 2
```

After the PH1A-FIX-04 keepdb runs pass, repeat the six focused labels and the ten Phase 1A labels serially without `--keepdb` for final technical acceptance. Verify `test_portal_test` before confirming any Django database recreation prompt. Run `dc exec web python manage.py check`, `dc exec web python manage.py makemigrations --check --dry-run` and `dc exec web python manage.py migrate --plan` for the phase's technical gate. Record the SHA, test database, counts, time, failures, errors and skips for each run. Keep the existing A1.3c and relevant GIO/Packing regression required by the phase. The PostgreSQL concurrency case runs two transactions and requires exactly one allocation to succeed.

## Manual portal acceptance

These reusable cards verify the existing Phase 1A screens in the isolated `portal_test` portal at `http://127.0.0.1:1000`. Routes were checked in `_keenthemes/urls.py` and `order/urls.py`. Replace angle-bracketed IDs with the actual synthetic IDs. Use a disposable QA dataset and existing authorized fixtures or approved standard test-portal workflow. If a necessary fixture is missing, record **BLOCKED** for that case. Django's `test_portal_test` fixtures are separate from browser data. Perform no Shop/Sepidar sends, policy or forecast writes, queue activation or production actions. For repeat runs record date, language, viewport, role, synthetic IDs and **PASS / FAIL / BLOCKED / NOT RUN** with sanitized evidence. The owner reported PASS on P1A-T01–T09, the operational resolution of T10 and T11, and manual zero and automatic reset PASS. **NOT RUN** in the cards records the assistant's historical execution status. Final owner approval is recorded above.

### P1A-T10 — Sepidar preview after saving Quick GIO

1. Use an active QA creator with `order.add_gio` and `order.add_gioitem` and order scope. At `http://127.0.0.1:1000/order/quick_gio/` select an in-scope synthetic Trade approval order with a mapped original sales item, a mapped currency and a supplier with a local DL (or the existing eligible currency fallback). In **سند و اقلام / Document and items**, enter the GIO date and quantity 4 within capacity, and save. At `http://127.0.0.1:1000/order/quick_gio/<gio_id>/`, open the **پیش‌نمایش سپیدار / Sepidar preview** tab. Verify the supplier/currency group, pending status, a row of 4 and its SKU/part number, a total of 4 and the three document types. Refresh and open the tab again. No group or document may be registered by this GET. Leave every send control untouched.
2. Use separate synthetic orders with an original item only and with distinct mapped original/trade items. Both must open the group preview. With different items, the existing preview SKU/part identifies the trade item, and the offline regression checks that the snapshot and invoice still reference the original item. Inspect on desktop and a narrow viewport in Persian/English. Group cards must remain readable and expandable, and the recorded-documents tab must remain separate.
3. Use separate existing QA fixtures for a mapped trade item with no original item, an order without currency, and an original item with no Sepidar code. Under the existing accounting rule these must show the respective prerequisite error in the preview and no sendable group. An unmapped currency, if available, should show its existing currency-ID error. Record **BLOCKED** if a required fixture is unavailable. The owner confirmed a missing currency on the reported GIO and reported the preview resolved. Independent browser verification **NOT RUN**.

To reproduce the read-only diagnosis on a synthetic GIO, substitute its actual ID for `123` after the isolation preflight. This reads presence flags from the portal database without calling Sepidar or printing order numbers, SKU values or mapping IDs.

```sh
dc exec -T -e QA_GIO_ID=123 web python manage.py shell <<'PY'
import os
from django.db import connection, transaction
from order.models import GIO

cfg = connection.settings_dict
assert (cfg["ENGINE"], cfg["HOST"], cfg["NAME"]) == (
    "django.db.backends.postgresql", "db", "portal_test",
)
with transaction.atomic():
    with connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
    gio = GIO.objects.get(pk=int(os.environ["QA_GIO_ID"]))
    rows = gio.gioitems.filter(is_deleted=False).select_related(
        "order__currency", "order__item", "order__item_trade",
    ).order_by("pk")
    for position, row in enumerate(rows, 1):
        order = row.order
        currency = order.currency if order else None
        original = order.item if order else None
        trade = order.item_trade if order else None
        print(position, {
            "linked_order": order is not None, "currency": currency is not None,
            "currency_mapped": bool(currency and currency.sepidar_id),
            "original_item": original is not None, "trade_item": trade is not None,
            "original_mapped": bool(original and original.sepidar_id_0),
            "trade_mapped": bool(trade and trade.sepidar_id_0),
        })
    print("group_states", list(gio.sepidar_groups.values_list("status", flat=True)))
    print("legacy_registered", bool(gio.sepidar_buy_factor_response_json or gio.sepidar_inventory_receipt_response_json))
PY
```

### P1A-T11 — Manual weight save, refresh and reset

1. Use an active ordinary user with `order.change_gio` and object access to an unlocked synthetic GIO. Open `http://127.0.0.1:1000/order/quick_gio/<gio_id>/`. Above the tabs, inspect calculated weight, effective weight, source, manual kg input, **ثبت وزن / Save weight** and **بازگشت به خودکار / Automatic**. Use known saved rows yielding **7.5 kg** (for example 3 × 2.5 kg). On desktop and mobile in Persian and English, the numbers and feedback must be readable and the two actions reachable.
2. Open browser Network. Enter **12.5** and click **Save weight**. Expect POST `http://127.0.0.1:1000/order/quick_gio/<gio_id>/weight/` with HTTP 200 and JSON showing manual/effective 12.5, calculated 7.5 and override enabled. The controls remain available after the request and the live feedback says weight saved. Refresh and verify that the input and effective value remain 12.5. Repeat with **0** and confirm the source remains Manual even after refresh. Click **Automatic**. Expect HTTP 200, manual value `null`, override disabled and effective weight 7.5. The input clears and the source changes to Calculated; refresh confirms the reset.
3. On a separate synthetic GIO with missing unit weight, verify the incomplete-weight warning and the unknown calculated/effective display in automatic mode. A manual override must display the entered amount while leaving the calculated value unknown and retaining the warning. Reset and refresh to restore the unknown effective value. Try negative, blank and over-precision values on an unlocked document. Native validation may prevent the click; the targeted test also checks an explicit invalid POST returning HTTP 400 with `invalid_weight`. Confirm the previous saved weight remains.
4. With an account lacking `order.change_gio`, confirm the control is absent and the endpoint denies a weight write with HTTP 403. With `order.change_gio` but no object access, the equivalent request is HTTP 404. On a pre-existing locked synthetic GIO, the form is absent and a POST with an otherwise valid session and CSRF token is HTTP 409 with `locked`. The targeted real HTTP test verifies locked and out-of-scope requests and CSRF rejection. When cookies expire or CSRF is rejected, the UI should ask the user to refresh/check sign-in. Record only the request path, status, JSON error code and prior/current weight, omitting cookies, CSRF tokens and raw request contents. The owner reported manual weight resolved. Independent browser verification **NOT RUN**.

### P1A-T09 — Direct Quick GIO rendering (PH1A-FIX-02)

1. Sign in as an active user with `order.view_order` and `workflow.view_workflowforecast` and access to a synthetic saved GIO. In a new tab paste `http://127.0.0.1:1000/order/quick_gio/?lang=fa` directly, then open `http://127.0.0.1:1000/order/quick_gio/<gio_id>/?lang=fa` directly. Repeat with `?lang=en` and refresh both routes. Use the portal language menu to match the browser's persisted language to each case. Each document GET must return 200. The sidebar, logo, page body and **سند و اقلام / Document and items** must render on the first direct visit, without a 500. In the inspector check `body#kt_app_body` with `data-kt-app-layout="dark-sidebar"`. The isolated HTTP test establishes the cold process state independently of browser navigation.
2. At desktop width, verify the Persian RTL picker at the right and **اطلاعات سند / Document information** with date, description and rows at the left. At mobile width the picker and form stack and the table remains usable. In each language the registration explanation sits above the picker. The physical-stage explanation, **Upcoming GIO orders** and **Shipment consolidation planner** appear in that order below the grid at full width. Check that the saved page still shows its document ID, recorded group badge and weight; use the existing partial-success fixture from P1A-T08 if available. Refresh should preserve the presentation.
3. Use a second active account with `order.view_order` and without `workflow.view_workflowforecast`. Repeat the direct create GET in both languages. Expect 200, the portal shell, picker and its explanation. Both report panels and their gated physical-stage explanation must be absent. Direct visits to `http://127.0.0.1:1000/order/quick_gio/planning/` and `http://127.0.0.1:1000/order/quick_gio/consolidation/` must return 403 for this account.
4. As a Packing workflow assignee with reporting permissions, open `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` for an editable first-stage synthetic draft. In **جزئیات پکینگ / Packing details** the picker and form retain their operational layout and the two reporting panels follow it. **نمای کلی / Overview** hides both panels; returning to **Details** restores them. Record the Quick GIO and Packing observations separately. **NOT RUN**.

### P1A-T01–T08 — Phase 1A operational regression

1. **P1A-T01 — Quick GIO picker and pages.** With an active GIO creator (`order.add_gio`, `order.add_gioitem`) whose scope is restricted, open `http://127.0.0.1:1000/order/quick_gio/`, tab **سند و اقلام / Document and items**. Use in-scope synthetic foreign orders at sales approval, trade approval and payment, plus an eligible order assigned outside scope. In the selectable-order panel inspect **Order, Part number, Total quantity, Available, Currency, Select**. Search by an order number or part number and clear the search. With 11 or more visible eligible synthetic records, select page size 10, advance and return. The AJAX POST to `http://127.0.0.1:1000/order/quick_gio_datatable/` returns 200 on each page. Only the in-scope current eligible trade/payment rows appear, with no duplicates between pages. For a quantity fixture of `1,234,567.5` with `1,234,000.25` usable, compare the display and the raw `data-max-qty="1234000.25"` on **افزودن / Add** via the inspector. Click **Add** and verify that the pending form uses the numeric cap. If an existing synthetic fixture has a lower conservative selection capacity, verify the displayed Available and raw cap both use that lower number. Searching for only the sales-stage or out-of-scope order returns no rows. **NOT RUN**.
2. **P1A-T02 — Quick GIO create and capacity.** At the same URL use a separate in-scope 100-unit trade-approved order. Click **Add** and in **اطلاعات سند / Document information** complete the GIO date and optional description. In **ردیف‌های آماده ثبت / Rows pending save** reduce quantity to 40 and click **ثبت تغییرات GIO / Save GIO**. Follow the saved document URL `http://127.0.0.1:1000/order/quick_gio/<gio_id>/`, then refresh and verify one saved row of 40. In a separate new GIO the picker offers 60. Try a quantity of 61 before saving 60. The excess is rejected with no saved row, and 60 saves and survives refresh. An attempt to add the same order twice to one document is rejected. Use the existing HTTP regression for a duplicate or excess rejected by UI controls before submission. **NOT RUN**.
3. **P1A-T03 — Return retains allocations.** Use a separate synthetic trade order with 40 of 100 already allocated. Have the authorized workflow operator return it to Sales approval in the existing order workflow. In `http://127.0.0.1:1000/order/quick_gio/<gio_id>/` refresh, inspect **Document rows** and search the picker by that number. The saved row stays at 40 and the picker omits the returned order. Open its pencil modal and attempt 41. The increase fails and refresh confirms 40. New registration is rejected until the workflow is eligible again. The server-side rejection for an unavailable order is covered by the dedicated tests. **NOT RUN**.
4. **P1A-T04 — Quick Packing remains physical-stage only.** Use a separate in-scope 100-unit Trade approval order with an active GIO allocation of 40 and no Packing. Sign in with a Packing workflow creator (first workflow group or its authorized admin) and open `http://127.0.0.1:1000/order/quick_packing/`. Search the order selector in **جزئیات پکینگ / Packing details**. It is absent at Trade approval. Move the synthetic order through the existing workflow to Payment / PACKING / GIO. Refresh, select the order, fill the document's **نوع حمل / Shipment type** and set the pending row quantity under **Selected Items**. **Save Packing** must persist at most 40. Try 41 before saving 40. Reopen `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` to check the saved quantity. An order before the physical stage or a quantity over capacity must be rejected server-side in the Packing regression tests. **NOT RUN**.
5. **P1A-T05 — Legacy GIO modal and locks.** At `http://127.0.0.1:1000/order/gio/view/<gio_id>/`, use the plus beside the document rows for an existing unlocked synthetic GIO and the pencil on a saved row to edit it. The form actions are `http://127.0.0.1:1000/order/gioitem/view/` and `http://127.0.0.1:1000/order/gioitem/update/<gioitem_id>/`. Use Order and Quantity; select an in-scope Trade approval order under its capacity and save as a user with `order.change_gio` plus `order.add_gioitem` for add or `order.change_gioitem` for edit. Refresh to confirm the saved number. Sales-stage, duplicate, excess and locked-document writes are rejected. Use a pre-existing synthetic locked GIO and leave its saved rows untouched. **NOT RUN**.
6. **P1A-T06 — Legacy Packing modal and increase.** As an assignee with edit access to a first-stage synthetic Packing, open `http://127.0.0.1:1000/order/packing/view/<packing_id>/`. Use plus beside Packing rows, then the saved row's pencil. The form actions are `http://127.0.0.1:1000/order/packingitem/view/` and `http://127.0.0.1:1000/order/packingitem/update/<packingitem_id>/`. Use Order and Quantity; on a 100-unit payment-stage order with 40 already allocated to GIO, save 30 and refresh. An increase to 41 or new selection at the earlier trade stage is rejected. Existing transferred rows retain their current lock behavior. **NOT RUN**.
7. **P1A-T07 — Role isolation.** Revisit the Quick and legacy GIO URLs as an active user with `order.view_order` and no GIO or row write permissions. A write to a synthetic draft must fail and refresh must show no new row/document. With no `workflow.view_workflowforecast`, Planning and Consolidation and the paragraph about the physical date are absent, while the picker explanation is still displayed. Direct GET of `http://127.0.0.1:1000/order/quick_gio/planning/` and `http://127.0.0.1:1000/order/quick_gio/consolidation/` returns 403 for this account. A user outside the Packing create workflow gets 403 at `http://127.0.0.1:1000/order/quick_packing/`, its planning and consolidation URLs, and cannot write Packing rows. Verify rejected requests via Network or the corresponding automated negative tests when the UI prevents submission. **NOT RUN**.
8. **P1A-T08 — Layout, bilingual explanations, reports and saved header.** With `order.view_order` and `workflow.view_workflowforecast`, open both Quick GIO URLs, testing the portal language menu in Persian and English at desktop and mobile widths. In Persian desktop, the selectable-order panel is on the right and Document information on the left. At mobile width they stack. The first explanation is above the picker. The second explains Payment / PACKING / GIO dates and sits below the operational grid, above **Upcoming GIO orders** and **Shipment consolidation planner**. Check readable RTL Persian and English labels, usable tab order and a table that scrolls within its panel when needed. In Planning use the readiness window, From/To Gregorian dates, order or SKU/part, supplier/brand, stage, usernames, transport, sort, Delayed/Incomplete, **Apply filters** and **Reset**. In Consolidation use **Days to wait** (default 3, valid 0–90), **Group by**, supplier/brand/transport/order and **Compare**, then **Reset**. A horizon of 91 is invalid. Planning results follow stored physical-stage dates, show the existing unknown/empty state where applicable and offer no allocation control. The existing Planning and Consolidation GET fragments for GIO and Packing are read-only and have no external side effects. On `http://127.0.0.1:1000/order/quick_packing/<packing_id>/` verify the panels follow the operational split in **Packing details** for an editable first-stage draft, and **Overview** hides both while showing existing document and item summaries. On an existing synthetic GIO with one persisted success and another planned pending group, refresh and check the warning **ارسال بخشی از گروه‌ها**, badge **1** on **Recorded documents**, and the existing calculated/effective weight in kg. Use an existing authorized fixture for that status and do not send to create one. Historical assistant browser verification **NOT RUN**.
