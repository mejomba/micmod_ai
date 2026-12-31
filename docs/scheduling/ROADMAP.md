# وضعیت توسعه، کارهای باقی‌مانده و دفتر تغییرات

[مرجع اصلی](README.md) | [معماری](ARCHITECTURE.md) | [ماتریس آزمون](TEST_MATRIX.md) | [روند توسعه](DEVELOPMENT.md)

آخرین مبنای اجرایی قبل از این سند: `76f13646c77a92090cbd9c172ed46ea2d2abe7ac` (13C-1). تاریخ جمع‌بندی 2026-12-05. تأیید کاربر مبنای عبور مراحل است؛ این سند اجرای مجدد تست‌ها یا تأیید production محسوب نمی‌شود. هر مرحله جدید باید همراه تغییرات کد/تست/مستندات و نتیجه واقعی در همین دفتر ثبت شود.

## وضعیت مراحل

| فاز | قابلیت اصلی | وضعیت |
|---|---|---|
| 1 | موتور pure، تقویم و قواعد | پیاده‌سازی و عبور از Gate قبلی |
| 2 | مدل‌های persistence و policy versions | پیاده‌سازی و عبور از Gate قبلی |
| 3 | registry/configured scheduler | پیاده‌سازی و عبور از Gate قبلی |
| 4 | وزن GIO و manual override | پیاده‌سازی و عبور از Gate قبلی |
| 5 | adapterها، سیاست عملیاتی و شواهد رسید | پیاده‌سازی و عبور از Gate قبلی |
| 6 | history، refresh و queue | پیاده‌سازی و عبور از Gate قبلی |
| 7 | رابط سیاست، لیست و تاریخچه | پیاده‌سازی و عبور از Gate قبلی |
| 8 | guard PostgreSQL و release gate اولیه | پیاده‌سازی و عبور از Gate قبلی؛ انتشار نهایی هنوز انجام نشده |
| 9A/B/C-1/C-2 | ورود، حمل، رسید، ledger و تخصیص/آمادگی | پیاده‌سازی و عبور از Gate قبلی |
| 10A/B | نمای جامع سفارش و history مستقل milestone | پیاده‌سازی و عبور از Gate قبلی |
| 11A/B/C + UX | Quick GIO/Packing، تجمیع و بهبود UX/کارایی | پیاده‌سازی و عبور از Gate قبلی |
| 12A/B | تأمین فاکتور/پیش‌فاکتور | پیاده‌سازی و عبور از Gate قبلی |
| 13A | مرکز زمان‌بندی پایه | تأیید کاربر پس از اصلاح تست page.object_list |
| 13B-1 | فیلتر فروش و invoice supply | تأیید کاربر برای محدوده پیاده‌سازی فعلی؛ کارهای تکمیلی زیر |
| 13B-2 | نماهای بازرگانی | تأیید کاربر |
| 13B-3 | نماهای مدیریتی و چند milestone | تأیید کاربر |
| 13C-1 | AJAX و lookup محدود | تأیید تست توسط کاربر؛ پذیرش browser/performance کامل جدا ثبت شود |
| ثبت اسناد دائمی | این مرجع و قرارداد نگهداری | فقط مستندات؛ بدون توسعه اجرایی |
| 13C-2 | نماهای اختصاصی ذخیره‌شده | کاربر موفقیت تست‌ها و رفع ذخیره نما را تأیید کرد |
| 13C-3A | بهینه‌سازی اولیه و ابزار Benchmark | موفقیت تست‌ها به تأیید کاربر |
| 13C-3B | تکمیل موارد باز و Regression | موفقیت تست‌ها تأیید کاربر؛ benchmark/ممیزی کامل باز |
| 14A | داشبورد عملیاتی و پیش‌بینی حجم کار | تست تأیید کاربر؛ کارایی باز (9.95–11.94s) |
| 14B | داشبورد گلوگاه‌ها و تحلیل مراحل | باقی‌مانده |
| 14C | تحلیل دقت پیش‌بینی | باقی‌مانده |
| Release / Merge | بررسی نهایی و Merge تأییدشده | باقی‌مانده |

برای فازهای قدیمی‌تر، مستندات تخصصی لینک‌شده در README و ماتریس تست منبع تشریح جزئیات است. log دقیق اجرای مستقل/تعداد پاس همه آن مراحل در این جمع‌بندی در دست نیست؛ از بازسازی نتایج تست فرضی خودداری شده است.

## 13C-2 — نماهای اختصاصی کاربران

هدف: کاربر ترکیب نوع گزارش، milestone اصلی، فیلترها، facet، مرتب‌سازی و ستون‌های موردنیاز را ذخیره و در مراجعات بعدی بازیابی کند.

معیارهای پیاده‌سازی و پذیرش بر اساس برنامه تأییدشده (آزمون واقعی هنوز لازم است):
- ابتدا مدل preference/profile موجود را بررسی و در صورت مناسب بودن بازاستفاده کنید. تصمیم ذخیره‌سازی، Migration و فرمت versioned را قبل از تغییر ثبت کنید.
- CRUD نمای شخصی با نام مشخص و مالکیت کاربر؛ انتخاب/اعمال در UI بدون از دست دادن وضعیت فعلی؛ مدیریت تغییرات با مجوز/CSRF. عملیات GET فقط read. قابلیت پیش‌فرض یا اشتراک‌گذاری عمومی را بدون تصمیم مستقل اضافه نکنید.
- payload فقط allowlist فرم همان kind؛ حذف پارامتر موقت page/export/_fragment/lookup و عدم ذخیره نتیجه/داده مشتری یا لیست اسناد. revalidate هنگام load/apply، از جمله تغییر مجوز، ستون حذف‌شده و schema قدیمی.
- هیچ دسترسی جدید از نمای ذخیره‌شده به دست نیاید؛ query واقعی دوباره اجرا شود. تب invoice schema مستقل داشته باشد. URL و fallback حفظ شوند؛ Ajax/Excel همچنان از همان scope.
- تست مالکیت، کاربر دوم، CSRF، payload نامعتبر، permission revoked، نوع سند اشتباه، نسخه قدیمی، create/update/delete، apply و Regression 13C-1.
- مستندات و ماتریس پذیرش را همراه پیاده‌سازی به‌روز کنید؛ نام تست‌ها و نتیجه واقعی پس از ایجاد ثبت شود.

## 13C-3 — کارایی، تکمیل و Regression

- مقایسه عملکرد پیش/پس با داده PostgreSQL نماینده، همان نقش کاربر و فیلتر؛ SQL query plan، تعداد query و latency، heap memory، broad scope، page/summary/export/lookup؛ جلوگیری از N+1 و محاسبه موتور per-row.
- بررسی هزینه correlated subqueryها و scope per-instance Packing، history batch management و loader فاکتور؛ سقف 500 را تنها در صورت داشتن جایگزین امن و سنجش معتبر تغییر دهید.
- بررسی race/stale AJAX، انتخاب‌گرهای مرتبط، scroll/focus/RTL، keyboard/mobile، خطا و fallback؛ تست واقعی مرورگر.
- موارد باز فروش: پوشش مشتری مستقیم Order.customer_party_id بدون سند مرتبط در صورت احراز scope، فیلتر کارشناس فروش واقعی (نه creator)، ستون مشتری در سفارش مشترک با عدم افشا، فیلتر شناسه GIO/Packing و شاخص‌های پیشرفته‌تر quantities/receipt/remaining، گزارش بسته/لغوشده با دامنه صریح. اینها را با کد واقعی و درخواست تاییدشده تطبیق دهید؛ وضعیت 13B-1 به معنای تکمیل همه موارد نیست. تصمیم scope هر مورد و آزمون را ثبت کنید.
- شمارنده مستقل روی دکمه‌های نماهای بازرگانی و مدیریتی فعلاً وجود ندارد؛ کارت‌ها برای نمای فعال و milestone اصلی هستند. بررسی نیاز واقعی و هزینه آن در بهینه‌سازی.
- بررسی Regression کل ماژول‌ها و رابطه با فرآیند واقعی Quick GIO/Packing، Sepidar، ترجمه و UI موجود؛ اجرای ماتریس و ثبت نتیجه. هیچ regression با حذف امنیت یا شرط کسب‌وکار حل نشود.

## 14 — داشبورد عملیاتی و مدیریتی

- نماهای روزانه/هفتگی و 7/14/30 روز، تفکیک live readiness/actual/planned/unknown، counts/quantities/known weight/unknown count و عدم double count. drill-down به مرکز زمان‌بندی با فیلتر و دامنه منطبق.
- گلوگاه: تعداد، میانگین، بیشینه مدت حضور واقعی، استاندارد معتبر policy و تقویم، current assignee و unknown؛ reassignment زمان ورود را تغییر نمی‌دهد. گروه‌بندی بدون نسبت دادن خطا به مسئول بدون مدرک. مقایسه وضعیت بسته و فعال جدا.
- دقت پیش‌بینی: نخستین forecast معتبر و آخرین forecast معتبر **پیش از actual** در همان milestone family با actual مقایسه شوند، نه revision actual با خودش. backfill جدا، signed variance، tolerance و denominator با تعریف روشن؛ داده فاقد تاریخ قبل از actual از دقت معتبر جدا.
- تفکیک روش حمل/تأمین‌کننده/مرحله با scope مناسب و عدم افشای اطلاعات. پوشش واقعی و forecast coverage جدا از موعد مشتری؛ جمع مقدار مشترک برای مشتریان ممنوع.
- قواعد دقیق denominator/tolerance، نمایش فیلتر و معیارهای پذیرش قبل از کدنویسی مستند؛ تست scope، drill-down parity، unknown و baseline و performance. فاز 14 تنها بعد از تأیید 13C وارد اجرا شود.

## بدهی‌های فنی و محدودیت‌های فعلی (موارد باز، نه رفتار وعده‌داده‌شده)

| مورد | رفتار فعلی / پیگیری |
|---|---|
| تاریخچه legacy | قبل از ledger ثبت‌شده، اولین رخداد قطعی ساخته نمی‌شود؛ reconciliation لازم |
| FIFO و وزن | عدم FK مستقیم GIOItem–PackingItem؛ FIFO فقط فرض پیش‌بینی؛ وزن مبهم unknown |
| تاریخ actual | ordinary refresh frozen برای actual receipt؛ جریان اصلاح audited هنوز طراحی/پیاده‌سازی نشده |
| Policy | خانواده order/packing جدا، sync خودکار ندارد |
| Refresh | bulk/raw و crash window enqueue ممکن است تا sweep stale؛ خطای DB در یک target کل atomic refresh را rollback می‌کند؛ isolated retry per target هنوز نیست |
| تأمین | posted/cancelled/legacy-only و claim نامعتبر پشتیبانی فعلی نیست؛ lead بازار ساخته نشود؛ محاسبه گزارش snapshot واحد transaction-wide نیست |
| محدودیت مقیاس | مرکز invoice و stage diagnostics 500 candidate؛ Excel پایه 10000؛ batch invoice 100؛ query plan و latency واقعی هنوز نیازمند سنجش |
| UX | date input میلادی با label، display شمسی/ISO؛ browser acceptance کامل، race و کارایی هنوز نیازمند ثبت واقعی |
| فروش | 13C-3B مشتری مستقیم و ستون مجاز را اضافه کرد؛ مسئول فعلی CRM معادل کارشناس تاریخی سند نیست و مفهوم تاریخی نیازمند تصمیم جداست |
| دسترسی | packing محدود از بررسی instance استفاده می‌کند؛ بهینه‌سازی نباید scope را بازتر کند |
| انتشار | Merge، migration prod، worker/beat prod، backfill/drain prod و rollback واقعی مجاز یا انجام‌شده تلقی نشوند |

## دفتر ثبت تغییرات (خلاصه مبنا)

این رکوردهای خلاصه از وضعیت مراحل پیشین هستند؛ برای هر مرحله جدید از قالب کامل DEVELOPMENT استفاده کنید. SHAها آخرین کامیت اجرایی آن increment هستند، نه SHAهای این سند.

| مرحله | کامیت/شاهد | نتیجه و نکته |
|---|---|---|
| 12B | `fc5b402951a6a15f0670c4689a90280b75bc319f` | تأمین پیش‌فاکتور، مرحله عبور کرده؛ لاگ مستقل آزمون در این سند موجود نیست |
| 13A | `e99425ff4e72395ba2ba02b3a06ffeee6d141328` | اصلاح تست Paginator؛ object_list ممکن است list باشد. کاربر تأیید کرد |
| 13B-1 | `d4c1338c0d42e54c8d7f6d1fc06a905f1b752f30` | فیلتر فروش و invoice supply؛ تست اولیه duplicate unique_fi_order |
| 13B-1 fix | `36862c70381e43b4068c4fbe27e79ba125ec473c` | fixture به دو ردیف مجاز اصلاح شد؛ constraint و production code تغییر نکرد؛ کاربر تست را تأیید کرد |
| 13B-2 | `2219d3b0d1f5748fb736772e2ffa5da1047b54a1` | ظرفیت و نماهای حمل؛ تأیید تست کاربر |
| 13B-3 | `b8b396d3a42cab05d056e8498cb7583ca76fa40a` | نماهای مدیریتی، age، stage summary و milestone columns؛ تأیید تست کاربر |
| 13C-1 | `76f13646c77a92090cbd9c172ed46ea2d2abe7ac` | fragment/AJAX و lookup؛ Syntax JS بررسی‌شده در توسعه؛ تأیید کاربر برای تست‌ها؛ نتیجه کامل browser/benchmark ثبت نشده |

### 2026-12-05 — ایجاد مرجع دائمی توسعه

- وضعیت: documentation-only. مبنا 76f13646؛ کاربر موفقیت تست 13C-1 را گزارش کرد.
- Backup: `backup/pre-scheduling-docs-20261205-76f1364`، تطابق با مبنا مستقل بررسی شد.
- بررسی: فهرست فایل‌های تست و migration/command، مستندات تخصصی فعلی و قراردادهای قبلی؛ تهیه مرجع مرکزی و AGENTS.md. محتوای تاریخچه فازها حفظ شده است.
- تست اجرایی: کد، مدل، تنظیمات و رفتار اجرایی تغییر نکرده؛ Django/PostgreSQL در این مرحله مجدداً اجرا نشده است. بررسی لینک‌ها و diff فقط کنترل مستندات است.
- Migration/Seed/worker/backfill/Sepidar/Merge: ندارد.
- مرحله بعد: 13C-2 پس از درخواست ادامه؛ در همان commit توسعه، اسناد طبق قرارداد به‌روز شوند.

**از این نقطه به بعد، ثبت تغییر، وضعیت تست و اصلاح مستندات در هر مرحله توسعه الزامی است.**

### 2026-12-05 — فاز 13C-2 — نماهای اختصاصی

- وضعیت: implemented؛ در انتظار اجرای تست‌های واقعی و Migration. مبنا 3d3381faae03734a8d9ab3d1b2288852aab1be6a و Backup `backup/pre-13c2-20261205-3d3381f` با تطابق تأییدشده.
- هدف: ذخیره و مدیریت private report presets هر سه تب، با فیلتر و ستون واقعی و بدون cache نتایج. مدل User.bi_filter مخصوص BI و Profile بدون محل تنظیمات عمومی بررسی شد؛ مدل مستقل SchedulingSavedView انتخاب شد.
- فایل‌ها: models/migration 0148، scheduling_center_saved.py، URL و renderer/centre views، partial saved_views و center_live، order.test_scheduling_center_saved.
- قرارداد: 30 نما به ازای کاربر، نام 80 و یکتایی دقیق، query 4096، schema_version=1، apply دوباره owner/kind/form/scope. POST با CSRF برای create/replace/rename/delete. replace نوع را هم تغییر می‌دهد؛ بدون default/share. fallback عادی و AJAX canonical header. revoke kind از فهرست پنهان؛ حذف/ویرایش آن تا بازیابی مجوز ممکن نیست.
- Migration: 0148 لازم است (جدول جدید، بدون دستکاری داده قبلی). Seed/worker/backfill/Sepidar ندارد. Migration را فقط روی محیط مجاز اجرا کنید.
- تست: `python manage.py test order.test_scheduling_center_saved -v 2`؛ 7 تست جدید (create/apply/export، CRUD/fallback، مالکیت، revoke و object scope، payload/schema/name، quota/CSRF/no-store، packing). Regression تمام ماژول‌های مرکز طبق TEST_MATRIX. بررسی Syntax جاوااسکریپت موفق؛ Django/PostgreSQL، migration plan و browser در محیط توسعه هنوز اجرا نشده. نتیجه واقعی بعد از گزارش کاربر ثبت شود.
- مستندات: README، ARCHITECTURE، TEST_MATRIX، OPERATIONS، ROADMAP و order/SCHEDULING_CENTER.md اصلاح شدند؛ DEVELOPMENT و AGENTS بررسی شدند، قرارداد آنها تغییر نکرده است.
- موارد باز: browser/performance؛ مرحله بعد 13C-3 پس از تأیید تست 13C-2، نه قبل.

### 2026-12-05 — اصلاح 13C-2 — پاسخ مالکیت در POST

- مبنا: 242e0bccb99f35a83eae8d172e8d1ea81ef89c4d؛ backup/pre-13c2-fix-20261205-242e0bc تأیید شد.
- نتیجه محلی گزارش‌شده توسط کاربر: Ran 35 tests in 16.630s، FAILED (failures=1) در test_private_even_for_superuser_and_no_get_mutation (405 != 404).
- علت از کد بررسی‌شده: get_object_or_404 در POST مدیریت نما، Http404 ایجاد می‌کند؛ handler404 عمومی در _keenthemes/urls.py از SystemView (TemplateView بدون post) استفاده می‌کند و dispatch برای POST پاسخ 405 می‌دهد. مشکل در تبدیل پاسخ خطاست، نه شواهدی از دسترسی غیرمجاز.
- اصلاح محدود به order/scheduling_center_saved.py: lookup همچنان owner-scoped؛ در صورت عدم وجود نتیجه، پاسخ صریح 404 عمومی با فرمت مناسب JSON/plain text و no-store، یکسان برای ID ناموجود یا متعلق به دیگری. handler عمومی دست‌نخورده؛ 403 مجوز kind و 405 متد نامجاز حفظ می‌شوند.
- تست order.test_scheduling_center_saved موجود گسترش یافت: هر سه action، هر دو فرمت، مقایسه پیام دو نوع ID، عدم تغییر نمای مالک و Allow: POST. اجرای مجدد 35 تست مرکز و order.test_system_error_status لازم است؛ نتیجه هنوز گزارش نشده.
- Migration جدید، Seed، Worker یا تغییر قواعد عملیات ندارد. DEVELOPMENT/OPERATIONS/AGENTS بررسی شدند، قرارداد آنها تغییر نکرد. مسئله عمومی handler POST خارج از این اصلاح محدود، برای بررسی جداگانه ثبت شد. فاز 13C-3 تا تأیید تست شروع نمی‌شود.

### 2026-12-05 — اصلاح 13C-2 — DOM shadowing در ارسال فرم

- مبنا: 35c451810eec5662af2dc91fd39aa467f7cf8e95؛ backup/pre-13c2-browser-fix-20261205-35c4518 تأیید شد.
- گزارش کاربر: POST /order/scheduling-center/[object%20RadioNodeList] 404 و Unexpected token '<' هنگام ذخیره نما. علت: چهار button با name=action موجب shadow شدن property form.action؛ پاسخ HTML خطا بدون بررسی به response.json ارسال می‌شد.
- تغییر محدود در center_live.html: postSavedView از getAttribute('action') و URL هم‌origin استفاده می‌کند؛ FormData/CSRF و چهار action بدون تغییر. Redirect و Content-Type/JSON نامعتبر با پیام عمومی و status، خطای JSON معتبر با پیام سرور. فهرست پس از موفقیت طبق منطق قبلی تازه می‌شود. هیچ تغییر backend، Migration، Seed، Worker یا Sepidar ندارد.
- آزمون: ماژول اختیاری order.browser_test_scheduling_saved؛ سه تست DOM واقعی Chromium با mock fetch و refresh. نسخه محلی استخراج‌شده از همین توابع/fixture در Chromium 3/3 موفق (1.815s)؛ navigation شبکه در محیط محدود بود، به همین دلیل fixture بدون شبکه است. Syntax کل JS موفق. Django/PostgreSQL و پذیرش واقعی پرتال هنوز نیازمند تأیید کاربر است. نتیجه اصلاح قبلی 404 نیز هنوز تأیید نشده است.
- README، ARCHITECTURE، TEST_MATRIX، ROADMAP و SCHEDULING_CENTER به‌روز؛ قرارداد DEVELOPMENT و AGENTS و دستورهای عملیاتی بدون تغییر. مرحله بعد 13C-3 بعد از تأیید تست و پذیرش.

### 2026-12-05 — 13C-3A — بهینه‌سازی اولیه و ابزار سنجش

- مبنا: 316e9324bceff67da6c1bc207e9ca37928f3340c؛ Backup `backup/pre-13c3-20261205-316e932` تأیید شد. کاربر در همین مرحله موفقیت تست‌های 13C-2 و رفع مشکل ذخیره را تأیید کرد؛ تعداد پاس دقیق/پذیرش همه سناریوهای مرورگر گزارش نشده است.
- تصمیم: 13C-3 را به A (اصلاح کم‌ریسک و benchmark) و B (اندازه‌گیری واقعی، تکمیل فیلترها و Regression نهایی) تقسیم کردیم. تغییر scope یا سیاست برای کاهش query ممنوع. بررسی Packing.user_has_workflow_access و FlowAdminGroup.is_admin_of_group نشان داد منطق legacy و cache/memo مشترک دارد؛ بازنویسی SQL آن بدون تست هم‌ارزی مجاز نیست.
- تغییرات: CountedPaginator و report_rows، projection شرطی مدیریت، محدودیت export در query، format صفحه invoice، lookup بدون scope نامرتبط، pk-only خواندن کاندید Packing و فرمان benchmark_scheduling_center. سقف 500/10000 و قوانین access حفظ شدند.
- 7 تست جدید در order.test_scheduling_center_performance؛ اجرای محلی و Benchmark هنوز لازم. اندازه‌گیری واقعی query plan، latency و heap و کاهش N+1 در Packing محدود هنوز انجام نشده. هیچ درصد بهبود ادعا نمی‌شود.
- Migration جدید/Seed/worker/backfill/Sepidar ندارد. مستندات README/ARCHITECTURE/TEST_MATRIX/OPERATIONS/ROADMAP/SCHEDULING_CENTER به‌روز؛ AGENTS و DEVELOPMENT بررسی شدند.
- 13C-3B: همه موارد باز فروش، فیلتر GIO/Packing، وضعیت بسته/لغوشده، scope/گروه‌های Packing، query plan و browser regression طبق بخش 13C-3 بررسی و تکمیل شوند؛ به فاز 14 هنوز وارد نشوید.

### 2026-12-05 — 13C-3B — تکمیل فیلترها و گزارش تاریخی

- مبنا: 9a9d14623b97cb59953fd32997b58afe235d29ed؛ backup/pre-13c3b-20261205-9a9d146 تأیید شد. کاربر موفقیت تست‌های 13C-3A را گزارش کرد؛ نتایج benchmark اعلام نشده.
- تغییرات: مشتری مستقیم/نام مشتریان مجاز، customer_owner بر اساس CustomerGroup.current_user (نه کارشناس تاریخی)، شناسه GIO/Packing با scope مستقل، lifecycle باز/بسته/لغوشده، مانده GIO و Snapshot receipt، سازگاری فیلترها با saved views و Excel؛ لغوشده به Quick planners راه نمی‌یابد. توضیح و محدودیت هر مورد در ARCHITECTURE.
- 5 تست جدید order.test_scheduling_center_completion؛ Syntax کل JS موفق، Django/PostgreSQL و مرورگر واقعی هنوز اجرا نشده؛ full regression و benchmark لازم. تغییر Migration/Seed/worker/backfill/Sepidar ندارد. README، ARCHITECTURE، TEST_MATRIX، ROADMAP، OPERATIONS، SCHEDULING_CENTER به‌روز؛ AGENTS و DEVELOPMENT بررسی شدند.
- تصمیم‌ها: حفظ سقف 500/10000، عدم اضافه‌کردن شمارنده مستقل برای همه shortcutها قبل از اندازه‌گیری، کارشناس تاریخی سند به دلیل نبود فیلد صریح همچنان نیازمند تصمیم کسب‌وکار؛ مسئول فعلی CRM به‌طور مشخص برچسب خورد. Packing محدود همچنان از instance permission فعلی استفاده می‌کند؛ FlowAdminGroup دارای memo بازگشتی legacy است و تبدیل آن به SQL بدون اثبات هم‌ارزی و اصلاح مستقل ممکن است دسترسی را بازتر کند. این هزینه به‌عنوان مورد باز امنیت/کارایی باقی است. هیچ ادعای کاهش latency بدون اندازه‌گیری نداریم.
- Gate قبل از 14: اجرای تست جدید و کل ماتریس، بررسی browser واقعی، benchmark/EXPLAIN روی دیتای آزمایشی نماینده و تصمیم درباره موارد باز Packing/shortcut count. در صورت شکست اصلاح همین فاز؛ فاز 14 هنوز شروع نشده.

### 2026-12-06 — فاز 14A — داشبورد عملیاتی

- مبنا: 313cc219861d3119e5f24a85d9d2e74795839a9d؛ backup/pre-14a-20261206-313cc21 با تطابق تأیید شد. کاربر موفقیت تست‌های 13C-3B را اعلام کرد؛ دامنه اجرای full regression و خروجی benchmark/EXPLAIN یا پذیرش مرورگر دقیق هنوز گزارش نشده، به Release Gate منتقل شد و تأییدشده تلقی نمی‌شود.
- تقسیم 14 به A حجم عملیات، B گلوگاه، C دقت؛ معیارهای 14A در SCHEDULING_DASHBOARD.md. بازه 7/14/30 دقیق شامل امروز، گذشته و آینده مستقل؛ هفتگی بلوک 7 روزه از ابتدای بازه، نه هفته تقویمی. forecast active/fresh و نه ready_now؛ actual current revision و شامل بسته غیرلغوشده؛ unknown/queue ممکن است هم‌پوشان. Live GIO/packing capacity و مراحل Packing؛ وزن و مقدار فعلی سند، نه مقدار واقعی تاریخی/آتی رخداد. هیچ grand total چند milestone/kind/customer.
- فایل‌های جدید: scheduling_dashboard.py، scheduling_dashboard_views.py، dashboard.html، test_scheduling_dashboard.py و SCHEDULING_DASHBOARD.md. URL و لینک مرکز، workload_scope اختیاری در مرکز، --report dashboard در benchmark موجود. مجوز موجود مرکز و scope مستقل؛ GET خواندنی، بدون Migration/Seed/worker/backfill/Sepidar. سقف cohort 10000، streaming، خطای 400 بدون partial result. رفتار قبلی مرکز و saved schema حفظ شد.
- تست 8 مورد نوشته شده؛ Django/PostgreSQL، مرورگر و benchmark واقعی در این محیط اجرا نشده‌اند. معیار پذیرش و دستورات در TEST_MATRIX؛ وضعیت نتایج پس از گزارش کاربر ثبت شود. README، ARCHITECTURE، TEST_MATRIX، ROADMAP، OPERATIONS، SCHEDULING_CENTER و سند جدید داشبورد به‌روز؛ AGENTS و DEVELOPMENT بررسی شدند.
- موارد باز: scope per-instance Packing، کارایی DB و browser regression قبلی، شمارنده مستقل shortcutها، کارشناس تاریخی فروش؛ این موارد حل‌شده تلقی نمی‌شوند. 14B پس از تأیید 14A، سپس 14C؛ Release Gate و Merge با تأیید صریح جداگانه.

### 2026-12-06 — 14A — ثبت Benchmark و ابزار تشخیص

- مبنا: 4b04adbc2601b011b1aa83b43d0717cd180a4a4d؛ backup/pre-14a-profile-20261206-4b04adb با تطابق تأیید شد. کاربر موفقیت تست‌ها را اعلام کرد (تعداد/دامنه دقیق گزارش نشده).
- benchmark ارسالی کاربر: `{"samples":[{"queries":19,"db_ms":599.04,"total_ms":9947.3,"response_bytes":345732},{"queries":18,"db_ms":647.63,"total_ms":10062.86,"response_bytes":345732},{"queries":24,"db_ms":1683.66,"total_ms":11944.34,"response_bytes":345732}]}`. میانگین total 10651.50ms، db execute 976.78ms، queries 20.33، حجم 345732 bytes. حدود 90.8% زمان خارج از db_ms است؛ علت دقیق نامعلوم (fetch/ORM compilation/aggregation/layout/template محتمل). query، نقش، حجم dataset و cache state دقیق در گزارش ذکر نشده‌اند؛ همان شرایط برای مقایسه حفظ شود. کارایی تأیید نشده.
- تصمیم: پیش از 14B تشخیص گلوگاه، بدون تغییر قواعد گزارش. گزینه اختیاری --profile در benchmark؛ timing ثابت permission/scope/planned/actual/reviews/live_*/presentation/layout/template و other_ms، تعداد و زمان execute هر بخش. بدون داده/SQL/پارامتر، بدون هدر عمومی؛ خروجی معمول حفظ. فایل scheduling_profile.py و نقاط اندازه‌گیری dashboard/workload/command. هیچ تغییر scope/عدد/حد/Migration/Seed/worker/backfill/Sepidar. معماری و DEVELOPMENT/AGENTS بررسی و قرارداد دامنه بدون تغییر؛ README، TEST_MATRIX، OPERATIONS، ROADMAP و SCHEDULING_DASHBOARD اصلاح شدند.
- سه تست جدید در order.test_scheduling_dashboard، تست regression ابزار قبلی محفوظ؛ هنوز در Django/PostgreSQL اجرا نشده. اجرای profile واقعی توسط کاربر لازم است، سپس بهینه‌سازی phase غالب و اندازه‌گیری قبل/بعد. هدف پیشنهادی کمتر از 2s معمول روی همین dataset، نه SLA قطعی. 14B شروع نشده، Merge/Release مجاز نیست.

### 2026-12-06 — 14A-P1 — تشخیص تفصیلی کارایی

- وضعیت: پیاده‌سازی تشخیص، منتظر تست PostgreSQL و profile-detail واقعی؛ 14A تأیید کارایی نشده.
- مبنا: 1f5f97b473e56a1280968742cddc16655fde48aa؛ backup/pre-14a-p1-20261206-1f5f97b ایجاد و SHA مستقل تأیید شد.
- profile ارسالی کاربر: total 11519.14/9719.39/9981.28 ms، db execute 1769.32/596.90/612.49 ms، queries 25/18/18، bytes 345732 هر نمونه. میانگین total 10406.60، db 992.90، queries 20.33. میانگین نمونه 2/3: packing_partial 2983.85، packing_ready 2884.57، gio_ready 1680.10، planned 924.59، actual 734.46، reviews 501.21، template 131.25 ms. سه live حدود 76.6%؛ template اجرای اول 2089.59 ms. داده/نقش/فیلتر دقیق معلوم نیست؛ همان شرایط تکرار شود.
- مسیر کد: workload سه بار filter_trade و packing_capacity_queryset را طی می‌کند؛ nested annotation/subquery و fetch/ORM محتمل‌اند، علت قطعی هنوز اثبات نشده. P1 تشخیص، P2 بهینه‌سازی Live، P3 سایر مراحل و benchmark/Regression؛ پیش از 14B پذیرش کاربر.
- CLI اختیاری --profile-detail: پنج/شش cohort measured طبق kind، build، compile بیرونی (nested بدون double count)، execute، fetch، iteration، rows، طول SQL و تعداد پارامتر، residualهای ORM و aggregate/other. --explain اختیاری: فقط آخرین sample پس از زمان‌سنجی، SELECT موجود، EXPLAIN JSON بدون ANALYZE؛ خلاصه عددی ساختار و هزینه تخمینی، نه SQL/نام/پارامتر/plan خام. بدون extra query در نمونه زمان‌سنجی. Hookهای Django 4.2 فقط command، reset و restore. جزئیات و محدودیت‌ها در OPERATIONS.
- فایل‌های اجرایی scheduling_profile_detail.py، scheduling_profile.py، scheduling_dashboard.py و benchmark command؛ سه تست جدید در test_scheduling_dashboard (دو pure، یک Django). Django/PostgreSQL واقعی در محیط دستیار اجرا نشده؛ نتیجه و تعداد تست profile قبلی نیز هنوز تأیید نشده. قواعد scope، سقف cohort، وزن، quantity، drill-down و Excel بدون تغییر؛ Migration/Seed/worker/backfill/Sepidar/Merge ندارد. AGENTS، DEVELOPMENT و ARCHITECTURE بررسی شدند؛ قرارداد دامنه بدون تغییر.
- Gate: دستور TEST_MATRIX و دو benchmark عادی/تفصیلی با همان شرایط، بررسی counts/compile/fetch/estimated plan؛ سپس تصمیم P2. هدف پیشنهادی <2s همان workload، نه SLA.

### 2026-12-06 — 14A-P2 — کنترل محدود JIT

- مبنا: a318604b27d208cc5eb21f99a43b1152996b9606؛ backup/pre-14a-p2-20261206-a318604 از SHA دقیق ساخته و مستقل تأیید شد. کاربر موفقیت تست‌های 14A-P1 را اعلام کرد (تعداد دقیق نامعلوم).
- P1 نتیجه profile-detail واقعی ارسالی: JIT ON (سه نمونه) total_ms 10177.80/10242.95/10594.47، db_ms 601.34/630.77/767.09، queries 19/18/18؛ JIT OFF total_ms 1527.53/363.50/385.54، db_ms 59.39/53.84/60.52، queries 19/18/18. میانگین total 10338.41 به 758.86 ms (92.66% کاهش؛ 13.62x)، گرم 10418.71 به 374.52 ms (96.41%؛ 27.82x). HTML 345732 bytes ثابت؛ تعداد planned/actual=0/0، live gio/full/partial=85/380/11 ثابت. برابری اندازه و count اثبات برابری همه مقادیر نیست.
- Query ثابت: kind=order&horizon=30&grouping=week&lang=en؛ نقش دقیق معلوم نیست؛ همان کاربر در مقایسه حفظ شود. خروجی DB name main؛ عملیاتی بودن تأیید نشده، تکرار روی PostgreSQL آزمایشی ایزوله. آزمایش OFF با SET jit فقط در نشست CLI؛ تغییر دائمی گزارش نشده. نمونه اول OFF other_ms=1052.89، علت نامعلوم؛ warm ~1ms.
- Fetch غالب ON در پنج cohort؛ compile Django مجموع تقریباً 37ms. میانگین wall ON/OFF (ms): planned 974.35/22.16، actual 739.39/18.55، reviews 535.06/28.36، GIO 1871.22/47.51، packing full 3010.34/64.85، partial 2955.51/53.98. server-side cursor بخشی از اجرای واقعی را در fetch انجام می‌دهد؛ این زمان صرفاً انتقال داده نیست.
- Estimated plans در ON/OFF ساختار و هزینه ثابت، JIT true/false: planned nodes/subplans/estimated rows/cost=75/31/1/6386563.26؛ actual=58/25/1/4714608.21؛ gio=110/26/3/1281607.45؛ packing full/partial=187/43/1/2239966.24 هرکدام. SQL bytes 8251/6017/11139/18464/18463 و parameter count 112/71/92/137/137 ثابت. JIT عامل غالب در همین workload؛ estimated cost واحد زمان نیست، ناهماهنگی تخمین cardinality و subquery تکراری بدهی فنی؛ بازنویسی ظرفیت فعلاً تعویق.
- تصمیم P2: کنترل JIT فقط workload داشبورد روی default PostgreSQL؛ SCHEDULING_DASHBOARD_DISABLE_JIT پیش‌فرض true، opt-out محیطی 0. Atomic مستقل یا savepoint؛ current_setting و set_config local، restore مقدار اولیه در مسیر موفق و rollback در exception/needs_rollback. Permission/form/render خارج scope؛ Order و Packing؛ مرکز/Excel و سایر اتصال‌ها بدون تغییر. با setting false یا non-PostgreSQL بدون کنترل SQL/atomic اضافه. JIT ناموجود بدون تنظیم. عدم تغییر isolation level؛ SELECTها eager داخل scope. هیچ تغییر business SQL/مدل/داده/Migration/Seed/worker/backfill/Sepidar/Merge.
- benchmark تفصیلی jit_scope و EXPLAIN مجدد تحت همان policy خارج نمونه زمان‌سنجی؛ countهای کل شامل overhead ثابت مدیریت transaction/GUC، phaseهای موجود بدون تغییر. تست‌های fallback، autocommit، nested، Python/DB exception و rollback marker/read-only، view parity/scope/cap نوشته شد (9 test methods جدید؛ Django/PostgreSQL در محیط دستیار در دسترس نبود). AGENTS و DEVELOPMENT بررسی شدند؛ README، ARCHITECTURE، OPERATIONS، TEST_MATRIX، ROADMAP و سند داشبورد به‌روز.
- Gate: اجرای تست P2 و benchmark عادی/تفصیلی بدون SET دستی روی همان dataset آزمایشی و تأیید کاربر. P3 اعتبارسنجی Order/Packing، admin/limited، 7/14/30، milestoneهای دارای planned/actual، مرورگر و regression؛ هدف پیشنهادی معمول <2s نه SLA. 14B پس از پذیرش 14A و Release Gate جدا.

### 2026-12-06 — 14A-P3.2 — ماتریس اعتبارسنجی، تعویق P3.1

- مبنا: 0537877abcaa0db7c1568eade81194639c78b8ad؛ backup/pre-14a-p3-20261206-0537877 ایجاد و مستقل تأیید شد. کاربر موفقیت تست‌های P2 را تأیید کرد؛ تعداد پاس/اسکیپ دقیق گزارش نشده.
- نتیجه benchmark خودکار P2 گزارش کاربر: total_ms=2495.59/525.92/772.28؛ db_ms=1177.75/135.88/333.42؛ queries=30/23/23؛ response_bytes=345732 ثابت. میانگین 1264.60ms؛ گرم 649.10ms، کاهش 93.77% نسبت به P1 ON گرم 10418.71ms (16.05x). jit_scope همه policy_enabled=true/before=on/effective=off؛ پنج estimated plan jit=false؛ همان SQL bytes/subplans و تعداد planned/actual=0/0، live gio/full/partial=85/380/11. counts/bytes شواهد ثبات، نه اثبات همه مقادیر؛ تست‌های P2 به تأیید کاربر.
- template در نمونه اول 2175.80ms (87.19% total)، db_ms=1114.12، queries=16؛ نمونه دوم/سوم 193.58/170.05ms و 10 query هرکدام. افزایش ثابت 5 query گرم با overhead GUC/savepoint سازگار است. علت دقیق اولین فراخوانی از سوی کاربر تشریح نشده؛ کاربر اعلام کرد علت را می‌داند و صریحاً رفع آن را به آینده موکول کرد. P3.1 deferred-by-user، نه resolved؛ Template/Layout/Context Processor/JIT scope تغییر نمی‌کند. اولین نمونه همچنان ثبت می‌شود، اما فعلاً gate گرم <2000ms جدا از آن است. بازنویسی subquery و تخمین cardinality همچنان بدهی فنی.
- P3.2: فرمان مستقل benchmark_scheduling_matrix، 2 kind × 3 horizon × 2 grouping، یک یا دو حساب صریح (حداکثر 24 scenario × 5 تکرار)، فیلتر محدودکردن kind/horizon/grouping و milestone معتبر هر kind، زبان en/fa. استفاده مستقیم از فرمان read-only قبلی با profile-detail، بدون EXPLAIN و بدون SET دستی. حساب با label primary/comparison بدون username در JSON؛ نقش واقعی را اپراتور تأیید کند. هر scenario transaction مستقل، first و warm repeats (نه تضمین cold cache)، mean/max و معیار پیشنهادی همه warm <2000ms، ثبت countهای cohort، template، jit_scope و plan/actual nonempty coverage؛ 403 و 400 بدون partial result به‌عنوان incomplete، نه success. خطای غیرمنتظره fail صریح. شمارنده کامل پذیرش نیست؛ dataset/role/milestone populated باید جدا بررسی شود.
- فایل جدید order/management/commands/benchmark_scheduling_matrix.py و order/test_scheduling_matrix.py (7 تست CLI composition/coverage/summary/validation/error). تست‌های جدید نوشته و در این محیط Django/PostgreSQL اجرا نشده‌اند؛ P3.2 benchmark واقعی هنوز باز. AGENTS، DEVELOPMENT و ARCHITECTURE بررسی شدند؛ قرارداد اجرایی و معماری تغییری ندارد. README، ROADMAP، OPERATIONS، TEST_MATRIX و سند dashboard به‌روز. هیچ تغییر runtime، SQL کسب‌وکار، scope، migration/seed/worker/backfill/Sepidar/Merge.
- Gate: اجرای تست جدید و ماتریس روی PostgreSQL آزمایشی، حساب نقش مناسب/محدود و داده واقعی نماینده (نه production)، در صورت صفر بودن planned/actual milestone مناسب انتخاب و تکرار. P3.3 بررسی Regression و مرورگر و drill-down/Excel؛ پذیرش صریح کاربر برای 14A. 14B و Release هنوز شروع نشده‌اند. P3.1 تعویق مانع فعلی ورود به 14B نیست، پس از پذیرش سایر معیارها.

### 2026-12-06 — 14A-P3.3 — بسته پذیرش نهایی

- مبنا: e488f0ac30c62a0a988e8a03a68bb722763403a7؛ backup/pre-14a-p3-3-20261206-e488f0a ایجاد و SHA مستقل تأیید شد. کاربر موفقیت تست‌های P3.2 را اعلام کرد (تعداد دقیق و skip نامعلوم). JSON benchmark ماتریس هنوز دریافت نشده؛ پذیرش کارایی چندسناریویی/نقش‌ها و داده populated ادعا نمی‌شود.
- P3.1 همچنان به تصمیم کاربر deferred؛ اولین درخواست در خروجی ثبت می‌شود، اما شرط فعلی پذیرش گرم است. هیچ بررسی یا اصلاح Template/Layout/Context Processor/JIT scope انجام نشده.
- سه روش تست تکمیلی در order/test_scheduling_dashboard.py: populated Order/Packing برای 12 ترکیب نوع/بازه/گروه‌بندی در دو زبان با تاریخ مرزی، scope/transport و سند حذف‌شده یا خارج scope، exact IDs مرکز، مقدار و وزن bucket/panel و Excel هر دو زبان در horizon 30؛ Excel parity کارت‌های live و reviews و حالت خالی با سندهای مرکز در هر دو kind. تست‌های قبلی بدون تضعیف.
- docs/scheduling/ACCEPTANCE_14A.md جدید: وضعیت شواهد، فرمان check/migration dry-run/کل suite مرکز، ماتریس نقش‌ها و populated، B01..B09 مرورگر/Excel، فرم ثبت نتیجه و شرط 14B. README/ROADMAP/TEST_MATRIX/OPERATIONS و سند تخصصی به‌روز؛ AGENTS/DEVELOPMENT/ARCHITECTURE بررسی شدند، قرارداد معماری بدون تغییر.
- فقط تست و مستندات؛ runtime/SQL/مدل/داده/مجوز/پیکربندی بدون تغییر، migration/seed/worker/backfill/Sepidar/Merge ندارد. اجرای واقعی Django/PostgreSQL، مرورگر و ماتریس در محیط دستیار در دسترس نبود؛ سه تست جدید نوشته و نه اجرا. Gate فعلی تکمیل شواهد طبق ACCEPTANCE_14A و تأیید صریح کاربر؛ 14B هنوز شروع نشده و Release Gate جدا.

### 2026-12-07 — توقف توسعه و آغاز بازبینی از ابتدا (تصمیم کاربر)

- مبنا: 0b749dfb9267551fc6aa23f627eeeaea77f77c59؛ backup/pre-review-pause-20261207-0b749df ساخته و مستقل تأیید شد. کاربر موفقیت تست‌های P3.3 را اعلام کرد؛ تعداد دقیق/skip و شواهد matrix/browser/check/migration dry-run گزارش نشده. پذیرش عملیاتی نهایی 14A ادعا نمی‌شود.
- توسعه قابلیت جدید متوقف؛ 14B/14C، release و merge تا تأیید مجدد کاربر شروع/ادامه داده نشود. P3.1 همچنان به تصمیم قبلی تعویق. توقف توسعه به معنی خاموش‌کردن worker یا beat نیست. بازبینی از ابتدا و احتمال اصلاح تصمیمات قبلی با تأیید کاربر.
- اولویت: درک صحیح مکانیزم queue refresh سفارش‌ها، تعیین دامنه همه سفارش‌های واجد شرایط، audit coverage و dry-run، سپس طرح تکمیل صف و پردازش کنترل‌شده فقط با تأیید جداگانه؛ بعد بازبینی سایر بخش‌ها. صف خالی یا وجود job، اثبات forecast معتبر نیست. فرمان sweep/backfill فعلی هر دو kind را enqueue و drain می‌کند؛ enqueue_sweep در سطح تابع فیلتر order دارد. دامنه بسته legacy، اسناد فاقد مرحله و پیش‌بینی نامعلوم باید مشخص شود.
- مرجع جدید [REVIEW_ORDER_FORECAST_QUEUE.md](REVIEW_ORDER_FORECAST_QUEUE.md) بر اساس کد واقعی queue/forecast/commands/tasks/settings/models/events. README/OPERATIONS/TEST_MATRIX/ACCEPTANCE به‌روز. فقط مستندات؛ هیچ عملیات DB، تغییر worker/config، migration، seed، backfill، enqueue/drain، تغییر runtime یا merge انجام نشده. تست جدید لازم/اجرا نشده. مرحله بعد خواندن وضعیت و توافق دامنه؛ نه اجرای خودکار write یا شروع 14B.

### 2026-12-08 — Operational Review / requirements clarification
- وضعیت: requirements recorded / design pending؛ مبنا cda3f396456acfad3dd385a3b1c87625a1262ca5؛ backup/pre-review-requirements-20261208-cda3f396 تأیید شد.
- کاربر انحراف مرحله‌ای و تجمعی عملکرد، پیش‌بینی مراحل آینده، تاریخچه کامل جزئی GIO/Packing/Receipt، ارتباط مقداری دقیق‌تر، بازبینی milestone و تقویم تعطیلات پیش‌فرض با override دستی را درخواست کرد. مثال‌ها و یافته‌های کد در [REVIEW_ORDER_FORECAST_QUEUE.md](REVIEW_ORDER_FORECAST_QUEUE.md#۵-تکمیل-نیازمندیهای-بازبینی--2026-12-08) (بخش ۵).
- ترتیب پیشنهادی A1 تقویم/واحد انحراف، A2 baseline و عملکرد، A3 مدل ارتباط، A4 ردیابی/گزارش/milestone، A5 تلفیق و تأیید Seed؛ فرمول‌ها و schema هنوز مصوب نیستند. توقف 14B/14C، release و عملیات صف پابرجاست.
- فقط مستندات؛ هیچ تغییر اجرایی/DB/Policy/Seed/worker/backfill/Sepidar/Merge. تحلیل استاتیک، بدون تست جدید یا اجرای تست؛ معیارهای پذیرش پیشنهادی در سند Review و TEST_MATRIX. ARCHITECTURE و OPERATIONS قرارداد اجرایی فعلی را توصیف می‌کنند و تغییری نکرده‌اند. Gate بعدی: توافق A1 پیش از پیاده‌سازی.

### 2026-12-09 — A1 design approved / A1.1 rules gate
- مبنا f9a489443e3f29c6a055ffbf81472ba273fb382d؛ حساب mejomba و HEAD تأیید؛ backup/pre-a1-design-20261209-f9a48944 مستقل تأیید شد.
- طراحی مرکزی، چهار تقویم، تقدم override، import محلی، پوشش ناقص provisional، نسخه baseline/forecast، UI مستقل، واحد محاسباتی، ترتیب A1.1–A1.5 مصوب؛ نمای یکپارچه سفارش با تقویم منشأ و قرارداد منفی/قرمز تأخیر و مثبت/سبز تعجیل و نمودار bar/line نیز ثبت. [سند تفصیلی](REVIEW_A1_CALENDAR_DESIGN.md).
- بررسی واقعی مدل/clone/publish، guard migration 0013 و تست‌های محافظت؛ A1.1 پیشنهادی دو مدل مرکزی + transactional services + DB guards جدید، نه اتصال موتور. جزئیات schema/provisioning/guard منتظر تأیید صریح قبل از کدنویسی مطابق درخواست کاربر. A1.2–A1.5 نیز Gate مستقل؛ بعد از هر اجرا گزارش و تأیید نتیجه.
- فقط مستندات؛ runtime/migration/seed/policy/DB/worker/queue/Sepidar/Merge بدون تغییر. تست جدید نوشته/اجرا نشده؛ معیارهای پذیرش در TEST_MATRIX و سند A1. ARCHITECTURE و OPERATIONS بررسی شدند؛ قرارداد اجرایی فعلی تغییر نکرد. مرحله بعد تأیید قواعد A1.1 و سپس پیاده‌سازی؛ 14B/14C و release متوقف.

### 2026-12-09 — A1.1 / central versioned calendar registry
- وضعیت: implemented / acceptance pending؛ قواعد A1.1 صریحاً user-approved. مبنا 0c02f3df9dbd84c5f59a60cb26f36e43c67a1d72؛ حساب mejomba و backup/pre-a1-1-20261209-0c02f3df مستقل تأیید.
- مدل‌های calendar_models.py و services calendars.py، registration workflow/models.py، migration 0014، تست workflow.test_calendar_registry. family lock/high-water mark، draft clone/validate/publish، permission مستقل و immutable published PostgreSQL guards؛ actor FK PROTECT و عدم reuse شماره حذف‌شده تصمیم فنی؛ قرارداد تفصیلی در [REVIEW_A1_CALENDAR_DESIGN.md](REVIEW_A1_CALENDAR_DESIGN.md) بخش ۶.
- نیاز جدید ارتقای انتخابی مجموعه سفارش‌ها به نسخه دقیق مقصد، preview/apply با scope، حفظ history/baseline و pin در refresh بعدی، در بخش ۷ ثبت شد؛ A1.3/A5 و نه A1.1.
- migration فقط schema/guards جدید؛ هیچ اجرای migration، seed، queue/worker، تغییر policy/forecast، سفارش، Sepidar، release یا merge در این مرحله. کد و تست قبلی بدون تغییر به جز registration مدل‌ها. تست ۱۴ روش جدید نوشته؛ اجرای Django/PostgreSQL/check/migrate در محیط دستیار در دسترس نیست؛ نتیجه واقعی از کاربر در portal_test لازم است. README/ARCHITECTURE/OPERATIONS/TEST_MATRIX/Review و workflow/scheduling/README به‌روز؛ Gate بعدی اجرای تست و تأیید کاربر قبل از طراحی A1.2.

### 2026-12-14 — A1.1 user-confirmed / A1.2 rules gate
- مبنا و آخرین کامیت اجرایی مورد تأیید کاربر: 60e0b52d80bc4bfb0f0a734c32930a40e09df91a؛ حساب mejomba و HEAD و backup/pre-a1-2-design-20261214-60e0b52d مستقل تأیید شد. کاربر اعلام کرد تست‌ها و Migrationها مطابق انتظار بودند؛ log خام، تعداد pass/fail/skip و جزئیات مستقل فرمان‌ها دریافت نشده، پذیرش بر اساس گزارش کاربر نه اجرای دستیار.
- بررسی مجدد calendar_models.py، calendars.py، migration 0014 و تست‌ها؛ طرح [REVIEW_A1_2_HOLIDAYS_DESIGN.md](REVIEW_A1_2_HOLIDAYS_DESIGN.md) شامل provisioning draft چهار تقویم، هفته کاری گمرک پیشنهادی، import/preview/digest/source/coverage، holiday/override/precedence، clone و publish با guard جدید و تست‌ها؛ جزئیات هنوز نیازمند تأیید کاربر.
- فقط مستندات. هیچ runtime/migration/seed/holiday dataset/DB/Policy/Forecast/queue/worker/Sepidar/Merge و تست جدید نوشته/اجرا نشده. ARCHITECTURE و OPERATIONS بررسی شدند؛ قرارداد اجرایی تغییر نکرد، وضعیت پذیرش در OPERATIONS ثبت شد. Gate بعدی: تأیید قواعد A1.2 قبل از کدنویسی؛ سپس تست/تأیید نتیجه پیش از A1.3.

### 2026-12-14 — A1.2 / holiday datasets and manual overrides
- وضعیت implemented / acceptance pending؛ ۱۱ قاعده مصوب، ایران شنبه تا پنجشنبه کاری و فقط جمعه تعطیل. مبنا 4f6fea6065b9ef1e53303f330077b9e520a3c83b، حساب و HEAD و backup/pre-a1-2-20261214-4f6fea60 مستقل بررسی.
- سه مدل، 0015 و چهار PG guard، calendar_days.py و تکمیل calendars.py، provisioning و import management commands، دو CSV ملی چین و source metadata؛ پوشش رسمی ایران/گمرک مجهول. هیچ seed/import/publish خودکار، engine/Policy/Forecast/queue/worker/UI/Sepidar/Merge یا DB write عملیاتی.
- ۱۴ test method جدید در workflow.test_calendar_days؛ fixture A1.1 به none تغییر کرد چون هدف structural versioning است و official اکنون باید پوشش داشته باشد؛ assertهای قبلی محفوظ. PostgreSQL/Django/psycopg در محیط دستیار در دسترس نبود؛ تست، Migration و check اجرا نشده‌اند. شواهد خام تست/نتیجه user gate لازم. README/ARCHITECTURE/OPERATIONS/TEST_MATRIX/Review و module README هم‌زمان اصلاح. [جزئیات و محدودیت‌ها](REVIEW_A1_2_HOLIDAYS_DESIGN.md). A1.3 فقط بعد از تأیید کاربر و قواعد مستقل.

### 2026-12-15 — A1.2 / PostgreSQL guard test correction
- مبنا a8772b68287ce6116765cdb65c14e53c0bd6cd3e؛ حساب mejomba و backup/pre-a1-2-test-fix-20261215-a8772b68 مستقل تأیید شدند.
- گزارش کاربر: ۲۸ تست در 5.228s، یک error در CalendarDayGuardTests.test_published_children_immutable؛ RelatedManager.delete وجود ندارد و قبل از رسیدن به guard خطا رخ می‌دهد. فقط batch.holidays.all().delete() جایگزین شد؛ assertRaises(IntegrityError) و transaction.atomic و سایر assertionها محفوظ. فراخوانی‌های delete در دو suite تقویم بررسی شدند؛ مورد مشابه دیگری مشاهده نشد.
- فقط تست و مستندات؛ قرارداد ARCHITECTURE و OPERATIONS بدون تغییر، Migration/Trigger/مدل/Policy/Forecast/queue/worker/DB/Sepidar/Merge بدون تغییر. اجرای مجدد تست در محیط دستیار انجام نشده؛ ابتدا تست منفرد، سپس ۲۸ تست بدون skip PostgreSQL، regression و check/migration dry-run/plan در portal_test. پذیرش عملیاتی provisioning/import و تأیید کاربر همچنان باز؛ A1.3 شروع نشود.

### 2026-12-15 — keepdb policy / A1.2 user-reported test success
- مبنا e590c24a494a4603333c5ef398112ea965f8bd37؛ حساب mejomba و backup/pre-keepdb-a1-2-20261215-e590c24a مستقل تأیید شدند.
- کاربر موفقیت اجرای تست‌های پس از اصلاح را اعلام کرد؛ خروجی خام، تعداد دقیق pass/fail/skip و وضعیت جداگانه هر فرمان موجود نیست؛ اجرای مستقل دستیار انجام نشده. پذیرش عملیاتی A1.2 همچنان باز.
- سیاست عمومی مصوب: keepdb در توسعه روزمره فقط DB تست اختصاصی؛ migrationها فعال، هیچ تغییر نتیجه یا معیار تست پذیرفته نیست، clean acceptance و رفع اختلاف warm/clean الزامی. AGENTS/DEVELOPMENT/OPERATIONS/TEST_MATRIX/README/Review/module README به‌روز شدند. هیچ تغییر runtime/settings/runner/migration/DB/Policy/Forecast/queue/worker/Merge. parity و صرفه‌جویی هنوز اندازه‌گیری نشده. ARCHITECTURE قرارداد اجرایی بدون تغییر.
- مرحله بعد پذیرش عملیاتی چهار تقویم و import چین در portal_test طبق OPERATIONS، سپس تأیید کاربر و طراحی قواعد A1.3؛ هیچ عملیات واقعی در این کامیت انجام نشده است.

### 2026-12-15 — A1.2 user acceptance / A1.3 design proposal
- مبنا b024307a54fa7cfe141b1b1b66a6312bcd90de44؛ backup/pre-a1-3-design-20261215-b024307a مستقل تأیید شد. کاربر پس از دستورهای پذیرش اعلام کرد خروجی تست‌ها مورد انتظار و تأیید است؛ به‌عنوان Gate user-confirmed A1.2 تفسیر شد، بدون شواهد خام یا اجرای مستقل DB. parity keepdb/clean جداگانه اندازه‌گیری نشده.
- بررسی engine/configuration/scheduler/policies/history/models، 0013 و adapterها/forecast_service/milestones/seed؛ پیشنهاد [A1.3](REVIEW_A1_3_ENGINE_INTEGRATION.md) شامل FK نسخه منتشرشده، snapshot و materialization، coverage per component، legacy compatibility، حفظ baseline و طراحی pin انتخابی؛ هنوز نیازمند تأیید قواعد. هیچ تغییر runtime/DB/migration/seed/Policy/Forecast/queue/Sepidar/Merge؛ ARCHITECTURE قرارداد جاری بدون تغییر. تست جدید نوشته/اجرا نشده. A1.4/A2–A5 و B–G/14B/14C همچنان Gate مستقل دارند.

### 2026-12-16 — A1.3a implementation / acceptance pending
- مبنا c2cef0eee6752f0e994f52edb3bfcbb3a08c8fe1؛ backup/pre-a1-3a-20261216-c2cef0ee با همان SHA مستقل تأیید شد؛ کاربر هر ده قاعده و تقسیم سه‌مرحله‌ای را صریحاً تصویب کرد.
- models.py/policy_calendars.py/policies.py/scheduler.py/write_scope.py، migration 0016 و test_policy_calendar_link.py؛ nullable exact pin، snapshot schema 1، effective rows، clone/validation و guard. [قرارداد](REVIEW_A1_3_ENGINE_INTEGRATION.md) و [ماتریس](TEST_MATRIX.md). 0013–0015 و Legacy/Forecast/history/engine بدون تغییر. هیچ DB runtime write/seed/publish/queue/worker/Sepidar/Merge؛ reversal فقط بدون linked rows و با lock انحصاری؛ ۱۱ روش تست شامل partial/none، batch superseded و رد snapshot جعلی با digest محلی معتبر.
- تست Django/PostgreSQL، check، migration و performance هنوز اجرا نشده‌اند. مرحله بعد اجرای suite یکسان keepdb/clean و تأیید کاربر؛ سپس A1.3b (coverage) و A1.3c (history) جداگانه. 14B/C و A1.4/A2–A5/B–G/release همچنان Gate مستقل.


## A1.3a — رفع خطای بررسی JSONField خالی در Django 4.2.0 (2026-12-17)
- نتیجه گزارش‌شده کاربر: smoke اختصاصی بدون خطا؛ Regression ۱۱۹ تست، ۱ شکست در `order.test_scheduling_portal.SchedulingPortalTests.test_calendar_weekdays_and_exception` (پاسخ ۲۰۰ به‌جای ۳۰۲). خطای فرم با بررسی مستقیم: `Constraint “wf_sched_calendar_link_pair” is violated.`
- علت: باگ Django 4.2.0 در ارزیابی `JSONField(None)` به‌عنوان JSON `null` به‌جای SQL NULL در `CheckConstraint.validate()`؛ upstream Django ticket #34754، اصلاح‌شده در سری 4.2.x. این اشکال در `full_clean()` برای تقویم Legacy بدون لینک ظاهر می‌شود، نه در قید صحیح PostgreSQL.
- تغییر محدود: فقط هنگام خالی بودن هر دو فیلد مرکزی، `WorkflowCalendar.validate_constraints()` بررسی ORM قید جفتی را کنار می‌گذارد؛ `clean()` همچنان هر حالت ناسازگار را رد می‌کند؛ UniqueConstraintهای دیگر، CHECK واقعی دیتابیس، triggerهای 0013 و 0016 و محافظت نسخه منتشرشده فعال می‌مانند. Migration، schema، requirement، engine، history و Forecast بدون تغییر.
- یک تست جدید (مجموعاً ۱۲ تست اختصاصی): `full_clean()` و ذخیره تقویم Legacy، حفاظت UniqueConstraint، رد دو حالت ناسازگار، و صحت `full_clean()` پس از لینک نسخه Published. تست پورتال موجود بدون تغییر معیار `302` نگه داشته شد.
- اجرای اصلاح در محیط دستیار امکان‌پذیر نبود؛ پذیرش باز. ابتدا `workflow.test_policy_calendar_link` و تست پورتال ناموفق را با `--keepdb` اجرا کنید، سپس Regression کامل یکسان با keepdb و clean؛ بدون Skip PostgreSQL و با حفظ test DB اختصاصی.


### 2026-12-17 — تصویب Gate دائمی پذیرش عملی و ثبت نتیجه Regression A1.3a
- خواسته جدید کاربر: پس از **هر** فاز، همراه خروجی تست کدنویسی، دستیار موظف به ارائه مسیر کامل پرتال، نقش، گام‌های دقیق آزمون، نام/مکان عناصر UI، رفتار قبل/بعد، طراحی/RTL/responsive، حالت منفی و معیار PASS است. این مصوبه سراسری در `AGENTS.md` و [سند استاندارد پذیرش](../PORTAL_ACCEPTANCE_STANDARD.md) ثبت و برای موتور زمان‌بندی در DEVELOPMENT/TEST_MATRIX/OPERATIONS و [چک‌لیست A1.3a](ACCEPTANCE_A1_3A_PORTAL.md) اجرا شده است.
- مبنا: branch `feature/workflow-scheduling-engine`، SHA `0dc14ce74900c1e78a0b7c3b12a74a43e19705d3`، backup `backup/pre-portal-acceptance-standard-20261217-0dc14ce7` با SHA برابر و independently verified.
- **تست‌ها:** کاربر موفقیت تست‌های اصلاحی (۱۳ تست مورد انتظار) و Regression کامل `--keepdb` را گزارش کرده است. آخرین اجراکننده کاربر است؛ raw result/count/skip Regression اصلاح‌شده ارائه نشده و توسط دستیار اجرا نشده. هیچ smoke/clean جدیدی در این تغییر مستنداتی اجرا نشده است.
- **پذیرش:** اجرای ۱۶ ماژول بدون `--keepdb` و تأیید DB اختصاصی `test_portal_test`، `check`/migration checks و آزمون مرورگر UI-01…UI-07 با تأیید صریح کاربر هنوز **باز** است. A1.3a کاملاً accepted نیست و A1.3b آغاز نشده. UI مرکزی link در A1.3a وجود ندارد؛ backend-only است و نباید صفحه خیالی ادعا شود.
- **Scope:** فقط تغییر مستندات توسعه/پذیرش و ثبت وضعیت؛ هیچ مدل، migration، API، تغییر عملیاتی، seed/publish/queue/worker/Sepidar/merge/production write انجام نشده است. ARCHITECTURE و قرارداد runtime بدون تغییر.


### 2026-12-17 — مانع پذیرش UI و راهکار داده مصنوعی A1.3a
- بازخورد کاربر: `/workflow/scheduling/` خالی و مسیرهای دارای Policy ID قابل آزمون نبودند. آزمون عملی **BLOCKED** ثبت می‌شود، نه PASS. دیتابیس `portal_test` با `test_portal_test` مربوط به Django suite متفاوت است.
- راهکار مستند: ایجاد صرفاً Draft مصنوعی غیرفعال `qa-a13a-ui-20261217` در `portal_test` با ORM و guard قطعی محیط؛ شناسه واقعی در خروجی چاپ می‌شود و UI-01,02(Draft),03–05,07 قابل آزمایش می‌شوند؛ Published بدون fixture همچنان BLOCKED. کد تست و دیتابیس موجود دست‌نخورده، بدون seed خانواده عملیاتی یا publish/queue/refresh.
- کاربر درباره prompt حذف `test_portal_test` هنگام اجرای بدون `--keepdb` گزارش داد؛ فقط آن دیتابیس اختصاصی و پس از تأیید اتصال ایزوله قابل recreation است؛ Clean regression هنوز نتیجه اعلام‌شده ندارد.
- این تغییر فقط اصلاح اسناد و دستورالعمل پذیرش است؛ اجرای ORM در VM کاربر و نتیجه مرورگر هنوز **انجام نشده**؛ A1.3a همچنان Gate باز و A1.3b شروع نشده است.


### 2026-12-17 — نتیجه Clean Regression و مانع Schema پرتال آزمایشی
- گزارش کاربر: همان Regression بدون `--keepdb` **PASS** شد؛ اجرا توسط کاربر در Django test database `test_portal_test` و تعداد دقیق تست/skip در خروجی این پیام ارائه نشده است. PASS فنی نیازمند پذیرش عملی جداست.
- گزارش کاربر: Migration `workflow.0016_policy_calendar_link` در دیتابیس مرورگر `portal_test` هنوز اعمال نشده و صفحات ویرایش خطای دیتابیس می‌دهند. این نقص در DB پرتال است، نه شکست تأییدشده Migrationهای `test_portal_test`.
- روش رفع فقط در Ubuntu ایزوله کاربر: تأیید connection settings `ENGINE=django.db.backends.postgresql`, `NAME=portal_test`, `HOST=db`, `USER=portal_test`؛ بررسی `dc exec web python manage.py showmigrations workflow` و `dc exec web python manage.py migrate workflow 0016_policy_calendar_link --plan`؛ پس از تأیید برنامه مهاجرت، `dc exec web python manage.py migrate workflow 0016_policy_calendar_link`، سپس `showmigrations` و `check`. `--fake`، حذف حجم دیتابیس، `dc down -v` و اعمال در production ممنوع. اگر plan غیرمنتظره یا fail بود، بررسی و توقف.
- آزمون مرورگر UI-01…UI-07 تا اعمال واقعی Migration و تأمین Draft مصنوعی لازم هنوز **BLOCKED** است؛ هیچ پذیرش مرورگر یا اجرای Migration توسط دستیار ادعا نمی‌شود؛ A1.3b همچنان gate نشده است.


### 2026-12-17 — بسته اصلاحات رابط کاربری مدیریت سیاست زمان‌بندی (در انتظار پذیرش)
- درخواست کاربر: وسط‌چین کردن ستون‌های فهرست؛ select زمان IANA با offset UTC؛ راهنمای دائمی همه فیلدها/شناسه دستی تقویم؛ انتخاب تاریخ استثنا با تقویم شمسی و نگهداری Gregorian؛ توضیح تیک روز کاری/تعطیل؛ مرتب‌سازی استثناها با تاریخ واقعی؛ مثال‌های کاربردی برای elapsed/restart/overdue؛ سربرگ معنادار برای تمام پنج جدول جزئیات.
- مبنا: branch \`feature/workflow-scheduling-engine\`, HEAD \`2d19fa86a62d5fba4b775db5e9fdadca4a86dc18\`; backup \`backup/pre-scheduling-editor-ui-20261217-2d19fa86\` با SHA برابر تأیید شد.
- Scope: فقط \`editor_forms.py\`, \`editor_views.py\`, سه قالب index/detail/edit، فایل JS جدید \`assets/js/scheduling-jalali-picker.js\` و چهار تست جدید \`order/test_scheduling_portal.py\`؛ بدون تغییر model/schema/permission, engine, timestamp persistence, seed, publish, queue, Sepidar یا production.
- طراحی: IANA timezones با مقدار ثابت zone code؛ offset در زمان فعلی برای برچسب (ممکن است با DST عوض شود)؛ no free text. Code تقویم خودکار نشده و به کاربر گفته می‌شود الزامی/دستی/unique است. تاریخ شمسی افزونه سمت‌مرورگر با \`Intl.DateTimeFormat(...ca-persian)\`؛ مقدار POST همچنان date ISO Gregorian و کنترل سرور موجود؛ بدون dependency شبکه؛ fallback با input date. Is_working_day false معنای تعطیل دارد. ترتیب exception = date,pk. Headerهای جدا برای بخش‌ها، ستون overdue در مراحل، مثال‌های مطابق engine.
- آزمون/پذیرش: چهار تست تکمیلی UI اضافه شده؛ اجرای آزمون‌های جدید و مرورگر هنوز **انجام نشده**. [سناریوهای دقیق UI-R01…UI-R09](ACCEPTANCE_A1_3A_PORTAL.md)، ماتریس و OPERATIONS. clean Regression موفق قبلی مربوط به قبل از این تغییر است و PASS این بسته محسوب نمی‌شود.
- وضعیت Gate A1.3a و بسته UI: open؛ مستندات و پیاده‌سازی ثبت‌شده ولی بدون پذیرش کاربر؛ درخواست‌های بعدی کاربر خارج از این بسته نگه داشته شوند؛ A1.3b آغاز نشده است.


#### 2026-12-17 — بازبینی پایداری تست‌های UI
چهار تست جدید با cookie زبان `fa` مستقل از زبان پیش‌فرض سرور شدند؛ انتظار عنوان‌های فارسی در هر اجرای CI/PostgreSQL ثابت می‌ماند. الگوریتم `Intl` در Browser با اجرای آزمایش روی Chrome کاربر باید تأیید شود؛ مثال 2027-07-14 در Persian Calendar = 1406/04/23 بر اساس Intl پشتیبانی‌شده در Node آزمایش مفهومی شد، نه UI. هیچ Migration/Production/Operational write در این اصلاح انجام نشد.

### 2026-12-17 — اصلاح تراز سربرگ‌ها و راهنمای کاربرد مسیرها (پذیرش باز)
- بازخورد کاربر بعد از بسته UI: در `/workflow/scheduling/<ID>/` مقادیر ردیف‌ها وسط‌چین‌اند اما سربرگ‌ها همچنان وسط‌چین نیستند؛ مسیر فهرست `/workflow/scheduling/` نیز باید سربرگ و مقادیر هم‌تراز داشته باشد. علت ظاهری: استفاده از `text-center` روی `table` برای غلبه بر قواعد قالب Metronic روی `th` کافی نیست؛ اصلاح با CSS `thead > tr > th { text-align: center !important; }` فقط روی کلاس محدود `scheduling-policy-table` در دو قالب.
- توضیح «مسیرها» در خود صفحه جزئیات به فارسی و انگلیسی ثبت شد: مبدأ/مقصد، شرط، فعال بودن، اولویت مرتب‌سازی نه انتخاب قطعی، تفاوت `alternatives` و `parallel`، نمونه مفهومی حمل هوایی و عدم تغییر وضعیت واقعی سفارش. مطابق کد `configuration.validate_policy` مسیر فعال تعریف‌شده می‌تواند خروجی پیش‌فرض یک مبدأ را جایگزین کند؛ هشدار این رفتار در سند طراحی باقی است.
- فقط قالب‌های index/detail، CSS جدید و یک متد تست markup دو زبان به همراه مستندات تغییر می‌کنند؛ no schema/migration/seed/worker/queue/forecast/permissions/operational write. تست Django/مرورگر بعد از کامیت توسط دستیار اجرا نشده و پذیرش کاربر همچنان باز است. معیار اصلی بصری: computed `text-align:center` روی همه `th`های پنج جدول جزئیات و جدول فهرست با Chrome واقعی، در هر دو زبان و عرض موبایل/دسکتاپ؛ ردیف‌ها و دکمه‌ها حفظ شوند.

### 2026-12-19 — A1.3a user-confirmed; A1.3b pure coverage / acceptance pending
- کاربر موفقیت تست‌های آخر A1.3a را اعلام کرد و پس از درخواست تأیید Migration/عملکرد/ظاهر صریحاً تأیید کرد و درخواست پیاده‌سازی داد؛ Gate بر اساس این تأیید کلی عبور داده شد، نه بررسی مستقل تک‌تک سناریوها، raw logs/count/skip یا مشاهده Migration. سوابق pending بالاتر تاریخچه‌اند.
- مبنا `e9acba423416038dfb211422031dd79a1bcb10a9`، حساب mejomba، branch feature/workflow-scheduling-engine، پشتیبان `backup/pre-a1-3b-20261219-e9acba42` با SHA برابر independently verified.
- تغییر engine/configuration/scheduler: پروفایل ranges exact version؛ محاسبه coverage بر اساس روزهای محلی پیموده‌شده در عملیات هر component و warning ساختاری bounded؛ provisional فقط pure دارای date؛ no warning Legacy/none/zero/unused؛ بدون تغییر تاریخ‌ها، JSON/fingerprint قدیمی، مدل/guards/permissions. دو property read-only برای context scenario/route. تصمیم اجرایی: envelope با affected_days دقیق و امکان وجود روز کامل در میان؛ nominal/remaining future/restart یکبار گزارش، current elapsed جدا؛ index صفرمبنا.
- تست: ۱۵ pure جدید + ۲۴ قبلی = ۳۹ PASS Python 3.12.16 با unittest، صفر skip/fail؛ ۱۰۰۰ cross-check بازه با oracle روزانه و syntax PASS. دو test method جدید در ORM suite افزوده شدند؛ Django/PostgreSQL در دسترس نبود، هیچ Regression keepdb/clean، check/migration plan یا browser برای A1.3b اجرا نشده است.
- مستندات README/ARCHITECTURE/DEVELOPMENT/TEST_MATRIX/OPERATIONS/Review/module README و [ACCEPTANCE_A1_3B_PORTAL](ACCEPTANCE_A1_3B_PORTAL.md) همراه کد. No Migration/seed/publish/queue/worker/Sepidar/UI/history write/merge/production write. A1.3c (history version/provenance، propagation تا milestone/shipments/preview، سازگاری full history و pin interface) تنها پس از Gate فنی و عملی؛ A1.4 UI بعد از A1.3، A5 pin عملیاتی مستقل. پذیرش linked policy برای عملیات باز.

### 2026-12-19 — A1.3b تأیید و A1.3c propagation/history (پذیرش باز)
- کاربر ابتدا «تست ها با موفقیت انجام شدن. مرحله بعدی را انجام بده» و سپس در پاسخ به درخواست مستقل «تست های عملی صفحات پرتال تایید میکنم.» اعلام کرد. نتیجه A1.3b user-confirmed، لاگ و شواهد مستقل هر سناریو دریافت نشده.
- branch feature/workflow-scheduling-engine، account mejomba، HEAD `8da4c4265893fc6145941929597f2f2848b2b191`؛ backup `backup/pre-a1-3c-20261219-8da4c426` با همان SHA independently verified.
- تغییر configuration/coverage_values/scheduler/history، order adapters/stage/readiness/shipment milestones و diagnostics/preview: metadata schema 1 linked-only، history version 3/2، map دقیق و provenance snapshot کامل، warnings محاسباتی per-portion و step، restore typed first event از saved JSON، declared/actual و baseline و append-only حفظ. expected_calendar_versions preview assertion فقط (نه pin per-order؛ A5)، پیام در بخش موجود، بدون UI جدید. قرارداد و محدودیت‌ها در [Review](REVIEW_A1_3_ENGINE_INTEGRATION.md).
- ۸ pure جدید + ۴۵ قبلی = ۵۳ PASS روی Python 3.12.16، py_compile ۱۱ فایل PASS. چهار integration test نوشته‌شده؛ اجرای Django/PG/clean/keepdb/check/مرورگر توسط دستیار NOT RUN (Django در دسترس نبود). مستندات README/ARCHITECTURE/DEVELOPMENT/TEST_MATRIX/OPERATIONS/Review/module README و order history/milestones/UI/arrival و [ACCEPTANCE_A1_3C_PORTAL](ACCEPTANCE_A1_3C_PORTAL.md) هم‌زمان.
- هیچ Migration/seed/publish/queue/worker/refresh/backfill/Sepidar/production/merge اجرا نشد؛ fixtureها فقط تست ایزوله. A1.4 (UI مدیریت مرکزی) بعد از Gate فنی و عملی مستقل؛ A2–A5/B–G/14B/14C/release همچنان جدا.

### 2026-12-20 — A1.3c partial acceptance / order-list Quick Packing regression
- T08 PASS به گزارش کاربر؛ T09/T10 باز. لینک‌های پکینگ فروش/بازرگانی/MAC به مسیر موجود Quick Packing منتقل شدند؛ بدون تغییر مجوز، مدل، migration یا عملیات. پنج تست اختصاصی نوشته شده، بررسی استاتیک مسیر و syntax موفق؛ Django/PG و پذیرش لینک‌ها باز. [راهنما و وضعیت](../../order/ORDER_LIST_FIX.md). A1.4 متوقف.

### 2026-12-20 — تکمیل جزئی T09/T10
- T09 automated PASS کاربر، تاریخچه سفارش‌های آزمایشی صفر (browser BLOCKED)؛ T10 مطابق انتظار و لینک Quick Packing اصلاح‌شده به گزارش کاربر. raw log/عددمقایسه/جزئیات نقش دریافت نشده. رگرسیون کامل keepdb/clean و استثنای مرورگر T09 نیازمند تأیید مستقل؛ A1.4 متوقف. [نتایج پذیرش](ACCEPTANCE_A1_3C_PORTAL.md).


## Portal completion incremental gate (2026-12-22)

Phase 0 accepted; T09 browser exception explicitly granted. Phase 1A implements actual GIO entry from trade approval, not earlier, with capacity and independent Packing eligibility. Phase 1B/C (proposals, forecasting/future-date presentation and subsequent approved scope) remain separate acceptance increments. No live policy activation, integration execution, merge or production deployment authorized. See ACCEPTANCE_PORTAL_PHASE1A.md.

### 2026-12-22 — PH1A-FIX-01

- Local branch `feature/workflow-scheduling-engine` at `6e157818e2b782dc4dab0cb60a73b27e59ea0822` and parent `99f984cbbccae203461f59c479312c59222aa973`. The owner independently verified that `backup/pre-portal-completion-phase1-20261222-99f984cb` points to the exact parent SHA on GitHub.
- Owner ran the ten Phase 1A modules with `--keepdb` on PostgreSQL 19.0 using dedicated `test_portal_test`. Result was 171 tests in 23.220s, two failures and two errors. The preflight reported zero active test DB sessions and isolated integrations with automatic scheduling disabled.
- Patch scope is tests and docs. `order/test_gio_redesign.py` updates the authorized queryset, numeric and permission assertions. `order/test_consolidation.py` verifies rendered sibling panels, translations and permission while retaining the Packing assertion. `order/test_gio_planning.py` retains and extends the real HTTP integration test to cover scoped pagination. All four failing methods are identical in the parent and HEAD. The Phase 1A template inserts the bilingual planning explanation and the eligibility queryset uses the new registration flag. Parent runtime results are unknown.
- Architecture and operations contracts were reviewed and still apply. The test repair has no migration, seed, worker, backfill, external integration or operational data requirement.
- Assistant source, syntax and patch checks are separate from runtime results. Docker socket access was denied. Targeted, ten-module, clean PostgreSQL and browser runs after the correction are **NOT RUN**. See the [technical gate and manual P1A-T01–T08 checklist](ACCEPTANCE_PORTAL_PHASE1A.md). Phase 1A remains open and Phase 1B has not started.

### PH1A-FIX-02 — Direct Quick GIO rendering

- The owner applied PH1A-FIX-01 locally at `6e157818e2b782dc4dab0cb60a73b27e59ea0822` and reported 171 tests in 24.254s, zero failures and three errors. Each error was `KeyError: 'body'` in a subtest of the same full-page HTTP integration method. The pre-phase backup remains the owner-verified `99f984cbbccae203461f59c479312c59222aa973`.
- `order/views.py` initializes the Quick GIO full-page layout before rendering, following the scheduling editor and centre. This supplies the `body` scope required by the inherited sidebar. `order/test_consolidation.py` resets the theme registries before every direct GET and checks the rendered body marker. Both this test and the header test in `order/test_gio_redesign.py` restore prior shared theme state at cleanup. All existing locale, layout, authorization and header assertions remain.
- The Phase 1A acceptance document, scheduling README and test matrix record the owner evidence, current gate and the direct-URL browser check. Architecture and operations contracts still apply. The change requires no migration, seed, worker, queue, forecast, backfill or external integration action.
- Syntax and diff checks were performed. Docker socket access was denied before live DB verification. The four targeted methods, ten-module regression, clean database run, schema checks and browser acceptance are **NOT RUN** for this fix. Phase 1A remains open and Phase 1B has not started. [Commands and browser checks](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1A-FIX-03 — Quick GIO preview diagnostics and weight save

- Owner reports the PH1A-FIX-02 targeted tests, ten modules, clean database suite and manual T01–T09 passed. Django check had six warnings and zero errors, makemigrations found no changes and migrate --plan found no operations. Subsequent Sepidar preview and weight failures reopened the affected acceptance cases.
- `order/gio_sepidar.py` distinguishes the missing linked order, currency, original sales item and mapping conditions. The sales item remains the accounting input, including snapshot and payload. The failed fixture and any requested change to the accounting contract require owner evidence and approval. Group histories and retry/locking safeguards retain the existing contract.
- `order/gio_weight_views.py` asks the existing access manager for a queryset so scoped roles use the same object filter. `weight_panel.html` reads the literal form endpoint instead of the property shadowed by two named submit buttons. The Quick GIO template keeps the selected language available to the status handler. Feedback distinguishes invalid, forbidden, unavailable and locked cases. CSRF, transactions, locks and weight arithmetic are preserved.
- HTTP regressions were added in `order/test_gio_sepidar.py` and `order/test_gio_weight_db.py`. The module guide `order/GIO_WEIGHT.md` and the scheduling acceptance document, README and matrix record the change. There is no migration, seed, worker, backfill, external request or operational data requirement.
- The simulated-DOM/network JS check passed. Docker socket access was denied, so the six targeted modules, ten-module regression, clean run, live checks and real browser remain **NOT RUN** for this correction. The actual failed preview fixture and original browser response were not observed by the assistant. T10 and T11 remain open. [Commands and manual acceptance](ACCEPTANCE_PORTAL_PHASE1A.md).

### PH1A-FIX-04 — Required purchase group in Quick GIO fixture data

- On the existing feature branch with PH1A-FIX-03 applied, the owner reported 95 tests in 9.069s and `FAILED (errors=2)`. Both failures occurred during `Item.objects.bulk_create` because `extra_data_item.purchase_group_id` is required. Each affected test in `order/test_gio_weight_db.py` and `order/test_gio_sepidar.py` now creates a local synthetic purchase group and uses it for all fixture items, following `order/test_consolidation.py`.
- The owner identified missing currency on the reported GIO. Both items and mappings existed, with no persisted groups or legacy registration. The owner later reported the preview and manual weight problems resolved. The original accounting item contract, five preview scenarios and weight/permission/CSRF checks remain intact. There is no product, migration, seed, worker or test-isolation change.
- Syntax and diff checks passed. Docker access was denied. The two targeted methods, six focused modules, ten-module regression and clean DB verification are **NOT RUN** for this fix. The acceptance document, README and matrix now record the owner's evidence and the remaining technical gate. Phase 1A stays open and Phase 1B has not started. [Commands and portal checklist](ACCEPTANCE_PORTAL_PHASE1A.md).

### 2026-12-23 — PH1A-CLOSE-01

- The owner explicitly accepted Phase 1A and approved entry to Phase 1B. The six focused and ten Phase 1A modules passed with `--keepdb` and on a clean PostgreSQL test DB per owner. The owner reported T01–T09 PASS, Sepidar preview and manual weight resolved, and manual zero and automatic reset PASS. Final run counts, durations and raw evidence were not provided. Earlier Django results were six warnings, zero errors, no migration changes and no pending migrations. No fresh Django checks were executed at closure.
- GIO 18 lacked linked order currency. The mappings existed and there were no persisted groups or legacy registration. The original sales item remains the accounting reference. Accepted baseline is the local Phase 1A worktree at `6e157818e2b782dc4dab0cb60a73b27e59ea0822` with pre-phase owner-verified backup `99f984cbbccae203461f59c479312c59222aa973`. [Closure and historical failures](ACCEPTANCE_PORTAL_PHASE1A.md).

### 2026-12-23 — PH1B-DESIGN-01

- Audited Quick and legacy Packing writers, allocation and scheduling history, workflow permissions, warehouse and Sepidar, and report consumers. A separate proposal table keeps the actual Packing row contract and its triggers intact. Confirmation and transition guards must cover the writers identified by the audit.
- Design, test plan and draft portal cards are ready for owner review. Decisions D1–D6 and architecture approval are pending. Design-only increment with no product, migration, seed, worker, policy or integration execution. [Design and affected-file inventory](DESIGN_PORTAL_PHASE1B.md).

### 2026-12-23 — PH1A-CHECKPOINT-01 / PH1B architecture approval

- The owner explicitly approved the independent `PackingProposal` model and D1–D6, and authorized one local commit of the accepted Phase 1A worktree and approved Phase 1B design plus a matching local backup branch; no push or branch switch. [Approved design](DESIGN_PORTAL_PHASE1B.md).
- Codex reported `Read-only file system` creating `.git/index.lock` during `git add --dry-run`. At the reported stop, HEAD remained `6e157818e2b782dc4dab0cb60a73b27e59ea0822`, the index had no staged changes and no commit or backup ref had been created. The assistant independently checked HEAD, branch, empty staged diff and `git diff --check` before documenting the approval. No new product, migration, database, integration or browser checks were performed. Phase 1B implementation is blocked until the owner creates and verifies the local checkpoint and matching backup.

### 2026-12-23 — PH1B-IMPLEMENT-01

- The owner completed PH1A-CHECKPOINT-01. Read-only Git verification found HEAD and `backup/pre-portal-completion-phase1b-20261223-aeb74313` at `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`, on `feature/workflow-scheduling-engine`, with exactly 17 intended checkpoint files. This supersedes the earlier checkpoint stop.
- Local changes implement the independent proposal table, draft-only CRUD and confirmation, separate search and Quick Packing panel, stable closed results, shared parent/Order locks, and Quick/legacy/admin/generic guards. `0149_packing_proposal` is additive. Seed, worker, policy and historical backfill are unnecessary. Existing actual-row consumers and the `0147` triggers keep their contracts.
- Source review, syntax checks and the 14 independent pure GIO-weight/business-rule tests ran locally. Docker socket access was denied during `dc ps`. Django and PostgreSQL tests, schema checks and browser B01–B04 are **NOT RUN** by Codex. Phase 1A stays accepted on owner evidence. PostgreSQL and separate owner portal results remain prerequisites for Phase 1B acceptance and further work. [Commands, observed status and manual cases](ACCEPTANCE_PORTAL_PHASE1B.md).

### PH1B-FIX-01 — Test fixtures and QA dataset

- On the Phase 1B worktree over `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`, the owner reported PostgreSQL `Ran 22 tests in 49.987s. FAILED (failures=1, errors=1).` The isolation fixture used SKUs exceeding the existing 10-character field, and a CSS selector matched the role test's substring assertion.
- The isolation test uses the requested shorter SKUs. The role test checks the actual add element, the row action controls, the permission context and the minimal changer view. Existing assertions and application permissions are preserved. The manual fixture uses distinct short SKUs with descriptive order titles and part numbers and retains collision checks. This increment changes tests and docs. No schema, migration, worker or integration changes.
- در این اجرای تاریخی، Docker به Codex اجازهٔ اجرای مجدد نداد. مالک در ادامه اجرای موفق را گزارش کرد. B01–B04 با راهنمای UX-01 جایگزین شدند. [فرمان‌ها و پذیرش جاری](ACCEPTANCE_PORTAL_PHASE1B.md)

### PH1B-UX-01 — تجربهٔ یکپارچهٔ Quick Packing

- مالک موفقیت آزمون‌ها پس از PH1B-FIX-01 را گزارش کرد. شمارش دقیق و clean/reuse در گزارش نبود. ظاهر جست‌وجو و پنل جداگانه رد شد و طراحی UI آن جای خود را به جدول، ردیف‌ها و Save مشترک داد.
- مدل مستقل و D1–D6 مصوب مبنا هستند. قرارداد دسته‌ای زیر قفل والد، پیشنهاد و سفارش اجرا می‌شود. JSON پیشنهاد با ورودی فرم واقعی مخلوط نمی‌شود. migration و عملیات محیط تازه لازم نیست.
- گیت فنی روی PostgreSQL 19.0 با ۵۶۹ اجرای keepdb و ۶۳۰ اجرای گیت clean شامل ۶۱ تکمیلی گذشت. پذیرش U01–U06 مرورگر گزارش نشده و فاز ۱B باز است. [آزمون و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md) · [نقطهٔ ادامه](ACTIVE_TASK.md)

### 2026-12-23 — PH1B-UX-02

- مشاهدهٔ صریح مالک: پیشنهاد تأییدشده به‌عنوان ردیف اصلی صحیح و مورد تأیید است؛ نمایش ردها در انتها نیازمند آکاردیون و پنج اصلاح نمایشی در گزارش مالک است. این تأیید محدود به همان رفتار است، نه PASS همهٔ U01–U06 یا فاز ۱B.
- تغییرها: views و read service برای metadata/scoped audit؛ partialهای proposal و audit، قالب Quick و JS برای آکاردیون، total و numeric display؛ شش فرهنگ، تست‌های HTTP/translation و Node. Save و مدل‌ها دست‌نخورده، migration/seed/worker/ERP ندارد.
- HEAD و backup مطابق checkpoint؛ Git بدون commit/push/reset. Node ۲ PASS و pure Python ۱۴ PASS؛ syntax/JSON/diff PASS؛ Docker socket denied و Django/clean DB/asset زنده و مرورگر NOT RUN. گام بعد preflight و اجرای گیت فنی، سپس پذیرش مالک U01–U10. فاز ۱B باز؛ ۱C آغاز نشده. [سند پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02).

### PH1B-UX-02-FIX-01

گزارش مالک از شکست Add با ۱۹ اجرای خودکار و ۲ error ثبت شد. بازبینی مستقل هر دو خطا را بازتولید کرد. علت، وابستگی pk JSON به ستون حذف‌شده بود. قرارداد صریح به JSON اضافه شد. ۴۴ هدفمند، ۵۷۱ اجرای keepdb، ۶۳۲ اجرای clean و smoke واقعی Chrome گذشتند. هنگام تحویل اولیه پذیرش مالک باز بود. در تحویل UX-03 مالک برای U01–U10 نسخهٔ FIX-01 صریحاً PASS گزارش کرد. [فرمان‌ها و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)

### PH1B-UX-03 — پذیرش نسخهٔ قبلی و توقف پیش از پیاده‌سازی

- روی شاخهٔ مصوب، HEAD و backup هر دو `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و index خالی بودند. مالک U01–U10 نسخهٔ FIX-01 را پذیرفت. [ثبت جداگانهٔ پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-02-fix-01)
- درخواست جدید شامل ویرایش مستقیم پیشنهاد pending، قالب‌بندی زندهٔ عدد و کامنت مستقل برای سند، ردیف واقعی و پیشنهاد است. بررسی کد و migration نشان داد دامنهٔ `Comments.object_id` برای شناسه‌های ۶۴ بیتی کافی نیست. تصمیم مالک دربارهٔ معماری ذخیره‌سازی باز است. [طرح و مسدودکننده](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-03)
- مالک خطای `dueDate.flatpickr` را تا زمان اثبات اثر عملکردی به تعویق انداخت. این ثبت مستنداتی است. کد، migration، seed، worker، داده و ادغام تغییری ندارند. آزمون فنی و مرورگر UX-03 اجرا نشده‌اند. Phase 1B باز است و Phase 1C آغاز نشده است.

#### ادامهٔ مصوب PH1B-UX-03

- با تأیید مالک، یک مدل و migration اختصاصی order برای سه هدف ۶۴ بیتی اضافه شد. کامنت‌های قدیمی دقیق و ساده در همان محل قدیمی باقی می‌مانند و مودال scoped آن‌ها را می‌خواند. در QA ایزوله برای سه نوع، هیچ رکورد قدیمی یافت نشد.
- تغییرهای UI شامل ویرایش مستقیم پیشنهاد، نوار عددی در حال تایپ با payload native و مودال Bootstrap با شمارش مستقل است. تست‌های JavaScript، Django/HTTP، migration و Chrome مصنوعی افزوده شدند. نتیجه‌های واقعی در سند پذیرش جدا از کار مالک ثبت می‌شوند. فاز ۱B باز و Phase 1C شروع‌نشده است.

گیت فنی UX-03 تکمیل شد. ۵۸۰ اجرای keepdb و ۶۴۱ اجرای clean، پنج تست Node و سناریوهای Chrome انگلیسی/فارسی گذشتند. استقرار انجام نشده است. QA پایدار migration 0150 را در plan دارد و پذیرش مالک U11–U16 باز است. [چک‌لیست و شواهد مستقل](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-03-manual-acceptance--u11u16)

### 2026-12-24 — PH1B-UX-04

- مبنا `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و backup همسان، worktree محلی. U11–U16 و اعمال 0150 طبق گزارش مالک برای UX-03 ثبت شد. U01–U10 در نسخهٔ FIX-01 پذیرفته شده‌اند.
- `order/packing_proposal_views.py` و `order/static/order/js/packing_proposals.js` ماندهٔ معتبر جدول را به ردیف تازه و ذخیره‌شده می‌رسانند. `order/templates/order/packing/` در `proposal_row.html`، `comment_button.html` و `quick_packing_create.html` چیدمان و تم قابل تشخیص را در دو جهت پیاده می‌کند. فایل‌های `assets/lang/{gr,it,ru,sp}.json` کلید موجود فارسی و انگلیسی را تکمیل می‌کنند. قواعد D1–D6، scope و Save برقرارند.
- `order/test_packing_proposals.py`، `order/test_packing_comments.py`، `order/test_quick_packing_i18n.py` و دو harness `order/tests_js/packing_ux03_{live.py,browser.mjs}` برای مانده، مجوز و نمایش اصلاح شدند. بررسی ایستا انجام شد. گیت فنی و مرورگر **NOT RUN — OWNER EXECUTION REQUIRED**. [ماتریس](TEST_MATRIX.md#ph1b-ux-04) · [پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04)
- پیوست به دلیل ناسازگاری شناسه و دسترسی فایل عمومی نیازمند تصمیم جداگانه است. در این تغییر هیچ migration، seed، worker، backfill یا API خارجی وجود ندارد. خطر باقی‌مانده، چیدمان واقعی در عرض محدود و تازگی static است. U17–U18 باز، U19–U20 مسدود، flatpickr معوق. فاز ۱B باز و فاز ۱C شروع نشده است.

#### ادامهٔ PH1B-UX-04 — پیوست کامنت

تصمیم نهایی مالک جایگزین توقف تاریخی بالا شد. BinaryField رد و محدودیت ۳۲ بیت و URL مستقیم media پذیرفته شد. `order/packing_attachments.py` و `order/packing_comments.py` برای فایل‌های `files.File` با مالکیت دقیق کامنت، کنترل ورودی، تاریخچهٔ گروهی، تراکنش و پاک‌سازی اضافه/اصلاح شدند. `order/signals.py` حذف فیزیکی را پوشش می‌دهد. `files/permissions.py`، `files/views.py`، `core/views.py`، `core/allocation_access.py` و `api/views.py` از نوع اختصاصی در مسیرهای عمومی محافظت می‌کنند. `order/templates/order/packing/comment_modal.html`، `quick_packing_create.html`، `order/static/order/js/packing_comments.js` و `assets/lang/{en,fa}.json` برای انتخاب، نمایش و پیام‌های دو زبان اصلاح شدند.

آزمون جدید `order/test_packing_attachments.py`، تغییر `order/test_packing_comments.py` و `order/test_quick_packing_i18n.py` و harness مرورگر و LiveServer با media موقت نوشته شدند. سقف‌ها ۵ فایل، ۵ MiB تک‌فایل و ۱۰ MiB مجموع‌اند. جزئیات قالب‌ها و محدودیت‌ها در [طرح](DESIGN_PORTAL_PHASE1B.md#ph1b-ux-04) آمده است. بدون تغییر schema، migration، dependency، Docker، seed، worker یا API خارجی. انتشار فقط بدون build و پس از بررسی production. بررسی ایستا انجام شد. گیت فنی و U17–U20 **NOT RUN — OWNER EXECUTION REQUIRED**. [دستور و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04) · [عملیات](OPERATIONS.md#ph1b-ux-04) · [ماتریس](TEST_MATRIX.md#ph1b-ux-04)

### PH1B-UX-04-FIX-01

در مبنای `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7` و backup همسان، مالک نتیجهٔ شکست ۳ مورد از ۱۲۷ اجرای keepdb در ۱۵٫۳۴۹ ثانیه را گزارش کرد. ۱۲۴ PASS، Node اجرا نشده. اصلاح `files/views.py` برای ۴۰۴ واقعی حذف محافظت‌شده و `order/packing_attachments.py` و `order/packing_comments.py` برای اعتبارسنجی نام پیش از حذف کنترل Unicode انجام شد. `order/test_packing_attachments.py` آزمون‌های مسیر عمومی، مالکیت، CSRF، نام و جداسازی موارد نامعتبر را تقویت کرد. خطر باقیمانده، سازگاری ابزار داخلی Django و فضای موقت هم‌زمان است.

بدون migration، seed، worker، build یا تغییر API بیرونی. [ماتریس](TEST_MATRIX.md#ph1b-ux-04-fix-01) و [فرمان‌های مالک](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-04-fix-01) به‌روز شدند. فقط بررسی ایستا. **NOT RUN — OWNER EXECUTION REQUIRED**. گیت و U17–U20 بازند. پس از گزارش و دستور بعدی ادامه یابد.

### PH1B-UX-05

مالک UX-04-FIX-01 را با ۱۲۷/۱۲۷ Django در ۱۸٫۵۵۰ ثانیه و پنج Node، شش هشدار و بدون migration معوق تأیید کرد. tracebackهای مصنوعی storage و DB مطابق انتظار بودند. U17–U20 PASS گزارش شدند. وضعیت NOT RUN پیشین تاریخی است.

- مبنا و backup همسان با `aeb74313b7a00c759c6aeeef9a54f8af4ac3a6c7`. `order/models.py` خواندن گروهی دسترسی و اشتراک rule مرحله را فراهم می‌کند. `order/packing_proposal_views.py` و `order/views.py` مجموع Decimal و فهرست محدود به scope را برای انتخابگر و بازخوانی گروهی فراهم می‌کنند.
- `proposal_row.html`، `quick_packing_create.html`، `packing_proposals.js` و شش locale در `assets/lang` برای شناسهٔ فشرده، نمایش جزئیات و ترجمه به‌روز شدند. محدودیت‌های مصوب پیوست و استقلال عملیاتی برقرارند.
- چهار آزمون `order/test_packing_proposals.py` و تغییر تست query و `order/test_quick_packing_i18n.py` و دو harness مرورگر و LiveServer ثبت شدند. فقط بررسی ایستا. **NOT RUN — OWNER EXECUTION REQUIRED**. خطر باقیمانده، تطبیق عملی مجوز و چیدمان با دادهٔ واقعی و mount production است. بدون migration، seed، worker، build یا عملیات بیرونی. [ماتریس](TEST_MATRIX.md#ph1b-ux-05) · [گیت نهایی و پذیرش](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05)

### تحویل گیت نهایی Phase 1B — سابقهٔ پیش از تکمیل گروه‌ها

وضعیت NOT RUN بالا مربوط به زمان پیاده‌سازی است. مالک U21 و U22 را PASS گزارش کرد. U01–U22 در نسخه‌های مربوط پذیرفته شده‌اند. اولین گروه keepdb روی `test_portal_test` با Django 73/73 PASS در 20.470 s و Node 5/5 PASS در 10.580488 ms طبق گزارش مالک تکمیل شد. failure، error و skip صفر بودند. در تحویل حاضر فقط مستندات تغییر کردند. [وضعیت ادامه](ACTIVE_TASK.md#ph1b-final-verification) · [گیت باقی‌مانده](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-ux-05) · [شکاف پوشش فایل عمومی](TEST_MATRIX.md#ph1b-ux-05). فاز ۱B تا بررسی شواهد، تکمیل مستندات و مجوز صریح مالک برای commit و checkpoint باز است.

### PH1B-CLOSEOUT-01

- پس از تحویل UX-05، `files/test_generic_file_regression.py` مسیرهای عادی فایل در پرداخت، Select2، API، Excel و حذف را با تداخل شناسه پوشش داد. FIX-01 ساخت fixture پرداخت و انتظار URL نسبی را اصلاح کرد. FIX-02 در `order/tests_js/packing_ux03_browser.mjs` ارسال Enter برای summary را اصلاح کرد. شکست‌های اولیه در [ماتریس](TEST_MATRIX.md#ph1b-final-qa-01) محفوظ‌اند.
- مالک U01–U22، Django 73/73 در 20.470 s، Node 5/5، هفت گروه keepdb و هشت گروه clean و Chrome انگلیسی ۱۴۴۰ و فارسی ۳۷۵ را PASS گزارش کرد. مالک پایان مستقل LiveServer را با خروجی `OK` تأیید کرد. این PASS جایگزین وضعیت انتظار قبلی است. همهٔ گیت‌های فنی و دستی تکمیل شدند. flatpickr طبق تصمیم مالک معوق است. [شواهد](ACCEPTANCE_PORTAL_PHASE1B.md#ph1b-closeout-01)
- این تحویل فقط مستندات، بازبینی ایستا، [فهرست Git](ACTIVE_TASK.md#ph1b-closeout-01) و [طرح انتشار بدون build](OPERATIONS.md#ph1b-closeout-01) است. ثبت پذیرش Phase 1B تکمیل شد. مجوز یک commit محلی در PH1B-GIT-CHECKPOINT-01 ثبت شد. هیچ اجرای دیگری برای پذیرش لازم نیست. زیرساخت production هنوز تأیید نشده است.

### PH1B-GIT-CHECKPOINT-01

**Phase 1B — CLOSED / OWNER ACCEPTED.** مالک بستن رسمی و یک commit محلی با [فهرست ۶۱ فایل](ACTIVE_TASK.md#ph1b-closeout-01) را تأیید کرد. همهٔ گیت‌های فنی و پذیرش عملی PASS هستند. بررسی این تحویل ایستا است و آزمونی تکرار نشده است. انتشار production انجام نشده است. سازگاری بدون build فقط در سطح مخزن تأیید شده و زیرساخت production بررسی نشده است. مجوز به push، merge، تغییر شاخه، انتشار یا شروع ۱C تسری ندارد.

### Phase 1C — شروع نشده

طبق Portal completion incremental gate، موضوع بعدی پیش‌بینی و نمایش تاریخ‌های آینده است. اقرار به آمادگی واقعی از دادهٔ عملیاتی و مرحلهٔ جاری می‌آید. ثبت GIO در ۱A از آمادگی فیزیکی Packing جداست و پیشنهادهای ۱B رزرو ایجاد نمی‌کنند. دامنهٔ تکمیلی فقط با تصویب مالک تعیین می‌شود. در این نقشه برای ۱C صفحه، الگوریتم، منبع تاریخ، رفتار دادهٔ نامعلوم یا تغییر schema مصوب نشده است. [تحویل برای نشست بعد](ACTIVE_TASK.md#phase-1c-handover)

### PH1C-RELEASE-01 — باز

مالک از فاز ۱C فقط پیش‌بینی در انتخابگر unified و فیلتر شروع حمل را برای این تحویل انتخاب کرد. این تصمیم جایگزین وضعیت قبلی «شروع نشده» است. ستون برای برنامه‌ریزی به دادهٔ ذخیره‌شده و ظرفیت جاری متکی است. `order/packing_picker_forecast.py`، `order/views.py`، `order/templates/order/packing/quick_packing_create.html`، `assets/lang/{en,fa}.json` و `order/test_packing_proposals.py` تغییر کردند. مدل، migration، dependency، seed، worker، build و backfill جدیدی لازم نیست. سرپرست منبع فیلتر را `estimated_shipping_start_date` تعیین کرد. پیاده‌سازی فیلتر و پوشش مرورگر در `order/tests_js/packing_ux03_live.py` و `order/tests_js/packing_ux03_browser.mjs` تکمیل شد. فیلتر از تاریخ ذخیره‌نشده و هدف جزئی یا کامل استفاده می‌کند و پیش‌بینی مشروط به GIO انتخاب جداگانه دارد. توسعهٔ GIO، مرکز، داشبورد و پیش‌بینی مرحلهٔ فروش در این تحویل خارج از دامنه‌اند.

پذیرش نهایی ۱B و انتشار checkpoint روی GitHub تأیید شده‌اند. بازبینی ۱C فقط ایستا است. **NOT RUN — OWNER EXECUTION REQUIRED**. [تحویل](ACTIVE_TASK.md#ph1c-release-01) · [گیت](ACCEPTANCE_PORTAL_PHASE1C.md) · [ارزیابی ادغام](OPERATIONS.md#ph1c-release-01)

### PH1C-RELEASE-01-FIX-01

مالک پس از preflight موفق، توقف import در KeepDB را گزارش کرد. **BLOCKED — IMPORT-TIME SYNTAX ERROR — ZERO TESTS EXECUTED**. در `readiness_rows` تکرار keyword در یک فراخوانی مانع import بود. دو شرط مستقل `as_of__gte` در filterهای متوالی با AND حفظ شدند. هر دو `OuterRef` به سفارش بیرونی و گردش‌کار جاری آن برمی‌گردند. مقایسه با NULL تاریخ را واجد شرایط نمی‌کند. گیت ۴۰ تستی در هر دو حالت **NOT RUN — OWNER EXECUTION REQUIRED**. [ماتریس](TEST_MATRIX.md#ph1c-release-01-fix-01)

### PH1C-RELEASE-01-FIX-02

مالک اجرای KeepDB بعد از اصلاح import را با ۳۹/۴۰ PASS در 16.554 s، یک failure و صفر error گزارش کرد. خطای fixture در `order/test_packing_proposals.py` با ارسال `mode=unified` همراه داده‌های GET رفع شد. کنترل دسترسی و اعتبارسنجی runtime همان قرارداد قبلی را دارند. کامپایل ایستا انجام شد. تک‌متد و دو اجرای کامل **NOT RUN — OWNER EXECUTION REQUIRED**. [ماتریس](TEST_MATRIX.md#ph1c-release-01-fix-02)

### PH1C-RELEASE-CLOSEOUT-01

مالک PH1C-RELEASE-01 را پذیرفت. دامنهٔ ثابت فقط ستون آمادگی و فیلتر تاریخ پیش‌بینی شروع حمل در انتخابگر unified است. تک‌متد ۱/۱، KeepDB ۴۰/۴۰ و Clean ۴۰/۴۰، Chrome دو زبان، LiveServer و C01–C05 طبق گزارش مالک PASS هستند. دو نقص اولیه در سابقه حفظ شدند. flatpickr معوق است. این مرحله مستندات checkpoint و برنامهٔ ادغام را تکمیل می‌کند. [شواهد](ACCEPTANCE_PORTAL_PHASE1C.md#ph1c-release-closeout-01) · [فهرست](ACTIVE_TASK.md#ph1c-release-closeout-01)

**دامنهٔ معوق Phase 1C** — پیش‌بینی ورود به ثبت GIO از مراحل فروش، بازطراحی Quick GIO، توسعهٔ مرکز و داشبورد، تغییر نمایش فهرست و timeline سفارش و قابلیت‌های پیش‌بینی تکمیلی نیازمند تصمیم و مجوز جداگانه‌اند. این موارد شرط ادغام نسخهٔ پذیرفته‌شده نیستند. [ادغام در `mejomba_dev`](INTEGRATION_PORTAL_PHASE1C.md)

### PH1C-GIT-CHECKPOINT-01

مالک بسته شدن PH1C-RELEASE-01، تثبیت دامنه و یک commit محلی با [فهرست ۱۹ فایل](ACTIVE_TASK.md#ph1c-git-checkpoint-01) را تأیید کرد. شواهد مالک و وضعیت معوق قابلیت‌های دیگر ۱C طبق بخش پیشین است. ادغام به `mejomba_dev` و استقرار production انجام نشده‌اند. آزمون‌های نسخهٔ ادغام‌شده **NOT RUN — OWNER EXECUTION REQUIRED** هستند.

## INT-MEJOMBA-01-FIX-01 | 2026-12-24

The isolated rehearsal resolved seven paths and 13 conflict blocks. The owner authorized corrections to payment visibility, Quick GIO preview and object access, and full exports. The previous staged tree was `1db2da13250ce1acde182fcd15d30fba046fe5b5`. The corrections are staged in the isolated clone. No schema, seed, worker, dependency, production or release action is part of the correction. Pending supervisor review, separate technical and manual gates and final owner scope approval. **NOT RUN — OWNER EXECUTION REQUIRED**. [Integration review](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-01)

## INT-MEJOMBA-01-FIX-02 | 2026-12-24

The isolated correction starts at `d590be195f536b1ec4fd5709c73c6ad18c8bff48`. Print lookup guards in `factor/models.py`, `factor/views.py` and `micmod_base/views.py` close the direct and delegated access gap. Tests in `factor/test_modern_print.py` and both `test_legal_profile_print.py` modules cover the protected workflow. Private `owner.sh`, `suite_result.py`, `ready.py`, `fixtures.py` and `performance.py` handle fresh suites, browser readiness, synthetic acceptance and measurement. The integration evidence preserves the previous patch and script. No migration, automatic seed, worker, dependency or build was added. Static review covers the staged patch, syntax, routes, test labels and graph. Supervisor review precedes execution. **NOT RUN — OWNER EXECUTION REQUIRED.** [Owner sequence, recovery and portal checklist](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-02) · [Print contract and acceptance](../../factor/PRINT_ACCESS.md)

## INT-MEJOMBA-01-FIX-03 | 2026-12-24

The owner reported exit 1 after `dc ps` on the FIX-02 tree. The private runner filters empty mount rows and shares the post-provisioning path with `resume-baseline`. The isolated documentation update includes the runbook, status, operations, matrix and this log. Private `owner.sh`, `fixtures.py` and `performance.py` pin the revised tree. Static review covers Bash syntax, embedded Python and helpers, exact mount comparisons and staged scope. Runtime checks and portal acceptance remain pending. [Baseline recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-03) awaits supervisor review.

## INT-MEJOMBA-01-FIX-04 | 2026-12-24

The owner reported FIX-03 passing isolation, PostgreSQL target, pip, qrcode 7.3.1 SVG and Django check with six warnings. The baseline stopped at migration drift before writes. The target and pre-correction graph share four field differences. Added micmod_base 0111, order 0151 and transportation 0017, plus `order/test_inherited_migration_drift.py`. The private runner and `migration_gate.py` validate the historical exception and ten-migration plan. Static dependency and field checks passed. Runtime and manual acceptance remain pending. [Inherited drift and owner procedure](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-04)

## INT-MEJOMBA-01-FIX-05 | 2026-12-24

The owner reported the approved four operations and a false mismatch on the bound name of `Quotation.can_observe`. Private `migration_gate.py` validates the name separately. Private `owner.sh` isolates each SQL stream from startup messages. Only documentation changed in the staged tree. Static synthetic checks passed. Runtime and manual acceptance remain pending. [QA gate corrections](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-05)

## INT-MEJOMBA-01-FIX-06 | 2026-12-24

The owner passed baseline, upgrade and clean on FIX-05. The combined suite ran 666 tests in 312.631 seconds with 18 failures, 10 errors and zero skips. FIX-06 corrects seven test files, the private fixture, suite parser and recovery runner. The accepted database artifacts stay with the old tree. Static review only. The corrected tree awaits supervisor review and owner execution. [Regression recovery](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-06)

## INT-MEJOMBA-01-FIX-07 | 2026-12-24

The supervisor found that recovery would reject its own helpers. The private runner now distinguishes the four source files from later evidence. The recovery helper checks both successive patches and the cumulative delta. Only scheduling documentation changed in the staged tree. Static inventory verification passed. Owner recovery remains pending. [Recovery guard](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-07)

## INT-MEJOMBA-01-FIX-13 | 2026-12-25

The owner resolved fixture rollback, connection lifecycle, catalog quoting, picker expectations and multipart field loss through FIX-08 to FIX-13. The supervisor accepted the technical evidence on `6ca3f489ccdd9a05bb73e4406145c80c9e0aefc3`. The owner deferred [PERF-ORDER-EXPORT-01](../../order/ORDER_LIST_FIX.md#perf-order-export-01) outside this integration. The owner accepted the demonstrated behavior, authorized proceeding toward mejomba_dev and deferred remaining manual checks to the [post-merge private system](INT-MEJOMBA-01-PORTAL.md). The documentation-only checkpoint precedes final supervisor review and publication. PORTAL-FIX-01 corrected the report process probe. Its retry and current login verification are NOT RUN. The qrcode pin discrepancy remains separate maintenance. Integration to mejomba_dev, main and production require distinct decisions. [Integration evidence](INTEGRATION_PORTAL_PHASE1C.md#int-mejomba-01-fix-13)

## PROD-FORECAST-READY-02 | 2026-12-25

The owner accepted the integrated version for continued development. The supervisor verified the preserved rehearsal evidence and authorized only the aggregate Order audit. The isolated checkout starts at `57bf4c0033125acf43e09eb1e17848b89cf37415`, tree `1126c4f60376e978488b274024156dbaba8a88d6`. Added the opt-in flag in `order/management/commands/audit_workflow_scheduling.py`, evidence classification in `order/forecast_coverage.py` and 11 targeted cases in `order/test_forecast_coverage.py`. The [phase record](PROD-FORECAST-READY-02.md) defines the count contracts, scaling limits, operator access and acceptance. No migrations, seeds, new dependencies, worker changes or activation.

Static compilation and direct-call checks completed. Owner database, portal and operational checks remain open. Next decision follows supervisor review and the owner technical and manual gates. Preserve the private backup acceptance and unresolved cases as pending or deferred. A1.4, A2, A3, A4, A5, additional Phase 1C UI, 14B, 14C, PERF-ORDER-EXPORT-01, flatpickr, qrcode pin maintenance and historical backfill stay deferred. The approved integration route remains feature → mejomba_dev → main under separate owner decisions.

### PROD-FORECAST-READY-02 owner test setup | 2026-12-25

Added [tools/run_forecast_coverage_qa.py](../../tools/run_forecast_coverage_qa.py) after the owner confirmed the existing QA web mount points at the original checkout. The [owner gate](PROD-FORECAST-READY-02.md#owner-technical-gate) uses a new private project and existing local images. No application, test, migration, seed, dependency, worker or Production configuration changed. The runner is host-side only. Static compilation, source hashes, offline configuration and synthetic summary parsing were checked. Docker, Django and database results remain open. Next action is supervisor review and owner execution, followed by separate private portal acceptance.

## PROD-FORECAST-READY-03 | 2026-12-25

The owner supplied successful READY-02 results for PostgreSQL 19, 11/11 in each database mode. Preserved all accepted source hashes and rehearsal evidence. Added `tools/run_forecast_restore.py`, `tools/forecast_restore_inventory.py` and the [private restore runbook](PROD-FORECAST-READY-03.md) to prepare owner-only recovery and aggregate inspection. No application, test, migration, seed, worker or dependency changes. Static checks completed. The earlier estimate and preliminary approval requirements are superseded. The supervisor approved the single owner command with automatic checks and a 6 GiB free-space stop. Restore, migration, coverage and portal results remain open. No deferred scope or integration decision has changed.

The owner’s preflight stopped on external objects. Revised the host runner and inventory helper to substitute a disabled local postgres_fdw server, omit remote mappings and restrict foreign access. Offline checks on the two saved preflight catalogs retained 192 local data entries, one foreign table and its 26 column mappings. The check now distinguishes local policy publication text from PostgreSQL replication objects. The revised restore and audits await owner execution.

The owner’s PostgreSQL 19 bootstrap failed before restoration. Updated the inventory helper to read `datcollate` and `datctype` from `pg_database`. The host runner preserves the prior evidence and checks rollback and emptiness before retrying the named lab. A failed probe stops only that project and starts a fresh one. Offline compilation and simulated recovery paths passed. Runtime recovery remained pending at that checkpoint.

The owner subsequently completed the TAR restore in 57.704 seconds with exit zero and no abort. The foreign guard stopped on a concurrent session. Added a resume path for the recorded lab and a bounded session wait with sanitized diagnostics. Offline checks confirmed that resume skips restore and handles both migration-plan outcomes. The owner reports a gzip-compressed Custom alternative with the same TOC inventory. The live guard, plan and coverage remained pending at that checkpoint.

The owner subsequently passed the foreign guard. Saved evidence shows 874 history rows, ten historical names absent from the graph and two duplicate Beat rows. The runner now captures the original assertion and verifies the physical schema, exact plan, unchanged history prefix and new tables before both audits. Offline checks matched the saved evidence and simulated the authorized path and rejection cases. The live migration and audit results were pending at that checkpoint.

## PROD-FORECAST-READY-04 | 2026-12-25

The owner completed the ten private migrations with exit zero. The two audits reported missing policies and matching protected inventories. Added the [pilot procedure](PROD-FORECAST-READY-04.md) and two private helper scripts. Updated the restore runner’s allowed paths for these tools and documentation. The observed empty Packing population limits real forecasts to 20 Orders. Offline checks passed. Live pilot execution and private portal acceptance were pending at that checkpoint.

## PROD-FORECAST-READY-05 | 2026-12-25

The supervisor accepted READY-04. The private pilot stored 240 milestones with 15 provisional and five incomplete complete-arrival results, zero errors and 1,558 pre-trade exclusions. Added the [full validation and production plan](PROD-FORECAST-READY-05.md), private runner and query probes. Extended the inventory to cover additional operational tables. Offline checks simulated the nine batches, idempotency, interruption and rejection cases. Full runtime results, calendar evidence, production verification and deferred manual checks remain open.

**Owner result · 2026-12-25.** READY-05 passed on the existing restored PostgreSQL 19 copy. Supervisor technical acceptance covers the nine batches, 857 Orders, 10,284 current milestones, 81 protected fingerprints, zero calculation errors and 20 unchanged replays. 327 provisional dates and 530 incomplete arrivals leave zero verified current dates. The earlier pending execution entries are historical.

## PROD-FORECAST-READY-06 | 2026-12-25

Reviewed the isolated baseline, coverage changes, private aggregate evidence, receipt adapter, calendars, queue and deployment files. Added the [activation review](PROD-FORECAST-READY-06.md) and updated the scheduling index, status, architecture, runbook, matrix and readiness records. The initial review was documentation only. The owner subsequently approved the automatic scope correction, the 10-job Beat limit, the stock mapping and weekly and stage calendar assignments. Defer forecast query growth (1,039,021 queries for 837 new Orders), order export performance and package pin maintenance. Verify the owner-approved calendar configuration, the live environment and collect [manual acceptance](PROD-FORECAST-READY-06.md#manual-acceptance--ready-06). No integration or production authorization granted.

### Owner-approved implementation · 2026-12-25

Added the shared automatic Order scope in `order/scheduling_queue.py` and `order/scheduling_events.py`, kept manual sweep preview explicit in the management command, and set static Beat drain kwargs in `_keenthemes/settings.py`. Added national holidays in `workflow/scheduling/calendar_data`, regression cases for the queue, database schedule reload, per-item receipt mapping and calendar boundaries. The owner-only lab runner is outside the proposed commit. Offline syntax, actual CSV date verification, seven pure engine boundary checks and static flag checks passed. Owner Django/DB execution, calendar publication, upgrade previews, live production inspection and portal acceptance remain pending. No new migration, build, dependency or infrastructure. The existing private forecasts remain pinned to v1 until approved upgrades.

### Calendar clarification · 2026-12-25

The owner selected a common Iranian customs baseline with separate overrides and a distinct Hong Kong calendar. The earlier request for port-specific schedules is superseded. Added Hong Kong provisioning as an opt-in to preserve the existing four-calendar command. Added the official 2026 and 2027 datasets, conditional inputs and draft setup, updated the coverage audit and event hooks. The owner lab command now includes the changed audit suite, five registry drafts, eight imports and targeted preview and upgrade checks. Offline checks passed for 41 pure tests, 14 calendar boundary examples and four queue simulations. PostgreSQL execution, actual Beat restart, portal acceptance and live deployment evidence remain pending. No new schema, infrastructure or dependencies. Keep production off pending separate authorization.

### READY-06 fixture and console correction

The owner’s attempt 01 stopped at 151/152 with one assertion failure. The saved log confirmed publication preceded the first forecast. Corrected the order in `order/test_scheduling_calendar_history.py`. The private `tools/run_forecast_ready06.py` now follows clean-test output live while retaining the existing monitor, disk limits, isolation checks and sanitized operational reports. This test and owner-tool correction changes no application code, schema, policy or worker settings. The [owner gate](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) remains open. No new UI. Existing portal checks remain pending.

### READY-06 policy reload and focused gate

Attempt 02 stopped at 151/152 with one missing context key. The conditional fixture now refreshes both policy instances after publication and separates the historical draft setup so the Order upgrade uses v2. Both recorded Packing origins are checked for both policy families. The private runner uses Django’s standard clean database lifecycle with an individual suite before the full suite, retaining progress and monitoring. No application, schema, policy or production change. The [owner rerun](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) and manual checks remain open.

### READY-06 attempt 03 and scope resume

The owner accepted the focused and full clean results and teardown. The original scope equality conflated coverage with daily terminal checks. Updated the private tools/run_forecast_ready06.py to verify attempt 03, report aggregate differences and enforce the exact cohort and terminal sets before provisioning. No application, schema, policy, permissions, worker setting or UI change in this increment. Offline evidence and simulated scope checks passed. The [owner resume](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) starts with read-only checks, then continues with calendar drafts and the guarded private sample. Actual counts, calendar and upgrade results and manual acceptance await owner execution.

### READY-06 attempt 04 and policy resume

The owner accepted the daily scope and calendar import in attempt 04. The sample assertion inspected cached pre-upgrade rows. Updated the private tools/run_forecast_ready06.py to verify the post-import checkpoint, reuse drafts, query current revisions again and report statuses and policy pins. Added same-day paired v1 and v2 availability checks by active country and milestone. The [owner resume](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) retains the original application, permissions, schema, worker settings and UI. No production authorization. Actual rollback, sample results, preview impact and manual acceptance are pending.

### READY-06 attempt 05 and readiness timing

Attempt 05 verified fresh pins and preserved all five calendar drafts after the provisional first Packing readiness comparison failed. Updated the private tools/run_forecast_ready06.py to finish the 857 paired previews before any sample assertion, retain their aggregate evidence on rollback and replay each differing calculated route against its exact start and elapsed time. The [owner resume](PROD-FORECAST-READY-06.md#existing-lab--owner-execution) preserves the existing application behavior, permissions, schema, policy history, worker settings and UI. Offline verification passed. Live comparison, sample and manual acceptance remain open.

## PROD-FORECAST-READY-07

The owner accepted READY-06 technical evidence and selected provisional CHN for missing country and origin. Added supported-evidence guards, default configuration, preview notes, audit reconciliation and focused history tests. The [release guide](PROD-FORECAST-READY-07.md) covers the isolated checkout, targeted private validation, final policy, 38-path checkpoint, owner-controlled integration, original workspace and no-build rollout. No schema, new service, dependency or UI change. Offline engine and saved-evidence checks passed. Targeted PostgreSQL, private sample, manual and production gates remain open.

### READY-07 attempt 01 and stored step selectors

The owner run stopped after two test selector errors and clean teardown. Corrected order/test_scheduling_calendar_history.py and the owner-only tools/run_forecast_ready07.py lookups. The [same validation command](PROD-FORECAST-READY-07.md#targeted-owner-validation) now checks the two cases before the full suite in one clean test lifecycle. The calendar assertions, history requirements and protected inventory checks are retained. The change affects tests, the private runner and documentation. No schema, policy, permissions, worker, UI or production changes. Offline verification passed. Owner rerun, private v3 sample, both audits and manual acceptance remain pending.

## PROD-FORECAST-READY-08

The supervisor accepted READY-07 technical validation at 0bb4a8b153515fa6263c4f86a1bdcbd496149a19. Verified the saved clean results, six upgrades, preserved history and both audits. Added the [final integration and rollout guide](PROD-FORECAST-READY-08.md) with the verified remote base, mount-aware return and read-only production checks. No application, test, migration, configuration or worker changes. No publication or deployment executed. The original workspace, isolated checkout and lab remain available. Manual acceptance and host verification remain open.

## PROD-FORECAST-READY-09

The owner verified the published READY-08 release and requested automated initialization. Created prod-forecast-ready-09 at 34c24bf870f00bbbe16fbfdfbc1b7a22572de82c with matching backup/pre-prod-forecast-ready-09-34c24bf8. Added the [management command](../../order/management/commands/bootstrap_workflow_scheduling.py), [bootstrap service](../../order/scheduling_bootstrap.py), shared configuration inspection and [focused tests](../../order/test_scheduling_bootstrap.py). The command stages approved drafts and can publish the final pair directly. No new dependencies, migrations, UI, services, worker settings or backfill. Six local pure scheduling tests and offline input and route checks passed. The host lacks Django. The owner verified 13/13 PostgreSQL tests and clean teardown for the published 37853473 revision.

The Windows bootstrap failed on china_2026.csv. Reproduced the checksum mismatch with CRLF and verified the fix offline for all six files. The bootstrap now checks and imports canonical LF bytes. The scoped .gitattributes rule requests LF for bundled scheduling CSVs. Two regression tests cover reuse and content rejection. Holiday data, policies, permissions, schema and worker settings stay intact. The 15-test run and [private acceptance](OPERATIONS.md#ready-09-manual-acceptance) remain open.

## SUPPLY-API-02

2026-12-28. [Portal supply tracking](../../factor/SUPPLY_SCHEDULING.md#supply-api-02) takes priority over paused A3/A4. The [owner technical gate](TEST_MATRIX.md#supply-api-02) passed with 68 tests in 15.545 seconds and verified PostgreSQL teardown. Manual and consumer gates are open. SUPPLY-API-04 covers typed filters and projection after that decision. Production monitoring and deferred performance work remain separate.

## SUPPLY-API-03

2026-12-28 · P0 · Local [unlimited quantity timeline](../../factor/SUPPLY_SCHEDULING.md#supply-api-03) on the same detached checkout. Preserves SUPPLY-API-02 reconciliation and adds conditional timing from batched saved revisions. [Owner technical verification](TEST_MATRIX.md#supply-api-03) passed with 122/122 tests in 76.243 seconds and dedicated PostgreSQL teardown. Manual acceptance and Shop compatibility remain open. No commit, publication or production action. SUPPLY-API-04 follows below. A3/A4, explicit GIO-to-Packing links, customer delivery estimation and deferred performance work remain separate.

## Supply Tracking authorization follow-up

Owner-approved local amendment on the reviewed d5b031d5 checkout. Both Supply Tracking GETs allow active authenticated superusers or explicit shop members, with unchanged mobile scope. Staff status alone is insufficient. See the [owner gate](../../factor/SUPPLY_SCHEDULING.md#tracking-authorization-amendment). No other permission, migration, group, worker or deployment change. HOTFIX-004 on mejomba_dev at 330586db remains separate. Only independent Shop branch publication was subsequently approved.

## SUPPLY-API-04

2026-12-28 · P0 · [Portal Shop filtering, ordering and field selection](../../factor/SUPPLY_SCHEDULING.md#supply-api-04) implemented locally on the accepted 03 patch. [Owner technical verification](TEST_MATRIX.md#supply-api-04) passed with 138/138 tests in 99.203 seconds and dedicated PostgreSQL teardown. Cost, manual and Shop gates remain open. No release authorization. Child pruning, raw forecast filtering and larger calculated scans are deferred. A3/A4 remain paused. Production monitoring remains separate.

## SUPPLY-API-05

2026-12-30 — P0 local [Portal integration and Shop guide](../../factor/SUPPLY_SCHEDULING.md#supply-api-05). The detached checkout advanced from `770df61a` to verified published `4dcf22e4` without overlapping paths. The original 21-file patch fingerprint remained `12ce3faee44911dfd89d95754069952d9cc42bc060a1ddf15c2c4877d4183815` immediately after fast-forward, before integration edits. The separate unpublished READY-14 checkpoint remains outside this release.

* HOTFIX-001 and accepted quotation navigation were already in the base. Keep existing commercial choices and authorized safe Factor import.
* Intervening history spans 26 changed paths. Warehouse aggregation and transfer validation (`0384a789`, `a564eb9d`) require legacy competition in invoice, quotation and Shop stock checks. The batch reader requests the legacy component of Item.reserved_quantities_in_portal, keeping modern reservation validation and receipt caps. Existing default aggregation is unchanged.
* HOTFIX-002-A (`65a095c1`, `9d5d7465`, `72e63bcc`, `240ec3a5`) coordinates market purchases, retries, audit, separate routing and migration 0152. HOTFIX-002-B (`f8f94946`, `aed2b529`, `50f17d6d`) shrinks eligible uncommitted Orders with their allocations. HOTFIX-003 (`495cb604`, `4dcf22e4`) removes eligible fully released market Orders logically. Keep protected rows, number history, write paths and purchase coordination unchanged. The tracking reader follows live allocations. No intervening forecast implementation change.
* The 17 merge commits in this range are `1ab81513`, `29866c1f`, `feae9de0`, `f40cd3a6`, `96bc8551`, `39452241`, `4fc9dc7e`, `d52685ac`, `571cde5d`, `85035ce0`, `7444a365`, `08f03a95`, `451fbbe1`, `227d878b`, `a89647fd`, `866afe57` and `714b7646`. Integration retains the complete published tree and ancestry.

The owner subsequently verified the [combined regression and benchmark](TEST_MATRIX.md#supply-api-06). Access review, manual acceptance and Shop sign-off remain separate.

## SUPPLY-API-06

2026-12-31 — Owner authorization covers publishing only `feature/shop-supply-tracking-api` for Shop integration. The existing GitHub tip `cf175582` is an ancestor of the reviewed API. Preserve `d5b031d5` as the amendment parent. The [owner gate](TEST_MATRIX.md#supply-api-06) records six focused passes in 11.627 seconds after the earlier 206 tests and benchmark. Documentation now isolates Bash command input from child processes. No new business functionality, dependency, migration, worker or Docker change.

The common base is `4dcf22e4b57637903b3b30317440a2972e66454a`. Published `mejomba_dev` advanced separately through `223643d5` and `330586db66b51765bce11719889c08928f2b08c1` (HOTFIX-004). Its Safe Factor warehouse choices 2, 61 and 73 do not change the central readiness rule for ID 2. No merge or rebase in this publication. Later integration must preserve both the warehouse editor changes and the shared Portal reservation and forecast readers. See [remaining gates](../../factor/SUPPLY_SCHEDULING.md#supply-api-06). A3/A4 and optimization remain paused.
