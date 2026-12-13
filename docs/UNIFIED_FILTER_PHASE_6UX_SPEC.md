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
| 6UX-1 | Shared toolbar, adjacent disclosure dock, exclusive accordion, accepted Apply close, focus and affordances | Implemented; test/live pending |
| 6UX-2 | Compact field geometry, date pairs, explanatory hints, density, space usage | Not started |
| 6UX-3 | Quick/applied/personal shortcuts and saved-count presentation | Not started |
| 6UX-4 | Responsive/RTL/LTR/theme final visual verification and adjustments | Not started |
| 6UX-5 | All-page regression, real browser acceptance, permanent visual standard update | Not started |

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
