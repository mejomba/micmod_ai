# ماتریس تست و پذیرش موتور زمان‌بندی

[مرجع اصلی](README.md) | [قواعد توسعه](DEVELOPMENT.md) | [عملیات و انتشار](OPERATIONS.md)

این سند انتظار عملکرد هر فاز و تست‌های موجود تا 14A را مشخص می‌کند. وجود فایل تست دلیل اجرای موفق آن نیست. آخرین تأیید کاربر مربوط به تست‌های 14A است؛ تعداد پاس/اسکیپ همه مراحل به صورت log مستقل در این تغییر بررسی نشده است. هنگام هر تغییر، همین ماتریس و نتیجه واقعی در ROADMAP به‌روز شود. دستورات از پوشه دارای manage.py و با تنظیمات محیط آزمون واقعی پرتال اجرا شوند.

## دو ستون مستقل پذیرش در همه فازها (الزام مصوب 2026-12-17)

**تست فنی خودکار** و **پذیرش عملی صفحه‌به‌صفحه توسط کاربر** دو Gate جداگانه‌اند. برای هر فاز باید URL دقیق واقعی، نقش، داده آزمایشی، فیلد/ستون/دکمه، ظاهر و واکنش بصری، سناریوهای مثبت/منفی و موارد عدم‌رگرسیون به شکل قابل بررسی ثبت و نتیجه واقعی هر سناریو مستقل از نتیجه تست‌های فنی به‌روزرسانی شود. نبود UI جدید باید N/A با علت و بررسی صفحات موجود ثبت شود؛ ارجاع به [استاندارد سراسری](../PORTAL_ACCEPTANCE_STANDARD.md) و [چک‌لیست عملی A1.3a](ACCEPTANCE_A1_3A_PORTAL.md).

**وضعیت A1.3a پس از اصلاح:** کاربر موفقیت ۱۳ تست اصلاحی و سپس Regression کامل `--keepdb` را گزارش کرده است (تعداد دقیق PASS/SKIP اجرای کامل در خروجی دریافت نشده)؛ clean-DB و پذیرش دستی UI-01…UI-07 همچنان **NOT RUN**. UI جدید لینک مرکزی در این فاز **N/A** است؛ سرویس/Guard از طریق آزمون فنی بررسی می‌شود. تا تأیید مستقل کاربر و clean suite، Gate فاز بسته نیست.

## ۱. ماتریس قابلیت‌ها، تست‌ها و پذیرش

| فاز | انتظار عملکرد و پذیرش | فایل/ماژول‌های آزمون موجود |
|---|---|---|
| 1 — موتور عمومی | تقویم کاری و استثنا، timezone، ترکیب مدت، priority، جایگزینی و افزودن، مسیر alternatives/parallel، سناریو و رد ورودی ناسازگار؛ بدون ORM و وابستگی دامنه | `workflow.test_scheduling_engine` |
| 2 — پایداری مدل و سیاست | نسخه‌های مستقل، clone تقویم و قواعد، اعتبارسنجی publish، effective_from و یک current در هر خانواده؛ مدل‌ها و migration سازگار | `workflow.test_scheduling_models`، `workflow.test_scheduling_policies` |
| 3 — موتور پیکربندی‌شده | registry typed، رد شرط/مسیر نامعتبر، قواعد unknown، preview و published forecast، عدم گزینش دلخواه سناریوی مبهم | `workflow.test_scheduling_configuration`، `workflow.test_configured_scheduler` |
| 4 — وزن GIO | final_item و kg، دستی NULL/صفر، ردیف فعال، وزن نامشخص و known subtotal، مجوز و قفل سند؛ عدم اختلال Sepidar | `order.test_gio_weight_math`، `order.test_gio_weight_db`، `order.test_gio_sepidar` |
| 5 — انطباق عملیاتی | قواعد سفارش/پکینگ از policy، transport road/rail و express→air صرفاً در محاسبه، FIFO مشروط، وزن مبهم، رسید عادی مرکزی واقعی و عدم احتساب ناموفق/غیرمرکزی | `order.test_scheduling_business_rules`، `order.test_operational_scheduling`، `order.test_packing_sepidar`، `order.test_scheduling_event_state` |
| 6 — تاریخچه و Refresh | initial immutable/backfill، fingerprint، نسخه پین‌شده، source مستقل، queue coalesce/retry، rollback و post-commit؛ dry-run بدون نوشتن، sweep/drain محدود | `workflow.test_scheduling_history_values`، `order.test_forecast_history`، `order.test_scheduling_event_state` |
| 7 — UI سیاست و گزارش | مجوز مستقل مشاهده policy/forecast، clone/edit/publish معتبر، preview scope، تاریخچه مجاز، DataTable، فیلتر تاریخ/منبع/وضعیت، ترجمه و عدم محاسبه روی GET | `order.test_scheduling_portal`، `order.test_forecast_history` |
| 8 — حفاظت و انتشار | PostgreSQL guard، منع تغییر policy منتشرشده و history، scope کنترل‌شده، concurrency و migration؛ رسید actual در Refresh عادی محفوظ | `workflow.test_scheduling_protection`، `workflow.test_scheduling_guard_migration`، `workflow.test_scheduling_concurrency`، `order.test_forecast_history` |
| 9A — ورود مراحل | شروع بازرگانی، ورود GIO مستقل از ثبت، بازگشت و reassignment، scope ورودی تا endpoint، ظرفیت واقعی و حفظ baseline | `order.test_scheduling_milestones`، `order.test_scheduling_event_state` |
| 9B — حمل و رسید | first/full shipping و receipt، اولویت actual معتبر، earliest مشروط، بازگشت، تاریخ واقعی در Packing نه مقدار تاریخی بی‌مدرک؛ backfill صریح | `order.test_shipment_milestones`، `order.test_operational_scheduling` |
| 9C-1 — ledger | trigger در همان تراکنش، create/update/delete و bulk/raw، parent changes، append-only و rollback؛ legacy/ordering ناقص | `order.test_allocation_history` |
| 9C-2 — ثبت و آمادگی | first/full GIO/Packing و first/full readiness، تطبیق با ledger و live، تغییر مقدار و بازشدن full، ظرفیت باقی‌مانده، بدون تاریخ ثبت ساختگی | `order.test_allocation_milestones`، `order.test_allocation_history` |
| 10A — نمای سفارش | چهار خلاصه، 12 milestone، timeline/age و assignee، تمایز مقدار live و snapshot، بدون write، زبان | `order.test_order_schedule_overview` |
| 10B — تاریخچه هر milestone | allowlist نوع سند و target، revision همان خانواده، predecessor، جزئیات ذخیره‌شده و queue جدا، لینک امن | `order.test_milestone_history`، `order.test_system_error_status` |
| 11A — GIO planning | سفارش خارجی مجاز، ظرفیت واقعی مستقل از پیش‌بینی، quantity/lock و reject POST مستقیم، ready/future/unknown، paging و scope/MAC، بازگشت مرحله | `order.test_gio_planning`، `order.test_scheduling_milestones` |
| 11B — Packing planning | GIO فعال منهای Packing، cap validator، partial/full، future غیرهمپوشان، تاریخ آمادگی قدیمی نامعتبر، لغو/حذف، DataTable و وزن کالای نهایی | `order.test_packing_planning`، `order.test_quick_packing_document_permissions` |
| 11C — تجمیع بار | horizon 0–90، live و آینده جدا، distinct orders، گروه supplier/brand/transport، unknown weight، no document creation | `order.test_consolidation`، `order.test_gio_weight_math` |
| اصلاحات UX/کارایی 11 | کارت clickable، FA/EN، جدول centered، debounce و paging، projection batch معادل SQL، بدون تغییر picker/POST | `order.test_gio_planning`، `order.test_packing_planning`، `order.test_consolidation`، `order.test_scheduling_portal`؛ مرورگر و latency جدا |
| 12A — تأمین فاکتور | سهم صریح reserve/foreign/market، stock snapshot، reconciliation shared/converted/partial، مقدار و تاریخ next/full، no cross-customer leak، no GET writes؛ normal/safe | `factor.test_supply_schedule_math`، `factor.test_supply_schedule` |
| 12B — تأمین پیش‌فاکتور | summary بدون hover، تطبیق item/customer، Order.qi فقط association، scenario pure از استعلام معتبر، lead صفر/بازه و transport، نامشخص و عدم ثبت سند | `micmod_base.test_quotation_supply_math`، `micmod_base.test_quotation_supply`، `factor.test_supply_schedule` |
| 13A — مرکز پایه | object scope، نوع سند و milestone allowlist، current فقط، تاریخ و facet، sort/page، Excel همان نتایج و متن امن، بدون writes؛ فرم نامعتبر 400 | `order.test_scheduling_center` |
| 13B-1 — فروش | customer/item/category/invoice/quotation/creator فیلتر ترکیبی، عدم تکرار و افشا، همان claim، تأمین line-level، کارت و Excel یکسان، حد 500 و 400 | `order.test_scheduling_center_sales` |
| 13B-2 — بازرگانی | live GIO و full/partial Packing، awaiting GIO، upcoming معتبر 7 روز، queue/actual قدیمی/overdue خارج، مغایرت review، legacy packing stages، scope/Excel | `order.test_scheduling_center_trade` |
| 13B-3 — مدیریت | overdue/slip/gap/incomplete، age با reassignment/return، استاندارد نسخه پین‌شده و تقویم، unknown، stage summary همسان Excel، چند milestone، حد 500 | `order.test_scheduling_center_management` |
| 13C-1 — live | fragment/full/Excel همان scope، سه تب، 400/403، no-store، lookup محدود و مجاز، stale response، فیلتر و ستون و زبان، history و fallback بدون JS | `order.test_scheduling_center_live`؛ پذیرش واقعی مرورگر جدا |
| 13C-2 — ذخیره نماها (تأیید کاربر) | create/replace/rename/delete، هر سه kind، canonical apply و Excel، owner حتی برای superuser، CSRF/POST، revoke و scope، schema invalid، quota/name، GET بدون write | `order.test_scheduling_center_saved` (7 تست؛ پس از اصلاح 404 و DOM، موفقیت تست‌ها و رفع مشکل ذخیره توسط کاربر تأیید شد) |
| 13C-3A — بهینه‌سازی اولیه (تأیید کاربر) | reuse count، projection بدون N+1، حد قطعی Excel، format فقط صفحه invoice، lookup کم‌هزینه‌تر، سنجش query/latency | `order.test_scheduling_center_performance` (7 تست؛ موفقیت طبق گزارش کاربر) |
| 13C-3B — موفقیت تست‌ها به تأیید کاربر؛ ممیزی عملکرد باز | مشتری مستقیم/مرتبط مجاز، مالک فعلی گروه مشتری، scope GIO/Packing، lifecycle و snapshot رسید، saved view/Excel parity؛ Regression و benchmark | `order.test_scheduling_center_completion` (5 تست؛ موفقیت تست‌ها طبق گزارش کاربر) + suite کامل و بررسی PostgreSQL/مرورگر |
| 14A — داشبورد عملیاتی (تست تأیید کاربر؛ کارایی باز) | daily/weekly 7/14/30، live و planned و actual مستقل، مقدار و وزن معلوم/ناقص، scope و drill-down/Excel، cap و read-only | `order.test_scheduling_dashboard` (8 تست؛ موفقیت گزارش‌شده توسط کاربر، تعداد دقیق نامعلوم)؛ + 3 تست profile جدید (اجرا نشده) |
| 14B — برنامه‌ریزی‌شده | گلوگاه‌ها، مدت حضور و policy استاندارد، تفکیک stage/assignee/unknown | پس از طراحی |
| 14C — برنامه‌ریزی‌شده | نخستین/آخرین forecast پیش از actual، signed variance، tolerance، backfill و denominator | پس از طراحی |
| Release — **باقی‌مانده** | check/migrations/guards، full regression، browser، query plan، worker/beat، dry-run، backup و approval | suite کامل و بررسی‌های [OPERATIONS.md](OPERATIONS.md) |

## ۲. اجرای گروهی تست‌ها

### Pure Python

```bash
python -m unittest workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values order.test_scheduling_business_rules order.test_gio_weight_math factor.test_supply_schedule_math micmod_base.test_quotation_supply_math -v
```

### مدل، سیاست، تاریخچه، قفل و Migration

```bash
python manage.py test workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history -v 2
```

### عملیات و نقاط عطف

```bash
python manage.py test order.test_operational_scheduling order.test_scheduling_event_state order.test_gio_weight_db order.test_gio_sepidar order.test_packing_sepidar order.test_scheduling_milestones order.test_shipment_milestones order.test_allocation_history order.test_allocation_milestones -v 2
```

### رابط، تاریخچه و برنامه‌ریزی

```bash
python manage.py test order.test_scheduling_portal order.test_order_schedule_overview order.test_milestone_history order.test_system_error_status order.test_gio_planning order.test_packing_planning order.test_consolidation order.test_packing_transport_schedule order.test_packing_workflow_stages order.test_packing_workflow_timeline -v 2
```

### تأمین فروش

```bash
python manage.py test factor.test_supply_schedule micmod_base.test_quotation_supply -v 2
```

### مرکز زمان‌بندی تا 13C-3B

```bash
python manage.py test order.test_scheduling_center_saved -v 2
python manage.py test order.test_scheduling_center order.test_scheduling_center_sales order.test_scheduling_center_trade order.test_scheduling_center_management order.test_scheduling_center_live order.test_scheduling_center_saved order.test_scheduling_center_performance order.test_scheduling_center_completion -v 2
```

### بررسی عمومی و Regression قبل از Merge

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py test order workflow factor micmod_base -v 2
```

اجرای آخر فقط در test environment با سرویس‌های خارجی ایزوله/mock و تنظیمات امن انجام شود. برای تغییرات UI/Quick Packing تست‌های موجود مانند `order.test_quick_packing_i18n`، `order.test_quick_packing_controls_layout`، `order.test_quick_packing_price_visibility`، `order.test_quick_packing_workflow_row_edit`، `order.test_quick_packing_brand_datatable` و `order.test_packing_sepidar_ui` نیز مهم‌اند. در صورت fail دلیل واقعی را رفع و اجرا را تکرار کنید. خروجی تعداد تست‌ها را از اجرای واقعی ثبت کنید؛ از عدد ثابت به‌عنوان Gate استفاده نکنید.

## ۳. پذیرش دستی UI (جدا از تست Django)

| صفحه | سناریوهای لازم |
|---|---|
| Policy / history | clone و publish با مجوز درست؛ رد rule نامعتبر؛ calendar exception؛ preview سند مجاز و 403/404 سند نامجاز؛ revision قبلی مستقل، تغییر زبان، تاریخچه target دیگر ممنوع |
| Order | خلاصه و timeline بعد از reassignment/return؛ نمایش هر 12 نقطه عطف و تاریخچه؛ ارقام و تاریخ شمسی/ISO؛ actual receipt vs warehouse stage؛ عدم اختلال در دکمه‌ها و روند معمول |
| Quick GIO/Packing | picker قبلی و POST با مقدار بیش از ظرفیت/سفارش بازگشته رد شود؛ upcoming و ready جدا؛ کارت‌ها clickable؛ جزئیات/overview؛ فیلتر سریع، جدول فشرده و وسط‌چین، page/weight/unknown و ترجمه |
| Consolidation | افق 0،3،7،90 و مرز نامعتبر؛ partial و وزن ناقص؛ grouping؛ بدون ساخت سند و تغییر allocation |
| Invoice | هر دو حالت normal/safe، ردیف ذخیره‌شده، hover/click/touch، جزئیات رزرو و سهم واقعی، چند مشتری روی یک سفارش و داده نامجاز؛ ثبت‌نشده/posted/cancelled و legacy |
| Quotation | خلاصه همیشه دیده شود، جزئیات click؛ استعلام عادی/variant معتبر، lead صفر و مبهم، order.qi بدون allocation، عدم تغییر چاپ/فرم |
| Centre | 3 تب، کاربران با سطوح مختلف از جمله MAC و packing محدود/سراسری، فیلتر ترکیبی، کارت و table/export، ستون milestone، گلوگاه و حد 500/10,000، متن Excel امن |
| Live centre | تایپ سریع؛ پاسخ دیرهنگام A پس از B نباید B را تغییر دهد؛ انتخاب lookup با موس/کیبورد، input فارسی، blur/manual؛ تغییر ستون/کارت هنگام تایپ؛ اسکرول افقی/عمودی و focus؛ تغییر زبان؛ Back/Forward؛ 400 و خطای شبکه و login redirect؛ منع export از فیلتر درحال تغییر؛ fallback بدون JS |

نتیجه browser را با نام مرورگر/نسخه، نقش کاربر، داده آزمایشی، وضعیت pass/fail و توضیح ثبت کنید. درخواست Abort سمت مرورگر تضمین توقف اجرای سرور نیست؛ آزمون فشار هم‌زمانی جدا لازم است.

## ۴. قرارداد کارایی و امنیت

- Query count در چند اندازه داده، زمان واقعی پاسخ و query plan PostgreSQL با داده نماینده؛ قبل/بعد با همان کاربر و فیلتر. اندازه 50 row، broad scope، محدودیت‌های 500 و export 10,000 را جدا اندازه‌گیری کنید. معیار عددی جدید باید بر اساس سنجش و تأیید باشد.
- خواندن history/forecast/allocations به صورت batch، عدم N+1 جدید، منع موتور کامل per row. در صورت scope محدود Packing که هنوز بررسی per-document دارد، هزینه را اندازه بگیرید؛ حذف کنترل دسترسی راه بهینه‌سازی نیست.
- حساب بدون مجوز، object غیرمجاز، kind دیگر، row ID خارج از سند، ورودی/ستون/target نامعتبر، XSS و formula injection، درخواست POST نامجاز، داده shared-customer و Excel/lookup را تست کنید.
- برای history و ledger، آزمون DB trigger/concurrency واقعی در PostgreSQL؛ test skip را پاس محسوب نکنید.
- در هر تغییر، commandها و انتظار ردیف‌های مرتبط این ماتریس را به‌روز کنید. ثبت نتیجه واقعی با قالب DEVELOPMENT در دفتر تغییرات انجام شود.

### پذیرش مرورگر 13C-2

ذخیره نمای فیلترشده هر تب، ورود مجدد/مرورگر دیگر، اعمال نمای نوع دیگر، حفظ زبان/URL/اسکرول، rename، replace نوع و ستون‌ها، delete با تأیید، نام تکراری و سقف، خطای schema/403/404، عدم ذخیره فیلترهای درحال اعمال، چند کلیک هم‌زمان و عدم overwrite پاسخ AJAX جدید، Excel و fallback بدون JS. کنترل حساب دوم و لغو مجوز در نشست بعدی. نتیجه واقعی هنوز ثبت نشده است.

Regression اصلاح 13C-2: برای replace/rename/delete، شناسه متعلق به کاربر دیگر و شناسه ناموجود باید پاسخ 404 یکسان بدهند، چه JSON و چه POST عادی. محتوای خطا عمومی، no-store، و تمام فیلدهای نمای مالک بدون تغییر بمانند. GET روی endpoint تغییرات همچنان 405 و Allow: POST است. تست موجود مالکیت گسترش یافته و تعداد test methodها تغییر نکرده است. همچنین order.test_system_error_status برای اطمینان از حفظ handler فعلی GET اجرا شود.

Regression مرورگر 13C-2 (DOM named property): `python -m unittest order.browser_test_scheduling_saved -v`. برای اجرای اختیاری در محیط توسعه: `python -m pip install playwright` و `python -m playwright install chromium`؛ یا SCHEDULING_TEST_CHROMIUM مسیر Chromium موجود. این ماژول عمداً از discovery عادی Django جداست. سه تست: click واقعی هر چهار دکمه و URL/POST/action/CSRF، HTML 404/403 و JSON خراب، پیام JSON 409 و redirect نشست. DOM واقعی Chromium و fetch/refresh شبیه‌سازی‌شده، بدون Django/شبکه/DB. در محیط دستیار، اجرای همین منطق استخراج‌شده و fixture محلی موفق (3/3)؛ اجرای end-to-end در پرتال هنوز لازم است. بررسی Network در پرتال: POST فقط به /order/scheduling-center/saved-views/، پیام موفقیت و به‌روز شدن لیست؛ خطای HTML نباید SyntaxError خام نمایش دهد.

### پذیرش 13C-3A

`python manage.py test order.test_scheduling_center_performance -v 2`؛ تست projection سفارش/پکینگ با workflow و assignee، صفر query در formatting، pagination count بدون COUNT تکراری، سقف Excel دقیق، invoice pagination و export همه نتایج، lookup scope، رشد تعداد query و عدم ثبت SQL در metrics. اجرای واقعی هنوز لازم است. Benchmark طبق OPERATIONS روی داده آزمایشی نماینده، حداقل نقش محدود و admin، نوع order/packing/invoice و Excel/lookup. اندازه‌گیری db_ms مدت execute است نه تمام fetch؛ total_ms کل view و ساخت پاسخ، نه مرورگر/شبکه. query plan و memory، مجوز Packing و موارد باز فروش در 13C-3B باقی‌اند.

### پذیرش 13C-3B

`python manage.py test order.test_scheduling_center_completion -v 2`. پنج تست: مشتری و مالک فعلی؛ عدم افشای مشتری مشترک؛ دسترسی مستقل GIO/Packing؛ lifecycle و saved view؛ snapshot/queue/مقدار تغییرکرده/لغو. تست کل مرکز، سپس گروه‌های عملیات، ledger، policy، تأمین و UI از بخش ۲. مرورگر: فیلتر جدید، ستون مشتری و Snapshot، تغییر lifecycle از نماهای عملیاتی، saved view قدیم و جدید، 400 بدون JS برای ترکیب ناسازگار، AJAX و Excel. Benchmark و EXPLAIN طبق OPERATIONS؛ نتیجه واقعی قبل از عبور به 14 ثبت شود.

### پذیرش 14A

`python manage.py test order.test_scheduling_dashboard -v 2` سپس کل suite مرکز (47 تست مورد انتظار قبلی + 8 تست جدید). آزمون 7/14/30 دقیق، bucket آخر کوتاه، روز خالی، actual بسته، queue/unknown/overdue و ready_now، scope/MAC و packing، final_item/quantity و وزن ناقص، ظرفیت live، برابری drill-down و Excel، 400 cap بدون نتیجه ناقص، no-store و no write، رشد query. تست مرورگر: لینک از مرکز، تغییر تب و زبان، نوع نقطه عطف و بازه، جدول روزانه/هفتگی، لینک کارت‌ها و روزهای خالی، خروجی Excel از مرکز. Benchmark با --report dashboard طبق OPERATIONS روی داده آزمایشی نماینده؛ هنوز اجرا نشده است. لاگ دقیق Regression/کارایی 13C-3B نیز همچنان لازم است.

### 14A — تشخیص کارایی

سه نمونه benchmark واقعی توسط کاربر ارسال شده‌اند؛ total_ms میانگین 10651.50 و db_ms میانگین 976.78. این فاصله لزوماً زمان Python نیست (fetch/SQL compilation/template/layout و غیره). `python manage.py test order.test_scheduling_dashboard order.test_scheduling_center_performance -v 2` شامل 3 تست profile جدید برای جداسازی، reset exception، شمارش و عدم ثبت payload، پوشش phaseها و حفظ drill-down. اجرای واقعی هنوز لازم است. `--report dashboard --profile` با همان کاربر/فیلتر/dataset قبلی و 3 تکرار. پس از تعیین phase غالب، تغییر محدود و benchmark قبل/بعد؛ هدف پیشنهادی total_ms معمول کمتر از 2s روی همین workload، نه SLA تأییدشده.

### 14A-P1 — پذیرش تشخیص تفصیلی

`python manage.py test order.test_scheduling_dashboard order.test_scheduling_center_performance -v 2`؛ سه تست اضافه: جداسازی iterator/execute/rows/SQL size، پاک شدن capture و restore hook حتی exception؛ حذف شناسه و predicate از plan؛ برابری totals، review/live و drill-down و شمارش query cohort با profile-detail، وجود compile/fetch. تست واقعی PostgreSQL هنوز اجرا نشده. ابزار اختیاری باید خروجی قدیمی را بدون flag جدید حفظ کند؛ EXPLAIN خارج نمونه، عدم چاپ SQL/params/ردیف، estimated only. دستور OPERATIONS با همان نقش/فیلتر و dataset؛ بررسی 7/14/30، order و packing و نقش محدود، scope و cap بدون regression. مقایسه زمان دقیق با --profile معمولی؛ detail overhead دارد. نتیجه قبل از P2 ثبت شود.

### 14A-P2 — scoped PostgreSQL JIT

`python manage.py test order.test_scheduling_jit order.test_scheduling_dashboard order.test_scheduling_center_performance -v 2`

تست جدید order.test_scheduling_jit (8 روش): opt-out بدون DB، vendor دیگر بدون transaction، autocommit on/off، scope تودرتو، exception پایتون، خطای واقعی SQL (22012 و outer transaction سالم)، rollback-marked scope، read-only transaction. تست نهم در dashboard: JIT off فقط workload، on در render و پس از موفقیت/400 cap؛ مقایسه panel/review/live و URL با policy غیرفعال؛ jit_scope تفصیلی. PostgreSQL واقعی الزامی، اگر GUC jit ناموجود skip و پذیرش ناقص. تست‌های P1 به تأیید کاربر رسیده‌اند؛ P2 هنوز اجرا نشده. تست‌های scope، permission، no writes، query scaling، drill-down و Excel قبلی حفظ شوند. شمارنده کل query ممکن است به اندازه ثابت overhead مدیریت GUC/savepoint افزایش یابد؛ cohort queries نباید افزایش پیدا کنند. در benchmark EXPLAIN باید با policy یکسان محاسبه و jit:false در workload نماینده، بدون SET دستی؛ rollback/opt-out و JIT معمول سایر queryها را بررسی کنید. P3 و regression/browser کامل هنوز باز.

### 14A-P3 — ماتریس و پذیرش

P2: تست‌ها به تأیید کاربر و benchmark خودکار گرم 649.10ms. بررسی اولین فراخوانی P3.1 به تصمیم کاربر تعویق؛ ثبت زمان نخست حفظ، فعلاً شرط عبور گرم جداست. به معنی رفع یا تأیید cold latency نیست.

`python manage.py test order.test_scheduling_matrix order.test_scheduling_jit order.test_scheduling_dashboard order.test_scheduling_center_performance -v 2`

هفت تست جدید matrix: پوشش 12 سناریو، forwarding به فرمان اصلی و جداسازی حساب‌ها/عدم خروج username/payload، معیار strict warm و JIT از ابتدا off، 403/400 بدون success، پارامتر نامعتبر قبل از اجرا، fail خطای غیرمنتظره و نمونه ناقص. اجرا در این محیط انجام نشده.

پذیرش P3.2: روی PostgreSQL ایزوله، ماتریس 12 سناریو برای حساب دارای scope گسترده و حساب محدود با مجوز نوع سند مورد انتظار. تمام نمونه‌های بعد از اول <2000ms در سناریوهای مجاز (هدف پیشنهادی همین dataset، نه SLA)؛ قبل/حین JIT on/off، counts/size و عدم regression. 403 مورد انتظار را با نقش ثبت کنید و برای kind مجاز نمونه موفق بگیرید؛ 400 را با علت cap/فیلتر بررسی کنید. دست‌کم یک گزارش populated planned و actual برای هر kind مناسب؛ اگر milestone پیش‌فرض خالی است، milestone معتبر دارای داده انتخاب کنید. از داده ساختگی با SQL مستقیم روی production اجتناب کنید. first_ms فقط ثبت و defer؛ هیچ ادعای cold cache مستقل وجود ندارد. خروجی ماتریس و نقش/حجم داده (بدون شناسه خصوصی) در ROADMAP ثبت شود.

پذیرش P3.3: کل suite مرکز و گروه‌های مرتبط طبق همین سند؛ PostgreSQL check و makemigrations --check --dry-run، browser زبان fa/en، order/packing، 7/14/30 و day/week، planned/actual/live/reviews و حالت خالی، لینک و Excel از مرکز با همان count/scope، نقش محدود و cap 400، بررسی عدم write/عدم تماس Sepidar. نتیجه واقعی و تأیید کاربر قبل از 14B؛ Release Gate کامل جدا باقی است.

### 14A-P3.3 — بسته پذیرش

تست‌های P3.2 به تأیید کاربر رسیده‌اند؛ JSON benchmark ماتریس هنوز دریافت نشده. سه تست جدید در SchedulingDashboardTests (test_acceptance_order_populated_matrix_and_scope، test_acceptance_packing_populated_matrix_and_scope، test_acceptance_live_and_review_exports) با fixture populated برای بازه 7/14/30، grouping day/week، دو زبان، شمارش bucket/panel و مقدار/وزن، مرز گذشته/آینده، scope/transport، exact IDs در centre و exact document membership در Excel، کارت live/review و empty. اجرا نشده‌اند؛ تست‌های قدیمی حفظ شده‌اند. دستور کامل suite مرکز و check/migration dry-run، B01..B09 مرورگر و ثبت شواهد در [ACCEPTANCE_14A.md](ACCEPTANCE_14A.md). P3.1 deferred-by-user؛ معیار warm مستقل. نتیجه واقعی و تأیید نهایی 14A پیش از 14B؛ Release Gate جدا.

### 2026-12-07 — وضعیت تست و بازبینی

تست‌های P3.3 طبق گزارش کاربر موفق؛ تعداد و skip دقیق، matrix، browser و check/migration dry-run اعلام نشده. توسعه متوقف و اولویت بازبینی [صف سفارش‌ها](REVIEW_ORDER_FORECAST_QUEUE.md) است. تست‌های پیشین حفظ؛ صحت پوشش داده واقعی و eligibility مستقل از پاس‌شدن تست‌ها باید اندازه‌گیری شود. این تغییر فقط مستندات است؛ تست جدید یا اجرای تست در محیط دستیار ندارد.

## معیارهای پیشنهادی بازبینی عملیاتی — 2026-12-08 (طراحی باز)
این موارد نیازمندی/پذیرش پیشنهادی هستند؛ تست جدید نوشته یا اجرا نشده است. جزئیات و Gate در بخش ۵ [REVIEW_ORDER_FORECAST_QUEUE.md](REVIEW_ORDER_FORECAST_QUEUE.md).
| حوزه | سناریوهای لازم پس از تصویب |
|---|---|
| Calendar / performance | ۲ روز استاندارد و ۲۰ واقعی = +۱۸؛ مرحله بعد ۲ و ۵ = +۳؛ مجموع +۲۱ در واحد یکسان؛ ۸ و ۶ = -۲ در نقطه تکمیل یکسان؛ تعطیلی و override، mixed calendar، بازگشت/تکرار، داده و baseline نامعلوم |
| Traceability | چند GIO/Packing/Receipt و split/merge، تغییر و حذف، قفل و همزمانی، جمع مقداری، مغایرت و legacy ناقص بدون جعل |
| Forecast / UI | تمایز actual/declared/calculated، انحراف عملکرد و ETA slip، مرحله جاری تکمیل‌نشده، milestone خلاصه و جزئیات مستقل، object scope، GET بدون write/queue/Sepidar، حفظ history، تست PostgreSQL و مرورگر |

## A1 — معیار پذیرش طراحی مصوب؛ هنوز تست نوشته/اجرا نشده (2026-12-09)
مرجع [REVIEW_A1_CALENDAR_DESIGN.md](REVIEW_A1_CALENDAR_DESIGN.md). تست‌های پیشنهادی A1.1: unique family/version، timezone/weekday، clone مستقل، مجوز publish، race clone/publish/edit، guardهای ORM/bulk/raw SQL، عدم حذف/reparent نسخه منتشرشده، rollback migration جدید بدون آسیب 0013، regression suite موجود، check و makemigrations --check --dry-run و migrate --plan روی PostgreSQL ایزوله. A1.2–A1.5: precedence و import/conflict/coverage/zero duration/year boundary، نسخه پین‌شده و عدم تغییر تاریخی، provisional با علت، نمای یکپارچه multi-calendar با منشأ/نسخه/timezone، conflict same day، legacy unknown، scope/read-only و مرورگر. A2: قرارداد علامت مصوب جایگزین مثال علامت معکوس بخش قبل است: −۱۸ و −۳ = −۲۱، +۲ تعجیل؛ صفر خنثی و unknown جدا؛ stage current بدون تعجیل قطعی، bar/line و واحد مشترک. هر زیرمرحله قواعد و نتیجه مستقل به تأیید کاربر برسد.

## A1.1 — آزمون‌های پیاده‌سازی‌شده، پذیرش باز (2026-12-09)
`workflow.test_calendar_registry` شامل ۱۴ test method: ۷ آزمون validation/service/permission/clone/no operational writes/number reuse/invalid rollback، ۳ آزمون PostgreSQL guard (save/update/bulk/raw SQL/delete، identity/allocation/publication، metadata، scope restore)، ۴ آزمون PostgreSQL TransactionTestCase (رقابت clone، publish/edit، publish نسخه‌های مختلف، DDL guard roundtrip و حفظ ۹ guard قبلی). فایل‌های regression قبلی بدون تغییر. فرمان کامل و migrate/check در [OPERATIONS.md](OPERATIONS.md)، محیط PostgreSQL واقعی ضروری؛ skip به دلیل vendor غیر PostgreSQL پذیرش نیست. تست جدید نوشته شده ولی اجرای Django/PostgreSQL و migration در محیط دستیار انجام نشده؛ کاربر باید log pass/fail/skip و تأیید مرحله را اعلام کند. A1.2 قبل از Gate شروع نشود. UI/forecast جدید وجود ندارد؛ تست preview/upgrade انتخابی مربوط A1.3/A5 است.

## 2026-12-14 — پذیرش A1.1 و معیارهای پیشنهادی A1.2
کاربر موفقیت تست‌ها و Migrationها را به‌صورت کلی تأیید کرد؛ تعداد دقیق/skip و لاگ هر فرمان ارائه نشده، اجرای مستقل دستیار انجام نشده است. A1.1 user-confirmed. معیارهای A1.2 (هنوز تست نوشته/اجرا نشده): provisioning idempotent و preview read-only، precedence و coverage (complete/partial/gap/none)، CSV/JSON strict و atomic، overlap/duplicate/stale preview/replace، provenance، clone مستقل و publish با پوشش، guard childها و race، permission، حفظ 0013/0014 و regression، PostgreSQL واقعی و عدم side effect روی Policy/Forecast/queue. جزئیات و Gate در [REVIEW_A1_2_HOLIDAYS_DESIGN.md](REVIEW_A1_2_HOLIDAYS_DESIGN.md).

## A1.2 — تست‌های جدید و پذیرش باز (2026-12-14)
workflow.test_calendar_days (۱۴ test method): ۳ parser/dataset، ۷ service/provisioning/precedence/coverage/replace/stale/atomic/permissions/clone/delete، ۲ guard ORM/bulk/raw SQL و mode/timezone، ۲ PostgreSQL race override/publish و DDL roundtrip با حفظ ۹ guard قدیمی و ۲ guard registry. A1.1 fixture به holiday_mode=none تغییر کرده تا آزمون ساختار مستقل معتبر باشد؛ assertionها حفظ، official publication coverage در تست جدید. اجرای PostgreSQL واقعی، check، migration dry-run/plan، import preview/apply در portal_test لازم است؛ تست‌های PG skip نشوند. اجرای واقعی دستیار انجام نشده است. پوشش ایران/گمرک، تست موتور/UI و ارتقای انتخابی خارج مرحله‌اند. [راهنما](OPERATIONS.md).

### A1.2 — اصلاح فراخوانی حذف در تست (2026-12-15)
گزارش کاربر از اجرای ۲۸ تست: یک AttributeError در `CalendarDayGuardTests.test_published_children_immutable`؛ `RelatedManager.delete()` معتبر نیست. تست اکنون `batch.holidays.all().delete()` را داخل همان `rejected` با `assertRaises(IntegrityError)` و `transaction.atomic()` اجرا می‌کند. معیار عدم حذف child نسخه Published و سایر assertionها بدون تغییر. ابتدا `python manage.py test workflow.test_calendar_days.CalendarDayGuardTests.test_published_children_immutable -v 2`، سپس `python manage.py test workflow.test_calendar_registry workflow.test_calendar_days -v 2` (انتظار ۲۸ تست موفق بدون skip PostgreSQL) در portal_test؛ regression و check/makemigrations dry-run/migrate plan طبق OPERATIONS. اجرای مجدد هنوز انجام نشده و A1.2 پذیرش نشده است.

## سیاست keepdb و گزارش پذیرش A1.2 — 2026-12-15
اجرای روزمره با `--keepdb` مجاز و ترجیحی است، اما هیچ تغییر نتیجه، assertion، fixture، isolation، guard یا پوشش تست قابل قبول نیست. Migrationها فعال؛ تست PG skip نشود. برای پذیرش نهایی و migration/DDL/history ناسازگار یا drift از DB تمیز (بدون keepdb) استفاده شود؛ اختلاف clean/reused blocker است و باید رفع شود. mode/SHA/backend/labels/pass/fail/skip/time ثبت شود؛ parity هنوز اندازه‌گیری نشده. کاربر موفقیت تست‌ها پس از e590c24a494a4603333c5ef398112ea965f8bd37 را اعلام کرد؛ لاگ و شمارش دقیق و نتیجه جداگانه هر فرمان در دست نیست. پذیرش عملیاتی provisioning/import/idempotency/coverage و عدم side effect باز است؛ A1.3 هنوز شروع نشده. [OPERATIONS](OPERATIONS.md).

## A1.3 — معیارهای پیشنهادی (2026-12-15؛ طراحی باز)
A1.2 طبق گزارش کاربر تأیید؛ جزئیات خام پذیرش عملیاتی در دست نیست. A1.3 هنوز تست نوشته/اجرا نشده: legacy dates/status/fingerprint parity؛ exact published FK/PROTECT، draft rejection، snapshot/materialization/clone، guard ORM/bulk/raw SQL و حفظ 0013–0015، race publish/link، mixed calendars/timezones، override precedence، zero-day و مرز start-exclusive/end-inclusive، coverage gap/partial/unknown در add/elapsed واقعی و عدم هشدار تقویم مصرف‌نشده، overdue و چند route، propagation تا shipment/milestone/history بدون تغییر actual/declared و incomplete/cancelled، deterministic fingerprint، query scaling و عدم شبکه/side effect، عدم ارتقای سفارش خودکار. آزمون keepdb روزمره و clean acceptance مطابق سیاست. جزئیات [طرح A1.3](REVIEW_A1_3_ENGINE_INTEGRATION.md).

## A1.3a — ماتریس اجرایی (2026-12-16)
workflow.test_policy_calendar_link: ۱۲ test method نوشته‌شده؛ exact version/materialization/precedence (makeup و override)/provenance/no-op/no forecast write؛ clone و repin بدون latest و حفظ local legacy؛ permission/draft/published rejection؛ compile mixed، query capture بدون registry؛ legacy snapshot/fingerprint/date parity؛ validation corrupt data و snapshot جعلی با digest معتبر؛ partial/none و حذف batch superseded؛ PG bulk/raw SQL guard و scope restoration؛ race attach/publish؛ schema reverse/forward بدون link و رد lossy reverse. Regression: workflow.test_policy_calendar_link workflow.test_calendar_registry workflow.test_calendar_days workflow.test_scheduling_models workflow.test_scheduling_policies workflow.test_configured_scheduler workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values workflow.test_scheduling_protection workflow.test_scheduling_guard_migration workflow.test_scheduling_concurrency order.test_forecast_history order.test_scheduling_business_rules order.test_operational_scheduling order.test_scheduling_portal. دستورات keepdb و clean در OPERATIONS. هیچ آزمون Django/PostgreSQL در محیط دستیار اجرا نشده و PASS ادعا نمی‌شود؛ اندازه‌گیری زمان و scaling واقعی باز. Coverage warnings/Provisional، integration history و per-order pin در A1.3b/c/A5؛ تست این قراردادها در مرحله خود.


## A1.3a — رفع خطای بررسی JSONField خالی در Django 4.2.0 (2026-12-17)
- نتیجه گزارش‌شده کاربر: smoke اختصاصی بدون خطا؛ Regression ۱۱۹ تست، ۱ شکست در `order.test_scheduling_portal.SchedulingPortalTests.test_calendar_weekdays_and_exception` (پاسخ ۲۰۰ به‌جای ۳۰۲). خطای فرم با بررسی مستقیم: `Constraint “wf_sched_calendar_link_pair” is violated.`
- علت: باگ Django 4.2.0 در ارزیابی `JSONField(None)` به‌عنوان JSON `null` به‌جای SQL NULL در `CheckConstraint.validate()`؛ upstream Django ticket #34754، اصلاح‌شده در سری 4.2.x. این اشکال در `full_clean()` برای تقویم Legacy بدون لینک ظاهر می‌شود، نه در قید صحیح PostgreSQL.
- تغییر محدود: فقط هنگام خالی بودن هر دو فیلد مرکزی، `WorkflowCalendar.validate_constraints()` بررسی ORM قید جفتی را کنار می‌گذارد؛ `clean()` همچنان هر حالت ناسازگار را رد می‌کند؛ UniqueConstraintهای دیگر، CHECK واقعی دیتابیس، triggerهای 0013 و 0016 و محافظت نسخه منتشرشده فعال می‌مانند. Migration، schema، requirement، engine، history و Forecast بدون تغییر.
- یک تست جدید (مجموعاً ۱۲ تست اختصاصی): `full_clean()` و ذخیره تقویم Legacy، حفاظت UniqueConstraint، رد دو حالت ناسازگار، و صحت `full_clean()` پس از لینک نسخه Published. تست پورتال موجود بدون تغییر معیار `302` نگه داشته شد.
- اجرای اصلاح در محیط دستیار امکان‌پذیر نبود؛ پذیرش باز. ابتدا `workflow.test_policy_calendar_link` و تست پورتال ناموفق را با `--keepdb` اجرا کنید، سپس Regression کامل یکسان با keepdb و clean؛ بدون Skip PostgreSQL و با حفظ test DB اختصاصی.


### 2026-12-17 — وضعیت داده و Gate مرورگر A1.3a
کاربر گزارش کرد هیچ Policy در `portal_test` موجود نیست. بنابراین UI-01 بدون ردیف و UI-02…UI-07 تا ساخت Draft **BLOCKED**؛ آزمون برچسب Draft/Published تنها با ID واقعی. راهنمای ساخت یک Draft مصنوعی، غیرفعال و idempotent در [چک‌لیست پذیرش](ACCEPTANCE_A1_3A_PORTAL.md) قرار گرفت. `test_portal_test` جدا و قابل حذف/بازسازی برای Clean Django test است، نه منبع fixture مرورگر. پس از ایجاد Draft باید سناریوها دوباره آزمایش و نتیجه واقعی مستقل ثبت شوند.


### 2026-12-17 — نتیجه Clean Regression و مانع Schema پرتال آزمایشی
- گزارش کاربر: همان Regression بدون `--keepdb` **PASS** شد؛ اجرا توسط کاربر در Django test database `test_portal_test` و تعداد دقیق تست/skip در خروجی این پیام ارائه نشده است. PASS فنی نیازمند پذیرش عملی جداست.
- گزارش کاربر: Migration `workflow.0016_policy_calendar_link` در دیتابیس مرورگر `portal_test` هنوز اعمال نشده و صفحات ویرایش خطای دیتابیس می‌دهند. این نقص در DB پرتال است، نه شکست تأییدشده Migrationهای `test_portal_test`.
- روش رفع فقط در Ubuntu ایزوله کاربر: تأیید connection settings `ENGINE=django.db.backends.postgresql`, `NAME=portal_test`, `HOST=db`, `USER=portal_test`؛ بررسی `dc exec web python manage.py showmigrations workflow` و `dc exec web python manage.py migrate workflow 0016_policy_calendar_link --plan`؛ پس از تأیید برنامه مهاجرت، `dc exec web python manage.py migrate workflow 0016_policy_calendar_link`، سپس `showmigrations` و `check`. `--fake`، حذف حجم دیتابیس، `dc down -v` و اعمال در production ممنوع. اگر plan غیرمنتظره یا fail بود، بررسی و توقف.
- آزمون مرورگر UI-01…UI-07 تا اعمال واقعی Migration و تأمین Draft مصنوعی لازم هنوز **BLOCKED** است؛ هیچ پذیرش مرورگر یا اجرای Migration توسط دستیار ادعا نمی‌شود؛ A1.3b همچنان gate نشده است.


### 2026-12-17 — تست‌های تکمیلی خوانایی فرم و فهرست زمان‌بندی
چهار متد \`order.test_scheduling_portal.SchedulingPortalTests\` اضافه شد: timezone select با نمایش UTC و رد مقدار نامعتبر؛ markup انتخابگر شمسی و ذخیره تیک خالی به‌عنوان تعطیل؛ مرتب‌سازی تاریخ موثر استثناها مستقل از ترتیب درج؛ header پنج جدول و مثال‌های محاسبه مرحله. آزمون مرورگر انتخاب تاریخ شمسی (تبدیل دوسویه به Gregorian)، واکنش responsive/RTL و نگهداری فیلدهای قدیمی در [چک‌لیست مرحله](ACCEPTANCE_A1_3A_PORTAL.md). هیچ تستی از این تغییر در محیط دستیار اجرا نشده؛ نتایج قبلی کاربر مربوط به SHA پیشین‌اند.


تکمیل آزمون‌های UI (2026-12-17): چهار متد جدید زبان فارسی را با cookie صریح تثبیت می‌کنند تا وابسته به LANGUAGE_CODE محیط اجرا نباشند. نتیجه واقعی اجرای Django هنوز pending است.

### 2026-12-17 — اصلاح تراز سربرگ‌ها و راهنمای کاربرد مسیرها (پذیرش باز)
- بازخورد کاربر بعد از بسته UI: در `/workflow/scheduling/<ID>/` مقادیر ردیف‌ها وسط‌چین‌اند اما سربرگ‌ها همچنان وسط‌چین نیستند؛ مسیر فهرست `/workflow/scheduling/` نیز باید سربرگ و مقادیر هم‌تراز داشته باشد. علت ظاهری: استفاده از `text-center` روی `table` برای غلبه بر قواعد قالب Metronic روی `th` کافی نیست؛ اصلاح با CSS `thead > tr > th { text-align: center !important; }` فقط روی کلاس محدود `scheduling-policy-table` در دو قالب.
- توضیح «مسیرها» در خود صفحه جزئیات به فارسی و انگلیسی ثبت شد: مبدأ/مقصد، شرط، فعال بودن، اولویت مرتب‌سازی نه انتخاب قطعی، تفاوت `alternatives` و `parallel`، نمونه مفهومی حمل هوایی و عدم تغییر وضعیت واقعی سفارش. مطابق کد `configuration.validate_policy` مسیر فعال تعریف‌شده می‌تواند خروجی پیش‌فرض یک مبدأ را جایگزین کند؛ هشدار این رفتار در سند طراحی باقی است.
- فقط قالب‌های index/detail، CSS جدید و یک متد تست markup دو زبان به همراه مستندات تغییر می‌کنند؛ no schema/migration/seed/worker/queue/forecast/permissions/operational write. تست Django/مرورگر بعد از کامیت توسط دستیار اجرا نشده و پذیرش کاربر همچنان باز است. معیار اصلی بصری: computed `text-align:center` روی همه `th`های پنج جدول جزئیات و جدول فهرست با Chrome واقعی، در هر دو زبان و عرض موبایل/دسکتاپ؛ ردیف‌ها و دکمه‌ها حفظ شوند.

## A1.3b — pure coverage and component calculation (2026-12-19)
- `workflow.test_scheduling_coverage.CalendarCoverageTests`: ۱۵ تست pure (complete/partial/unknown/none و gap/start excluded/end included؛ روز تعطیل ردشده؛ override/makeup و fallback؛ zero/skip/unused/entry؛ elapsed, restart, overdue؛ calendars/timezone/DST/leap/year boundary؛ parallel/alternatives/scenario index؛ cancelled/blocked؛ exact Legacy JSON/fingerprint؛ bounded 10000 days و malformed snapshot).
- `workflow.test_policy_calendar_link.PolicyCalendarLinkTests.test_compiled_coverage_provisional_and_read_only_without_registry_or_daily_queries` و `test_compiled_continuous_calendar_has_no_holiday_dependency`: snapshot نسخه دقیق، وضعیت estimated/provisional، partial/unknown/none، Legacy class، عدم query registry در compile و صفر query در pure calculate، عدم تغییر شمارش forecast/queue. به تست‌های A1.3a اضافه شد، بدون تضعیف assert.
- اجرای واقعی دستیار: Python 3.12.16، `python -m unittest workflow.test_scheduling_coverage workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values`: ۳۹ تست PASS، صفر fail/skip؛ ۱۰۰۰ cross-check قطعی با oracle روزانه و py_compile پنج فایل PASS. این نتایج مستقل از Django هستند؛ هر دو تست ORM، Regression keepdb/clean، check و browser: NOT RUN (Django/PostgreSQL در دسترس نبود).
- Regression همان ۱۶ ماژول A1.3a + workflow.test_scheduling_coverage؛ دو اجرا با labels یکسان؛ [دستور و Gate](OPERATIONS.md). هیچ PG skip قابل قبول نیست. [پذیرش عملی backend-only](ACCEPTANCE_A1_3B_PORTAL.md) شامل مسیرهای قدیمی و آزمون غیر UI؛ A1.3c پس از تأیید.

## A1.3c — propagation/history/version pin assertion
- `workflow.test_scheduling_coverage_values.CoverageValuesTests`: ۸ تست pure (status_without_coverage vs other uncertainty؛ declared/actual/mixed؛ guard estimated؛ incomplete/cancelled؛ legacy/full linked shape؛ saved route roundtrip/day-level fingerprint؛ explicit map mismatch؛ bad metadata). ۴۵ pure قبلی (۱۵ coverage + ۲۴ engine/configuration/history + ۶ business rules). اجرای واقعی `python -m unittest workflow.test_scheduling_coverage_values workflow.test_scheduling_coverage workflow.test_scheduling_engine workflow.test_scheduling_configuration workflow.test_scheduling_history_values order.test_scheduling_business_rules` روی Python 3.12.16: ۵۳ PASS، fail=0 skip=0؛ py_compile ۱۱ فایل PASS.
- `order.test_scheduling_calendar_history.CalendarHistoryTests`: ۴ تست ORM (preview bilingual + no writes + exact-map rejection؛ legacy initial/idempotency/immutable + explicit upgrade, first receipt persisted details، milestones/step metadata/history selected؛ declared then central actual priority؛ saved/live first candidate roundtrip). این تست‌ها نوشته شدند اما Django/PG/Chrome در محیط دستیار در دسترس نبود؛ NOT RUN. Test fixtures فقط test_portal_test و publish مصنوعی تحت TestCase، بدون اجرای عملیاتی.
- Regression تمام ماژول‌های A1.3b به اضافه coverage_values، calendar_history و order.test_scheduling_milestones test_allocation_milestones test_shipment_milestones test_milestone_history؛ labels یکسان keepdb و clean در OPERATIONS. لاگ raw/count/skip و پذیرش عملی [A1.3c](ACCEPTANCE_A1_3C_PORTAL.md) باز. A1.4 تا Gate شروع نشود.

- A1.3c browser T08 actual receipt PASS (user-reported 2026-12-20). T09/T10 pending. Order-list Quick Packing link correction requires 5 dedicated tests and role-based browser regression; see [order list regression](../../order/ORDER_LIST_FIX.md). No full phase acceptance.

- 2026-12-20: T09 automated PASS (user-reported, 4 defined tests; raw count/skip not supplied), manual revision comparison BLOCKED (no history on QA orders). T10 PASS user-reported (count-only evidence, raw counts not supplied). Quick Packing link confirmed by user, role-specific and 5-test regression results pending. Final same-label keepdb/clean suite in OPERATIONS; explicit browser exception decision pending.


## Portal completion Phase 1A cases

See ACCEPTANCE_PORTAL_PHASE1A.md. Automated cases include all six trade stages, earlier/unknown/closed states, partial capacity, return preservation, legacy form, view-only POST rejection, separate quantity gates, physical forecast compatibility and PostgreSQL concurrent allocation by two documents. The concurrency case exercises the locked service/write protocol with separate database connections. The original regression remains required. T09 A1.3c browser-only exception does not waive the new Phase 1A checks.

### PH1A-FIX-01

| Case | Expected regression coverage |
| --- | --- |
| Quick GIO queryset and DataTable POST | Authorized request passed into `ready_orders`, required FK joins compiled with the inferred `only()` optimization disabled. Two pages return the eligible in-scope orders and live capacities 70 and 100. Ineligible and out-of-scope orders are absent. |
| Quantity formatting | Display uses group separators and the raw picker cap is `1234000.25`. If conservative capacity drops to `1233999.25`, both the available display and the raw attribute reflect the lower value. |
| Layout and planning permission | Planning and Consolidation render after the operational grid as siblings. Persian and English explanatory text appears for a permitted planner. The role with order view only sees the picker explanation. The Packing layout regression still runs. |
| Header and weight access | Planning checks `order.view_order` first and only then `workflow.view_workflowforecast`. The weight permission is checked separately. Partial-success header, one persisted success, document lock and effective weight are asserted. |

Owner evidence at `6e157818` before PH1A-FIX-01 was 171 tests in 23.220s, two failures and two errors on PostgreSQL 19.0 with `--keepdb` and dedicated `test_portal_test`. The assistant's runs for that correction were **NOT RUN** because Docker access was denied. See PH1A-FIX-02 below for the subsequent owner result and current gate.

### PH1A-FIX-02

| Case | Expected regression coverage |
| --- | --- |
| Cold Quick GIO GET | Before each of the three direct HTTP GETs, the integration test clears theme registries using `KTTheme.init()`. Each response is 200 with the portal body marker and the expected Persian/English text, panel order and role filtering. The test restores shared theme state and retains the Packing assertion. |
| Header and permissions | The existing header test covers partial success, persisted badge, permissions and weight after real layout initialization. Test cleanup restores the previous theme state. |
| Technical and manual gates | Run the four original targets with the previously failing integration method listed first, then the ten Phase 1A modules with `--keepdb`. Final clean DB regression, schema checks and owner verification of P1A-T01–T09 follow. |

Most recent owner evidence after PH1A-FIX-01 is 171 tests in 24.254s, zero failures and three `KeyError: 'body'` errors in subtests of the same layout integration method. The PH1A-FIX-02 Django tests, live DB preflight and browser checks are **NOT RUN** by the assistant because Docker socket access was denied. [Commands and portal acceptance](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1A-FIX-03

| Case | Expected regression coverage |
| --- | --- |
| P1A-T10 Quick GIO preview | Save synthetic trade-stage GIO through HTTP and open its preview from the returned URL. Original-only and distinct mapped trade/original cases retain the supplier/currency group and the original accounting reference in snapshot and payload. Trade-only, missing currency and unmapped original fail with a specific message. Preview creates no group, fetches no Sepidar rate and makes no external send. |
| P1A-T11 scoped weight form | Render the real form with a scoped editor. Test the literal endpoint, CSRF-required POST, positive and zero override, refresh, automatic reset, calculated and incomplete weight, invalid input, 404 out of scope and 409 locked. The existing permission test checks 403 and existing math tests retain the numeric boundaries. The simulated JS check exercises URL selection, DOM updates and errors with no network. |

Owner evidence after PH1A-FIX-02 is PASS for targeted, ten-module and clean runs and manual T01–T09. Django check reported six warnings and zero errors, makemigrations no changes and migrate --plan no operations. Owner then observed T10 and T11 failures. After PH1A-FIX-03, the six focused modules, ten-module regression, clean run, checks and manual cases are **NOT RUN** by the assistant because Docker access was denied. [Commands, fixture limits and portal checks](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1A-FIX-04

| Case | Expected regression coverage |
| --- | --- |
| Preview HTTP fixture | Three bulk-created items share a synthetic purchase group created in the method. All five preview cases run after fixture setup and continue to assert the original accounting reference for valid groups. |
| Scoped weight HTTP fixture | The bulk-created item has its own synthetic purchase group. Existing CSRF, permission, scope, lock, calculated and incomplete weight, manual and zero override, refresh and reset checks run after fixture setup. |

After PH1A-FIX-03 the owner reported 95 tests in 9.069s with two PostgreSQL `NotNullViolation` errors on `extra_data_item.purchase_group_id`. The owner also confirmed the missing currency in the operational preview case and later reported both operational issues resolved. The PH1A-FIX-04 two-method run, six focused modules, ten-module suite and clean verification are **NOT RUN** because Docker socket access was denied. [Commands and T10–T11 portal checks](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1A-CLOSE-01 — Accepted 2026-12-23

| Gate | Final owner evidence |
| --- | --- |
| PostgreSQL with `--keepdb` | Six focused and ten Phase 1A modules **PASS**. |
| Clean PostgreSQL test DB | Both suites **PASS**. |
| Portal | T01–T09 **PASS**. T10 preview and T11 manual weight resolved. Manual zero and automatic reset **PASS**. |
| Earlier Django checks | Six warnings, zero errors, zero migration changes and no pending operations. No fresh checks in the closure increment. |

The owner explicitly accepted Phase 1A and approved entry to Phase 1B. The historical failures and assistant **NOT RUN** entries above remain valid for their respective runs. Final successful run counts, durations and logs were not supplied. [Closure evidence](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1B-DESIGN-01 — Historical design gate

Future regression covers proposal-only and mixed draft creation, draft-stage and scope guards, explicit confirmation against live capacity, race conditions with existing writers and draft exit, idempotency, and isolation from Excel, carton, allocation/history, warehouse and Sepidar. Existing Phase 1A suites remain part of the future technical gate. The owner approved the independent model and D1–D6 on 2026-12-23. All new database, HTTP and portal checks for Phase 1B remain **NOT RUN / PLANNED**. The historical read-only checkpoint stop was resolved by the owner checkpoint recorded below. No additional Phase 1A runtime tests were run in this documentation-only checkpoint preparation. [Approved design, test matrix and draft portal checklist](DESIGN_PORTAL_PHASE1B.md).

### PH1B-IMPLEMENT-01 — Local code, PostgreSQL and browser gates open

| Case | Expected coverage | Codex status at implementation |
|---|---|---|
| Model and install | `order.test_packing_proposal_migration` runs the real additive transition and empty rollback on PostgreSQL, preserving operational rows and event values. `order.test_packing_proposals` covers the numeric domain, pending uniqueness and terminal audit/ID constraints. A full clean test database applies the entire graph and the existing trigger. | NOT RUN |
| Workflow and HTTP | Scope and MAC, stage allowlist, CSRF, cold GET, zero-GIO save, atomic mixed create, edit/cancel revisions, same-document duplicates, unknown/locked draft, Quick and legacy forward blocking, return, generic and admin guards. | NOT RUN |
| Writer races | `order.test_packing_proposal_concurrency` uses real concurrent PostgreSQL requests for confirm/retry/cancel/transition, competing drafts and actual Quick/legacy allocations, GIO reduction and GIO delete. Expected one allocation per available balance and no partial history. | NOT RUN |
| Actual isolation | Dedicated tests compare balances, history, receipts, totals, workbook cells, transfer plan and preview before and after proposal save. Confirmation records one actual INSERT. | NOT RUN |
| Regression | Phase 1A's six and ten module labels, plus Packing permissions, stage, Excel, Overview, carton, transport schedule, Sepidar, history and milestone modules. Run sequentially with keepdb and again with a clean PostgreSQL DB. | NOT RUN in Phase 1B |
| Static and pure | Python source parsing, migration graph review, JS parse, diff checks, and pure GIO weight math/business rules. | 14 pure tests PASS, zero failure/error/skip. Static verification recorded separately. |
| Manual | B01–B04 at the existing QA portal. Compare Arabic-script RTL and English LTR, saved state and real operational rows. | NOT RUN |

See [acceptance commands and observations](ACCEPTANCE_PORTAL_PHASE1B.md).

### PH1B-FIX-01 — Fixture SKU and rendered permissions

The owner reported **22 PostgreSQL tests in 49.987s, FAILED (failures=1, errors=1)** on the Phase 1B local worktree over `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`. Test database reuse mode and skip count were not reported.

| Case | Correction and expected result |
|---|---|
| Actual isolation error | `QA-SALES`, `QA-TRADE` and `QA-PROP` fit the existing 10-character SKU field. The three items, purchase group, part numbers, Sepidar references and all isolation comparisons remain in the test. |
| CSRF and role assertion failure | Check the add element's HTML ID, the edit/cancel/confirm controls and `can_edit_proposals` in the relevant view contexts. The changer keeps the minimal template. The test still checks missing CSRF, accepted editor POST, rejected role POST/search and invalid or locked parent states. |
| Manual fixtures | Verify the distinct short `P1B-*` SKUs in the existing Quick Packing search. Re-running setup should return the same fixture IDs and preserve descriptive order titles and part numbers. |

در زمان PH1B-FIX-01، دسترسی Docker برای اجرای Codex رد شد. مالک سپس اجرای موفق را گزارش کرد و شمارش و حالت DB را ارائه نکرد. نتیجهٔ اجرای مستقل PH1B-UX-01 در بخش بعد و سند پذیرش است. [فرمان‌ها و موارد عملی جاری](ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-01 — یک جدول، یک Selected Items و یک Save

مالک موفقیت پس از PH1B-FIX-01 را بدون تعداد یا حالت DB گزارش کرد و ظاهر جداگانه را رد کرد. نتیجهٔ فنی این increment و پذیرش مالک مستقل است.

| پوشش | انتظار |
|---|---|
| DataTable | readiness واقعی و صرفاً پیشنهاد، هم‌پوشانی بدون تکرار، scope/MAC و سند، SKU و پارت مؤثر، فیلتر و مرتب‌سازی، شمارش و صفحهٔ بعد، رشد ثابت query و GET خواندنی |
| ساخت و ویرایش | فرم واقعی و `proposal_commands` در یک POST، ساخت فقط پیشنهادی، تغییر و تأیید همان مقدار، چند تصمیم، rollback هدر و همهٔ ردیف‌ها، ظرفیت عوض‌شده بدون تبدیل به پیشنهاد |
| نسخه و رقابت | replay تأیید مقدار تغییرکرده روی دو اتصال، stale، رقابت GIO و Quick/legacy، محدودیت حذف و گذار، مهاجرت قبلی forward/rollback |
| مجوز و نمایش | CSRF، نقش محدود، locked و scope، ردیف‌های مشترک واقعی/باز/بسته، نشان تأیید بدون تکرار، سابقهٔ حذف، هیچ ورودی فرم واقعی روی پیشنهاد |
| گزارش و عملیات | جمع واقعی، کارتن، وزن، حجم، قیمت، Excel، Overview، رسید، سپیدار preview، trigger، milestone و گزارش حمل با regression موجود |
| مرورگر U01–U06 | NOT RUN، در انتظار مشاهدهٔ صریح مالک |

در ۲۰۲۶-۱۲-۲۳، PostgreSQL 19.0 و `test_portal_test` مبنای اجرای مستقل بودند. پنج بستهٔ اصلی در `--keepdb` و حالت clean هرکدام ۵۶۹ اجرا داشتند. ۶۱ تست تکمیلی به گیت clean اضافه شدند. شمارش، زمان و DB هر بسته در سند پذیرش است. همهٔ اجراهای نهایی صفر شکست، خطا و skip داشتند. Quick Packing به‌تنهایی به DB نیاز نداشت. fixture رگرسیون ارز، برند و قیمت درخواست Django دارد و assertionهای قبلی حفظ شده‌اند.

[فرمان‌ها، وضعیت اجرا و راهنمای پرتال](ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-02 — پالایش UI

| پوشش | معیار | وضعیت |
|---|---|---|
| سوابق رد | آکاردیون پیش‌فرض بسته فقط برای cancelled، count و مجموع تاریخی درست، تأیید فعال مستقل و سابقه حذف‌شده محفوظ | HTTP assertions افزوده، DB NOT RUN؛ U07 NOT RUN |
| عامل و زمان | ثبت/تصمیم از فیلدهای موجود، نام واقعی یا username، بدون افشای سفارش خارج از scope، تقویم مشترک | HTTP assertions افزوده، DB NOT RUN؛ U08 NOT RUN |
| تعداد/metadata | total مؤثر مستقل از مانده و ظرفیت؛ نبود هفت ستون مخفی unified، وجود metadata مجاز، query رشد ثابت، ستون‌های حالت قبلی سازگار | HTTP tests افزوده، DB NOT RUN؛ U09 NOT RUN |
| عدد | حذف صفر اضافه و grouping بدون تغییر value/defaultValue و precision؛ min/max/step، خطای ۵ اعشار، rollback همچنان معتبر | Node: ۲ PASS؛ Django NOT RUN؛ U10 NOT RUN |
| Regression | suiteهای UX-01 شامل permission، رقابت، migration و خروجی واقعی در keepdb و clean؛ preflight ایزوله | NOT RUN، Docker permission denied |

شواهد UX-01 تاریخی هستند. ۱۴ تست مستقل Python موفق، syntax Python و JS (inline با جایگزینی تگ قالب)، JSON/کلیدهای ترجمه و diff check موفق. [فرمان‌ها و پذیرش عملی](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02).

### PH1B-UX-02-FIX-01

در گیت FIX-01، هر دو درخواست GET و POST انتخابگر، pk، دکمهٔ نوع صحیح، نوع میدان‌ها، brand/weight/currency و پنهان‌بودن قیمت برای نقش فاقد مجوز، نبود ستون metadata و مرتب‌سازی تعداد کل باید تأیید شوند. اجرای متمرکز ۴۴ PASS پس از بازتولید ۲ error داشت. Smoke مرورگر واقعی و تست DB آن PASS بودند. گیت کامل ۵۷۱ اجرای keepdb و ۶۳۲ اجرای clean، صفر شکست/خطا/skip بود. مالک در تحویل UX-03 نتیجهٔ دستی U01–U10 را برای همین نسخه PASS گزارش کرد. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03 — برنامهٔ آزمون و وضعیت واقعی

| سناریو | انتظار برنامه‌ریزی‌شده | وضعیت |
|---|---|---|
| U11 | ویرایش مستقیم در scope مجاز، no-op بدون افزایش revision، تأیید مقدار ویرایش‌شده، Undo، تعارض نسخه و rollback | NOT RUN |
| U12 | قالب زنده و مکان نشانگر، paste، اعشار و ارقام فارسی/عربی/لاتین، رد ورودی نامعتبر و payload بدون جداکننده | NOT RUN |
| U13 | کامنت سادهٔ مستقل روی سند ذخیره‌شده | BLOCKED |
| U14 | کامنت ساده با هویت دقیق ردیف واقعی ذخیره‌شده | BLOCKED |
| U15 | دسترسی مستقل به تاریخچهٔ پیشنهاد بعد از رد، تأیید و حذف ردیف واقعی | BLOCKED |
| U16 | دسترسی نقش و MAC، هویت دقیق، CSRF، رشد تعداد query و استقلال از Save و عملیات | BLOCKED |

هیچ تست UX-03 اجرا نشده است. BLOCKED در U13–U16 به ناسازگاری معماری ذخیرهٔ شناسه اشاره دارد. آزمون‌های متمرکز، رگرسیون کامنت، گیت موجود keepdb/clean و Chrome در فارسی و انگلیسی برای پیاده‌سازی بعدی برنامه‌ریزی می‌شوند. [معماری و مسدودکننده](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)

#### ادامهٔ مصوب UX-03

| گروه | آزمون و انتظار |
|---|---|
| U11 | `order.test_packing_comments.PackingDirectEditTests` و suite پیشنهاد، بدون edit اضافی و rollback کامل؛ Chrome با Undo و تأیید مقدار |
| U12 | `packing_numeric_display.test.js` و `packing_ux03_browser.mjs`، DOM واقعی و payload خام پس از Save |
| U13–U16 | `order.test_packing_comments`، CSRF، سطح خواننده، MAC، جدا بودن IDها، ثبت مستقل، ۶۴ بیت، شمارش گروهی و نمایش تاریخچه |
| Migration | `order.test_packing_comment_migration`، rollback خالی و forward، بررسی عدم تغییر shared Comments و بازیابی leaf کامل |
| Gate | همهٔ بسته‌های قبلی و UX-03 در `test_portal_test` با keepdb و clean، به‌علاوهٔ رگرسیون مکمل؛ Chrome فارسی RTL و انگلیسی LTR؛ شواهد در پذیرش |

وضعیت دستی U11–U16 برای مالک NOT RUN است. وضعیت BLOCKED قبلی فقط به بررسی تاریخی پیش از تصویب ذخیرهٔ ایزوله مربوط بود.

نتیجهٔ ثبت‌شدهٔ UX-03 روی PostgreSQL 19.0 و `test_portal_test`: ۲۶ PASS متمرکز، پنج PASS Node، گیت ۵۸۰ keepdb و ۶۴۱ clean با صفر failure/error/skip، و Chrome واقعی در انگلیسی LTR و فارسی RTL. rollback خالی 0150، کلید ۶۴ بیتی هر سه هدف و عدم تغییر schema و دادهٔ shared Comments در تست‌های متمرکز پوشش دارند. [شواهد، شمارش و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-03-manual-acceptance--u11u16)

## PH1B-UX-04

U11–U16 در UX-03 طبق گزارش مالک PASS هستند. گزارش اعمال 0150 در QA از مالک است. جدول زیر برنامه و وضعیت پذیرش دستی است. نتیجهٔ فنی گزارش‌شدهٔ مالک و وضعیت اصلاح در بخش FIX-01 آمده‌اند.

| سناریو | پوشش و انتظار | وضعیت |
|---|---|---|
| U17 | `order.test_packing_proposals.PackingProposalTests` با `test_proposal_total_is_effective_order_quantity_not_remaining_capacity`، `test_overlapping_proposals_refresh_only_after_actual_allocation` و `test_proposal_remaining_quantity_queries_are_batched`؛ سه مقدار مستقل، تغییر بعد از تأیید واقعی و تعداد query ثابت برای ۱ و ۱۱ پیشنهاد. سناریوهای ساخت بدون GIO و جست‌وجو نیز مانده را بررسی می‌کنند. | NOT RUN |
| U18 | `order.test_packing_comments.PackingCommentsTests.test_comment_actions_identify_targets_and_group_proposal_decisions` و `order.test_quick_packing_i18n.QuickPackingTranslationTests.test_proposal_remaining_label_is_available_in_all_packing_locales`؛ تم، شکل، عنوان، شمارش و ترجمه. `packing_ux03_browser.mjs` و `packing_ux03_live.py` پوشش staged و persisted، چیدمان دو جهت، تأیید، Undo و تاریخچه را تکمیل می‌کنند. | NOT RUN |
| رگرسیون | `test_csrf_payload_validation_and_generic_routes` و `test_legacy_read_compatibility_and_unrelated_comment_delete` قرارداد JSON و کامنت قدیمی را پوشش می‌دهند. رد عمومی multipart حذف و آزمون‌های ارسال معتبر و نامعتبر جایگزین شدند. [فرمان و ترتیب](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04) | NOT RUN |
| U19 | `order.test_packing_attachments.PackingAttachmentTests` با `test_multiple_files_on_each_target_are_independent_and_batched` و `test_supported_formats_and_exact_limits`، سه هدف، نام تکراری، اندازه، URL، حجم مرزی و سه query ثابت. Chrome هر دو زبان، انتخاب تجمعی، حذف، ارسال دوم، حفظ متن، خطای قابل بازیابی، نمایش و تاریخچه. `test_attachment_labels_and_errors_have_bilingual_fallbacks` برای ترجمه. | NOT RUN |
| U20 | همان ماژول با `test_rejects_bad_names_types_contents_and_limits_before_writing`، `test_upload_scope_csrf_and_forged_fields`، `test_exact_comment_content_type_and_generic_file_protection`، `test_proposal_history_survives_confirmation_rejection_and_soft_deletion`، `test_object_id_boundary_rolls_back_attachments_but_allows_text`، `test_partial_storage_and_database_failures_clean_only_new_files` و `test_cleanup_failure_is_reported_and_physical_delete_waits_for_commit`. فایل مصنوعی در media موقت. دسترسی مستقیم URL رسانه طبق تصمیم مالک است. | NOT RUN |

## PH1B-UX-04-FIX-01

اجرای پیشین مالک ۱۲۷ تست با ۱۲۴ PASS و سه failure در ۱۵٫۳۴۹ ثانیه داشت. نتیجهٔ مورد انتظار زیر برای اصلاح است و **NOT RUN — OWNER EXECUTION REQUIRED** است. هیچ متد جدیدی به شمارش افزوده نشده است.

| متد در `order.test_packing_attachments.PackingAttachmentTests` | کنترل و انتظار |
|---|---|
| `test_exact_comment_content_type_and_generic_file_protection` | resolve مسیر واقعی، POST و DELETE با ۴۰۴ JSON، حذف core با ۴۰۳، رد ویرایش عمومی و برابری رکورد و بایت؛ حذف فایل عادی با POST موفق |
| `test_rejects_bad_names_types_contents_and_limits_before_writing` | U+202E و سایر کنترل‌ها، نام مبهم و فایل دوم نامعتبر با ۴۰۰. هر مورد در savepoint و media جدا، برابری کامل با وضعیت اولیه و نبود اثر باقی‌مانده |
| `test_upload_scope_csrf_and_forged_fields` و `test_multiple_files_on_each_target_are_independent_and_batched` | CSRF نامعتبر ۴۰۳، CSRF معتبر و نام نامعتبر ۴۰۰، نام فارسی دارای نیم‌فاصله معتبر و حفظ اصلی، بدون تغییر تعداد query تاریخچه |

مالک اجرای مجدد ۱۲۷ تست Django و پنج Node را در UX-04-FIX-01 تأیید کرد. گزارش پیشین NOT RUN تاریخی است. [نتایج مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05)

## PH1B-UX-05

مالک UX-04-FIX-01 را با ۱۲۷/۱۲۷ Django در ۱۸٫۵۵۰ ثانیه و ۵/۵ Node و U17–U20 همگی PASS گزارش کرد. در UX-05 مالک U21 و U22 را PASS گزارش کرد. U01–U22 در checkpointهای خود PASS هستند. گروه نخست keepdb روی `test_portal_test` با Django **73/73 PASS** در **20.470 s** و Node **5/5 PASS** در **10.580488 ms** به گزارش مالک پایان یافت. failure، error و skip صفر بودند.

| سناریو | پوشش | وضعیت |
|---|---|---|
| U21 | `order.test_packing_proposals.PackingProposalTests.test_other_pending_exact_order_picker_and_saved_breakdown`؛ سفارش مشترک SKU، شماره و fallback، مقادیر دقیق، انتخابگر، جست‌وجو، Save، حذف و عدم رزرو | PASS در گروه نخست، گزارش مالک |
| U21 | `test_other_pending_refresh_after_confirmation_and_rejection`؛ تغییر مجموع پس از تأیید و رد، ظرفیت مستقل، صفر و عدم شمارش ردیف واقعی | PASS در گروه نخست، گزارش مالک |
| U21 | `test_other_pending_respects_document_and_mac_scope`؛ آخرین مسئول، مدیر گروه، خواننده و مالی، عدم افشای سفارش یا سند غیرمجاز | PASS در گروه نخست، گزارش مالک |
| U21 | `test_other_pending_queries_are_bounded_for_editors` و `test_proposal_remaining_quantity_queries_are_batched`؛ رشد کنترل‌شدهٔ query در صفحهٔ انتخابگر و بازخوانی گروهی | PASS در گروه نخست، گزارش مالک |
| U22 | `order.test_quick_packing_i18n` و harness `packing_ux03_browser.mjs` با `packing_ux03_live.py`؛ شناسه و tooltip، پارت بلند، جزئیات با Enter، اعداد، انتخاب تازه و ذخیره‌شده، Undo، کامنت و تاریخچهٔ فایل در دو جهت | Django PASS، گزارش مالک. Chrome دو زبان PASS. LiveServer مستقل PASS با `OK` طبق گزارش مالک |
| گیت نهایی | [شواهد مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) | [وضعیت جاری](#ph1b-closeout-01) |

| مرحله | وضعیت و انتظار |
|---|---|
| check، schema و static | preflight ایزولهٔ PostgreSQL 19.0 و بررسی‌های پیشین migration و schema طبق گزارش مالک PASS. نتیجهٔ تازه برای static گزارش نشده است. |
| keepdb | هر هفت گروه طبق گزارش مالک PASS. `ux05`، `generic_files`، `writers`، `gio`، `planning`، `operations` و `quick`. Node نیز PASS. |
| clean | هر هشت گروه طبق گزارش مالک PASS. `generic_files`، `ux05`، `writers`، `gio`، `planning`، `operations`، `quick` و `adjacent`. گروه مکمل `adjacent` فقط در clean اجرا شد. |
| Chrome و LiveServer | شکست نخست Chrome تاریخی است. هر دو زبان پس از FIX-02 و اجرای مستقل LiveServer طبق گزارش مالک PASS. خروجی نهایی سرور `OK` است. |
| جمع‌بندی | Phase 1B — CLOSED / OWNER ACCEPTED. مالک همهٔ گیت‌ها و یک commit محلی را تأیید کرد. Phase 1C شروع نشده است. |

### پوشش فایل عمومی پیش از PH1B-FINAL-QA-01

در گروه `ux05` هر دو حالت DB، `order.test_packing_attachments.PackingAttachmentTests.test_exact_comment_content_type_and_generic_file_protection` تفکیک ContentType با شناسه و مسیر مشترک، رد POST و DELETE پیوست محافظت‌شده با ۴۰۴، رد حذف core با ۴۰۳، رد ویرایش و تغییر هدف، پنهان‌بودن در Select2 و حفظ رکورد و بایت را بررسی می‌کند. کنترل مثبت، حذف فایل عادی `PackingItem` با POST و پاسخ ۲۰۰ و حذف رکورد است. `order.test_quick_packing_document_permissions` ارسال فیلد فایل توسط خواننده را رد می‌کند. `order.test_packing_comments` حذف کامنت قدیمی را پوشش می‌دهد.

در بررسی ایستای مخزن، `files/tests.py` و `comments/tests.py` خالی‌اند. آزمون مستقیم موفقیت upload، ویرایش، حذف با DELETE یا نمایش فایل عادی در API، Select2 و خروجی عمومی برای ماژول‌های دیگر یافت نشد. پوشش حذف با POST جای این موارد را نمی‌گیرد. سرپرست پیش از بستن گیت دربارهٔ کفایت پوشش و نیاز به بررسی تکمیلی تصمیم بگیرد. در این تحویل آزمونی اضافه نشده است.

## PH1B-FINAL-QA-01

[آزمون جدید](../../files/test_generic_file_regression.py) در گروه `generic_files` شامل ۱۰ مورد با `TestCase`، رسانهٔ موقت و شناسهٔ عددی یکسان برای `PaymentDocument` و `PackingComment` است. انتظار ۱۰/۱۰ در هر دو حالت، بدون failure، error یا skip. [فرمان مستقل و ترتیب گیت](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-01).

| مسیر یا قرارداد | انتظار آزمون |
|---|---|
| POST به `/payment/pay/document/create/` و `/payment/pay/document/update/<pk>/` | فرم `PaymentDocumentsForm` با `file_1` فایل گروه ۱ را به سند متصل می‌کند. ویرایش توضیح و افزودن فایل تازه، پیوست‌های قبلی را حفظ می‌کند. بازگشت به سفارش پرداخت. کاربر ناشناس به ورود هدایت می‌شود و کاربر بدون مجوز سند ۴۰۳ می‌گیرد. `BaseView` یکی از مجوزهای view، add، change یا delete سند را می‌پذیرد. |
| `guard_generic_allocation_form` | بررسی مستقیم اجازهٔ تغییر عادی و رد تغییر مقصد فایل عادی به کامنت محافظت‌شده. حفاظت از تغییر مقصد معکوس، ایجاد مستقیم، ویرایش و حذف پیوست در `order.test_packing_attachments` باقی است. |
| `/files/file/delete/single/<pk>/` | کاربر واردشده بدون مجوز اختصاصی فایل، حذف با POST و JSON ۲۰۰ یا DELETE و redirect به `/` دارد. برای هر دو، ورود و CSRF کنترل می‌شوند. رکورد هدف حذف و رکورد و بایت سایر فایل‌ها حفظ می‌شوند. |
| `AjaxCall` و GET به `/micmod_base/customer-requests/<pk>/` | آزمون مستقیم view مشترک با `APIRequestFactory` فقط فایل‌های عادی را برمی‌گرداند. API واقعی درخواست مشتری، شناسه و URL پیوست همان پرداخت را از `GenericPaymentSerializer` با تفکیک ContentType می‌دهد. |
| GET به `/core/select2/files/file/object_id/` و `/core/excel/download/` | جست‌وجوی `q` بر اساس PK فایل، شناسه و متن عادی را نشان می‌دهد. خروجی XLSX فقط سطرهای عادی و مقادیر دقیق `id content_type_id object_id path` را دارد. پیوست محافظت‌شده در هر دو پنهان است. |

**محدودیت‌های مشاهده‌شده در کد** — مسیر `/api/ajax/call/files/file/` به `AjaxInquiryResult` با فیلدهای استعلام متصل است. API عمومی مستقل برای فهرست فایل وجود ندارد. فرم‌های `/core/ajax/files/file/up_create` و `/core/files/file/up_create` در `BaseModelAuto` فقط `request.POST` را می‌گیرند و به `instance.extra_data` متکی‌اند. `File` این ویژگی را ندارد. مسیر `/core/delete/` نیز برای حذف نرم به همین ویژگی متکی است. موفقیت ویرایش مستقیم رکورد، جایگزینی بایت و حذف نرم File قرارداد پشتیبانی‌شدهٔ این آزمون‌ها نیست. مسیرهای واقعی سند پرداخت و حذف تکی مبنای پوشش مثبت‌اند. این یافته‌های ایستا برای بررسی سرپرست ثبت شده‌اند. پوشش اختصاصی سایر فرم‌های مصرف‌کننده مانند PCBA و کامنت قدیمی خارج از این مجموعه است.

## PH1B-FINAL-QA-01-FIX-01

مالک در اجرای اولیهٔ `files.test_generic_file_regression` با `--keepdb` روی `test_portal_test`، ۱۰ آزمون در 0.694 s با ۸ PASS، یک failure و یک error گزارش کرد. هشت متد موفق دست‌نخورده‌اند. دو اصلاح زیر فقط در فایل آزمون انجام شدند.

| متد | علت و اصلاح |
|---|---|
| `test_customer_request_api_exposes_only_its_payment_attachment` | در خط ۱۸۹، `payment.models.GenericPaymentItem.DoesNotExist: GenericPaymentItem matching query does not exist.` رخ داد. مدل با `BigAutoField` از `BaseModeWF → BaseModel → AbsBaseModel → NoUserBaseModel` ارث می‌برد. شناسهٔ صریح پیش از درج، مسیر ثبت تغییر را فعال کرد. `compare` در `core/models.py:729` قبل از درج رکورد قبلی را خواست. مانند `save_payment`، اکنون `objects.create` بدون PK اجرا می‌شود. در صورت تفاوت شناسه‌ها، کامنت و پیوست دوم با PK تولیدشدهٔ پرداخت ساخته می‌شوند. آزمون برابری `object_id`، دو ContentType دقیق، تنها شناسه و URL مجاز و حفظ بایت‌ها را کنترل می‌کند. |
| `test_shared_ajax_view_filters_files_by_content_type_even_with_matching_object_ids` | در خط ۱۷۷ انتظار URL مطلق با پاسخ نسبی `/media/uploads/file/…` مغایر بود. `AjaxCall.get` سریالایزر `GeneralSerializer` را بدون context درخواست می‌سازد. اکنون `assertCountEqual` زوج‌های دقیق `(file.pk, file.path.url)` را با کل پاسخ مقایسه می‌کند. پاسخ خالی برای PK محافظت‌شده و حفظ رکوردها و بایت‌ها همچنان بررسی می‌شوند. |

**NOT RUN — OWNER EXECUTION REQUIRED** برای دو متد اصلاح‌شده، سپس کل ۱۰ آزمون در keepdb و گروه کامل در clean. انتظار ۲/۲ و ۱۰/۱۰ با صفر failure، error و skip است. بررسی ایستا در این دو مورد نقص تازه‌ای در runtime نشان نداد. [فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-01)

## PH1B-FINAL-QA-01-FIX-02

مالک PASS گروه `generic_files` پس از FIX-01 در هر دو حالت و PASS همهٔ گروه‌های Django را گزارش کرد. وضعیت NOT RUN پیشین تاریخی است. شمارش و مدت تازه برای گروه‌ها گزارش نشده‌اند. U01–U22 و نتیجهٔ متمرکز UX-05 معتبرند.

در Chrome، بررسی بسته بودن و مجموع `1,435` پیش از خطای `Error: pending breakdown did not open` گذشت. [fixture](../../order/tests_js/packing_ux03_live.py) دو پیشنهاد pending برای همان سفارش با مقادیر `1234.5001` و `200.4999` دارد. [قالب](../../order/templates/order/packing/proposal_row.html) برای پیشنهاد pending یا تازه از `details/summary` بومی استفاده می‌کند. کنترل scope سند و سفارش در [خواندن گروهی](../../order/packing_proposal_views.py) برقرار است. JS فقط دادهٔ ردیف تازه را پر می‌کند.

[harness](../../order/tests_js/packing_ux03_browser.mjs) برای Enter فقط `rawKeyDown` و `keyUp` می‌فرستاد. در Blink این مسیر `keypress` ایجاد نمی‌کند و فعال‌سازی summary با Enter به همان رویداد نیاز دارد. اکنون تمرکز روی summary بررسی و برای Enter از `keyDown` با `text` و `unmodifiedText` برابر `\r` و سپس `keyUp` استفاده می‌شود. سایر کلیدها، زمان انتظار و assertionهای باز و بسته شدن، شمارهٔ `QA-125`، شناسهٔ جایگزین و مقادیر دقیق حفظ شده‌اند. [رویداد صفحه‌کلید](https://raw.githubusercontent.com/chromium/chromium/main/third_party/blink/renderer/core/input/keyboard_event_manager.cc) · [فعال‌سازی](https://raw.githubusercontent.com/chromium/chromium/main/third_party/blink/renderer/core/html/html_element.cc)

**برنامهٔ پیش از گزارش مالک.** فقط [اجرای مجدد مرورگر و LiveServer](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-final-qa-01-fix-02) باقی است. انتظار باز و بسته شدن با Enter برای ردیف ذخیره‌شده و تازه، PASS انگلیسی LTR در ۱۴۴۰ و فارسی RTL در ۳۷۵ و یک PASS LiveServer است. flatpickr معوق است.

## PH1B-CLOSEOUT-01

[پذیرش نهایی و گزارش Chrome](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01) جایگزین وضعیت انتظار FIX-02 است. مالک U01–U22، 73/73 Django در 20.470 s برای UX-05 و 5/5 Node را PASS گزارش کرد. نتیجهٔ ۱۵ اجرای گروهی Django به گزارش مالک در جدول زیر است. تعداد آزمون، مدت و skip تازه برای سایر گروه‌ها اعلام نشده‌اند.

| گروه | KeepDB | Clean |
|---|---|---|
| generic_files | PASS | PASS |
| ux05 | PASS | PASS |
| writers | PASS | PASS |
| gio | PASS | PASS |
| planning | PASS | PASS |
| operations | PASS | PASS |
| quick | PASS | PASS |
| adjacent | N/A | PASS |

پس از اصلاح Enter در harness، Chrome انگلیسی LTR با عرض ۱۴۴۰ و فارسی RTL با عرض ۳۷۵ PASS شدند. flatpickr طبق تصمیم مالک معوق است. مالک نتیجهٔ مستقل LiveServer را با خروجی `OK` تأیید کرد. این PASS جایگزین وضعیت پیشین است. شمارش، زمان و کد خروج جداگانه برای این اجرا گزارش نشده‌اند. همهٔ گیت‌های Phase 1B موفق‌اند و اجرای دیگری لازم نیست. این بازبینی فقط مستندات و بررسی ایستا را شامل می‌شود. هیچ گیت موفقی دوباره اجرا نشده است.

## PH1C-RELEASE-01

**NOT RUN — OWNER EXECUTION REQUIRED**. مبنا `ff7181ca` با تغییرهای محلی. آزمون‌های مالک روی PostgreSQL ایزوله با migration فعال و scheduling خودکار غیرفعال اجرا شوند. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1C.md)

| سناریو | پوشش و انتظار |
|---|---|
| ستون و منبع | شش متد `test_picker_readiness_*` در `order.test_packing_proposals.PackingProposalTests`، entry/exit، تاریخ دو زبان، ظرفیت جزئی و کامل، پیشنهاد هم‌پوشان بدون رزرو، queue، بازگشت، تغییر تخصیص، مغایرت، نبود تاریخ و عدم نوشتن |
| DataTable | مرتب‌سازی دو جهت و null آخر، جست‌وجو، صفحه‌بندی، رشد حداکثر دو query از ۲ به ۲۵، scope MAC، مجوز Forecast و حالت legacy |
| Regression | قرارداد unified و Add، قیمت، برند، تاریخ، زبان، ثبت مختلط و rollback، تأیید، export و شواهد عملیاتی |
| فیلتر شروع حمل | چهار متد `test_picker_filter_*` در همان کلاس. تاریخ فرم ذخیره‌نشده، استقلال خروج واقعی، مرز برابر، حالت جزئی و کامل، انتخاب GIO، فقدان یا خطای تاریخ، گذشته، مجوز، فیلتر سراسری، جست‌وجو، عدم نوشتن و شمارش و ترتیب صفحه‌ها. |
| مرورگر | `order/tests_js/packing_ux03_live.py` و `packing_ux03_browser.mjs` با دادهٔ مصنوعی و media موقت. تغییر تاریخ، فعال‌سازی، خاموش کردن، گذشته، خالی، حفظ ردیف انتخابی، پیشنهاد، تصمیم، یادداشت و ورودی در هر دو زبان و ثبت مختلط. |
| ادغام | پس از مجوز، نصب و ارتقا و تست‌های مشترک شاخه‌ها در QA مستقل. [جزئیات](OPERATIONS.md#ph1c-release-01) |

### PH1C-RELEASE-01-FIX-01

گزارش مالک، preflight موفق و توقف نخستین KeepDB پیش از اجرای تست‌ها با **BLOCKED — IMPORT-TIME SYNTAX ERROR — ZERO TESTS EXECUTED** است. بررسی ایستا با `compile()` در حافظه برای چهار فایل Python تحویل موفق بود. در ۱۳۹ فراخوانی فایل پیش‌بینی keyword صریح تکراری دیده نشد. هر دو اجرای ۴۰ تستی KeepDB و Clean **NOT RUN — OWNER EXECUTION REQUIRED** هستند. [فرمان‌ها](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-01-fix-01)

### PH1C-RELEASE-01-FIX-02

مالک در KeepDB پس از FIX-01، ۴۰ آزمون در 16.554 s، ۳۹ PASS، یک failure و صفر error گزارش کرد. خط ۴۲۹ در `test_picker_filter_invalid_dates_and_direct_requests` با `packing_ready_mode=other` به علت حذف `mode=unified` پاسخ ۴۰۳ گرفت. مورد `packing_include_gio=yes` پس از توقف assertion اجرا نشد. انتظار پس از اصلاح، ۴۰۰ برای هر دو GET مجاز و ۴۰۳ برای درخواست محدود غیرمجاز است. تک‌متد و هر دو گروه ۴۰ تستی **NOT RUN — OWNER EXECUTION REQUIRED**. [گیت](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-01-fix-02)

### PH1C-RELEASE-CLOSEOUT-01

| گیت نسخهٔ ثابت | نتیجهٔ گزارش‌شدهٔ مالک |
|---|---|
| متد اصلاح‌شده | ۱/۱ PASS |
| KeepDB و Clean | ۴۰/۴۰ PASS در هر حالت، جمعاً با تک‌متد ۸۱ اجرای موفق Django |
| Chrome و LiveServer | انگلیسی ۱۴۴۰ و فارسی ۳۷۵ PASS، خروجی LiveServer برابر `OK` |
| C01–C05 | همگی PASS. پاسخ‌گویی مشاهدهٔ مالک است. |
| ادغام با `mejomba_dev` | **NOT RUN — OWNER EXECUTION REQUIRED** |

اختلال import و نتیجهٔ ۳۹/۴۰ سابقهٔ اجرای اولیه‌اند. نتیجهٔ نهایی جایگزین وضعیت انتظار پیشین است. خطای مشترک flatpickr معوق است. زمان و شاخص‌های کارایی نهایی گزارش نشده‌اند. [شواهد](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) · [گیت ادغام](INTEGRATION_PORTAL_PHASE1C.md)

## INT-MEJOMBA-01-FIX-01

**NOT RUN — OWNER EXECUTION REQUIRED**. The reported feature PASS above applies to its frozen checkpoint. The integrated revision requires fresh evidence.

| Coverage | Expected result |
| --- | --- |
| order.test_datatable_export, order.test_order_list_access_orm, order.test_trade_payment_filters | Trade and superusers receive scoped payment links and totals. Sales and MAC retain normal filters, receive no payment cells or summary and get 403 for direct payment filters or forged columns. |
| order.test_scheduling_portal, order.test_trade_order_excel_orm, order.test_order_list_brand_packaging, order.test_order_list_packing_links | Combined forecast and payment filters agree across pages and both exports. Zero counts, brands, missing relations and authorized Quick Packing links survive projection. |
| order.test_gio_planning, order.test_gio_sepidar, order.test_gio_redesign, order.test_gio_weight_db, order.test_gio_manual_review, order.test_gio_manual_documents | Foreign GIO reads and writes fail, including body IDs and preview/send. Scoped edits preserve creator, locked updates fail, preview opens after Save, weight reset works and no preview submits a document. |
| order.test_packing_proposals, order.test_packing_proposal_concurrency, order.test_gio_registration_concurrency | Protected deletion, parent locks, capacity checks and atomic rollback hold. |
| factor.test_modern_print and real image checks | Both synthetic prints contain scannable QR codes matching the exact document. |
| Owner browser and performance checks | Record separate portal outcomes, query counts, latency and plans. Missing fixtures are BLOCKED. |

[Integration review](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01)

## INT-MEJOMBA-01-FIX-02

All technical and manual outcomes are **NOT RUN — OWNER EXECUTION REQUIRED**. Record actual counts and separate owner observations against the staged tree.

| Gate | Expected evidence |
| --- | --- |
| Upgrade and clean | Matching migration graphs and enabled trigger counts, unchanged baseline fingerprints, checks and scheduling audit |
| Combined Django and LiveServer | Fresh dedicated database each time, complete counts and process exits, zero failures, errors and skips, teardown confirmed |
| Print | `factor.test_modern_print.DocumentPrintAccessTests`, `factor.test_legal_profile_print`, `micmod_base.test_legal_profile_print`. Login, inactive or deleted records, other owners, transient filters, direct quotation, warehouse assignment, Trade and office, bulk intersection, context, profile and QR target behavior |
| Chrome | Authenticated initialization followed by the two-language Packing browser workflows, successful completion and teardown |
| Fixture | Seven isolated identities, scoped documents, payment and readiness examples, history, calendars, proposals, comments, attachment and 60 paging orders |
| Performance | Three measurements per case, SQL plans and query counts, matching exports and read-only evidence. Compare both formats with the repository benchmark |
| Owner | Separate role and layout checks, both QR scans, manual observations and explicit approval |

[Owner sequence, recovery and portal checklist](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) · [Print contract and acceptance](../../factor/PRINT_ACCESS.md)

## INT-MEJOMBA-01-FIX-03

Owner evidence on FIX-02 confirms provisioning and exit 1 before pip or migrations. The owner observed the extra empty line, matching web image, expected DB volume, private network and no db or redis ports. The assistant used static verification only. [Baseline recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-03)

| Check | Expected result | Status |
| --- | --- | --- |
| Mount inventory | Empty lines disappear before sorting. Missing, duplicate, extra, changed path or RW rows fail with both inventories displayed. | Static comparison verified |
| Runner and helpers | Bash syntax and in-memory Python compilation succeed. Tree pins agree and the resume path shares the baseline gate. | Static verification passed |
| Existing lab | Exact clone, Compose project, mounts, image, network, empty media and no prior evidence. | Owner recheck pending |
| PostgreSQL | Read-only initial state before Django and again after confirmation. Any mismatch stops before writes. | Not run |
| Baseline | Pip, QR, Django checks, plan, confirmation, migrations, synthetic snapshot, dump, graph and audit precede the tree-bound gate. | Not run |
| Portal | Existing role, layout, authorization and QR checks after all technical gates. | Blocked pending prerequisites |

## INT-MEJOMBA-01-FIX-04

Owner evidence on FIX-03 covers preflight and the failed migration check. The separate verbose dry-run exited 0 with four operations. No migration or synthetic setup started. [Inherited drift and owner procedure](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-04)

| Gate | Expected evidence | Status |
| --- | --- | --- |
| Static graph and definitions | 813 target, 820 pre-correction and 823 corrected local nodes. One leaf per app. Three new files, four exact operations, all historical files preserved. | Static checks passed |
| Baseline | Full dry-run and canonical comparison of three proposals. Any extra operation or field mismatch blocks historical replay. | Owner run pending |
| Upgrade SQL and plan | Strict model check, exact ten forward migrations, only comments and optional transaction boundaries in corrective SQL. | Owner run pending |
| Existing data | Eleven table fingerprints match. The PostgreSQL test checks both flags, null and blank operators, all payment and transport codes by primary key, column definitions and final model state. | Written, not run |
| Clean and regression | Identical applied graphs and guards, zero pending migrations, successful audit, fresh combined and browser suites with full counts and teardown. | Not run |
| Portal | Sales quotation, Trade totals and exports, role restrictions, transport selector, existing GIO and Packing and both QR scans. | Blocked pending technical gates |

## INT-MEJOMBA-01-FIX-05

Owner evidence on FIX-04 confirms the verbose dry-run and a false field-name mismatch before migration execution. SQL review remains pending. [QA gate corrections](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-05)

| Gate | Expected result | Status |
| --- | --- | --- |
| Field comparison | Bound and unbound forms match for each approved operation. Wrong names, types, flags, paths, arguments, keywords and choice order fail. | 8 positive and 53 negative synthetic cases passed |
| SQL stream | Startup diagnostics stay separate. Full command output is displayed. Unexpected lines, executable SQL, empty output and failed commands stop review. | 5 positive, 17 rejection and 1 command-failure synthetic cases passed |
| Runtime | Fresh baseline, exact drift, confirmation and evidence. Separate upgrade with strict model checks and three SQL reviews. | Owner run pending |
| Portal | Existing role, layout and value checks after technical gates and synthetic setup. | Blocked pending prerequisites |

## INT-MEJOMBA-01-FIX-06

Owner evidence on FIX-05 covers the database gates and failed combined run. The old 638 figure is unreliable because subtests can produce multiple entries per method. [Regression recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06)

| Gate | Expected evidence | Status |
| --- | --- | --- |
| Database continuity | 862 baseline records, 872 integrated records, 23 triggers, 11 fingerprints, original hashes, exact delta and fresh live checks | FIX-05 passed. FIX-06 revalidation pending |
| Parser | 666 discovered, 666 run, 18 failures, 10 errors, zero skips, passed unset. Reject malformed or incomplete summaries and nonzero exits. | Static log review and 30 synthetic cases passed |
| Cancellation and payment | Real locked saves, approval non-reuse, ignored invalid comments, currency and forecast annotations, two queries | NOT RUN |
| Exports and print | Seeded group reuse, scoped links, nullable relations, numeric print item, exact authorized lookups, profiles, amounts and QR targets | NOT RUN |
| Migration regression | Historical manager, both flags, all codes, unchanged columns and restored leaves | NOT RUN |
| Focused and combined | Separate fresh test databases, matching counts, zero failures, errors and skips, teardown verified | NOT RUN |
| Browser, fixtures, performance and portal | Existing technical and role-based acceptance gates | BLOCKED pending combined pass |

## INT-MEJOMBA-01-FIX-07

The [Recovery guard](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-07) passed static inspection against the private inventory. The original patterns matched four known helper files. The corrected guard allows those regular files and rejects 33 synthetic evidence and lookalike names, symlinks and non-regular helpers. Live recovery, regression and portal checks are **NOT RUN** on FIX-07.

## INT-MEJOMBA-01-FIX-13

The following are owner results confirmed by the supervisor for the isolated rehearsal. The older FIX-07 pending status and historical picker counts are superseded. The tested tree is `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`. The private reports were validated offline without repeating runtime tests.

| Gate | Owner result |
|---|---|
| Baseline, upgrade, clean and compatibility | PASS on FIX-05 with FIX-07 compatibility |
| Focused, combined, LiveServer | 56/56, 666/666, 1/1. Zero failures, errors and skips |
| Chrome | English 1440 LTR and Persian 375 RTL PASS. Shared flatpickr issue deferred |
| Fixtures and recovery | PASS. FIX-09, FIX-11 and FIX-12 archives retained |
| FIX-12 diagnostic | 54 direct and six nested samples. Two mismatched cases, corrected in FIX-13 |
| FIX-13 performance | 18/18 cases, 54 direct and six nested samples, 32 plans. All 201 table fingerprints unchanged |
| Quick Packing | 213.130–356.499 ms median, 30–44 queries. QA-PAGE totals 60, 52, 17, 29 with 10, 10, 7, 0 returned at offsets 50, 0, 10, 40 |
| Combined grid | 97.908 ms, 52 queries, A05-2 and 25 USD |
| Trade Excel | 41.385 ms, 14 queries, exact heading pair and A05-2, 25 USD |
| Filtered XLSX and CSV | 124.138 and 178.853 ms, 29 queries each |
| Full XLSX and CSV | 772.061 and 777.597 ms, 501 queries each for 79 orders. [PERF-ORDER-EXPORT-01](../../order/ORDER_LIST_FIX.md#perf-order-export-01) |
| Optimized command | 755.029 and 780.029 ms, 501 queries for each format |
| Portal launch | Owner reported the synthetic portal launched |
| Original report-read check | Failed at Docker process inspection before the eleven comparisons |
| PORTAL-FIX-01 | Offline process parser checks passed. Corrected owner command NOT RUN |
| Login | Earlier credentials failed. Current synthetic login verification NOT RUN |
| Print runtime | Owner verified qrcode 7.3.1, pip check and SVG helper. Manual QR scans DEFERRED BY OWNER |
| Integrated manual checks | DEFERRED BY OWNER to a separate private system after integration. Record each scenario, role, viewport, outcome and exception separately |

[Post-merge private acceptance](INT-MEJOMBA-01-PORTAL.md) · [Integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13)

## PROD-FORECAST-READY-02

**NOT RUN — owner execution required.** The 11 tests in [order.test_forecast_coverage](../../order/test_forecast_coverage.py) are the targeted gate. Use the same reviewed uncommitted sources in both runs. See [commands, expected results and manual checklist](PROD-FORECAST-READY-02.md#owner-technical-gate).

| Test | Expected outcome |
|---|---|
| Default and opt-in | Identical deployment prefix, nine guards, unchanged default result, nested transaction rejected. |
| Error and content type | Invalid policy still fails with safe diagnostics. Missing content type stops without creation. |
| Lifecycle and incomplete inputs | Mutually exclusive inventory and eligible denominator including missing quantity, lead and transport. |
| Arrival and milestones | Wrong event excluded. Missing, incomplete, provisional, calculated and declared cases reconcile. Six required allocation targets per eligible Order. |
| Freshness | Pending is independent of confirmed context changes. Timestamp-only evidence is unverifiable. Past ETA is overdue. |
| Pinned versions | Older published pin retained. Inconsistent actual/date evidence rejected. |
| Calendar links | Legacy and linked version with an unknown holiday interval counted separately. |
| Packing and weight | Changed Packing stage is stale. Missing real GIO weight counted. |
| Receipt | Verified central evidence distinguished from a missing arrival and a noncentral transfer. |
| Queue | Four timing/retry cells, orphan and upgrade overlap, no private error or user output. |
| Read-only and scaling | Read-only transaction, no write or lock statements, no implicit content type, calculation, enqueue or socket connection. The additional batch stays within the query bound. |

Run `python manage.py test order.test_forecast_coverage --keepdb -v 2` and then `python manage.py test order.test_forecast_coverage -v 2` after confirming the dedicated database. Expect 11 successes per run and zero failures, errors or skips. Record actual results separately from static compilation and owner portal observations. No shared application path changed in this increment. The historical 723 executions remain separate.

### Owner test environment

Use [the isolated owner runner](PROD-FORECAST-READY-02.md#owner-technical-gate) for the two commands above. The existing QA container loads the original workspace. Expected evidence includes three matching source hashes, matching approved local image IDs, an internal network, read-only source, fresh project volumes and confirmed database identity. Require `test_pfr02_qa` present after keepdb and absent after clean, plus identical 11/11 results with zero failures, errors or skips. Static verification checked syntax, configuration structure, source hashes and seven synthetic log cases. The actual PostgreSQL suites, network, mounts and teardown are **NOT RUN — OWNER EXECUTION REQUIRED**.

## PROD-FORECAST-READY-03

**READY-02 update.** The owner supplied 11/11 KeepDB and 11/11 CleanDB passes on PostgreSQL 19 for the exact accepted source hashes. The earlier NOT RUN observations document preparation only. Preserve the prior 723 executions and deferred manual checks. No repeat suite is necessary for the new host tools.

**READY-03 — owner TAR restore completed with exit zero, no abort and 57.704 seconds. The resumed foreign guard passed. The saved plan has ten forward steps. Live history reconciliation, migration and audits await owner execution.** See [commands, gates and acceptance](PROD-FORECAST-READY-03.md).

| Gate | Expected evidence |
|---|---|
| Preflight | Exact bytes, SHA-256, TAR/PGDMP, pg_restore catalog, source and client versions, local image IDs, reviewed schema, role and extension prerequisites. |
| Capacity and isolation | Verified data root and automatic stop at or below 6 GiB free, fresh volumes, internal network, no published ports, matching source and archive mounts, empty private database. |
| Bootstrap recovery | Current database `datcollate` and `datctype` recorded. Read-only rollback and emptiness checks permit reuse only for the named pre-restore failure. Otherwise stop the verified failed project and start a fresh lab. Offline simulations passed for reuse, fallback, disk stop, wrong identity and prior restore marker. |
| Restore | Single owner command without preliminary prompts, single-transaction pg_restore exit zero, no unresolved errors, unchanged original SHA-256. |
| Post-restore resume | Original evidence preserved. Fresh session snapshots and bounded wait, no backend termination. Offline tests covered clear, transient, persistent and retry cases, changed evidence, existing completion markers and both plan outcomes. No repeat restore. |
| Foreign schema | Preserve one foreign table and 26 column mappings. Retain 192 local data entries. Verify zero user mappings, loopback-only server, no reader access and catalog-only foreign inspection. Reject foreign data, unsafe connection options and replication DDL. |
| Verify and plan | Read-only schema, history, triggers, extensions, policies, counts and fingerprints. Full plan review, no unexplained drift or reverse step. |
| Migration | Named lab only. Capture the original assertion and match ten historical exceptions, two duplicate Beat rows, the actual schema and the exact authorized forward plan. Verify 874 preserved history rows plus ten additions, nine empty new tables, calendar links, unchanged original fingerprints and an empty remaining plan. |
| Audit and recovery | Reader privileges verified, both command outcomes and timings, aggregate coverage reconciliation, policy/queue review, unchanged evidence, scoped stop procedure. |

Static checks covered source syntax, Compose isolation shape, accepted hashes, synthetic metadata, both private preflight catalogs, the 6 GiB boundary and both migration-plan outcomes. Offline filtering retained all ordinary data entries and column mappings and rejected simulated foreign data and unsafe options. An empty plan proceeds to the audits. A pending plan stops before migration. The owner restore and foreign guard passed. Offline checks matched the saved schema and graph and simulated the migration and audit sequence, including negative cases for history, duplicates, plan, schema, fingerprints and assertion location. The owner subsequently verified the ten migrations, 884 history rows and matching audit inventories. Both audit exits were 1 for the missing policies. Private portal acceptance remains pending.

## PROD-FORECAST-READY-04

[Owner pilot and acceptance](PROD-FORECAST-READY-04.md) | Live execution pending.

| Check | Expected evidence |
|---|---|
| Baseline | Original verified lab, no pending migrations, protected rows intact, no existing policies, forecasts or queue. |
| Publication | Two effective v1 policies, authorized account, verified stage rules and local calendars, no invented holiday data. |
| Selection | Twenty eligible Orders, balanced input groups, different stages and methods, GIO allocations. Zero real Packing documents. |
| Diagnostics | Unknown workflow reasons reconcile to 1,558. Legacy indicators and pointer discrepancies reported separately. |
| Preview | Explicit IDs and dry-run, correct status and date availability, unchanged fingerprints. |
| Persistence | Atomic sample only, 240 current revisions, 120 allocation milestones, no invented registrations, original operational rows and empty queue preserved. |
| Audit | Both commands after publication and after the pilot. Review 20 stored arrivals and 837 missing, distinct from verified current coverage. |

Offline source checks and simulations covered selection, diagnostics, preview rollback, protected rows and rejection of inconsistent status, dates, pins and document IDs. No live pilot or new regression suite was executed by the implementation agent. The supervisor subsequently accepted the owner’s pilot with 20 Orders, 240 revisions, zero errors, 15 provisional arrivals and five incomplete arrivals.

## PROD-FORECAST-READY-05

[Full private validation](PROD-FORECAST-READY-05.md) | Owner PASS, supervisor technical acceptance.

| Check | Expected evidence |
|---|---|
| Baseline | Accepted 20 Orders and 240 revisions. Two effective v1 policies. 857 eligible and 1,558 pre-trade. |
| Batch execution | Eight batches of 100 and one of 37. Explicit IDs only. Failed batches roll back. Restart verifies completed scope before continuing. |
| Full history | 10,284 current revisions, 12 targets on each eligible Order, 5,142 allocation milestones. No invented registration dates. |
| Protected records | Operational dates, quantities, payment and document history, allocations, queue, policies and configuration unchanged. |
| Audits | Both commands pass, with zero missing arrivals, stale, pending or contradictory forecasts. Record incomplete, provisional and dated outcomes separately. |
| Repeat | Twenty representative new cases on the same local day. No changed results or forecast fingerprints. |
| Measurement | Query count, execute time and elapsed time per batch, audit and repeat. No raw SQL or business data in the shared summary. |

Offline checks verified saved pilot evidence and simulated successful and interrupted runs, changed scope and invalid policy, dates, status and revision. The saved owner results match all expected counts. Portal checks remain separate.

## PROD-FORECAST-READY-06

[Owner procedure and manual checklist](PROD-FORECAST-READY-06.md) · The initial documentation review used `57bf4c00` plus uncommitted READY changes. The accepted 723 integration executions remain historical. The later owner-approved queue and calendar changes require the focused clean PostgreSQL suite below.

| Check | Evidence and result |
|---|---|
| READY-02 source | Offline SHA-256 comparison matched all three owner-tested sources. Owner PostgreSQL 19 KeepDB and clean each passed 11/11, zero failures, errors or skips. |
| READY-05 | Owner run, supervisor accepted. Offline comparison of 857 unique Orders, nine batch reports, 10,284 current targets, 5,142 allocation targets, both audits, 20 unchanged replays and all 81 protected fingerprints passed. |
| Calendar | Offline comparison of all 39 and 34 Chinese rows with government notices passed. All 26 and 27 Iranian annual dates were cross-checked. Weekly patterns and stage map approved. The owner selected the Iranian national baseline for customs and separate Hong Kong general holidays. No company or port exceptions were provided. Linked preview must cover elapsed and prospective dates with no partial or unknown intervals. |
| Scope | Owner approved excluding new pre-trade jobs. Verify initial exclusion, entry, reassignment, return, cancellation, terminal/actual and Packing reconciliation, retry and pinned upgrades on dedicated clean PostgreSQL. |
| Production | NOT RUN. Owner preflight must confirm source mounts, installed packages, registration, subscribed queues, exactly one Beat, effective schedules and bounded dispatch. Live receipt and Packing checks require actual evidence. |
| Portal | NOT RUN. Owner records the seven cases individually. Private lab has no listener. The existing separate private environment and deferred integration checks retain their own status. |

### Owner-approved changes · focused gate

Run `python3 -B tools/run_forecast_ready06.py` once from the isolated checkout. The command uses the existing internal lab and verifies `test_pfr03_private` before and after the clean test run. The revised audit is tested because it now reads supplier and origin evidence. The full READY-05 run is excluded. See the [owner instructions](PROD-FORECAST-READY-06.md#existing-lab--owner-execution).

| Test | Expected evidence |
|---|---|
| `order.test_forecast_history`, event state and shipment milestones | Pre-trade and unknown excluded, recognized entry queues, prior return becomes incomplete with initial date preserved, reassignment ignored, retry, cancellation, actual and manual upgrade rules preserved. |
| `order.test_operational_scheduling`, Packing transfer and warehouse UI | Central normal receipt counted, 73 excluded despite header 2, damaged rows excluded, per-item permissions and locks retained. |
| Database scheduler entry reload | Two registrations of the same name retain one row and restore kwargs limit 10. Verify the actual installed Beat restart separately. |
| Calendar parser, day, link, engine and history suites | Holiday counts, compensatory workdays, year boundaries, coverage gaps, exceptions and immutable pins. Five registry drafts, eight imports, 213 days, zero new jobs, unchanged protected inventory. Verify conditional CHN/HKG calendar rules, virtual and unknown origins, independent milestones and v1 pins. Exercise the bounded explicit v2 upgrade sample. |
| Private scope | Exact 857 coverage pairs, zero omissions, daily extras equal independently identified open-flag terminal Orders, zero pre-trade daily candidates and zero Packing. Report both differences, earliest entry and aggregate country counts. |

**Offline PASS** for 41 pure scheduling tests, 14 calendar boundary examples, coverage bounds, static flag definitions and four simulated automatic scope cases. Verified 34 Hong Kong dates and the origin-aware inputs using the pure engine. The first Hong Kong boundary expectation missed February 8 and 9 closures. Corrected the expected next working day to February 10 and reran successfully. **NOT RUN** by the implementation agent for Django, PostgreSQL, actual Beat restart, draft imports, production and owner browser acceptance. Each runtime result requires owner evidence.

### READY-06 fixture correction

Owner clean PostgreSQL 19 attempt 01 on `57bf4c00` plus the uncommitted changes executed 152 tests in 46.579 s. 151 passed, one failed, zero errors or skips. `CalendarHistoryTests.test_conditional_calendar_map_and_virtual_origins` expected the original policy after publishing a newer one. The corrected test creates the original revision first and checks the ordinary pin, read-only upgrade preview, explicit upgrade, initial date and historical current flag. The [same owner command](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) must pass all 152 on the clean test target. Confirm progress, elapsed heartbeat, sanitized failures and exact evidence paths. The rerun and portal acceptance remain pending.

### READY-06 attempt 02 and focused retest

Owner clean PostgreSQL 19 attempt 02 ran 152 tests in 48.442 s with 151 passes, one error, zero failures or skips. The saved log shows `KeyError: 'packing_origin'` in `_expand` from the direct forecast with the stale draft. The corrected test reloads both policies and verifies published unknown modes, China/Hong Kong virtual and real routes, incomplete unknown origin, independent milestones, retained v1 pin, read-only preview and explicit v2 upgrade. The [owner command](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) runs the individual test first, then the original 152 tests only on success. Expect 1/1 and 152/152, two OK results, zero skips, one clean test database lifecycle, exact failure diagnostics and preserved private logs. Runtime retest and manual acceptance remain pending.

### READY-06 attempt 03 and scope resume

Owner-accepted attempt 03 on PostgreSQL 19 passed 1/1 focused and 152/152 full with zero failures, errors or skips. The saved clean log and cleanup probe verify teardown. The read-only scope assertion failed before calendar writes. Offline verification passed for all 11 evidence hashes, tested-source manifest and the exact READY-05 cohort digest. Synthetic selector inputs passed exact equality and terminal-only cases and rejected omissions, unexpected pre-trade inclusion and missing terminal candidates. These are runner simulations. The [owner resume](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) must still report live differences, imports, boundary checks, explicit v2 upgrades and audits. Manual checks remain open.

### READY-06 attempt 04 and policy resume

Owner-accepted attempt 04 passed the scope and calendar checks. Coverage 857, daily 1,352, intersection 857, coverage-only zero, sweep-only 495 terminal, pre-trade daily zero and Packing zero. Five drafts, eight imports and 213 dates passed with protected records preserved. The policy sample failed at line 68 after reusing an evaluated QuerySet. Offline checks passed for saved evidence and source hashes, simulated stale and fresh comparisons, preserved actual pins, detection of a wrong mutable pin, 857 simulated preview pairs, resume sequencing, rollback and inventory drift refusal. These simulations do not establish live milestone values. The [owner command](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) must confirm rollback, the sample, 857 paired dry runs and both audits. Manual checks remain open.

### READY-06 attempt 05 and readiness timing

Attempt 05 confirmed the fresh query and reported a provisional first Packing readiness timestamp mismatch. Offline comparison verified all 84 before and rollback fingerprints against attempt 04. Synthetic routes using the existing calendar engine passed a measured intraday shift and rejected a changed forecast day, extra seconds, observed capacity drift, actual drift, excess elapsed time and Shanghai and Tehran day crossings. A simulated failure after 857 pairs preserved availability.json and verified rollback. The [owner resume](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) must still measure the live clock difference, availability and sample results. No Django suite was repeated. Manual checks remain open.

## PROD-FORECAST-READY-07

READY-06 owner acceptance covers 152/152 clean tests with teardown, 857 paired previews, six sample upgrades and both audits. READY-07 adds targeted tests for provisional defaults, unsupported labels, recorded Packing, missing weight, explicit Hong Kong confirmation, audit freshness and preserved history. The [owner run](PROD-FORECAST-READY-07.md#targeted-owner-validation) uses the isolated PostgreSQL 19 test target with migrations enabled and a separate private sample. Expect 26 focused executions, zero failures, errors or skips, five unchanged registry versions, six policies, preserved protected records and two passing audits. Offline pure-engine scenarios passed. Owner PostgreSQL, private v3, portal and live host checks remain pending.

### READY-07 attempt 01 and stored step selectors

Owner attempt 01 on the isolated PostgreSQL 19 test target ran 26 tests in 26.465 seconds with 24 passes, two errors, zero failures or skips and successful teardown. The saved log identifies test_provisional_origins_preserve_history_and_confirmed_country_wins and test_recorded_packing_origin_and_unsupported_evidence. The revised tests reconstruct qualified dictionary keys and query Packing draft and handover by both stored fields. The private sample uses the same lookup. Offline selector inspection, progress counters and simulated clean lifecycle passed. The [owner command](PROD-FORECAST-READY-07.md#targeted-owner-validation) requires 2/2 focused then 26/26 full before private upgrades and audits. Actual rerun and manual checks remain open.

## PROD-FORECAST-READY-08

Owner-reported READY-07 attempt 02 passed the focused 2/2 and full 26/26 clean PostgreSQL 19 suites with zero errors, failures or skips and successful teardown. The six selected v3 upgrades and both audits passed. The [evidence review](PROD-FORECAST-READY-08.md#accepted-technical-evidence) verified the saved results, source hashes and inventories. The approved review tree is fff1c7352a1662e11e37b4b871889c21d264b158. The final checkpoint changes documentation only. No new database or test execution. Owner portal checks and production host verification remain pending.

## PROD-FORECAST-READY-09

Run the focused suite on a dedicated clean PostgreSQL test database with migrations enabled. Use the existing test environment and verify the target first.

```bash
python manage.py test order.test_scheduling_bootstrap -v 2
```

The original 13 methods cover plan-only with and without --publish, full installation, both audits, draft-only repeat and completion, published calendars with linked drafts, identical published reuse, preserved history and operational records, partial imports, incompatible published policies, custom rules, incompatible imports, overrides, permission failures and rollback on publication or deployment audit failure. The owner passed 13/13 with clean teardown at 37853473. The Windows fix adds two cases. Compare LF and CRLF inputs, import CRLF, then publish from LF and verify all eight batch IDs and digests are reused. Reject a changed holiday description before any writes. Require 15/15, zero skips and clean teardown for this revision. The existing coverage audit requires a standalone PostgreSQL transaction. No existing validation phases need repetition.

Local execution passed six pure order.test_scheduling_business_rules tests. Offline checks verified all six hashes, eight import ranges, 213 rows and the final assignments for both routes including missing, unsupported, CHN and HKG inputs. For the Windows fix, offline checks confirmed identical payloads, parsed rows and eight import digests. Edited content, lone CR and extra bytes failed verification for all six files. The expanded Django and PostgreSQL run awaits owner execution. The [manual checks](OPERATIONS.md#ready-09-manual-acceptance) remain open.

## INVOICE-PRINT-ACCESS-01

**Owner-approved FIX-02 invoice policy revision · NOT RUN.** See the [print contract, owner command and manual acceptance](../../factor/PRINT_ACCESS.md#invoice-print-access-01). No Django, PostgreSQL, browser or QR result is claimed for this revision.

| Coverage | Expected result |
| --- | --- |
| factor.test_modern_print.DocumentPrintAccessTests | Each of the four approved groups sees all 32 cases across eight stages and four financial flag combinations without assignment. Direct and bulk scopes agree. Operational role and list results retain their restrictions. |
| Invoice routes | Draft and completed invoices print in legacy, modern, permit and mixed bulk. Profile 0, RMB 100, item quantity 2 and unit price 50 agree. QR targets reauthorize. Mixed membership grants printing only. |
| Denial | Deleted and missing single IDs return 404. Invalid profiles and malformed, duplicate or oversized batches return 400. A mixed denied batch returns 403 before context creation. Anonymous and inactive users receive no content. |
| Other roles and quotations | Sales object scope, Trade, office, bazar, superuser and restricted roles retain existing behavior. Nonapproved bulk requests still require the list and model intersection. Quotation access, direct quotations and profile tests retain their existing rules. |
| Operational regression | No new edit, approval, assignment, transition, deletion or submission permission. Existing invoice supply access remains scoped. |

## SUPPLY-API-02

[Owner handoff and synthetic cases](../../factor/SUPPLY_SCHEDULING.md#supply-api-02). **Owner technical PASS** on the pre-03 patch, 68/68 tests in 15.545 seconds, dedicated PostgreSQL teardown verified. Manual and Shop acceptance pending. No production publication. Preserve the existing tracking tests. Added api.supply_tracking.tests.test_reconciliation for explicit Shop membership, scoped descendants and direct IDs, customer shares, reservations, conversions, source and status parity, partial actuals, ten Packings, discrepancies, read-only GET and bounded list query growth. Recheck factor.test_supply_schedule, factor.test_supply_schedule_math, micmod_base.test_quotation_supply and micmod_base.test_quotation_supply_math for the default reader path. No new UI or production verification.

## SUPPLY-API-03

**Owner technical PASS.** 122 tests passed in 76.243 seconds with dedicated PostgreSQL teardown verified on the pre-04 patch. No Codex test run. Manual and Shop gates pending. No production publication. Use the [guarded clean PostgreSQL run and manual checklist](../../factor/SUPPLY_SCHEDULING.md#supply-api-03). Record base SHA plus local patch fingerprint, environment, counts, failures/skips, elapsed time, verified teardown and separate manual observations. Earlier evidence does not verify this patch.

| Gate | Expected evidence |
|---|---|
| Unchanged regression set | Existing 68 access, isolation, commercial/status, invoice and quotation tests pass on this patch. |
| api.supply_tracking.tests.test_availability | 13 new tests. Ten distinct 100-unit portions yield 200 ready, 600 conditional and 200 undated. Same-day IDs survive grouping. No fictitious historical start or complete date. Twelve Packings, mixed sources, all-ready, all-unknown, unallocated, cancellation and discrepancies reconcile. |
| Persisted evidence | Packing precedence, Order shipment fallback, whole-Order bound, independent GIO with incomplete sibling, partial central receipt, overdue, incomplete weight, changed input, pending, approved provisional China default, conflicting origins and calendar warnings. Invalid pins withhold estimates. |
| Four-layer contract | Scoped list/detail parity, duplicate relationship, competing quote branches, shared Order denial of shipment evidence, foreign IDs return 404. One versus six equivalent roots allows at most one extra query. No mutation, recalculation or external calls. |
| Shared helpers | order.test_forecast_coverage, order.test_forecast_history, order.test_scheduling_calendar_history and workflow.test_scheduling_history_values preserve policy snapshots, route validation and append-only behavior. |
| Manual | Verify actual synthetic JSON, existing scoped invoice and quotation pages, RTL/LTR layout, timeline and Shop compatibility. No new UI. |

## Supply Tracking role amendment

[Updated contract, six owner-run cases and manual checks](../../factor/SUPPLY_SCHEDULING.md#tracking-authorization-amendment). This supersedes the earlier ungrouped superuser denial. Verify both list and detail with a mapped mobile and authorized item. Active group members and active superusers outside shop receive 200. Ungrouped ordinary and staff-only accounts receive 403. Missing authentication and a previously issued JWT for a deactivated superuser receive 401. Require identical customer scope, missing mobile 400, denied direct IDs 404 and restricted shared Order evidence for both allowed roles. The owner-reported 206 tests and benchmark passed before this amendment. The [six focused owner cases passed](#supply-api-06). Detailed manual observations and Shop acceptance remain pending.

## SUPPLY-API-04

**Owner technical PASS.** 138/138 tests passed in 99.203 seconds with teardown of the dedicated PostgreSQL test database verified. This is the 122 prior tests plus 16 query tests at base `770df61a`, before integration. No manual or Shop acceptance or publication. See [the integrated gate](#supply-api-05) for the next run.

| Gate | Expected evidence |
|---|---|
| Previous 122 | All SUPPLY-API-03 regression labels pass against the combined checkout. |
| api.supply_tracking.tests.test_query | Full parent on a matching portion among twelve, correct IDs, statuses, typed conditions, path binding across four layers, orders, claims, GIO, Packing and event identities. Unrelated or restricted values never qualify. |
| Ordering and selection | Exact filtered count before slicing, stable ties, nulls last, working pagination links, default contract preserved. Unknown fields, bad types/operators, duplicate keys and excess work return HTTP 400. |
| Projection and performance | Mandatory IDs and relationships survive, omitted timing and events skip reads when possible. Compare one and six equivalent roots in a batch with at most one extra query. No mutation, recalculation or external requests. |
| Manual | Verify scoped staff pages, default and projected JSON, high-fanout and limit behavior, customer isolation and Shop parsing. No new UI. |

## SUPPLY-API-05

**Owner technical PASS at d5b031d5 before the role amendment.** See [separate evidence](#supply-api-06). Static review found 206 regression test definitions across the selected labels. Changed Python sources compiled in memory without imports. The registry and projection tables, 14 JSON examples and four Bash blocks passed source and syntax checks. These checks do not verify runtime behavior. No project tests, benchmark, API calls or Portal checks run by Codex. Use the [guarded clean PostgreSQL commands](../../factor/SUPPLY_SCHEDULING.md#isolated-owner-verification) and [full manual checklist](../../factor/SUPPLY_SCHEDULING.md#integrated-performance-and-manual-gate). Record actual HEAD, settings, counts, failures, skips, duration, teardown and sanitized observations separately.

| Gate | Expected result | Status |
|---|---|---|
| Previous 138 | Same Supply API, invoice, quotation, forecast, calendar, history and query regressions on integrated source | Owner PASS |
| api.supply_tracking.tests.test_integration (2) | Legacy competition counted once, no other customer disclosure. Eligible market reduction and full release reflected in list, detail and filtering. | Owner PASS |
| factor.test_unified_warehouse_reservations (14), factor.test_market_reduction (50) | Existing stock, transfer, protected quantities, market lifecycle and number safeguards | Owner PASS |
| order.test_market_purchase.MarketTests.test_same_pk_warehouse_routing_and_receipts and order.test_inherited_migration_drift | Distinct receipt paths and migration round trip including restoration of 0152 on disposable PostgreSQL only | Owner PASS |
| Opt-in benchmark | Compare time, queries and bytes at 50/100/200/500 and exact rejection/narrowing at 501. No established production capacity result. | Owner PASS |
| Owner gates | Scoped synthetic API, staff pages, exact backend roster and separate Shop consumer verification | PENDING |

No new schema, seed, package, worker, Docker or scheduling change in the integration step. Only the subsequent independent Shop branch publication has owner approval.

## SUPPLY-API-06

**Owner-reported results for the independent Shop integration branch**

| Scope | Technical result |
|---|---|
| Before authorization amendment | 206/206 integrated tests and the separate benchmark passed at `d5b031d565de707ebd379e79453fe2605f65f1ac` (tree `4a9e2025fe150faa4e76006446d2974116e9ec0c`). Dedicated PostgreSQL teardown verified. |
| After authorization amendment | Six focused PostgreSQL regressions passed in **11.627 seconds** on that checkout with the seven-file amendment. Database isolation guards passed and teardown of `test_portal_test` was verified. The [six labels and corrected command](../../factor/SUPPLY_SCHEDULING.md#tracking-authorization-amendment) cover list/detail roles, deactivation, mobile and shared-Order isolation, nested mismatches, partial receipts and restricted filters. |

The earlier benchmark and full regression were not repeated against the amendment. No Codex test run. These results do not establish manual HTTP observations or Shop acceptance. The owner approved only [independent branch publication](../../factor/SUPPLY_SCHEDULING.md#supply-api-06).

### Historical benchmark at d5b031d5

The owner reported one benchmark test passed in 114.947 seconds including synthetic setup. The sanitized excerpt confirms database teardown. Only measured 500 and 501 rows supplied by the owner are reproduced here.

| Candidates | Case | HTTP | Matches | Median ms | Max ms | Max SQL | Max bytes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 500 | default | 200 | 500 | 293.95 | 478.22 | 45 | 255680 |
| 500 | document | 200 | 500 | 1858.28 | 1925.51 | 130 | 255711 |
| 500 | calculated | 200 | 50 | 1856.95 | 1977.48 | 197 | 971099 |
| 500 | projected | 200 | 500 | 339.12 | 443.68 | 24 | 5321 |
| 500 | calculated_projected | 200 | 50 | 1795.7 | 1976.17 | 197 | 2191 |
| 501 | limit | 400 | none | 30.83 | 37.53 | 6 | 98 |
| 501 | narrowed | 200 | 1 | 178.78 | 185.2 | 41 | 19395 |

The excerpt's abbreviated columns correspond to the maxima printed by `api/supply_tracking/tests/benchmark.py:105-109` after one warm-up and three samples. Matches are total roots before the default 50-row page. Calculated selection matches the Packing-heavy rows. A much smaller projected response still costs 197 SQL statements at 500. Default projection reduced SQL and bytes but had a higher sample median. No production concurrency, network latency or throughput inference. Keep the approved 500-candidate expensive-query guard, exact counts and complete timelines. Narrow root scope first. Performance optimization remains deferred.

### Diagnostic attribution

* `benchmark.py:37-54,90-93` creates fixtures before sampling. The helpers in `test_reconciliation.py:72-78` create WhReserve with a creator and FactorItemSupplyLocation without one. Both inherit BaseModel2 (`order/models.py:984`, `factor/models.py:862`). `core/models.py:829-833,858-866` invokes save_user without a request, catches the editor assignment failure at 861 or creator assignment failure at 863 and prints its line. This is a model save hook. Missing audit attribution is a pre-existing limitation for such saves. The diagnostic does not establish a lost quantity, failed JWT or tracking write.
* `order/models.py:955-970` queries the last OrderBazar number, catches the empty-table lookup and initializes the first number. One such message fits a clean seed. The broad exception handler and an excerpt cannot prove that repeated misses after numbered rows exist are benign. Investigate separately if observed within one populated table.
* `core/middleware.py:36-47` prints the session user before the API view. Django authentication middleware precedes that print, and DRF authenticates JWT inside the view before permission checks. See `_keenthemes/settings.py:144,156,499`, [DRF 3.14 dispatch and initial](https://github.com/encode/django-rest-framework/blob/3.14.0/rest_framework/views.py), `api/supply_tracking/views.py:13-17,29,78` and the role regression at `test_reconciliation.py:99` at the historical checkpoint. AnonymousUser at that stage is compatible with a successful JWT. Middleware IP diagnostics and its anonymous network branch cannot substitute for API authorization. Keep logs private.
* No release-blocking API defect was demonstrated by the supplied messages. A GET mutation, access outside the current role policy, cross-customer evidence, allocation mismatch or failed numbering on populated data requires separate investigation. No diagnostic suppression or application fix in this phase.
