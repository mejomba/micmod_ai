# بازبینی عملیاتی موتور زمان‌بندی — نقطه شروع: صف پیش‌بینی سفارش‌ها

## تصمیم کاربر — 2026-12-07

تست‌های 14A-P3.3 به تأیید کاربر رسیده‌اند (تعداد دقیق و skip اعلام نشده). توسعه قابلیت جدید در مبنای 0b749dfb9267551fc6aa23f627eeeaea77f77c59 متوقف شود. ابتدا سیستم از پایه درک و بازبینی گردد؛ ممکن است معماری، قواعد و امکانات قبلی با تأیید کاربر نیازمند اصلاح باشند. اولویت تکمیل پیش‌بینی سفارش‌ها از طریق بررسی صف refresh است. بعد از آن، بخش‌های دیگر به ترتیب مورد توافق کاربر بررسی می‌شوند. 14B/14C و Merge/Release فعلاً متوقف؛ پذیرش نهایی 14A، matrix، مرورگر و سایر شواهد باز همچنان باقی‌اند. بررسی کندی اولین فراخوانی (P3.1) نیز به تصمیم قبلی کاربر تعویق دارد. توقف توسعه کد به معنی خاموش‌کردن Worker یا Beat عملیاتی نیست؛ هیچ تغییر عملیاتی در این مرحله مجاز نشده است.

## ۱. قرارداد فعلی (خوانده‌شده از کد در مبنا)

- [صف](../../order/scheduling_queue.py) و مدل [WorkflowForecastRefresh](../../workflow/scheduling/models.py): یک job یکتا برای ترکیب workflow_key/object_id؛ reason، requested_at، available_at، attempts، last_error و latest_policy. صف persistent در DB است نه تاریخچه Forecast یا فقط پیام broker. صف و Forecast مستقل‌اند.
- [رویدادها](../../order/scheduling_events.py): هنگامی که WORKFLOW_SCHEDULING_AUTO_ENABLED فعال باشد، تغییرهای تحت پوشش در DB default بعد از commit enqueue می‌شوند؛ raw/bulk و crash پس از commit ممکن است به sweep نیاز داشته باشند. enqueue یک job موجود را coalesce می‌کند، زمان انتظار/attempts/error را reset می‌کند، trade_entry موجود را حفظ و latest_policy را OR می‌کند.
- [Sweep](../../order/scheduling_queue.py): sweep_candidates برای order شامل سفارش باز غیرحذف، غیرانبار، غیربازار، غیرلغوشده یا سند دارای Forecast جاری complete receipt غیرنهایی (برای رسیدگی به تغییر وضعیت) است؛ Forecast جاری actual در هدف complete receipt عموماً خارج sweep است. backfill صریح سفارش بسته دارای PackingItem فعال و والد Packing غیرحذف را نیز در نظر می‌گیرد و برای اسناد actual، وجود milestoneهای لازم را بررسی می‌کند. این شروط به معنی همه Orderهای جدول نیستند؛ سند بدون مرحله معتبر/لغوشده/انبار/بازار ممکن است اصلاً Forecast اولیه arrival نگیرد. استثنای unfinished برای اصلاح وضعیت باید حفظ شود. وجود رکورد milestone به معنی کامل یا معتبر بودن تاریخ آن نیست.
- enqueue_sweep به صورت پیش‌فرض هر دو kind را پوشش می‌دهد؛ workflow_key='order' در سطح تابع موجود است، batch 500 و ignore_conflicts، بدون reset backoff یا overwrite دلیل دقیق job قبلی. count تعداد candidate پردازش‌شده است، نه الزاماً job جدید. فقط latest_policy=True پرچم jobهای موجود را ارتقا می‌دهد.
- [پردازش](../../order/scheduling_queue.py): process_one در transaction، job آماده را با select_for_update(skip_locked=True) و ترتیب available_at/pk می‌گیرد. [recalculate](../../order/forecast_service.py) arrival و milestoneهای مستقل مرتبط را refresh می‌کند. Forecast actual ثبت‌شده در refresh عادی تغییر نمی‌کند؛ policy قبلی حفظ مگر ارتقای صریح. backfill گذشته را به عنوان پیش‌بینی واقعاً ثبت‌شده در گذشته جا نمی‌زند. حالت‌های incomplete/cancelled و بدون تاریخ ممکن است معتبر از نظر وضعیت باشند، نه پیش‌بینی تاریخ قابل استفاده.
- موفقیت پردازش (changed یا unchanged/skipped) job را حذف می‌کند؛ شکست محاسبه rollback و job را با attempts افزوده و last_error و available_at جدید نگه می‌دارد. backoff دقیقه‌ای min(1440, 2**min(attempts,10))، اولین retry دو دقیقه، سقف مؤثر 1024 دقیقه؛ حد نهایی retry در کد فعلی وجود ندارد. drain(limit=200) حداکثر limit تلاش روی jobهای آماده، نه تضمین تعداد Forecast ایجادشده؛ اگر job آماده نباشد می‌ایستد حتی اگر delayed باقی باشد.
- [Celery](../../order/tasks.py)، [_keenthemes/settings.py](../../_keenthemes/settings.py): flag خودکار پیش‌فرض false؛ task drain هر 60 ثانیه با limit پیش‌فرض 200 و daily enqueue_sweep('daily') در 02:00 timezone Celery. فعال‌بودن واقعی flag، worker، beat، scheduler و policy/migrations در نصب کاربر هنوز بررسی نشده است.

## ۲. تفاوت فرمان‌های موجود

| مسیر | رفتار |
|---|---|
| audit_workflow_scheduling | بررسی read-only guards، policy هر دو kind، شمارش صف pending/retrying/delayed و تعداد کل current forecasts؛ پوشش per-order یا per-milestone نیست |
| recalculate_workflow_forecasts --order-id ID --dry-run | پیش‌نمایش یک Order بدون ذخیره Forecast/صف؛ تراکنش و قفل خواندن select_for_update دارد، پس SQL read-only transaction نیست؛ خروجی CLI خلاصه arrival است |
| --sweep --dry-run / --backfill --dry-run | پیش‌نمایش candidate محدود (order سپس packing تا limit)، بدون درج صف یا drain؛ نماینده تمام دیتاست نیست |
| --order-id ID بدون dry-run | محاسبه مستقیم و ذخیره، نه افزودن job به صف؛ مجوز جدا لازم |
| --sweep یا --backfill بدون dry-run | enqueue هر دو kind و سپس drain صف مشترک تا limit؛ limit تعداد candidate درج‌شده را محدود نمی‌کند؛ backfill دامنه legacy گسترده‌تر دارد |
| --drain | پردازش صف موجود هر دو kind تا limit؛ jobهای delayed را دور نمی‌زند |
| enqueue_sweep('backfill', workflow_key='order') | تابع موجود برای enqueue محدود به نوع Order بدون drain صریح؛ فرمان عمومی فعلی گزینه kind/queue-only ندارد. فقط پس از بررسی دامنه و تأیید مجزا؛ Worker فعال ممکن است هم‌زمان مصرف کند |

فرمان manual recalculate/sweep/drain به flag خودکار وابسته نیست. گزینه --latest-policy در برنامه تکمیل عادی استفاده نشود مگر پس از تصمیم مستقل. هیچ دستور write در این سند اجرا نشده است.

## ۳. ترتیب بررسی و تصمیم‌گیری

1. درک مکانیزم و تثبیت دامنه «همه سفارش‌ها»: آیا همه Orderهای واجد شرایط عملیاتی، سفارش‌های بسته تاریخی دارای شواهد، milestoneهای ناقص و/یا لغوشده‌ها مدنظرند؟ تعریف دقیق و exclusions را با کاربر تصویب کنید. نوع packing به طور خودکار در دامنه هدف این مرحله فرض نشود. منظور از پیش‌بینی داشتن را از داشتن تاریخ معتبر جدا کنید.
2. خواندن وضعیت نصب: Migrationها، policy منتشرشده و نسخه، queue و Worker/Beat، شمارش وضعیت و backlog به تفکیک kind؛ بدون تغییر تنظیمات. اولین فرمان پیشنهادی روی محیط مجاز: python manage.py audit_workflow_scheduling. خروجی raw last_error یا شناسه/اطلاعات مشتری را انتشار ندهید.
3. طراحی audit پوشش Order بر اساس scope تأییدشده: تعداد کل/واجد شرایط، current arrival موجود/ناموجود، معتبر/actual/incomplete/cancelled، milestone missing، queued ready/delayed/retrying، فاقد مرحله/شواهد؛ گروه‌ها را بدون شمارش دوباره تعریف کنید. audit موجود این پوشش را نمی‌دهد. نتیجه شمارش اولیه هنوز موجود نیست.
4. dry-run نمونه‌های نماینده (باز، مراحل متفاوت، بسته legacy، داده ناقص و خطا) و مقایسه داده/محاسبه با انتظار کسب‌وکار؛ در صورت تفاوت ابتدا تحلیل و سپس تأیید اصلاح. محیط ایزوله، حد کوچک، توجه به locks. نتیجه تست سابق به معنی صحت داده واقعی نیست.
5. بعد از تأیید دامنه/preview/ظرفیت Worker و backup، تصمیم جدا درباره enqueue محدود Order (عادی یا backfill)، روش کنترل Worker و batchها. بدون تغییر تاریخ واقعی، Sepidar، policy یا guard history. قبل از write، طرح اجرا و بازگشت تأیید شود.
6. بررسی drain، موفق/unchanged/failed، تأخیر retry و علت خطاها؛ پس از تکمیل، دوباره audit coverage. صف خالی به تنهایی معیار پذیرش نیست؛ برای هر سند واجد شرایط باید نتیجه جاری معتبر یا علت دقیق نبود/نامعلوم بودن پیش‌بینی مشخص شود. از ساخت تاریخ حدسی یا بازنویسی actual برای تکمیل صوری خودداری کنید.
7. سپس بازبینی نتایج پیش‌بینی، policy/calendar، milestoneها، نمایش در سفارش و GIO/Packing، مرکز زمان‌بندی و داشبوردها؛ ترتیب و هر تغییر با کاربر توافق شود. 14B/14C بعد از بازبینی و تأیید مجدد، نه خودکار.

## ۴. وضعیت

- تأیید تست P3.3: گزارش کاربر.
- اطلاعات واقعی DB، count صف، coverage و وضعیت Worker/Beat: هنوز دریافت نشده.
- این مرحله فقط مستندات؛ نه migration، نه backfill، نه enqueue/drain، نه تغییر کد/تنظیمات/سیاست و نه merge.
- مبنای پشتیبان: backup/pre-review-pause-20261207-0b749df.
