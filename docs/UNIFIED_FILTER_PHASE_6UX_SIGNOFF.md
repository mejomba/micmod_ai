# Phase 6UX-5 / UX-29 — ثبت تأیید نهایی و شواهد Gate

تاریخ ثبت: 2026-12-14 | برنچ: feature/unified-filter-system

- Candidate آزموده‌شده: `df3df6b0ab4faf3e96b7a8f59528b9929b739919`
- مرجع عملکرد اولیه: `3e845028f552c3c58c904d5310fa9b89cd5a3b5c` و قابلیت‌های افزوده مستند 6R/6C-2
- مرجع ظاهری: [Phase 2](UNIFIED_FILTER_PHASE_2_UI_UX_SPEC.md) + [6UX/UX-29](UNIFIED_FILTER_PHASE_6UX_SPEC.md)
- مرجع تغییرات 6UX: `5c2f72d4f2ae73417a13f93aeec95451a94967c5`؛ مقایسه GitHub تا candidate نشان‌دهنده 7 commit و 29 مسیر مرتبط با CSS/JS/قالب فیلتر، تست و مستندات است. هیچ فایل Backend، مدل یا Migration در این مقایسه تغییر نکرده است. این بازبینی محدوده سورس است، نه diff محیط نصب‌شده.
- این commit فقط مستندسازی شواهد است، نه candidate جدید برای تست و نه merge/deploy.

## ۱. شواهد خودکار کاربر (اجرای 2026-12-13)

| مجموعه | نتیجه |
|---|---|
| Django | 247/247 PASS — 45.915s، 13:49:23.283605Z |
| Order browser | 31/31 + 16/16 matrix |
| Bazar browser | 22/22 + 16/16 matrix |
| Factor browser | 14/14 + 16/16 matrix |
| Quotation browser | 16/16 + 16/16 matrix |
| Saved browser | 9/9 PASS |
| Facet Controller | PASS |
| Browser overall | 92/92 + Facet، 64/64 matrix، 13:49:05.349246Z |
| Acceptance Tool unit tests | 16/16 PASS — 0.007s |

هر دو گزارش روی SHA candidate، tracked_clean true قبل/بعد، Django returncode=0، تمام error arrays مرورگر خالی، تمام ترکیب‌های 1440x900/1024x768/768x900/390x640 × fa/en × light/dark در چهار fixture یکتا و calendarChecked=true. Scope: Django test DB و fixture با transport/API stub؛ نه اجرای مستقل پرتال.

## ۲. تأیید عملی صریح کاربر (2026-12-14)

متن تأیید: «تمام ۷ مورد پذیرش عملی Phase 6UX و اصلاحیه UX-29 را بررسی و تأیید کردم. نتایج را در مستندات ثبت کن و دروازه پذیرش نهایی را تکمیل کن تا وارد Phase 6D شویم.»

| مورد چک‌لیست ارائه‌شده | نتیجه |
|---|---|
| ظاهر و عملکرد سفارشات | PASS (user) |
| ظاهر و عملکرد سفارشات بازار | PASS (user) |
| ظاهر و عملکرد فاکتورها | PASS (user) |
| ظاهر و عملکرد پیش‌فاکتورها | PASS (user) |
| Dropdown فیلتر سریع در صفحات مربوطه | PASS (user) |
| حفظ تمام فیلترها، ویجت‌ها و امکانات قبلی | PASS (user) |
| فیلترهای ذخیره‌شده، زبان، تم و سطوح دسترسی | PASS (user) |

**پذیرش عملی کاربر 7/7 ثبت شد.** این تأیید به candidate آخرین گزارش نسبت داده می‌شود؛ SHA نصب‌شده در پرتال، نقش‌های دقیق آزمایش‌شده، شناسه نمونه‌های داده و لاگ تفکیکی مرورگر واقعی/دستگاه/خطای شبکه جداگانه ارائه نشده‌اند. PASS در فرم‌ها به معنی پذیرش اظهارشده کاربر همراه با شواهد regression مرتبط است، نه ادعای اجرای مستقل تک‌تک معیارهای زنده. تأیید 14/14 تاریخی در [6R acceptance](UNIFIED_FILTER_PHASE_6R_ACCEPTANCE.md) نیز حفظ شده است.

## ۳. Inventory تفکیکی و شواهد ساختاری Gate

ردیف‌های کامل نقش، مسیر، قبل/بعد و معیار آزمون در [6R audit](UNIFIED_FILTER_PHASE_6R_PARITY_AUDIT.md)، [6C-2 acceptance](UNIFIED_FILTER_PHASE_6C2_ACCEPTANCE.md) و [6UX spec](UNIFIED_FILTER_PHASE_6UX_SPEC.md) مرجع اصلی هستند. فرم‌های محلی از این ردیف‌ها تهیه شده‌اند. هیچ ID قدیمی حذف نشده است. UX-05 مشترک، UX-29 در هر چهار صفحه، و UX-23/24 طبق صفحه مربوط ثبت شده‌اند.

| صفحه | Inventory قدیمی/افزوده | UX اختصاصی علاوه بر مشترک | مجموع ردیف | check() |
|---|---|---|---:|---|
| order_list | O-01–13 | UX-01,09,16,24 | 32 | PASS (offline) |
| bazar_order_list | B-01–09 | UX-02,10,17,23 | 28 | PASS (offline) |
| factor_list | F-01–14, F-W1–7 | UX-03,11,18,23 | 40 | PASS (offline) |
| quotation_list | Q-01–20 | UX-04,12,19,24 | 39 | PASS (offline) |

UX مشترک در هر صفحه: UX-05,06,07,08,13,14,15,20,21,22,25,26,27,28,29. مجموع 63 ردیف عملیاتی + 76 ردیف UX در چهار صفحه = 139، پوشش همه 29 شناسه UX. هر رکورد شامل 9 دسته live_checks، نتیجه و منشأ تأیید است. موارد زیر با تأیید کلی کاربر و شواهد مرتبط ثبت شده‌اند؛ نه با ادعای اجرای مستقل هر زیرآزمون:

| دسته | شواهد اظهارشده/خودکار/سورس |
|---|---|
| legacy_filters | موارد 1–4 و 6 تأیید کاربر؛ 6R audit و regression |
| role_scope | مورد 7؛ آزمون ORM/role؛ بدون لاگ نمونه‌های مستقل نقش |
| independent_widgets | موارد 1–4 و 6؛ 14/14 تاریخی؛ حفظ ساختار مستقل |
| row_actions_reports_print_export | موارد 1–4 و 6؛ 6R تاریخی و تست‌های مرتبط |
| native_search_sort_paging | موارد 1–4 و 6؛ fixture و ORM |
| state_url_retry | عملکرد صفحات و UX-29 تأیید کاربر؛ سناریوهای URL/draft/retry/stale در fixture، بدون fault injection زنده مستقل |
| saved_facets | موارد 5 و 7؛ Saved 9/9 و Facet Controller PASS |
| visual_accessibility | موارد 1–5 و 7؛ ماتریس 16/16 برای هر صفحه |
| no_unrelated_changes | مورد 6؛ مقایسه سورس 7 commit/29 path |

### نتیجه اجرای واقعی تابع کنترل (آفلاین)

کد ابزارهای candidate از GitHub خوانده و کپی محلی آن‌ها با Git blob hash مطابقت داده شد:

- check_unified_filter_acceptance.py: `7de63acaf6b5a23ca2367fd8f5ab85ba2bc2e368`
- run_unified_filter_6r_regression.py: `09788a1c219b325569891f7be23f3ff059908c7d`

تابع اصلی check() روی هر چهار رکورد و JSON مرورگر ارسالی و JSON Django بازنویسی‌شده از متن دقیق گزارش کاربر اجرا شد. پارامتر current برابر git_after گزارش زمان تست بوده، نه یک git_state() جدید از سیستم کاربر. HEAD شاخه GitHub پیش از این commit برابر candidate بررسی شد. هر چهار نتیجه errors=[] بود. این کنترل ساختاری واقعی انجام شد؛ اجرای CLI روی checkout کاربر هنوز گزارش نشده است. ابزار حقیقت مستقل شواهد، تمام وضعیت فایل‌های untracked یا محیط عملیاتی را اثبات نمی‌کند.

SHA-256 فایل‌های محلی تهیه‌شده (گزارش خام محلی در Git commit نشده):

| رکورد | SHA-256 |
|---|---|
| order-acceptance-local.json | 486e4d7d044087d2fb09940b5fbd23d8dbd7b7b9bf49a0db560817c6febdef34 |
| bazar-acceptance-local.json | 7fdf0d2d6068e37d1b978f777443c41660cfdc7700f0cac30f9a1127e61afa9a |
| factor-acceptance-local.json | 34330dec536ee7b262df17b65b0079d95efed537d6851404df18ff68705d8f1b |
| quotation-acceptance-local.json | f513096be02b7e19af7bd78f2c2ce09ea3cba111b68ab08a646c3d03bf482cb2 |

## ۴. موارد باقی‌مانده و عدم تغییر سیاست

هیچ ایراد جدید blocking از candidate پس از UX-29 در گزارش‌های کاربر ذکر نشده است. open_issues خالی در رکوردهای محلی صرفاً ناظر به ایرادات تازه گزارش‌شده این candidate است؛ موضوعات به‌ارث‌رسیده [6R acceptance](UNIFIED_FILTER_PHASE_6R_ACCEPTANCE.md) حذف یا حل نشده‌اند: no-op تاریخی بازار، تفاوت q-only/marked، جمع ثابت ستون/صفحه فاکتور، کادر forceFactorBox طبق مبنا، multiplicity تاریخی join و HTTP benchmark رسمی Phase 5 (قبلاً برای ادامه معوق شده، نه PASS). هیچ سیاست جدید یا waiver امنیتی از تأیید کلی استنتاج نمی‌شود. در صورت ارتباط با فاز جدید، تعیین تکلیف پیش از تغییر لازم است.

## ۵. تکمیل اجرای محلی Gate و انتقال به 6D

رکوردهای چهارگانه آماده و offline PASS هستند. برای رعایت قرارداد موجود [rollout gate](UNIFIED_FILTER_ROLLOUT_GATE.md)، کاربر باید با گزارش‌های اصلی محلی و checkout تمیز candidate (نه commit جدید مستندات) دستور زیر را اجرا کند. رکوردها را خارج از commit و در ریشه checkout یا مسیر مناسب قرار دهید.

```powershell
git rev-parse HEAD
git status --short
foreach ($page in @('order','bazar','factor','quotation')) {
    python tools/check_unified_filter_acceptance.py --record "$page-acceptance-local.json" --django-report 6r-django-local.json --browser-report 6r-browser-local.json
    if ($LASTEXITCODE -ne 0) { throw "Acceptance failed: $page" }
}
```

HEAD باید `df3df6b0ab4faf3e96b7a8f59528b9929b739919` باشد؛ اگر قبل از این بررسی commit مستندات را pull کرده‌اید، از checkout/worktree جداگانه روی candidate و مسیر فایل‌های گزارش اصلی استفاده کنید. SHA گزارش‌ها را تغییر ندهید. اگر candidate/گزارش‌های اصلی بدون تغییر هستند، نیازی به تکرار Django یا مرورگر نیست. پس از چهار خروجی PASS با code 0، فقط نتیجه CLI ثبت می‌شود و Gate رسمی بسته خواهد شد.

**وضعیت (به‌روزرسانی 2026-12-14): 6UX ACCEPTED & CLOSED / automated PASS / user LIVE ACCEPTED / offline and local CLI consistency PASS 4/4.** 6D — Products/Inventory، مرحله بعدی: ممیزی read-only مسیرها و قابلیت‌های قبلی، pin مرجع و تهیه inventory قبل از کدنویسی. هیچ توسعه جدید 6D یا Merge انجام نشده است. استاندارد 6UX به همراه UX-29 و Gate دائمی برای همه صفحات آینده لازم‌الاجرا هستند.

### 2026-12-14 — final local CLI acceptance (6UX-5 / UX-29)

User supplied the completed PowerShell loop invoking tools/check_unified_filter_acceptance.py in sequence for order, bazar, factor and quotation with the prepared per-page records and both original reports. All four outputs: {"status":"PASS","errors":[],"scope":"Evidence consistency only; not independent live acceptance"}. The loop completed without the conditional throw. Previous missing-file errors were resolved. The unchanged checker requires the record candidate, current clean tracked HEAD and both report revisions to match; the recorded candidate is df3df6b0ab4faf3e96b7a8f59528b9929b739919. No separate current git rev-parse output or independent live traces were supplied; the CLI result is user-reported. Combined with 247 Django, 92 named browser + Facet Controller, 64 visual combinations, 16 tooling tests and the prior explicit 7/7 practical signoff, **6UX-5 and UX-29 are ACCEPTED / CLOSED; local gate PASS 4/4**. 6C-2 combined acceptance is complete within this evidence scope. Historical deferred questions remain tracked; no new policy or security waiver. The documentation-only closure does not change the tested application revision or require relabeling historical reports. 6D-1 initial read-only audit is started in [UNIFIED_FILTER_PHASE_6D_AUDIT.md](UNIFIED_FILTER_PHASE_6D_AUDIT.md); no product implementation until the inventory, role/stock semantics and test plan are complete.
