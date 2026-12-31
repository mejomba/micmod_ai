# راهنمای عملیاتی، انتشار و عیب‌یابی

[مرجع اصلی](README.md) | [ماتریس آزمون](TEST_MATRIX.md) | [دفتر فازها](ROADMAP.md)

این سند دستور اجرای عملیات است، نه مجوز اجرای آن روی production. تمام نمونه‌های دارای write فقط پس از تأیید و ابتدا در محیط توسعه/آزمایشی اجرا شوند. در این تغییر مستندات هیچ دستور DB اجرا نشده است.

## مسیر جاری انتشار و بازگشت مبنا

[سیاست Git نسخهٔ ۱٫۰](../GIT_WORKFLOW.md) برای همهٔ مراحل الزامی است. اسامی شاخه‌ها و مجوزهای گزارش‌های قدیمی فقط سابقهٔ همان مرحله‌اند.

1. هوش مصنوعی توسعه را در `micmod_ai` انجام می‌دهد و پس از گیت‌های فنی، مستندسازی، پذیرش عملی و مجوز صریح مالک، تغییر پذیرفته‌شده را در `micmod_ai/mejomba_dev` ادغام می‌کند. SHA و درخت منتشرشده را ثبت و کنترل کنید.
2. مالک نسخهٔ تأییدشده را به `micmod_metronic/mejomba_dev` منتقل می‌کند و PR تولید را از همین شاخه به `micmod_metronic/main` می‌سازد و ادغام می‌کند.
3. مالک نسخهٔ حاصل را از `micmod_metronic/main` به `micmod_ai/main` بازمی‌گرداند. برای توسعهٔ بعدی، SHA و درخت هر دو `main` را با نسخهٔ تأییدشدهٔ مالک مقایسه کنید. مغایرت حل‌نشده را به مالک گزارش دهید و تا روشن شدن مبنا توقف کنید.
4. دسترسی هوش مصنوعی به مخزن تولید فقط خواندنی است. در تعارض انتقال، هر دو پیاده‌سازی و ریسک‌ها را تحلیل کنید و تصمیم را به مالک بسپارید. قواعد و اجرای رفع تعارض باید صریحاً تأیید شوند. هر تغییر در مخزن تولید مستلزم [تمام شروط استثنای رفع تعارض](../GIT_WORKFLOW.md#sole-production-repository-exception) است. این استثنا اجازهٔ ادغام PR یا انتقال بین مخازن نمی‌دهد.
5. استقرار بدون build و بازیابی عملیات جداگانهٔ مالک هستند. قبل از استقرار، نسخهٔ پشتیبان قابل بازیابی، سازگاری image، برنامهٔ migration و گیت‌های انتشار زیر را بررسی کنید. SHA نصب‌شده را جداگانه ثبت کنید.

## ۱. Migrationهای مرتبط

| Migration | هدف |
|---|---|
| workflow/0011_workflow_scheduling | مدل‌های موتور، policy/calendar، forecast/history |
| workflow/0012_workflow_forecast_refresh | صف refresh |
| workflow/0013_scheduling_history_guards | guard PostgreSQL برای policy منتشرشده و history |
| order/0145_gio_manual_weight | وزن دستی nullable GIO |
| order/0146_scheduling_transport_choices | توسعه انتخاب روش حمل |
| order/0147_order_allocation_events | ledger تخصیص و trigger PostgreSQL |
| order/0148_scheduling_saved_view | جدول خصوصی نماهای ذخیره‌شده، بدون data migration |

در فازهای 9C-2 تا 13C-1 Migration جدید برای این قابلیت‌ها لازم نبوده است. وضعیت واقعی نصب را با `showmigrations` و `migrate --plan` بررسی کنید؛ شماره‌های فوق مسیرهای موجود در مبنای مستند هستند، نه ترتیب دستی اعمال. Migrationهای وابسته توسط Django حل شوند. 13C-2 پس از بررسی User.bi_filter و Profile، مدل مستقل را انتخاب کرده است؛ Migration 0148 قبل از باز کردن مرکز لازم است، Seed و تغییر Worker/Backfill ندارد.

```bash
python manage.py check
python manage.py showmigrations workflow order
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
```

پس از تأیید plan، روی دیتابیس development/test:

```bash
python manage.py migrate
```

PostgreSQL برای رفتار trigger، locking و ledger ضروری است. نصب/بازگشت schema روی تولید نیازمند backup و پنجره نگهداری و تأیید جداگانه است.

## ۲. Policy و Seed

دو خانواده `central-arrival` برای order و packing. فقط در نصب جدید یا محیطی که policy موردنیاز را ندارد، با کاربر مجاز:

```bash
python manage.py seed_workflow_scheduling --username YOUR_PORTAL_USER --publish
```

بدون --publish، draft می‌سازد. روی policy موجود overwrite یا reseed نکنید؛ انتشار draft از سرویس publish_configured_policy. تغییر policy از clone/draft/validation/publish و ارتقای Forecast فقط صریح. آزمون تغییر تاریخ سیاست در محیط غیرعملیاتی.

## ۳. Audit، Dry-run و Refresh

```bash
python manage.py audit_workflow_scheduling
python manage.py recalculate_workflow_forecasts --order-id 123 --dry-run
python manage.py recalculate_workflow_forecasts --packing-id 123 --dry-run
```

123 صرفاً مثال ID است؛ از شناسه واقعی سند مجاز محیط تست استفاده کنید. Dry-run برای بررسی اختلاف شواهد مفید است و history/queue نمی‌نویسد. در صورت تأیید عملیات در محیط تست:

```bash
python manage.py recalculate_workflow_forecasts --order-id 123
python manage.py recalculate_workflow_forecasts --backfill --limit 200
python manage.py recalculate_workflow_forecasts --drain --limit 200
```

--sweep صف اسناد باز را ایجاد و یک batch drain می‌کند؛ --sweep --dry-run بررسی محدود بدون history/queue. --latest-policy فقط برای ارتقای تأییدشده به سیاست eligible؛ Refresh عادی policy قبلی را حفظ می‌کند. --dry-run با --drain سازگار نیست. --limit از 1 تا 10000 (default 200). backfill صریح شامل legacy بسته فاقد milestone لازم نیز می‌شود؛ sweep روزانه روی open/incomplete تمرکز دارد. هر اجرا، خطا و نتیجه را ثبت کنید؛ به‌خاطر نبود Forecast، عملیات سپیدار را دوباره ارسال نکنید.

## ۴. Worker، Beat و صف

فعال‌سازی خودکار پس از Migration و Seed/Audit و تأیید:

```text
WORKFLOW_SCHEDULING_AUTO_ENABLED=1
```

این متغیر باید در web/worker/beat هماهنگ باشد. Celery app موجود `_keenthemes.celery_main` و در Docker Compose فایل `_keenthemes/.env` طبق سند تاریخچه. زمان‌بندی drain هر 60 ثانیه تا 200 رکورد، daily sweep در 02:00 timezone Celery؛ تنظیم واقعی نصب را کنترل کنید. اگر django-celery-beat database scheduler فعال است، ثبت و فعال بودن دو task و نبود Beat یا برنامه تکراری را بررسی کنید. تنظیم env بدون worker/beat فعال کافی نیست.

رویداد save/delete پس از commit enqueue می‌کند. تغییر bulk/raw و پنجره کوچک crash بعد از commit ممکن است تا sweep روزانه stale بماند؛ ledger تخصیص مستقل است. Queue retry/attempts/available_at و خطا را از audit/مدیریت مجاز بررسی کنید. raw last_error به کاربر گزارش افشا نشود. هنگام بروز خرابی queue، ابتدا علت را مشخص کنید؛ drain تکراری بدون بررسی راهکار نیست.

## ۵. عیب‌یابی متداول

| نشانه | مسیر بررسی |
|---|---|
| پیش‌بینی وجود ندارد | eligibility، policy منتشرشده، ورودی‌های نامشخص، queue و audit؛ dry-run یک سند |
| تاریخ قدیمی/در صف | refresh status، event hook و worker/beat؛ تاریخ را manually به actual تبدیل نکنید |
| رسید واقعی با داده فعلی نمی‌خواند | انتقال عادی مرکزی، receipt ID/sent_at، تخصیص و ledger؛ dry-run، بدون دستکاری revision |
| وزن GIO ناقص | final_item، ItemWeight، manual NULL/0، فعال بودن ردیف و کاندیدهای مبهم |
| ظرفیت GIO/Packing اختلاف دارد | active/legacy quantities، مرحله واقعی، validator و مغایرت؛ رفع در عملیات مجاز، نه اصلاح حدسی گزارش |
| مرکز خطای 400 و نتیجه ندارد | فرم نامعتبر، milestone/column cross-kind یا سقف 500 candidate؛ فیلتر را محدود کنید، هیچ گزارش ناقص تولید نشود |
| 403 یا lookup خالی | مجوز forecast + نوع سند + object scope، MAC، فاکتور/پیش‌فاکتور مستقل؛ به کاربر scope اضافی ندهید تا خطا رفع شود |
| AJAX به‌روز نمی‌شود | Network، response header fragment، 400/403/login redirect، وضعیت request و stale responses، fallback full page |
| GitHub connector خطا | مجدداً account/HEAD و read access را بررسی کنید؛ تا تأیید SHA و Backup هیچ write؛ در صورت قطع مداوم کد واقعی را از محیط مجاز Local بررسی کنید |

## ۶. Release Gate نهایی

- تمام فازهای مورد توافق شامل 13C-2، 13C-3 و 14، یا مواردی که صریحاً از scope حذف شده‌اند، همراه تست و مستندات به‌روز.
- آخرین HEAD، diff نسبت به mejomba_dev، تداخل‌ها و وابستگی migration واقعی؛ backup قبل از Merge. دستورات check و migration plan و suite در TEST_MATRIX؛ مرورگر FA/EN و کاربران محدود و مشترک؛ بررسی SQL و concurrency روی PostgreSQL. نتیجه باید قابل ردیابی باشد.
- قبل از rollout: backup دیتابیس، زمان نصب triggers، policy audit، فعال بودن Worker/Beat بدون duplicate، dry-run یک سند و backfill/drain محدود فقط با مجوز. هیچ Seed مجدد برای policy موجود. بررسی نمونه legacy واقعی بدون افشای اطلاعات.
- ادغام در `micmod_ai/mejomba_dev` فقط پس از پذیرش و تأیید نهایی مالک انجام می‌شود. انتقال بین مخازن، ادغام PR تولید و استقرار با مالک است. هیچ عملیات Sepidar جدید به خاطر زمان‌بندی در فرایند deploy اجرا نشود.
- Rollback: ابتدا توقف خودکار scheduling/worker طبق برنامه مجاز و backup؛ بازگردانی کد به نسخه تأییدشده. برگشت workflow/0013 فقط guardهای آن را حذف می‌کند، نه تاریخچه؛ برگشت 0011/0012 یا order/0145–0147 ممکن است داده/schema را از دست بدهد؛ بدون تحلیل و تأیید schema rollback نکنید. حفاظت DB را برای رفع یک خطا دور نزنید.

جزئیات تاریخی: [FORECAST_HISTORY](../../order/FORECAST_HISTORY.md)، [SCHEDULING_RELEASE](../../order/SCHEDULING_RELEASE.md)، [SCHEDULING_MILESTONES](../../order/SCHEDULING_MILESTONES.md). هر تغییر در config، command، Migration، trigger، queue یا فرایند deploy باید این سند و تست‌های مرتبط را همراه کد به‌روز کند.

13C-2: قبل از migration در توسعه، plan و makemigrations --check را بررسی و 0148 را اعمال کنید. در rollback schema 0148، جدول و نماهای شخصی از دست می‌روند؛ در صورت امکان فقط بازگشت کد و نگهداشت جدول را بررسی کنید. پاک کردن نما یا اصلاح نسخه از UI مالک، نه دستکاری policy/history. سقف 30 شامل نماهای با kind لغوشده است؛ کاربر با لغو مجوز نوع، آن نما را نمی‌بیند و برای مدیریت آن باید مجوز معتبر بازگردد.

## سنجش 13C-3A (فقط محیط آزمایشی PostgreSQL)

فرمان جدید benchmark_scheduling_center با یک حساب واقعی دارای مجوز، RequestFactory و همان view اصلی را اجرا می‌کند. در تراکنش READ ONLY دیتابیس default، بدون ورود به session، بدون ذخیره داده و بدون چاپ SQL/پارامترها/ردیف گزارش. برای هر نمونه queries، db_ms (زمان execute، نه کل fetch)، total_ms (زمان ساخت پاسخ view) و response_bytes گزارش می‌شود. بدون HTTP middleware و latency مرورگر/شبکه؛ تعداد تکرار 1–5؛ query تا 4096؛ GET fragment مگر export/lookup. از محیط ایزوله و داده ساختگی/آزمایشی نماینده استفاده کنید، نه workload production. خطای 400 به‌معنی نیاز به اصلاح/محدودکردن فیلتر است.

```bash
python manage.py benchmark_scheduling_center --username YOUR_TEST_USER --query "kind=order&lang=en" --repeat 3
python manage.py benchmark_scheduling_center --username YOUR_TEST_USER --query "kind=packing&lang=en" --repeat 3
python manage.py benchmark_scheduling_center --username YOUR_TEST_USER --query "kind=invoice&lang=en&factor_id=123" --repeat 3
python manage.py benchmark_scheduling_center --username YOUR_TEST_USER --query "kind=order&lang=en&export=xlsx&columns=document" --repeat 3
python manage.py benchmark_scheduling_center --username YOUR_TEST_USER --query "kind=order&lookup=sku&term=123" --repeat 3
```

شناسه‌ها مثال‌اند و باید با داده مجاز محیط تست جایگزین شوند. خروجی به همراه SHA، نوع نقش، حجم داده، وضعیت cache و فیلتر ثابت ثبت شود. این فرمان در 13C-3A اضافه شده و روی دیتابیس واقعی هنوز اجرا نشده؛ برای مقایسه مبنا از همان ابزار در محیط جداگانه با نسخه مبنا و dataset ثابت استفاده شود. EXPLAIN و heap profile جداگانه با بررسی عدم انتشار مقادیر خصوصی انجام شوند. این فرمان تضمین کارایی تولید نیست.

13C-3B: Migration جدید ندارد. برای benchmark همان نقش و فیلترهای قبلی و نمونه query با `kind=order&lifecycle=cancelled&lang=en`، `kind=order&columns=document&columns=customers&columns=receipt_snapshot_received&lang=en` و شناسه مجاز GIO/Packing بررسی شود. ثبت latency و plan فقط روی PostgreSQL آزمایشی، بدون چاپ داده مشتری یا اجرای query write. سقف‌ها و permission سابق پابرجا هستند.

## 14A — داشبورد

مسیر `order:scheduling.dashboard`؛ Migration/Seed/worker ندارد. دسترسی Forecast و نوع سند همان مرکز. سقف 10000 سند برای هر cohort مقدار/وزن؛ HTTP 400 یعنی فیلتر را محدود کنید، هیچ گزارش ناقص تولید نمی‌شود. آزمون کارایی روی دیتای آزمایشی و حساب‌های مجاز با فرمان موجود (گزینه جدید --report dashboard):

```bash
python manage.py benchmark_scheduling_center --report dashboard --username YOUR_TEST_USER --query "kind=order&horizon=30&grouping=week&lang=en" --repeat 3
python manage.py benchmark_scheduling_center --report dashboard --username YOUR_TEST_USER --query "kind=packing&horizon=14&lang=en" --repeat 3
```

خروجی فقط metrics، تراکنش READ ONLY default DB، بدون چاپ SQL/ردیف و بدون سنجش مرورگر/شبکه. در محیط ایزوله اجرا شود؛ نتیجه واقعی هنوز ثبت نشده است. مقایسه نقش محدود و admin و plan/heap مهم است؛ هزینه scope per-instance Packing باقی است. فرایند Rollback کد بدون schema جدید.

### 14A — پروفایل اختیاری (پس از گزارش 10 ثانیه)

```bash
python manage.py benchmark_scheduling_center --report dashboard --profile --username YOUR_TEST_USER --query "kind=order&horizon=30&grouping=week&lang=en" --repeat 3
```

برای مقایسه، دقیقاً query/کاربر قبلی را حفظ کنید (نمونه بالا صرفاً مثال است). هر sample علاوه بر فیلدهای قبلی، phases شامل permission، scope، planned، actual، reviews، live_*، presentation، layout و template با wall_ms/db_ms/queries دارد. wall_ms شامل ساخت Query، execute/fetch و پردازش همان مرحله است؛ db_ms فقط execute wrapper. other_ms اختلاف wall مجموع phaseها با total است؛ مجموع db_ms بخشی از wall است و جداگانه اضافه نشود. نام‌های مرحله ثابت و هیچ SQL/پارامتر/ردیف یا شناسه‌ای چاپ نمی‌شود؛ ContextVar فقط در نمونه CLI فعال و پس از نمونه reset می‌شود. بدون --profile خروجی قبلی حفظ می‌شود. --profile فقط dashboard؛ HTTP/HTML عادی تغییر نمی‌کند. نتیجه واقعی profile هنوز ثبت نشده. Read-only default DB و محدودیت اجرای محیط آزمایشی پابرجاست.

### 14A-P1 — تشخیص تفصیلی cohort

```bash
python manage.py benchmark_scheduling_center --report dashboard --profile --profile-detail --username YOUR_TEST_USER --query "kind=order&horizon=30&grouping=week&lang=en" --repeat 3
python manage.py benchmark_scheduling_center --report dashboard --profile --profile-detail --explain --username YOUR_TEST_USER --query "kind=order&horizon=30&grouping=week&lang=en" --repeat 3
```

فیلتر/کاربر/dataset دقیق گزارش قبل را جایگزین کنید. --profile-detail نیازمند --profile و --explain نیازمند --profile-detail است. فقط محیط آزمایشی ایزوله PostgreSQL؛ تراکنش READ ONLY default DB حفظ می‌شود. بدون flag جدید schema قبلی خروجی حفظ می‌شود.

- details برای planned/actual و live هر kind: build_ms ساخت projection و فیلتر live (نه کل scope یا فیلتر تاریخ خارج phase)، iteration_ms مجموع next روی iterator خام شامل compile/execute/fetch/conversion، compile_ms بیرونی SQLCompiler.as_sql (nested داخل همان زمان)، execute_ms همان execute wrapper در iterator، fetch_ms فراخوانی cursor fetch شامل کار سرور/انتقال و تبدیل driver، rows تعداد ردیف برگشتی، compile_calls/execute_calls/fetch_calls، sql_bytes طول UTF-8 SQL placeholderدار و parameter_count تعداد پارامترها. orm_other_ms و aggregation_other_ms residual تقریبی‌اند (دومی شامل conversion/quantity/weight و loop overhead و کار باقیمانده phase)، نه CPU خالص. اجزا را دوباره به iteration یا wall اضافه نکنید. اگر driver داده را در execute دریافت کند در fetch تکرار نمی‌شود. سقف و chunk 500 ثابت.
- Hookها بر پایه Django 4.2 (نسخه pin شده) و فقط برای CLI؛ ContextVar، restore در finally. ابزار overhead دارد؛ benchmark معمولی معیار latency بماند. صفر fetch/compile غیرمنتظره در cohort واقعی به معنی نیاز بررسی hook/driver است، نه اثبات نبود هزینه.
- --explain فقط بعد از آخرین sample، خارج زمان/تعداد query گزارش؛ SQL/params همان SELECT واقعی به صورت transient در حافظه و بدون interpolation، سپس پاک می‌شوند. EXPLAIN (FORMAT JSON, ANALYZE FALSE) روی default DB، فقط cohort دارای یک execute SELECT. estimated_plans فقط node_count/subplan_count، estimated_rows/width، startup/total_cost (واحد cost نه ms)، jit و explain_wall_ms؛ خطای plan با unavailable عمومی، بدون متن خطا. این طرح تخمینی است، نه زمان واقعی PostgreSQL یا EXPLAIN ANALYZE. ابزار خودش SQL/params یا plan خام چاپ نمی‌کند؛ محیط با SQL logging خارجی غیرفعال استفاده شود. برنامه‌ریزی PostgreSQL ممکن است هزینه داشته باشد؛ فقط محیط تست.
- هدف P1 تفکیک هزینه غالب و امکان مقایسه P2؛ خروجی واقعی و تست جدید هنوز ثبت نشده. اگر نیاز به server actual plan/buffers یا memory باشد، بررسی جداگانه روی دیتابیس آزمایشی و بدون انتشار داده؛ در این فرمان اضافه نشده است.

### 14A-P2 — کنترل JIT فقط داشبورد

- `SCHEDULING_DASHBOARD_DISABLE_JIT=1` (پیش‌فرض؛ true/yes/on نیز معتبر). برای بازگشت رفتار قبلی `SCHEDULING_DASHBOARD_DISABLE_JIT=0` در محیط process و restart/reload معمول برنامه. Django setting هم قابل override در تست است. این تنظیم global PostgreSQL یا options اتصال را عوض نمی‌کند.
- تنها workload محاسباتی order/packing پس از مجوز و فرم معتبر در transaction.atomic روی default PostgreSQL؛ current_setting('jit', true) و set_config(..., true) معادل SET LOCAL. nested savepoint: restore صریح مقدار اولیه در مسیر موفق؛ exception یا rollback marker موجب rollback و restore توسط PostgreSQL، نه cleanup در transaction شکسته. Render، centre، Excel و اتصال‌های دیگر خارج scope؛ عدم تغییر isolation/snapshot contract. DB غیر PostgreSQL و setting=false no-op؛ GUC ناموجود دستکاری نمی‌شود. نتیجه workload eager و iteratorها پیش از خروج مصرف می‌شوند. کد نباید در scope GUC/transaction را مستقل تغییر دهد.
- benchmark عادی را بدون دستور دستی SET اجرا کنید؛ baseline نشست jit=on را در محیط تست جدا بررسی کنید. `--profile --profile-detail --explain` نمونه‌ها jit_scope شامل policy_enabled/before/effective؛ before/effective در opt-out یا vendor/GUC ناموجود null (عدم اندازه‌گیری یا عدم پشتیبانی)، نه نشانه off. EXPLAIN بعد از آخرین sample با همان policy، بدون ANALYZE. total/query metrics شامل overhead ثابت GUC و savepoint؛ این overhead در other_ms خارج phaseهای workload ثبت می‌شود. هیچ SQL خام یا مقدار مشتری خروجی داده نمی‌شود.
- آزمایش A/B کاربر با JIT دستی OFF: 10.338s به 0.759s میانگین سه نمونه؛ warm 10.419s به 0.375s. این آزمایش پیاده‌سازی P2 را تأیید نمی‌کند؛ بعد از دریافت تغییرات تست و benchmark خودکار لازم است. تکرار فقط PostgreSQL ایزوله، نه DB عملیاتی. برای مقایسه opt-out، در Git Bash: `SCHEDULING_DASHBOARD_DISABLE_JIT=0 python manage.py benchmark_scheduling_center ...` با همان پارامترها و session JIT on؛ هیچ ALTER SYSTEM/ROLE یا تغییر دائمی انجام نشود.
- rollback ساده: opt-out محیطی و restart process، یا revert کامیت P2 (بدون schema). تنظیم JIT از مسیر عادی query/connection خارج scope سرایت نمی‌کند. P3 ماتریس داده/نقش/horizon و مرورگر، بررسی first-request residual و بدهی فنی plan.

### 14A-P3.2 — ماتریس کارایی

پس از دریافت P2، کاربر تست‌ها را تأیید کرد. benchmark خودکار 2495.59/525.92/772.28ms؛ بررسی first-request (P3.1) به درخواست کاربر تعویق، بدون تغییر Template/Layout یا دامنه JIT.

```bash
python manage.py benchmark_scheduling_matrix --username YOUR_BROAD_USER --comparison-username YOUR_LIMITED_USER --repeat 3
python manage.py benchmark_scheduling_matrix --username YOUR_TEST_USER --kind order --horizon 30 --grouping week --order-milestone gio_stage_entry --repeat 3
python manage.py benchmark_scheduling_matrix --username YOUR_TEST_USER --kind packing --packing-milestone shipping_entry --lang fa --repeat 3
```

- اجرای ایزوله PostgreSQL و حساب‌های مجاز؛ بدون SET jit دستی، با policy پیش‌فرض. اسم‌ها مثال‌اند؛ اپراتور نقش و scope واقعی هر حساب را تأیید کند. حساب comparison اختیاری و باید متفاوت باشد. پیش‌فرض برای هر حساب 12 سناریو (order/packing × 7/14/30 × day/week)، repeat از 2 تا 5 (پیش‌فرض 3)، حداکثر 120 نمونه. --kind/--horizon/--grouping امکان اجرای زیرمجموعه؛ milestone پیش‌فرض complete_receipt، جدا برای هر kind و اعتبارسنجی allowlist. --lang en/fa. فرمان از benchmark قبلی استفاده می‌کند (READ ONLY default DB برای هر scenario، view/permission/cap واقعی). فقط profile/detail، EXPLAIN ندارد. برای plan دقیق از فرمان اصلی استفاده کنید.
- JSON: scenarios با account=primary/comparison (نه username)، criteria allowlist و status. ok شامل نمونه‌های total/db/query/bytes/template/cohort_rows/jit_scope و first_ms، warm_mean_ms، warm_max_ms، warm_within_target (تمام تکرارهای پس از اول <2000ms)، scoped_jit_verified (همه نمونه‌ها before=on/effective=off/policy=true)، planned_nonempty و actual_nonempty. first_ms ثبت ولی gate آن defer؛ اول هر scenario معادل cold process/cache نیست. diagnostics overhead دارد؛ latency عادی را با فرمان اصلی بدون profile نیز بسنجید. اگر نشست از قبل off است، scoped_jit_verified=false نه نشانه خطای عملکرد، بلکه آزمون فعال‌سازی/restore اثبات نشده است.
- permission_denied یا http_400 بدون sample، به‌عنوان incomplete نه success؛ با نقش مورد انتظار و cap/فیلتر بررسی و روی سناریوی مجاز تکرار شود. خطای غیرمنتظره و نمونه ناقص اجرای فرمان را متوقف می‌کند؛ exit code موفق JSON به معنی پذیرش همه سناریوها نیست. summary شمارنده‌های واقعی است؛ نقش‌ها و coverage populated/تطابق خروجی و مرورگر نیاز به بررسی انسانی دارند. بدون چاپ SQL/پارامتر خصوصی/نام حساب یا سلول گزارش؛ شمارنده‌های مجاز aggregate هستند. اجرای واقعی و تست‌های جدید هنوز باز.

### 14A-P3.3 — پذیرش نهایی 14A

به [ACCEPTANCE_14A.md](ACCEPTANCE_14A.md) مراجعه کنید: check، makemigrations --check --dry-run (بدون ایجاد یا اجرای migration)، suite مرکز/داشبورد، matrix واقعی با حساب مناسب، B01..B09 مرورگر و Excel و فرم ثبت نتیجه. P3.2 تست به تأیید کاربر، خروجی matrix هنوز دریافت نشده؛ P3.3 فقط تست‌های تکمیلی و مستندات و هنوز اجرا نشده. هیچ تغییر اجرایی یا استقرار لازم نیست. first-request به تصمیم کاربر تعویق؛ scope JIT بدون تغییر. روی محیط ایزوله اجرا شود. پس از تأیید 14A، 14B آغاز می‌شود؛ Merge نهایی جدا و نیازمند Release Gate.

### 2026-12-07 — توقف توسعه و بازبینی صف Order

کاربر تست‌های P3.3 را تأیید و توسعه را متوقف کرده است. اولویت فعلی [درک و بررسی صف سفارش‌ها](REVIEW_ORDER_FORECAST_QUEUE.md) است. دستور audit خواندنی نقطه شروع است، اما شمارش کلی forecast به معنی coverage سفارش نیست. قبل از هر enqueue/backfill/drain دامنه و روش پردازش با کاربر تأیید شود؛ --sweep/--backfill فعلی هر دو kind را enqueue و سپس drain می‌کند، --limit فقط drain/preview را محدود می‌کند نه enqueue. تابع enqueue_sweep فیلتر workflow_key دارد اما فرمان عمومی فعلی ندارد. هیچ write، تغییر worker/beat، policy، migration یا Sepidar در مرحله مستندسازی انجام نشده است. توقف توسعه کد به معنی توقف سرویس فعال نیست.

## A1.1 — schema مرکزی تقویم و آزمون ایزوله (2026-12-09)
Migration جدید workflow/0014_calendar_registry وابسته به 0013؛ دو جدول و دو trigger مستقل wf_cal_registry_guard، بدون data migration/seed، بدون تغییر guardهای قبلی. انتشار مرکزی فقط ساختار نسخه است؛ نه عملیات forecast. برای پذیرش روی DB آزمایشی ایزوله portal_test با worker/beat و ارتباط خارجی غیرفعال، پس از build/recreate نسخه جدید:
```bash
dc exec web python manage.py check
dc exec web python manage.py makemigrations --check --dry-run
dc exec web python manage.py migrate --plan
dc exec web python manage.py migrate workflow 0014
dc exec web python manage.py showmigrations workflow
dc exec web python manage.py test workflow.test_calendar_registry workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_configured_scheduler workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history -v 2
```
پیش از migrate plan، هدف واقعی DB و وابستگی‌ها بررسی شود؛ اگر plan حاوی rollback یا تغییر غیرمنتظره بود توقف. migration rollback کامل 0014 باعث حذف دو جدول و داده registry می‌شود؛ در DB واقعی بدون backup و تأیید مستقل انجام ندهید. تست DDL فقط uninstall/install guardهای جدید روی test DB با حفظ داده و 0013 را پوشش می‌دهد. no seed/queue/drain/backfill/Policy publish/worker changes/Merge. نتیجه واقعی تست‌ها و check/migration هنوز دریافت نشده است.

### 2026-12-14 — گزارش پذیرش A1.1
کاربر تست‌ها و Migrationها را مطابق انتظار اعلام کرد؛ جزئیات log/skip مستقل موجود نیست و این تأیید deployment واقعی نیست. قواعد A1.2 در [طرح جدید](REVIEW_A1_2_HOLIDAYS_DESIGN.md) منتظر تصویب‌اند. هیچ Migration، provisioning، import یا publish جدید در این ثبت اجرا نشده و نیاز به build مجدد برای تغییر صرفاً مستندات وجود ندارد.

## A1.2 — دستورات پذیرش (فقط portal_test ایزوله)
Migration 0015_calendar_day_data سه جدول و چهار guard اضافه می‌کند. Rollback کامل داده این سه جدول را حذف می‌کند؛ بدون backup و تأیید مجزا اجرا نشود. پس از pull/build/recreate، هدف DB/worker isolation را بررسی کنید:
```bash
dc exec web python manage.py check
dc exec web python manage.py makemigrations --check --dry-run
dc exec web python manage.py migrate --plan
dc exec web python manage.py migrate workflow 0015
dc exec web python manage.py test workflow.test_calendar_days workflow.test_calendar_registry workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_configured_scheduler workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history -v 2
```
پیش‌نمایش (USER حساب Django مجاز، نه لزوماً GitHub): `dc exec web python manage.py provision_schedule_calendars --user USER`؛ پس از بررسی، همان با `--apply`. اجرای مجدد باید چهار unchanged برگرداند و هیچ نسخه جدیدی ایجاد نکند. اختلاف موجود conflict و rollback. China version_id را از خروجی بگیرید. نمونه 2026:
```bash
dc exec web python manage.py import_schedule_holidays --user USER --version-id ID --file workflow/scheduling/calendar_data/china_2026.csv --source 'State Council General Office 2025 No. 7' --reference 'https://www.shache.gov.cn/scx/c118335/202511/5048185cc52b402eaf7115296e881827.shtml' --start-date 2026-01-01 --end-date 2026-12-31 --completeness complete
```
خروجی preview token و 39 ردیف؛ همان فرمان با `--apply --preview-token TOKEN` ذخیره می‌کند؛ 2027 با china_2027.csv، source 'State Council General Office 2026 No. 10'، reference https://www.shache.gov.cn/scx/c118335/202611/6dbd74b2ceba40f886c7decc9a81e527.shtml و بازه 2027-01-01 تا 2027-12-31 (34 ردیف). مسیر فایل نسبی از پوشه manage.py. هر import پیش‌نمایش مستقل؛ هیچ auto-publish. در صورت stale پیش‌نمایش جدید، replacement همان بازه با --replace --reason و token جدید. ایران/گمرک فقط بعد از فایل معتبر reviewed import. این دستورات هنوز اجرا نشده‌اند؛ عملیات Forecast/queue یا policy seed/publish مجاز نیست.

## استفاده مجدد از test DB — 2026-12-15
در محیط Docker ایزوله، `portal_test` داده آزمایشی عملیاتی است؛ Django باید test DB اختصاصی (طبق تنظیمات جاری، معمولاً `test_portal_test`) را ایجاد/حفظ کند. قبل از اجرا نام TEST.NAME، backend و isolation واقعی را بررسی کنید. اجرای روزمره:
```bash
dc exec web python manage.py test workflow.test_calendar_registry workflow.test_calendar_days --keepdb -v 2
```
پذیرش نهایی و بررسی migration با DB تمیز:
```bash
dc exec web python manage.py test workflow.test_calendar_registry workflow.test_calendar_days -v 2
```
اگر prompt حذف DB موجود ظاهر شد فقط پس از تطبیق نام test DB اختصاصی تأیید کنید؛ `dc down -v` و حذف main/portal_test ممنوع. migrationها فعال؛ هیچ تغییر settings/runner در این مصوبه نیست. اجرای همزمان runnerهای مستقل روی یک DB محفوظ ممنوع. اختلاف نتیجه clean/reused، drift، تغییر ناسازگار branch یا وقفه DDL/cleanup مستلزم clean rerun و رفع علت است. زمان صرفه‌جویی و parity هنوز اندازه‌گیری نشده‌اند.

### Gate عملیاتی A1.2 — 2026-12-15
کاربر موفقیت تست‌های پس از اصلاح e590c24a494a4603333c5ef398112ea965f8bd37 را اعلام کرد؛ لاگ/تعداد دقیق/skip و نتیجه جداگانه هر فرمان دریافت نشده است. پذیرش عملیاتی هنوز باز است. روی portal_test ایزوله، ابتدا check/migration plan و وضعیت 0015 را بررسی کنید؛ سپس طبق دستورهای A1.2 بالا preview و apply چهار Draft، تکرار provisioning (چهار unchanged با همان ID)، preview و apply جداگانه چین 2026/2027 با token همان preview، تکرار import با preview تازه (noop و همان batch_id)، بررسی تعداد واقعی holiday و makeup و coverage. هیچ publish، Policy/Forecast/queue/worker/Sepidar یا production write انجام نشود. پیش و پس از عملیات شمارش Policy/Forecast/queue و وضعیت calendar versions را ثبت کنید؛ اختلاف غیرمنتظره یا conflict موجب توقف و بررسی است. ایران/گمرک بدون dataset معتبر unknown و continuous not_required باقی بمانند. پذیرش و تأیید کاربر قبل از طراحی A1.3 ضروری است.

### 2026-12-15 — وضعیت Gate A1.2
کاربر بعد از دستورهای پذیرش عملیاتی، خروجی تست‌ها را مطابق انتظار و تأییدشده اعلام کرد؛ عبور از Gate طبق گزارش کاربر، نه مشاهده مستقل DB. لاگ خام، ID و شمارش و parity keepdb/clean دریافت نشده. مرحله بعد تصویب [قواعد A1.3](REVIEW_A1_3_ENGINE_INTEGRATION.md)، نه اجرای migration/seed/publish/queue. هیچ عملیات DB جدید در این ثبت انجام نشده است.

## پذیرش عملی اجباری همراه تست کد — 2026-12-17

هر release/fix/phase علاوه بر اجرای دستورهای تست، نیازمند راهنمای صفحه‌به‌صفحه و تأیید مستقل کاربر است: [سند سراسری](../PORTAL_ACCEPTANCE_STANDARD.md). برای A1.3a، قبل از بستن Gate، [راهنمای عملی UI-01…UI-07](ACCEPTANCE_A1_3A_PORTAL.md) را با URL `http://127.0.0.1:1000/workflow/scheduling/` به کاربر ارائه و نتیجه هر مورد را ثبت کنید. این فاز صفحه جدید اتصال تقویم مرکزی ندارد. هیچ publish/refresh/queue برای این آزمایش انجام نشود. نتیجه گزارش‌شده توسط کاربر: تست‌های اصلاحی و Regression keepdb موفق؛ clean و UI هنوز باز.

## A1.3a — اجرای پذیرش ایزوله (2026-12-16)
روی Docker / portal_test ابتدا backend PostgreSQL و test DB اختصاصی را طبق سیاست keepdb بالا تأیید کنید. هیچ seed، publish عملیاتی یا refresh انجام نشود. 0016_policy_calendar_link افزایشی است؛ در تست roundtrip نصب و برگشت بدون linked rows بررسی می‌شود؛ برگشت با linked rows عمداً رد می‌شود؛ قفل انحصاری جدول در rollback PostgreSQL جلوی race با ایجاد لینک را می‌گیرد. هرگز برای rollback داده عملیاتی/تاریخچه را حذف نکنید.
```bash
dc exec web python manage.py check
dc exec web python manage.py makemigrations workflow --check --dry-run
dc exec web python manage.py migrate --plan
dc exec web python manage.py test workflow.test_policy_calendar_link workflow.test_calendar_registry workflow.test_calendar_days workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history order.test_scheduling_business_rules order.test_operational_scheduling order.test_scheduling_portal --keepdb -v 2
dc exec web python manage.py test workflow.test_policy_calendar_link workflow.test_calendar_registry workflow.test_calendar_days workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history order.test_scheduling_business_rules order.test_operational_scheduling order.test_scheduling_portal -v 2
```
همان SHA/settings/backend/labels در دو اجرا؛ ثبت pass/fail/skip/time؛ بدون skip PostgreSQL. Django test مهاجرت‌های فعال را روی DB اختصاصی اجرا می‌کند، نه روی portal_test. اگر prompt حذف بود فقط test DB تأییدشده؛ هیچ حذف volume یا DB عملیاتی. هیچ فرمان فوق در محیط دستیار اجرا نشده. A1.3b فقط با پذیرش مستقل.


## A1.3a — رفع خطای بررسی JSONField خالی در Django 4.2.0 (2026-12-17)
- نتیجه گزارش‌شده کاربر: smoke اختصاصی بدون خطا؛ Regression ۱۱۹ تست، ۱ شکست در `order.test_scheduling_portal.SchedulingPortalTests.test_calendar_weekdays_and_exception` (پاسخ ۲۰۰ به‌جای ۳۰۲). خطای فرم با بررسی مستقیم: `Constraint “wf_sched_calendar_link_pair” is violated.`
- علت: باگ Django 4.2.0 در ارزیابی `JSONField(None)` به‌عنوان JSON `null` به‌جای SQL NULL در `CheckConstraint.validate()`؛ upstream Django ticket #34754، اصلاح‌شده در سری 4.2.x. این اشکال در `full_clean()` برای تقویم Legacy بدون لینک ظاهر می‌شود، نه در قید صحیح PostgreSQL.
- تغییر محدود: فقط هنگام خالی بودن هر دو فیلد مرکزی، `WorkflowCalendar.validate_constraints()` بررسی ORM قید جفتی را کنار می‌گذارد؛ `clean()` همچنان هر حالت ناسازگار را رد می‌کند؛ UniqueConstraintهای دیگر، CHECK واقعی دیتابیس، triggerهای 0013 و 0016 و محافظت نسخه منتشرشده فعال می‌مانند. Migration، schema، requirement، engine، history و Forecast بدون تغییر.
- یک تست جدید (مجموعاً ۱۲ تست اختصاصی): `full_clean()` و ذخیره تقویم Legacy، حفاظت UniqueConstraint، رد دو حالت ناسازگار، و صحت `full_clean()` پس از لینک نسخه Published. تست پورتال موجود بدون تغییر معیار `302` نگه داشته شد.
- اجرای اصلاح در محیط دستیار امکان‌پذیر نبود؛ پذیرش باز. ابتدا `workflow.test_policy_calendar_link` و تست پورتال ناموفق را با `--keepdb` اجرا کنید، سپس Regression کامل یکسان با keepdb و clean؛ بدون Skip PostgreSQL و با حفظ test DB اختصاصی.


### 2026-12-17 — پیش‌نیاز داده در پرتال و تأیید حذف دیتابیس تست
کاربر خالی بودن جدول `/workflow/scheduling/` در `portal_test` را گزارش کرد؛ اجرای Django tests `test_portal_test` را پر می‌کند، نه پرتال را. برای آزمون UI از Draft غیرفعال و synthetic با کد مستقل `qa-a13a-ui-20261217` و فرمان ORM دارای guard در [چک‌لیست A1.3a](ACCEPTANCE_A1_3A_PORTAL.md) استفاده شود؛ هیچ `seed_policy('order')` یا انتشار/Refresh عملیاتی لازم نیست. در نبود Published، آزمون ظاهری Published `BLOCKED` می‌ماند. برای Clean acceptance، Django ممکن است درخواست حذف `test_portal_test` بدهد: فقط پس از تطبیق دقیق نام و اتصال `db` و نبود runner هم‌زمان `yes` مجاز است. حذف `portal_test` یا Docker volume ممنوع.


### 2026-12-17 — نتیجه Clean Regression و مانع Schema پرتال آزمایشی
- گزارش کاربر: همان Regression بدون `--keepdb` **PASS** شد؛ اجرا توسط کاربر در Django test database `test_portal_test` و تعداد دقیق تست/skip در خروجی این پیام ارائه نشده است. PASS فنی نیازمند پذیرش عملی جداست.
- گزارش کاربر: Migration `workflow.0016_policy_calendar_link` در دیتابیس مرورگر `portal_test` هنوز اعمال نشده و صفحات ویرایش خطای دیتابیس می‌دهند. این نقص در DB پرتال است، نه شکست تأییدشده Migrationهای `test_portal_test`.
- روش رفع فقط در Ubuntu ایزوله کاربر: تأیید connection settings `ENGINE=django.db.backends.postgresql`, `NAME=portal_test`, `HOST=db`, `USER=portal_test`؛ بررسی `dc exec web python manage.py showmigrations workflow` و `dc exec web python manage.py migrate workflow 0016_policy_calendar_link --plan`؛ پس از تأیید برنامه مهاجرت، `dc exec web python manage.py migrate workflow 0016_policy_calendar_link`، سپس `showmigrations` و `check`. `--fake`، حذف حجم دیتابیس، `dc down -v` و اعمال در production ممنوع. اگر plan غیرمنتظره یا fail بود، بررسی و توقف.
- آزمون مرورگر UI-01…UI-07 تا اعمال واقعی Migration و تأمین Draft مصنوعی لازم هنوز **BLOCKED** است؛ هیچ پذیرش مرورگر یا اجرای Migration توسط دستیار ادعا نمی‌شود؛ A1.3b همچنان gate نشده است.


### 2026-12-17 — دستور پذیرش اصلاحات رابط کاربری
روی Docker ایزوله پس از sync HEAD جدید، مستقیم (بدون اسکریپت واسط): \`dc exec web python manage.py check\`؛ \`dc exec web python manage.py makemigrations workflow --check --dry-run\`؛ \`dc exec web python manage.py test order.test_scheduling_portal workflow.test_policy_calendar_link --keepdb -v 2\`؛ سپس Regression کامل ثبت‌شده A1.3a روی keepdb و clean. برای آزمون مرورگر، در \`portal_test\` ایزوله Migration 0016 باید اعمال شده باشد (به گزارش کاربر قبلاً نبود). طبق [چک‌لیست UI-R01…UI-R09](ACCEPTANCE_A1_3A_PORTAL.md) تست کنید؛ از داده مصنوعی Draft و URL واقعی استفاده شود؛ هرگز publish/refresh/queue عملیاتی نکنید. تنها \`test_portal_test\` برای پذیرش clean قابل بازسازی است. انتخابگر شمسی browser-only است و باید در Chrome واقعی بررسی شود؛ ادعای PASS بدون مشاهده نکنید.

### 2026-12-17 — اصلاح تراز سربرگ‌ها و راهنمای کاربرد مسیرها (پذیرش باز)
- بازخورد کاربر بعد از بسته UI: در `/workflow/scheduling/<ID>/` مقادیر ردیف‌ها وسط‌چین‌اند اما سربرگ‌ها همچنان وسط‌چین نیستند؛ مسیر فهرست `/workflow/scheduling/` نیز باید سربرگ و مقادیر هم‌تراز داشته باشد. علت ظاهری: استفاده از `text-center` روی `table` برای غلبه بر قواعد قالب Metronic روی `th` کافی نیست؛ اصلاح با CSS `thead > tr > th { text-align: center !important; }` فقط روی کلاس محدود `scheduling-policy-table` در دو قالب.
- توضیح «مسیرها» در خود صفحه جزئیات به فارسی و انگلیسی ثبت شد: مبدأ/مقصد، شرط، فعال بودن، اولویت مرتب‌سازی نه انتخاب قطعی، تفاوت `alternatives` و `parallel`، نمونه مفهومی حمل هوایی و عدم تغییر وضعیت واقعی سفارش. مطابق کد `configuration.validate_policy` مسیر فعال تعریف‌شده می‌تواند خروجی پیش‌فرض یک مبدأ را جایگزین کند؛ هشدار این رفتار در سند طراحی باقی است.
- فقط قالب‌های index/detail، CSS جدید و یک متد تست markup دو زبان به همراه مستندات تغییر می‌کنند؛ no schema/migration/seed/worker/queue/forecast/permissions/operational write. تست Django/مرورگر بعد از کامیت توسط دستیار اجرا نشده و پذیرش کاربر همچنان باز است. معیار اصلی بصری: computed `text-align:center` روی همه `th`های پنج جدول جزئیات و جدول فهرست با Chrome واقعی، در هر دو زبان و عرض موبایل/دسکتاپ؛ ردیف‌ها و دکمه‌ها حفظ شوند.

## A1.3b — پذیرش coverage (2026-12-19)
فقط در Ubuntu/Docker ایزوله کاربر، پس از git pull --ff-only روی برنچ feature/workflow-scheduling-engine:
```bash
dc exec web python -m unittest workflow.test_scheduling_coverage workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values -v
dc exec web python manage.py test workflow.test_scheduling_coverage workflow.test_policy_calendar_link --keepdb -v 2
dc exec web python manage.py check
dc exec web python manage.py makemigrations workflow --check --dry-run
dc exec web python manage.py migrate --plan
```
Regression کامل با همان labels در دو اجرا (یک‌بار --keepdb، یک‌بار clean):
```bash
LABELS="workflow.test_scheduling_coverage workflow.test_policy_calendar_link workflow.test_calendar_registry workflow.test_calendar_days workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history order.test_scheduling_business_rules order.test_operational_scheduling order.test_scheduling_portal"
dc exec web python manage.py test $LABELS --keepdb -v 2
dc exec web python manage.py test $LABELS -v 2
```
فقط `test_portal_test` اختصاصی با اتصال PostgreSQL ایزوله قابل recreation؛ عدم حذف `portal_test`، volume یا migration fake؛ fail/skip PG یا اختلاف نتیجه موجب توقف. schema جدید وجود ندارد و 0016 قبلی باید در DB مرورگر اعمال شده باشد. [پذیرش عملی](ACCEPTANCE_A1_3B_PORTAL.md). کاربر A1.3a را تأیید کرد؛ نتیجه Django/PG و browser A1.3b هنوز باز. قبل از A1.3c هیچ publish linked policy، refresh، backfill، seed، worker change، Sepidar، merge یا production write انجام نشود.

## A1.3c — پذیرش history و propagation (2026-12-19)
A1.3b تست فنی و پذیرش عملی با دو تأیید جداگانه کاربر عبور کرد. روی محیط Docker ایزوله user پس از pull:
```bash
dc exec web python -m unittest workflow.test_scheduling_coverage_values workflow.test_scheduling_coverage workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values order.test_scheduling_business_rules -v
dc exec web python manage.py test workflow.test_scheduling_coverage_values order.test_scheduling_calendar_history --keepdb -v 2
dc exec web python manage.py check
dc exec web python manage.py makemigrations workflow --check --dry-run
dc exec web python manage.py migrate --plan
```
```bash
LABELS="workflow.test_scheduling_coverage_values workflow.test_scheduling_coverage workflow.test_policy_calendar_link workflow.test_calendar_registry workflow.test_calendar_days workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history order.test_scheduling_business_rules order.test_operational_scheduling order.test_scheduling_portal order.test_scheduling_calendar_history order.test_scheduling_milestones order.test_allocation_milestones order.test_shipment_milestones order.test_milestone_history order.test_order_list_packing_links"
dc exec web python manage.py test $LABELS --keepdb -v 2
dc exec web python manage.py test $LABELS -v 2
```
فقط test_portal_test اختصاصی پس از تأیید اتصال PostgreSQL قابل recreation؛ بدون skip/disable migration، حذف volume یا DB عملیاتی. هیچ migration جدید؛ 0016 قبلی در portal_test لازم است. هیچ publish، seed، worker، queue/refresh واقعی، backfill، Sepidar یا merge مجاز نیست. [پذیرش عملی و محدودیت داده](ACCEPTANCE_A1_3C_PORTAL.md). Django/PostgreSQL/browser NOT RUN توسط دستیار؛ A1.4 بعد از تأیید.

2026-12-20: T09 automated و T10 طبق گزارش کاربر PASS؛ linked browser history به علت Total: 0 BLOCKED، تصمیم استثنا باز. آخرین suite بالا شامل order.test_order_list_packing_links است؛ قبل از clean verify نام و engine دیتابیس تست اختصاصی، اجراها سریالی، ثبت raw counts و check/migration plan. هنوز full gate تأیید نشده.


## Phase 1A operator gate

2026-12-22: owner accepted Phase 0 and the T09 browser exception. portal_test audit still failed because order and packing have no effective policy. Zero forecasts and jobs are not a successful live deployment audit. Do not seed/publish a policy, enqueue, run workers, send to Sepidar/Shop or deploy as a consequence of this increment. Run Phase 1A acceptance only on the isolated test environment; see ACCEPTANCE_PORTAL_PHASE1A.md.

## Portal completion Phase 1B

[برنامهٔ انتشار کامل PH1B-CLOSEOUT-01](#ph1b-closeout-01) مرجع جاری است. مراحل 0149 و 0150 و دستورهای قبلی مربوط به پذیرش ایزوله و نسخه‌های میانی‌اند.

`order.0149_packing_proposal` adds the draft proposal table after `order.0148_scheduling_saved_view`. Keep `0147` and its PostgreSQL triggers installed. Apply the migration to the isolated persistent `portal_test` only for owner-side browser acceptance after verifying the compose project, PostgreSQL server, plan and isolation. Run clean tests against `test_portal_test` separately. No seed, historical backfill, automatic scheduling, worker changes or ERP sends accompany this increment. For an empty proposal table, the migration test verifies reverse then reapply. If rows or confirmed results exist, stop before a schema rollback and preserve both proposal audit history and the actual allocations. [Preflight, exact commands and browser checks](ACCEPTANCE_PORTAL_PHASE1B.md).

PH1B-UX-01 از همان پروژهٔ `portal-test` و migration مصوب `0149_packing_proposal` استفاده می‌کند. برای پذیرش فنی preflight، آزمون Django و PostgreSQL با reuse و clean و static finder اجرا می‌شوند. برای مشاهدهٔ پرتال نشانی `http://127.0.0.1:1000/order/quick_packing/` و داده‌های مصنوعی استفاده می‌شوند. مرحله به seed عملیاتی، تغییر worker یا عملیات شبکهٔ Shop/Sepidar نیاز ندارد. [فرمان‌ها و U01–U06](ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-02

بدون migration، seed، worker، queue یا تغییر محیط. همان preflight ایزوله و suiteهای UX-01 را برای worktree جدید تکرار کنید؛ آزمون مستقل Node `node order/tests_js/packing_numeric_display.test.js` و پذیرش U07–U10 اضافه شده‌اند. Docker socket در نشست فعلی مجاز نبود؛ اجرای PostgreSQL و دریافت asset زنده NOT RUN است. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02).

### PH1B-UX-02-FIX-01

اجرای FIX-01 از همان کانتینر portal-test و preflight استفاده می‌کند. smoke Chrome با دادهٔ مصنوعی LiveServerTestCase و test_portal_test مستقل از پذیرش مرورگر مالک است. نسخه‌برداری یا پاک‌کردن DB پرتال، فراخوانی خارجی و تغییر migration لازم نیست. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03

بررسی منبع و migrationهای موجود فقط ناسازگاری دامنهٔ شناسهٔ کامنت را ثبت کرد. این checkpoint مستنداتی عملیات DB، migration، seed، worker یا فراخوانی بیرونی ندارد. خطای flatpickr ویجت مشترک با تصمیم مالک تا اثبات اثر عملکردی به تعویق افتاد. تست اختصاصی و clean روی `test_portal_test` و مشاهدهٔ مرورگر پس از پیاده‌سازی و پیش از پذیرش لازم‌اند. [وضعیت و تصمیم باز](ACTIVE_TASK.md#ph1b-ux-03)

#### اجرای مصوب UX-03

preflight موجود را پیش از هر اجرای PostgreSQL بررسی کنید. برای مرورگر مالک فقط در `portal_test` ایزوله، ابتدا `./portal-test-dc exec -T web python manage.py migrate order 0150_packing_comment --plan` را مرور کنید، سپس در همان محیط با مجوز پذیرش، `./portal-test-dc exec -T web python manage.py migrate order 0150_packing_comment` را اجرا کنید. در این checkpoint migration فقط در DB اختصاصی تست اجرا می‌شود. برای rollback با دادهٔ کامنت، پیش از هر بازگشت schema از تاریخچه محافظت و تصمیم مالک را دریافت کنید. seed، worker، queue، backfill و ادغام ندارند. راهنمای دستی U11–U16 در سند پذیرش است.

شاهد نهایی: 0150 روی `test_portal_test` در نصب تمیز و تست reverse/forward با جدول خالی موفق بود. plan فقط همین migration را در `portal_test` پایدار معوق نشان داد. `makemigrations --check --dry-run` بدون اختلاف و `findstatic` برای هر دو فایل موفق بودند. پذیرش دستی مالک پس از آماده‌سازی مجاز QA باز است.

## PH1B-UX-04

وضعیت pending در گیت UX-03 تاریخی است. مالک اعمال `order.0150_packing_comment` را در QA پایدار گزارش کرد. بررسی مستقل انجام نشده است. مالک قبل از پذیرش `showmigrations order` و `migrate --plan` را در محیط ایزوله بررسی کند. مغایرت، مانع ادامه است. هیچ migration یا تغییر media برای UX-04 تعریف نشده است. static جاری و نسخهٔ بارگیری‌شدهٔ `packing_proposals.js` و ترجمه‌ها باید یکسان باشند. بدون seed، worker، queue، backfill یا عملیات بیرونی. [فرمان‌ها و شرایط](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04)

### انتشار UX-04 با image موجود

وضعیت production تأیید نشده است. فایل فعال محلی `docker-compose.yml` مربوط به QA است. Compose در checkpoint کران `.:/app` دارد ولی تنظیم واقعی Nginx، image و نصب production در دسترس نیستند. پیش از هر عملیات مالک باید bind mount کد، نسخهٔ Django/Pillow/defusedxml، storage و ماندگاری `MEDIA_ROOT`، قابلیت نوشتن `uploads/file`، فضای موقت، سقف درخواست بیشتر از ۱۰ MiB به‌علاوهٔ سربار multipart و زمان پاسخ را تأیید کند. دسترسی مستقیم `/media/` مورد قبول مالک است. قبل از پذیرش عملی، media محیط QA باید ایزوله و فقط دارای دادهٔ مصنوعی باشد.

1. پس از تأیید گیت و مجوز انتشار، backup هماهنگ DB و media و قابلیت restore را کنترل کنید. اگر mount، حد یا مسیر موجود کافی نیست، انتشار را متوقف و تصمیم مالک را دریافت کنید.
2. روی mount فعلی، کد و template مصوب را منتشر کنید. در همان محیط `manage.py check`، `makemigrations --check --dry-run`، `showmigrations order files` و `migrate --plan` را بررسی کنید. 0150 پیش‌نیاز است. UX-04 migration ندارد. در صورت مغایرت توقف کنید.
3. assetهای `order/js/packing_comments.js` و `order/js/packing_proposals.js` و فرهنگ‌های `assets/lang` را با روش فعلی منتشر کنید. در تنظیمات مخزن `STATIC_ROOT` تعیین نشده است. `collectstatic` فقط در صورت تأیید مسیر production مجاز است. دریافت واقعی اسکریپت‌ها و `/static/lang/` را بررسی کنید.
4. فرایندهای موجودی را که کد را بارگیری می‌کنند با همان image راه‌اندازی مجدد کنید. پس از restart دسترسی، نمایش تاریخچه، دریافت مستقیم و ماندگاری را با دادهٔ آزمایشی مجاز کنترل کنید. دستور دقیق سرویس production در مخزن موجود نیست. هیچ build، تغییر پیکربندی، نصب یا سرویس تازه مجاز نیست.
5. rollback برنامه باید رکوردهای فایل و media را نگه دارد. به دلیل دسترسی مستقیم media، قبل از بازگشت به نسخهٔ بدون حفاظت حذف عمومی، حفاظت فایل‌ها را جداگانه بررسی کنید. در صورت خطای پاک‌سازی سوابق log را با رکوردهای `files.File` و پوشهٔ اختصاصی تطبیق دهید و بدون تأیید مالک چیزی حذف نکنید.

### PH1B-UX-04-FIX-01

انتشار با image موجود و بدون تغییر پیکربندی است. بررسی‌های محیط و schema پیش از اصلاح به گزارش مالک گذشتند. مسیر multipart برای کنترل metadata اولیه یک کپی محدود تا ۱۰ MiB به‌علاوهٔ ۶۴ KiB سربار دارد. ظرف موقت Django باید فضای کافی برای نسخهٔ بازخوانی و فایل‌های موقت پردازش هم‌زمان داشته باشد. به دلیل استفاده از ابزار داخلی Django، نسخهٔ production و رفتار parser در صورت اختلاف نسخه بررسی شوند. انتشار به mount فعلی و restart همان سرویس‌های بارگیرندهٔ Python نیاز دارد. تغییر static یا migration برای این اصلاح لازم نیست. [گیت مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04-fix-01)

## PH1B-UX-05

بدون migration جدید، seed، worker، queue، backfill، تنظیم محیط یا dependency. قبل از انتشار، mount واقعی کد و مسیرهای static و ترجمه را بررسی کنید. فقط با image فعلی، پس از مجوز مالک، کد و template روی mount تأییدشده، `order/js/packing_proposals.js` و شش فرهنگ زبان را با روش جاری منتشر کنید. در همان محیط با restart سرویس‌های موجود، تازگی پاسخ picker، JS و نمایش هر دو جهت را بررسی کنید. عدم تأیید mount یا اختلاف نسخه مانع انتشار است. مسیر media و سیاست پذیرفته‌شدهٔ فایل پابرجاست. [فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05)

## PH1B-CLOSEOUT-01

**طرح انتشار بدون build، در انتظار مجوز جداگانه.** [نتیجهٔ پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) شامل PASS مستقل LiveServer به گزارش مالک است. تمام گیت‌های Phase 1B تکمیل شده‌اند. مطابقت کد با image موجود بر پایهٔ مخزن بررسی شد. سازگاری محیط production تأیید نشده است. در این بازبینی هیچ عملیات production انجام نشد.

- وابستگی‌های Python در `requirements.txt` موجودند، از جمله Django 4.2، Pillow 10.0.0، defusedxml 0.7.1 و DRF 3.14.0. کد اضافی از کتابخانهٔ استاندارد و اجزای موجود استفاده می‌کند. مسیر multipart به API داخلی Django وابسته است. JS و JSON آمادهٔ انتشارند. نیاز تازه‌ای به بستهٔ سیستم، dependency، کامپایل frontend یا تغییر Dockerfile دیده نشد. Node و Chrome برای آزمون محلی‌اند.
- Compose در مبنای Git نمونهٔ mount کد `.:/app` دارد. فایل‌های Docker محلی متعلق به محیط QA و خارج از فهرست انتشارند. نمونهٔ مخزن وضعیت نصب واقعی را ثابت نمی‌کند. تنظیمات مخزن `STATIC_URL='assets/'` و `MEDIA_ROOT=BASE_DIR/media` دارند و `STATIC_ROOT` فعال نیست. قالب، JS را از static tag و ترجمه را از `/static/lang/<lang>.json` می‌گیرد. مسیر واقعی هر دو را جداگانه بررسی کنید.

### ترتیب پیشنهادی پس از مجوز

۱. SHA مصوب و [فهرست فایل‌ها](ACTIVE_TASK.md#ph1b-closeout-01) را با نسخهٔ فعال تطبیق دهید. image و نسخه‌های نصب‌شده، دسترسی همهٔ فرایندهای بارگیرنده به source و template، مسیر نشر static، proxy، ماندگاری و امکان نوشتن `uploads/file` را تأیید کنید. فضای موقت هم‌زمان، مهلت درخواست و سقف بدنهٔ ۱۰ MiB به‌علاوهٔ ۶۴ KiB سربار را بررسی کنید. اگر mount، نسخه‌ها، نشر static یا storage کافی نیست، انتشار را متوقف کنید.

۲. در پنجرهٔ مصوب، نوشتن را متوقف و نسخهٔ قابل بازیابی هماهنگ DB و media، نسخهٔ source، static و شناسهٔ image فعلی را نگه دارید. برای بازگردانی، تطبیق رکوردهای فایل با رسانه و امکان restore را کنترل کنید.

۳. فقط فایل‌های runtime و دو migration مصوب را روی مسیر تأییدشده منتشر کنید. در همان image و با تنظیمات محیط هدف `check`، `makemigrations --check --dry-run`، `showmigrations order files` و `migrate --plan` را بررسی کنید. مبنای 0148 و تریگرهای 0147 باید برقرار باشند. فقط در صورت تأیید plan، migrationهای لازم `0149_packing_proposal` و سپس `0150_packing_comment` را با سازوکار موجود اعمال کنید. در صورت اعمال قبلی، وضعیت را تطبیق دهید. plan نهایی باید خالی باشد. seed، backfill، فعال‌سازی policy، تغییر صف یا ارسال بیرونی در این انتشار جایی ندارند.

۴. با روش فعلی `order/js/packing_proposals.js`، `order/js/packing_comments.js` و `assets/lang/{en,fa,gr,it,ru,sp}.json` را منتشر کنید. فقط با مسیر مقصد تأییدشده از `collectstatic` استفاده کنید. پاسخ HTTP، نسخهٔ JS و ترجمه و cache را تطبیق دهید. فرایندهای موجودِ بارگیرندهٔ کد را با همان image راه‌اندازی مجدد کنید. پس از بررسی خواندنی picker، scope، نمایش RTL/LTR، تاریخچه و دسترسی رسانه، سرویس را باز کنید. دادهٔ آزمایشی یا نوشتن production نیازمند مجوز جداگانه است.

۵. در شکست، نوشتن را متوقف و نسخهٔ سازگار source و static را با همان image برگردانید. حفاظت عمومی پیوست‌ها را پیش از بازگشت به نسخهٔ قدیمی بررسی کنید. با وجود پیشنهاد، تصمیم، کامنت یا پیوست، reverse مخرب 0150 یا 0149 مجاز نیست. تخصیص‌های واقعی، رویدادها، رکوردهای `files.File` و بایت‌های رسانه را حفظ کنید. در صورت نیاز به restore، ابتدا حفظ تغییرهای پس از backup و تطبیق DB و media را با مالک تعیین کنید.

## PH1C-RELEASE-01

> **سابقهٔ تاریخی PH1C-RELEASE-01** — عبارت «قاعدهٔ دائمی مالک» در گزارش زیر مربوط به همان مرحله است. [سیاست Git نسخهٔ ۱٫۰](../GIT_WORKFLOW.md) جایگزین مسیر کوتاه و اختیار قبلی شده است. این گزارش مجوز جاری برای انتقال یا تغییر `main` نیست.

**قاعدهٔ دائمی مالک** — مسیر `feature/workflow-scheduling-engine` → `mejomba_dev` → `main` است. ارزیابی و گیت ادغام فقط برای `mejomba_dev` انجام می‌شود. مجوز صریح مالک برای ادغام لازم است. انتقال بعدی به `main` با مالک است مگر مجوز مستقل بدهد. استقرار production بدون build مرحلهٔ جداگانهٔ مالک است. گزارش زیر فقط بررسی خواندنی است.

### وضعیت Git در 2026-12-24

- حساب `mejomba` و repo `mejomba/micmod_ai` تأیید شدند. remote و tracking محلی برای feature برابر `ff7181cae3d8cefacaf2e11a667b6ce753bf996e` و برای `mejomba_dev` برابر `d9819c5c879f83658acce240e6de95c9597a61f5` هستند. مبنای مشترک `86cff18b392114f9f82509deab9ca3396bd0c1ba` است. تغییرات جاری ۱C هنوز commit ندارند.
- `mejomba_dev` به‌تنهایی ۱۹۸ commit دارد. PRهای ۱۰، ۱۲، ۱۴ تا ۲۴ شامل قرارداد مالی، RMB، چاپ، فروش چندشرطی، حمل ریلی، لغو سفارش، export و بسته‌بندی فهرست سفارش هستند. نمونه‌های مؤثر `28deeefa`، `29613ccc`، `aa7b11a1`، `6ea61ee6`، `03e55ce3`، `23da488a`، `a2a122cc`، `4ec63b5a` و `ca96d7bc` هستند.
- feature به‌تنهایی ۱۰۰ commit دارد. `6e157818`، `aeb74313` و `ff7181ca` روی ۹۷ commit قبلی از جمله برنامه‌ریزی و تجمیع، تخصیص و تاریخچه، تأمین فاکتور و پیش‌فاکتور، مرکز، نماهای شخصی، داشبورد، تقویم مرکزی، اصلاحات Packing، دسترسی عمومی و لینک‌های سفارش بنا شده‌اند. دامنهٔ کل شاخه ۲۵۳ فایل است. ادغام هر دو گزینه مستلزم تأیید این دامنه است. وابستگی به شاخهٔ سوم در بررسی ایستا مشخص نشد.
- ۱۵ مسیر مشترک شامل `order/views.py`، `order/models.py`، `order/urls.py`، `order/test_scheduling_portal.py`، Quick GIO، `core/views.py`، `workflow/scheduling/editor_views.py`، منو، en/fa، سه قالب factor و URLهای factor و micmod_base هستند. ادغام دستی احتمالی در importها، فیلترهای forecast و payment، export، انتهای JSON و قالب‌های فروش بررسی شود. کلاس `d-none` در پنل preview GIO مقصد و راه‌اندازی دوبارهٔ layout زمان‌بندی نیازمند بررسی رفتاری‌اند. merge آزمایشی و اجرای کد انجام نشده‌اند.
- مقصد از مبنای مشترک هفت migration در extra_data 0132–0134، inquiry 0075–0076، pcba 0033 و transportation 0016 دارد. feature هفت migration در order 0147 ledger، 0148 نمای شخصی، 0149 پیشنهاد، 0150 کامنت و workflow 0014–0016 تقویم دارد. مبنای order 0146، workflow 0013 و files 0004 مشترک است. هم‌نامی یا شاخهٔ موازی در این سه app دیده نشد. بررسی graph واقعی، leafها، triggerها، نصب clean و ارتقا از نسخهٔ مقصد روی QA لازم است. احتمال drift در فیلدهای مقصد از جمله برچسب `pay_operator` با `makemigrations --check --dry-run` بررسی شود.

برای فهرست کامل commitها و بازبینی تغییرات در checkout تأییدشدهٔ مالک از این فرمان‌های خواندنی استفاده شود.

```bash
git log --oneline ff7181ca..d9819c5c
git log --oneline d9819c5c..ff7181ca
git diff --name-status 86cff18b d9819c5c
git diff --name-status 86cff18b ff7181ca
```

### توالی پیشنهادی

**A** — کوتاه‌ترین مسیر، بررسی نسخهٔ پذیرفته‌شدهٔ `ff7181ca` در محیط ادغام ایزولهٔ جدا با مجوز مالک است. پیش از ادغام، دامنهٔ ۱۰۰ commit، رفع تعارض، schema و regression مشترک را تأیید کنید. تغییرات محلی ۱C خارج از این نسخه‌اند. **B** — پس از تکمیل و پذیرش ۱C و مجوز commit، همان بررسی‌ها روی SHA جدید همراه گیت [پذیرش ۱C](ACCEPTANCE_PORTAL_PHASE1C.md) انجام شوند. ادامهٔ Phase 1C شرط گزینهٔ A نیست. هر دو مسیر نیازمند ثبت SHA نهایی و تأیید مستقل مالک هستند.

در محیط ادغام پس از مجوز، `check`، `makemigrations --check --dry-run`، `showmigrations order workflow files extra_data inquiry pcba transportation` و `migrate --plan` بررسی شوند. نصب و ارتقا فقط در QA ایزوله. گیت مشترک شامل آزمون‌های [ماتریس](TEST_MATRIX.md#ph1c-release-01)، کنترل دسترسی و خروجی کامل فهرست، فیلتر پرداخت و forecast، لینک Packing، پیش‌نمایش GIO، فروش و تقویم و مرور عملی بخش‌های درگیر است. فهرست runtime از diff نسخهٔ یکپارچهٔ تأییدشده با نسخهٔ نصب‌شده استخراج شود. فقط source، template، static، ترجمه و migration لازم منتشر شوند. فایل‌های محلی Docker، QA، SQL، log، تست و اسناد از بستهٔ runtime خارج‌اند.

### شواهد خواندنی production پیش از تصمیم مالک

۱. شناسهٔ image و digest واقعی، SHA نصب‌شده، مسیرهای mount مؤثر source و template برای تمام پردازه‌ها و فهرست نسخه‌های نصب‌شده را بدون اطلاعات محرمانه ثبت کنید. در مخزن Django 4.2، django-ajax-datatable 4.4.5، jdatetime 4.1.1، Pillow 10.0.0 و defusedxml 0.7.1 دیده شدند.
۲. مسیر انتشار و پاسخ HTTP نسخهٔ static، JS و `/static/lang/<lang>.json`، proxy و cache را تطبیق دهید. مسیر ماندگار media و دسترسی فایل‌ها، وضعیت migrationها و triggerهای تاریخچه، وضعیت policy و مسیر مجاز refresh را از شواهد موجود بررسی کنید.
۳. روش توقف و راه‌اندازی امن پردازه‌ها با همان image، health check و ترتیب بازگردانی source و static را ثبت کنید. آمادگی نسخهٔ پشتیبان هماهنگ DB و media، نسخهٔ قبلی و آزمون restore را تأیید کنید. وجود دادهٔ جدید در 0149 و 0150 مانع rollback مخرب است. سازگاری بدون build فقط در سطح مخزن بررسی شده است. شواهد واقعی production و مجوز انتشار هنوز لازم‌اند.

### پیگیری پس از تصمیم سرپرست

منبع فیلتر تعیین شد و تغییرهای ۱C روی worktree آمادهٔ بازبینی‌اند. ارزیابی Git بالا با تطبیق دوبارهٔ دو remote معتبر است. ۱۵ مسیر مشترک محل بازبینی هستند و تعارض قطعی فقط پس از بررسی نسخهٔ یکپارچه معلوم می‌شود.

۱. مالک فهرست کامل commitها و ۲۵۳ مسیر feature را با فرمان‌های بالا تأیید کند. دامنه شامل اصلاحات قالب، مالی، حجم، کارتن، ترجمه، وضعیت HTTP و audit؛ milestoneها، ledger، شواهد حمل و رسید؛ برنامه‌ریزی و تجمیع GIO/Packing؛ فاکتور و پیش‌فاکتور؛ مرکز، نماهای شخصی، داشبورد و بهینه‌سازی؛ تقویم‌ها و history؛ دسترسی، لینک‌ها، پیشنهاد و کامنت، مهاجرت‌ها، تست و اسناد است. گزینهٔ B به این مجموعه تغییرهای ۱C را پس از تأیید و commit جدا اضافه می‌کند.
۲. در checkout مستقل QA پس از مجوز، ترکیب دسترسی عمومی، import و URLها، query و خروجی کامل پرداخت/forecast، برند، GIO preview، لینک‌ها، منو، فروش و ترجمه را بررسی کنید. بررسی مستقل graph، نصب clean و ارتقا از نسخهٔ مقصد شامل 0147 تا 0150 و 0014 تا 0016 لازم است. trigger و rollback غیرمخرب روی نمونهٔ مصنوعی بررسی شوند.
۳. [گیت فنی و عملی](ACCEPTANCE_PORTAL_PHASE1C.md) روی نسخهٔ ادغام‌شده اجرا شود. برای گزینهٔ B همان مجموعهٔ ادغام شامل تمام متدهای `PackingProposalTests` است. در این نسخه تست‌های متمرکز را دوباره جداگانه اجرا نکنید. گزینهٔ A هنوز در صورت فوریت و تأخیر پذیرش ۱C مزیت زمانی دارد. اگر گیت ۱C پیش از آماده شدن محیط ادغام تمام شود، گزینهٔ B یک دور ادغام و انتشار می‌خواهد.

### PH1C-RELEASE-CLOSEOUT-01

اولویت مالک اکنون ادغام کل نسخهٔ پذیرفته‌شده پس از تأیید دامنه است. گزینهٔ انتشار مستقل ۱A و ۱B فقط در صورت تصمیم جدید مالک مطرح می‌شود. دو remote و مبنای مشترک دوباره تأیید شدند. [برنامهٔ ایزوله، فهرست دامنه، آزمون و شواهد انتشار](INTEGRATION_PORTAL_PHASE1C.md) جایگزین دستورهای پیشین ادغام است. محیط قبلی، پایگاه‌های QA، سرویس‌ها و backup دست‌نخورده می‌مانند. نسخهٔ production، ادغام و دستورات QA **NOT RUN — OWNER EXECUTION REQUIRED** هستند.

### PH1C-GIT-CHECKPOINT-01

مجوز مالک فقط یک commit محلی است. تمرین، ادغام و استقرار انجام نشده‌اند. فضای آزاد و بودجهٔ موقت تمرین در [راهنمای ادغام](INTEGRATION_PORTAL_PHASE1C.md) ثبت شده‌اند. تغییر pinهای qrcode، build و نصب dependency در دامنهٔ این checkpoint نیست.

## INT-MEJOMBA-01-FIX-01

The checkpoint and proposed rehearsal instructions above are historical. The staged isolated tree requires a separate target checkout for the upgrade baseline. Use the reviewed owner script in the private lab only after approval. Keep separate PostgreSQL databases, private media, disabled automatic scheduling and no external sends. Review existing image identity, actual QR generation and print scans before any dependency decision. No-build deployment remains mandatory. **NOT RUN — OWNER EXECUTION REQUIRED**. [Integration review](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01)

## INT-MEJOMBA-01-FIX-02

The [FIX-02 runbook](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) supersedes both previous rehearsal command sets. The fresh test database must disappear after each suite. Require the browser handshake and teardown, separate synthetic fixture action, archived upgrade evidence and read-only performance capture before portal startup. Keep the installation and upgrade targets separate. Record actual image compatibility before the qrcode maintenance decision. No-build deployment and independent owner approvals apply. **NOT RUN — OWNER EXECUTION REQUIRED.**

## INT-MEJOMBA-01-FIX-03

The [Baseline recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-03) procedure supersedes the initial provisioning command for this lab. Require the read-only initial-state checks and explicit `BASELINE` confirmation. Preserve the existing volume and stop on prior evidence, a changed catalog or a stopped service. Review the baseline artifacts and gate before any further action.

## INT-MEJOMBA-01-FIX-04

The [Inherited drift and owner procedure](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-04) supersedes the earlier seven-migration upgrade plan. Only the pinned baseline may replay historical migrations after the exact four-operation comparison. The integrated upgrade requires ten forward migrations, strict model checks, owner review of three `sqlmigrate` outputs, matching fingerprints and separate confirmation. Stop on any corrective data or schema SQL. Preserve existing rows and the lab volume. The clean database and full technical and manual gates remain required.

## INT-MEJOMBA-01-FIX-05

The [QA gate corrections](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-05) retain the FIX-04 baseline and upgrade procedures. Require the exact field definitions, a fresh database and explicit confirmation. Review the complete SQL from each dedicated command stream. Empty output, command failures or any unexpected SQL block upgrade. Stop at the baseline gate for review.

## INT-MEJOMBA-01-FIX-06

The [Regression recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06) replaces earlier baseline commands for the existing lab. Verify the old gates and exact test-only and documentation delta, live database inventories and test teardown. Preserve the failed pair and original gate hashes. Require fresh dedicated test databases for focused and combined runs. A mismatch blocks reuse pending separately authorized database verification.

## INT-MEJOMBA-01-FIX-07

The [Recovery guard](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-07) accepts the exact active and archived fixture and performance helpers as regular files. Reject symlinks and later-stage evidence before revalidating the existing lab. Preserve the FIX-05 gates and failed pair.

## INT-MEJOMBA-01-FIX-13

The owner deferred manual checks to the [post-merge private system](INT-MEJOMBA-01-PORTAL.md). The following conditions describe the historical synthetic rehearsal. The FIX-13 validator checks the final report and the original post-fixture reference. Require the exact staged tree, no concurrent runners, unchanged fixtures, same local date, isolated databases, media and pinned image. Use only the loopback proxy with no build or pull. Check report reads before manual writes. Keep the existing private archives. Do not start a second portal or repeat successful suites. No new schema, seed or worker operation is needed. The earlier FIX-07 recovery and FIX-02 portal sequence are historical. For the second system, verify the backup and media checksums, prove restore, isolate every database and external endpoint, inspect the actual migration plan and compare existing records before and after the approved upgrade. Use the existing image without a build. See [Integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13) for the remaining release gates.

## PROD-FORECAST-READY-02

**Owner-only operational inspection.** This is separate from the [coverage command and test gate](PROD-FORECAST-READY-02.md). Retain only aggregate results and approved configuration facts. Do not output raw environment values, process arguments, task payloads, database credentials or private records.

1. **Restore and isolation.** Confirm the approved backup, matching media inventory, timestamps, checksums, isolated restore and tested recovery point. Check each database alias, cache, storage and endpoint privately. Verify a read-only role, blocked external traffic, separate private credentials, workers/Beat stopped and automation off on the restore. Identify its source SHA and graph. Keep the dedicated test database separate.
2. **Existing image and mounts.** Verify the current deployed SHA and image ID/digest for every replica. Compare the installed package set and import compatibility to the approved image. The tracked Compose file binds `.:/app` for web, worker and combined worker/Beat. Confirm effective source, working directory, nested mounts, templates, translations, served static hashes, proxy/cache and persistent media. Match in-container file hashes to the approved deployment inventory. A baked-only source path or incompatible image blocks the no-build route. No new build, pull or configuration change is authorized.
3. **Existing services.** Verify the actual worker subscriptions and registered tasks `order.scheduling.drain` and `order.scheduling.daily`, the broker and result backend, routing, active flags and timezones. Check the effective scheduler and all processes for one Beat, including embedded worker Beat. Inspect enabled database rows and settings definitions for duplication, alternate names, wrappers, overrides, queue and next due time. Compare with `workflow-forecast-drain` every 60 seconds, default 200, and `workflow-forecast-daily` at 02:00 Celery time. Disabled automation removes settings definitions but existing database rows may persist.
4. **Schema.** Review the entire migration plan and installed graph against the actual source version. Check Workflow 0011–0016, Order 0145–0151, nine `wf_sched_guard`, two `wf_sched_link_guard`, five `ord_alloc_capture` and the ledger `ord_alloc_guard` against their definitions. The ten forward migrations and 23 enabled triggers in the rehearsal describe that baseline only. Stop on any unexplained difference.
5. **Policy and stock.** Verify the configured central stock ID against operational records. Review both published effective `central-arrival` policies and all current pins. Compare stage timings, rule priorities, transport paths, lead times, exact calendar links, timezones, official batch coverage, exceptions and working-day overrides over the actual forecast horizon. Check Iran Friday off, independent customs days, China holidays and make-up days, and continuous transport. Review missing, partial and legacy evidence separately. No reseed, publication or upgrade is authorized.
6. **Activation boundary.** Inspect both sweep populations, unfinished closed and cancelled orders, Packing scope, delayed retries, orphans and pending policy upgrades. The flag affects both workflows. Require the owner's scope decision and verified throughput and recovery before any global activation. Record the approved same-image restart and rollback procedure, including preservation of operational writes, forecasts and media.

Use actual service names and the approved project for the following inventory. Inspect all replicas. Keep results private.

```bash
docker compose config --services
docker compose ps --services --status running
for service in web celery celerybeat; do
  for container in $(docker compose ps -q "$service"); do
    docker inspect --format '{{.Name}} {{.Image}} {{.Config.WorkingDir}} {{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} rw={{.RW}} {{end}}' "$container"
    docker image inspect --format '{{.Id}} {{json .RepoDigests}}' "$(docker inspect --format '{{.Image}}' "$container")"
    docker exec "$container" python -m pip check
    docker exec "$container" sha256sum /app/_keenthemes/settings.py /app/_keenthemes/celery_main.py /app/order/tasks.py /app/order/scheduling_queue.py /app/order/forecast_service.py
  done
done
docker compose exec -T celery celery -A _keenthemes inspect registered
docker compose exec -T celery celery -A _keenthemes inspect active_queues
```

Celery inspection uses the existing control channel. Inspect the running services only under owner authorization. Run schema and data inspection exclusively on the isolated read-only restore.

```bash
python manage.py showmigrations workflow order django_celery_beat
python manage.py migrate --plan
python manage.py audit_workflow_scheduling --order-coverage
python manage.py shell <<'PY'
from django.conf import settings
from django.db import connection, transaction
from django.db.models import Q
from django.contrib.contenttypes.models import ContentType
from django_celery_beat.models import PeriodicTask
from order.scheduling_queue import sweep_candidates
from order.scheduling_rules import POLICY_CODE
from workflow.scheduling.history import policy_snapshot
from workflow.scheduling.models import WorkflowSchedulePolicy
from workflow.scheduling.policies import select_policy
from workflow.scheduling.policy_calendars import validate_linked_calendars
from _keenthemes.celery_main import app

with transaction.atomic():
    with connection.cursor() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        c.execute("SELECT tgrelid::regclass,tgname,tgenabled FROM pg_trigger WHERE NOT tgisinternal ORDER BY 1,2")
        print('Triggers', c.fetchall())
    print('Automation, timezones, central stock', settings.WORKFLOW_SCHEDULING_AUTO_ENABLED,
          settings.TIME_ZONE, app.conf.timezone, settings.SEPIDAR_CONST_DATA.get('central_wh_id'))
    print('Forecast schedules', list(PeriodicTask.objects.filter(
        task__in=['order.scheduling.daily','order.scheduling.drain']
    ).values('name','task','enabled','queue','interval__every','interval__period',
             'crontab__hour','crontab__minute','crontab__timezone','last_run_at')))
    for key in ('order','packing'):
        ContentType.objects.get(app_label='order', model=key)
        effective = select_policy(key, POLICY_CODE)
        print('Effective', key, effective.pk if effective else None)
        candidates = sweep_candidates(key)
        print('Sweep', key, candidates.count())
        if key == 'order':
            print('Closed or cancelled candidates', candidates.filter(
                Q(is_over=True) | Q(cancel=True) | Q(sales_admin_cancel=True) |
                Q(last_work_flow__current_state_name='مرحله نهایی')
            ).count())
        for policy in WorkflowSchedulePolicy.objects.filter(workflow_key=key,code=POLICY_CODE,status='published'):
            validate_linked_calendars(list(policy.calendars.all()))
            data = policy_snapshot(policy)
            print('Policy', key, policy.version, data['unknown'], data['stages'], data['transitions'])
            for cal in data['calendars']:
                print('Calendar', cal['code'], cal['timezone'], cal['weekdays'], cal['active'],
                      [(e['date'],e['working']) for e in cal['exceptions']])
            for code, version in data.get('central_calendars',{}).get('versions',{}).items():
                print('Link', code, version['code'], version['version_id'], version['version'],
                      version['holiday_mode'], [(b['start_date'],b['end_date'],b['completeness'])
                                               for b in version['batches']])
PY
```

The existing sweep selector uses Django's content-type lookup. Before inspecting candidates verify both existing content types on the isolated restore. A missing row must stop the inspection. The read-only transaction prevents insertion. The coverage audit itself uses explicit existing-row lookups.

### Isolated coverage test environment

For the targeted suite use [the owner technical gate](PROD-FORECAST-READY-02.md#owner-technical-gate) with [the runner](../../tools/run_forecast_coverage_qa.py). The runner generates an internal Compose network and fresh PostgreSQL, Redis and media volumes. It checks the read-only checkout bind, image IDs, database identity and test teardown. The original QA mount points to the earlier checkout. This lab has no published ports or portal listener. The Production inspection above remains separate. No runtime operation has been executed by the implementation agent.

## PROD-FORECAST-READY-03

Use the [staged private recovery and audit procedure](PROD-FORECAST-READY-03.md). The [host runner](../../tools/run_forecast_restore.py) and [inventory helper](../../tools/forecast_restore_inventory.py) are owner-only tools. The backup remains in place and the restore uses an isolated internal project and direct TAR `pg_restore`. The named PostgreSQL 19 bootstrap recovery permits reuse only after verified rollback and emptiness before the first restore. Otherwise the runner stops the verified failed project and starts a fresh one. No build, pull, migration without plan approval, external endpoints or worker activity. The one-command restore checks current free space and stops the private project at or below 6 GiB. It proceeds through verification and migration-plan review without preliminary prompts or size estimates. An empty plan leads to the read-only audits. No runtime gate has been executed by the implementation agent.

The owner’s original preflight stopped on external objects. The owner completed the TAR restore and foreign guard. Use the single resume command in the runbook for the historical migration assertion. The exact ten-step authorization supersedes the previous manual confirmation for this lab only. Verify the latest `foreign-guard-resume-*.log` and the audit reader logs. Preserve the original `foreign-guard.log` and the restored database. The gzip-compressed Custom archive is an alternative for later use only. The original server and mapping are excluded, and the stub has only loopback options. Do not query foreign data. Retain the private evidence and review the actual migration plan.

## PROD-FORECAST-READY-04

Use the [single owner command](PROD-FORECAST-READY-04.md#one-owner-command) on the already migrated private lab. Verify both effective policies, the two audits, the dry-run rollback and the twenty selected Orders. The restored database has no Packing documents. Retain the protected inventories and aggregate output. Do not retry a partial pilot by reseeding or recreating the lab.

## PROD-FORECAST-READY-05

The owner completed the [private validation](PROD-FORECAST-READY-05.md) for 837 remaining Orders and 10,284 total current revisions. Preserve the existing lab. Keep automatic scheduling off. Confirm both workflow populations, the central stock ID, the calendar mapping and holiday coverage before production activation. The previous daily selector included pre-trade Orders. See the corrected automatic scope below.

## PROD-FORECAST-READY-06

Use the [READY-07 release procedure](PROD-FORECAST-READY-07.md#no-build-production-rollout) and the [detailed owner commands](PROD-FORECAST-READY-06.md#no-build-owner-sequence), including the [read-only preflight](PROD-FORECAST-READY-06.md#d--existing-deployment-and-read-only-preflight), before any release decision. The private ten-step plan is a comparison baseline. Use the opt-in Hong Kong provisioning flag and separate reviewed customs imports from the Iranian national files. The earlier office-specific instructions are superseded. The owner-only lab runner checks closure evidence and previews explicit upgrades before publication to production is considered. It streams test names and results from the monitored private log and reports phase elapsed time. Attempt 03 passed the focused case and the 152-test suite with clean teardown. Attempt 04 accepted scope and calendar imports. The private policy resume completed in attempt 06 and is historical. The accepted run published the five versions and strict v2 pair, recorded all 857 paired previews, checked six sample upgrades and passed both audits. Keep the saved availability evidence. Use the [targeted owner command](PROD-FORECAST-READY-07.md#targeted-owner-validation) for the final policy on the same lab. The original clean command remains available for changed application sources. On failure retain the numbered attempt and inspect the printed path locally. Use the actual pending plan and existing mounted images. Keep the shared flag disabled during approved policy setup and explicit batches. Verify the two Beat rows and the static 10-job bound after startup and each restart. The previous 200-per-tick instruction is superseded. The task and CLI direct defaults remain 200. The earlier broad automatic selector description is historical. New pre-trade Orders without current history are excluded. Explicit manual sweeps still use the broader selector. The safe pause disables residual scheduling rows and retains pending jobs. Owner production evidence and approvals remain outstanding.

## PROD-FORECAST-READY-07

The [final owner procedure](PROD-FORECAST-READY-07.md) uses the existing private lab with the five published registry versions. Require the two corrected tests and all 26 tests in one clean lifecycle before the sample and both audits. Clone the original unlinked v1 pair and configure the final version 3 directly. For a fresh production installation, link the initial drafts and publish only the approved pair. Preserve all earlier pins. The existing authorization, no-build deployment, approved ten-job limit, monitoring and pause sequence apply.

## PROD-FORECAST-READY-08

The [current owner procedure](PROD-FORECAST-READY-08.md) supersedes previous publication and checkout instructions. The private v3 sample and both audits passed. Preserve the existing lab and its checkout. Stop the affected test web, local Beat and worker before switching their live source mount. The production flag remains disabled through approved configuration and manual batches. Activation, monitoring and recovery reuse the existing services and ten-job drain.

## PROD-FORECAST-READY-09

The [installation command](README.md#prod-forecast-ready-09--scheduling-installation) supersedes manual creation of the initial calendars, imports and policies for the approved configuration. Keep the existing web image, mounted source, PostgreSQL schema, Celery and Beat. No rebuild or migration is introduced. Use the private system first. Production configuration and automation require separate owner authorization.

The existing active operator needs workflow permissions. Plan requires view_calendarversion, view_workflowschedulepolicy, add_calendardefinition and add_calendarversion. Apply additionally requires change_calendarversion, import_calendar_holidays, add_workflowschedulepolicy, change_workflowschedulepolicy, add_workflowcalendar, change_workflowcalendar, add_workflowstagetiming, change_workflowstagetiming, add_workflowtimingrule and add_workflowscheduletransition. Publication requires publish_schedule_calendar and publish_schedule_policy. An active authorized superuser can run all three modes.

Use the standalone command in the mounted application directory. In the tracked Compose project the equivalent owner invocation is

```bash
docker compose exec -T web python manage.py bootstrap_workflow_scheduling --username USERNAME --apply --publish
```

Without --apply, including --publish alone, inspect only. With --apply, missing drafts and datasets are staged. Links are materialized only when all five versions are published. Use --apply --publish for the complete operation. A fresh installation publishes v1 for both families directly. Existing compatible data is reused. Unsupported imports, overrides, additional calendar versions, incompatible policies or ambiguous drafts stop the operation for review. The command never replaces an existing dataset or edits published history.

The five versions include separate Iran and Iranian customs calendars, China, Hong Kong and continuous. China has 39 and 34 rows, Hong Kong 17 and 17, Iran and customs 26 and 27 each. China and Hong Kong cover 2026-01-01 through 2027-12-31. Iran and customs cover 2026-03-21 through 2028-03-19. Continuous requires no official data. The command verifies the bundled checksums and contiguous ranges through 2027-09-20. Check actual forecast consumption against these limits.

Configuration and the initial deployment audit share a transaction. An initialization failure rolls back the invocation. The existing coverage audit runs after commit in its own repeatable-read, read-only transaction. If that audit fails, the command reports the committed state explicitly. Investigate the error and rerun the identical command. Existing documents may still have missing forecasts because this operation does not enqueue or calculate any. Keep scheduling automation off pending the separate rollout decision.

On Windows, update the mounted source to the compatibility revision and rerun the preview before applying. Git now requests LF for the bundled calendar CSVs. Existing CRLF copies also work. A remaining checksum error requires comparing the named file with the reviewed source. Preserve existing batches and digests.

### READY-09 manual acceptance

No new UI. Use the separate authorized private portal after confirming the loopback binding http://127.0.0.1:19081. Record PASS, FAIL, BLOCKED or NOT RUN per case, including role, environment and date. The [full checklist](PROD-FORECAST-READY-07.md#manual-acceptance) covers existing screens and [warehouse regression](PROD-FORECAST-READY-06.md#manual-acceptance--ready-06).

1. Run the preview and verify no new rows. Publish with the owner command and verify five versions, eight imports, 213 holiday rows, two effective policies and both audit results. Repeat the command and compare identifiers, import digests, publication times, forecast counts and queue counts. Confirm no duplicates or changes to operational records.
2. As a viewer with workflow.view_workflowschedulepolicy, workflow.view_workflowforecast and document access open http://127.0.0.1:19081/workflow/scheduling/. Select the Order and Packing central-arrival policies. On /workflow/scheduling/<policy-id>/ inspect status, calendars, stage timing, rules, transitions and Unknown values. Check five linked versions, the CHN defaults, evidence guards, HKG rules and transport durations. Verify the viewer has no edit or publish controls.
3. Preview authorized CHN, HKG, missing, conflicting and missing-weight documents. Check the displayed status, arrival date, source and assumption notes. Require provisional dates for missing origin alone, confirmed HKG routing and incomplete affected routes for unsupported evidence and missing actual GIO weight. Reload and verify no writes or queue changes.
4. As an authorized Order viewer open http://127.0.0.1:19081/order/scheduling-center/?kind=order&milestone=complete_receipt&lifecycle=open&lang=en. Compare current dates, statuses, first and full readiness and History. Existing pins, initial dates and actual facts must remain. Repeat at English LTR 1440 px and Persian RTL 375 px. Check layout, access refusal and unchanged queue counts. Record absent fixtures as BLOCKED.
