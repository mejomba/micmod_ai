# Phase 6UX — Shared filter workspace visual specification and acceptance

Approved by user on 2026-12-13 after reviewing quotation screenshot and the interactive proposed design. Applies to Order, Bazar, Factor, Quotation and every future list. Baseline feature branch 5c2f72d4f2ae73417a13f93aeec95451a94967c5; retain the frozen 6R audit and all later approved capabilities. Phase 2 visual spec remains reference except for the explicitly superseded disclosure layout. User confirmed 6C-2R live behavior; no new final automated report supplied. Start 6UX-1 at user's explicit request; the 6R-7 formal gate is not marked PASS and combined candidate evidence is required before further phases.

## مصوبات طراحی
- سربرگ مشترک، نمایش فیلترها و فیلترهای ذخیره‌شده کنار هم، هر دو با نشان بازشونده، وضعیت فعال، شمارنده مرتبط (شمار شروط فعال؛ شمارنده saved در مرحله 6UX-3 بررسی شود).
- پنل بازشده درست زیر سربرگ و قبل از فیلترهای سریع/شخصی و شروط فعال. فقط یک پنل در هر زمان، کلیک مجدد برای بستن. هیچ جابه‌جایی/حذف ویجت مستقل، لینک تاریخی، دکمه، سطح دسترسی یا قابلیت تجاری.
- هنگام اعمال صریح فیلترها، بستن فقط بعد از پاسخ موفق آخرین draw؛ در اعتبارسنجی/خطای شبکه باز بماند، retry معتبر بتواند آن را ببندد. اگر کاربر در این فاصله پنل دیگری باز کرد یا draft جدید ایجاد کرد، پاسخ قبلی نباید پنل را ببندد. باز/بسته شدن و جابه‌جایی پنل بدون تغییر draft/accepted state. Saved CRUD، انتخاب فیلتر و نام در تغییر پنل حفظ شوند.
- استفاده بهینه از عرض، فاصله/ارتفاع کمتر با حفظ خوانایی و hit area، ردیف مشترک سریع/شخصی تا حد ممکن، شروط فعال/تعداد نتایج فشرده، توضیحات بلند در راهنمای قابل دسترسی (نه حذف)، تاریخ‌های از/تا کنار هم و گروه‌بندی منطقی.
- RTL/LTR، فارسی/انگلیسی، Light/Dark، responsive بدون اسکرول افقی ناخواسته، فلش/آیکون استاندارد، aria-expanded/controls و focus/keyboard؛ در حالت بسته هدف حدود سه ردیف فشرده است، نه حذف محتوا یا شمارنده‌ها. هیچ درخواست اضافه ناشی از تغییر ظاهر؛ رفتار موجود preview/expert در Order حفظ می‌شود.

## زیرفازها
| Subphase | Scope | Status |
|---|---|---|
| 6UX-1 | Shared toolbar, adjacent disclosure dock, exclusive accordion, accepted Apply close, focus and affordances | Automated PASS; separate live signoff pending |
| 6UX-2 | Compact field geometry, date pairs, explanatory hints, density, space usage | Automated PASS; separate live signoff pending |
| 6UX-3 | Quick/applied/personal shortcuts and saved-count presentation | Automated PASS; separate live signoff pending |
| 6UX-4 | Responsive/RTL/LTR/theme final visual verification and adjustments | Automated PASS; live signoff pending |
| 6UX-5 | All-page regression, real browser acceptance, permanent visual standard update | Quick toolbar parity correction after live feedback; fresh regression and real portal acceptance pending |

## 6UX-1 preservation inventory and implementation
Existing 6R rows O-01–13, B-01–09, F-01–14/F-W1–7, Q-01–15 and 6C-2 Q-01–20 remain mandatory; unchanged backend, schemas, API, DB, access, independent widgets, exports and print. The new shared disclosure is exported from the already-loaded saved UI module; it reparents existing DOM (not recreates it). Saved manager holds stable references after moving its panel and toggle. Exceptional quotation links retain unavailable saved behavior. Order retains existing preview/expert requests and quick visibility. All four simple/order fixtures include disclosure checks; saved UI fixture verifies real moved-node CRUD and translation. No changes to field sizing beyond header compaction, no changes to date grouping/tooltip/personal list density until later approved subphases.

| ID | Before / approved change | Verification | Status |
|---|---|---|---|
| UX-01 | Order filters far below header -> shared dock | Order fixture & real Order roles | PENDING |
| UX-02 | Bazar filter/saved separate -> adjacent exclusive panels | Bazar fixture & real Bazar roles | PENDING |
| UX-03 | Factor same -> adjacent exclusive panels; 5 widgets unchanged | Factor fixture & real Factor roles | PENDING |
| UX-04 | Quotation same -> adjacent exclusive panels; personal shortcuts retained | Quotation fixture & real Quotation roles | PENDING |
| UX-05 | Saved CRUD and translation after DOM move | Saved manager fixture & actual API | PENDING |
| UX-06 | Apply closes only on matching successful response; errors/draft preserved | Order/simple fixture; retry/stale/live | PENDING |
| UX-07 | Arrow, aria-expanded, focus, Escape; no state reset on disclosure | All four fixtures & live keyboard/mobile | PENDING |
| UX-08 | Existing role, query, facet, print/export, independent widgets | All regression suites + original inventory | PENDING |

Run Django (expected 247), browser (28 Order, 18 Bazar, 10 Factor, 13 Quotation, 7 Saved = 76 plus independent facet suite), 11 acceptance-tool tests. On same clean candidate SHA record actual counts, console reports and four-page live signoff using 6R-7; no claimed PASS until run. Actual height/pixel and HTTP performance not benchmarked in this subphase. No next subphase or 6D before test/acceptance.


### 6UX-1 automated evidence and explicit continuation (2026-12-13)
User supplied full logs on exact 0046d524dbb52d46e25c4bb461e6d2b464a8f142, tracked_clean true before/after both suites: Django 247/247 PASS (36.281s, 2026-12-13T09:26:33.761960Z), browser 76/76 PASS (28 Order, 18 Bazar, 10 Factor, 13 Quotation, 7 Saved; 2026-12-13T09:26:41.951825Z), independent Facet Controller PASS, empty page error arrays, acceptance tooling 11/11 PASS (0.002s). No separate four-page live signoff or completed gate JSON supplied. User explicitly requested next phase; retain this limitation, do not claim formal 6R-7 closure. Combined candidate evidence and live acceptance required before further phases. No 6D work.


### 6UX-2 — compact shared geometry and accessible help
Baseline 0046d524dbb52d46e25c4bb461e6d2b464a8f142. Density opt-in class applied by the shared disclosure controller on all four pages. Desktop control targets min 40px, 14px type; 44px on small viewport/coarse pointers, 36px calendar segment desktop, retain previous popup/keyboard and actual calendar behavior. Shared padding/gaps and responsive grid reduce whitespace, simple date families keep existing period/from/to inputs and labels together (creation and expiry distinct). Order forecast and payment pairs use same sizing; dependent visibility stays unchanged. Native details/summary preserves full access explanation and saved save/share instructions with translated labels, no hidden validation/errors. Existing quick/active/personal content and counts remain; final arrangement/count styling reserved for 6UX-3; comprehensive responsive/theme work 6UX-4. No backend/schema/API/model/migration/dependency or independent widget change; no new requests from layout or help. No verified live pixel/percentage reduction; actual portal acceptance pending.

| ID | Before / approved change | Verification | Status |
|---|---|---|---|
| UX-09 | Order group spacing and paired dates compact | Order fixture & live Order | PENDING |
| UX-10 | Bazar compact groups and creation dates | Bazar fixture & live Bazar | PENDING |
| UX-11 | Factor compact groups and creation dates, preserve widgets | Factor fixture & live Factor | PENDING |
| UX-12 | Quotation creation/expiration family rows | Quotation fixture & live Quotation | PENDING |
| UX-13 | Full scope/save/share explanations via accessible disclosure | Four-page fixtures + real saved manager, live keyboard | PENDING |
| UX-14 | Min control sizes and no pair overflow, wider and narrower workspace | Browser fixtures, full 6UX-4 matrix later | PENDING |
| UX-15 | No new table request from presentation; prior contracts preserved | All regression suites + original inventory | PENDING |

Expected 247 Django, 81 browser (29 Order, 19 Bazar, 11 Factor, 14 Quotation, 8 Saved) plus independent Facet Controller and 11 tooling. Candidate not runtime-tested by assistant; only JavaScript syntax checked. Prior 6UX-1 test results do not imply this candidate PASS. Record actual reports and four-page live acceptance before 6UX-3.


### 6UX-2 automated evidence and explicit continuation (2026-12-13)
User supplied full logs for 8045e796a111f4bf9b58d7e5732790a0e3e8a1ca, tracked_clean true before/after both suites: Django 247/247 PASS (47.474s, 2026-12-13T11:45:09.029013Z), browser 81/81 PASS (29 Order, 19 Bazar, 11 Factor, 14 Quotation, 8 Saved; 2026-12-13T11:45:25.429343Z), independent Facet Controller PASS, empty page error arrays, tooling 11/11 PASS (0.002s). User responded positively and explicitly requested next phase. No granular four-page live signoff or completed gate JSON supplied; do not claim formal 6R-7 closure. Combined candidate evidence and live acceptance still required.


### 6UX-3 — shared shortcut strip, active chips and saved catalog counter
Baseline 8045e796a111f4bf9b58d7e5732790a0e3e8a1ca. Existing quick containers (Order status and payment; Bazar/Factor/Quotation historical links and quick facets) and saved shortcuts moved intact into one wrapping flex row immediately after disclosure dock. Existing hidden states, roles, hrefs, listeners and preview behavior retained. Existing personal saved shortcut region now available on every saved-enabled page; valid owned unpinned views visible, pinned entries not duplicated, shared/invalid entries remain in selector as before. No implicit pin, default or authorization change. Saved badge counts all entries of the existing authorized page catalog, including invalid entries that remain listed; hides count when unavailable instead of implying zero. No extra GET/POST from presentation. Facet count spans preserve prior accessible text including zero; absent counts omitted. Active quick style uses existing aria-current/pressed, no new selection semantics. Removable chips retain whole-button behavior and labels; remove mark is decorative. Small/coarse targets retain 44px; full responsive/theme verification reserved for 6UX-4. Three compact rows at sufficient width are a goal, not a hard height cap: wrapping keeps all controls accessible. No backend, schema, API, model, migration, dependency or independent widget change. No live pixel measurements.

| ID | Before / approved change | Verification | Status |
|---|---|---|---|
| UX-16 | Order status/payment/saved share strip | Order fixture & live Order | PENDING |
| UX-17 | Bazar quick/saved share strip | Bazar fixture & live Bazar | PENDING |
| UX-18 | Factor legacy/quick/saved share strip; all widgets untouched | Factor fixture & live Factor | PENDING |
| UX-19 | Quotation legacy/quick/saved share strip | Quotation fixture & live Quotation | PENDING |
| UX-20 | Personal shortcuts across saved-enabled pages; count lifecycle and language | Saved manager fixture & live all pages | PENDING |
| UX-21 | Facet zero and available counts, active and native chip controls | Four-page fixtures & real data | PENDING |
| UX-22 | No extra draw/requests; responsive wrapping | Fixtures & live 6UX-4 matrix | PENDING |

Expected 247 Django, 86 browser (30 Order, 20 Bazar, 12 Factor, 15 Quotation, 9 Saved) plus independent Facet Controller and 11 tooling. Syntax checked only; runtime reports and practical four-page signoff pending. 6UX-4/5 remain before 6D.


### 6UX-3 automated evidence and explicit continuation (2026-12-13)
User supplied full logs for de321046156a6898c81923d92a7c4ebfe6fdd335, tracked_clean true before/after both suites: Django 247/247 PASS (43.169s, 2026-12-13T12:01:08.538916Z), browser 86/86 PASS (30 Order, 20 Bazar, 12 Factor, 15 Quotation, 9 Saved; 2026-12-13T12:01:18.490396Z), independent Facet Controller PASS, empty page error arrays, tooling 11/11 PASS (0.001s). User explicitly requested next phase. No separate granular four-page live signoff or completed gate JSON supplied. Do not claim formal 6R-7 closure.


### 6UX-4 — language, theme, responsive and popup verification
Baseline de321046156a6898c81923d92a7c4ebfe6fdd335. Bazar and Factor production templates previously only set language at startup; now use the same live fieldLabels/onLanguageChange path as Quotation, re-read language after async saved catalog, translate scope help and existing calendar without changing filter state or requests. Order forecast date ARIA labels and calendar group labels translated; close open popups on language change. Logical sizing and container-query responsive rules scoped to shared workspace, preserve all existing widgets/actions/role visibility; dark calendar selected/hover/focus contrast and visualViewport-constrained positioning scoped to opt-in calendar, no date semantics or arrow geometry changes. Dropdowns adapt to available space and visual viewport. No backend/API/DB/model/dependency changes. Actual portal layout and user role acceptance still required; isolated browser stubs cannot establish exact live layout.

| ID | Before / approved change | Verification | Status |
|---|---|---|---|
| UX-23 | Bazar/Factor live language and translated calendar/scope, preserve exceptional links | real menu fixture + live pages | PENDING |
| UX-24 | Order/Quotation live language, RTL and popup focus | regression + real menu, live | PENDING |
| UX-25 | Metronic light/dark palette and keyboard focus | contrast and geometry matrix | PENDING |
| UX-26 | Logical narrow-container layout and visible controls | viewport matrix 1440x900, 1024x768, 768x900, 390x640, fa/en, light/dark | PENDING |
| UX-27 | Compact dropdown visible within viewport and Escape, panel exclusivity | matrix and previous calendar tests | PENDING |
| UX-28 | No new table draw from visual changes; previous behavior preserved | all regression and practical acceptance | PENDING |

Expected 247 Django, 89 named browser (31 Order, 21 Bazar, 13 Factor, 15 Quotation, 9 Saved), independent Facet Controller, and 64 additional matrix combinations (16 per list) required by browser runner. Matrix logs closed workspace heights at each width, not live pixel reductions; no screenshot baseline claimed. 11 gate tooling tests. Candidate only syntax-checked by assistant; new tests must run locally. 6UX-5 final acceptance and full original inventory remain before 6D.

6UX-4 review addendum: forecast filter labels are now owned exclusively by the Order controller (data-uof-text), avoiding asynchronous generic data-key translations replacing facet counts. All three simple fixtures use the real date picker by the matrix stage. The matrix checks calendar viewport containment, direction, navigation sides and Escape focus where date controls are visible; Order's conditionally hidden dates are recorded with calendarChecked=false, not misreported as exercised. Existing 6UX-3 cases remain unchanged in count; three new live language tests plus the matrix.

### 6UX-4 local regression evidence and visual-matrix scroll correction (2026-12-13)
User supplied reports on exact candidate `0dd5b9ac6e9ee8149cdf96df6820417ef20909fc`, tracked_clean true before and after each suite. Django 247/247 PASS (43.759s, 2026-12-13T12:12:10.781275Z), acceptance tool 11/11 PASS (0.001s). Browser at 2026-12-13T13:05:27.454123Z: all 89 named functional scenarios PASS (31 Order, 21 Bazar, 13 Factor, 15 Quotation, 9 Saved), independent Facet Controller PASS. Overall browser FAIL: Order visual matrix 12/16; all four 390x640 language/theme combinations reported dropdown vertical overflow; other three matrices 16/16 each, total 60/64. Other fixtures error arrays empty. No live portal acceptance evidence.
Source review: the fixture loads Bootstrap CSS, whose root scroll-behavior is smooth under prefers-reduced-motion:no-preference. The matrix previously called scrollIntoView and immediately clicked/measured, without waiting for scroll completion. This is a plausible measurement race, not a proven production root cause. Make the test use explicit instant scrolling and wait for an animation frame; assert the trigger is within the viewport, keep the same dropdown/calendar viewport assertions and expected counts, close the dropdown via Escape before reporting geometry failure, and report actual trigger/anchor/popup/viewport geometry on overflow. Test harness only; no production CSS/JS/backend changes. This corrective candidate is not browser-tested; rerun both suites and 11 tooling tests at its clean SHA. If overflow persists with a visible trigger, investigate production compact-select positioning using new diagnostics. 6UX-5 and 6D remain gated; do not mark the matrix or live acceptance PASS.

### 6UX-4 successful retest / 6UX-5 acceptance preparation (2026-12-13)
User supplied successful clean-HEAD reports on `c70a3b14ebd4c63446e73ab8c01b471cf02f8abc`: Django 247/247 PASS (50.380s, 2026-12-13T13:10:55.242064Z), acceptance tool 11/11 PASS (0.002s), browser 89/89 (31 Order, 21 Bazar, 13 Factor, 15 Quotation, 9 Saved) and independent Facet Controller PASS (2026-12-13T13:10:40.264976Z). All four visual matrices 16/16, total 64/64; calendarChecked true in every row, all fixture error arrays empty, tracked_clean true before/after. Prior Order mobile failures did not recur after test-only instant scroll correction; this supports a measurement-timing issue, not independent proof of production geometry. Automated 6UX-4 accepted; no new live signoff or completed acceptance records supplied.
6UX-5 prepares the permanent visual reference and per-page practical signoff using [6UX acceptance](UNIFIED_FILTER_PHASE_6UX_ACCEPTANCE.md). The existing evidence checker validated scenario totals/status but did not independently verify the visual matrix rows. Share matrix constants with runner, require all distinct viewport/language/theme combinations, typed positive closedHeight and calendar evidence (conditional for Order only), PASS marker, and raise the current minimum Django console count to 247. Five additional stdlib test methods (16 expected total); no existing tests removed. Runner behavior and browser expectations unchanged. No production templates, JS/CSS, backend, permission, model, migration or dependency changed. These tooling changes require fresh same-SHA reports and local 16-test run; previous 11/11 applies to old candidate. No independent execution claimed. 6UX-5 pending live signoff and formal gate; 6D NOT STARTED.

### 6UX-5 live feedback: missing toolbar quick selector (2026-12-13)
User supplied successful reports at `dbf9c297bdb192458aa7135592b7b4171f09b21a`: Django 247/247 PASS (39.117s; 2026-12-13T13:25:00.259423Z), browser 89/89 (31/21/13/15/9) plus Facet Controller PASS (2026-12-13T13:25:06.944625Z), matrix 64/64, all calendarChecked=true, no fixture errors, clean tracked worktree before/after, tooling 16/16 PASS (0.007s). User then reported that the quick-filter section exists in Order but not the other lists. This is a new live acceptance blocker; no final signoff or 6D.
Source inspection: Order has a toolbar uofQuick select and separate shortcuts; the simple-list adapter rendered only legacy links/quick facet buttons in the strip. Interpret the report as the missing labeled toolbar dropdown. Shared simple workspace now mounts a labeled quick dropdown using the same compact-select component and styles, before the adjacent filter/saved toggles, hidden during filter-panel expansion. Factor/Quotation use their existing role-allowed mode choices (including the existing default, no exceptional URL scope expansion), and reuse the legacy-link commit path. Bazar historical q is no-op, so the selector offers existing real facet quick actions instead; roles with no available mode choices similarly use existing configured real quick actions. Action picker resets to its prompt, indicates removal for an already active condition, and does not clear unrelated conditions. Unsupported scope without a permitted mode or quick action remains unchanged. Existing buttons, links, independent widgets, draft/accepted state, request/print/export semantics and backend unchanged. No new ORM, API, permission, migration or dependency.
New browser scenario per simple list (92 named total: 31/22/14/16/9); visual matrix also opens/closes the toolbar dropdown separately in each eligible fixture. Retest 247 Django, 92 browser + Facet Controller, 64 matrix, 16 tooling on new clean SHA. No runtime execution by assistant; pending retest and actual four-page signoff. UX-29: toolbar quick selector across eligible simple lists, preserve state/role/count and locale, same popup behavior, no added request from presentation. PENDING. 6D blocked.
