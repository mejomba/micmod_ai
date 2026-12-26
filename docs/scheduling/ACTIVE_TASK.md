# PH1C — وضعیت ادامهٔ کار

[Current integration checkpoint](#int-mejomba-01-fix-02) · [Frozen feature](#ph1c-git-checkpoint-01) · [شواهد مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) · [ماتریس آزمون](TEST_MATRIX.md#ph1c-release-closeout-01) · [پذیرش ۱C](ACCEPTANCE_PORTAL_PHASE1C.md). بخش‌های قبلی سابقهٔ نسخه‌های پیشین هستند.

## INVOICE-PRINT-ACCESS-01

**2026-12-26 · Supervisor review pending.** The owner approved a [print-only exception](../../factor/PRINT_ACCESS.md#invoice-print-access-01) to FIX-02 for the four accounting and warehouse groups. The [regression matrix](TEST_MATRIX.md#invoice-print-access-01) and private portal checks await owner execution. Production rollout and existing scheduling checkpoints continue independently.

## PROD-FORECAST-READY-09

**Current checkpoint · 2026-12-25.** The owner requested a single bootstrap for the separate private system. The [installation](README.md#prod-forecast-ready-09--scheduling-installation) uses a clean prod-forecast-ready-09 branch from published mejomba_dev 34c24bf870f00bbbe16fbfdfbc1b7a22572de82c and backup/pre-prod-forecast-ready-09-34c24bf8. The published 37853473 bootstrap passed 13/13 owner PostgreSQL tests with clean teardown. The Windows checkout then reported a checksum mismatch for china_2026.csv. The compatibility fix passed offline checks. The expanded 15-test run, private retry and manual acceptance remain pending. The [operator guide](OPERATIONS.md#prod-forecast-ready-09) supersedes manual initial configuration for an empty installation. The existing production approvals and no-build constraints apply.

## PROD-FORECAST-READY-08

**Previous checkpoint · 2026-12-25.** The supervisor accepted the owner’s READY-07 technical results. The [integration and rollout guide](PROD-FORECAST-READY-08.md) contains the owner publication command, original workspace transition, production preflight and no-build sequence. The approved review is 0bb4a8b153515fa6263c4f86a1bdcbd496149a19. The final checkpoint adds documentation only. Manual portal acceptance, publication and production verification remain open.

## PROD-FORECAST-READY-07

The [final policy](PROD-FORECAST-READY-07.md) uses provisional CHN for missing origins. Attempt 02 passed 2/2 focused, 26/26 targeted, clean teardown, six private v3 upgrades and both audits. Protected inventory, earlier history and actual pins were preserved. Retain the isolated checkout and lab.

## PROD-FORECAST-READY-06

The [accepted validation](PROD-FORECAST-READY-06.md) covers 152 clean PostgreSQL tests, 857 paired previews, six upgrades, both audits and protected history. The automatic sweep included 1,352 Orders including 495 terminal cases. The owner retained the ten-job drain limit. The strict v2 origin settings and private runner steps are historical.

## PROD-FORECAST-READY-05

The accepted pilot stored 240 revisions for 20 Orders. All 1,558 unknown workflow cases are pre-trade. The [full private validation](PROD-FORECAST-READY-05.md) covers the remaining 837 eligible Orders in nine explicit-ID batches, reuses both published policies and verifies 10,284 current targets. Owner execution succeeded. The saved evidence reconciles all 857 Orders and 20 unchanged replay cases. Automatic scheduling remains disabled.

## PROD-FORECAST-READY-04

The supervisor confirmed the restore, ten migrations and protected records. The [private pilot](PROD-FORECAST-READY-04.md) uses the existing lab and supersedes the earlier restore continuation. Both policies and twenty eligible Order forecasts are authorized on that copy only. No real Packing documents exist in the restored inventory. The owner completed the pilot. Preserve the deferred portal checks.

## PROD-FORECAST-READY-03

The owner supplied the successful READY-02 PostgreSQL 19 results. The accepted checkout and hashes are preserved. The [private backup runbook](PROD-FORECAST-READY-03.md) supersedes the earlier next-step instructions. The supervisor approved the one-command owner restore using existing disk space. Preliminary prompts and size estimates are superseded. The runner performs automatic compatibility and isolation checks and stops at 6 GiB free. A nonempty migration plan still requires separate approval. Owner preflight stopped on external objects. The revised runner preserves the foreign schema on a disabled local stub and excludes the production server and user mapping. The owner’s isolated bootstrap stopped on a PostgreSQL 19 locale setting. The corrected [one-command recovery](PROD-FORECAST-READY-03.md#one-owner-command) checks rollback and emptiness before reuse. The owner’s TAR restore completed in 57.704 seconds with exit zero and no abort. The foreign guard stopped on another session. The [resume command](PROD-FORECAST-READY-03.md#one-owner-command) continues on the restored target. The foreign guard passed. The owner authorized the ten saved forward migrations on this lab after history reconciliation. The owner completed all ten migrations and reconciled 884 history rows. The pre-seed audits identified both absent policies. Portal acceptance remains open.

## PROD-FORECAST-READY-02

**2026-12-25 | Supervisor review pending.** Verified GitHub identity `mejomba`, remote `mejomba_dev` and clean sibling checkout `/home/mojtaba/w/micmod_ai-prod-forecast-ready`. Local branch `prod-forecast-ready-02` and pre-phase backup `backup/pre-prod-forecast-ready-02-57bf4c00` start at `57bf4c0033125acf43e09eb1e17848b89cf37415`, tree `1126c4f60376e978488b274024156dbaba8a88d6`. The previous feature branch and original working files remain untouched. This checkpoint supersedes the earlier pre-integration continuation instructions below.

Review the uncommitted [coverage implementation and acceptance](PROD-FORECAST-READY-02.md). Only the owner executes the [PostgreSQL gate](TEST_MATRIX.md#prod-forecast-ready-02) and [operational inspection](OPERATIONS.md#prod-forecast-ready-02). No subsequent work or integration until review and confirmation. Preserve the [deferred private checks](INT-MEJOMBA-01-PORTAL.md).

**Owner test preparation.** The supervisor approved runtime testing. The owner's mount inspection placed the existing portal-test web container on the original checkout. Use the [new isolated runner](PROD-FORECAST-READY-02.md#owner-technical-gate) instead. All runtime checks remain pending. The separate private portal gate retains its status.

## PH1B-UX-01

فاز ۱B باز است. مالک رابط جداگانهٔ قبلی را رد کرد و اجرای موفق آزمون‌های پس از PH1B-FIX-01 را گزارش کرد. تعداد، skip و حالت پایگاه آزمون گزارش نشده‌اند. فاز ۱C در دامنه نیست.

## مبنا و محدودیت‌ها

- شاخهٔ محلی `feature/workflow-scheduling-engine`، یک commit جلوتر از tracking محلی، با HEAD و backup محلی `backup/pre-portal-completion-phase1b-20261223-aeb74313` هر دو برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`. مالک origin و هویت پیکربندی‌شدهٔ Git هر دو `mejomba` هستند. CLI گیت‌هاب روی میزبان نصب نیست.
- تغییرات ثبت‌نشدهٔ ۱B/FIX-01 و فایل‌های محیط آزمون و نسخهٔ پشتیبان موجود حفظ می‌شوند. مدل مستقل و D1–D6 معتبرند. بدون migration جدید، عملیات production، تغییر git یا فراخوانی واقعی Shop/Sepidar.
- دسترسی Docker در sandbox پیش‌فرض رد شد و دسترسی مجاز به پروژهٔ موجود برقرار شد. PostgreSQL و مرورگر در وضعیت‌های جداگانهٔ milestones ثبت می‌شوند. سهمیهٔ جاری قابل اندازه‌گیری در ابزارهای این نشست نیست.

## وضعیت تاریخی PH1B-UX-02-FIX-01

کار در این checkpoint PH1B-UX-02-FIX-01 است. اصلاح Add، بازبینی UI، smoke Chrome و گیت کامل تکمیل شده‌اند. شواهد در سند پذیرش و لاگ‌های `/tmp/micmod-ux02-*` ثبت‌اند. پذیرش دستی مالک و فاز ۱B بازند. بخش‌های UX-01 سابقهٔ گیت قبلی‌اند.

## تاریخچهٔ اجرا

### ذخیرهٔ ترکیبی — پیاده‌سازی اولیه

- `order/packing_proposals.py`: دستور typed، parser مستقل، قفل گروهی پیشنهادها و writer مشترک با endpoint تکی. `order/views.py`: اتصال Save به قرارداد جدید و رد ارسال همزمان دستور پیشنهاد و تغییر مرحله.
- `python3 -m compileall` برای دو فایل و `git diff --check` موفق بودند. آزمون Django هنوز اجرا نشده است.
- بررسی فقط‌خواندنی Docker با مجوز ابزار موفق شد. پروژهٔ `portal-test` فعال است و `top web` در زمان بررسی runner آزمون دیگری نشان نداد. preflight کامل هنوز لازم است.
- HEAD و backup بدون تغییر. گام بعد: حالت unified در DataTable با scope والد و خواندن eligibility به‌صورت دسته‌ای.

### انتخابگر — پیاده‌سازی اولیه

- `order/views.py`: حالت `mode=unified` در DataTable فعلی، scope والد، ظرفیت واقعی و ماندهٔ سفارش جدا، جست‌وجوی SKU و پارت مؤثر و ترتیب ثابت صفحه‌بندی. حالت عادی همچنان قرارداد قبلی را دارد. `order/packing_proposals.py`: اشتراک قید مرحله و مانده با سرویس موجود.
- API نسخهٔ نصب‌شدهٔ `django-ajax-datatable` در کانتینر فقط خوانده شد. Syntax Python و `git diff --check` موفق بودند. آزمون Django هنوز اجرا نشده است. HEAD و backup ثابت‌اند.
- گام بعد: رندر در Selected Items، حفظ selectorهای عملیاتی و اتصال staging و خطای ردیفی به Save.

### ردیف‌ها و Save — پیاده‌سازی اولیه

- `quick_packing_create.html`، `proposals.html`، `proposal_row.html` و `packing_proposals.js`: پنل و درخواست‌های مستقل رابط جای خود را به ردیف‌های Selected Items، تصمیم‌های مرحله‌بندی‌شده و یک Save دادند. selectorهای عملیاتی همچنان فقط ردیف واقعی را می‌گیرند.
- `packing_proposal_views.py`: ردیف‌های pending پیش از تاریخچه، نشان تأیید روی ردیف واقعی فعال و نگهداری تاریخچهٔ حذف‌شده. بازخوانی گروهی metadata پیشنهاد.
- بررسی syntax فایل JS، compileall و diff --check موفق بود. مرورگر و تست‌های Django هنوز گیت باز دارند. HEAD و backup ثابت‌اند.
- گام بعد: گسترش تست‌های ۱B برای DataTable و Save و اجرای preflight، سپس رفع خطاهای مشاهده‌شده و تکمیل مستندات.

### دور اول PostgreSQL

- preflight موفق: PostgreSQL 19.0، DB پرتال `portal_test` و DB اختصاصی `test_portal_test`، بدون runner هم‌زمان.
- check موفق با شش هشدار موجود، makemigrations بدون تغییر، migrate plan بدون عملیات، findstatic فایل درست را یافت.
- اجرای اول ۱B با keepdb، ۲۶ آزمون در ۷۲٫۸۱۴ ثانیه، چهار error رندر از نبود load l10n و دو failure از جایگزین‌شدن query string توسط Django Client در helper آزمون. اصلاح‌ها اعمال شدند. نتیجهٔ دور اول FAIL است.
- مستندات طراحی، ماتریس، runbook، وضعیت و راهنمای عملی U01–U06 به‌روز شدند. گام بعد: اجرای دوبارهٔ suite ۱B، سپس سایر بسته‌ها و clean به‌ترتیب. شواهد مرورگر هنوز NOT RUN.

### تطبیق بعد از وقفهٔ سهمیه

- HEAD و backup دوباره برابر SHA مصوب‌اند. شاخه ثابت است و index خالی است. فایل‌های Docker و SQL و تغییرات پایه موجودند.
- اجرای دوم keepdb از قبل پایان یافته است. ۲۶ آزمون در ۴۸٫۱۱۶ ثانیه، یک failure در رشد query انتخابگر (۸۲ در برابر ۴۹). تمام خطاهای رندر و helper دور اول رفع شدند. runner دیگری در `top web` مشاهده نشد. عملیات migration ناتمام مشاهده نشد.
- گام بعد: حذف ارزیابی property قیمت روی سطر deferred پیش از رندر annotation، تصحیح count و offset یکپارچه، سپس اجرای مجدد هدفمند و بسته‌های اصلی در هر دو حالت.

### اصلاح انتخابگر پس از اجرای هدفمند

- اجرای هدفمند یک تست در ۱٫۲۳۷ ثانیه به بررسی جست‌وجوی شماره رسید، پس قید N+1 گذشت. تنها failure از فرض تطبیق دقیق به‌جای جست‌وجوی جزئی فعلی بود. اکنون تست، وجود سفارش و تطبیق جزئی را بررسی می‌کند.
- `order/views.py`: دامنه و قیمت در مسیر جزئیات نیز کنترل می‌شوند. شمارش فیلترشده/کل و offset واقعی فقط در حالت unified است. `test_packing_proposals.py`: هر دو GET و POST جست‌وجو، عدم افشای مبلغ و جزئیات خارج از scope.
- قالب و JS: ترجمهٔ زندهٔ مرحله، علت و تصمیم، نشان متنی واقعی و جلوگیری از تغییر ورودی حین Save اضافه شدند. بررسی syntax و diff موفق است.
- گام بعد: اجرای پنج بسته به‌ترتیب روی DB اختصاصی با keepdb و سپس clean پس از موفقیت. لاگ‌ها در `/tmp/micmod-ph1b-{keep,clean}-*.log` نگه‌داری می‌شوند. مرورگر مالک و گیت clean فعلاً بازند.

### گیت فنی در حال اجرا

- اجرا روی پیش‌نیاز تأییدشدهٔ PostgreSQL 19.0 و `test_portal_test`. بستهٔ ۱B با keepdb شامل ۲۶ PASS در ۵۵٫۸۵۳ ثانیه و focused فاز ۱A شامل ۹۵ PASS در ۱۱٫۱۵۰ ثانیه بودند. هر دو صفر failure/error/skip.
- آزمون Node با DOM جایگزین، stage ویرایش، تأیید مقدار ویرایش‌شده، رد، Undo، رقم فارسی و قفل ورودی حین Save را اجرا کرد. این مشاهده، پذیرش مرورگر محسوب نمی‌شود.
- گام ادامه: خروجی runner سری `bash /tmp/micmod-ph1b-run-gates.sh keep` و لاگ هر گروه را بخوانید، هر failure باقی‌مانده را اصلاح کنید و سپس سری clean را با همان preflight اجرا کنید. runner هم‌زمان راه‌اندازی نشود. HEAD و backup ثابت‌اند.

### رگرسیون‌های keepdb و اصلاح

- اجرای گروهی اولیه: ۱B (۲۶)، focused ۱A (۹۵) و regression ۱B (۱۲۹) PASS. در regression ۱A، یک failure از تغییر تقدم خطای ظرفیت نسبت به نبود کاربر شروع گردش (۱۷۲ اجرا). Quick Packing در ۱۴۷ اجرا دو error مربوط به request ناقص fixture و دو failure ترجمه داشت.
- تقدم ساخت workflow به مسیر پیشین بازگشت. پس از اعتبارسنجی/ثبت واقعی و پیش از دستورات پیشنهاد اجرا می‌شود. کل تراکنش همچنان مشترک است. fixtureهای Query و Permission از درخواست واقعی Django استفاده می‌کنند و assertionها حفظ شدند. واژه‌های جدید در `assets/lang/{fa,en}.json` اضافه و پوشش تست به قالب ردیف پیشنهاد تعمیم داده شد.
- گام ادامه: سه تست/ماژول fixture و تست خطای ظرفیت را هدفمند اجرا کنید. پس از PASS، سری نهایی keepdb و clean را اجرا کنید. مرورگر NOT RUN. HEAD و فایل‌های محیط دست‌نخورده‌اند.

### اجرای نهایی پس از اصلاح

- ۱۱ آزمون هدفمند رندر، ترجمه، حفظ مجوز، annotations و خطای ظرفیت در ۰٫۵۴۷ ثانیه با keepdb موفق شدند. اجرای ترتیبی گیت کامل با session شناسهٔ `29756` آغاز شد. runner در صورت PASS همهٔ keepdbها، cleanها را هم به‌ترتیب با preflight جدا اجرا می‌کند. شواهد نتیجه از لاگ هر گروه خوانده شود.
- گام ادامه: نتیجهٔ هر گروه را پیش از اعلام PASS ثبت کنید. راهنمای دستی U01–U06 و fixture محلی تکمیل شده‌اند. مشاهدهٔ انسانی هنوز NOT RUN است.

### پایان keepdb و آغاز گیت clean

- پنج بسته روی worktree اصلاح‌شده PASS شدند. ۱B برابر ۲۶/۵۶٫۶۴۹ ثانیه، focused ۱A برابر ۹۵/۱۰٫۷۴۳، regression ۱A برابر ۱۷۲/۲۴٫۵۰۶، regression ۱B برابر ۱۲۹/۴٫۴۷۹، و Quick Packing برابر ۱۴۷/۰٫۷۲۳. شکست، خطا و skip صفر. بستهٔ Quick Packing در این اجرا SimpleTestCase بود و Django برای آن DB ایجاد نکرد.
- پنج بستهٔ clean به‌ترتیب با preflight همان session اجرا می‌شوند. فقط `test_portal_test` هدف بازسازی Django است. `portal_test` پایگاه مرورگر QA است.
- گام ادامه: نتیجهٔ clean را در `/tmp/micmod-ph1b-clean-*.log` بخوانید، سپس شواهد قطعی را به راهنمای پذیرش و ماتریس منتقل کنید. `git diff --check` موفق و index خالی است. HEAD و backup ثابت‌اند.

### پوشش تکمیلی پیام‌ها و رفتارهای همجوار

- بررسی `test_packing_error_messages` نشان داد هر کلید خطای سرور باید در هر شش فرهنگ فعلی ترجمه شود. دو کلید «سفارش در دسترس نیست» و «مقدار نامعتبر» به فرهنگ‌های fa/en/gr/it/ru/sp اضافه شدند. assertion قبلی معتبر است.
- گام ادامه پس از پایان runner اصلی: regression تکمیلی پیام، ارز، کارتن/وزن، تاریخچه، timeline، XE و لینک Quick را در حالت clean اجرا کنید. اجرای هم‌زمان مجاز نیست.

### نخستین نتیجهٔ clean

- بستهٔ ۱B روی بازسازی واقعی `test_portal_test`، ۲۶ PASS در ۶۰٫۳۰۰ ثانیه و صفر failure/error/skip. migrationهای 0147 تا 0149 در نصب تازه ثبت شدند. آزمون مستقل rollback/forward و همهٔ رقابت‌ها اجرا شدند.
- گام ادامه: clean فاز ۱A، regressionهای ۱B و Quick Packing در runner اصلی، سپس بستهٔ تکمیلی. نیازی به تکرار بستهٔ ۱B تا زمان تغییر کد مربوط وجود ندارد.

### clean فاز ۱A و بررسی دارایی‌ها

- focused فاز ۱A روی DB بازسازی‌شده، ۹۵ PASS در ۱۱٫۹۳۵ ثانیه و صفر failure/error/skip. regression فاز ۱A به بازسازی DB خودش رسیده است.
- فایل JS و شش فرهنگ ترجمه از مسیر `/assets/` پرتال محلی با پاسخ موفق HTTP دریافت و با worktree تطبیق داده شدند. این یک چک دارایی است. U01–U06 مرورگر همچنان NOT RUN‌اند.
- قدم بعد خواندن نتیجهٔ regressionهای clean و اجرای بستهٔ تکمیلی است. فاز بعد در انتظار پذیرش مالک است.

### clean رگرسیون ۱A

- رگرسیون فاز ۱A روی بازسازی `test_portal_test`، ۱۷۲ PASS در ۲۳٫۰۰۶ ثانیه و صفر failure/error/skip.
- گروه regression فاز ۱B اکنون در بازسازی مستقل running است. پس از گروه Quick Packing، بستهٔ تکمیلی را با `--noinput` و preflight اجرا کنید. فایل Bash آرایهٔ مکمل در `/tmp/micmod-ph1b-adjacent.sh` و تعریف قابل بازیابی در سند پذیرش است.

### پایان گیت اصلی

- هر پنج گروه clean PASS. regression فاز ۱B برابر ۱۲۹ PASS در ۴٫۴۱۶ ثانیه و Quick Packing برابر ۱۴۷ PASS در ۰٫۳۳۴ ثانیه. Quick Packing در هر دو حالت DB ایجاد نکرد. مجموع هر حالت ۵۶۹ اجرا است. نتیجهٔ همهٔ گروه‌ها در سند پذیرش ثبت شد.
- اجرای تکمیلی clean در session `35936` پس از پایان گیت اصلی آغاز شد. دستور دقیق شامل `source /tmp/micmod-ph1b-adjacent.sh` و `./portal-test-dc exec -T web python manage.py test "${packing_adjacent[@]}" --noinput -v 2` پس از preflight است.
- اقدام بعد خواندن `/tmp/micmod-ph1b-clean-adjacent.log`، ثبت تعداد واقعی و بررسی نهایی diff/staged و تحویل U01–U06 است. مرورگر NOT RUN. پذیرش فاز ۱B باز است.

### رگرسیون تکمیلی و اصلاح fixture ارز

- اولین اجرای clean مکمل، ۶۱ تست در ۰٫۲۸۴ ثانیه و یک error. `test_datatable_exposes_currency_id_without_fk_join` بدون request به متد وابسته به scope کاربر فراخوانی می‌کرد. همین پیش‌نیاز در HEAD پذیرفته‌شدهٔ ۱A نیز وجود دارد.
- `order/test_packing_currency_conversion.py` اکنون درخواست ساختگی دارای هویت آزمون می‌دهد. assertionهای SQL و ممنوعیت اتصال deferred حفظ شدند. فایل اجرایی محصول در این مرحله تغییر نکرد.
- اقدام بعد اجرای دوبارهٔ همهٔ ۶۱ تست مکمل clean و تأیید نهایی Django، مستندات و Git است.

### تحویل PH1B-UX-01

- clean تکمیلی پس از اصلاح fixture ارز، ۶۱ PASS در ۰٫۳۲۱ ثانیه و صفر failure/error/skip. تست Django دیتابیس اختصاصی `test_portal_test` را ساخت و پس از موفقیت حذف کرد. مجموع گیت clean ۶۳۰ اجرا و keepdb اصلی ۵۶۹ اجرا است.
- check نهایی ۶ هشدار شناخته‌شده و صفر خطا داشت. makemigrations تغییر پیدا نکرد و plan، عملیات migration معوق نشان نداد. آزمون رگرسیون پیشین و نتایج گزارش‌شدهٔ مالک با شواهد UX-01 ادغام نشده‌اند.
- تغییرهای اصلی در views و سرویس‌های پیشنهاد، قالب Quick و partialها، JS و فرهنگ‌ها، تست HTTP/رقابت و fixtureهای رگرسیون، و اسناد فاز هستند. مدل و migration موجود و فایل‌های محیط آزمون مبنای اجرای باقی مانده‌اند.
- HEAD و backup هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و index خالی است. تغییرات پیشین worktree حفظ شده‌اند.
- قدم بعد، پذیرش عملی مالک در `http://127.0.0.1:1000/order/quick_packing/` با دادهٔ مصنوعی و ثبت U01–U06 است. وضعیت شواهد مرورگر NOT RUN. فاز ۱B باز است.

### PH1B-UX-02 — درخواست تکمیلی مالک و checkpoint

- مبنا و backup همان `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و شاخهٔ مصوب؛ origin و user.name محلی mejomba. مالک فقط نمایش تأیید روی ردیف واقعی را پذیرفت، و پنج اصلاح نمایش را خواست.
- پیاده‌سازی: آکاردیون cancelled و خلاصهٔ تاریخچه، جزئیات نام/زمان ثبت و تصمیم از مدل موجود، total مؤثر، جابه‌جایی metadata از سلول مخفی به JSON در unified، قالب‌بندی نمایشی input و اعداد. فایل‌های views/read service/templates/JS/locale/tests و اسناد مرتبط. هیچ تغییر مدل/migration/seed/worker یا API واقعی.
- Node دو تست PASS، Python مستقل چهارده تست PASS، compileall و syntax inline JS با جایگزینی تگ‌های قالب و JSON/translation و diff check موفق. دسترسی Docker socket رد شد؛ هیچ preflight زنده، Django/PostgreSQL، clean، asset HTTP یا پذیرش مرورگر UX-02 اجرا نشده است.
- اقدام بعد: از [سند پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02) preflight و suiteها را سری اجرا کنید، هر خطا را رفع کنید، سپس U01–U10 را با دادهٔ مصنوعی و نقش‌های مصوب بررسی کنید. بدون commit/push/reset و شروع ۱C. سهمیهٔ فعلی نامعلوم.

### PH1B-UX-02-FIX-01 — بازبینی مستقل و بازتولید

- شاخه، origin و هویت محلی `mejomba` تأیید شدند. HEAD و backup هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و index خالی است. تغییرات پیشین حفظ می‌شوند.
- مالک ۱۹ آزمون و دو `KeyError: 'pk'` گزارش کرد. مستقلاً هر دو تست هدفمند را با keepdb روی PostgreSQL 19.0 و `test_portal_test` اجرا کردم. ۲ اجرا در ۰٫۶۷۳ ثانیه، ۲ error. serializer نصب‌شده JSON را از ستون‌های تعریف‌شده می‌سازد، `id` را به `pk` تبدیل می‌کند و `DT_RowId` جداست. حذف ستون مخفی، `pk` را از قرارداد فرستاده‌شده به Add حذف کرده است.
- دامنهٔ اصلاح، قرارداد شناسه و metadata، بازبینی آکاردیون و actor/time و محدودکردن قالب‌بندی به لایهٔ نمایش است. مدل، D1–D6، قفل، مسیر Save و دادهٔ واقعی خارج از تغییرند.
- قدم بعد افزودن `pk` مستقیم در JSON unified و آزمون HTTP metadata هر دو نقش و حالت، سپس مرورگر و گیت کامل keepdb/clean.

### اصلاح قرارداد و اجرای هدفمند

- `order/views.py` شناسهٔ رشته‌ای `pk` را مستقل از ستون‌ها و در کنار `DT_RowId` به JSON unified می‌افزاید. تعداد کل مؤثر ستون عددیِ مستقل دارد. `test_packing_proposals.py` کل metadata ردیف واقعی و پیشنهادی، ترتیب بر تعداد کل، و قیمت نقش مجاز/غیرمجاز را با درخواست واقعی HTTP می‌سنجد.
- `quick_packing_create.html` و JS فقط پس از ایجاد/بازنشانی ورودی و رویدادهای لازم قالب را همگام می‌کنند. focus، name/value و validation بومی حفظ شده‌اند. عدد اعشاری عادی/نمایی بدون گردکردن نمایش داده می‌شود. آکاردیون و ثبت/تصمیم با scope قبلی بازبینی شدند.
- اجرای متمرکز PostgreSQL با keepdb، ۴۴ تست در ۷٫۷۹۵ ثانیه، صفر error/failure/skip. دو خطای اولیه اکنون گذشتند.
- قدم بعد smoke واقعی Chrome روی LiveServerTestCase و دادهٔ مصنوعی test_portal_test، سپس گیت کامل. پذیرش مالک همچنان NOT RUN است.

### مرورگر و آغاز گیت کامل

- در Chrome واقعی روی LiveServerTestCase، افزودن/حذف/افزودن مجدد واقعی، افزودن پیشنهادی، برند و قیمت مجاز، مقدار خام و نمای جداشده در blur، آکاردیون و نام/زمان و Save ترکیبی تا بازخوانی سند مشاهده شدند. پایگاه نیز ردیف واقعی ۱۰۰۰٫۵ و پیشنهاد ۱۲۳۴٫۵۰۰۰ را تأیید کرد. نخستین smoke با خطای موجود flatpickr در ویجت مشترک و سپس خطای تکمیل در هارنس موقت روبه‌رو شد. هیچ‌یک مسیر Add را متوقف نکردند. تأیید HTTP جداگانه تست DB مرورگر را PASS کرد.
- گام بعد تکرار خودکار smoke با خواندن کوکی CSRF از خود صفحه، سپس هر پنج بستهٔ keepdb و clean و مکمل clean به‌صورت سری. گیت هنوز از روی خروجی نهایی تأیید نشده است. لاگ‌ها `/tmp/micmod-ux02-*.log` و لاگ موقت مرورگر فقط برای اجرای محلی‌اند.

### smoke مرورگر PASS

- Chrome 158 با کلیک واقعی، دادهٔ مصنوعی LiveServerTestCase، DB اختصاصی، دارایی‌های محلی و درخواست خارجی مسدود، همهٔ assertionهای Quick Packing را گذراند. Django smoke یک PASS در ۵٫۰۴۰ ثانیه داد. مراحل شامل افزودن/حذف/افزودن مجدد واقعی، افزودن پیشنهادی، metadata، آکاردیون، ورودی خام، Save و بازخوانی بودند. خطای مجزای flatpickr ویجت مشترک ثبت شد.
- session `43750` اکنون پنج بستهٔ keepdb و سپس همان clean و بستهٔ مکمل را سری اجرا می‌کند. قدم بعد خواندن `/tmp/micmod-ux02-{keep,clean}-*.log` و ثبت نتیجهٔ واقعی است. HEAD و backup ثابت‌اند. پذیرش مالک NOT RUN.

### نخستین بستهٔ گیت نهایی

- فاز ۱B با keepdb، ۲۸ PASS در ۱۰۸٫۰۳۹ ثانیه و صفر شکست، خطا یا skip. رقابت‌های PostgreSQL، migration و قرارداد شناسه/metadata در همان بسته‌اند.
- runner `43750` در حال اجرای سری بسته‌های ۱A و Quick Packing است. پس از PASS به clean می‌رسد. نتیجهٔ پایگاه مرورگر همچنان به مشاهدهٔ مالک وابسته است.

### پایان keepdb

- پنج بسته PASS، به‌ترتیب ۲۸/۱۰۸٫۰۳۹ ثانیه، ۹۵/۱۱٫۱۱۷، ۱۷۲/۲۳٫۳۰۰، ۱۲۹/۴٫۵۵۵، ۱۴۷/۰٫۲۲۲. مجموع ۵۷۱، failure/error/skip صفر. مجموعهٔ Quick Packing مستقل در این اجرا DB نخواست. رگرسیون‌های عملیاتی و رقابت اجرا شدند.
- session `43750` وارد clean شده است. قبل از هر بسته preflight جدا دارد و فقط `test_portal_test` بازسازی می‌شود. قدم بعد خواندن نتیجهٔ بسته‌های clean و ثبت در سند پذیرش است. مرورگر مالک باز است.

### clean فاز ۱B

- ۲۸ آزمون فاز ۱B روی بازسازی واقعی `test_portal_test` در ۶۲٫۲۴۴ ثانیه PASS، با صفر شکست، خطا و skip. نصب 0147 تا 0149 و تست برگشت/نصب 0149 در همین گیت انجام شد.
- دریافت فقط‌خواندنی JS و شش فرهنگ از `/assets/` پرتال محلی با فایل‌ها تطبیق داشت.
- قدم بعد نتیجهٔ clean دو بستهٔ ۱A، regression عملیاتی، Quick Packing و مکمل را از اجرای جاری بخوانید.

### clean هدفمند ۱A

- ۹۵ آزمون هدفمند فاز ۱A روی DB بازسازی‌شده در ۱۲٫۸۹۸ ثانیه PASS، بدون شکست، خطا یا skip.
- رگرسیون فاز ۱A در حال نصب migration روی `test_portal_test` است. اجرای `43750` هنوز فعال است. پس از گیت، شواهد هر گروه و ریسک مشاهده‌شده در Chrome در سند پذیرش خواهند ماند.

### clean رگرسیون ۱A

- ۱۷۲ آزمون روی DB بازسازی‌شده در ۲۴٫۰۶۹ ثانیه PASS، صفر شکست/خطا/skip. clean مربوط به regression فاز ۱B اکنون در جریان است.
- قدم بعد نتیجهٔ ۱B عملیاتی و Quick Packing، سپس مکمل clean و بررسی Django را بخوانید. اسکریپت موقت `/tmp/micmod-ux02-record-evidence.py` خلاصهٔ logs را فقط در صورت داشتن شواهد PASS هر گروه ثبت می‌کند. فضای Git همچنان بدون staged entry است.

### پایان پنج بستهٔ clean اصلی

- regression عملیاتی فاز ۱B روی بازسازی مستقل DB با ۱۲۹ PASS در ۴٫۹۴۷ ثانیه گذشت. Quick Packing با `--noinput` و بدون استفاده از DB، ۱۴۷ PASS در ۰٫۲۴۲ ثانیه داشت. نتایج پنج بستهٔ اصلی در دو حالت همسان و هر حالت ۵۷۱ اجرا است.
- بستهٔ تکمیلی با preflight مستقل آغاز شد. قدم بعد ثبت نتیجهٔ تکمیلی و وضعیت Django/schema/static، سپس بررسی نهایی diff و تحویل پذیرش دستی است.

### تحویل FIX-01

- گیت کامل ۵۷۱ اجرا در keepdb و ۶۳۲ اجرا در clean (شامل ۶۱ تکمیلی)، صفر شکست، خطا و skip. تست‌های Node دو PASS و smoke مرورگر و DB هم PASS. بررسی Django با ۶ هشدار شناخته‌شده، بدون migration تازه یا عملیات معوق. static finder و HTTP دارایی موفق.
- مدل، D1–D6، مسیر نوشتن، migration موجود و فایل‌های محیط دست‌نخورده‌اند. HEAD و backup هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`، index خالی و تغییرهای قبلی محفوظ‌اند.
- قدم بعد اجرای U01–U10 مالک روی `http://127.0.0.1:1000/order/quick_packing/` و ثبت نتیجهٔ مشاهدهٔ واقعی است. فاز ۱B باز است. فاز ۱C آغاز نشده است.

## PH1B-UX-03

- شاخه، HEAD، backup و هویت محلی Git با checkpoint مصوب برابرند. index خالی بود. تغییرات پیشین worktree حفظ شدند.
- مالک صریحاً U01–U10 نسخهٔ PH1B-UX-02-FIX-01 را PASS اعلام کرد. پذیرش هر ده مورد به‌صورت جداگانه ثبت شد. فاز ۱B با درخواست UX-03 باز می‌ماند و ۱C آغاز نشده است.
- بررسی پیش از پیاده‌سازی: `Packing`، `PackingItem` و `PackingProposal` کلید `BigAutoField` دارند. `Comments.object_id` از `BaseContentType` به‌صورت `PositiveIntegerField` به ارث می‌رسد و در PostgreSQL تا ۲٬۱۴۷٬۴۸۳٬۶۴۷ را نگه می‌دارد. `ContentType` دامنهٔ `object_id` را تغییر نمی‌دهد. طبق درخواست مالک، پیاده‌سازی در این نقطه متوقف شد. قدم بعد تصمیم صریح دربارهٔ طرح ذخیره‌سازی ایزولهٔ Packing است. [بررسی معماری](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)
- رفتار `dueDate.flatpickr` با تصمیم مالک تا مشاهدهٔ اثر عملکردی به تعویق افتاد. UX-03 کد، migration و آزمون تازهٔ اجراشده ندارد. پذیرش U11–U16 ثبت نشده است.

## ادامهٔ PH1B-UX-03

- مالک ذخیرهٔ ایزولهٔ ۶۴ بیتی و یک migration افزایشی را تصویب کرد. وضعیت قبلی توقف معماری تاریخی است. حساب و شاخهٔ محلی، HEAD و backup یکسان و index خالی تأیید شدند. گزارش مالک برای U01–U10 پابرجاست.
- پرس‌وجوی فقط‌خواندنی در PostgreSQL 19.0 روی `portal_test` برای هر سه ContentType مقدار صفر داد. دادهٔ production بررسی نشده. مودال به شکل فقط‌خواندنی کامنت سادهٔ مستقیم قدیمی را نیز می‌خواند.
- ویرایش مستقیم و no-op سرویس، کنترل نمایشی عددی با مقدار canonical، و کامنت مستقل اضافه شدند. `0150_packing_comment` بعد از 0149 ایجاد شده است. `Comments` و جدول و migrationهای آن تغییر نکردند. flatpickr طبق تصمیم مالک تعویق دارد.
- اولین اجرای متمرکز ۲۶ تست، دو failure و یک error داشت. fixture کلید صریح باید bulk insert کند تا hook فرم قدیمی مسیر edit را اجرا نکند. پاسخ ۴۰۴ API برای POST به JSON محدود شد تا handler عمومی ۴۰۵ ندهد. تست قبلی Edit طبق رفتار خواسته‌شده کنترل مقدار/یادداشت مستقیم را می‌سنجد. گام بعد خواندن نتیجهٔ اجرای اصلاحی، Chrome مصنوعی، گیت keepdb/clean و سپس ثبت U11–U16 مالک است. بدون پذیرش مالک فاز باز است.

### شواهد قبل از گیت کامل

- ۲۶ تست متمرکز keepdb و پنج تست Node PASS. Chrome واقعی انگلیسی LTR (۱۴۴۰) و فارسی RTL (۳۷۵) PASS و تست LiveServer/DB یک PASS در ۳۵٫۰۸۰ ثانیه. همه روی دادهٔ مصنوعی و DB اختصاصی بودند.
- گیت کامل سری روی PostgreSQL 19.0 شروع شده است. لاگ‌های `/tmp/micmod-ux03-{keep,clean}-*.log` را پس از پایان بررسی کنید. دستورات runtime فقط `test_portal_test` را برای تست‌ها تغییر می‌دهند. ماندهٔ پذیرش U11–U16 به مشاهدهٔ صریح مالک وابسته است.

### پایان keepdb

پنج بستهٔ keepdb روی همان worktree و `test_portal_test` سری اجرا شدند و مجموع ۵۸۰ اجرا را با صفر failure/error/skip گذراندند. تعداد گروه‌ها به‌ترتیب ۳۷، ۹۵، ۱۷۲، ۱۲۹ و ۱۴۷ است. runner به گیت clean رسیده است. این نتیجه پذیرش U11–U16 مالک را تغییر نمی‌دهد.

### نخستین گروه clean

گروه فاز ۱B روی بازسازی واقعی `test_portal_test` با ۳۷ PASS در ۱۰۴٫۹۹۸ ثانیه و صفر failure/error/skip گذشت. 0150 در نصب تازه و در تست reverse/forward خالی اجرا شد. گیت سایر گروه‌های clean ادامه دارد.

### پایان گیت فنی UX-03

- گیت سری روی PostgreSQL 19.0 پایان یافت. همهٔ ۵۸۰ اجرای keepdb و ۶۴۱ اجرای clean (۶۱ تست تکمیلی) PASS بودند. شکست، خطا و skip صفر. اجرای Node ۵ PASS و Chrome هر دو زبان و DB یک PASS داشتند.
- check با همان شش هشدار و صفر خطا، dry-run بدون drift و finder هر دو JS موفق بودند. plan در `portal_test` فقط 0150 را نشان داد. migration روی QA پایدار اعمال نشده است.
- قدم بعد اعمال مجاز 0150 روی QA ایزوله و پذیرش صریح مستقل U11–U16 توسط مالک است. Phase 1B باز است. Phase 1C شروع نشده است. HEAD و backup ثابت‌اند و هیچ تغییری staged نشده است.

## PH1B-UX-04

- مبنای جاری `feature/workflow-scheduling-engine`، حساب محلی و origin متعلق به `mejomba`، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و index خالی. تغییرهای قبلی worktree حفظ شده‌اند. بخش‌های پیشین مربوط به نسخه‌های تاریخی‌اند.
- مالک U11–U16 را برای UX-03 همگی PASS و اعمال 0150 در QA پایدار را گزارش کرده است. گزارش migration مستقلاً بررسی نشده است. U01–U10 برای UX-02-FIX-01 معتبرند. نتیجهٔ فنی قبلی به این تغییر تعمیم ندارد.
- ماندهٔ سفارش، رنگ و شکل متفاوت دو کامنت، جای کنترل‌ها و پیوست چندفایلی پیاده‌سازی شده‌اند. مالک BinaryField را رد و دامنهٔ ۳۲ بیتی `files.File.object_id` و دریافت مستقیم media را پذیرفت. مدل File و schema موجود استفاده شدند. [طرح مصوب](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04)
- مسیر کامنت JSON و multipart، اعتبارسنجی پیش از ذخیره، پاک‌سازی پس از rollback، نمایش metadata گروهی و حفاظت مسیرهای عمومی اضافه شدند. ۵ فایل، هرکدام ۵ MiB، مجموع ۱۰ MiB. migration تازه ندارد. انتشار بدون build فقط پس از تأیید mount کد، مسیر static، فضای media و سقف درخواست production قابل تأیید است.
- فقط بررسی ایستا. **NOT RUN — OWNER EXECUTION REQUIRED**. گام بعد بازبینی سرپرست، اجرای مالک و ثبت U17–U20 است. پس از گزارش مالک، ادامه فقط با دستور بعدی. Phase 1B باز، Phase 1C شروع نشده و flatpickr تا اثبات اثر عملکردی معوق است. [پذیرش و فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04)

## PH1B-UX-04-FIX-01

مالک preflight، check با ۶ هشدار شناخته‌شده و صفر خطا، schema بدون drift، اعمال 0150، plan خالی و کشف دو JS را تأیید کرد. در PostgreSQL 19.0 روی `test_portal_test`، ۱۲۷ اجرای keepdb در ۱۵٫۳۴۹ ثانیه، ۱۲۴ PASS و سه failure داشت. Node به علت توقف فرمان اجرا نشد. نتایج U01–U16 محفوظ و U17–U20 بازند.

در `files/views.py` پاسخ ۴۰۴ برای حذف عمومی هدف محافظت‌شده از handler سراسری جدا شد. `order/packing_attachments.py` و `order/packing_comments.py` بررسی نام اولیه را برای همان مسیر و قبل از عادی‌سازی Django انجام می‌دهند. `order/test_packing_attachments.py` وضعیت DB و فایل موجود را در هر مورد و رفتار POST، DELETE، ویرایش و CSRF بررسی می‌کند. شکست سوم پیامد ثبت نام نامعتبر بود. [شواهد و فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04-fix-01)

**NOT RUN — OWNER EXECUTION REQUIRED**. مبنا و backup همسان، index خالی. بررسی ایستا انجام شد. پس از بازبینی سرپرست، اجرای مالک برای دو متد، مجموعهٔ ۱۲۷ تستی و Node لازم است. پس از گزارش، ادامه فقط با دستور صریح. بدون migration، build یا تغییر دادهٔ QA. Phase 1B باز، Phase 1C شروع نشده و flatpickr معوق است.

## PH1B-UX-05

- مالک PH1B-UX-04-FIX-01 را با ۱۲۷/۱۲۷ Django در ۱۸٫۵۵۰ ثانیه و ۵/۵ Node، صفر failure/error/skip، شش هشدار شناخته‌شده و بدون migration معوق گزارش کرد. tracebackهای مصنوعی خطای ذخیره و DB انتظار آزمون بودند. U17–U20 طبق گزارش مالک PASS هستند. U01–U10 برای UX-02-FIX-01 و U11–U16 برای UX-03 معتبرند.
- برنچ `feature/workflow-scheduling-engine`، حساب محلی و origin برابر `mejomba`، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و index خالی تأیید شد. تغییرهای قبلی worktree حفظ شده‌اند.
- نمایش گروهی مجموع و جزئیات پیشنهادهای pending در اسناد قابل مشاهده و چیدمان افقی شماره سفارش، SKU و پارت در ردیف پیشنهاد پیاده‌سازی شده‌اند. تغییر صرفاً خواندنی است. بدون migration، build یا تغییر محیط. [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-05)

## PH1B Final Verification

**وضعیت تاریخی** — Phase 1B باز است. Phase 1C شروع نشده است. در این تحویل فقط مستندات به‌روز شدند. ادامه با دستور صریح بعدی و بازبینی سرپرست است. در آن نشست ابتدا `AGENTS.md`، این بخش، [گیت مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05) و [ماتریس](TEST_MATRIX.md#ph1b-ux-05) را بخوانید.

- **Git** — مخزن `/home/mojtaba/w/micmod_ai`، حساب محلی `mejomba` و origin `mejomba/micmod_ai`. شاخهٔ `feature/workflow-scheduling-engine` یک commit جلوتر از tracking محلی است. HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` هستند. worktree شامل ۳۴ فایل tracked تغییرکرده و ۳۷ فایل untracked، بدون staged است. تغییرات Phase 1B هنوز commit نشده‌اند. همهٔ تغییرات موجود و فایل‌های محلی Docker و SQL حفظ شوند. در صورت مغایرت مبنا پیش از نوشتن توقف کنید.
- **پیاده‌سازی** — پیشنهاد مستقل و Save اتمی، ویرایش و قالب‌بندی عدد، کامنت و پیوست، ماندهٔ سفارش، تفکیک کنترل‌ها، مجموع و جزئیات پیشنهادهای سایر اسناد مجاز و شناسهٔ فشردهٔ ردیف تکمیل شده‌اند. نمایش UX-05 روی رزرو و ظرفیت اثر ندارد. [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-05)
- **پذیرش مالک** — U01–U10 در PH1B-UX-02-FIX-01، U11–U16 در PH1B-UX-03، U17–U20 در PH1B-UX-04-FIX-01 و U21 و U22 در PH1B-UX-05 همگی PASS. مالک مشکل باز یا نیاز تازه‌ای گزارش نکرد.
- **گروه نخست گیت نهایی** — مالک در UX-05 روی `test_portal_test` با `--keepdb` نتیجهٔ Django **73/73 PASS** در **20.470 s** و Node **5/5 PASS** در **10.580488 ms** را گزارش کرد. failure، error و skip صفر بودند. با ثابت‌ماندن پیاده‌سازی و آزمون‌ها، گروه `ux05` در keepdb و Node تکرار نمی‌شوند. نتیجهٔ ۱۲۷ تست UX-04-FIX-01 تاریخی است.
- **باقی‌مانده** — **NOT RUN — OWNER EXECUTION REQUIRED**. فرمان‌های دقیق در [preflight](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-preflight) و [گیت نهایی](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-remaining-commands) هستند. در Bash ابتدا preflight و تعریف `ux05`، سپس check/schema/static، پنج گروه keepdb، هفت گروه clean شامل `ux05` و `adjacent` و در پایان LiveServer و Chrome دو زبان. فقط مالک در محیط ایزوله اجرا می‌کند. Codex آزمون، migration، تغییر QA یا عملیات production انجام نمی‌دهد. اعمال 0150 در QA طبق گزارش مالک است.
- **بازبینی** — رگرسیون حفاظت فایل و حذف عادی با POST در `order.test_packing_attachments` در clean تکرار می‌شود. پوشش مثبت سایر مسیرهای عمومی ناقص است. [شکاف پوشش](TEST_MATRIX.md#ph1b-ux-05) برای تصمیم سرپرست باز است. پس از گزارش مالک، شواهد هر گروه و تطابق دو حالت را ثبت و مستندات را تکمیل کنید. commit و checkpoint فقط با مجوز صریح مالک.
- **محدودیت‌ها** — مالک دامنهٔ ۳۲ بیتی `files.File.object_id` و دسترسی مستقیم media را پذیرفته است. سقف ۵ فایل، هر فایل ۵ MiB و مجموع ۱۰ MiB است. اعتبارسنجی جای اسکن بدافزار را نمی‌گیرد. flatpickr تا اثبات اثر عملکردی معوق است. انتشار فقط با image موجود و بدون build یا تغییر زیرساخت مجاز است. mount کد، مسیر static، media و سقف درخواست production هنوز تأیید نشده‌اند. [عملیات](OPERATIONS.md#ph1b-ux-05)

## PH1B-FINAL-QA-01

- سرپرست تحویل پیشین را پذیرفت. Phase 1B فقط برای گیت فنی و بستن مرحله باز است. Phase 1C شروع نشده است. U01–U22 طبق گزارش مالک PASS هستند. نتیجهٔ `ux05` با keepdb برابر ۷۳/۷۳ در 20.470 s و Node برابر ۵/۵ در 10.580488 ms با صفر failure، error و skip معتبر است.
- شاخهٔ `feature/workflow-scheduling-engine`، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`، index خالی. ۳۴ فایل tracked تغییرکرده و ۳۸ فایل untracked پس از افزودن ماژول تست. حساب محلی و مالک origin برابر `mejomba` هستند. احراز هویت زندهٔ GitHub بررسی نشده است.
- فقط `files/test_generic_file_regression.py` و سه سند `ACTIVE_TASK.md`، `TEST_MATRIX.md` و `ACCEPTANCE_PORTAL_PHASE1B.md` در این تحویل تغییر کردند. ۱۰ آزمون برای فرم‌های پرداخت، guard، حذف، مجوز، API، Select2، Excel، تداخل شناسه و حفظ بایت‌ها نوشته شدند. بدون تغییر runtime، UI، migration، seed، worker، build یا زیرساخت. [پوشش و محدودیت‌ها](TEST_MATRIX.md#ph1b-final-qa-01)
- بررسی ایستا نشان داد فرم عمومی File و حذف نرم عمومی به `extra_data` متکی‌اند و فرم خودکار فایل multipart را به فرم منتقل نمی‌کند. مسیر AJAX به serializer استعلام متصل است. این یافته‌ها برای بررسی سرپرست ثبت شده‌اند. آزمون ویرایش از مسیر سند پرداخت و آزمون فیلتر API در سطح view مشترک است. حفاظت مستقیم پیوست در گروه `ux05` باقی است.
- **NOT RUN — OWNER EXECUTION REQUIRED**. پس از بررسی سرپرست، مالک [preflight](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-preflight) و [گیت به‌روز](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-remaining-commands) را اجرا کند. پس از check/schema/static، شش گروه keepdb با `generic_files` در ابتدا، سپس هشت گروه clean با `generic_files` و `ux05` در ابتدا و `adjacent` در پایان، سپس LiveServer و Chrome دو زبان. اجرای مستقل موفق `generic_files` در keepdb یک بار حساب می‌شود. `ux05` در keepdb و Node تکرار نمی‌شوند. پس از دریافت شواهد، مقایسهٔ دو حالت و تصمیم سرپرست، ثبت نهایی و مجوز صریح مالک برای commit و checkpoint لازم است.

## PH1B-FINAL-QA-01-FIX-01

- مالک اجرای اولیهٔ `generic_files` را روی `test_portal_test` با `--keepdb` گزارش کرد. ۱۰ آزمون در 0.694 s، هشت PASS، یک failure و یک error. نتیجهٔ U01–U22 و گیت متمرکز UX-05 با ۷۳/۷۳ Django در 20.470 s و ۵/۵ Node با صفر failure، error و skip معتبرند.
- فقط دو متد `files/test_generic_file_regression.py` و سه سند پذیرش، ماتریس و checkpoint تغییر کردند. برای ثبت اولیهٔ `GenericPaymentItem`، PK صریح حذف شد تا audit قبل از درج به دنبال رکورد قبلی نگردد. تداخل شناسه در سمت `PackingComment` برقرار است. انتظار AJAX به URL نسبی کامل `file.path.url` اصلاح شد، زیرا سریالایزر context درخواست ندارد. هشت آزمون موفق محفوظ‌اند. [علت و معیارها](TEST_MATRIX.md#ph1b-final-qa-01-fix-01)
- بدون تغییر runtime، UI، migration، seed، worker، build یا زیرساخت. شاخهٔ `feature/workflow-scheduling-engine`، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`، index خالی، ۳۴ فایل tracked تغییرکرده و ۳۸ فایل untracked.
- **NOT RUN — OWNER EXECUTION REQUIRED**. پس از بازبینی سرپرست و [preflight](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-preflight)، مالک [دو متد و سپس کل ۱۰ آزمون](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-01) را با keepdb اجرا کند. فقط اجرای موفق مجموعهٔ کامل به‌عنوان گروه نخست گیت ثبت می‌شود. `generic_files` در clean الزامی است. `ux05` در keepdb و Node تکرار نمی‌شوند. Phase 1B باز است و Phase 1C شروع نشده است.

## PH1B-FINAL-QA-01-FIX-02

- مالک U01–U22، هر هفت گروه keepdb و هر هشت گروه clean، شامل `generic_files` در هر دو حالت، و preflight ایزولهٔ PostgreSQL 19.0 را PASS گزارش کرد. بررسی‌های migration و schema قبلاً موفق بودند. UX-05 Django 73/73 و Node 5/5 معتبرند. شمارش و زمان تازه برای گروه‌ها گزارش نشده‌اند.
- LiveServer شروع شد. Chrome در نخستین جزئیات پیشنهادهای دیگر با `Error: pending breakdown did not open` متوقف شد. فقط `order/tests_js/packing_ux03_browser.mjs` و سه سند پذیرش، ماتریس و checkpoint تغییر کردند. Enter اکنون `keyDown` با متن `\r` و سپس `keyUp` می‌فرستد و تمرکز روی summary بررسی می‌شود. [شواهد و معیارها](TEST_MATRIX.md#ph1b-final-qa-01-fix-02)
- شاخهٔ `feature/workflow-scheduling-engine`، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` برابر `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`، index خالی، ۳۴ فایل tracked تغییرکرده و ۳۸ فایل untracked. بدون تغییر runtime، fixture، UI، migration، seed، worker، build یا زیرساخت.
- **NOT RUN — OWNER EXECUTION REQUIRED**. پس از بازبینی سرپرست فقط [preflight و اجرای دوبارهٔ LiveServer و Chrome](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-02) لازم است. گیت‌های موفق تکرار نمی‌شوند. flatpickr همچنان معوق است. Phase 1B تا بررسی شواهد و تأیید نهایی باز است. Phase 1C شروع نشده است.

## PH1B-CLOSEOUT-01

**Phase 1B — CLOSED / OWNER ACCEPTED.** Phase 1A قبلاً پذیرفته شده است. مالک U01–U22، 73/73 Django در 20.470 s، Node 5/5، هفت گروه keepdb و هشت گروه clean و Chrome دو زبان را PASS گزارش کرد. مالک پایان مستقل LiveServer را با `OK` تأیید کرد. وضعیت قبلی انتظار شاهد رفع شد. همهٔ گیت‌های فنی و عملی PASS هستند و اجرای دیگری لازم نیست. flatpickr تا اثبات اثر عملکردی معوق است. مالک در PH1B-GIT-CHECKPOINT-01 یک commit محلی با فهرست ۶۱ فایل زیر را مجاز کرد. Phase 1C شروع نشده است. [شواهد](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) · [انتشار پیشنهادی](OPERATIONS.md#ph1b-closeout-01)

پیش از staging، مخزن `mejomba/micmod_ai`، شاخهٔ `feature/workflow-scheduling-engine` یک commit جلوتر از tracking محلی، HEAD و `backup/pre-portal-completion-phase1b-20261223-aeb74313` هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` هستند. نام محلی Git و مالک origin برابر `mejomba` است. احراز هویت زنده بررسی نشده است. index خالی، ۳۴ tracked تغییرکرده و ۳۸ untracked. این وضعیت مبنای پیش از commit محلی است. انتشار production انجام نشده است. سازگاری بدون build در سطح مخزن تأیید شده و زیرساخت production بررسی نشده است.

### فهرست مصوب checkpoint

۶۱ مسیر در سه گروه A (۳۴ runtime)، B (۱۶ migration و آزمون) و C (۱۱ سند) برای یک commit محلی مصوب‌اند. پیش از اجرا، SHA و backup و هر hunk را با نسخهٔ پذیرفته‌شده تطبیق دهید. در صورت تغییر دامنه، توقف و بازبینی لازم است.

```bash
git add -- \
  api/views.py \
  assets/lang/en.json assets/lang/fa.json assets/lang/gr.json assets/lang/it.json assets/lang/ru.json assets/lang/sp.json \
  core/allocation_access.py core/views.py files/permissions.py files/views.py \
  order/admin.py order/allocation_deletions.py order/forms.py order/gio_planning.py order/models.py \
  order/packing_allocations.py order/packing_attachments.py order/packing_comments.py order/packing_error_messages.py \
  order/packing_proposal_views.py order/packing_proposals.py order/signals.py order/urls.py order/views.py workflow/admin.py \
  order/static/order/js/packing_comments.js order/static/order/js/packing_proposals.js \
  order/templates/order/packing/comment_button.html order/templates/order/packing/comment_modal.html \
  order/templates/order/packing/proposal_audit.html order/templates/order/packing/proposal_row.html \
  order/templates/order/packing/proposals.html order/templates/order/packing/quick_packing_create.html
git add -- \
  files/test_generic_file_regression.py order/migrations/0149_packing_proposal.py order/migrations/0150_packing_comment.py \
  order/test_packing_attachments.py order/test_packing_comment_migration.py order/test_packing_comments.py \
  order/test_packing_currency_conversion.py order/test_packing_proposal_concurrency.py order/test_packing_proposal_migration.py \
  order/test_packing_proposals.py order/test_quick_packing_brand_datatable.py order/test_quick_packing_i18n.py \
  order/test_quick_packing_price_visibility.py order/tests_js/packing_numeric_display.test.js \
  order/tests_js/packing_ux03_browser.mjs order/tests_js/packing_ux03_live.py
git add -- \
  docs/scheduling/ACCEPTANCE_PORTAL_PHASE1A.md docs/scheduling/ACCEPTANCE_PORTAL_PHASE1B.md \
  docs/scheduling/ACTIVE_TASK.md docs/scheduling/ARCHITECTURE.md docs/scheduling/DESIGN_PORTAL_PHASE1B.md \
  docs/scheduling/DEVELOPMENT.md docs/scheduling/OPERATIONS.md docs/scheduling/README.md \
  docs/scheduling/ROADMAP.md docs/scheduling/TEST_MATRIX.md order/SCHEDULING_QUICK_PACKING.md
git diff --cached --check
git diff --cached --name-status
```

- D، محیط محلی QA (۷ مسیر) — `docker-compose.yml`، `dockerfile`، `docker-compose.test.yml`، `dockerfile.test`، `dockerfile.test.dockerignore`، `portal-test-dc` و `portal-test-start.sh`. دو فایل tracked Docker تغییرهای محلی دارند و در checkpoint وارد نمی‌شوند.
- E، خارج از دامنه (۱ مسیر) — `portal_a13a_test.sh` مربوط به A1.3a است.
- F، نسخه‌های محلی و دادهٔ حساس (۳ مسیر) — `docke-compose.yml`، `docker-compose.test.yml.bak` و `portal__db_backup__2026_12_06__17_22_20.sql`. فایل‌های محیط، media، دادهٔ DB، لاگ خصوصی و خروجی‌های موقت نیز خارج از فهرست‌اند. محتوا یا اعتبارنامهٔ محلی وارد سند یا commit نشود.

`order/views.py`، `core/views.py` و adminها هم guardهای مشترک و هم مسیرهای پیشنهاد را دارند. در `quick_packing_create.html`، حفظ کنترل‌های FX به قالب‌بندی عدد وابسته است. تغییرات ترجمه و fixtureهای قبلی مربوط به همین قراردادند. `ACCEPTANCE_PORTAL_PHASE1A.md` فقط تطبیق checkpoint قبلی را ثبت می‌کند. در بازبینی فعلی hunk مستقل خارج از دامنه در A–C شناسایی نشد. پیام پیشنهادی `Complete Portal Phase 1B Quick Packing proposals, comments and attachments` است.

## Phase 1C handover

**NOT STARTED.** پس از تطبیق checkpoint فاز ۱B، ایجاد و تأیید backup پیش از ۱C و مجوز جداگانهٔ شروع ۱C، از [نقشهٔ مصوب](ROADMAP.md#portal-completion-incremental-gate-2026-12-22) شروع کنید. موضوع بعدی پیش‌بینی و نمایش تاریخ‌های آینده است. هیچ دامنهٔ تکمیلی یا تصمیم اجرایی برای ۱C از این تحویل استنتاج نشود.

- حداقل مطالعه برای نشست تازه، `AGENTS.md`، [استاندارد پذیرش](../PORTAL_ACCEPTANCE_STANDARD.md)، همین checkpoint، [فهرست](README.md)، [توسعه](DEVELOPMENT.md)، [معماری](ARCHITECTURE.md)، [نقشه](ROADMAP.md)، [ماتریس](TEST_MATRIX.md)، [عملیات](OPERATIONS.md)، [پذیرش ۱A](ACCEPTANCE_PORTAL_PHASE1A.md)، [طرح ۱B](DESIGN_PORTAL_PHASE1B.md)، [پذیرش ۱B](ACCEPTANCE_PORTAL_PHASE1B.md) و [Quick Packing](../../order/SCHEDULING_QUICK_PACKING.md) است.
- ثبت GIO از تأیید بازرگانی با آمادگی فیزیکی متفاوت است. D1–D6، عدم رزرو pending، scope سند و سفارش/MAC، تاریخچه و استقلال خروجی عملیاتی حفظ شوند. GET گزارش‌ها به دادهٔ موجود متکی است. فعال‌سازی policy، صف، worker و عملیات بیرونی مجوز جداگانه دارند.
- پیش از پیاده‌سازی، سرپرست و مالک باید دامنهٔ دقیق، محل نمایش، معنای تاریخ، منبع و اعتبار آن، وضعیت نامعلوم و اثر بازگشت مرحله را روشن کنند. سپس مسیرها و آزمون‌های واقعی را بررسی و معیارهای پذیرش را ثبت کنید. مالک اجرای فنی روی DB ایزوله، رگرسیون و clean و پذیرش عملی صفحه‌به‌صفحه را انجام می‌دهد. Codex فقط با دستور صریح کد و آزمون می‌نویسد. این checkpoint مجوز شروع نیست.

## PH1C-RELEASE-01

**باز و در انتظار بازبینی سرپرست.** دستور مالک برای ستون آمادگی و فیلتر تاریخ شروع حمل جایگزین وضعیت «شروع نشده» در تحویل قبلی است. مبنای feature محلی و remote و backup محلی `backup/pre-portal-completion-phase1c-20261224-ff7181ca` برابر `ff7181cae3d8cefacaf2e11a667b6ce753bf996e` هستند. ۱۱ فایل محلی خارج از دامنه حفظ شدند. تغییرها unstaged هستند.

قاعدهٔ دائمی مالک، `feature/workflow-scheduling-engine` → `mejomba_dev` → `main` است. فقط `mejomba_dev` مقصد مستقیم ارزیابی و ادغام پس از گیت و مجوز صریح مالک است. انتقال به `main` با مالک است مگر مجوز مستقل بدهد. استقرار بدون build تصمیم مستقل مالک است. [ارزیابی و گیت انتشار](OPERATIONS.md#ph1c-release-01)

تصمیم سرپرست دربارهٔ منبع تاریخ دریافت شد. ستون پیش‌بینی unified و فیلتر اختیاری بر پایهٔ مقدار فعلی `estimated_shipping_start_date` در فرم ایجاد و ویرایش پیش‌نویس پیاده‌سازی شدند. `departure_date` ثبت واقعی خروج است. تاریخ برنامه‌ریزی به‌صورت ذخیره‌نشده هم در درخواست جدول به کار می‌رود. حالت پیش‌فرض خاموش است. پس از فعال‌سازی، «حداقل بخشی از مانده» پیش‌فرض است. برآورد ورود به مرحله حتی با وضعیت provisional معتبر است. تاریخ مشروط به ثبت بیشتر GIO فقط با انتخاب کاربر وارد فیلتر می‌شود. وضعیت آزمون‌ها و پذیرش عملی **NOT RUN — OWNER EXECUTION REQUIRED** است. [گیت مالک](ACCEPTANCE_PORTAL_PHASE1C.md) · [ماتریس](TEST_MATRIX.md#ph1c-release-01)

## PH1C-RELEASE-01-FIX-01

preflight مالک موفق بود. نخستین KeepDB با **BLOCKED — IMPORT-TIME SYNTAX ERROR — ZERO TESTS EXECUTED** متوقف شد. فقط syntax دو مقایسهٔ تازگی در `order/packing_picker_forecast.py` اصلاح شد. کامپایل ایستا بدون import و bytecode موفق بود. مبنا و backup قبلی همسان‌اند. اجرای ۴۰ تست در KeepDB و Clean **NOT RUN — OWNER EXECUTION REQUIRED** است. پس از بازبینی سرپرست، مالک [گیت فنی و پذیرش](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-01-fix-01) را دنبال کند.

## PH1C-RELEASE-01-FIX-02

مالک رفع خطای import و نتیجهٔ KeepDB را گزارش کرد. ۳۹/۴۰ PASS در 16.554 s، یک failure و صفر error. حالت GET در تست `order/test_packing_proposals.py` اصلاح شد. فقط بررسی ایستا انجام شد. گام بعد بازبینی سرپرست و اجرای مالک برای تک‌متد، KeepDB و Clean است. **NOT RUN — OWNER EXECUTION REQUIRED**. [دستورها و پذیرش](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-01-fix-02)

## PH1C-RELEASE-CLOSEOUT-01

**PH1C-RELEASE-01 — CLOSED / OWNER ACCEPTED / RELEASE FROZEN.** مالک ۸۱ اجرای موفق Django، Chrome دو زبان، LiveServer و C01–C05 را تأیید کرد. دو شکست قبلی سابقهٔ FIX-01 و FIX-02 هستند. [نتایج](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) · [برنامهٔ ادغام](INTEGRATION_PORTAL_PHASE1C.md)

حساب `mejomba`، مخزن `mejomba/micmod_ai` و شاخهٔ `feature/workflow-scheduling-engine` تأیید شدند. پیش از commit، HEAD، upstream، remote و `backup/pre-portal-completion-phase1c-20261224-ff7181ca` برابر `ff7181cae3d8cefacaf2e11a667b6ce753bf996e` هستند. index خالی است. ۱۱ فایل خارج از دامنه حفظ شدند. این تحویل فقط مستندات و آماده‌سازی checkpoint است. هیچ UI تازه، migration، dependency، worker یا build اضافه نشد. گیت عملی این تحویل همان پذیرش مالک است. گیت‌های نسخهٔ ادغام‌شده مستقل‌اند.

### فهرست پیشنهادی checkpoint

۱۹ مسیر، شامل ۵ runtime و UI، ۳ آزمون و ۱۱ سند و قاعده. همهٔ hunkهای `order/views.py`، قالب Quick Packing، ترجمه، تست proposal و harness برای همین افزایش بررسی شدند. دو فایل جدید `order/packing_picker_forecast.py` و `docs/scheduling/ACCEPTANCE_PORTAL_PHASE1C.md` و راهنمای تازهٔ ادغام باید در فهرست باشند. هیچ فایل محلی محیط را به index اضافه نکنید.

```bash
runtime=(
  order/packing_picker_forecast.py
  order/views.py
  order/templates/order/packing/quick_packing_create.html
  assets/lang/en.json
  assets/lang/fa.json
)
tests=(
  order/test_packing_proposals.py
  order/tests_js/packing_ux03_live.py
  order/tests_js/packing_ux03_browser.mjs
)
docs=(
  AGENTS.md
  order/SCHEDULING_QUICK_PACKING.md
  docs/scheduling/README.md
  docs/scheduling/ACTIVE_TASK.md
  docs/scheduling/DEVELOPMENT.md
  docs/scheduling/ARCHITECTURE.md
  docs/scheduling/ROADMAP.md
  docs/scheduling/TEST_MATRIX.md
  docs/scheduling/OPERATIONS.md
  docs/scheduling/ACCEPTANCE_PORTAL_PHASE1C.md
  docs/scheduling/INTEGRATION_PORTAL_PHASE1C.md
)
manifest=("${runtime[@]}" "${tests[@]}" "${docs[@]}")
git status --short --branch
git rev-parse HEAD @{upstream} refs/heads/backup/pre-portal-completion-phase1c-20261224-ff7181ca
git diff --cached --name-only
git add --dry-run -- "${manifest[@]}"
```

فقط پس از مجوز صریح مالک برای staging و commit و تطبیق مبنا، index خالی و فهرست بالا، فرمان‌های پیشنهادی زیر اجرا شوند. در صورت اختلاف متوقف شوید.

```bash
git add -- "${manifest[@]}"
git diff --cached --check
git diff --cached --name-status
diff -u <(printf '%s\n' "${manifest[@]}" | LC_ALL=C sort) <(git diff --cached --name-only | LC_ALL=C sort)
git diff --cached --stat
git commit -m "Complete Quick Packing readiness forecasts and shipping-date filtering"
git rev-parse HEAD
git status --short --branch
```

**خارج از checkpoint** — زیرساخت QA محلی شامل `docker-compose.yml` و `dockerfile` با تغییرهای قبلی، `docker-compose.test.yml`، `dockerfile.test`، `dockerfile.test.dockerignore`، `portal-test-dc` و `portal-test-start.sh` است. کار قبلی جداگانه شامل `docke-compose.yml` و `portal_a13a_test.sh` است. فایل موقت `docker-compose.test.yml.bak` و پشتیبان حساس `portal__db_backup__2026_12_06__17_22_20.sql` فقط محلی‌اند. log خصوصی نیز خارج از بسته است.

ادغام فقط با مجوز مستقل مالک به `mejomba_dev` انجام می‌شود. انتقال بعدی به `main` و انتشار production با مالک است. تأیید checkpoint مجوز push، ادغام، ایجاد محیط QA یا استقرار نیست.

## PH1C-GIT-CHECKPOINT-01

**PH1C-RELEASE-01 — CLOSED / OWNER ACCEPTED.** مالک بستن افزایش و یک commit محلی فقط با [۱۹ مسیر بازبینی‌شده](#فهرست-پیشنهادی-checkpoint) را تصویب کرد. پیام `Complete Quick Packing readiness forecasts and shipping-date filtering` است. مبنای پیش از commit و backup برابر `ff7181cae3d8cefacaf2e11a667b6ce753bf996e` هستند. SHA نسخهٔ بسته با `git rev-parse HEAD` پس از commit بررسی می‌شود. هیچ آزمون پذیرفته‌شده‌ای تکرار نشده است.

دامنهٔ انتشار ثابت است. باقی Phase 1C طبق [نقشه](ROADMAP.md#ph1c-release-closeout-01) معوق است. **Integration into mejomba_dev — NOT PERFORMED. Production deployment — NOT PERFORMED.** مجوز push، تمرین، ادغام واقعی و استقرار مستقل است. انتقال به `main` با مالک است. پیش از تمرین، بازبینی دامنه، فضای دیسک و دو نسخهٔ qrcode در [راهنما](INTEGRATION_PORTAL_PHASE1C.md) لازم است.

## INT-MEJOMBA-01-FIX-02

Only the isolated rehearsal on `rehearsal/ph1c` is under review. The previous checkpoint is the accepted feature baseline. The staged integration corrects document print authorization and the private owner verification lifecycle. Await supervisor review before using the lab. **NOT RUN — OWNER EXECUTION REQUIRED.** [Owner sequence, recovery and portal checklist](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) · [Print contract and acceptance](../../factor/PRINT_ACCESS.md)

## INT-MEJOMBA-01-FIX-03

The owner reported a post-provisioning mount comparison failure. The current scope ends at baseline recovery. Await supervisor review before using the [Baseline recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-03) action. The database, runtime and manual gates remain pending.

## INT-MEJOMBA-01-FIX-04

The owner stopped before baseline migration execution. The isolated rehearsal now requires exact historical drift verification and three append-only corrections. Review the [Inherited drift and owner procedure](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-04) before authorizing the baseline. The upgrade, clean database, regression and portal gates remain pending.

## INT-MEJOMBA-01-FIX-05

The historical baseline stopped before migration execution on a bound field name. Review the [QA gate corrections](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-05) before resuming the existing lab. The baseline, upgrade, regression and portal gates remain pending.

## INT-MEJOMBA-01-FIX-06

The current isolated task is [Regression recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06). Await supervisor approval for recover, focused and tests in that order. The original database gates remain tied to FIX-05. All runtime results on FIX-06 are pending.

## INT-MEJOMBA-01-FIX-07

Review the [Recovery guard](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-07) before running the existing lab recovery. The FIX-05 records remain the source of database evidence. Owner runtime verification is pending.

## INT-MEJOMBA-01-FIX-13

The supervisor confirmed the technical gates on tested tree `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`. The owner accepted the demonstrated behavior and authorized proceeding toward mejomba_dev. Remaining manual checks are **DEFERRED BY OWNER** to a second private system after integration. The FIX-07 pending status is historical. [Integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13) · [Post-merge private acceptance](INT-MEJOMBA-01-PORTAL.md) · [PERF-ORDER-EXPORT-01](../../order/ORDER_LIST_FIX.md#perf-order-export-01)

The documentation-only checkpoint preserves the tested application tree. Review the final tree and both parents before publication. After integration verify the authorized production backup copy on the separate private system. Preserve the FIX-05 database compatibility record and FIX-13 report. The integration route remains feature/workflow-scheduling-engine → mejomba_dev → main. Owner authorization is required for integration into mejomba_dev. Main and production are separate decisions.
