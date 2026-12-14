# Phase 6C-2 — پیش‌فاکتورها / ماتریس حفظ امکانات و پذیرش

مرجع عملکرد پیش از مهاجرت: 3e845028f552c3c58c904d5310fa9b89cd5a3b5c. مرجع پذیرفته‌شده قبل از 6C-2: f4603cb53f7b3bcdd05976c7df25e2f959f739fd. مرجع بصری Phase 2 Order. ماتریس Q-01–15 در [6R audit](UNIFIED_FILTER_PHASE_6R_PARITY_AUDIT.md) مبنای کامل است؛ هیچ ردیف حذف نشده. پذیرش 6R-6 به گزارش کاربر، 6R-7 تست‌ها OK به گزارش کاربر. در این فاز تنها list اصلی و قرارداد مشترک تاریخ/ذخیره/شمارش گسترش می‌یابد.

| ID | قابلیت و شواهد مبنا | نقش | قبل / بعد هدف | تست و معیار | نتیجه |
|---|---|---|---|---|---|
| Q-01 | active — Quotation.get_qs / legacy link | نقش قبلی | همان q و scope | pinned parity, UI | PENDING |
| Q-02 | sales_user — همان | همان | بدون تغییر | pinned parity | PENDING |
| Q-03 | is_inquiry | همان | وضعیت واقعی استعلام | pinned parity | PENDING |
| Q-04 | not_over | همان | مستهلک نشده، بدون تغییر SUM/join | pinned parity, fractional | PENDING |
| Q-05 | q تاریخی خارج toolbar | همان | بدون ذخیره/facets، لینک قدیمی باقی | validate, UI | PENDING |
| Q-06 | trade special list | trade | unmarked قبلی؛ marked intersection | ORM و facet scope | PENDING |
| Q-07 | نمای تأیید — template | مدیر فروش/Superuser | بدون تغییر | render, live | PENDING |
| Q-08 | ایجاد پیش‌فاکتور | همان | بدون تغییر | render, live | PENDING |
| Q-09 | گزارش کار و تقویم/Modal | همان | بدون تغییر | render, live | PENDING |
| Q-10 | ستون/آمار ردیف | همان | بدون تغییر | frozen columns, live | PENDING |
| Q-11 | تعامل استعلام | همان | بدون تغییر | live | PENDING |
| Q-12 | ایجاد فاکتور | همان | بدون تغییر | live | PENDING |
| Q-13 | جدول/جستجو/export | همان | visible pk, hidden id، اندازه 6/10/15/50/-1 | initialize, native | PENDING |
| Q-14 | چاپ گروهی | همان | accepted q، انتخاب بین صفحات | print regression, browser | PENDING |
| Q-15 | چهار شرط افزوده 6C-1 | همان | بدون تغییر | ORM, schema | PENDING |
| Q-16 | created_date DateTime | فعال | تاریخ ثابت inclusive civil تهران، نسبی گذشته | boundary, validation | PENDING |
| Q-17 | expiration_date DateField | فعال | تاریخ ثابت inclusive، نسبی گذشته/آینده next3/next7 از فردا، null با بازه ناسازگار | ORM, browser | PENDING |
| Q-18 | تقویم مشترک | فعال | یک popup و چهار فیلد | browser, live RTL/LTR | PENDING |
| Q-19 | Saved Filters | فعال | API مشترک، صفحه مستقل، default/share/revoke، pk واقعی | saved tests, live | PENDING |
| Q-20 | Facets/quick | فعال | چهار شرط مستقیم، self-exclusion، تقاطع scope و native | counts, malformed/CSRF, browser | PENDING |

تفاوت تاریخی q-only و marked حفظ شده؛ count آینده‌نگر در scope مجاز با متن توضیحی. بازه انقضا بدون تاریخ با شرط تاریخ همزمان رد می‌شود، به جای تعریف تجاری جدید. تاریخ‌های نسبی هنگام اجرا resolve می‌شوند؛ UTC/Tehran برای ایجاد و Date بدون timezone برای انقضا. فیلترهای نسبی symbolic هستند، بدون migration. هیچ تغییر در گزارش کار، چاپ، عملیات استعلام، قیمت یا گردش کار. مسیر exceptional q مانند pay/delivery/all خارج از چهار انتخاب قابل ذخیره نیست. بنچمارک HTTP و بهینه‌سازی materialization همچنان معوق؛ هزینه Facets باید روی دیتای تست واقعی بررسی شود.

## آزمون
- Django full: 243 expected (235 + 8); browser 66 named + facet suite. Runner موجود، همان دستور --suite django/browser با report. تست ابزار 6R-7 نیز مستقل اجرا شود.
- قبل از پذیرش [قالب JSON](UNIFIED_FILTER_PAGE_ACCEPTANCE_TEMPLATE.json) برای همه Q-01–20 تکمیل شود، گزارش هر دو suite از HEAD یکسان، محیط و شواهد واقعی، تأیید کاربر؛ سپس checker. تغییر مشترک adapter/date helper نیازمند regression چهار صفحه و پذیرش عملی بخش‌های متاثر است. موارد باز 6R مستقل ثبت شده و باید در صورت اثر تعیین تکلیف شوند.


### 6C-2R — live acceptance corrections
User reported three blocking defects after 243/243 Django in 35.308s and 66/66 browser + facet suite PASS on 7f364f32875ca266a77efd0049162255419c75d8 (2026-12-13); no live acceptance granted. Removing one of several conditions can take ~120s on live data, Jalali popup at bottom with poor styling, English translations absent after language change. Source-confirmed: missing trade-payment-filters.css in quotation and factor (base fixed-position/grid styles); simple-list language captured once, unlike Order event handling; full object materialization in quotation legacy scope and repeated facet counts. Keep scope boundary as PK SQL subquery preserving existing not_over HAVING, direct fields with the original marked distinct retained, narrow distinct count when safe, skip timing display annotations in facet, single aggregate for all facet projections. No change to manager, workflow, row rendering, authorization, print or report. Add base CSS before workspace calendar override on both affected pages. Opt-in in-place language translation for quotation labels, values, active chips, status, scope hint and calendar; no reload or state mutation. Existing order language handler remains unchanged. Browser tests check real popup layout and live language switching. Two new Django methods and two browser scenarios expected 245 and 68 + facet. Prior runtime reports apply only to old SHA; new tests/benchmark and practical acceptance pending. Actual 120s root cause and latency improvement are not proven without real-data timing; per-row rendering N+1 remains a possible separate cost. No new business policy approved.


### 6C-2R follow-up — mode facets, calendar navigation and actual Metronic language event (2026-12-13)
User reported missing All/Active facet counts, incorrect Jalali arrows, English labels not following portal language, and Django 244/245 PASS (one failure) at 3144c2a7a260a9c4f086239f2420baff82b5b32b. The failure is the lazy-scope test counting base_group's auth membership query; isolate that property with PropertyMock and retain strict zero-query plus unevaluated queryset assertions. No scope/manager change. Actual Metronic master loads assets/lang/translate.js; unlike assets/js/app.js it never emitted dason:language-changed. Publish synchronously from the actual language menu, independent of JSON availability, with dedup and stale-result guard; tests exercise real menu selector and handler. Add legacy_mode facet group for sales_user/active with exact marked authorization and native search, all additive conditions retained, current mode matched count reused; two alternative scope counts at most, not part of the one direct aggregate. Render zero-inclusive counts on existing links and select, accepted-mode semantics unchanged. Other two q links remain intact without additional expensive counts. Calendar header six-column grid prevents wrapping, logical RTL/LTR previous/next sides and glyphs, retains direct selectors and navigation. Shared CSS/translation effects require full regression; no business rule, model, migration or dependency changes. One new Django method and two browser scenarios expected 246/70 + facet. Prior performance improvement unquantified; live acceptance remains pending.


### 6C-2R follow-up — RTL arrow geometry and personal saved views (2026-12-13)
User reports all other practical items OK after 4dfddc083d2fe0ce8a981e4dba3649eda3f62955 (including All/Active counts, language, speed and retaining active filters), with RTL arrow direction and personal-view listing still open. No new automated report or numeric latency supplied. Previous arrows were Unicode mirrored punctuation: use physical SVG chevrons with right-facing previous and left-facing next in RTL (LTR inverse), retain six-column layout, labels and actual navigation callbacks; regression inspects geometry as well as positions/click results. Current catalog lists all owned views in its select, but only pinned views have visible shortcuts. Add quotation-only personal shortcut region for valid unpinned owned views immediately after successful create/duplicate; no implicit pin/default and no duplicate if pinned. Rename/delete/pin/unpin/load share the existing manager. Catalog completeness check refreshes once if POST returns an ID absent from catalog; never repeats create. Without user's network trace, cannot prove a particular failed POST; user should confirm dropdown and visible shortcut. Existing permissions/page isolation preserved, no business models or dependencies changed. Add one API catalog regression and one browser manager scenario with quotation's real visible pk and 6-row size, incomplete-catalog response, no duplicate POST and shortcut lifecycle; existing calendar scenario strengthened. Expected 247 Django and 71 browser + facet suite, tooling 11. Runtime acceptance pending; no 6D work.


### User live confirmation and transition to 6UX (2026-12-13)
User stated all functionality works as intended at 5c2f72d4f2ae73417a13f93aeec95451a94967c5; earlier two remaining issues accepted by that statement. User supplied new visual proposals for all four pages and explicitly approved 6UX and implementation. Final automated reports for this exact SHA have not been supplied; formal 6R-7 closure remains pending. Combined 6UX-1 candidate regression and live acceptance required; see UNIFIED_FILTER_PHASE_6UX_SPEC.md.


### 6UX-1 automated evidence and explicit continuation (2026-12-13)
User supplied full logs on exact 0046d524dbb52d46e25c4bb461e6d2b464a8f142, tracked_clean true before/after both suites: Django 247/247 PASS (36.281s, 2026-12-13T09:26:33.761960Z), browser 76/76 PASS (28 Order, 18 Bazar, 10 Factor, 13 Quotation, 7 Saved; 2026-12-13T09:26:41.951825Z), independent Facet Controller PASS, empty page error arrays, acceptance tooling 11/11 PASS (0.002s). No separate four-page live signoff or completed gate JSON supplied. User explicitly requested next phase; retain this limitation, do not claim formal 6R-7 closure. Combined candidate evidence and live acceptance required before further phases. No 6D work.


### 6UX-2 automated evidence and explicit continuation (2026-12-13)
User supplied full logs for 8045e796a111f4bf9b58d7e5732790a0e3e8a1ca, tracked_clean true before/after both suites: Django 247/247 PASS (47.474s, 2026-12-13T11:45:09.029013Z), browser 81/81 PASS (29 Order, 19 Bazar, 11 Factor, 14 Quotation, 8 Saved; 2026-12-13T11:45:25.429343Z), independent Facet Controller PASS, empty page error arrays, tooling 11/11 PASS (0.002s). User responded positively and explicitly requested next phase. No granular four-page live signoff or completed gate JSON supplied; do not claim formal 6R-7 closure. Combined candidate evidence and live acceptance still required.


### 6UX-3 automated evidence and explicit continuation (2026-12-13)
User supplied full logs for de321046156a6898c81923d92a7c4ebfe6fdd335, tracked_clean true before/after both suites: Django 247/247 PASS (43.169s, 2026-12-13T12:01:08.538916Z), browser 86/86 PASS (30 Order, 20 Bazar, 12 Factor, 15 Quotation, 9 Saved; 2026-12-13T12:01:18.490396Z), independent Facet Controller PASS, empty page error arrays, tooling 11/11 PASS (0.001s). User explicitly requested next phase. No separate granular four-page live signoff or completed gate JSON supplied. Do not claim formal 6R-7 closure.

### Combined 6UX-5 / UX-29 final user signoff (2026-12-14)
Final combined four-page regression and user practical acceptance are recorded on `df3df6b0ab4faf3e96b7a8f59528b9929b739919`: Django 247/247, browser 92/92 (Quotation 16/16) plus Facet Controller, all 64 visual combinations and 16 tooling tests PASS. User confirmed 7/7 practical items including Quotation, preservation, role scope and UX-29. Q-01–20 retained in the Quotation acceptance record; offline check returned no errors. Individual live test traces are not independently supplied; local CLI gate still pending. See [final signoff](UNIFIED_FILTER_PHASE_6UX_SIGNOFF.md). No new scope or aggregate policy, no changes to application code.

### 2026-12-14 — final local CLI acceptance (6UX-5 / UX-29)

User supplied the completed PowerShell loop invoking tools/check_unified_filter_acceptance.py in sequence for order, bazar, factor and quotation with the prepared per-page records and both original reports. All four outputs: {"status":"PASS","errors":[],"scope":"Evidence consistency only; not independent live acceptance"}. The loop completed without the conditional throw. Previous missing-file errors were resolved. The unchanged checker requires the record candidate, current clean tracked HEAD and both report revisions to match; the recorded candidate is df3df6b0ab4faf3e96b7a8f59528b9929b739919. No separate current git rev-parse output or independent live traces were supplied; the CLI result is user-reported. Combined with 247 Django, 92 named browser + Facet Controller, 64 visual combinations, 16 tooling tests and the prior explicit 7/7 practical signoff, **6UX-5 and UX-29 are ACCEPTED / CLOSED; local gate PASS 4/4**. 6C-2 combined acceptance is complete within this evidence scope. Historical deferred questions remain tracked; no new policy or security waiver. The documentation-only closure does not change the tested application revision or require relabeling historical reports. 6D-1 initial read-only audit is started in [UNIFIED_FILTER_PHASE_6D_AUDIT.md](UNIFIED_FILTER_PHASE_6D_AUDIT.md); no product implementation until the inventory, role/stock semantics and test plan are complete.
