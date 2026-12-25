# پذیرش نهایی داشبورد عملیاتی 14A — P3.3

مبنا: e488f0ac30c62a0a988e8a03a68bb722763403a7. تست‌های P3.2 به تأیید کاربر رسیده‌اند؛ تعداد پاس/اسکیپ اعلام نشده است. این سند چک‌لیست ثبت شواهد است، نه اعلام پذیرش کامل. اولین فراخوانی (P3.1) طبق تصمیم کاربر تعویق؛ زمان آن ثبت می‌شود ولی شرط عبور فعلی نیست. Release Gate کل موتور جداست.

## وضعیت شواهد و معیار عبور

| مورد | وضعیت در زمان آماده‌سازی | شواهد لازم |
|---|---|---|
| P1/P2 تست و benchmark دستی/خودکار | تأیید کاربر | ROADMAP؛ warm P2 649.10ms، JIT on/off و plan false |
| P3.2 تست ابزار matrix | تأیید کاربر | اعلام موفقیت؛ تعداد دقیق نامعلوم |
| P3.2 اجرای واقعی matrix | باز؛ خروجی دریافت نشده | JSON خلاصه/سناریوها، role و حجم داده غیرحساس، warm <2000ms |
| P3.3 populated parity | باز | سه تست جدید و کل suite مرکز/داشبورد |
| Django check و migration dry-run | باز | نتیجه فرمان‌ها؛ بدون migration جدید در P3.3 |
| مرورگر واقعی و Excel | باز | نتیجه سناریوهای زیر، نسخه مرورگر و نقش |
| P3.1 cold latency | deferred-by-user | خارج gate فعلی، نه resolved |
| پذیرش نهایی 14A | باز | تأیید صریح کاربر پس از شواهد یا تصمیم مستند درباره موارد باز |

## ۱. فرمان‌های محلی

فقط روی محیط ایزوله آزمایشی؛ قبل از اجرای تست‌های وسیع، سرویس‌های خارجی (از جمله Sepidar) را mock/isolated کنید. هیچ تغییر production، Migration، Seed، backfill یا merge لازم نیست.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test order.test_scheduling_matrix order.test_scheduling_jit order.test_scheduling_dashboard order.test_scheduling_center order.test_scheduling_center_sales order.test_scheduling_center_trade order.test_scheduling_center_management order.test_scheduling_center_live order.test_scheduling_center_saved order.test_scheduling_center_performance order.test_scheduling_center_completion -v 2
python manage.py benchmark_scheduling_matrix --username YOUR_BROAD_USER --comparison-username YOUR_LIMITED_USER --repeat 3
```

خروجی check/makemigrations در پروژه دارای drift قبلی باید با مبنا مقایسه شود؛ migration unrelated تولید نکنید. اگر تست PostgreSQL مربوط به jit skip شود، رفتار آن پذیرفته نشده است. گروه‌های دیگر موتور و عملیات طبق TEST_MATRIX برای رگرسیون و Release Gate باقی‌اند. اگر نیاز به اجرای مجدد فقط سه تست پذیرش است، از نام روش‌های زیر با prefix `order.test_scheduling_dashboard.SchedulingDashboardTests.` استفاده کنید:

- test_acceptance_order_populated_matrix_and_scope
- test_acceptance_packing_populated_matrix_and_scope
- test_acceptance_live_and_review_exports

## ۲. ماتریس نماینده

حساب‌ها را با نقش و مجوز واقعی انتخاب کنید؛ 403 مورد انتظار را به‌عنوان کنترل دسترسی، نه benchmark موفق ثبت کنید. اگر محدودیت نوع سند وجود دارد برای نوع مجاز نمونه موفق بگیرید. 400 را با علت (فیلتر یا cap) بررسی کنید؛ قبول خودکار نیست. هدف فعلی تمام warm repeats <2000ms برای سناریوهای مجاز همان dataset (نه SLA) و scoped_jit_verified=true در نشست JIT on؛ اگر JIT از ابتدا off باشد verification جدا لازم است. first_ms گزارش شود ولی پذیرش cold latency تعویق است.

برای هر kind حداقل نمونه‌ای با planned و actual غیرخالی انتخاب کنید. اگر complete_receipt خالی است، milestone معتبر دیگر دارای داده انتخاب کنید؛ CLI امکان --order-milestone و --packing-milestone دارد. از افزودن forecast/داده ساختگی به محیط عملیاتی پرهیز کنید. نقش‌ها، حجم تقریبی داده و محیط را بدون نام مشتری/SQL/شناسه سند ثبت کنید. JSON ماتریس حاوی شمارش‌های aggregate است. نتایج ابزار جایگزین بررسی دقیق محتوای گزارش/مرورگر نیست.

## ۳. مرورگر واقعی — پذیرش عملی

با نشست واقعی در پرتال آزمایشی؛ هیچ تغییری در داده‌ها لازم نیست. نتایج را pass/fail/not-run و توضیح ثبت کنید.

| شناسه | اقدام | انتظار |
|---|---|---|
| B01 | از مرکز وارد داشبورد؛ Order و Packing؛ fa/en | صفحه مجاز، جهت rtl/ltr و لینک بازگشت درست؛ نوع غیرمجاز 403 |
| B02 | بازه 7/14/30 و day/week، milestone معتبر هر kind | مرز شامل امروز، bucket آخر کوتاه، Planned و Actual مستقل |
| B03 | فیلتر transport/search/supplier مجاز؛ حالت خالی و populated | فیلترها اثر درست؛ جدول خالی بدون خطا، مقدار نامعلوم جدا از صفر |
| B04 | همه اسناد و لینک bucket (حتی صفر) | همان kind/milestone/date/filter/scope؛ count و اعضا با کارت/ردیف برابر |
| B05 | کارت‌های live و reviews | معنای عملیاتی درست، scope مستقل و cohort هم‌پوشان بدون جمع اشتباه |
| B06 | از مرکزِ drill-down خروجی Excel با ستون document | همان تعداد و همان اسناد مجاز (نه صرفاً تعداد) برای planned/actual/live/reviews و حالت خالی |
| B07 | حساب محدود، تغییر kind/URL مستقیم به نوع غیرمجاز | عدم افشای سند خارج scope، 403 برای نوع غیرمجاز؛ Packing طبق مجوز instance واقعی |
| B08 | فیلتر نامعتبر / cap در محیط تست | 400 و عدم نمایش نتیجه ناقص؛ عدم دورزدن با Excel |
| B09 | بررسی Network و responsive/RTL | لینک‌ها و submit GET درست؛ عدم خطای JS یا درخواست تغییر داده؛ no-store؛ در اندازه موبایل و دسکتاپ قابل استفاده |

تست cap واقعی روی مجموعه بزرگ اختیاری و فقط محیط آزمایشی؛ fixture تست Django با patch سقف کافی برای regression خود cap است، اما آزمون مرورگر اجرا نشده را not-run ثبت کنید. سرعت مرورگر/شبکه با total_ms فرمان CLI یکسان نیست. P3.1 عمداً بررسی نمی‌شود؛ از تغییر Template/Layout/Context Processor/JIT scope خودداری شود.

## ۴. ثبت نتیجه نهایی

```text
SHA:
PostgreSQL / Django / browser:
نقش‌ها و حجم داده (بدون اطلاعات حساس):
Django check:
makemigrations dry-run:
test command, ran/pass/fail/skip:
matrix completed/denied/400/warm_target_met/jit_verified:
planned/actual populated (order/packing):
B01..B09 pass/fail/not-run:
موارد باز و تصمیم کاربر:
14A acceptance: pending / accepted / accepted with explicit exceptions
```

این نسخه بسته پذیرش را آماده می‌کند؛ شواهد اجرای واقعی P3.3 و JSON ماتریس هنوز دریافت نشده‌اند. ورود به 14B بعد از تأیید صریح کاربر یا تصمیم مستند درباره معیار باز است؛ Merge و Release Gate جدا هستند.

## به‌روزرسانی وضعیت — 2026-12-07

کاربر موفقیت تست‌های P3.3 را تأیید کرد؛ تعداد دقیق و skip اعلام نشده. شواهد matrix واقعی، check/migration dry-run و مرورگر هنوز دریافت نشده‌اند. پذیرش عملیاتی کامل باز است. توسعه 14B/14C و Release/Merge به دستور کاربر متوقف و بازبینی از ابتدا با [صف پیش‌بینی سفارش‌ها](REVIEW_ORDER_FORECAST_QUEUE.md) آغاز می‌شود. P3.1 همچنان تعویق. این تصمیم جایگزین برنامه ورود مستقیم به 14B است.
