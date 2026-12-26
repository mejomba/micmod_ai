# MAC-PRICE-ACCESS-01

**2026-12-26 · Supervisor review pending.** Local branch mac-price-access-01 starts at published mejomba_dev 2e8270ccade49c999fa43f0c0fee82dde52116af. The matching backup is backup/pre-mac-price-access-01-20261226-2e8270cc. The earlier [list history](ORDER_LIST_FIX.md) and [integration evidence](../docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md) retain their original results. Their MAC price exclusions are superseded here.

The list, exports and legacy GIO lookup previously treated the Order total as payment data. The Packing picker reused the Packing finance gate. Some detail pages displayed inquiry and payment information inside hidden HTML. The generic lookup accepted a field path from the URL. The change uses the five approved display values on the already authorized Order, rejects sensitive lookups and omits payment and inquiry data at the server.

## Permission matrix

| Role | Order prices before | Order prices after | Payment tools | Editing and document permissions |
| --- | --- | --- | --- | --- |
| MAC | Partial form values. List, exports and pickers withheld prices. | MAC, Trade, final, currency and full Order total on scoped records | Denied. Direct payment routes also enforce this boundary. | Existing field grants and workflow state |
| Trade | Existing Trade layout, total, payment details and export | Existing Trade layout | Allowed | Existing Trade rules |
| Superuser | Existing administrator access | Existing administrator access | Allowed | Existing administrator rules |
| Sales, Bazar and other users without MAC | Existing role-specific displays | Existing role-specific displays | No new grants | Existing rules |
| Packing finance viewer | Packing financial data under its own permission | Existing Packing finance access | No new grants | Existing document rules |

The MAC price grant follows active membership. A separate Trade role retains its existing payment grant. The list accepts buy_operator=mac, pay_operator=mac or apply_mac. Safe detail requires a MAC operator. Legacy detail requires apply_mac. The GIO and Packing pickers keep their existing Order, workflow and capacity checks. Saved lines require both document access and scoped Order access for the additional price display. The extra grant excludes deleted Orders. Shop API responses also require their existing endpoint access.

The [policy](order_list_access.py) uses the model's final_price and total_price. A nonzero explicit override takes precedence over MAC and Trade. Total uses the effective Order quantity, including MAC and Trade quantity overrides. The read-only strip shows a dash for an empty input and preserves zero. Currency comes from the Order. Packing's own saved unit price, FX settings, audit history and financial workbook columns keep their separate permissions. For MAC the existing Packing workbook adds an Order prices sheet containing one row per authorized Order. The five display values confer no price edit rights, payment access or Sepidar submission authority.

## Regression matrix

| Area | Expected result | Coverage |
| --- | --- | --- |
| Roles and filters | MAC sees the price columns. Payment filters, summaries, completion status and exports are denied. Sales, Trade, administrators and other users keep existing role gates. | test_order_list_access, test_order_list_access_orm, test_trade_payment_filters |
| List and export | Scoped rows and details agree with selected Excel and CSV. Reject private columns, nested lookups and forged payment filters. | test_datatable_export, test_trade_order_excel_orm |
| Forms and API | Read-only prices, unchanged field permissions, denied direct IDs, scoped serialized rows, no private inquiry or payment data | test_order_list_access_orm, test_packing_order_brand_categories |
| GIO | Both selectors, saved rows and modal obey Order scope. Preserve quantity, locks and Sepidar rules. | test_gio_planning, test_gio_redesign, test_gio_sepidar |
| Packing | Actual and proposal pickers use scoped prices. Financial columns and currency conversion stay restricted. | test_packing_proposals, test_packing_excel, test_quick_packing_price_visibility |
| Scheduling | Existing forecast filters, visibility and payment totals retain their expected results. | test_scheduling_portal |

The [views](views.py), [forms](forms.py), [serializers](serializers.py), [lookups](../core/views.py), [exports](datatable_export.py), [Packing picker](packing_proposal_views.py) and [shared display](templates/order/partial/order_prices.html) implement this policy. No schema, seed, worker, dependency, image or deployment changes are needed.

## Integration review · 2026-12-26

The local branch `mac-price-access-01-integration` combines published mejomba_dev `e44cf7d0c62459c9e6d54ef306c22e8100f16be0` with the original MAC commit `1fe4e9a4f98a6bb6f37072980d54d1cc5fa8f9a5`. The [invoice print policy](../factor/PRINT_ACCESS.md#invoice-print-access-01) and the MAC application and test files retain their respective parent versions. The merge had no conflicts. The backup `backup/pre-mac-price-access-01-integration-20261226-e44cf7d0` points to the published parent.

Static review traced each price display to the existing list, detail, picker, document or API scope. The model calculates the full Order value. The price projection adds no payment fields or edit grants. The existing Trade and superuser payment rule, separate Packing finance checks and field permissions still apply. The private runner below targets the integrated revision and retains the 25 MAC regression modules. Project tests and manual acceptance for this revision await owner execution. Supervisor review precedes publication.

## Technical verification

The following local results belong to the original MAC checkpoint.


Local Python passed 23/23 checks across order.test_order_list_access, order.test_trade_payment_schedule and order.test_gio_weight_math. Python syntax, template block nesting, dialog JavaScript syntax for both payment states, Packing proposal JavaScript and git diff --check passed. The host lacks Django. PostgreSQL, actual template rendering and browser checks are pending. The owner-only runner uses the existing internal QA network and local image with read-only application source, a fresh dedicated test database, normal migrations and teardown verification.

```bash
python3 -B ~/.local/state/micmod-forecast-qa/run_mac_price_access_01.py
```

The equivalent Django suite in the isolated QA environment uses _keenthemes.settings. Verify the fresh target and require zero failures, errors or skips and successful teardown.

```bash
python manage.py test -v 2 --noinput \
  order.test_order_list_access \
  order.test_order_list_access_orm \
  order.test_datatable_export \
  order.test_order_list_brand_packaging \
  order.test_order_list_packing_links \
  order.test_order_detail_packaging \
  order.test_order_cancellation_save \
  order.test_trade_payment_filters \
  order.test_trade_payment_schedule \
  order.test_trade_payment_schedule_orm \
  order.test_trade_order_excel \
  order.test_trade_order_excel_orm \
  order.test_gio_planning \
  order.test_gio_redesign \
  order.test_gio_sepidar \
  order.test_packing_proposals \
  order.test_packing_excel \
  order.test_packing_order_brand_categories \
  order.test_quick_packing_price_visibility \
  order.test_quick_packing_document_permissions \
  order.test_quick_packing_brand_datatable \
  order.test_quick_packing_workflow_row_edit \
  order.test_packing_currency_conversion \
  order.test_packing_change_history_scope \
  order.test_scheduling_portal
```

## MAC-PRICE-ACCESS-01-FIX-01 · Owner verification pending

The owner ran the 25 modules on integration commit `80063f6111dd5ae4dda5b8f632c5ee4bbd1ca4b3` with PostgreSQL 19 and a fresh test database. The private `mac-price-access-01-cae_ezp6/clean.log` records 337 tests, one failure, 12 errors and verified teardown. These results belong to the baseline. Both corrected gates and manual acceptance are **NOT RUN**.

| Regression | Diagnosis and required result |
| --- | --- |
| [MAC exports](test_datatable_export.py) | Closing the consumed Excel response signaled request completion inside the test transaction. The CSV session lookup, restricted export check and ten subsequent errors all reported a closed connection. Use the existing test-only signal guard during cleanup. Require closed responses, workbook cleanup, matching five price values in both formats, one scoped row, no private fields and the original 400 and 403 denials. |
| [Detail scope](test_order_list_access_orm.py) | The first failing POST was the safe route. Both detail routes support POST. The scoped lookup raises Http404 during setup. The [global error handler](../_keenthemes/urls.py) uses a [GET-only template view](../_keenthemes/views.py) that returns 405 for POST. Require 404 for unauthorized GET, Http404 at the view boundary for an unauthorized draft POST and HTTP 405 with GET, HEAD and OPTIONS in Allow for each route. Compare all stored Order fields after both write attempts. Keep the existing stage and field assertions. |

Run the owner command above. It streams progress and prints the exact private paths for `focused.log` and `clean.log`. Require two focused passes and verified teardown before the 337-test suite starts on another fresh database. Require zero failures, errors or skips and verified teardown for both. The private runner records separate result files. Code, configuration, migration, seed and worker behavior are unaffected by this test correction.

### FIX-01 manual checks · NOT RUN

There is no new UI. Use the private fixtures and roles below. Record the browser, viewport and actual result for each case. Mark missing fixtures BLOCKED.

1. At http://127.0.0.1:19081/order/list/ sign in as MAC and search for A. Expand the row and select the five price columns in the existing export controls. Download Excel and CSV consecutively. Both must show 8.50, 7.25, 9.75, USD and 39 for A alone. Check that the next search works and that payment and inquiry values stay absent.
2. Open http://127.0.0.1:19081/order/view/safe/<A>/ and http://127.0.0.1:19081/order/view/<A>/. Compare the read-only strip below the forecast with the downloads. Check the existing stage-specific edit permission. Open both URLs for B and require 404. On the isolated fixture only, use the authenticated browser's Network tools to send a CSRF-valid draft POST with the current version and a different MAC price to each B URL. Expect 405 with GET, HEAD and OPTIONS in Allow. Reload B as an authorized reviewer and verify the original price, version and workflow.
3. Check the same controls in English LTR at 1440 px and Persian RTL at 375 px. Require readable labels, intact layout and working document links. Record each result separately from the owner test logs.

## Manual acceptance · NOT RUN

Use the authorized private portal at http://127.0.0.1:19081 with the reviewed source mounted. Use synthetic data and separate MAC, Trade, Sales, administrator and ordinary viewer sessions. Record role, browser, viewport, case and PASS, FAIL, BLOCKED or NOT RUN. Use a MAC user with Order read access and existing GIO and Packing document access, without Packing finance membership. Use an Order A with buy_operator=mac, apply_mac enabled, Trade price 7.25, MAC price 8.50, explicit final 9.75, effective quantity 4 and USD. Include a payment of 12.34 and a distinct private inquiry. Use an outside Order B with no MAC operator or apply_mac. Include an eligible GIO selection and a separate Packing-ready Order with active GIO capacity. Substitute the fixture IDs below. Use an existing saved GIO line and a draft Packing with an actual row and a proposal. Verify the document user can access each document independently.

1. Open http://127.0.0.1:19081/order/list/ and search for A. Check MAC price, Trade price, final price, currency and Order total alongside the forecast columns. Expand the row. The values must be 8.50, 7.25, 9.75, USD and 39. Search for B and verify absence. Inspect /order/list/datatable/ in Network. No payment summary, amounts, schedules, indicators or inquiry data may appear.
2. Select the five price columns in the existing export panel. Download Excel and CSV. Compare the scoped rows with the table. Submit a forged payment_complete filter and a total_paid column to /order/list/datatable/ and /order/list/export/. Expect 403. A forged restricted export selection must fail. /order/list/trade-excel/ must deny MAC.
3. Open http://127.0.0.1:19081/order/view/safe/<A>/ and http://127.0.0.1:19081/order/view/<A>/. Check the read-only strip below the forecast panel. Confirm GIO and Packing tabs still work. Inspect page source for the private inquiry, payment amount, payment tab and history. All must be absent. Open both URLs with B and expect denial. Check that the existing stage-specific MAC price input is editable only with its original grant.
4. Open http://127.0.0.1:19081/order/quick_gio/<gio>/ and http://127.0.0.1:19081/order/gio/view/<gio>/. Check the picker, saved row and pencil dialog at /order/gioitem/update/<line>/. Search for A in the legacy selector. Inspect /core/select2/order/order/order_title/?view_name=order_in_gio_item&q=<A>. Require the five values, the existing quantity and no total_paid, remaining_amount or can_gio. B must yield no results. A linked row outside Order scope must omit the prices. Verify locked rows remain locked and MAC cannot submit to Sepidar.
5. Open http://127.0.0.1:19081/order/quick_packing/<packing>/ and http://127.0.0.1:19081/order/packing/view/<packing>/. Check the Order prices column, expanded details, saved rows, proposals and edit dialog at /order/packingitem/update/<line>/. Compare the values to the Order. Verify the same scope in /core/select2/order/order/item__part_number/?view_name=packing_item_order_select2&q=<A>. The workbook at /order/quick_packing/<packing>/?export_excel=1 must show only authorized Orders on the price sheet. Verify absence of Packing FX controls, financial history and invoice value columns for this user.
6. Repeat with missing MAC price, zero, a Trade fallback and a missing currency. Compare the same dates, readiness, quantities and document links in English LTR at 1440 px and Persian RTL at 375 px. Require readable labels, wrapping without overlap and working controls. Compare Trade and administrator payment tools, Sales restrictions and a separate finance viewer's existing access. Verify direct access to /order/payment/list/ and /order/select2/inquiry/ is denied for MAC. Confirm no writes, forecast refresh jobs or external submissions from these reads.

7. As an active accounting or warehouse member, open /factor/factor/print/modern/<I>/?legal_profile=0 for an unassigned completed invoice. Verify the selected buyer and total. As MAC alone, verify the existing restricted invoice response. Follow the [invoice checklist](../factor/PRINT_ACCESS.md#invoice-print-access-01) for the other print paths.

## Rollback

For this integration review, return the private test mount to the published invoice revision e44cf7d0c62459c9e6d54ef306c22e8100f16be0. Keep both review branches. If later published, revert the integration merge against its first parent on a separate review branch to retain the invoice fix. No migration reversal or data recovery is required.
