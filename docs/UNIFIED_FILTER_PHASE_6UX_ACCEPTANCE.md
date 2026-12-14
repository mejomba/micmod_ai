# Phase 6UX-5 — پذیرش نهایی چهار صفحه و استاندارد طراحی

**وضعیت نهایی: ACCEPTED & CLOSED؛ تست‌های خودکار PASS؛ پذیرش عملی ۷/۷ کاربر؛ کنترل سازگاری آفلاین و CLI محلی هر دو ۴/۴ PASS.** مرجع کاربردی آزموده‌شده 6UX-4: `c70a3b14ebd4c63446e73ab8c01b471cf02f8abc`. مرجع قبل از مهاجرت: `3e845028f552c3c58c904d5310fa9b89cd5a3b5c`؛ قابلیت‌های مشروع بعدی در مستندات 6R، 6C-2 و 6UX اضافه شده‌اند. تغییر 6UX-5 فقط ابزار پذیرش و مستندات است. برنچ main بدون تغییر.

## شواهد خودکار 6UX-4 (گزارش کاربر، 2026-12-13)

| مجموعه | نتیجه در candidate فوق |
|---|---|
| Django | 247/247 PASS، 50.380s |
| Order | 31/31 + 16/16 matrix |
| Bazar | 21/21 + 16/16 matrix |
| Factor | 13/13 + 16/16 matrix |
| Quotation | 15/15 + 16/16 matrix |
| Saved | 9/9 PASS |
| Facet Controller | PASS |
| ابزار پذیرش قبلی | 11/11 PASS، 0.002s |

هر دو گزارش روی SHA یکسان و tracked_clean قبل/بعد، خطاهای fixture خالی، تمام 64 calendarChecked=true. Scope: Django test DB و fixtureهای مرورگر با API/transport شبیه‌سازی‌شده؛ نه پرتال زنده. چهار شکست قبلی Order در 390x640 پس از اصلاح اسکرول ابزار تست تکرار نشدند.

### ارتفاع workspace بسته (px، فقط fixture)

| viewport | Order fa/en | Bazar | Factor | Quotation |
|---|---:|---:|---:|---:|
| 1440x900 | 188/188 | 162 | 162 | 162 |
| 1024x768 | 234/234 | 162 | 162 | 199 |
| 768x900 | 234/280 | 162 | 162 | 281 |
| 390x640 | 511/561 | 316 | 294 | 518 |

تم در هر ترکیب ارتفاع یکسان داشت. در موبایل Order و Quotation فضای قابل توجهی اشغال می‌کنند؛ سه ردیف فقط هدف عرض کافی است. این اندازه‌ها baseline قبل/بعد پرتال، اندازه‌گیری HTTP یا تأیید کاهش درصدی ارتفاع نیستند. در بررسی عملی، امکان دسترسی به جدول و کنترل‌ها و خوانایی را کنترل کنید؛ حذف قابلیت برای کاهش ارتفاع مجاز نیست.

## ماتریس پذیرش زنده و حفظ امکانات

این جدول نمایه چک‌لیست است؛ جایگزین ردیف‌های کامل [6R audit](UNIFIED_FILTER_PHASE_6R_PARITY_AUDIT.md)، [6C-2 Q-01–20](UNIFIED_FILTER_PHASE_6C2_ACCEPTANCE.md) یا [6UX UX-01–28](UNIFIED_FILTER_PHASE_6UX_SPEC.md) نیست. هر ردیف اصلی را در رکورد همان صفحه حفظ و با evidence و نتیجه واقعی تکمیل کنید. ردیف‌های مشترک UX را در تمام صفحات مرتبط بررسی کنید. هیچ PASS زنده از اجرای fixture استنتاج نشده است.

| صفحه | Inventory الزامی | نقش و موارد عملی | نتیجه |
|---|---|---|---|
| Order | O-01–13؛ UX-01,06–09,13–16,20–22,24–28 | نقش‌های فروش، بازرگانی، مک، بازار و سایر نقش‌های مبنا / Superuser؛ q و کارشناس و مرحله، پیش‌بینی/پرداخت، My Orders، summary و Excel کل نتایج، جستجو، ردیف، saved/facet، کنترل dropdown موبایل | PENDING |
| Bazar | B-01–09؛ UX-02,05–08,10,13–15,17,20–23,25–28 | نقش‌های قبلی و چندگروهی؛ حالت‌های تاریخی با معنای no-op، شروط واقعی، تاریخ، saved/facet، جدول و مسیر انتخاب خرید | PENDING |
| Factor | F-01–14, F-W1–7؛ UX-03,05–08,11,13–15,18,20–23,25–28 | فروش، حسابداری، انبار، دفتر و Superuser و استثنای تاریخی؛ تمام q، پنج ویجت و refresh/drill-down، forceFactorBox طبق مبنا، جمع صفحه، چاپ، export، تاریخ و saved/facet | PENDING |
| Quotation | Q-01–20؛ UX-04–08,12–15,19–22,24–28 | فروش، مدیر فروش، بازرگانی، بدون گروه و Superuser؛ چهار q، URLهای خاص، دامنه trade، نمای تأیید، گزارش و modal، استعلام، ایجاد فاکتور، چاپ، تاریخ ایجاد/انقضا، saved/facet | PENDING |

UX-05 (Saved CRUD/translation) در Order نیز الزامی است؛ برای UX-23/24 (زبان/RTL) علاوه بر تقسیم فوق، رفتار مشترک را در هر چهار صفحه بررسی کنید. همه UX-01–28 در مجموع پوشش داده شوند؛ اگر ردیفی در صفحه دیگری نیز قابل اعمال است اضافه شود. بررسی نقش با همان نقش/داده مجاز و مقایسه شناسه‌ها، نه صرف تعداد. از داده ساختگی یا غیرحساس استفاده کنید.

### چک‌لیست مشترک (هر چهار صفحه جداگانه)

1. تمامی فیلترهای قبلی، شروط جدید، نقش‌ها و نتیجه ترکیب‌ها؛ هیچ قابلیت مستقل حذف یا بازطراحی نشده است.
2. دو toggle کنار هم؛ فقط یک پنل باز؛ draft و نام Saved هنگام جابه‌جایی باقی بماند؛ Apply موفق پنل را ببندد و خطا/پاسخ دیررس draft جدید را از بین نبرد.
3. فیلتر سریع و شخصی، badge کاتالوگ و شمارش صفر، chip حذف‌پذیر و Clear/Discard؛ reload/URL و last/default، CRUD/share/revoke در scope واقعی.
4. جستجوی ستون/عمومی، sort/page و export/print، عملیات/ویجت/گزارش مستقل با همان نقش و رفتار پیش از مهاجرت.
5. فارسی/انگلیسی زنده، RTL/LTR، تم روشن/تیره Metronic، کنترل‌ها در چهار عرض runner و container باریک واقعی؛ بدون overflow ناخواسته یا مخفی شدن کنترل. Dropdown/تقویم در viewport، Escape و focus، تاریخ شمسی/میلادی، ماه/سال مستقیم. در موبایل Order و Quotation دسترسی به جدول بررسی شود.
6. تغییر زبان/تم/نمایش پنل draw اضافی تولید نکند؛ درخواست واقعی و خطا/Retry و stale response با حفظ state بررسی شود.
7. همه 9 دسته live_checks در رکورد هر صفحه تکمیل شود؛ عدم کاربرد فقط طبق gate با تأیید مشخص. اختلال، ریسک دسترسی یا تفاوت معنایی بدون تصمیم کاربر PASS نیست.

### موارد باز به ارث رسیده

No-op بازار، تفاوت q-only/marked، جمع ثابت ستون/صفحه فاکتور، multiplicity تاریخی join و HTTP benchmark رسمی مطابق [6R acceptance](UNIFIED_FILTER_PHASE_6R_ACCEPTANCE.md) باقی هستند. این فاز سیاست تجاری/امنیتی جدیدی تصویب یا تغییر نمی‌دهد. برای هر مورد مرتبط با پذیرش، اثر و مالک و تصمیم صریح ثبت شود؛ هیچ ریسک امنیتی با waiver پذیرفته نشود.

## اجرای 6UX-5 و ثبت نتیجه

بعد از دریافت commit ابزار جدید، روی SHA یکسان و worktree تمیز (بدون کد untracked مؤثر) اجرا کنید:

```powershell
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
python tools/run_unified_filter_6r_regression.py --suite browser --browser-executable "C:\Program Files\Google\Chrome\Application\chrome.exe" --report 6r-browser-local.json
python -m unittest tools.test_unified_filter_acceptance -v
```

انتظار 247 Django، 89 browser + Facet و 64 matrix، 16 ابزار. تست‌های ابزار جدید هنوز اجرا نشده‌اند. برای هر صفحه از UNIFIED_FILTER_PAGE_ACCEPTANCE_TEMPLATE.json یک کپی محلی خارج از commit بسازید (order-acceptance-local.json، bazar-acceptance-local.json، factor-acceptance-local.json، quotation-acceptance-local.json). phase=6UX-5، page=نام صفحه واقعی، candidate_sha=SHA تست‌شده، baseline_sha=مرجع مستند صفحه، visual_reference=Phase 2 + 6UX، شمار واقعی کنسول Django؛ تمام inventory و live_checks را با شواهد واقعی، نتیجه، استثناهای صریح و تأیید کاربر تکمیل کنید. برای هر رکورد:
```powershell
python tools/check_unified_filter_acceptance.py --record order-acceptance-local.json --django-report 6r-django-local.json --browser-report 6r-browser-local.json
```
برای سه رکورد دیگر نیز همین دستور با نام فایل مربوط. Checker سازگاری شواهد را کنترل می‌کند، نه صحت مستقل پرتال. نتیجه چهار checker، SHA و تأیید واقعی کاربر در مستندات commit شود. تنها پس از این مرحله 6UX-5 ACCEPTED و 6D مجاز است. هیچ Merge یا deploy در این مرحله.

### 6UX-5 live feedback: missing toolbar quick selector (2026-12-13)
User supplied successful reports at `dbf9c297bdb192458aa7135592b7b4171f09b21a`: Django 247/247 PASS (39.117s; 2026-12-13T13:25:00.259423Z), browser 89/89 (31/21/13/15/9) plus Facet Controller PASS (2026-12-13T13:25:06.944625Z), matrix 64/64, all calendarChecked=true, no fixture errors, clean tracked worktree before/after, tooling 16/16 PASS (0.007s). User then reported that the quick-filter section exists in Order but not the other lists. This is a new live acceptance blocker; no final signoff or 6D.
Source inspection: Order has a toolbar uofQuick select and separate shortcuts; the simple-list adapter rendered only legacy links/quick facet buttons in the strip. Interpret the report as the missing labeled toolbar dropdown. Shared simple workspace now mounts a labeled quick dropdown using the same compact-select component and styles, before the adjacent filter/saved toggles, hidden during filter-panel expansion. Factor/Quotation use their existing role-allowed mode choices (including the existing default, no exceptional URL scope expansion), and reuse the legacy-link commit path. Bazar historical q is no-op, so the selector offers existing real facet quick actions instead; roles with no available mode choices similarly use existing configured real quick actions. Action picker resets to its prompt, indicates removal for an already active condition, and does not clear unrelated conditions. Unsupported scope without a permitted mode or quick action remains unchanged. Existing buttons, links, independent widgets, draft/accepted state, request/print/export semantics and backend unchanged. No new ORM, API, permission, migration or dependency.
New browser scenario per simple list (92 named total: 31/22/14/16/9); visual matrix also opens/closes the toolbar dropdown separately in each eligible fixture. Retest 247 Django, 92 browser + Facet Controller, 64 matrix, 16 tooling on new clean SHA. No runtime execution by assistant; pending retest and actual four-page signoff. UX-29: toolbar quick selector across eligible simple lists, preserve state/role/count and locale, same popup behavior, no added request from presentation. PENDING. 6D blocked.

UX-29 is additional mandatory live verification in Order/Bazar/Factor/Quotation as applicable: collapsed toolbar, translated label, allowed choices, one draw on a changed condition, retained unrelated draft and applied filters, no fake Bazar q predicate, buttons and widgets preserved, supported/exceptional role scopes unchanged. Record separately in each page inventory.

### 6UX-5 / UX-29 final user signoff and offline evidence validation (2026-12-14)
User explicitly confirmed all seven practical checklist items and UX-29 on the final tested candidate `df3df6b0ab4faf3e96b7a8f59528b9929b739919` and requested documentation, gate completion and continuation to 6D. Latest user reports (2026-12-13): Django 247/247 PASS (45.915s, 13:49:23.283605Z); browser 92/92 (31 Order, 22 Bazar, 14 Factor, 16 Quotation, 9 Saved) and independent Facet Controller PASS (13:49:05.349246Z); all four visual matrices 16/16, total 64/64, every calendarChecked=true; all error arrays empty and both reports same SHA with tracked_clean true before/after. Tooling 16/16 PASS (0.007s). User practical signoff 7/7 PASS (user attestation, not independently reproduced).
Four local acceptance records were prepared from the preserved 6R/6C-2 inventory and approved 6UX rows, 63 original/added business inventory entries plus 76 applicable UX page entries (UX-01–29 covered, UX-29 present on all four pages), and 9 live-check categories per page. User-reported acceptance is recorded as such; individual role IDs/device/deployed SHA and detailed live fault-injection traces were not separately supplied. The actual candidate checker and runner source were copied and Git blob hashes verified, then check(record, django, browser, current) executed for each record using the supplied browser report, accurately transcribed Django report and reported clean test-time git_after. All four returned no errors. GitHub branch HEAD independently verified at the candidate before this evidence-only documentation commit. This is offline consistency validation, not a new local CLI git_state() or independent live verification. See [final signoff](UNIFIED_FILTER_PHASE_6UX_SIGNOFF.md) for precise evidence, checksums and completion command. No raw user reports committed.
Status: AUTOMATED PASS + USER LIVE ACCEPTED + OFFLINE CHECK PASS (4/4); formal local CLI invocation at the original clean tested SHA remains pending. No new code/test changes, no retest required if using original reports on the unchanged tested checkout; do not relabel old reports to the documentation commit. Keep inherited decisions and security questions separately tracked, no new waiver. 6D next: prepare the pre-implementation products/inventory source inventory; do not implement a new page until the required local gate is recorded. No main/merge/deploy changes.

### 2026-12-14 — final local CLI acceptance (6UX-5 / UX-29)

User supplied the completed PowerShell loop invoking tools/check_unified_filter_acceptance.py in sequence for order, bazar, factor and quotation with the prepared per-page records and both original reports. All four outputs: {"status":"PASS","errors":[],"scope":"Evidence consistency only; not independent live acceptance"}. The loop completed without the conditional throw. Previous missing-file errors were resolved. The unchanged checker requires the record candidate, current clean tracked HEAD and both report revisions to match; the recorded candidate is df3df6b0ab4faf3e96b7a8f59528b9929b739919. No separate current git rev-parse output or independent live traces were supplied; the CLI result is user-reported. Combined with 247 Django, 92 named browser + Facet Controller, 64 visual combinations, 16 tooling tests and the prior explicit 7/7 practical signoff, **6UX-5 and UX-29 are ACCEPTED / CLOSED; local gate PASS 4/4**. 6C-2 combined acceptance is complete within this evidence scope. Historical deferred questions remain tracked; no new policy or security waiver. The documentation-only closure does not change the tested application revision or require relabeling historical reports. 6D-1 initial read-only audit is started in [UNIFIED_FILTER_PHASE_6D_AUDIT.md](UNIFIED_FILTER_PHASE_6D_AUDIT.md); no product implementation until the inventory, role/stock semantics and test plan are complete.
