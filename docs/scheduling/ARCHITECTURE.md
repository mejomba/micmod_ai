# معماری، قراردادها و قواعد غیرقابل نقض

[مرجع اصلی](README.md) | [قواعد توسعه](DEVELOPMENT.md) | [ماتریس آزمون](TEST_MATRIX.md)

## ۱. مرزبندی معماری

```mermaid
flowchart TD
    A["Operational facts: Order / GIO / Packing / receipts"] --> B["Adapters / evidence / allocation ledger"]
    P["Versioned policy / calendars / rules"] --> E["Generic scheduling engine"]
    B --> E
    E --> H["Append-only Forecast revisions / steps / anchors"]
    A --> Q["Post-commit invalidation / refresh queue"]
    Q --> W["Worker / beat / explicit command"]
    W --> E
    H --> R["Scoped read models"]
    B --> R
    R --> U["Order / history / Quick planners / invoice / quotation / centre"]
```

| لایه | محل و مسئولیت |
|---|---|
| موتور عمومی | [engine.py](../../workflow/scheduling/engine.py)، [configuration.py](../../workflow/scheduling/configuration.py)، [registry.py](../../workflow/scheduling/registry.py)، [scheduler.py](../../workflow/scheduling/scheduler.py)؛ محاسبه تقویم، قواعد، مسیر و سناریو بدون وابستگی به قواعد اختصاصی سفارش |
| مدل و سیاست | [models.py](../../workflow/scheduling/models.py)، [policies.py](../../workflow/scheduling/policies.py)، [write_scope.py](../../workflow/scheduling/write_scope.py)؛ نسخه‌بندی، نشر، حفاظت از تنظیمات |
| تاریخچه | [history.py](../../workflow/scheduling/history.py)، [history_values.py](../../workflow/scheduling/history_values.py)؛ ذخیره revision، اجزا، شواهد و fingerprint |
| Adapterهای عملیاتی | [scheduling_adapters.py](../../order/scheduling_adapters.py)، [scheduling_rules.py](../../order/scheduling_rules.py)، [scheduling_seed.py](../../order/scheduling_seed.py)؛ داده واقعی، سیاست اولیه و قراردادهای دامنه |
| محاسبه و Refresh | [forecast_service.py](../../order/forecast_service.py)، [scheduling_events.py](../../order/scheduling_events.py)، [scheduling_queue.py](../../order/scheduling_queue.py)، [tasks.py](../../order/tasks.py)؛ محاسبه کنترل‌شده خارج از مسیر گزارش |
| نقاط عطف و شواهد | [scheduling_milestones.py](../../order/scheduling_milestones.py)، [shipment_milestones.py](../../order/shipment_milestones.py)، [allocation_history.py](../../order/allocation_history.py)، [allocation_milestones.py](../../order/allocation_milestones.py) |
| نماهای خواندنی | [forecast_presentation.py](../../order/forecast_presentation.py)، [order_schedule_overview.py](../../order/order_schedule_overview.py)، [milestone_history.py](../../order/milestone_history.py)، [planning_read.py](../../order/planning_read.py) |
| برنامه‌ریزی | [gio_planning.py](../../order/gio_planning.py)، [packing_planning.py](../../order/packing_planning.py)، [consolidation.py](../../order/consolidation.py) |
| فروش | [supply_schedule.py](../../factor/services/supply_schedule.py)، [supply_schedule_read.py](../../factor/services/supply_schedule_read.py)، [quotation_supply_math.py](../../micmod_base/quotation_supply_math.py)، [quotation_supply_read.py](../../micmod_base/quotation_supply_read.py) |
| مرکز زمان‌بندی | [scheduling_center.py](../../order/scheduling_center.py)، [scheduling_center_views.py](../../order/scheduling_center_views.py)، فایل‌های `scheduling_center_sales/trade/management/invoice/lookup/render.py` (هرکدام با پیشوند کامل scheduling_center_) |

اصل وابستگی: رابط گزارش از سرویس شواهد و نسخه ذخیره‌شده می‌خواند، نه اینکه منطق موتور و تخصیص را دوباره پیاده کند. سیاست کسب‌وکار در موتور عمومی hardcode نشود؛ تغییر استاندارد از مسیر Policy انجام شود.

## ۲. سیاست، تقویم و تاریخچه

- واحد مدت در موتور فعلی روز است. شماره روز هفته مطابق Python (دوشنبه 0) است؛ تقویم کاری، تعطیلی/استثنا، timezone و ترتیب اجزای مدت از نسخه سیاست خوانده می‌شوند.
- قواعد typed با AND/OR/NOT، اولویت، replacement و addition، route alternatives/parallel و رفتار ورودی نامشخص باید با registry اعتبارسنجی شوند. تعارض هم‌اولویت یا مسیر/سناریوی مبهم نباید بی‌دلیل یک تاریخ قطعی تولید کند.
- سیاست‌های Order و Packing خانواده‌های جداگانه `central-arrival` هستند. همسان‌سازی خودکار سیاست‌های مشترک وجود ندارد. Forecast عادی نسخه قبلی خود را حفظ می‌کند؛ ارتقای نسخه فقط از مسیر مجاز و صریح.
- تغییر سیاست منتشرشده مستلزم Clone → Draft → Validation → Publish است. تقویم و قواعد نسخه قبلی باقی بمانند. انتشار و Refresh از سرویس کنترل‌شده استفاده کنند.
- واحد تاریخچه: content_type + object_id + target_stage + target_event. یک revision جاری برای هر خانواده؛ revision قبلی فقط می‌تواند is_current را از دست بدهد. حفظ اولین تاریخ غیرخالی، `initial_is_backfill`، داده ورودی، نسخه سیاست، علت، زمان محاسبه و اجزای مسیر الزامی است. fingerprint از تغییر بی‌معنی روزانه جلوگیری می‌کند؛ رخداد واقعی با timestamp محفوظ است.
- PostgreSQL از تاریخچه و سیاست‌های منتشرشده با trigger محافظت می‌کند. این حفاظت مجوز دور زدن سرویس، SQL مستقیم، TRUNCATE یا دستکاری توسط مدیر دیتابیس نیست.
- `as_of` زمان ارزیابی است، نه بازسازی خودکار وضعیت قدیمی داده‌های عملیاتی. نمایش تاریخچه باید بر snapshot ذخیره‌شده همان revision متکی باشد.
- actual > declared > calculated در شواهد معتبر؛ منبع ترکیبی به‌معنی اعلام کل سفارش توسط کاربر نیست. actual کامل دریافت عادی نباید با Refresh معمولی بازنویسی شود. بازگشت مرحله می‌تواند اعتبار فعلی milestone ورود/آمادگی را تغییر دهد؛ revision تاریخی محفوظ می‌ماند.
- اولین تاریخ شناخته‌شده با رسید کامل متفاوت است. مقدار نامشخص، تاریخ نامشخص و پیش‌بینی مشروط را صفر/قطعی تلقی نکنید. پیش‌بینی گذشته یا در صف Refresh در نماهای آتی مرکز و تأمین، آمادگی واقعی محسوب نمی‌شود. گزارش تاریخچه می‌تواند اطلاعات قدیمی را با برچسب نشان دهد.

## ۳. قرارداد شواهد عملیاتی

### Order / GIO / Packing

- `Order.final_item` و `final_quantity` مبنا هستند؛ item_trade در صورت وجود و سپس item؛ quantity_mac و quantity_trade طبق اولویت truthy مدل و سپس quantity. ارجاع سپیدار را صرفاً به‌خاطر زمان‌بندی تغییر ندهید.
- از سفارش حذف‌شده، لغوشده (از جمله sales_admin_cancel)، انباری یا بازار داخلی در گزارش عملیاتی سفارش خارجی استفاده نشود. دامنه گزارش‌های بسته/لغوشده، در صورت توسعه، جداگانه و شفاف باشد.
- ظرفیت ثبت فقط در مرحله مجاز واقعی و با ردیف/والد فعال، مقدار نهایی و محدودیت validator فعلی. ثبت GIO، ثبت Packing و آمادگی Packing سه مفهوم مستقل‌اند. پیش‌بینی مجوز ثبت نیست؛ POST باید مستقل از گزارش، قفل و اعتبارسنجی سرور را اعمال کند.
- مجموع GIO و Packing با aggregateهای جدا محاسبه شود؛ join ضرب‌کننده نسازید. ظرفیت فعلی و مقدار آتی غیرهمپوشان‌اند. مغایرت (مانند Packing > GIO یا GIO > سفارش، یا تفاوت legacy validator) نباید به ظرفیت قابل اعتماد تبدیل شود.
- رابطه مستقیم GIOItem → PackingItem وجود ندارد؛ FIFO در مسیر پیش‌بینی یک فرض است، نه اثبات تخصیص یا سهم مشتری. برای GIO واقعی با وزن ناقص/چند کاندید مبهم، تاریخ یا وزن قطعی نسازید.
- وزن kg و از کالای نهایی و همان منبع عملیاتی ItemWeight. مقدار دستی NULL یعنی خودکار، صفر صریح معتبر، وزن منفی/ناقص/نامتناهی نامشخص. مجموع شناخته‌شده و تعداد موارد نامشخص جدا نمایش داده شوند.
- ورود به حمل از transition معتبر Packing است، نه تاریخ قابل ویرایش یا تخصیص. ورود به انبار به‌تنهایی رسید انبار مرکزی نیست.
- رسید واقعی: انتقال عادی موفق به انبار مرکزی پیکربندی‌شده، receipt ID معتبر، sent_at و مقدار منطبق با ردیف. آسیب‌دیده، غیرمرکزی، ناموفق و legacy فاقد شواهد کافی نباید actual محسوب شوند.
- تاریخچه ورود مرحله از رویداد واقعی forward/back و قواعد legacy مستند؛ تغییر مسئول ورود جدید نیست. عدم تطابق وضعیت جاری با تاریخچه یا شواهد ناکافی = unknown. انتساب علت تأخیر به مسئول/تأمین‌کننده/حمل نیازمند شواهد جداگانه است.

### ثبت شواهد تخصیص

Migration 0147 ledger تغییرات مرتبط Order، GIO/GIOItem و Packing/PackingItem را در همان تراکنش (شامل bulk/raw) ثبت می‌کند. ledger append-only است. پیش از نصب trigger، زمان ایجاد قدیمی بازسازی نمی‌شود؛ before image اولین تغییر، اثبات زمان تاریخی نیست. گروه تراکنش و زمان نوشتن DB معادل ترتیب commit جهانی نیستند. شواهد ناسازگار، ناقص یا interleaved باید fail closed باشند. تغییر مقدار نهایی می‌تواند full milestone را دوباره باز کند؛ اولین رخداد واقعی تاریخی نباید جعل شود. Refresh هنوز وابسته به hooks و sweep است، حتی اگر ledger تغییر را ثبت کرده باشد.

## ۴. ماتریس نقاط عطف

برای تعریف واقعی target/event به `choices(kind, fa)` در milestone_history.py و MILESTONES در order_schedule_overview.py رجوع کنید. keyهای زیر allowlist رابط هستند؛ از string دلخواه برای target استفاده نکنید.

| سفارش (12 مورد) | مفهوم |
|---|---|
| trade_start | اولین ورود واقعی به بازرگانی |
| gio_stage_entry | ورود به مرحله پرداخت/GIO/Packing، نه ثبت GIO |
| first_gio_registration | اولین ثبت مستند GIO |
| full_gio_registration | پوشش کامل مستند GIO |
| first_packing_readiness | آمادگی اولین بخش از مقدار باقی‌مانده |
| full_packing_readiness | آمادگی کل مقدار باقی‌مانده |
| first_packing_registration | اولین ثبت مستند Packing |
| full_packing_registration | ثبت کامل مستند Packing |
| first_shipping | ورود اولین محموله به حمل |
| shipping_entry | ورود تمام مقدار به حمل |
| first_receipt | اولین رسید مرکزی مستند یا تاریخ مشروط |
| complete_receipt | رسید کامل مرکزی، نه موعد تحویل مشتری |

Packing فقط shipping_entry، first_receipt و complete_receipt دارد. ثبت واقعی و ظرفیت مشاهده‌شده را با تاریخ احتمالی عملیات مخلوط نکنید. تاریخ پیش‌بینی ثبت Packing بدون قاعده کسب‌وکار مصوب تولید نشود.

## ۵. قرارداد فروش و حفاظت داده

- فاکتور فعال ثبت‌نشده در سپیدار و ردیف ذخیره‌شده. رزرو معتبر + آخرین snapshot محلی موجودی با درنظرگرفتن رقابت تمام ادعاهای فعال. موجودی gross، موجودی آزاد یا رزرو قطعی نیست. موجودی از Sepidar در GET خوانده نشود.
- تخصیص `FactorItemSupplyLocation` باید با کالا، مقدار، منشأ و سند مجاز تطبیق داشته باشد؛ تبدیل reserve و منشأ foreign/market یک سهم را دوبار حساب نکند. `wh_receipt_quantity` فقط با شواهد رسید و سهم صریح معتبر؛ کل رسید سفارش مشترک به یک مشتری نسبت داده نشود.
- برای پیش‌بینی سهم باقی‌مانده، پوشش معتبر همان مقدار و Forecast جاری لازم است. تاریخ در صف/گذشته/ناقص یا اختلاف تخصیص = نامشخص. سفارش بازار بدون lead معتبر تاریخ ساختگی ندارد. legacy-only، posted، cancelled و ناسازگار در محدوده پشتیبانی فعلی نیستند.
- در Quotation فقط `FactorItem.qi` با تطبیق کالا و مشتری و سهم صریح اعتبار تخصیص می‌دهد؛ `Order.qi` ارتباط اطلاعاتی است. داده سایر فاکتورها صرفاً برای reconciliation و بدون افشای جزئیات.
- سناریوی پیش‌فاکتور برای مقدار تخصیص‌نیافته بدون سفارش مرتبط: استعلام فعال/منتخب معتبر، lead صریح (صفر معتبر، بازه روز/هفته با حد بالا)، روش حمل یکتا و Policy منتشرشده. زمان‌بندی مشروط با موتور pure و بدون ساخت سند یا revision. عدم قطعیت ورودی = unknown.
- فیلترهای فروش مرکز بر ارتباط مجاز دلالت دارند نه مقدار سهم. ترکیب invoice و quotation باید بر همان claim منطبق شود. creator سند معادل کارشناس فروش نیست.
- صلاحیت سند + مجوز مدل + مجوز Forecast برای مرکز و history. MAC همان محدودیت buy/pay، Packing مجوز instance و گروه‌های معتبر، فاکتور/پیش‌فاکتور scope مستقل. مجوز گزارش به معنای مجوز عملیات نیست. هیچ لینک/نام/مقدار سند سایر مشتریان یا قیمت خرید نامجاز در گزارش، AJAX، Excel و Autocomplete قرار نگیرد.

## ۶. قرارداد گزارش و رابط کاربری

- مرکز: `/order/scheduling-center/`، تب order/packing/invoice؛ 50 ردیف در صفحه، Excel حداکثر 10,000 ردیف؛ گزارش invoice و بررسی تاریخچه مرحله فعلاً حداکثر 500 کاندید و 400 صریح به‌جای truncation. جزئیات تأمین فاکتور batch حداکثر 100 row ID.
- کارت‌های آماری بر base فیلتر و facet روی آن؛ همپوشانی 3/7 روز عمدی است. در مرکز تاریخ معتبر آتی از امروز تا today+N شامل مرزهاست. ستون‌ها و فیلترها allowlist نوع سند؛ کارت/جدول/export از همان دامنه و داده استفاده کنند. Excel رشته عملیاتی را text کند تا formula injection رخ ندهد.
- نمای مدیریتی مدت حضور را از ورود واقعی، استاندارد را از نسخه policy پین‌شده همان دوره، قواعد معلوم و تقویم آن می‌گیرد. استاندارد با سناریوی مبهم یا policy restart قابل مقایسه نیست؛ duration جمع اجزای تقویم‌های ممکن، age و excess روز تقویمی هستند. خلاصه مرحله فقط انتخاب نهایی، mean/max از age معلوم، تعداد unknown جدا، اسناد بسته خارج.
- FA/EN، راست/چپ‌چین، تاریخ نمایش شمسی/ISO؛ native date filter فعلاً میلادی با برچسب صریح؛ عددها و جدول فشرده و وسط‌چین. تغییر زبان از Dason-language، portal_scheduling_language و dason:language-changed؛ از دست دادن فیلتر یا داده فرم مجاز نیست.
- Quick planners از projection دسته‌ای `planning_read` و تاریخچه/وزن در صفحه فعلی استفاده می‌کنند؛ کارت‌ها clickable و نتیجه برنامه‌ریزی مجوز انتخاب نیست. Consolidation فقط read-only با افق 0–90، default 3، بدون ساخت سند/قیمت حمل.
- در PH1C-RELEASE-01 انتخابگر unified از `packing_capacity_queryset` و `packing_picker_forecast` استفاده می‌کند. خواندن دو milestone آمادگی فقط برای کاربر دارای مجوز گزارش و در scope انتخابگر است. تاریخ و وضعیت ردیف‌های صفحه از subquery جاری خوانده می‌شوند. `with_readiness_day` برای فیلتر و مرتب‌سازی قبل از صفحه‌بندی یک مبنای تاریخ مشترک می‌سازد. فیلتر فعال با مقدار فعلی `estimated_shipping_start_date` مرز روز تهران را شامل می‌شود. ورود به مرحله با GIO موجود معتبر است. خروج مشروط به ثبت بیشتر GIO انتخاب جداگانه می‌خواهد. ورودی‌های snapshot، مرحله و تخصیص بازبینی می‌شوند. در صورت ابهام تاریخ حذف می‌شود. گزارش محاسبه یا refresh را اجرا نمی‌کند. [قرارداد Quick Packing](../../order/SCHEDULING_QUICK_PACKING.md#ph1c-release-01)
- مرکز live از همان GET، `_fragment=1` و header `X-Scheduling-Fragment`؛ 400 قابل نمایش، cache خصوصی/no-store، stale response کنترل شود. Debounce 400ms گزارش و 250ms lookup، حداکثر 20 پیشنهاد، حداقل دو حرف یا یک رقم ID سند. lookup مجاز و بدون بارگذاری همه master data. Excel عادی و fallback بدون JS؛ لینک‌ها نباید پارامتر fragment/lookup را منتقل کنند.
- عملکرد: عدم اجرای موتور کامل در هر ردیف، SQL aggregate/Exists و query batching، scope قبل از صفحه‌بندی و شمارش. GET گزارش نباید history، queue، allocation، سند یا تماس Sepidar بسازد؛ تنها سناریوی pure پیش‌فاکتور استثنای محاسبه بدون اثر جانبی است.

## ۷. نماهای اختصاصی (13C-2)

مدل مستقل `SchedulingSavedView` در order، به جای bi_filter مخصوص BI و Profile بدون preference عمومی. مالک FK کاربر، name حداکثر 80، unique(owner,name) حساس به حروف، kind، schema_version=1، filters JSON فقط مقادیر فرم به شکل list[str]، created/updated. حداکثر 30 نما برای هر مالک، کنترل quota و نام در تراکنش با قفل ردیف مالک و constraint DB؛ query خام و canonical حداکثر 4096 کاراکتر. Migration 0148 فقط جدول جدید می‌سازد.

GET فهرست فقط owner و kind مجاز، apply با saved_view ID دوباره مالکیت، مجوز نوع، نسخه و فرم را بررسی می‌کند. stale/invalid schema با 400 و برچسب نیازمند اصلاح، نه broaden کردن فیلتر. normal GET به query canonical redirect؛ fragment همان گزارش و header X-Scheduling-Query؛ URL و Excel پس از apply به فیلترهای واقعی برمی‌گردند. حذف page/export/_fragment/lookup/term/lang/kind از payload؛ kind در ستون جدا، lang انتخاب زمان نمایش، ستون document اجباری. مقادیر ذخیره‌شده فقط criteria، نه snapshot، نام مشتری استخراج‌شده، لیست اسناد یا داده forecast.

POST مستقل `order:scheduling.saved_views` با CSRF و احراز هویت برای create/replace/rename/delete؛ حتی superuser به نمای شخصی دیگران دسترسی ندارد. مجوز جدید مدل برای مالک لازم نیست اما دسترسی مرکز و kind جاری/هدف لازم است. revoke kind آن را از فهرست پنهان و اعمال/ویرایش را منع می‌کند. rename/delete schema نامعتبر مجاز برای kind مجاز. replace از فیلتر اعمال‌شده حتی نوع گزارش را عوض می‌کند؛ پیش‌فرض خودکار و اشتراک عمومی نداریم. AJAX ذخیره در وضعیت settled؛ fallback POST و GET عادی. no GET operational writes پابرجاست؛ فقط POST صریح تنظیم شخصی می‌نویسد.

اصلاح قرارداد HTTP در 13C-2: POST مدیریت نمای ناموجود یا متعلق به مالک دیگر پاسخ صریح 404 یکسان JSON/plain text می‌دهد، نه exception به handler عمومی GET-only پرتال؛ GET روی endpoint تغییرات 405 باقی می‌ماند. این اصلاح به handler عمومی یا دامنه دسترسی تغییری نمی‌دهد.

در JS مدیریت نماها، به علت دکمه‌های نام‌گذاری‌شده action، property فرم ممکن است RadioNodeList باشد؛ آدرس فقط از getAttribute('action') و URL هم‌origin گرفته شود. POST FormData و CSRF حفظ شوند. Redirect، نوع محتوای غیر JSON و JSON نامعتبر به پیام قابل فهم (بدون نمایش HTML) تبدیل شوند؛ پیام JSON معتبر سرور محفوظ بماند. این اصلاح هیچ تغییر backend، scope یا schema ندارد.

## ۸. بهینه‌سازی مرکز (13C-3A)

کارت‌ها و paginator از یک شمارش facet در SQL استفاده می‌کنند؛ CountedPaginator از اجرای COUNT مستقل جلوگیری می‌کند. خواندن صفحه بعد از aggregate همچنان snapshot واحد transaction-wide نیست؛ همزمانی تغییر اسناد ممکن است اختلاف لحظه‌ای ایجاد کند. report_rows فقط pk، is_over سفارش، state و username مرتبط را از ستون‌های concrete می‌خواند، annotationهای قبلی محفوظ؛ اطلاعات JSON/قیمت/یادداشت غیرمرتبط defer می‌شوند. مقادیر capacity و مدیریت فقط اگر انتخاب شده‌اند آماده می‌شوند؛ دو تاریخ تشخیصی اضافی فقط در نمای gap یا ستون لازم ساخته می‌شوند. Packing محدود همچنان دقیقاً از permission موجود استفاده می‌کند و فقط pk کاندید را می‌خواند؛ هزینه بررسی per-instance هنوز باقی است.

Excel با SELECT مرتب‌شده و LIMIT 10001، سقف 10000 را در خود خواندن enforce می‌کند؛ با ردیف اضافه 400 بدون فایل ناقص. تب invoice همه حداکثر 500 کاندید را برای شواهد و کارت‌ها بررسی می‌کند اما فقط 50 ردیف صفحه را format می‌کند؛ Excel تمام facet را format می‌کند. Lookup SKU/quotation نیاز به خواندن scope فاکتور نامرتبط ندارد. سقف‌های موجود تغییر نکرده‌اند. معیار واقعی سرعت نیازمند سنجش PostgreSQL است؛ عدم تغییر scope/قواعد و رفتار ستون/Excel در تست regression بررسی می‌شود.

## ۹. تکمیل فیلترها و شاخص‌ها (13C-3B)
- مشتری مستقیم در Order.customer_party_id فقط در Order مجاز و در نبود factor_id/quotation_id/sales_creator به‌عنوان رابطه مستقل match می‌شود؛ جایگزین claim همان فاکتور نیست. Autocomplete مشتری این منبع را نیز پوشش می‌دهد. ستون customers تنها نام مستقیم ثبت‌شده، نام از claim مجاز فاکتور (با fallback مشتری پیش‌فاکتور مطابق قرارداد قبلی) و direct quotation مجاز با تطبیق کالا را نشان می‌دهد؛ نام تکراری حذف؛ مقدار تخصیص/سهم مشتری نیست. StringAgg PostgreSQL به‌صورت correlated و فقط در صورت انتخاب ستون.
- customer_owner = نام کاربری Customer.customer_group.current_user، مسئول فعلی گروه مشتری، نه creator یا کارشناس تاریخی سند؛ در فاکتور fallback فقط اگر مشتری مستقیم null؛ ترکیب مشتری و مالک و اسناد باید روی همان رابطه منطبق شود. CustomerExpert مخاطب مشتری است، نه کاربر فروش.
- gio_id و packing_id شناسه دقیق پرتال، در تب سفارش فقط؛ active positive row و والد غیرحذف‌شده، با permission مدل مرتبط و scope مستقل؛ GIO از get_access_object، Packing از کنترل instance فعلی. هیچ رابطه FIFO به عنوان سند واقعی پذیرفته نمی‌شود. کنترل دسترسی Packing هنوز per-instance است، برای شناسه مشخص فقط همان سند ارزیابی می‌شود.
- lifecycle خالی رفتار قدیم (همه غیرلغوشده، شامل بسته)، open/closed بر اساس is_over یا مرحله نهایی، cancelled بر cancel یا sales_admin_cancel؛ فقط Order خارجی غیرحذف‌شده و scope قبلی/MAC؛ opt-in خواندنی، scoped_orders عادی همچنان لغو را حذف می‌کند. در cancelled نماهای عملیاتی و مدیریت مرحله/ظرفیت رد می‌شوند، تاریخ مؤثر پیش‌بینی و milestone غیرactual نامعتبر، actual تاریخی حفظ؛ فیلدهای تاریخ اولیه/اعلامی/محاسباتی ذخیره‌شده تاریخچه‌اند نه موعد معتبر. فیلترها اختیاری و compatible با saved schema 1.
- gio_remaining مانده ثبت GIO از balance فعلی. receipt_snapshot_received/remaining/at از current complete_receipt، مستقل از milestone انتخابی؛ فقط scalar JSON خلاصه، نه موتور یا Sepidar. اگر queue، لغو، discrepancy، snapshot ناقص، مقدار نامتناهی یا تطبیق جمع با مقدار نهایی برقرار نیست، null. مقدار snapshot با timestamp صریح، نه تضمین مانده زنده/سهم مشتری.

## ۱۰. داشبورد عملیاتی 14A

قرارداد کامل در [SCHEDULING_DASHBOARD.md](../../order/SCHEDULING_DASHBOARD.md). دامنه مستقل نوع سند/نقطه عطف و همان scope مرکز، بازه دقیق N روز شامل امروز (آینده و گذشته جدا)، گروه‌بندی هفت‌روزه از ابتدای بازه. planned فعال/معتبر/بدون صف/بدون actual و بدون ready_now observation؛ actual revision جاری با شاهد واقعی، شامل بسته غیرلغوشده. workload_scope اختیاری active/forecast در مرکز برای drill-down یکسان و saved schema 1؛ لغوشده با این دامنه رد می‌شود. وزن و مقدار سند فعلی و نه مقدار واقعی رخداد؛ ظرفیت live سفارش از همان trade، پکینگ مراحل فعلی و جمع وزن خالص ردیف‌های فعال. وزن معلوم و تعداد اسناد ناقص جدا، هیچ جمع بین milestone/kind یا کارت هم‌پوشان. projection محدود 10000 سند هر cohort، streaming 500، رد کل داشبورد در عبور سقف. 14B و 14C هنوز پیاده نشده‌اند؛ دقت باید denominator و tolerance را قبل از کدنویسی مشخص کند.

### 14A-P2 — سیاست اجرای SQL

JIT فقط در workload eager داشبورد روی default PostgreSQL با transaction-local GUC خاموش می‌شود؛ پیش‌فرض فعال، opt-out `SCHEDULING_DASHBOARD_DISABLE_JIT=0`. در transaction تودرتو از savepoint و restore صریح پس از موفقیت استفاده می‌شود؛ rollback در خطا تنظیم را بازمی‌گرداند. permission/form/render و مرکز/Excel و اتصال‌های دیگر خارج محدوده؛ تغییر global JIT یا isolation/snapshot یا قواعد گزارش وجود ندارد. این optimization بر اساس A/B گزارش کاربر است و بازنویسی الگوریتم ظرفیت فعلاً تعویق دارد. P3 باید کارایی را برای حجم/نقش/نوع سند مختلف اعتبارسنجی کند؛ طرح پیچیده و تخمین cardinality نادرست همچنان بدهی فنی است.

## A1.1 — Registry مستقل تقویم (2026-12-09)
[calendar_models.py](../../workflow/scheduling/calendar_models.py) و [calendars.py](../../workflow/scheduling/calendars.py) دو مدل مستقل در workflow ایجاد می‌کنند. Definition نقطه قفل خانواده و high-water mark نسخه است؛ Version snapshot و audit مستقل با draft/published. 0014 فقط جدول‌ها/guardهای جدید را اضافه می‌کند؛ published immutable حتی bulk/raw SQL معمول، identity و شماره نسخه ثابت؛ scope داخلی صرفاً محافظت accidental write، نه ACL مقابل DB owner. FK audit کاربر PROTECT؛ hard-delete کاربر دارای نسخه ممنوع. موتور، WorkflowCalendar/Exception وابسته به policy، clone policy، history و queue بدون تغییر. registry هنوز به موتور متصل نیست؛ A1.2 dataset/coverage و A1.3 snapshot linkage. نیاز ارتقای انتخابی سفارش با explicit target و pin بدون تغییر baseline در [سند A1](REVIEW_A1_CALENDAR_DESIGN.md)؛ هنوز پیاده نشده.

## A1.2 — داده نسخه‌محور تقویم
CalendarImportBatch (coverage/source/digest/audit)، CalendarHoliday (batch/date) و CalendarOverride (version/date/audit). import فقط Draft با preview token و transaction/lock؛ جایگزینی همان بازه و superseded provenance. resolver مستقل با manual > official > weekly و warning coverage مستقل؛ none بدون dataset. clone داده فعال و override را مستقل کپی می‌کند؛ انتشار official با حداقل یک بازه کامل و اعتبار digest. Migration 0015 چهار guard جدید اضافه می‌کند؛ 0013/0014 حفظ. داده رسمی و استثناها بعد از publish ثابت، FK audit PROTECT، timezone/mode با وجود day data ثابت. موتور هنوز فقط policy snapshot قبلی را می‌خواند؛ A1.3 اتصال. [جزئیات](REVIEW_A1_2_HOLIDAYS_DESIGN.md).

## A1.3a — pin و materialization نسخه تقویم در Policy
WorkflowCalendar دارای FK دقیق nullable/PROTECT و JSON snapshot schema 1 است. Legacy null/null و بدون تغییر خروجی؛ code محلی همان کلید stage/rule. attach_central_calendar فقط Draft + Published source صریح و مجوز سه‌گانه، atomic family lock؛ جایگزینی مؤثر exceptions، حفظ منشأ هر دو لایه، digest و coverage ranges. Clone exact؛ compile محلی و publication/source validation bulk. 0016 دو guard مستقل + pair constraint، 0013–0015 محفوظ. scope داخلی calendar_link محافظ accidental write؛ reverse فقط در نبود لینک و با قفل انحصاری جدول PostgreSQL؛ digest/count/range منبع با قرارداد A1.2 در حافظه بررسی می‌شود. هیچ تغییر pure engine یا Forecast serialization تا A1.3b/c؛ استفاده عملیاتی قبل از پذیرش کامل ممنوع. [جزئیات](REVIEW_A1_3_ENGINE_INTEGRATION.md).

## A1.3b — پوشش pure در مسیر محاسباتی
CoverageProfile و CoverageRange و LinkedCalendar در engine مستقل از Django هستند. compile از snapshot materialized exact نسخه استفاده می‌کند و registry/DB جدید نمی‌خواند. بازه روزهای واقعاً پیموده‌شده محلی در nominal_add/elapsed/remaining_add/overdue_add با ranges کامل/ناقص/unknown تقاطع می‌گیرد؛ هشدار ساختاری با component و metadata نسخه. partial/unknown تاریخ را حذف یا جابه‌جا نمی‌کنند؛ status pure با تاریخ یکتا provisional می‌شود. در none/unused/zero/Legacy هشدار وجود ندارد. حداکثر دو envelope با شمارش دقیق به ازای عملیات؛ شمارش بر حسب روز affected داخل envelope نه کل طول envelope؛ دو property نتیجه indexهای route/scenario را اضافه می‌کنند. شکل Legacy dataclass/JSON/fingerprint و precedence زمان‌بندی محفوظ. Generic serialization linked warning ممکن است nonempty field داشته باشد؛ contract ذخیره provenance، actual/declared و propagation عملیاتی در A1.3c مانده و linked policy پیش از آن نباید استفاده عملیاتی شود. هیچ migration/seed/queue/UI/permission نوشته نشده. [قرارداد کامل](REVIEW_A1_3_ENGINE_INTEGRATION.md).

## A1.3c — provenance، شواهد مؤثر و ذخیره تاریخچه
حفظ تاریخ actual > declared > calculated؛ coverage صرفاً qualifier محاسباتی با scope=calculated. CoverageScenario تنها در تغییر status ناشی از پوشش، status_without_coverage را نگه می‌دارد. `calendar_coverage` schema 1 در result linked، map exact فعال و هشدارهای portion/route/scenario/component؛ actual/cancelled هشدار ندارد، candidateهای اولین رویداد همراه دامنه محاسبه حفظ می‌شوند. snapshot policy نسخه 3 فقط linked، central_calendars schema 1 full materialization و map اجزا/overdue در step؛ source audit در policy ثابت. Legacy engine 2 و snapshot/fingerprint عین قبل؛ عدم اعمال به historyهای قدیمی. خواندن end/step timestamps از JSON مرتبط first receipt linked با parser aware، بدون محاسبه یا query روزانه. در History/Preview فقط پیام در بلوک موجود؛ UI مدیریت A1.4. expected_calendar_versions در preview تطبیق دقیق active code/version map است، نه تغییر pin یا انتخاب latest. Scope/authorization و lockهای قبلی محفوظ؛ A5 schema و apply جداگانه مصوب شود. [قرارداد کامل](REVIEW_A1_3_ENGINE_INTEGRATION.md).


## Operational GIO registration vs Packing eligibility (Phase 1A)

GIO_REGISTRATION_STAGES is derived from ORDER_STAGES: trade approval through payment/PACKING/GIO. PACKING_ALLOCATION_STAGE remains the latter only. Current workflow state, not a forecast, gates actual selection; deleted/cancelled/warehouse/local/closed orders are excluded. Active and conservative legacy quantity totals, discrepancy and duplicate checks remain in force. A returned order's previous GIO is historical, not automatically deleted; new/increased allocations require current eligibility. Lock GIO/Packing documents then the affected Order rows before validation and write. Packing capacity remains capped by active eligible GIO and remaining order quantity. Existing forecast/consolidation physical-stage projections are intentionally unchanged in Phase 1A; subsequent milestones must distinguish registration and physical readiness.

## Draft Packing proposals (Phase 1B)

A proposal uses a separate table with protected Packing, Order and audit actors. Pending is unique per document/order. Closed rows retain the terminal actor, revision and time. A confirmed proposal stores the unique scalar ID of the actual PackingItem. The ID survives operational deletion. Migration `0149_packing_proposal` adds this table and its constraints. The `0147` allocation triggers, actual rows and append-only history keep their contracts.

Quick creation writes the regular Packing draft header and its first workflow event in the same transaction as the proposed and any actual rows. Existing proposal commands share the Packing lock with Quick and legacy workflow, and lock the proposal then Order. Multi-order writers lock Orders in ascending primary key order after the parent. Order workflow editors serialize stage and quantity writes on the same Order row. Confirmation rechecks current editor rights, Order scope including MAC, draft destination, revision, current stage, active GIO, live balance and same-document actual rows. It reuses the actual validators and construction and commits the proposal result alongside the actual allocation event. A matching terminal retry returns the saved result.

GIO item mutation and soft deletion hold the GIO parent before locking the affected Order rows. Releases that create or increase a GIO deficit against active actual Packing are rejected. Admin allocation relations and quantities, hard deletion and protected workflow history use the normal portal writers for changes. Generic model forms cannot write or export proposals or bypass these allocation writers. Proposed quantities do not reach worksheet rows, actual milestones, receipt rows or Sepidar. A new draft header follows the normal header history and scheduling hooks. The Phase 1B QA environment keeps automatic scheduling disabled. [Operational verification](ACCEPTANCE_PORTAL_PHASE1B.md).

### PH1B-UX-01 — خواندن و فرمان دسته‌ای

انتخابگر یکپارچه یک ردیف برای هر Order با دو پرچم eligibility و سه مقدار متمایز GIO، ظرفیت عملیاتی و ماندهٔ سفارش برمی‌گرداند. دسترسی مستقیم به جزئیات نیز به همان query مجاز محدود است و نقش فاقد مجوز قیمت جزئیات مالی دریافت نمی‌کند. UI ترتیب واقعی، pending و تاریخچه را در یک Selected Items نگه می‌دارد. `PackingProposal` هویت و اعتبارسنجی جدا دارد و فقط پاسخ موفق تأیید به `PackingItem` وصل می‌شود.

Save ابتدا والد موجود را قفل می‌کند یا والد جدید را در همان تراکنش درج می‌کند. سپس proposalهای همان سند و همهٔ Orderهای درگیر به‌ترتیب PK قفل می‌شوند. ورودی فرم واقعی و `proposal_commands` مستقل parse می‌شوند. writer اول عملیات واقعی و سپس دستورات پیشنهاد را با دادهٔ زیر قفل اجرا می‌کند. خطا، هدر، عملیات تخصیص و تغییر پیشنهاد را برمی‌گرداند. تأیید مقدار ویرایش‌شده می‌تواند یک فرمان باشد. تکرار تأییدِ همان revision و مقدار تخصیص دوم نمی‌سازد. [قرارداد کامل و D1–D6](DESIGN_PORTAL_PHASE1B.md)

### PH1B-UX-02 — metadata و تاریخچهٔ نمایشی

در حالت unified تعداد کل مؤثر Order به JSON و نمای پیشنهاد اضافه می‌شود؛ metadata موردنیاز ردیف واقعی بدون ستون CSS-hidden از همان JSON scoped خوانده می‌شود و access check قیمت تغییر نمی‌کند. خواندن کاربران ایجاد/خاتمه همراه پروفایل در همان query پیشنهادها است. خلاصهٔ ردها فقط از رکوردهای مجاز همان سند است و هیچ اثر عملیاتی ندارد؛ تاریخچه حذف تخصیص تأییدشده همچنان حفظ می‌شود. نمایش عددی جدا از مقدار خام input است؛ writer/parser، قفل، نسخه، حدود مقدار و قیود DB بدون تغییرند. [گیت UX-02](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02).

### PH1B-UX-02-FIX-01

کتابخانهٔ DataTable برای ستون تعریف‌شدهٔ id به‌صورت ضمنی کلید pk می‌داد. با حذف ستون، unified کلید رشته‌ای pk را صریحاً در پاسخ می‌فرستد. DT_RowId متعلق به قرارداد داخلی DataTable است. برند، وزن، ارز و مقدارها از annotationهای موجود و قیمت از مجوز موجود استفاده می‌کنند. نوع ردیف و قفل Save تغییری ندارد. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03 — دامنهٔ کلید هدف کامنت

مدل‌های Packing، PackingItem و PackingProposal کلید `BigAutoField` دارند. فیلد `Comments.object_id` از نوع `PositiveIntegerField` است و کل دامنهٔ شناسه‌های هر سه هدف را نمی‌پذیرد. توقف اولیه با تصویب `PackingComment` در ادامهٔ همین بخش رفع شد. [شواهد و محدودیت‌ها](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)

#### ادامهٔ مصوب UX-03

صرفاً `PackingComment`، schema افزایشی 0150 و API مستقل Quick Packing مالک کامنت‌های تازه‌اند. مسیرهای بازتابی عمومی مجاز به خواندن/نوشتن این مدل خصوصی نیستند. خواندن GET بدون side effect و تاریخچه on demand است. شمارش برای اهداف scoped در SQL گروهی است. ایجاد کامنت زیر قفل والد انجام می‌شود و از writer عملیاتی، revision و رخداد تخصیص مستقل است. [وضعیت حذف و نگهداری](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)

## PH1B-UX-04

در انتخابگر و نمایش گروهی پیشنهاد، `packing_capacity_queryset` مرجع مشترک است. `remaining_packing` همان `remaining_quantity_in_order` در DataTable است. پیشنهاد هیچ سهمی در `active_packing` ندارد. فیلد نمایشی جدید در اعتبارسنجی، Save، forecast و خروجی عملیاتی دخالت ندارد.

هر پیوست `files.File` به ContentType دقیق `order.PackingComment` و شناسهٔ همان کامنت متصل است. مالک سقف ۳۲ بیتی و دسترسی مستقیم URL رسانه را پذیرفت و ذخیرهٔ BinaryField را رد کرد. شناسهٔ بزرگ‌تر فقط کامنت متنی می‌پذیرد. API کامنت مجوز والد، هدف، سفارش و MAC را بررسی می‌کند. مسیرهای عمومی حذف و فرم و خواندن فایل از این نوع محافظت شده‌اند. دریافت با URL رسانه از کنترل scope پرتال عبور نمی‌کند. تاریخچهٔ هر هدف تنها یک query فایل دارد و شمارنده و صفحهٔ اصلی metadata یا بایت فایل را نمی‌خوانند. [طرح و محدودیت‌ها](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04)

### PH1B-UX-04-FIX-01

در حذف عمومی File، queryset محدود قبلی برقرار است. `DeleteSingleFile` برای `Http404` در POST و DELETE پاسخ محلی JSON ۴۰۴ برمی‌گرداند تا handler سراسری GET-only آن را به ۴۰۵ تبدیل نکند. سایر مسیرها و فایل عادی با همان روش قبلی کار می‌کنند. برای multipart کامنت، کنترل نام اولیه در سطح درخواست قبل از عادی‌سازی و کنترل دوبارهٔ فایل در سرویس انجام می‌شود. هیچ تغییر سراسری parser، مدل، migration یا دسترسی مستقیم media انجام نشده است.

## PH1B-UX-05

`Packing.visible_workflow_ids` برای نامزدهای فعال از همان قواعد `user_can_view_workflow` استفاده می‌کند. superuser و گروه‌های مشاهدهٔ عادی و مالی دسترسی سراسری سند دارند. برای سایر کاربران، آخرین workflow فعال برای هر سند با یک query گروهی PostgreSQL خوانده می‌شود. تشخیص مرحله و قاعدهٔ مسئول/عضویت/مدیر با مسیر عادی مشترک‌اند. کنترل مدیر برای هر گروه در همان فراخوانی یک‌بار انجام می‌شود. آخرین assignment مرجع است. تغییر مسئول به‌تنهایی مجوز مشاهده نمی‌دهد. `proposal_order_scope` محدودیت سفارش و MAC را مستقل اعمال می‌کند.

پیشنهادها با یک query روی شناسه‌های همان صفحه و والد حذف‌نشده خوانده می‌شوند. فقط بعد از کنترل سند، جمع و جزئیات ساخته می‌شوند. حجم داده تابع پیشنهادهای منطبق است و تعداد query تابع تعداد ردیف‌ها یا سندها نیست. این read model وارد writer، قفل، رزرو، forecast، history یا export نمی‌شود. [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-05)

## PH1B-CLOSEOUT-01

مرجع نهایی [طرح مصوب](DESIGN_PORTAL_PHASE1B.md#ph1b-closeout-01) و [شواهد مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) است. D1–D6 با جدایی `PackingProposal` و `PackingItem` اجرا می‌شوند. ثبت GIO از تأیید بازرگانی مجاز است. ردیف واقعی به مرحلهٔ عملیاتی و ظرفیت زنده نیاز دارد. پیشنهاد وابسته به ماندهٔ سفارش است و با GIO صفر هم در مرحلهٔ مجاز پذیرفته می‌شود. در هر پیش‌نویس برای هر سفارش فقط یک pending مجاز است. خروج رو به جلو و حذف والد دارای pending مسدودند. خروج سندی که پیشنهاد داشته به ردیف واقعی فعال نیاز دارد.

Save هدر، ردیف‌های واقعی و فرمان‌های پیشنهاد را در یک تراکنش با قفل والد، پیشنهاد و سفارش ثبت می‌کند. کنترل scope سند و سفارش/MAC، نسخه، مرحله، موجودی و تعارض قبل از تأیید تکرار می‌شود. تأیید یا رد، عامل و زمان و نتیجه را حفظ می‌کند. pending رزرو ندارد. جمع سایر پیشنهادهای قابل مشاهده فقط برای همان Order است و در ظرفیت، گزارش عملیاتی، Excel، رسید، تاریخچهٔ تخصیص و سپیدار دخالت ندارد. GET گزارش‌ها به دادهٔ موجود متکی است.

کامنت و پیوست مستقل از Save عملیاتی‌اند. شناسهٔ کامنت ۶۴ بیتی است. `files.File.object_id` برای پیوست تا ۲٬۱۴۷٬۴۸۳٬۶۴۷ را می‌پذیرد. مسیرهای عمومی فایل، پیوست کامنت را از مدیریت عادی جدا می‌کنند. محدودیت URL مستقیم رسانه پابرجاست. سازگاری فایل عادی طبق گزارش مالک در هر دو حالت DB موفق بود. [ماتریس و محدودیت مسیرهای عمومی](TEST_MATRIX.md#ph1b-final-qa-01)

## INT-MEJOMBA-01-FIX-01

The order list uses the target role policy for payments, with Trade and superuser access. Explicit restricted filters and column requests fail before querying. Sales retains the customer prepaid flag. Both table and full export use the same scoped Packing links and brand annotations. Quick GIO reads and existing-document writes require the active user's GIO object scope. Lookup by body ID follows the same rule as lookup by URL. Changes preserve the creator. Existing editor, stage, transfer, capacity and locking rules apply. [Integration review](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01)

## INT-MEJOMBA-01-FIX-02

Print authorization is a document lookup boundary for the invoice and quotation paths, including internal context requests and QR navigation. Invoice role scope and quotation object membership are independent of transient list filters. Bulk continues to intersect the list and model scopes. The integration lab provisions synthetic history explicitly in an offline transaction. Report reads and measurement preserve the allocation ledger, refresh queue and forecasts. [Print contract and acceptance](../../factor/PRINT_ACCESS.md) · [Owner sequence, recovery and portal checklist](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02)

## INT-MEJOMBA-01-FIX-13

The private FIX-08 through FIX-13 harness changes preserve the application contract. Payment arrival recalculation also refreshes allocation milestones. For an early-stage balance with no GIO, first and full readiness depend on the GIO stage exit. The diagnostic confirmed that the picker excludes queued, stale and discrepant predictions. The benchmark independently evaluates the fixture policy and checks exact ordered IDs. The Trade Excel request preserves both selected fields and the server applies its canonical field order.

Read-only measurements verify the connection after each reconnect, consume and close responses, and compare the complete public table reference before and after. The synthetic and post-merge private systems have separate evidence. Report reads preserve forecasts, jobs, allocations and documents. The owner deferred remaining manual checks. See [integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13) and [private acceptance](INT-MEJOMBA-01-PORTAL.md).

## PROD-FORECAST-READY-02

The [read-only coverage audit](PROD-FORECAST-READY-02.md) uses the current Order complete-receipt target and a standalone PostgreSQL repeatable-read snapshot. It compares workflow history, active portions, central receipt evidence and exact pinned policy materialization. A confirmed mismatch, an unverified input and a pending request have distinct meanings. The audit never selects a replacement policy, creates content types, evaluates an engine route or changes the queue. Access to the aggregate command stays with the trusted operator. Existing scoped portal reads and operational authorization remain in force.

## PROD-FORECAST-READY-03

The [private restore procedure](PROD-FORECAST-READY-03.md) uses a fresh PostgreSQL owner and a separate SELECT-only reader with read-only transaction defaults. One owner command checks the archive and isolation, restores the database and inspects the actual plan. The runner stops at 6 GiB free. PostgreSQL ownership and grants are remapped on the isolated target. Portal users, role mappings and permissions remain application data. The inventory compares primary-key-ordered row digests and protects pre-migration columns and metadata prefixes. The two audit paths run under the reader. This QA tooling introduces no application contract, schema, policy, seed, worker or deployment change.

The private restore filters the catalog before rendering schema or restoring data. A loopback-only postgres_fdw stub keeps the server identifier required by the foreign definition. There are zero mappings. The reader has no foreign server or table access. Foreign inventory uses system catalogs only. Local fingerprints select ordinary or partitioned tables and reject foreign inheritance. The PostgreSQL 19 bootstrap reads locale fields from the current database catalog row. A read-only catalog probe verifies rollback before the single permitted pre-restore retry. The post-restore resume path checks the recorded successful restore and runs the foreign guard on that same database. Fresh activity snapshots permit a bounded wait for concurrent sessions. Persistent sessions stop the operation before privilege changes. The named lab’s migration continuation checks the original assertion, exact historical names, Beat duplicates, the physical schema and the live plan. It preserves the original migration row prefix and checks the full multiset after the ten authorized additions.

## PROD-FORECAST-READY-04

The [private pilot](PROD-FORECAST-READY-04.md) invokes the existing seed, audit and explicit-ID forecast commands. The seed transaction validates effective policies against the initial configuration. A rolled-back preview precedes a separate atomic write for the selected Orders. The reader checks lifecycle, allocation and workflow evidence. The two local calendars have no central holiday links. The pilot does not alter application behavior.

## PROD-FORECAST-READY-05

The [validation runner](PROD-FORECAST-READY-05.md) fixes the cohort to recognized current trade stages, verifies the earlier pilot, wraps each explicit-ID batch in one transaction and validates the expected target pairs. Its extended read-only inventory protects operational records, history, allocation, payments and policy configuration. A same-day repeat uses the normal calculation command with an outer rollback. Query measurements contain no SQL or parameters. The daily selector has a broader population than the coverage audit.

## PROD-FORECAST-READY-06

The [activation review](PROD-FORECAST-READY-06.md) distinguishes three scopes. Coverage includes active recognized unreceived trade Orders. A new explicit calculation skips an unrecognized stage. The owner-approved automatic filter requires either a recognized stage or current forecast history. The daily selector and post-commit event collector share that filter. Existing forecasts reconcile on stage return. Coverage treats order.done as closed even when is_over is false. The daily selector recognizes this terminal stage and can check receipt evidence on those Orders. A terminal stage has no timed route. Unfinished current arrivals separately retain reconciliation eligibility across lifecycle exclusions. Current actual arrivals leave the daily sweep. Manual paths keep their broader eligibility. A job claim locks one row, leaving independent work available to other drains. The shared flag controls both document types.

Actual receipt depends on stored successful normal transfer lines to the configured external Sepidar stock ID, with a positive receipt ID and valid send time. A local stock mirror is unnecessary for that calculation. The private v1 policies have two legacy calendars per family. Linked policies require exact published registry versions and explicit draft stage and rule assignments. A new publication leaves existing pins in place. In the private explicit upgrade, actual first trade and unchanged actual GIO entry retain the same revision and pin. The other targets require new revisions with calculation version 3. Under strict v2, virtual arrivals required a known origin. Packing readiness uses current selectable capacity or a route ending at GIO, so downstream origin is irrelevant. An earlier path through supplier approval can still require supplier country. A calculated readiness route starts at its own as_of and preserves wall time while adding working days. The history fingerprint normalizes predicted timestamps to local dates. The private validator checks exact clock deltas and calendar-local route days for differing estimates. Capacity observations and actual facts retain their exact timestamps. The owner confirmed stock 2 and approved the stage mapping. Per-item destinations remain independent. The new draft map uses supplier country for supplier approval and an explicit Packing origin for draft and handover. Virtual routes use the selected supplier as a provisional assumption. Missing country evidence is scoped to the affected path. The Hong Kong rule and the separate Iranian customs baseline use the existing registry, rule and policy link services. The legacy input shape is retained. Static Beat kwargs supply 10 per minute, including on scheduler reload.

## PROD-FORECAST-READY-07

The [final origin policy](PROD-FORECAST-READY-07.md) configures the two country fields with USE_DEFAULT CHN. The conditional HKG rules also require supported evidence. A blank or explicitly unknown origin allows the default. A conflicting or unsupported label leaves the corresponding support field unknown and MARK_INCOMPLETE blocks just the affected route. The checks use existing condition evaluation. Real Packing uses its own origin. Virtual routes use the selected supplier, independent of order_type. Stage-scoped calculation preserves independent milestones. Structured scenario assumptions enter history and the preview shows their meaning. Coverage compares an assumed country against the original missing evidence and the pinned policy. The legacy and strict input shapes remain available. History splits each qualified route stage into workflow_key and stage_key when persisting a forecast step. Queries use both fields. The route itself retains the qualified stage name.

## PROD-FORECAST-READY-09

The [bootstrap service](../../order/scheduling_bootstrap.py) validates the reviewed registry and policy layout. Calendar provisioning and inspection share the same defaults. The initial policy and its [stage assignments](../../order/scheduling_seed.py) supply the expected timings, rules, transitions and origin settings. Publication uses the existing materialization and validation services. The five central links must point to the exact approved versions. A new draft cannot attach unpublished calendar data. The command serializes concurrent installs with a PostgreSQL transaction advisory lock, validates existing rows, reuses compatible imports and respects immutable policy history. No schema, queue, forecast or worker writes are introduced.

For bundled CSVs, the bootstrap enforces the raw size limit and converts CRLF pairs to LF before SHA-256 verification. Parsing, preview and import receive the same verified bytes. The existing row-based import digest and the reviewed hashes stay intact. Other byte changes fail verification before configuration writes.
