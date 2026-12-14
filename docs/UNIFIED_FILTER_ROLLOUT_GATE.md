# Phase 6R-7 — قرارداد دائمی حفظ امکانات و دروازه پذیرش

این سند اجرای ده بند مصوب Phase 6R در [نقشه راه](UNIFIED_FILTER_SYSTEM.md) است؛ جایگزین یا تضعیف آن نیست. برای 6C-2، 6UX، 6D–6K، 7، 8 و هر تغییر آتی فیلترینگ، از جمله تغییر مشترک چند صفحه، لازم‌الاجراست.

## ۱. قبل از کدنویسی
- دو مرجع مستقل: SHA واقعی آخرین نسخه قبل از مهاجرت صفحه (به‌علاوه قابلیت‌های مشروع بعد از آن) و [مرجع بصری Phase 2 Order](UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md). برای تغییر بعدی، نسخه پذیرفته‌شده فعلی نیز مرجع regression است. مرجع متغیر main کافی نیست.
- موجودی کامل قابلیت‌ها با شناسه پایدار، مسیر/کد/route/API، نقش و شرایط نمایش، رفتار قبل، رفتار هدف، تست و نتیجه. شامل q و لینک‌های تاریخی، فیلتر وابسته، تاریخ، جستجوی ستون/عمومی، sort/page، saved/facets در صورت وجود، همه ویجت‌ها و drill-down، آمار، فرم/گزارش/مودال، عملیات ردیف، انتخاب، چاپ، export و جزئیات ردیف. بررسی source و داده یکسان ضروری است.
- از [ممیزی 6R](UNIFIED_FILTER_PHASE_6R_PARITY_AUDIT.md) برای صفحات فعلی استفاده کنید (O-01–13، B-01–09، F-01–14 و F-W1–7، Q-01–15). هر قابلیت بعدی را اضافه کنید؛ هیچ ردیف قدیمی را حذف نکنید. برای صفحات جدید قبل از کدنویسی ماتریس مستقل بسازید.
- هر تغییر معنی، حذف، محدودسازی، جابه‌جایی/بازطراحی ویجت مستقل یا تصمیم تجاری نیازمند تأیید صریح پیش از اجرا است. مشکل امنیتی را حفظ یا به بهانه parity گسترش ندهید؛ جدا بررسی و رفع/تعیین تکلیف شود.

## ۲. در زمان پیاده‌سازی
- همان Workspace، Registry/State/adapter، کامپوننت‌ها، CSS و قرارداد خطا/داده مشترک. adapter مخصوص صفحه فقط برای تطبیق رفتار واقعی؛ بدون سیستم فیلتر مستقل و بدون تغییر غیرضروری مدل/ماژول یا dependency.
- امکانات جدید مکمل هستند؛ scope مجاز، قواعد مالی/رزرو/گردش کار، ویجت مستقل با محل/ابعاد/محتوا/مجوز/refresh و عملیات محفوظ. هیچ شمارش یا نتیجه خارج از scope مجاز.
- تست‌های مستقل مرجع با نقش و داده یکسان، مقایسه شناسه‌ها نه فقط تعداد؛ تست نقش غیرمجاز، ترکیب شروط، URL/default، draft/apply/discard/clear، retry و stale، جستجو/مرتب‌سازی/صفحه‌بندی، print/export، Saved/Facet در صورت وجود. تست regression مشترک و تست صفحه جدید باید در Runner ثبت شود؛ حذف تست یا کاهش شمار بدون مستند و تأیید ممنوع.
- تست مرورگر واقعی و پذیرش کاربر علاوه بر Django/fixture؛ RTL/LTR، فارسی/انگلیسی، Light/Dark و اندازه‌های مختلف. محیط امن با داده ساختگی/غیرحساس و عدم عملیات ناخواسته.

## ۳. دروازه هر صفحه و تغییر مشترک
1. ماتریس قبل از توسعه تکمیل، سپس همه ردیف‌ها با شواهد و نتیجه واقعی تکمیل شوند. برای تغییر مشترک تمام صفحات تحت تأثیر جداگانه پذیرش شوند.
2. کد candidate را commit کنید. روی HEAD ثابت، worktree tracked/staged تمیز و بدون فایل کد untracked مؤثر اجرا کنید. فایل گزارش محلی و فرم پذیرش را بیرون از تغییرات candidate نگه دارید.
3. اجرای اجباری:
```powershell
python tools/run_unified_filter_6r_regression.py --suite django --report 6r-django-local.json
python tools/run_unified_filter_6r_regression.py --suite browser --browser-executable "C:\Program Files\Google\Chrome\Application\chrome.exe" --report 6r-browser-local.json
```
یا --suite all و مسیر مرورگر موجود. حداقل 235 تست Django و 63 سناریوی پیش‌فرض + مجموعه مستقل Facet در خط مبنای پذیرفته‌شده؛ در آینده تست‌های اضافه در MODULES/EXPECTED ثبت شوند. عدم دسترسی به مرورگر یا محیط اجرا BLOCKED است.
4. از قالب JSON کپی محلی بگیرید؛ inventory کامل با تمام شناسه‌ها، SHA مبنا/candidate، محیط، شمار واقعی کنسول Django، شواهد بررسی زنده، استثناهای صریح و تأیید کاربر را ثبت کنید. live_checks اجباری: legacy_filters، role_scope، visual_accessibility، no_unrelated_changes؛ باقی دسته‌ها فقط با دلیل و تأیید صریح N/A. PASS برای ردیف بدون شواهد ممنوع؛ APPROVED_CHANGE فقط با تست رفتار جدید و تأیید مشخص. موارد باز مرتبط و blocking باید رفع شوند؛ تعویق فقط برای موارد غیرمسدودکننده، بدون ریسک امنیتی و با مالک، اثر، تأیید صریح. تصمیمات باز قدیمی در سند پذیرش 6R نگه داشته شوند؛ تأیید کلی UI مجوز تغییر آن‌ها نیست.
5. ابزار کنترل محلی (بدون Django):
```powershell
python tools/check_unified_filter_acceptance.py --record page-acceptance-local.json --django-report 6r-django-local.json --browser-report 6r-browser-local.json
```
کد خروج 0 فقط برای شواهد سازگار؛ کد 1 برای FAIL/BLOCKED/ناقص. گزارش‌های دو suite باید روی candidate یکسان، با git_before/git_after تمیز و نتیجه PASS باشند. قبل از شروع صفحه بعد، ماتریس و نتیجه و تأیید در مستندات commit شوند، به candidate تست‌شده ارجاع داده شود. تغییر کد بعد از تست، شواهد را برای candidate جدید نامعتبر می‌کند.
6. کنترل خود ابزار:
```powershell
python -m unittest tools.test_unified_filter_acceptance -v
```

ابزار صرفاً سازگاری و کامل بودن ساختاری شواهد اظهارشده را کنترل می‌کند؛ حقیقت گزارش، کامل بودن inventory در برابر سورس، اصالت تأیید یا صحت رفتار واقعی را مستقل اثبات نمی‌کند. Git metadata فقط فایل‌های tracked/staged را بررسی می‌کند. این gate فرایندی و local CLI است، نه branch protection یا CI اجباری تنظیم‌شده روی GitHub. بازبینی انسانی و تأیید صریح کاربر همچنان ضروری‌اند. فایل محلی گزارش نباید حاوی داده شخصی یا محرمانه باشد.

## ۴. انتقال از 6R به 6C-2
- 6R-6: 235/235 Django، 63/63 مرورگر و Facet، 14/14 تأیید عملی کاربر. گزارش‌های تاریخی به دلیل اجرای قبل از این ابزار، metadata جدید git_before/git_after ندارند؛ این پذیرش تاریخی با SHAهای ثبت‌شده و تغییر صرفاً تست/مستندات حفظ می‌شود، نه با تولید گزارش جعلی. از فاز بعد فرمت جدید الزامی است.
- 6R-7: قرارداد، قالب و ابزار کنترل پیاده شده‌اند؛ تست اختصاصی ابزار در محیط محلی کاربر هنوز اجرا نشده. پس از تأیید آن، مرحله بعد 6C-2 (تاریخ‌ها، Saved/Facet پیش‌فاکتور با حفظ چهار q و عملیات) است. هیچ قابلیت Phase 7 یا مرحله دیگر جلو انداخته نمی‌شود.
- [موارد باز](UNIFIED_FILTER_PHASE_6R_ACCEPTANCE.md): رفتار no-op بازار، تفاوت q-only/marked، جمع مبلغ تاریخی، multiplicity تجمیع، HTTP benchmark رسمی؛ هیچ سیاست جدیدی تصویب نشده است. هنگام تأثیر تغییر جدید، قبل از اجرا تعیین تکلیف شوند.


### 6R-7 verification
User reported all tooling tests OK and requested 6C-2. 6R accepted. Future evidence gate applies from 6C-2; historical minimum counts remain lower bounds and runner current module/fixture counts govern.


### Phase 6UX shared visual amendment
مرجع ظاهری Phase 2 در موارد مشخص‌شده توسط [مصوبات 6UX](UNIFIED_FILTER_PHASE_6UX_SPEC.md) به‌روزرسانی می‌شود؛ حفظ امکانات و کنترل چهار صفحه مستقل اجباری است. تأیید طراحی مجوز حذف قابلیت یا نادیده گرفتن gate نیست. شواهد خودکار آخرین 6C-2R هنوز ارسال نشده؛ کاربر تأیید عملی و درخواست صریح شروع 6UX-1 داده است، بنابراین شواهد ترکیبی candidate جدید باید پیش از ادامه تکمیل شوند.

### 6UX-5 visual evidence amendment (2026-12-13)
- Current minimum 247 Django console tests, 89 named browser cases plus Facet Controller, and 16 distinct visual combinations for each of the four current list fixtures (64 total); current runner constants govern future expansion. Historical 6R reports remain valid historical evidence only.
- Checker now validates the matrix payload and PASS marker, dimensions/language/theme uniqueness and measurement types. Order conditional hidden calendars may report false; all three simple-list fixtures require true. Height is diagnostic, not a hard design threshold. This does not prove live behavior or authenticity.
- After the 6UX-5 tooling change, use fresh clean-candidate reports and 16 stdlib tooling tests. Complete separate records for the four pages and original inventory plus applicable UX rows, following [6UX acceptance](UNIFIED_FILTER_PHASE_6UX_ACCEPTANCE.md). No 6D until actual signoff and formal gate are recorded. The checker still cannot independently verify inventory completeness or authenticity.

### 6UX-5 follow-up — toolbar quick selector parity
User live feedback blocks 6UX closure. After the correction current automated minimums: 247 Django, 92 named browser cases (31/22/14/16/9) plus Facet Controller, all 64 visual combinations including toolbar popup checks, 16 tooling tests. Prior 89-case reports remain historical evidence only. UX-29 must be included in per-page acceptance records; preserve original controls and role semantics. No 6D until all live checks and the gate pass.

### 6UX-5 / UX-29 final user signoff and offline evidence validation (2026-12-14)
User explicitly confirmed all seven practical checklist items and UX-29 on the final tested candidate `df3df6b0ab4faf3e96b7a8f59528b9929b739919` and requested documentation, gate completion and continuation to 6D. Latest user reports (2026-12-13): Django 247/247 PASS (45.915s, 13:49:23.283605Z); browser 92/92 (31 Order, 22 Bazar, 14 Factor, 16 Quotation, 9 Saved) and independent Facet Controller PASS (13:49:05.349246Z); all four visual matrices 16/16, total 64/64, every calendarChecked=true; all error arrays empty and both reports same SHA with tracked_clean true before/after. Tooling 16/16 PASS (0.007s). User practical signoff 7/7 PASS (user attestation, not independently reproduced).
Four local acceptance records were prepared from the preserved 6R/6C-2 inventory and approved 6UX rows, 63 original/added business inventory entries plus 76 applicable UX page entries (UX-01–29 covered, UX-29 present on all four pages), and 9 live-check categories per page. User-reported acceptance is recorded as such; individual role IDs/device/deployed SHA and detailed live fault-injection traces were not separately supplied. The actual candidate checker and runner source were copied and Git blob hashes verified, then check(record, django, browser, current) executed for each record using the supplied browser report, accurately transcribed Django report and reported clean test-time git_after. All four returned no errors. GitHub branch HEAD independently verified at the candidate before this evidence-only documentation commit. This is offline consistency validation, not a new local CLI git_state() or independent live verification. See [final signoff](UNIFIED_FILTER_PHASE_6UX_SIGNOFF.md) for precise evidence, checksums and completion command. No raw user reports committed.
Status: AUTOMATED PASS + USER LIVE ACCEPTED + OFFLINE CHECK PASS (4/4); formal local CLI invocation at the original clean tested SHA remains pending. No new code/test changes, no retest required if using original reports on the unchanged tested checkout; do not relabel old reports to the documentation commit. Keep inherited decisions and security questions separately tracked, no new waiver. 6D next: prepare the pre-implementation products/inventory source inventory; do not implement a new page until the required local gate is recorded. No main/merge/deploy changes.

### 2026-12-14 — final local CLI acceptance (6UX-5 / UX-29)

User supplied the completed PowerShell loop invoking tools/check_unified_filter_acceptance.py in sequence for order, bazar, factor and quotation with the prepared per-page records and both original reports. All four outputs: {"status":"PASS","errors":[],"scope":"Evidence consistency only; not independent live acceptance"}. The loop completed without the conditional throw. Previous missing-file errors were resolved. The unchanged checker requires the record candidate, current clean tracked HEAD and both report revisions to match; the recorded candidate is df3df6b0ab4faf3e96b7a8f59528b9929b739919. No separate current git rev-parse output or independent live traces were supplied; the CLI result is user-reported. Combined with 247 Django, 92 named browser + Facet Controller, 64 visual combinations, 16 tooling tests and the prior explicit 7/7 practical signoff, **6UX-5 and UX-29 are ACCEPTED / CLOSED; local gate PASS 4/4**. 6C-2 combined acceptance is complete within this evidence scope. Historical deferred questions remain tracked; no new policy or security waiver. The documentation-only closure does not change the tested application revision or require relabeling historical reports. 6D-1 initial read-only audit is started in [UNIFIED_FILTER_PHASE_6D_AUDIT.md](UNIFIED_FILTER_PHASE_6D_AUDIT.md); no product implementation until the inventory, role/stock semantics and test plan are complete.

### 6D-1 — extended source inventory and characterization tests (2026-12-14)
Pinned source audit extended, including current main comparison, permission chain, native search semantics, receipts boundary, stock helpers and bulk operation risks. 22 original P rows retained, additional P-23–30 and R/RD rows documented in [6D audit](UNIFIED_FILTER_PHASE_6D_AUDIT.md). Main contains legitimate reserve badge and negative free quantity XLSX not yet present on this branch; preserve both in future integration. Added frozen product column reference and 12 characterization tests to the shared regression runner (259 Django expected minimum; browser 92 + Facet / matrix 64 / tooling 16 unchanged). No production code, migration, access rule, formula or main change. No Django execution by assistant; tests pending. 6D-2 read-only backend design must not silently change legacy mode, dynamic columns, or connect new filters to the unresolved bulk edit path. User approval required before changing role policies or inventory predicates. Audit source evidence complete for the initial SKU migration scope as documented; runtime baseline and access decision gates remain pending. Receipts/receipt details tracked separately, not silently migrated. Historical 6UX acceptance remains closed at its tested SHA.

### 6D-1 — user-supplied baseline test evidence (2026-12-14)
Tested candidate `dd2a04cd949874cb6e9dbb10f6b587dc29272b5c`. User supplied Acceptance Tool 16/16 OK (0.008s), dedicated SKU legacy contract 12/12 OK (0.168s), and complete Django regression 259/259 OK (38.977s), test DB destroyed. Django report timestamp 2026-12-14T08:14:53.265491+00:00; requested_suite=django, status=PASS, returncode=0, matching git_before/git_after revision and tracked_clean=true; all 27 listed modules including inquiry.test_unified_sku_legacy_contract. Browser NOT_RUN in this report; no browser/live/security acceptance is inferred. No UI/application code was changed by 6D-1. Earlier 6UX gate remains closed at its own accepted revision. Baseline automated gate PASS; the outstanding policy decisions and live/HTTP/role checks in 6D audit remain explicit. No implementation or authorization change implied by passing these tests. Next: 6D-2 backend only after confirming the proposed boundaries; preserve legacy q, dynamic columns and native search; keep stock predicates, saved/facet and mutation changes out until their respective phases and approved policies. This evidence-only update does not relabel the tested SHA.
