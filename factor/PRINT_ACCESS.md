# Invoice and quotation print access

**INT-MEJOMBA-01-FIX-02 · 2026-12-24 · NOT RUN — OWNER EXECUTION REQUIRED.** This corrects the former unrestricted ID lookups. The [integration checklist](../docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) supplies the synthetic documents and roles. No new UI, migration, seed, worker or dependency.

## INVOICE-PRINT-ACCESS-01

**2026-12-26 · Owner-approved policy change · Supervisor review pending.** This supersedes the invoice role and bulk rules in INT-MEJOMBA-01-FIX-02. The historical technical evidence and quotation contract remain applicable to their respective revisions. The implementation uses the verified mejomba_dev base 2e8270ccade49c999fa43f0c0fee82dde52116af and matching backup backup/pre-invoice-print-access-01-20261226-2e8270cc on invoice-print-access-01.

The original print lookup used Factor.get_qs with q='all'. That removed the list filter but still imposed stage, financial approval or assignment rules. Bulk printing also intersected the operational list and role querysets. The [invoice print policy](views.py) checks active membership in accounting_user, accounting_admin, wh_user or wh_admin directly. A second group can take precedence in base_group without removing this print grant.

| Role | FIX-02 invoice access | INVOICE-PRINT-ACCESS-01 |
| --- | --- | --- |
| accounting_user, accounting_admin | Financial approval plus an accounting stage or assigned checker | Every nondeleted invoice |
| wh_user, wh_admin | Warehouse stage or assigned warehouse user | Every nondeleted invoice |
| Sales | Existing object scope | Existing object scope |
| Trade, office, bazar, superuser | All nondeleted invoices in direct scope | Same direct scope |
| Other restricted roles | Denied | Denied |

The four approved groups can print draft, sales approval, warehouse assignment, collection, final check, dispatch, delivery approval and completed invoices. Neither financial flag, creator, editor, checker, warehouse user nor assigned workflow user limits the grant. It applies to legacy, modern, permit, bulk, internal context and QR requests. The modern view reuses the guarded context and QR links recheck the session. No new UI. Existing profile selection, currency, totals, layouts and QR generation remain in place.

Approved bulk requests check all IDs against the nondeleted print scope. Other roles still need both the list and model scopes, then the guarded single-document check. A missing, deleted or unauthorized ID denies the batch with 403 before building contexts. Empty, malformed, duplicate, nonpositive, out-of-range or oversized requests return 400. The limit is 30. Single requests reject an invalid or inaccessible ID with 404 before profile selection. Invalid buyer profiles return 400 on price documents. Exit permits remain profile independent. Anonymous sessions redirect to login. An inactive account reaching a guarded view receives 403.

Factor.get_qs, the list, workflow constants, forms, editing, financial approval, assignment, deletion, submission and quotation access retain their existing rules. The policy changes no data, permissions, migrations, services, dependencies or images. A print grant does not make an invoice discoverable in the list. Existing document rendering still needs the data required by that print layout, including a quotation and currency for totals.

### Owner verification

Static review covered Python syntax, URL routing, the print and operational authorization paths and the documentation diff. The [regression matrix](../docs/scheduling/TEST_MATRIX.md#invoice-print-access-01) records the cases. No project tests or manual checks ran. Use the existing isolated PostgreSQL QA environment with the review checkout mounted, migrations enabled and a fresh dedicated test database. Record the revision, counts and teardown. Require zero failures, errors and skips. The private owner command targets the review commit.

```bash
python3 -B ~/.local/state/micmod-forecast-qa/run_invoice_print_access_01.py
```

The equivalent Django command inside the verified QA environment is

```bash
python manage.py test -v 2 --noinput factor.test_modern_print factor.test_legal_profile_print micmod_base.test_legal_profile_print factor.test_supply_schedule.InvoiceSupplyTests.test_ajax_permissions_language_and_read_only
```

### Manual acceptance · NOT RUN

Use the authorized private portal at http://127.0.0.1:19081. Sign in at /account/login/ separately as each of the four groups. Use known synthetic invoice IDs from all eight stages, including an unassigned draft and completed invoice with different approval flags. Use a buyer with a base name and profile 0, one numeric SKU, quantity 2, price 50 and total 100 RMB. Prepare an inaccessible quotation and a deleted invoice. Record role, stage, flags, viewport, outcome and any missing fixtures as BLOCKED.

1. At /factor/list/ record which invoices the user can see. Keep the existing filters. Use direct URLs for IDs absent from the list. For each stage open /factor/factor/print/<I>/?action=factor_print&legal_profile=0. Check the F number, date, seller, buyer identifiers, item, unit price, quantity, total and terms. In the print drawer switch from the base buyer to profile 0 with the apply button. Only the displayed buyer changes. Confirm 400 for profile 9.
2. Open /factor/factor/print/modern/<I>/?legal_profile=0. Check the A4 header, buyer and seller panels, line table, currency and totals against legacy. Use the settings drawer to switch profiles and follow the legacy link. Decode the QR locally and compare its full URL, ID and profile. Open the decoded link as the authorized user, a restricted user and an anonymous visitor. Expect 200, 404 and login. Check 400 for profile 9. Repeat with a Rial fixture and verify the existing Toman conversion.
3. Open /factor/factor/print/<I>/?action=wh_exit_permit. Check the line, code, quantity, unit, existing location option and print button. Verify the permit has no buyer profile selector. Check the print preview on all three pages at English LTR 1440 px and Persian RTL 375 px. Require readable controls and intact RTL document text, no clipping or toolbar in print.
4. In /factor/list/ use the row checkboxes and bulk print button. For hidden IDs replay a valid same-session POST to /factor/factor/bulk-print/ with the CSRF token and repeated ids for the completed invoice and draft. Keep the current q filter. Check the order, document count, grouped buyer profile selector, totals and print-all action. A mixed deleted or missing ID must produce 403 and no pages. Duplicate IDs, 31 IDs or invalid profile selection must return 400.
5. Check deleted IDs on all single routes and the QR target for 404. Verify inactive or anonymous sessions receive no invoice content. Repeat the existing Sales, Trade, office, administrator and restricted checks below. Open /micmod_base/quotation/print/modern/<Q>/?legal_profile=0 and confirm the same quotation access as before. Compare the original /factor/list/ and /factor/view/safe/<I>/ permissions, visible edit and workflow controls, flags, assignments and totals. No document changes or submissions should result from printing.

## Historical FIX-02 authorization contract

`factor/views.py::print_view` and `micmod_base/views.py::print_view` require login and an active user. They resolve the requested document inside the established scope before reading profiles, line items, prices, terms or totals or constructing forms. Modern print delegates to the same functions with `context_only=True`. A QR contains the modern URL and selected profile. Opening it repeats the authorization check for the current session.

- Invoices use `Factor.get_qs(request, lst=False, q='all')` in `factor/models.py`. The keyword override isolates document access from list POST filters. The default still reads the list mode. Nondeleted invoices are available to Trade, office, bazar and superusers. Warehouse uses the existing permitted states or assigned `wh_user`. Accounting requires financial approval and a permitted state or assigned checker. Sales uses the object manager. Other base groups receive an empty invoice queryset unless the user is a superuser.
- Quotations use `Quotation.objects.get_access_object(user, q='all', lst=False)`. The shared manager admits nondeleted records through creator, editor, team or workflow involvement, model-specific direct access or superuser status. Sales invoices use the equivalent invoice manager. Direct quotations remain printable within scope. The quotation list excludes direct quotations and may narrow results further. Detail and list views retain their existing policies.
- Anonymous requests redirect to login. Inactive users reaching the view receive 403. Missing, deleted, malformed or out-of-scope documents return 404 before profile validation. An authorized invalid profile returns 400. Warehouse exit permits retain their existing profile-independent layout.
- Bulk POST requires each ID to pass the existing intersection of list and model querysets, then calls the guarded context builder. A foreign ID denies the batch with 403. Invalid or duplicate IDs and batches above 30 return 400. The selected buyer profile is shared per customer. Review any caller depending on wider detail or list access before approving rollout.

## Historical FIX-02 portal steps

Use **http://127.0.0.1:19081**. Sign in at `/account/login/` as `qa_int_sales`. Use the manifest's invoice and quote IDs for `<I>` and `<Q>`. Check the existing print links from `/factor/view/safe/<I>/` and `/micmod_base/quotation/view/<Q>`, then open the direct URLs.

| Workflow | URL |
| --- | --- |
| Invoice | `/factor/factor/print/<I>/?action=factor_print&legal_profile=0` |
| Warehouse | `/factor/factor/print/<I>/?action=wh_exit_permit` |
| Modern invoice | `/factor/factor/print/modern/<I>/?legal_profile=0` |
| Quotation | `/micmod_base/quotation/print/<Q>/?legal_profile=0` |
| Customer | `/micmod_base/quotation/print/customer/<Q>/?legal_profile=0` |
| Expert | `/micmod_base/quotations/print-view/<Q>?legal_profile=0` |
| Modern quotation | `/micmod_base/quotation/print/modern/<Q>/?legal_profile=0` |

1. On each price document select the base buyer and then profile 0 in the print toolbar. On the modern pages expand the print settings drawer, choose the buyer profile and apply it. Check the buyer name changes from QA base customer to QA legal profile. Verify the legal identifiers, address, seller, document number, date, quotation expiry, the numeric manifest `print.sku` and QA-PRINT-PART, quantity 2, price 50 and total 100 RMB. Confirm the document notes, invoice terms and existing customer and expert options. Refresh and switch between modern and legacy. The selected buyer and totals must persist. Replace the profile with 9 and expect 400. Check the print preview for visible line items and totals, intact RTL text and no clipped controls at 1440 LTR and 375 RTL.
2. On each modern page scan the QR with a local decoder. Compare the full loopback URL, ID and profile with the page. Open the decoded URL as Sales, then in separate anonymous and `qa_int_restricted` sessions. Expect login and 404 respectively. Repeat all direct URLs as restricted, including an invalid profile. No customer name, line data, totals, QR or form may appear.
3. As `qa_int_warehouse` open the assigned exit permit. Verify the order line and quantity with no customer-profile selector. Check the invoice as `qa_int_trade` and both documents as `qa_int_admin`. The warehouse and Trade accounts have no quotation assignment in this fixture. Expect 404 on those quotation URLs.
4. As Sales use the row checkboxes and bulk print in `/factor/list/` and `/micmod_base/quotations/list`. Check the customer selector and both quotation styles. Verify POST to `/factor/factor/bulk-print/` and `/micmod_base/quotation/bulk-print/`. Repeat the request with a valid CSRF token as restricted and expect 403. A batch including an inaccessible ID must return no partial document. Record each result separately.

The existing legal-profile suites and `factor.test_modern_print.DocumentPrintAccessTests` cover authentication, ownership, direct quotations, warehouse assignment, profile errors, context-only calls, QR targets, mixed batches and totals. The image and physical scans remain separate owner gates.

## INT-MEJOMBA-01-FIX-06

The owner reported three errors in `DocumentPrintAccessTests` when the alphanumeric test SKU reached the inquiry Item FK. Normal `Item.save()` assigns the new ID as a string, the SKU form disables edits, and the import path supplies the same code for ID and SKU. The fixture now mirrors this relation without changing the model or form. The private lab keeps QA-100 for Packing searches and uses a separate numeric SKU for printing. The six single-profile errors and failures came from unrestricted mocks that let `get_object_or_404` follow a fabricated default manager. Both profile suites now assert the actual scope and key. Direct, bulk, profile, access-denial and QR checks remain required. No new UI. **NOT RUN on FIX-06.** [Owner procedure](../docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06)

## INT-MEJOMBA-01-FIX-13

The owner completed the integrated technical gates. Manual QR scans, print preview and access checks are **DEFERRED BY OWNER**. Use [the post-merge private-system checklist](../docs/scheduling/INT-MEJOMBA-01-PORTAL.md) with authorized IDs from the restored copy. Invoice 2 and quotation 2 were synthetic rehearsal IDs only. Record the installed qrcode version, profile, decoded URLs and authorization outcomes separately. The historical FIX-02 and FIX-06 pending status predates the accepted technical evidence.

## qrcode pin maintenance

**DEFERRED BY OWNER.** The owner verified qrcode 7.3.1 in the rehearsal image, with pip check and SVG generation passing. The two requirements pins, 7.3.1 and 7.4.2, remain a separate compatibility decision. Record the private system's installed version and both manual scans. Confirm the supported version and reconcile the pins under separate maintenance approval. Preserve the existing no-build release policy.
