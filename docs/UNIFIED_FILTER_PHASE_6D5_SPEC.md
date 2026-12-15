# Phase 6D-5 — SKU saved views and bounded facets
Status: implementation candidate; tests pending.


### 6D-5 — saved SKU views and bounded option counts (2026-12-15)
User requested next phase after offline performance report (base 5fd237a0254e49b0c28b5e1722222be4f2509443); interpreted as approval to continue development and defer live Redis/HTTP/SQL plan/memory/security/load validation to 6D-6, not approval of deployment or final acceptance. SKU explicitly registered with existing saved API/models, no migration. Store definitions only (no inventory values, IDs or mutation payloads), role-specific filters and symbolic dates, safe common native columns and page sizes 10/25/50/100/500; hidden id allowed only as sort alias, no cost, computed stock/weight or row-action columns. Revalidate sharing and role loss. Use existing common saved controls/owner API and accepted draw snapshots; no new grants. URL priority and schema-sensitive package mode restore via one-shot same-tab history with native state and first page; ordinary mode changes retain old native reset. Unmarked legacy controls unchanged; marked bulk remains disabled.
Facet endpoint uses authorized scope, original native search and typed predicates; remove only own condition; technical yes/no counts when no stock conditions; after explicit stock condition, count five stock groups in one bounded snapshot/reservation evaluation, including missing rows. Invalid combinations omit count. Do not fetch Sepidar, write stock/cache, use stored summary as online fallback, or requery reservation per option. Warehouse-option fan-out, technical cross-counts with stock, and weight-discrepancy mode facets deferred to 6D-6 pending workload/semantics review. Shared controller debounces, cancels and deduplicates accepted state, no polling or page/sort refetch. No change main, Receipt, shop, exports, or business permissions. Tests added: 8 Django and 2 browser scenarios, expected full 302 Django / 106 named browser + independent Facet / 80 visual / 16 acceptance tooling. No local execution claimed. 6D-5 implementation candidate pending regression/real browser and facet performance testing. Existing live cache, role/mutation/security, main-only preservation and final acceptance gates remain open.

## Local verification
```powershell
python manage.py test inquiry.test_unified_sku_personal_facets
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
python tools/run_unified_filter_6r_regression.py --suite browser --browser-executable "C:\Program Files\Google\Chrome\Application\chrome.exe" --report 6r-browser-local.json
python -m unittest tools.test_unified_filter_acceptance -v
```
Manual: verify save/load/rename/update/duplicate/pin/favorite/default/revoke, permission loss and explicit URL, same/cross-schema native restore, cache error/retry without false zeros, native search and CEO bulk safety, responsive and bilingual UI. For real-cache facets and performance, use dev/test environment; no operational writes other than explicit user-owned saved-filter actions. 
