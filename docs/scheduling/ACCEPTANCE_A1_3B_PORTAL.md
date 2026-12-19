# پذیرش مرحله A1.3b — پوشش تقویم و محاسبات موتور
تاریخ 2026-12-19؛ برنچ feature/workflow-scheduling-engine. کد A1.3b پیاده شده، 39 تست pure مستقل PASS، دو تست ORM و Regression و پذیرش مرورگر NOT RUN. گزارش کاربر برای Gate A1.3a تأیید کلی است؛ شواهد مستقل هر سناریو موجود نیست.

**UI جدید ندارد:** این مرحله pure calculation و compile snapshot را تغییر داده است؛ UI مرکزی A1.4 و نمایش/انتقال پوشش در history/milestone A1.3c است. هیچ دکمه، ستون یا هشدار بصری جدیدی در این مرحله انتظار نمی‌رود. برای بررسی contract بدون UI از fixtureهای خودکار استفاده کنید، نه publish/refresh سفارش واقعی.

## B-01 — تست غیر UI پوشش
- محیط: Docker Ubuntu ایزوله، ابتدا از branch/HEAD و DB test اختصاصی `test_portal_test` مطمئن شوید. `portal_test` دیتابیس مرورگر است و نباید حذف شود.
- اجرای مستقیم: `dc exec web python -m unittest workflow.test_scheduling_coverage -v`؛ سپس `dc exec web python manage.py test workflow.test_policy_calendar_link workflow.test_scheduling_coverage --keepdb -v 2`.
- انتظارات: ۱۵ مورد pure؛ دو مورد coverage ORM جدید؛ تاریخ Jan 3 با Jan 2 تعطیل partial، warning شامل affected_days=1 در remaining_add و provisional؛ با complete/none بدون warning و estimated. در مثال ORM، Jan 31 به Feb 3 و partial (Feb 1 و Feb 2) با exact version؛ no registry/daily queries و no forecast/queue writes. legacy JSON/fingerprint دقیق، incomplete/cancelled بدون تاریخ، zero/unused بدون warning، DST/leap/year و multi-route scenarios. در `test_large_missing_range_is_bounded_and_deterministic` فقط یک envelope برای 10000 روز unknown.
- منفی: malformed snapshot نامعتبر رد می‌شود، PG guard/migration/permission در suite A1.3a بدون تغییر. هیچ یک از این تست‌ها به DB مرورگر یا seed عملیاتی نیاز ندارند.
- معیار PASS: هر دو suite موفق بدون skip PG، سپس labels کامل keepdb/clean و check/schema plan طبق OPERATIONS. وضعیت: pure PASS by assistant؛ ORM/full/PG NOT RUN.

## B-02 — فهرست و جزئیات Legacy (بدون تغییر بصری)
- محیط: `http://127.0.0.1:1000/workflow/scheduling/` و `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/`. نقش superuser آزمایشی یا workflow.view_workflowschedulepolicy برای مشاهده؛ داده Draft غیرفعال قبلی qa-a13a-ui-20261217 در portal_test، migration 0016 اعمال شده. نبود داده = BLOCKED؛ روش تهیه fixture ایمن در ACCEPTANCE_A1_3A_PORTAL.md، نه seed/publish.
- فهرست را باز، workflow filter و صفحه‌بندی را بررسی، روی لینک Draft واقعی کلیک کنید. پنج جدول تقویم‌ها، تعطیلات و استثناها، مدت مراحل، قوانین شرطی، مسیرها؛ سربرگ‌ها و ردیف‌ها وسط‌چین، توضیح مسیرها قبل از جدول و ستون عملیات سالم. داده، فیلتر و لینک‌ها با refresh ثابت. ظاهر فارسی RTL، انگلیسی LTR و موبایل scrollable، بدون خطای console و overlap؛ تغییر visual این فاز صفر است.
- viewer فقط مشاهده، فاقد view=403؛ هیچ publish یا refresh-open نزنید. نتیجه NOT RUN.

## B-03 — عدم‌رگرسیون فرم‌ها و مجوز Legacy
- نشانی‌های واقعی: `http://127.0.0.1:1000/workflow/scheduling/<draft_id>/edit/calendar/`، `/workflow/scheduling/<draft_id>/edit/exception/` و `/workflow/scheduling/<draft_id>/edit/stage/` با همان base URL. فقط Draft غیرفعال. نقش دارای مجوزهای add/change مربوط و view؛ برای منفی viewer.
- فرم تقویم: timezone select با UTC offset، name/code دستی یکتا و weekdays؛ calendar با کد یکتای QA ذخیره کنید و پس از redirect/refresh ردیف ثابت باشد. کد تکراری رد شود. فرم استثنا: همان تقویم، تاریخ از انتخابگر شمسی، تیک روز کاری و متن؛ ذخیره/نمایش Gregorian صحیح، تاریخ تکراری رد شود؛ فرم مرحله راهنمای elapsed/restart/overdue و مدت‌ها بدون تغییر، ذخیره فقط در صورت داشتن stage آزمایشی مجاز. تاریخ‌ها صعودی؛ RTL/LTR، keyboard، موبایل و خطاهای اعتبارسنجی مانند قبل.
- viewer مستقیم URL write=403؛ Published موجود (فقط اگر fixture مجاز هست) write=403 حتی superuser، هیچ publish برای تست ساخته نشود. عدم وجود Published = BLOCKED همان مورد.
- معیار PASS: بازگشت موفق فرم معتبر، هیچ 500/تغییر ناخواسته یا اختلال در امکانات قدیمی؛ عدم تغییر DB به جز Draft مصنوعی که صریحاً ویرایش شده. نتیجه NOT RUN.

## B-04 — Preview قدیمی فقط در صورت fixture مجاز
- همان صفحه جزئیات Draft با workflow order/packing و تقویم‌های Legacy؛ امکان preview سند واقعی فقط با workflow.view_workflowforecast و order.view_order یا order.view_packing و object access مطابق editor_views.preview. اگر fixture سفارش/packing مصنوعی مجاز موجود نیست = BLOCKED؛ سند واقعی یا linked policy به کار نرود.
- در فرم «پیش‌نمایش» ID سند آزمایشی مجاز را وارد و اجرا کنید (POST به `/workflow/scheduling/<draft_id>/preview/`). تاریخ/وضعیت و جزئیات طبق داده و زمان مقایسه با نسخه قبل یا fixture مشخص؛ هیچ warning visual تازه تعریف نشده. ID خالی/نامعتبر باید خطای فرم، ID فاقد دسترسی 403/404 و بدون اطلاعات سند؛ صفحه در فارسی و موبایل خوانا. هیچ publish/refresh-open/ثبت سند/صف یا تماس خارجی.
- معیار PASS: رفتار قبلی preview، scope و نبود نوشتن forecast/queue؛ نتیجه NOT RUN و در نبود fixture BLOCKED.
 
Gate A1.3b: نتیجه تست‌ها با SHA/زمان/count/pass/fail/skip + تأیید کاربر برای موارد مرتبط بالا و ثبت BLOCKED/N/A با علت و تصمیم صریح؛ **A1.3c تا آن زمان شروع نشود**. ادامه propagation/history/pin design هنوز انجام نشده است.

## نتیجه گزارش کاربر (2026-12-19)
کاربر موفقیت آزمون‌ها را اعلام و سپس پذیرش عملی صفحات را صریحاً جداگانه تأیید کرد؛ Gate A1.3b بر اساس گزارش کاربر بسته شد. شواهد خام یا تفکیک B-01…B-04 و وضعیت fixture مستقل موجود نیست و نتایج NOT RUN بالا وضعیت مشاهده دستیار در زمان ثبت بوده‌اند. مرحله جاری [A1.3c](ACCEPTANCE_A1_3C_PORTAL.md).
